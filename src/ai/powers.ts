// Rank powers of the computer player (milestone-1 section 3.4). It buys the powers of its plan in
// order as command points come, and uses each one when it is ready and worth it. Aimed powers pick
// their point by a grid search over what the player knows (units it sees now, structures it sees
// or remembers, section 3.8 rule 1); a point the player does not know is never chosen.
import {
  BOOST_HARVEST,
  BOOST_PRODUCTION,
  BOOST_RAID,
  BOOST_REACH,
  BOOST_SPEED,
  FP_ONE,
  FP_SHIFT,
  POWER_AIR_COVER,
  POWER_BOOST,
  POWER_HEAL,
  POWER_JAM,
  POWER_PROMOTE,
  POWER_SCOUT,
  POWER_SMOKE,
  POWER_STRIKE,
  buyRefusal,
  castRefusal,
  commandPoints,
  entityLevel,
  entityMaxHp,
  isFarPoint,
  ownsPower,
  powerCooldown,
  seesEntity,
} from '../sim/index.ts';
import type { BuyPowerCommand, CastCommand, PowerDef, World } from '../sim/index.ts';
import type { WorldScan } from './scan.ts';

/** A command without its seq: the brain numbers it. */
export type PowerCommand = Omit<BuyPowerCommand, 'seq'> | Omit<CastCommand, 'seq'>;

/** What the brain tells the power rules about this think. */
export type PowerContext = {
  readonly world: World;
  readonly player: number;
  readonly order: readonly number[];
  readonly scan: WorldScan;
  readonly attacking: boolean;
  /** Centre of the enemy start, the scout's goal. */
  readonly enemyX: number;
  readonly enemyY: number;
};

// The grid of the search: candidate points are the centres of the cells that hold a known enemy.
// An odd number of tiles, so a cell's centre is a tile's centre, never a tile boundary.
const GRID_CELL = 3 * FP_ONE;
// Least worth (summed cost of what a point reaches) for each aimed power to be used.
const STRIKE_MIN_SCORE = 900;
const JAM_MIN_SCORE = 1500;
const AIR_COVER_MIN_SCORE = 1200;
// A jam or smoke helps a fight: an own combat unit must be within this distance of the point beyond the radius.
const FIGHT_REACH = 4 * FP_ONE;
// A heal is worth it once the own units in reach miss this many hit points together.
const HEAL_MIN_MISSING = 600;
// Production boost: worth it with this many entries in the queues.
const RUSH_MIN_QUEUED = 3;
// Harvest boost: worth it with this many harvesters.
const DOUBLE_SHIFT_MIN_HARVESTERS = 3;
// Field Promotion waits for this many promotable units.
const PROMOTE_MIN_UNITS = 3;
const MAX_LEVEL = 3;

/** One think: buy the next power of the order, then use every owned power that is ready and worth it, in power order. */
export function usePowers(context: PowerContext, emit: (command: PowerCommand) => void): void {
  const { world, player } = context;
  const powers = world.config.powers;
  if (powers === undefined || powers.length === 0) return;
  const tick = world.tick;
  if (commandPoints(world, player) > 0) {
    for (const power of context.order) {
      if (ownsPower(world, player, power)) continue;
      if (buyRefusal(world, player, power) === null) emit({ tick, player, type: 'buyPower', power });
      break;
    }
  }
  for (let power = 0; power < powers.length; power++) {
    if (!ownsPower(world, player, power) || powerCooldown(world, player, power) > 0) continue;
    const cast = planCast(context, power, powers[power]);
    if (cast === null) continue;
    if (castRefusal(world, player, power, cast.x, cast.y, cast.units) !== null) continue;
    emit({ tick, player, type: 'cast', power, x: cast.x, y: cast.y, units: cast.units });
  }
}

type Cast = { x: number; y: number; units: number[] };
const NO_UNITS: number[] = [];

/** Where and on what to use the power now, or null when it is not worth it. */
function planCast(context: PowerContext, power: number, def: PowerDef): Cast | null {
  const { scan, attacking } = context;
  switch (def.kind) {
    case POWER_STRIKE:
      return bestEnemyPoint(context, power, def.radius, STRIKE_MIN_SCORE, false);
    case POWER_JAM:
      return bestEnemyPoint(context, power, def.radius, JAM_MIN_SCORE, true);
    case POWER_AIR_COVER:
      return bestEnemyPoint(context, power, FIGHT_REACH, AIR_COVER_MIN_SCORE, false);
    case POWER_SCOUT:
      return { x: context.enemyX, y: context.enemyY, units: NO_UNITS };
    case POWER_SMOKE:
      return attacking && scan.enemyCombatCount > 0 && scan.combatCount > 0 ? armyPoint(context, power) : null;
    case POWER_HEAL:
      return healPoint(context, power, def.radius);
    case POWER_PROMOTE:
      return promotion(context, def.count);
    case POWER_BOOST:
      return boostWorthIt(context, def.stat) ? { x: 0, y: 0, units: NO_UNITS } : null;
    default:
      // Credits and spawns are worth it whenever they are ready.
      return { x: 0, y: 0, units: NO_UNITS };
  }
}

function boostWorthIt(context: PowerContext, stat: number): boolean {
  const { scan, attacking } = context;
  if (stat === BOOST_SPEED || stat === BOOST_RAID) return attacking;
  if (stat === BOOST_REACH) return scan.enemyCombatCount > 0 && scan.combatCount > 0;
  if (stat === BOOST_PRODUCTION) return scan.queued >= RUSH_MIN_QUEUED;
  if (stat === BOOST_HARVEST) return scan.harvesters >= DOUBLE_SHIFT_MIN_HARVESTERS;
  return true; // survey
}

/** The known enemies: units seen now, structures seen now or remembered (where last seen); with `armedOnly` only those with a weapon. */
function knownEnemies(context: PowerContext, armedOnly: boolean): { x: number[]; y: number[]; cost: number[]; edge: number[] } {
  const { world, player, scan } = context;
  const types = world.config.unitTypes;
  const teams = world.config.playerTeams;
  const out = { x: [] as number[], y: [] as number[], cost: [] as number[], edge: [] as number[] };
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || teams[world.owner[i]] === teams[player]) continue;
    const type = types[world.typeIndex[i]];
    if (type.structure !== undefined || (armedOnly && type.weapon === null) || !seesEntity(world, player, i)) continue;
    out.x.push(world.x[i]);
    out.y.push(world.y[i]);
    out.cost.push(type.build?.cost ?? 0);
    out.edge.push(0);
  }
  for (const m of scan.enemyStructures) {
    const type = types[m.typeIndex];
    if (armedOnly && type.weapon === null) continue;
    out.x.push(m.x);
    out.y.push(m.y);
    out.cost.push(type.build?.cost ?? 0);
    out.edge.push(type.radius);
  }
  return out;
}

/**
 * The grid search: each cell of GRID_CELL that holds a known enemy gives its centre as a candidate (cells
 * from the near corner on the near half of the map, from the far corner on the far half);
 * a candidate scores the summed cost of the known enemies within `radius` of it (to a structure's
 * edge). The best candidate that the player may target (castRefusal) and that reaches minScore
 * wins; ties go to the first. With `nearFight`, an own combat unit must be near the point.
 */
function bestEnemyPoint(context: PowerContext, power: number, radius: number, minScore: number, nearFight: boolean): Cast | null {
  const { world, player } = context;
  const known = knownEnemies(context, power >= 0 && world.config.powers![power].kind === POWER_JAM);
  const width = world.config.map.width << FP_SHIFT;
  const height = world.config.map.height << FP_SHIFT;
  // The cells are laid from the near corner on the near half and from the far corner on the far half,
  // so the half turn of what the player knows gives the half turn of the candidates.
  const triedX: number[] = [];
  const triedY: number[] = [];
  let bestX = 0;
  let bestY = 0;
  let bestScore = 0;
  for (let k = 0; k < known.x.length; k++) {
    const far = isFarPoint(known.x[k], known.y[k], world.config.map.width, world.config.map.height);
    const cx = far ? width - cellCentre(width - known.x[k], width) : cellCentre(known.x[k], width);
    const cy = far ? height - cellCentre(height - known.y[k], height) : cellCentre(known.y[k], height);
    let seen = false;
    for (let t = 0; t < triedX.length && !seen; t++) seen = triedX[t] === cx && triedY[t] === cy;
    if (seen) continue;
    triedX.push(cx);
    triedY.push(cy);
    let score = 0;
    for (let e = 0; e < known.x.length; e++) {
      const r = radius + known.edge[e];
      const dx = known.x[e] - cx;
      const dy = known.y[e] - cy;
      if (dx * dx + dy * dy <= r * r) score += known.cost[e];
    }
    if (score < minScore || score <= bestScore) continue;
    if (nearFight && !ownCombatNear(context, cx, cy, radius + FIGHT_REACH)) continue;
    if (castRefusal(world, player, power, cx, cy, NO_UNITS) !== null) continue;
    bestX = cx;
    bestY = cy;
    bestScore = score;
  }
  return bestScore === 0 ? null : { x: bestX, y: bestY, units: NO_UNITS };
}

/** The centre of the GRID_CELL cell that holds coordinate p, kept inside an axis of `length`. */
function cellCentre(p: number, length: number): number {
  return Math.min(length - 1, Math.floor(p / GRID_CELL) * GRID_CELL + (GRID_CELL >> 1));
}

function ownCombatNear(context: PowerContext, x: number, y: number, reach: number): boolean {
  const { world, scan } = context;
  for (let k = 0; k < scan.combatCount; k++) {
    const i = scan.combat[k];
    const dx = world.x[i] - x;
    const dy = world.y[i] - y;
    if (dx * dx + dy * dy <= reach * reach) return true;
  }
  return false;
}

/** The mean position of the own combat units (as the brain's staging mean), when the player may aim there. */
function armyPoint(context: PowerContext, power: number): Cast | null {
  const { world, player, scan } = context;
  // Rounded toward the map centre, so the half turn of an army gives the half turn of its point.
  const cx = (world.config.map.width * FP_ONE) >> 1;
  const cy = (world.config.map.height * FP_ONE) >> 1;
  const x = cx + Math.trunc((scan.armySumX - scan.combatCount * cx) / scan.combatCount);
  const y = cy + Math.trunc((scan.armySumY - scan.combatCount * cy) / scan.combatCount);
  return castRefusal(world, player, power, x, y, NO_UNITS) === null ? { x, y, units: NO_UNITS } : null;
}

/** The own damaged combat unit around which the own units within the radius miss the most hit points (at least HEAL_MIN_MISSING). */
function healPoint(context: PowerContext, power: number, radius: number): Cast | null {
  const { world, player, scan } = context;
  let best = -1;
  let bestMissing = HEAL_MIN_MISSING - 1;
  for (let k = 0; k < scan.combatCount; k++) {
    const c = scan.combat[k];
    if (world.hp[c] >= entityMaxHp(world, c)) continue;
    let missing = 0;
    for (let m = 0; m < scan.combatCount; m++) {
      const i = scan.combat[m];
      const dx = world.x[i] - world.x[c];
      const dy = world.y[i] - world.y[c];
      if (dx * dx + dy * dy <= radius * radius) missing += entityMaxHp(world, i) - world.hp[i];
    }
    if (missing > bestMissing && castRefusal(world, player, power, world.x[c], world.y[c], NO_UNITS) === null) {
      best = c;
      bestMissing = missing;
    }
  }
  return best === -1 ? null : { x: world.x[best], y: world.y[best], units: NO_UNITS };
}

/** The `count` most costly own combat units below the top level (ties to the lower index), once there are PROMOTE_MIN_UNITS. */
function promotion(context: PowerContext, count: number): Cast | null {
  const { world, scan } = context;
  const types = world.config.unitTypes;
  const units: number[] = [];
  for (let k = 0; k < scan.combatCount; k++) {
    const i = scan.combat[k];
    if (entityLevel(world, i) < MAX_LEVEL && types[world.typeIndex[i]].weapon !== null) units.push(i);
  }
  if (units.length < PROMOTE_MIN_UNITS) return null;
  const cost = (i: number) => types[world.typeIndex[i]].build?.cost ?? 0;
  units.sort((a, b) => cost(b) - cost(a) || a - b);
  return { x: 0, y: 0, units: units.slice(0, count) };
}

