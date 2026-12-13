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
  minRange?: number; // fixed point; no shot at a target nearer than this (to its edge); default 0
  splash?: number; // fixed point; a hit also hits every non-own entity within this of the victim; default 0
  indirect?: boolean; // acquires any enemy its owner sees now within weapon range, not only within sight
};

/** Present on a type that is a structure (match contract, docs/spike/match-spec.md, section 4). */
export type StructureDef = {
  footprint: number; // side of the square footprint, in tiles
  dropOff: boolean; // harvesters unload here
  produces: readonly number[]; // type indices this structure can train
  survival?: boolean; // counts for survival (milestone-1 section 3.9); default true
  powered?: boolean; // its weapon fires only while its owner's power is on (section 3.1); default false
};

/** Present on a unit that repairs own vehicles near it (Repair Truck, Recovery Crew). */
export type RepairDef = {
  range: number; // fixed point, centre to centre
  hpPerSecond: number; // hit points per second for each repaired vehicle
  single: boolean; // true: only the nearest damaged vehicle; false: every one in range
};

/**
 * The mechanisms of one faction (milestone-1 section 2.1) as integers; 0 turns one off. A player's
 * faction is SimConfig.playerFactions[player].
 */
export type FactionDef = {
  learningEvery: number; // production learning: each `learningEvery` units of one type trained ...
  learningPercent: number; // ... cut that type's cost by this percent ...
  learningMaxPercent: number; // ... down to this percent off
  fieldRepairCapPercent: number; // units out of combat heal up to this percent of max hit points ...
  fieldRepairDelayTicks: number; // ... once they have neither fired nor been hit for this long ...
  fieldRepairPercentPerSecond: number; // ... by this percent of max hit points per second (at least 1)
  refundPercent: number; // a destroyed vehicle returns this percent of its cost
  sharedXpPercent: number; // kill XP: other own armed units near the victim gain this percent of it ...
  sharedXpRadius: number; // ... within this distance (fixed point) of the victim
  powerGraceTicks: number; // power (section 3.1): a deficit has no effect for this many ticks
  powerSurplusPercent: number; // supply at this percent of demand or more (supply > 0) ...
  powerSurplusSpeed: number; // ... gives this production speed percent instead of 100; 0 = no surplus rule
  powerParkTicks: number; // a unit with power supplies only after standing still this many ticks
  contractsPercent: number; // capture point income pays this percent more (USA Contracts, section 3.7)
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
  faction?: number; // index into SimConfig.factions; only a player of that faction may build it
  /**
   * Power (section 3.1): a structure gives this supply (> 0) or demand (< 0) while complete; a unit
   * gives this supply (> 0 only) after standing still for its faction's powerParkTicks. Default 0.
   */
  power?: number;
  vehicle?: boolean; // a vehicle: repaired by repair units, refunded by recovery
  repair?: RepairDef;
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

/** A capture point (milestone-1 section 3.7): a map object on one tile; it blocks nothing but structures. */
export type CapturePoint = {
  kind: number; // POINT_PUMP or POINT_RADAR
  tileX: number;
  tileY: number;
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
  factions?: readonly FactionDef[]; // with playerFactions; default: no faction mechanisms
  playerFactions?: readonly number[]; // faction index per player
  capturePoints?: readonly CapturePoint[]; // default: none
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

/** Orders infantry units to capture point `point` (an index into config.capturePoints); other units ignore it. */
export type CaptureCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'capture';
  units: readonly number[];
  point: number;
};

export type AnyCommand = Command | BuildCommand | TrainCommand | CaptureCommand;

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
  readonly xp: Int32Array; // per entity; experience from kills (milestone-1 section 3.4)
  // Power (milestone-1 section 3.1, power.ts), per player, as of the last power step.
  readonly powerSupply: Int32Array;
  readonly powerDemand: Int32Array;
  readonly powerDeficitTicks: Int32Array; // ticks in a row with supply below demand; 0 when normal
  // Capture points (milestone-1 section 3.7, capture.ts), per point in config order.
  readonly pointCount: number;
  readonly pointOwner: Int32Array; // player, or NEUTRAL (-1)
  readonly pointProgress: Int32Array; // capture ticks so far of the current captor
  readonly pointCaptor: Int32Array; // entity index of the unit capturing it now, or NO_ENTITY
  readonly capturePoint: Int32Array; // per entity: the point it is ordered to capture, or NO_POINT (-1)
  // further fields are private to the simulation
};
