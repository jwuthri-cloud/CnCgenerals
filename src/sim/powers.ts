// Player rank and rank powers (milestone-1 section 3.4). A player earns merit, the cost of every
// enemy entity its forces destroy; merit gives ranks and each rank above the first one command
// point; a point buys one power of the player's faction, ready at once. A power's cooldown belongs
// to the player. Tick step 9, after the superweapons: strikes land, heals pulse, areas end and
// summoned units leave. The boosts live in the bonus channel (upgrades.ts boostOf).
import {
  AIR_DOCKED,
  BOOST_SPEED,
  BOOST_STATS,
  FP_SHIFT,
  HEAL_PULSE_TICKS,
  INT32_MAX,
  NO_ENTITY,
  NO_TILE,
  ORDER_ATTACK_MOVE,
  ORDER_MOVE,
  POWER_AIM_KNOWN,
  POWER_AIM_UNITS,
  POWER_AIR_COVER,
  POWER_BOOST,
  POWER_CREDITS,
  POWER_HEAL,
  POWER_JAM,
  POWER_PROMOTE,
  POWER_SCOUT,
  POWER_SMOKE,
  POWER_SPAWN,
  POWER_STRIKE,
  SUMMON_SPACING,
  VETERANCY_MAX_LEVEL,
  VETERANCY_XP_MULTIPLES,
} from './constants.ts';
import { angleOf, divTrunc, distSq, isqrt } from './intmath.ts';
import { airOrder, isCommandable } from './orders.ts';
import { exitTile, unitsAndQueuedEntries } from './production.ts';
import { isCompleteStructure } from './structures.ts';
import { isFarPoint } from './symmetry.ts';
import { reachSq } from './targeting.ts';
import type { BuyPowerCommand, BuyRefusal, CastCommand, CastRefusal, PowerDef, PowerZone, World } from './types.ts';
import { entityMaxHpOf, levelOf, speedOf } from './upgrades.ts';
import { requireInt } from './validate.ts';
import { gainXp, isLiveArmedUnit } from './veterancy.ts';
import { tileSeenNow } from './vision.ts';
import { addEntity, hasFreeIndex, tileOf, toState } from './world.ts';
import type { WorldState, Zone } from './world.ts';

/** Offsets of summoned units around their point, in SUMMON_SPACING steps; the k-th unit takes entry k modulo the list. */
const SUMMON_OFFSETS: readonly number[] = [1, 0, -1, 0, 0, 1, 0, -1, 1, 1, -1, -1, 1, -1, -1, 1];

function powerOf(state: WorldState, power: number): PowerDef {
  return state.config.powers![power];
}

function slot(state: WorldState, player: number, power: number): number {
  return player * state.powerCount + power;
}

function isEnemy(state: WorldState, a: number, b: number): boolean {
  return state.config.playerTeams[a] !== state.config.playerTeams[b];
}

// ---- Rank ----

/** The player's rank, 1 up: the highest rank whose merit threshold it has reached. */
export function rankOf(state: WorldState, player: number): number {
  const thresholds = state.rankMerit;
  let rank = 1;
  while (rank < thresholds.length && state.merit[player] >= thresholds[rank]) rank += 1;
  return rank;
}

/** Command points not yet spent: one per rank above 1, less one per power bought. */
export function pointsOf(state: WorldState, player: number): number {
  let bought = 0;
  for (let k = 0; k < state.powerCount; k++) bought += state.powerOwned[slot(state, player, k)];
  return rankOf(state, player) - 1 - bought;
}

/** Merit for destroying `victim`: its cost; nothing while it is under construction (as for XP). */
function meritOf(state: WorldState, victim: number): number {
  return state.constructionLeft[victim] > 0 ? 0 : state.types.buildCost[state.typeIndex[victim]];
}

function addMerit(state: WorldState, player: number, amount: number): void {
  state.merit[player] = Math.min(INT32_MAX, state.merit[player] + amount);
}

/** Death step: the owner of the entity that dealt the killing hit earns merit when it is an enemy of the victim's owner. */
export function awardMerit(state: WorldState, victim: number): void {
  const killer = state.killer[victim];
  if (killer === NO_ENTITY || !isEnemy(state, state.owner[killer], state.owner[victim])) return;
  addMerit(state, state.owner[killer], meritOf(state, victim));
}

/** A summoned unit whose time is up leaves the field: it dies without giving anything to anyone. */
export function isLeaving(state: WorldState, i: number): boolean {
  return state.leaveTick[i] !== 0 && state.tick >= state.leaveTick[i];
}

// ---- Buy ----

/** The first failed check of a buyPower command, or null. */
export function buyCheck(state: WorldState, player: number, power: number): BuyRefusal | null {
  if (state.defeated[player] === 1) return 'defeated';
  const def = powerOf(state, power);
  if (def.faction !== state.playerFactionIndex[player]) return 'faction';
  if (state.powerOwned[slot(state, player, power)] === 1) return 'owned';
  if (rankOf(state, player) < def.rank) return 'rank';
  if (pointsOf(state, player) <= 0) return 'points';
  return null;
}

/** Runs a buyPower command: the power is the player's, ready at once. A failed check counts in `rejected`. */
export function executeBuy(state: WorldState, command: BuyPowerCommand): void {
  if (buyCheck(state, command.player, command.power) !== null) {
    state.rejected[command.player] += 1;
    return;
  }
  state.powerOwned[slot(state, command.player, command.power)] = 1;
  state.powerReady[slot(state, command.player, command.power)] = state.tick;
}

// ---- Cast ----

/** The point is one the player knows (section 3.4): its tile is seen now, or it lies on a remembered enemy structure. */
export function knowsPoint(state: WorldState, player: number, x: number, y: number): boolean {
  const tile = tileOf(state, x, y);
  if (tileSeenNow(state, player, tile)) return true;
  // The tile of the point lies in the footprint (tileOf settles a point on a tile boundary the same way on both halves of the map).
  const width = state.map.width;
  const tileX = tile % width;
  const tileY = Math.floor(tile / width);
  for (const memory of state.memory[player]) {
    const footprint = state.types.footprint[memory.typeIndex];
    const left = (memory.x - state.types.edgeRadius[memory.typeIndex]) >> FP_SHIFT;
    const top = (memory.y - state.types.edgeRadius[memory.typeIndex]) >> FP_SHIFT;
    if (tileX >= left && tileX < left + footprint && tileY >= top && tileY < top + footprint) return true;
  }
  return false;
}

/** The player's first complete structure of type `type` (lowest index), or NO_ENTITY. */
function anchorOf(state: WorldState, player: number, type: number): number {
  for (let i = 0; i < state.highWater; i++) {
    if (state.owner[i] === player && state.typeIndex[i] === type && isCompleteStructure(state, i)) return i;
  }
  return NO_ENTITY;
}

/** An own live armed unit below the top level: Field Promotion can raise it. */
function isPromotable(state: WorldState, player: number, i: number): boolean {
  return isCommandable(state, i, player) && isLiveArmedUnit(state, i) && levelOf(state, i) < VETERANCY_MAX_LEVEL && state.types.buildCost[state.typeIndex[i]] > 0;
}

/** The first failed check of a cast command, or null. */
export function castCheck(state: WorldState, player: number, power: number, x: number, y: number, units: readonly number[]): CastRefusal | null {
  if (state.defeated[player] === 1) return 'defeated';
  const k = slot(state, player, power);
  if (state.powerOwned[k] !== 1) return 'not-owned';
  if (state.tick < state.powerReady[k]) return 'cooldown';
  const def = powerOf(state, power);
  if ((def.kind === POWER_SPAWN || def.kind === POWER_SCOUT) && anchorOf(state, player, def.anchor) === NO_ENTITY) return 'headquarters';
  if (def.aim === POWER_AIM_KNOWN && !knowsPoint(state, player, x, y)) return 'target';
  if (def.aim === POWER_AIM_UNITS && !units.some((i) => isPromotable(state, player, i))) return 'units';
  return null;
}

/** Runs a cast command: the cooldown starts, then the effect. A failed check counts in `rejected`. */
export function executeCast(state: WorldState, command: CastCommand): void {
  const { player, power, x, y, units } = command;
  if (castCheck(state, player, power, x, y, units) !== null) {
    state.rejected[player] += 1;
    return;
  }
  const def = powerOf(state, power);
  state.powerReady[slot(state, player, power)] = state.tick + def.cooldownTicks;
  const tick = state.tick;
  switch (def.kind) {
    case POWER_CREDITS:
      state.credits[player] = Math.min(INT32_MAX, state.credits[player] + def.amount);
      break;
    case POWER_STRIKE:
      addZone(state, player, power, x, y, tick + def.delayTicks, tick + def.delayTicks);
      break;
    case POWER_BOOST: {
      const b = player * BOOST_STATS + def.stat;
      state.boostUntil[b] = tick + def.durationTicks;
      state.boostAmount[b] = def.amount;
      break;
    }
    case POWER_SPAWN:
      spawnAtAnchor(state, player, def);
      break;
    case POWER_SCOUT:
      scout(state, player, def, x, y);
      break;
    case POWER_AIR_COVER:
      airCover(state, player, def, x, y);
      break;
    case POWER_JAM:
      jam(state, player, def, x, y);
      addZone(state, player, power, x, y, tick + def.durationTicks, tick + def.durationTicks);
      break;
    case POWER_PROMOTE:
      promote(state, player, def, units);
      break;
    case POWER_SMOKE:
      addZone(state, player, power, x, y, tick + def.durationTicks, tick + def.durationTicks);
      break;
    case POWER_HEAL:
      addZone(state, player, power, x, y, tick + def.durationTicks, tick + HEAL_PULSE_TICKS);
      break;
    default:
      throw new Error(`executeCast: unknown power kind ${def.kind}`);
  }
}

function addZone(state: WorldState, player: number, power: number, x: number, y: number, endTick: number, nextTick: number): void {
  state.zones.push({ player, power, x, y, startTick: state.tick, endTick, nextTick });
}

/** A new entity of `type` for the player at (x, y) when the player is under its unit cap and the world has room; else NO_ENTITY. */
function summon(state: WorldState, player: number, type: number, x: number, y: number): number {
  const cap = state.config.maxUnitsPerPlayer;
  if (cap !== undefined && unitsAndQueuedEntries(state, player) >= cap) return NO_ENTITY;
  if (!hasFreeIndex(state)) return NO_ENTITY;
  return addEntity(state, type, player, x, y);
}

/** POWER_SPAWN: the units appear one by one on the exit tile of the anchor (the production rule), while there is room. */
function spawnAtAnchor(state: WorldState, player: number, def: PowerDef): void {
  const anchor = anchorOf(state, player, def.anchor);
  const width = state.ground.width;
  const half = 1 << (FP_SHIFT - 1);
  for (const type of def.units) {
    const tile = exitTile(state, anchor);
    if (tile === NO_TILE) return;
    if (summon(state, player, type, ((tile % width) << FP_SHIFT) + half, (Math.floor(tile / width) << FP_SHIFT) + half) === NO_ENTITY) return;
  }
}

/** The k-th summoning point around (x, y), turned with the half of the map and kept inside it. */
function summonX(state: WorldState, k: number, x: number, y: number): number {
  const turn = isFarPoint(x, y, state.map.width, state.map.height) ? -1 : 1;
  const dx = SUMMON_OFFSETS[(2 * k) % SUMMON_OFFSETS.length] * SUMMON_SPACING * turn;
  return Math.min((state.map.width << FP_SHIFT) - 1, Math.max(0, x + dx));
}

function summonY(state: WorldState, k: number, x: number, y: number): number {
  const turn = isFarPoint(x, y, state.map.width, state.map.height) ? -1 : 1;
  const dy = SUMMON_OFFSETS[(2 * k + 1) % SUMMON_OFFSETS.length] * SUMMON_SPACING * turn;
  return Math.min((state.map.height << FP_SHIFT) - 1, Math.max(0, y + dy));
}

/**
 * POWER_SCOUT: the units take off over the anchor and fly straight to the point; each leaves when
 * it has had the time to get there (its distance over its speed, rounded up) and durationTicks more.
 */
function scout(state: WorldState, player: number, def: PowerDef, x: number, y: number): void {
  const anchor = anchorOf(state, player, def.anchor);
  def.units.forEach((type, k) => {
    const i = summon(state, player, type, summonX(state, k, state.x[anchor], state.y[anchor]), summonY(state, k, state.x[anchor], state.y[anchor]));
    if (i === NO_ENTITY) return;
    const goalX = summonX(state, k, x, y);
    const goalY = summonY(state, k, x, y);
    faceToward(state, i, goalX, goalY);
    airOrder(state, i, ORDER_MOVE, goalX, goalY, 0);
    const speed = speedOf(state, i);
    const travel = divTrunc(isqrt(distSq(state.x[i], state.y[i], goalX, goalY)) + speed - 1, speed);
    state.leaveTick[i] = state.tick + travel + def.durationTicks;
  });
}

/** POWER_AIR_COVER: the units appear around the point with an attack-move to it, and leave after durationTicks. */
function airCover(state: WorldState, player: number, def: PowerDef, x: number, y: number): void {
  def.units.forEach((type, k) => {
    const i = summon(state, player, type, summonX(state, k, x, y), summonY(state, k, x, y));
    if (i === NO_ENTITY) return;
    faceToward(state, i, x, y);
    airOrder(state, i, ORDER_ATTACK_MOVE, x, y, SUMMON_SPACING);
    state.leaveTick[i] = state.tick + def.durationTicks;
  });
}

/** A summoned unit faces its point from the start (it may fight before it moves; facing turns with the map). */
function faceToward(state: WorldState, i: number, x: number, y: number): void {
  const dx = x - state.x[i];
  const dy = y - state.y[i];
  if (dx !== 0 || dy !== 0) state.facing[i] = angleOf(dx, dy);
}

/** POWER_JAM: every live enemy entity with a weapon within the radius (to a structure's edge) cannot fire until the jam ends. */
function jam(state: WorldState, player: number, def: PowerDef, x: number, y: number): void {
  const until = state.tick + def.durationTicks;
  for (let j = 0; j < state.highWater; j++) {
    if (state.alive[j] !== 1 || state.types.hasWeapon[state.typeIndex[j]] !== 1 || !isEnemy(state, player, state.owner[j])) continue;
    if (distSq(state.x[j], state.y[j], x, y) <= reachSq(state, def.radius, j)) state.jamUntil[j] = Math.max(state.jamUntil[j], until);
  }
}

/** POWER_PROMOTE: in list order, the first `count` promotable units gain the XP to their next level. */
function promote(state: WorldState, player: number, def: PowerDef, units: readonly number[]): void {
  let left = def.count;
  for (const i of units) {
    if (left === 0) return;
    if (!isPromotable(state, player, i)) continue;
    const next = state.types.buildCost[state.typeIndex[i]] * VETERANCY_XP_MULTIPLES[levelOf(state, i)];
    gainXp(state, i, next - state.xp[i]);
    left -= 1;
  }
}

// ---- Tick step ----

/**
 * Tick step 9. Each effect at a point, in cast order: a strike lands at its end tick; a heal pulses
 * every HEAL_PULSE_TICKS up to its end tick; a jam or smoke area ends at its end tick. Then each
 * summoned unit whose time is up leaves (its hit points drop to 0; the death step frees it).
 */
export function advancePowers(state: WorldState): void {
  if (state.powerCount === 0) return;
  let kept = 0;
  for (let k = 0; k < state.zones.length; k++) {
    const zone = state.zones[k];
    const def = powerOf(state, zone.power);
    if (def.kind === POWER_STRIKE && zone.nextTick === state.tick) strike(state, zone, def);
    if (def.kind === POWER_HEAL && zone.nextTick === state.tick) {
      heal(state, zone, def);
      zone.nextTick += HEAL_PULSE_TICKS;
    }
    const done = def.kind === POWER_HEAL ? zone.nextTick > zone.endTick : state.tick >= zone.endTick;
    if (!done) state.zones[kept++] = zone;
  }
  state.zones.length = kept;
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1 && isLeaving(state, i)) {
      state.hp[i] = 0;
      state.killer[i] = NO_ENTITY;
    }
  }
}

/**
 * POWER_STRIKE lands: every live enemy entity of an allowed armour class within the radius (to a
 * structure's edge), by ascending index, takes the damage times the armour percent, truncated, at
 * least 1 (a docked jet is inside its building). The caster earns the merit of what it destroys here (the strike has no killer entity).
 */
function strike(state: WorldState, zone: Zone, def: PowerDef): void {
  for (let j = 0; j < state.highWater; j++) {
    if (state.alive[j] !== 1 || state.hp[j] <= 0 || !isEnemy(state, zone.player, state.owner[j]) || state.airState[j] === AIR_DOCKED) continue;
    if (((def.targets >> state.types.armorClass[state.typeIndex[j]]) & 1) === 0) continue;
    if (distSq(state.x[j], state.y[j], zone.x, zone.y) > reachSq(state, def.radius, j)) continue;
    const percent = state.armorPercent[def.damageType * state.armorClasses + state.types.armorClass[state.typeIndex[j]]];
    state.hp[j] -= Math.max(1, divTrunc(def.damage * percent, 100));
    state.lastCombatTick[j] = state.tick;
    if (state.hp[j] <= 0) {
      state.killer[j] = NO_ENTITY;
      addMerit(state, zone.player, meritOf(state, j));
    }
  }
}

/** One heal pulse: every own live unit (not a structure) within the radius regains its share of `amount` percent of its max HP. */
function heal(state: WorldState, zone: Zone, def: PowerDef): void {
  const pulses = Math.max(1, Math.trunc(def.durationTicks / HEAL_PULSE_TICKS));
  const radiusSq = def.radius * def.radius;
  for (let j = 0; j < state.highWater; j++) {
    if (state.alive[j] !== 1 || state.hp[j] <= 0 || state.owner[j] !== zone.player || state.types.isStructure[state.typeIndex[j]] === 1) continue;
    if (distSq(state.x[j], state.y[j], zone.x, zone.y) > radiusSq) continue;
    const max = entityMaxHpOf(state, j);
    state.hp[j] = Math.min(max, state.hp[j] + Math.trunc((max * def.amount) / (100 * pulses)));
  }
}

// ---- Rules that read the powers ----

/** Entity i is jammed now: it may not fire. */
export function isJammed(state: WorldState, i: number): boolean {
  return state.tick < state.jamUntil[i];
}

/**
 * A smoke area hides entity j from shooter i: j lies within an active smoke of a player of j's
 * team that is not i's team, and i stands outside that smoke.
 */
export function smokeHides(state: WorldState, i: number, j: number): boolean {
  if (state.zones.length === 0) return false;
  const teams = state.config.playerTeams;
  for (const zone of state.zones) {
    const def = powerOf(state, zone.power);
    if (def.kind !== POWER_SMOKE || state.tick >= zone.endTick) continue;
    if (teams[zone.player] !== teams[state.owner[j]] || teams[zone.player] === teams[state.owner[i]]) continue;
    const radiusSq = def.radius * def.radius;
    if (distSq(state.x[j], state.y[j], zone.x, zone.y) <= radiusSq && distSq(state.x[i], state.y[i], zone.x, zone.y) > radiusSq) return true;
  }
  return false;
}

/** The tile centre (cx, cy) lies within an active smoke of an enemy of `player`: the player cannot see it now. */
export function smokedFor(state: WorldState, player: number, cx: number, cy: number): boolean {
  const teams = state.config.playerTeams;
  for (const zone of state.zones) {
    const def = powerOf(state, zone.power);
    if (def.kind !== POWER_SMOKE || state.tick >= zone.endTick || teams[zone.player] === teams[player]) continue;
    if (distSq(cx, cy, zone.x, zone.y) <= def.radius * def.radius) return true;
  }
  return false;
}

/** Some smoke is active now (vision checks tiles only then). */
export function anySmoke(state: WorldState): boolean {
  for (const zone of state.zones) {
    if (powerOf(state, zone.power).kind === POWER_SMOKE && state.tick < zone.endTick) return true;
  }
  return false;
}

// ---- Queries ----

function requirePlayer(state: WorldState, player: number, label: string): void {
  requireInt(player, 0, state.playerCount - 1, `${label} player`);
}

function requirePower(state: WorldState, power: number, label: string): void {
  requireInt(power, 0, state.powerCount - 1, `${label} power`);
}

/** The player's rank now, 1 up. */
export function playerRank(world: World, player: number): number {
  const state = toState(world);
  requirePlayer(state, player, 'playerRank');
  return rankOf(state, player);
}

/** The player's command points not yet spent. */
export function commandPoints(world: World, player: number): number {
  const state = toState(world);
  requirePlayer(state, player, 'commandPoints');
  return pointsOf(state, player);
}

/** The player owns the power. */
export function ownsPower(world: World, player: number, power: number): boolean {
  const state = toState(world);
  requirePlayer(state, player, 'ownsPower');
  requirePower(state, power, 'ownsPower');
  return state.powerOwned[slot(state, player, power)] === 1;
}

/** Ticks until the player may use the power again (0 = ready; 0 for a power it does not own). */
export function powerCooldown(world: World, player: number, power: number): number {
  const state = toState(world);
  requirePlayer(state, player, 'powerCooldown');
  requirePower(state, power, 'powerCooldown');
  return Math.max(0, state.powerReady[slot(state, player, power)] - state.tick);
}

/** Ticks left of the player's boost of `stat` (a BOOST_* constant); 0 when it is off. */
export function boostTicksLeft(world: World, player: number, stat: number): number {
  const state = toState(world);
  requirePlayer(state, player, 'boostTicksLeft');
  requireInt(stat, BOOST_SPEED, BOOST_STATS - 1, 'boostTicksLeft stat');
  return Math.max(0, state.boostUntil[player * BOOST_STATS + stat] - state.tick);
}

/** The effects at a point under way, in cast order: public to every player. */
export function powerZones(world: World): readonly PowerZone[] {
  return toState(world).zones.map((z) => Object.freeze({ player: z.player, power: z.power, x: z.x, y: z.y, startTick: z.startTick, endTick: z.endTick }));
}

/** Why a buyPower command would be rejected if it ran now, or null. */
export function buyRefusal(world: World, player: number, power: number): BuyRefusal | null {
  const state = toState(world);
  requirePlayer(state, player, 'buyRefusal');
  requirePower(state, power, 'buyRefusal');
  return buyCheck(state, player, power);
}

/** Why a cast command with these arguments would be rejected if it ran now, or null. */
export function castRefusal(world: World, player: number, power: number, x: number, y: number, units: readonly number[]): CastRefusal | null {
  const state = toState(world);
  requirePlayer(state, player, 'castRefusal');
  requirePower(state, power, 'castRefusal');
  requireInt(x, 0, (state.map.width << FP_SHIFT) - 1, 'castRefusal x');
  requireInt(y, 0, (state.map.height << FP_SHIFT) - 1, 'castRefusal y');
  units.forEach((i, k) => requireInt(i, 0, state.capacity - 1, `castRefusal units[${k}]`));
  return castCheck(state, player, power, x, y, units);
}
