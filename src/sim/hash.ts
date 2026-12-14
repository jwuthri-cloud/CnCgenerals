// World hash: FNV-1a (32-bit) over the bytes of every value that can change future ticks.
import { NO_ENTITY, NO_FIELD, NO_RALLY, ORDER_PATROL, QUEUE_LIMIT, WAYPOINT_LIMIT } from './constants.ts';
import { commandTypeCode } from './commands.ts';
import type { World } from './types.ts';
import { toState } from './world.ts';
import type { WorldState } from './world.ts';

const FNV_OFFSET_BASIS = 0x811c9dc5;
const FNV_PRIME = 0x01000193;

/** Mixes the four bytes of a 32-bit integer (low byte first) into the hash. */
function mixWord(hash: number, value: number): number {
  let h = Math.imul(hash ^ (value & 0xff), FNV_PRIME);
  h = Math.imul(h ^ ((value >>> 8) & 0xff), FNV_PRIME);
  h = Math.imul(h ^ ((value >>> 16) & 0xff), FNV_PRIME);
  return Math.imul(h ^ (value >>> 24), FNV_PRIME);
}

/**
 * Covers the tick, the random state, the entity allocator (high-water mark and free stack),
 * the pending commands, and for each live entity by ascending index: index, type, owner,
 * position, facing, hit points, state, order, goal, arrival radius, flow field goal tile,
 * target, cooldown, chase progress and ignored target; then, only when set, the attack order's target,
 * a patrol's other end and the queued orders, so that a world without those orders hashes as before.
 * The flow cache content is not hashed: a field is a pure function of the blocked tiles and its goal tile.
 *
 * In a world that uses a match feature (section 4.10), the match state follows: per player
 * the credits, defeat, has-owned-a-structure and rejected counters; the node amounts; and per
 * live entity the construction time left, cargo, harvester state, timer, node and drop-off,
 * the production queue with its timer, XP, build progress, still-since tick and last combat tick;
 * the power deficit ticks per player; and the units trained per player
 * and type (production learning). A world with capture points adds per point the owner, progress,
 * captor, captor hit points and first-capture flag, and per live entity the point it is ordered to
 * capture. A world with upgrades adds per player and upgrade the researched flag (the bonus
 * channel follows from it). A world with aircraft adds per live entity the jet state, clip, home,
 * pad, rearm timer and bomb run (flag and step). A world with superweapon types adds per live entity
 * its charge and the uses under way (superweapons.ts). A world with rank powers adds the powers'
 * state (mixPowers). A world without match features hashes as before.
 */
export function hashWorld(world: World): number {
  const state = toState(world);
  let h = FNV_OFFSET_BASIS;
  h = mixWord(h, state.tick);
  h = mixWord(h, state.random);
  h = mixWord(h, state.highWater);
  h = mixWord(h, state.freeCount);
  for (let k = 0; k < state.freeCount; k++) h = mixWord(h, state.freeStack[k]);
  h = mixPending(h, state);
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1) h = mixEntity(h, state, i);
  }
  if (state.matchRules) h = mixMatchState(h, state);
  return h >>> 0;
}

function mixMatchState(hash: number, state: WorldState): number {
  let h = hash;
  for (let p = 0; p < state.playerCount; p++) {
    h = mixWord(h, state.credits[p]);
    h = mixWord(h, state.defeated[p]);
    h = mixWord(h, state.ownedStructure[p]);
    h = mixWord(h, state.rejected[p]);
    h = mixWord(h, state.powerDeficitTicks[p]);
  }
  for (let k = 0; k < state.trained.length; k++) h = mixWord(h, state.trained[k]);
  for (let k = 0; k < state.researched.length; k++) h = mixWord(h, state.researched[k]);
  for (let n = 0; n < state.resourceCount; n++) h = mixWord(h, state.resourceAmount[n]);
  for (let k = 0; k < state.pointCount; k++) {
    h = mixWord(h, state.pointOwner[k]);
    h = mixWord(h, state.pointProgress[k]);
    h = mixWord(h, state.pointCaptor[k]);
    h = mixWord(h, state.pointCaptorHp[k]);
    h = mixWord(h, state.pointClaimed[k]);
  }
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1) h = mixEntityMatchState(h, state, i);
  }
  if (state.types.anySuperweapon) {
    for (let i = 0; i < state.highWater; i++) {
      if (state.alive[i] === 1) h = mixWord(h, state.swCharge[i]);
    }
    h = mixWord(h, state.strikes.length);
    for (const s of state.strikes) {
      h = mixWord(h, s.player);
      h = mixWord(h, s.source);
      h = mixWord(h, s.typeIndex);
      h = mixWord(h, s.x);
      h = mixWord(h, s.y);
      h = mixWord(h, s.anchor);
      h = mixWord(h, s.nextTick);
      h = mixWord(h, s.shotsLeft);
    }
  }
  if (state.powerCount > 0) h = mixPowers(h, state);
  return h;
}

/** Rank powers (powers.ts): per player its merit; the bought flags and ready ticks; the boosts; per live entity its jam and leave ticks; the effects at a point. */
function mixPowers(hash: number, state: WorldState): number {
  let h = hash;
  for (let p = 0; p < state.playerCount; p++) h = mixWord(h, state.merit[p]);
  for (let k = 0; k < state.powerOwned.length; k++) {
    h = mixWord(h, state.powerOwned[k]);
    h = mixWord(h, state.powerReady[k]);
  }
  for (let k = 0; k < state.boostUntil.length; k++) {
    h = mixWord(h, state.boostUntil[k]);
    h = mixWord(h, state.boostAmount[k]);
  }
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1) continue;
    h = mixWord(h, state.jamUntil[i]);
    h = mixWord(h, state.leaveTick[i]);
  }
  h = mixWord(h, state.zones.length);
  for (const z of state.zones) {
    h = mixWord(h, z.player);
    h = mixWord(h, z.power);
    h = mixWord(h, z.x);
    h = mixWord(h, z.y);
    h = mixWord(h, z.startTick);
    h = mixWord(h, z.endTick);
    h = mixWord(h, z.nextTick);
  }
  return h;
}

function mixEntityMatchState(hash: number, state: WorldState, i: number): number {
  let h = mixWord(hash, i);
  h = mixWord(h, state.constructionLeft[i]);
  h = mixWord(h, state.cargo[i]);
  h = mixWord(h, state.harvestState[i]);
  h = mixWord(h, state.harvestTimer[i]);
  h = mixWord(h, state.harvestNode[i]);
  h = mixWord(h, state.harvestDock[i]);
  const length = state.queueLength[i];
  h = mixWord(h, length);
  h = mixWord(h, state.queueTimer[i]);
  for (let k = 0; k < length; k++) h = mixWord(h, state.queueType[i * QUEUE_LIMIT + k]);
  h = mixWord(h, state.xp[i]);
  h = mixWord(h, state.buildProgress[i]);
  h = mixWord(h, state.stillSince[i]);
  if (state.pointCount > 0) h = mixWord(h, state.capturePoint[i]);
  if (state.types.anyAir) {
    h = mixWord(h, state.airState[i]);
    h = mixWord(h, state.ammo[i]);
    h = mixWord(h, state.home[i]);
    h = mixWord(h, state.pad[i]);
    h = mixWord(h, state.rearmTimer[i]);
    h = mixWord(h, state.running[i]);
    h = mixWord(h, state.runStepX[i]);
    h = mixWord(h, state.runStepY[i]);
  }
  // Only a set rally point is hashed, so a match without rally commands keeps its hashes.
  if (state.rallyX[i] !== NO_RALLY) {
    h = mixWord(h, state.rallyX[i]);
    h = mixWord(h, state.rallyY[i]);
  }
  return mixWord(h, state.lastCombatTick[i]);
}

function mixPending(hash: number, state: WorldState): number {
  let h = mixWord(hash, state.pending.length);
  for (const command of state.pending) {
    h = mixWord(h, command.tick);
    h = mixWord(h, command.player);
    h = mixWord(h, command.seq);
    h = mixWord(h, commandTypeCode(command.type));
    if (command.type === 'build') {
      h = mixWord(h, command.typeIndex);
      h = mixWord(h, command.tileX);
      h = mixWord(h, command.tileY);
    } else if (command.type === 'train') {
      h = mixWord(h, command.structure);
      h = mixWord(h, command.typeIndex);
    } else if (command.type === 'cancel') {
      h = mixWord(h, command.structure);
      h = mixWord(h, command.slot);
    } else if (command.type === 'rally' || command.type === 'fire') {
      h = mixWord(h, command.structure);
      h = mixWord(h, command.x);
      h = mixWord(h, command.y);
    } else if (command.type === 'capture') {
      h = mixWord(h, command.point);
      h = mixWord(h, command.units.length);
      for (const unit of command.units) h = mixWord(h, unit);
    } else if (command.type === 'attack') {
      h = mixWord(h, command.target);
      h = mixUnits(h, command.units);
    } else if (command.type === 'hold') {
      h = mixUnits(h, command.units);
    } else if (command.type === 'buyPower') {
      h = mixWord(h, command.power);
    } else if (command.type === 'cast') {
      h = mixWord(h, command.power);
      h = mixWord(h, command.x);
      h = mixWord(h, command.y);
      h = mixUnits(h, command.units);
    } else if (command.type === 'waypoint') {
      h = mixWord(h, command.order);
      h = mixWord(h, command.x);
      h = mixWord(h, command.y);
      h = mixWord(h, command.target);
      h = mixUnits(h, command.units);
    } else {
      h = mixWord(h, command.x);
      h = mixWord(h, command.y);
      h = mixWord(h, command.units.length);
      for (const unit of command.units) h = mixWord(h, unit);
    }
  }
  return h;
}

function mixUnits(hash: number, units: readonly number[]): number {
  let h = mixWord(hash, units.length);
  for (const unit of units) h = mixWord(h, unit);
  return h;
}

function mixOrderState(hash: number, state: WorldState, i: number): number {
  let h = hash;
  if (state.attackTarget[i] !== NO_ENTITY) h = mixWord(h, state.attackTarget[i]);
  if (state.order[i] === ORDER_PATROL) {
    h = mixWord(h, state.patrolX[i]);
    h = mixWord(h, state.patrolY[i]);
  }
  const count = state.wpCount[i];
  if (count > 0) {
    h = mixWord(h, count);
    for (let k = i * WAYPOINT_LIMIT; k < i * WAYPOINT_LIMIT + count; k++) {
      h = mixWord(h, state.wpOrder[k]);
      h = mixWord(h, state.wpX[k]);
      h = mixWord(h, state.wpY[k]);
      h = mixWord(h, state.wpRef[k]);
    }
  }
  return h;
}

function mixEntity(hash: number, state: WorldState, i: number): number {
  const slot = state.fieldSlot[i];
  let h = mixWord(hash, i);
  h = mixWord(h, state.typeIndex[i]);
  h = mixWord(h, state.owner[i]);
  h = mixWord(h, state.x[i]);
  h = mixWord(h, state.y[i]);
  h = mixWord(h, state.facing[i]);
  h = mixWord(h, state.hp[i]);
  h = mixWord(h, state.state[i]);
  h = mixWord(h, state.order[i]);
  h = mixWord(h, state.goalX[i]);
  h = mixWord(h, state.goalY[i]);
  h = mixWord(h, state.arriveRadius[i]);
  h = mixWord(h, slot === NO_FIELD ? NO_FIELD : state.flow.goalTiles[slot]);
  h = mixWord(h, state.target[i]);
  h = mixWord(h, state.cooldown[i]);
  h = mixWord(h, state.chaseBest[i]);
  h = mixWord(h, state.chaseStall[i]);
  h = mixWord(h, state.ignoredTarget[i]);
  return mixOrderState(h, state, i);
}
