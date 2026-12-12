// Roles of the unit types, found from their definitions (structure, harvester, build,
// produces, weapon), never from their ids.
import type { UnitTypeDef } from '../sim/index.ts';

export type Roles = {
  readonly typeCount: number;
  readonly isStructure: Uint8Array;
  /** A unit (not a structure, not a harvester) with a weapon. */
  readonly isCombat: Uint8Array;
  readonly footprint: Int32Array; // tiles; 0 for a unit
  readonly speed: Int32Array; // fixed point per tick
  readonly isDropOff: Uint8Array;
  readonly cost: Int32Array; // build cost; 0 without a build block
  readonly requires: readonly (readonly number[])[];
  /** Per structure type: the trainable combat types it produces. */
  readonly trainsCombat: readonly (readonly number[])[];
  /** Per structure type: 1 when it produces the harvester type. */
  readonly trainsHarvester: Uint8Array;
  readonly harvesterType: number;
  /** The drop-off structure that trains harvesters; rebuilt when lost. */
  readonly headquartersType: number;
  /** Structures that train combat units, by prerequisite depth then type index. */
  readonly buildOrder: readonly number[];
  /** Per combat type: the position in buildOrder of its first producer; -1 for other types. */
  readonly category: Int32Array;
};

export function findRoles(types: readonly UnitTypeDef[]): Roles {
  const typeCount = types.length;
  const isStructure = new Uint8Array(typeCount);
  const isCombat = new Uint8Array(typeCount);
  const footprint = new Int32Array(typeCount);
  const speed = Int32Array.from(types, (def) => def.speed);
  const isDropOff = new Uint8Array(typeCount);
  const cost = new Int32Array(typeCount);
  for (let t = 0; t < typeCount; t++) {
    const def = types[t];
    if (def.structure !== undefined) {
      isStructure[t] = 1;
      footprint[t] = def.structure.footprint;
      isDropOff[t] = def.structure.dropOff ? 1 : 0;
    } else if (def.harvester === undefined && def.weapon !== null) {
      isCombat[t] = 1;
    }
    cost[t] = def.build?.cost ?? 0;
  }
  const requires = types.map((def) => def.build?.requires ?? []);
  const harvesterType = types.findIndex((def) => def.harvester !== undefined && def.build !== undefined);
  if (harvesterType < 0) throw new Error('computer player: the unit types have no trainable harvester');

  const trainsCombat = types.map((def) =>
    (def.structure?.produces ?? []).filter((p) => isCombat[p] === 1 && types[p].build !== undefined),
  );
  const trainsHarvester = new Uint8Array(typeCount);
  for (let t = 0; t < typeCount; t++) {
    if (types[t].structure?.produces.includes(harvesterType) === true) trainsHarvester[t] = 1;
  }
  const headquartersType = types.findIndex(
    (def, t) => def.structure?.dropOff === true && trainsHarvester[t] === 1 && def.build !== undefined,
  );
  if (headquartersType < 0) {
    throw new Error('computer player: no buildable drop-off structure trains the harvester type');
  }

  const depth = requirementDepths(types);
  const buildOrder: number[] = [];
  for (let t = 0; t < typeCount; t++) {
    if (t !== headquartersType && types[t].build !== undefined && trainsCombat[t].length > 0) buildOrder.push(t);
  }
  if (buildOrder.length === 0) throw new Error('computer player: no buildable structure trains combat units');
  buildOrder.sort((a, b) => depth[a] - depth[b] || a - b);

  const category = new Int32Array(typeCount).fill(-1);
  for (let k = buildOrder.length - 1; k >= 0; k--) {
    for (const t of trainsCombat[buildOrder[k]]) category[t] = k;
  }
  return {
    typeCount,
    isStructure,
    isCombat,
    footprint,
    speed,
    isDropOff,
    cost,
    requires,
    trainsCombat,
    trainsHarvester,
    harvesterType,
    headquartersType,
    buildOrder,
    category,
  };
}

/** Length of the longest prerequisite chain of each type; throws on a cycle. */
function requirementDepths(types: readonly UnitTypeDef[]): Int32Array {
  const UNKNOWN = -1;
  const VISITING = -2;
  const depth = new Int32Array(types.length).fill(UNKNOWN);
  const visit = (t: number): number => {
    if (depth[t] === VISITING) throw new Error(`computer player: the build requirements of type ${types[t].id} form a cycle`);
    if (depth[t] !== UNKNOWN) return depth[t];
    depth[t] = VISITING;
    let longest = 0;
    for (const r of types[t].build?.requires ?? []) longest = Math.max(longest, visit(r) + 1);
    depth[t] = longest;
    return longest;
  };
  for (let t = 0; t < types.length; t++) visit(t);
  return depth;
}
