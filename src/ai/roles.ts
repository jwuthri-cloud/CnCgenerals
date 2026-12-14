// Roles of the unit types, found from their definitions (structure, harvester, build,
// produces, weapon, repair), never from their ids; the player's own start types, build order
// and army mix come from its faction's data (milestone-1 section 3.8, rule 3).
import type { UnitTypeDef } from '../sim/index.ts';

/** The computer player's part of a faction's data. Type fields are type indices. */
export type FactionPlan = {
  readonly startStructure: number; // the headquarters: a drop-off that trains the harvester
  readonly startHarvester: number;
  /** Structures to build, in order. */
  readonly buildOrder: readonly number[];
  /** Per type index: how often the army trains the type (0 = never). */
  readonly armyWeight: readonly number[];
  /** A structure or unit with supply that the player adds for power (rule 4); -1 without a power layer. */
  readonly powerSource: number;
  /** The defence built once the build order is complete, and how many; -1 and 0 for none. */
  readonly defence: number;
  readonly defenceCount: number;
  /** The tech building (in the build order) and the upgrades it researches, in the order to research them. */
  readonly tech: number;
  readonly upgradeOrder: readonly number[];
  /** The income building, built up to incomeCount times once the build order is complete. */
  readonly income: number;
  readonly incomeCount: number;
  /** The superweapon structure (section 3.6), built after the income buildings; -1 for none. */
  readonly superweapon: number;
  /** The rank powers to buy, in order (indices of config.powers, section 3.4); none when absent. */
  readonly powerOrder?: readonly number[];
};

export type Roles = {
  readonly typeCount: number;
  readonly isStructure: Uint8Array;
  /** A unit (not a structure, not a harvester) of the army: with a weapon or a repair block. */
  readonly isCombat: Uint8Array;
  /** A combat unit that is not a vehicle: it may capture points (milestone-1 section 3.7). */
  readonly isInfantry: Uint8Array;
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
  /** Structures to build, in the faction's order. */
  readonly buildOrder: readonly number[];
  /** Per type: the faction's army weight. */
  readonly armyWeight: readonly number[];
  /** Per combat type: the position in buildOrder of its first producer; -1 for other types. */
  readonly category: Int32Array;
  /** Supply (> 0) or demand (< 0) per type. */
  readonly power: Int32Array;
  readonly powerSource: number;
  /** Per structure type: 1 when it produces the power source (a unit). */
  readonly trainsPower: Uint8Array;
  /** The largest demand of a structure the player builds: the margin of rule 4 ("one consumer"). */
  readonly powerMargin: number;
  readonly defence: number;
  readonly defenceCount: number;
  readonly tech: number;
  readonly upgradeOrder: readonly number[];
  readonly income: number;
  readonly incomeCount: number;
  /** 1 for a structure that stands on an oil seep. */
  readonly onSeep: Uint8Array;
  /** Per type: a jet's clip (section 3.5); 0 for every other type. */
  readonly clip: Int32Array;
  readonly superweapon: number;
};

export function findRoles(types: readonly UnitTypeDef[], plan: FactionPlan): Roles {
  const typeCount = types.length;
  const isStructure = new Uint8Array(typeCount);
  const isCombat = new Uint8Array(typeCount);
  const isInfantry = new Uint8Array(typeCount);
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
    } else if (def.harvester === undefined && (def.weapon !== null || def.repair !== undefined)) {
      isCombat[t] = 1;
      if (def.vehicle !== true) isInfantry[t] = 1;
    }
    cost[t] = def.build?.cost ?? 0;
  }
  const requires = types.map((def) => def.build?.requires ?? []);
  const harvesterType = plan.startHarvester;
  const headquartersType = plan.startStructure;
  if (types[harvesterType]?.harvester === undefined || types[harvesterType].build === undefined) {
    throw new Error('computer player: the faction plan names no trainable harvester');
  }
  if (types[headquartersType]?.structure?.dropOff !== true || types[headquartersType].build === undefined) {
    throw new Error('computer player: the faction plan names no buildable drop-off headquarters');
  }
  if (plan.armyWeight.length !== typeCount) throw new Error(`computer player: ${plan.armyWeight.length} army weights for ${typeCount} types`);

  const trainsCombat = types.map((def) =>
    (def.structure?.produces ?? []).filter((p) => isCombat[p] === 1 && types[p].build !== undefined && plan.armyWeight[p] > 0),
  );
  const trainsHarvester = new Uint8Array(typeCount);
  for (let t = 0; t < typeCount; t++) {
    if (types[t].structure?.produces.includes(harvesterType) === true) trainsHarvester[t] = 1;
  }
  const buildOrder = plan.buildOrder.slice();
  if (buildOrder.length === 0) throw new Error('computer player: the faction plan builds no structure');
  for (const t of buildOrder) {
    if (types[t]?.structure === undefined || types[t].build === undefined) throw new Error(`computer player: build order type ${t} is not a buildable structure`);
  }
  const power = Int32Array.from(types, (def) => def.power ?? 0);
  if (plan.powerSource !== -1 && !(power[plan.powerSource] > 0 && types[plan.powerSource].build !== undefined)) {
    throw new Error(`computer player: power source type ${plan.powerSource} does not supply power`);
  }
  if (plan.defence !== -1 && (types[plan.defence]?.structure === undefined || types[plan.defence].build === undefined)) {
    throw new Error(`computer player: defence type ${plan.defence} is not a buildable structure`);
  }
  if (types[plan.income]?.structure?.income === undefined || types[plan.income].build === undefined) {
    throw new Error(`computer player: income type ${plan.income} is not a buildable income building`);
  }
  if (types[plan.tech]?.structure === undefined || !buildOrder.includes(plan.tech)) {
    throw new Error(`computer player: tech type ${plan.tech} is not a structure of the build order`);
  }
  if (plan.superweapon !== -1 && (types[plan.superweapon]?.structure?.superweapon === undefined || types[plan.superweapon].build === undefined)) {
    throw new Error(`computer player: superweapon type ${plan.superweapon} is not a buildable superweapon`);
  }
  const trainsPower = new Uint8Array(typeCount);
  for (let t = 0; t < typeCount; t++) {
    if (plan.powerSource !== -1 && types[t].structure?.produces.includes(plan.powerSource) === true) trainsPower[t] = 1;
  }
  let powerMargin = 0;
  for (const t of plan.defence === -1 ? buildOrder : [...buildOrder, plan.defence]) powerMargin = Math.max(powerMargin, -power[t]);
  const category = new Int32Array(typeCount).fill(-1);
  for (let k = buildOrder.length - 1; k >= 0; k--) {
    for (const t of trainsCombat[buildOrder[k]]) category[t] = k;
  }
  return {
    typeCount,
    isStructure,
    isCombat,
    isInfantry,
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
    armyWeight: plan.armyWeight,
    category,
    power,
    powerSource: plan.powerSource,
    trainsPower,
    powerMargin,
    defence: plan.defence,
    defenceCount: plan.defenceCount,
    tech: plan.tech,
    upgradeOrder: plan.upgradeOrder,
    income: plan.income,
    incomeCount: plan.incomeCount,
    onSeep: Uint8Array.from(types, (def) => (def.structure?.income?.onSeep === true ? 1 : 0)),
    clip: Int32Array.from(types, (def) => (def.air?.jet === true ? def.air.clip : 0)),
    superweapon: plan.superweapon,
  };
}
