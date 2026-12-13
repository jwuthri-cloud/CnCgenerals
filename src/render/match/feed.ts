// The units of the match as a UnitFeed, so that the unit parts of the benchmark draw them
// (contract: docs/spike/play-spec.md, section 11 "Feed"). Pure: no DOM and no Babylon.js at run time.
import { FP_ONE, type UnitTypeDef } from '../../sim/index.ts';
import { MATCH_DATA, MATCH_UNIT_TYPES } from '../../data/match-data.ts';
import type { Snapshot } from '../../play/protocol.ts';
import type { MatchView, Sight } from '../../play/types.ts';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_HARVESTER,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  type UnitFeed,
} from '../types.ts';

export type MatchFeed = UnitFeed & {
  /** Snapshot row of each feed entry. */
  readonly row: Int32Array;
};

/**
 * The built-in drawn shape of each unit type id of the match data, by its role: harvesters, rocket
 * infantry, other infantry, heavy vehicles (tanks), other vehicles (cars). Structures are drawn by
 * structures.ts, not through the feed.
 */
const KIND_BY_TYPE_ID: Readonly<Record<string, number>> = Object.fromEntries(
  MATCH_UNIT_TYPES.filter((type) => type.structure === undefined).map((type) => [type.id, builtInKind(type)]),
);

function builtInKind(type: UnitTypeDef): number {
  const armour = MATCH_DATA.armorClasses[type.armorClass];
  if (type.harvester !== undefined) return KIND_VEHICLE_HARVESTER;
  if (armour === 'infantry') return type.weapon !== null && MATCH_DATA.damageTypes[type.weapon.damageType] === 'rocket' ? KIND_INFANTRY_ROCKET : KIND_INFANTRY_RIFLE;
  return armour === 'heavy' ? KIND_VEHICLE_TANK : KIND_VEHICLE_SCOUT;
}

const FULL_HP = 255;
const RADIANS_PER_FACING = (2 * Math.PI) / 1024;
const NOT_DRAWN = -1;

/** The feed kind (KIND_*) of a unit type id, or undefined for a structure or an id the table does not list. */
export function kindOfTypeId(typeId: string): number | undefined {
  // Own keys only: an id such as "constructor" must not find a property of Object.prototype.
  return Object.hasOwn(KIND_BY_TYPE_ID, typeId) ? KIND_BY_TYPE_ID[typeId] : undefined;
}

/** Per type index: the feed kind, or NOT_DRAWN for a structure. Throws for a unit type that has no kind. */
function kindsOf(unitTypes: readonly UnitTypeDef[]): Int16Array {
  const kinds = new Int16Array(unitTypes.length);
  unitTypes.forEach((type, typeIndex) => {
    if (type.structure !== undefined) {
      kinds[typeIndex] = NOT_DRAWN;
      return;
    }
    const kind = kindOfTypeId(type.id);
    if (kind === undefined) throw new Error(`createMatchFeed: unit type "${type.id}" has no drawn kind`);
    kinds[typeIndex] = kind;
  });
  return kinds;
}

export function createMatchFeed(view: MatchView, sight: Sight, unitTypes: readonly UnitTypeDef[], capacity: number): MatchFeed {
  if (!Number.isInteger(capacity) || capacity < 1) throw new Error(`createMatchFeed: capacity must be a positive integer, got ${capacity}`);
  const kinds = kindsOf(unitTypes);
  const maxHp = unitTypes.map((type) => type.maxHp);

  const feed: MatchFeed = {
    capacity,
    count: 0,
    kind: new Uint8Array(capacity),
    owner: new Uint8Array(capacity),
    state: new Uint8Array(capacity),
    hp: new Uint8Array(capacity),
    prevX: new Float32Array(capacity),
    prevZ: new Float32Array(capacity),
    x: new Float32Array(capacity),
    z: new Float32Array(capacity),
    facing: new Float32Array(capacity),
    aim: new Float32Array(capacity),
    row: new Int32Array(capacity),
    update(nowMs: number): number {
      rebuild();
      return view.alpha(nowMs);
    },
  };

  function rebuild(): void {
    const latest = view.latest;
    feed.count = 0;
    if (latest === null) return;
    const previous = view.previous;
    for (let row = 0; row < latest.count; row++) {
      const kind = kinds[latest.typeIndex[row]];
      if (kind === NOT_DRAWN || sight.drawn[row] !== 1) continue;
      const entry = feed.count;
      if (entry >= capacity) throw new Error(`match feed: more than ${capacity} drawn units`);
      const x = latest.x[row] / FP_ONE;
      const z = latest.y[row] / FP_ONE;
      const previousRow = view.previousRow(row);
      const facing = latest.facing[row] * RADIANS_PER_FACING;
      feed.kind[entry] = kind;
      feed.owner[entry] = latest.owner[row];
      feed.state[entry] = latest.state[row];
      // The snapshot's max hit points carry the owner's upgrades (section 3.3).
      feed.hp[entry] = Math.max(1, Math.round((FULL_HP * latest.hp[row]) / (latest.maxHp?.[row] ?? maxHp[latest.typeIndex[row]])));
      feed.x[entry] = x;
      feed.z[entry] = z;
      // previousRow is -1 for a new entity, and always -1 when there is no previous snapshot.
      feed.prevX[entry] = previous !== null && previousRow >= 0 ? previous.x[previousRow] / FP_ONE : x;
      feed.prevZ[entry] = previous !== null && previousRow >= 0 ? previous.y[previousRow] / FP_ONE : z;
      feed.facing[entry] = facing;
      feed.aim[entry] = aimOf(latest, row, x, z, facing);
      feed.row[entry] = row;
      feed.count = entry + 1;
    }
  }

  return feed;
}

/** From the unit to its target in the snapshot; the facing when it has no target or stands on it. */
function aimOf(latest: Snapshot, row: number, x: number, z: number, facing: number): number {
  const target = latest.targetRow[row];
  if (target < 0) return facing;
  const dx = latest.x[target] / FP_ONE - x;
  const dz = latest.y[target] / FP_ONE - z;
  return dx === 0 && dz === 0 ? facing : Math.atan2(dz, dx);
}
