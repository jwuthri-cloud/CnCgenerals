// Public data types of the simulation (contract section 4).

export type MapData = {
  width: number; // tiles
  height: number; // tiles
  passable: Uint8Array; // length width*height, row-major, 1 = ground units may enter
};

export type WeaponDef = {
  damage: number; // hit points per shot before armor
  damageType: number; // row index into armorTable
  targets: number; // bit mask of the armor classes it may target (bit a = class a), at least one bit
  range: number; // fixed point
  cooldownTicks: number; // ticks between shots, at least 1
};

/** Present on a type that is a structure (match contract, docs/spike/match-spec.md, section 4). */
export type StructureDef = {
  footprint: number; // side of the square footprint, in tiles
  dropOff: boolean; // harvesters unload here
  produces: readonly number[]; // type indices this structure can train
};

/** Present on a type that gathers resources. */
export type HarvesterDef = {
  capacity: number; // credits carried per trip
  gatherTicks: number; // ticks to fill up at a resource node
};

/** Present on a type that a player can build (structure) or train (unit). */
export type BuildDef = {
  cost: number; // credits, paid when the command runs
  ticks: number; // construction or training time
  requires: readonly number[]; // type indices of structures the player must own, complete
};

export type UnitTypeDef = {
  id: string; // unique name, for tools only
  armorClass: number; // column index into armorTable
  maxHp: number;
  radius: number; // fixed point, body radius for separation; for a structure: half the footprint side
  speed: number; // fixed point per tick; 0 for a structure
  sight: number; // fixed point, also the acquire range
  weapon: WeaponDef | null;
  structure?: StructureDef;
  harvester?: HarvesterDef;
  build?: BuildDef;
};

/** A resource node: a tile that harvesters gather credits from. It is not an entity and blocks nothing. */
export type ResourceNode = {
  tileX: number;
  tileY: number;
  amount: number; // credits left
};

export type SimConfig = {
  seed: number; // unsigned 32-bit
  map: MapData;
  unitTypes: readonly UnitTypeDef[];
  armorTable: readonly (readonly number[])[]; // [damageType][armorClass] -> percent
  playerTeams: readonly number[]; // team id per player; same team = allies
  maxEntities?: number; // default 8192
  resources?: readonly ResourceNode[]; // default: none
  startCredits?: number; // credits of every player at tick 0; default 0
  maxUnitsPerPlayer?: number; // cap on live plus queued non-structure entities per player; default: no cap
};

export type CommandType = 'move' | 'attackMove' | 'stop';

/** An order for units. */
export type Command = {
  tick: number; // tick at which the command runs; must be >= world.tick
  player: number;
  seq: number; // per-player sequence number, for a total order
  type: CommandType;
  units: readonly number[]; // entity indices; dead or foreign units are ignored
  x: number; // fixed point goal (ignored for 'stop')
  y: number;
};

/** Places a structure; (tileX, tileY) is the top-left tile of its footprint. */
export type BuildCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'build';
  typeIndex: number;
  tileX: number;
  tileY: number;
};

/** Adds one unit of `typeIndex` to the production queue of `structure` (an entity index). */
export type TrainCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'train';
  structure: number;
  typeIndex: number;
};

export type AnyCommand = Command | BuildCommand | TrainCommand;

/** An enemy structure as a player last saw it (milestone-1 section 3.8, vision.ts). */
export type StructureMemory = {
  readonly entity: number; // entity index
  readonly serial: number; // entitySerials of the index when seen
  readonly typeIndex: number;
  readonly owner: number;
  readonly x: number; // fixed point centre
  readonly y: number;
  readonly hp: number; // last known hit points
  readonly constructionLeft: number;
};

/** Why a build command would fail now: the first failed check of match-spec section 4.4, in that order. */
export type BuildRefusal = 'defeated' | 'not-buildable' | 'requires' | 'credits' | 'placement';

/** Why a train command would fail now: the first failed check of match-spec section 4.5, in that order. */
export type TrainRefusal = 'defeated' | 'structure' | 'not-produced' | 'requires' | 'credits' | 'queue-full' | 'unit-cap';

export type World = {
  readonly config: SimConfig;
  tick: number;
  readonly capacity: number;
  highWater: number; // indices >= highWater were never used
  // structure of arrays, index = entity index
  readonly alive: Uint8Array;
  readonly typeIndex: Uint16Array;
  readonly owner: Uint8Array;
  readonly x: Int32Array;
  readonly y: Int32Array;
  readonly facing: Uint16Array;
  readonly hp: Int32Array;
  readonly state: Uint8Array; // one of the STATE_* constants
  // Match state (docs/spike/match-spec.md, section 3).
  readonly credits: Int32Array; // per player
  readonly defeated: Uint8Array; // per player; 1 = defeated
  readonly rejected: Int32Array; // per player; build and train commands that failed their checks
  readonly constructionLeft: Int32Array; // per entity; ticks until a structure is complete, 0 = complete or not a structure
  readonly cargo: Int32Array; // per entity; credits a harvester carries
  readonly resourceCount: number;
  readonly resourceTileX: Int32Array; // per resource node
  readonly resourceTileY: Int32Array;
  readonly resourceAmount: Int32Array; // credits left; 0 = empty
  // further fields are private to the simulation
};
