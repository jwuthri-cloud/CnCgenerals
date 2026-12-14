// The world after a tick, as the page sees it (play-spec section 7): one row per live entity,
// in ascending entity index, in new typed arrays that can be transferred to the page.

import {
  NO_POINT,
  ORDER_ATTACK,
  ORDER_HOLD,
  ORDER_MOVE,
  ORDER_NONE,
  ORDER_PATROL,
  QUEUE_LIMIT,
  WAYPOINT_ATTACK,
  WAYPOINT_CAPTURE,
  WAYPOINT_LIMIT,
  type World,
  entityLevel,
  entityMaxHp,
  entityTarget,
  freePads,
  productionQueueEntry,
  productionQueueLength,
  pointStatus,
  powerStatus,
  productionTicksLeft,
  researchState,
  rememberedStructures,
  superweaponCharge,
  superweaponStrikes,
  BOOST_STATS,
  boostTicksLeft,
  commandPoints,
  ownsPower,
  playerRank,
  powerCooldown,
  powerZones,
  unitCost,
  writeVision,
} from '../sim/index.ts';
import { MEMORY_FIELDS, PATH_CAPTURE, PATH_FIELDS, POINT_FIELDS, POWER_FIELDS, POWER_STATE_FIELDS, RANK_FIELDS, STRIKE_FIELDS, ZONE_FIELDS, type Snapshot } from './protocol.ts';
import type { Session } from './session.ts';

const NO_ROW = -1;

export function takeSnapshot(session: Session): Snapshot {
  const { world } = session;
  const rowOf = new Int32Array(world.highWater).fill(NO_ROW);
  let count = 0;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1) rowOf[i] = count++;
  }
  const snapshot: Snapshot = {
    tick: world.tick,
    over: session.over,
    count,
    id: new Uint16Array(count),
    serial: new Uint32Array(count),
    typeIndex: new Uint8Array(count),
    owner: new Uint8Array(count),
    state: new Uint8Array(count),
    x: new Int32Array(count),
    y: new Int32Array(count),
    facing: new Uint16Array(count),
    hp: new Int32Array(count),
    targetRow: new Int32Array(count),
    constructionLeft: new Int32Array(count),
    cargo: new Int32Array(count),
    queueLength: new Uint8Array(count),
    queueTypes: new Uint8Array(count * QUEUE_LIMIT),
    queueTicksLeft: new Int32Array(count),
    credits: Int32Array.from(world.credits),
    rejected: Int32Array.from(world.rejected),
    defeated: Uint8Array.from(world.defeated),
    resourceAmount: Int32Array.from(world.resourceAmount),
    unitCosts: unitCostsOf(session),
    upgrades: upgradesOf(session),
    maxHp: new Int32Array(count),
    air: new Uint8Array(count),
    freePads: new Uint8Array(count),
    level: new Int32Array(count),
    rally: new Int32Array(count * 2),
    path: new Int32Array(count * PATH_FIELDS),
    vision: new Uint8Array(world.credits.length * world.config.map.width * world.config.map.height),
    memory: memoryOf(session),
    power: powerOf(session),
    points: pointsOf(session),
    superweapons: superweaponsOf(session),
    strikes: strikesOf(session),
    ranks: ranksOf(session),
    powers: powerStatesOf(session),
    boosts: boostsOf(session),
    zones: zonesOf(session),
  };
  if (world.config.superweapons === false) snapshot.superweaponsOff = true;
  for (let i = 0; i < world.highWater; i++) {
    const row = rowOf[i];
    if (row !== NO_ROW) writeRow(snapshot, session, i, row, rowOf);
  }
  writeVision(world, snapshot.vision);
  return snapshot;
}

/** Snapshot.path of entity i at row `row`. */
function writePath(path: Int32Array, world: World, serial: Uint32Array, i: number, row: number): void {
  const at = row * PATH_FIELDS;
  let n = 0;
  const add = (kind: number, x: number, y: number): void => {
    path[at + 1 + 3 * n] = kind;
    path[at + 2 + 3 * n] = x;
    path[at + 3 + 3 * n] = y;
    n += 1;
  };
  const order = world.order[i];
  if (order === ORDER_ATTACK) {
    const j = world.attackTarget[i];
    add(order, world.x[j], world.y[j]);
  } else if (order === ORDER_HOLD) {
    add(order, world.x[i], world.y[i]);
  } else if (order !== ORDER_NONE) {
    add(order === ORDER_MOVE && world.capturePoint[i] !== NO_POINT ? PATH_CAPTURE : order, world.goalX[i], world.goalY[i]);
    if (order === ORDER_PATROL) add(order, world.patrolX[i], world.patrolY[i]);
  }
  for (let k = i * WAYPOINT_LIMIT; k < i * WAYPOINT_LIMIT + world.wpCount[i]; k++) {
    const kind = world.wpOrder[k];
    if (kind !== WAYPOINT_ATTACK) add(kind === WAYPOINT_CAPTURE ? PATH_CAPTURE : kind, world.wpX[k], world.wpY[k]);
    else if (world.alive[world.wpRef[k]] === 1 && serial[world.wpRef[k]] === world.wpX[k]) add(ORDER_ATTACK, world.x[world.wpRef[k]], world.y[world.wpRef[k]]);
  }
  path[at] = n;
}

/** The power of every player, POWER_FIELDS numbers each. */
function powerOf(session: Session): Int32Array {
  const { world } = session;
  const power = new Int32Array(world.credits.length * POWER_FIELDS);
  for (let player = 0; player < world.credits.length; player++) {
    const s = powerStatus(world, player);
    power.set([s.supply, s.demand, s.level, s.effective, s.graceLeft, s.speed, s.switchedOff], player * POWER_FIELDS);
  }
  return power;
}

/** Every live superweapon structure, SUPERWEAPON_FIELDS numbers each (section 3.6: public). */
function superweaponsOf(session: Session): Int32Array {
  const { world } = session;
  const rows: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.config.unitTypes[world.typeIndex[i]].structure?.superweapon === undefined) continue;
    const charge = superweaponCharge(world, i);
    const building = world.constructionLeft[i];
    const paused = building === 0 && charge > 0 && powerStatus(world, world.owner[i]).switchedOff === 1 ? 1 : 0;
    rows.push(i, world.owner[i], world.typeIndex[i], charge, paused, building);
  }
  return Int32Array.from(rows);
}

/** The superweapon uses under way, STRIKE_FIELDS numbers each. */
function strikesOf(session: Session): Int32Array {
  const { world } = session;
  const strikes = superweaponStrikes(world);
  const out = new Int32Array(strikes.length * STRIKE_FIELDS);
  strikes.forEach((s, k) => out.set([s.player, s.typeIndex, s.x, s.y, s.nextTick - world.tick, s.shotsLeft], k * STRIKE_FIELDS));
  return out;
}

/** Merit, rank and command points of every player, RANK_FIELDS numbers each. */
function ranksOf(session: Session): Int32Array {
  const { world } = session;
  const out = new Int32Array(world.credits.length * RANK_FIELDS);
  for (let p = 0; p < world.credits.length; p++) out.set([world.merit[p], playerRank(world, p), commandPoints(world, p)], p * RANK_FIELDS);
  return out;
}

/** Owned flag and cooldown of every player's every power, POWER_STATE_FIELDS numbers each. */
function powerStatesOf(session: Session): Int32Array {
  const { world } = session;
  const count = world.config.powers?.length ?? 0;
  const out = new Int32Array(world.credits.length * count * POWER_STATE_FIELDS);
  for (let p = 0; p < world.credits.length; p++) {
    for (let k = 0; k < count; k++) out.set([ownsPower(world, p, k) ? 1 : 0, powerCooldown(world, p, k)], (p * count + k) * POWER_STATE_FIELDS);
  }
  return out;
}

/** Ticks left of every player's boosts, BOOST_STATS numbers each. */
function boostsOf(session: Session): Int32Array {
  const { world } = session;
  const out = new Int32Array(world.credits.length * BOOST_STATS);
  if ((world.config.powers?.length ?? 0) === 0) return out;
  for (let p = 0; p < world.credits.length; p++) for (let b = 0; b < BOOST_STATS; b++) out[p * BOOST_STATS + b] = boostTicksLeft(world, p, b);
  return out;
}

/** The power effects at a point, ZONE_FIELDS numbers each, in cast order. */
function zonesOf(session: Session): Int32Array {
  const { world } = session;
  const zones = powerZones(world);
  const out = new Int32Array(zones.length * ZONE_FIELDS);
  zones.forEach((z, k) => out.set([z.player, z.power, z.x, z.y, z.endTick - world.tick, world.tick - z.startTick], k * ZONE_FIELDS));
  return out;
}

/** Every capture point, POINT_FIELDS numbers each. */
function pointsOf(session: Session): Int32Array {
  const { world } = session;
  const points = new Int32Array(world.pointCount * POINT_FIELDS);
  for (let k = 0; k < world.pointCount; k++) {
    const s = pointStatus(world, k);
    points.set([s.kind, s.tileX, s.tileY, s.owner, s.progress, s.needed, s.captor], k * POINT_FIELDS);
  }
  return points;
}

/** The research state of every upgrade for every player, upgrades numbers per player. */
function upgradesOf(session: Session): Uint8Array {
  const { world } = session;
  const count = world.config.upgrades?.length ?? 0;
  const states = new Uint8Array(world.credits.length * count);
  for (let p = 0; p < world.credits.length; p++) {
    for (let u = 0; u < count; u++) states[p * count + u] = researchState(world, p, u);
  }
  return states;
}

/** What each type costs each player now, types numbers per player. */
function unitCostsOf(session: Session): Int32Array {
  const { world } = session;
  const types = world.config.unitTypes.length;
  const costs = new Int32Array(world.credits.length * types);
  for (let p = 0; p < world.credits.length; p++) {
    for (let t = 0; t < types; t++) costs[p * types + t] = unitCost(world, p, t);
  }
  return costs;
}

/** The remembered structures of every player, MEMORY_FIELDS numbers each. */
function memoryOf(session: Session): Int32Array {
  const { world } = session;
  const lists = Array.from(world.credits, (_, player) => rememberedStructures(world, player));
  const memory = new Int32Array(lists.reduce((sum, list) => sum + list.length, 0) * MEMORY_FIELDS);
  let at = 0;
  lists.forEach((list, player) => {
    for (const m of list) {
      memory.set([player, m.entity, m.serial, m.typeIndex, m.owner, m.x, m.y, m.hp, m.constructionLeft], at);
      at += MEMORY_FIELDS;
    }
  });
  return memory;
}

function writeRow(snapshot: Snapshot, session: Session, i: number, row: number, rowOf: Int32Array): void {
  const { world } = session;
  snapshot.id[row] = i;
  snapshot.serial[row] = session.serial[i];
  snapshot.typeIndex[row] = world.typeIndex[i];
  snapshot.owner[row] = world.owner[i];
  snapshot.state[row] = world.state[i];
  snapshot.x[row] = world.x[i];
  snapshot.y[row] = world.y[i];
  snapshot.facing[row] = world.facing[i];
  snapshot.hp[row] = world.hp[i];
  snapshot.maxHp![row] = entityMaxHp(world, i);
  snapshot.air![row] = world.airState[i];
  snapshot.freePads![row] = freePads(world, i);
  snapshot.level![row] = entityLevel(world, i);
  snapshot.rally![row * 2] = world.rallyX[i];
  snapshot.rally![row * 2 + 1] = world.rallyY[i];
  writePath(snapshot.path!, world, session.serial, i, row);
  snapshot.targetRow[row] = targetRowOf(world.tick, i, entityTarget(world, i), rowOf);
  snapshot.constructionLeft[row] = world.constructionLeft[i];
  snapshot.cargo[row] = world.cargo[i];
  const length = productionQueueLength(world, i);
  snapshot.queueLength[row] = length;
  for (let slot = 0; slot < length; slot++) {
    snapshot.queueTypes[row * QUEUE_LIMIT + slot] = productionQueueEntry(world, i, slot);
  }
  snapshot.queueTicksLeft[row] = productionTicksLeft(world, i);
}

/** The simulation clears every target that points at a freed index, so a target is always a live row. */
function targetRowOf(tick: number, entity: number, target: number, rowOf: Int32Array): number {
  if (target === NO_ROW) return NO_ROW;
  const row = target < rowOf.length ? rowOf[target] : NO_ROW;
  if (row === NO_ROW) throw new Error(`snapshot at tick ${tick}: entity ${entity} targets entity ${target}, which is not alive`);
  return row;
}

/** The buffers of a snapshot, for the transfer list of postMessage. */
export function snapshotBuffers(snapshot: Snapshot): ArrayBuffer[] {
  const arrays = [
    snapshot.id,
    snapshot.serial,
    snapshot.typeIndex,
    snapshot.owner,
    snapshot.state,
    snapshot.x,
    snapshot.y,
    snapshot.facing,
    snapshot.hp,
    snapshot.targetRow,
    snapshot.constructionLeft,
    snapshot.cargo,
    snapshot.queueLength,
    snapshot.queueTypes,
    snapshot.queueTicksLeft,
    snapshot.credits,
    snapshot.rejected,
    snapshot.defeated,
    snapshot.resourceAmount,
    ...(snapshot.unitCosts === undefined ? [] : [snapshot.unitCosts]),
    ...(snapshot.upgrades === undefined ? [] : [snapshot.upgrades]),
    ...(snapshot.maxHp === undefined ? [] : [snapshot.maxHp]),
    ...(snapshot.air === undefined ? [] : [snapshot.air]),
    ...(snapshot.freePads === undefined ? [] : [snapshot.freePads]),
    ...(snapshot.level === undefined ? [] : [snapshot.level]),
    ...(snapshot.path === undefined ? [] : [snapshot.path]),
    snapshot.vision,
    snapshot.memory,
    snapshot.power,
    snapshot.points,
    ...(snapshot.superweapons === undefined ? [] : [snapshot.superweapons]),
    ...(snapshot.strikes === undefined ? [] : [snapshot.strikes]),
    ...(snapshot.ranks === undefined ? [] : [snapshot.ranks]),
    ...(snapshot.powers === undefined ? [] : [snapshot.powers]),
    ...(snapshot.boosts === undefined ? [] : [snapshot.boosts]),
    ...(snapshot.zones === undefined ? [] : [snapshot.zones]),
  ];
  return arrays.map((array) => {
    if (!(array.buffer instanceof ArrayBuffer)) throw new Error('snapshot arrays must use plain ArrayBuffers');
    return array.buffer;
  });
}
