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
  income?: IncomeDef; // an income building (section 3.10)
  researches?: readonly number[]; // a tech building: indices into config.upgrades it researches (section 3.3)
  pads?: number; // an air building: jet pads (section 3.5); each jet it trains owns one; default 0
  superweapon?: SuperweaponDef; // a superweapon (section 3.6); at most one per player
};

/**
 * Present on an aircraft (milestone-1 section 3.5): it flies in a straight line on the air layer,
 * ignores blocked tiles and ground units, and is pushed apart only by other aircraft. A helicopter
 * hovers and has unlimited ammunition. A jet has a clip of `clip` shots; when it is empty, or its
 * target is gone after a shot, the jet flies home to its pad and rearms there: rearmTicks for a full
 * clip. A jet with `runSpacing` drops its clip as bombs along a line (a bomb run): an attack-move
 * starts the run at the order's point, heading away from the jet, one bomb every runSpacing.
 */
export type AirDef = {
  jet: boolean;
  clip: number; // a jet: shots or bombs per sortie (at least 1); a helicopter: 0
  rearmTicks: number; // a jet: ticks on the pad to refill an empty clip (at least 1); a helicopter: 0
  runSpacing: number; // fixed point; > 0 only for a jet whose clip is a bomb run
};

/**
 * A superweapon (milestone-1 section 3.6). It charges for firstTicks after it is placed (counting
 * only while it is complete and its owner's power is on), then rechargeTicks after each use. A use
 * targets a point; after warningTicks it fires `shots` shots, intervalTicks apart. Aim SW_AIM_POINT:
 * each shot hits every enemy entity whose armour class `targets` allows within `radius` of its
 * point (the target, or a seeded point within `spread` of it). SW_AIM_UNIT: each shot hits one
 * seeded enemy unit (not a structure) within `spread` of the target. SW_AIM_REINFORCE: the target
 * is an own complete structure of an `anchors` type, and `units` appear next to it.
 */
export type SuperweaponDef = {
  firstTicks: number;
  rechargeTicks: number;
  warningTicks: number;
  aim: number; // SW_AIM_POINT, SW_AIM_UNIT or SW_AIM_REINFORCE
  shots: number;
  intervalTicks: number;
  damage: number;
  damageType: number;
  targets: number; // armour class bit mask
  radius: number; // fixed point
  spread: number; // fixed point
  units: readonly number[]; // type indices (reinforce)
  anchors: readonly number[]; // structure type indices (reinforce)
};

/** An income building (milestone-1 section 3.10): pays its owner every INCOME_TICKS while complete. */
export type IncomeDef = {
  credits: number; // per payment, before the owner's contracts bonus
  perMinute: number; // added to each payment for every full minute since completion ...
  cap: number; // ... up to this payment (credits when perMinute is 0)
  bountyPercent: number; // while complete: its owner gets this percent of the cost of each enemy unit it destroys
  onSeep: boolean; // only on an oil seep, and only it may stand on one
};

/**
 * A player-wide upgrade (milestone-1 section 3.3): researched once in a tech building, it changes
 * one number. Per-type stats add to the bonus channel of its `types`: maxHp, damage and speed in
 * percent (final = base * (100 + sum) / 100, truncated), range and sight in fixed point, power in
 * supply. Player stats: harvest (percent more credits per harvester delivery) and repairCap
 * (percent points on the field repair cap).
 */
export type UpgradeDef = {
  id: string; // unique name, for tools only
  cost: number;
  ticks: number;
  stat: UpgradeStat;
  amount: number;
  types: readonly number[]; // type indices it changes; empty for a player stat
};

export type UpgradeStat = 'max_hp' | 'damage' | 'speed' | 'range' | 'sight' | 'power' | 'harvest' | 'repair_cap';

/**
 * A rank power (milestone-1 section 3.4). A player of `faction` buys it with one command point once
 * its rank is at least `rank`; it is ready at once, and after each use it cools down for
 * cooldownTicks (the player's cooldown, not a building's). `kind` is a POWER_* constant; the fields
 * a kind does not use are 0 (or empty):
 * - POWER_CREDITS: `amount` credits at once.
 * - POWER_STRIKE: after delayTicks, `damage` of `damageType` to every enemy entity of an armour class in
 *   `targets` within `radius` of the point (to a structure's edge).
 * - POWER_BOOST: boost `stat` (a BOOST_* constant) by `amount` for durationTicks.
 * - POWER_SPAWN: `units` appear on the exit tiles of the player's first complete `anchor` structure (the Headquarters).
 * - POWER_SCOUT: `units` take off from that structure, fly to the point, stay durationTicks there, then leave.
 * - POWER_AIR_COVER: `units` appear over the point and guard it for durationTicks, then leave.
 * - POWER_JAM: enemy armed entities within `radius` of the point cannot fire for durationTicks.
 * - POWER_PROMOTE: the first `count` listed own armed units below the top level gain one level.
 * - POWER_SMOKE: for durationTicks the tiles within `radius` are never seen now by the caster's
 *   enemies, and an enemy outside cannot target an entity of the caster's team inside.
 * - POWER_HEAL: own units within `radius` regain `amount` percent of max HP over durationTicks, one
 *   pulse every HEAL_PULSE_TICKS.
 * `aim` (POWER_AIM_*) says what the cast names: nothing, any point, a known point (seen now, or on a
 * remembered enemy structure), or a list of own units.
 */
export type PowerDef = {
  id: string; // unique name, for tools only
  faction: number; // index into SimConfig.factions
  rank: number; // the lowest rank (1 = the start rank) that may buy it
  cooldownTicks: number;
  kind: number;
  aim: number;
  stat: number;
  amount: number;
  radius: number; // fixed point
  durationTicks: number;
  delayTicks: number;
  damage: number;
  damageType: number;
  targets: number; // armour class bit mask
  units: readonly number[]; // type indices
  count: number;
  anchor: number; // POWER_SPAWN and POWER_SCOUT: the structure type they start from (the Headquarters); else -1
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
  hardeningPercent: number; // a unit gains damage taken * cost * this / (100 * max HP) XP (Soviet hardening, section 3.4)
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
  air?: AirDef; // an aircraft (section 3.5)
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
  upgrades?: readonly UpgradeDef[]; // default: none
  oilSeeps?: readonly { tileX: number; tileY: number }[]; // tiles where only an onSeep structure may stand; default: none
  superweapons?: boolean; // match option (section 3.6): false = no superweapon can be built; default true
  powers?: readonly PowerDef[]; // rank powers (section 3.4); default: none
  /** Merit needed for each rank, from rank 1 (0) up; each rank above 1 gives one command point. Default [0]. */
  rankMerit?: readonly number[];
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

/**
 * Adds one unit of `typeIndex` to the production queue of `structure` (an entity index). A
 * typeIndex of unitTypes.length + u researches upgrade u (section 3.3): queue entries use the same codes.
 */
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

/**
 * Removes entry `slot` of the production queue of `structure` and refunds what was paid for it
 * (milestone-1: "full refund on cancel"). A cancelled research makes the upgrade available again.
 */
export type CancelCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'cancel';
  structure: number;
  slot: number; // 0 = the entry in production
};

/**
 * Sets the rally point of `structure` (an entity index of a production structure of the player): a
 * unit it trains then moves to (x, y), fixed point; a harvester still goes to harvest.
 */
export type RallyCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'rally';
  structure: number;
  x: number;
  y: number;
};

/**
 * Fires superweapon `structure` (an entity index) at the fixed-point point (x, y) (section 3.6).
 * A Reserve Depot's point must lie on an own complete Headquarters or Forward Post.
 */
export type FireCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'fire';
  structure: number;
  x: number;
  y: number;
};

/**
 * Each unit of the list attacks entity `target` (any live entity but itself: an own one is a
 * force-fire): it chases it while it lives and, for a unit target, while the owner sees it, and
 * never switches to another. Units that cannot hit it ignore the command.
 */
export type AttackCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'attack';
  units: readonly number[];
  target: number;
};

/** Hold position: the units stop, fire at what comes in weapon range and never move. */
export type HoldCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'hold';
  units: readonly number[];
};

/**
 * guard: stay near (x, y), fight enemies that come within GUARD_RADIUS of it, then come back.
 * patrol: attack-move to (x, y), then back to where each unit stood, and again.
 * attackGround: move into weapon range of (x, y) and fire at it (force-fire); splash hits every entity there.
 */
export type PointOrderCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'guard' | 'patrol' | 'attackGround';
  units: readonly number[];
  x: number; // fixed point
  y: number;
};

/**
 * A queued order (shift): appended to each unit's waypoint queue (at most WAYPOINT_LIMIT), or run
 * now by a unit without an order. order: WAYPOINT_MOVE or WAYPOINT_ATTACK_MOVE to (x, y);
 * WAYPOINT_ATTACK of entity `target`; WAYPOINT_CAPTURE of point `target` (infantry only). Fields the
 * order does not use are 0.
 */
export type WaypointCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'waypoint';
  units: readonly number[];
  order: number;
  x: number;
  y: number;
  target: number;
};

/** Buys power `power` (an index into config.powers) with one command point (section 3.4). */
export type BuyPowerCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'buyPower';
  power: number;
};

/**
 * Uses power `power`: at the fixed-point point (x, y) for an aimed power (0, 0 otherwise), and on
 * `units` for POWER_AIM_UNITS (empty otherwise).
 */
export type CastCommand = {
  tick: number;
  player: number;
  seq: number;
  type: 'cast';
  power: number;
  x: number;
  y: number;
  units: readonly number[];
};

export type AnyCommand =
  | Command
  | BuildCommand
  | TrainCommand
  | CaptureCommand
  | CancelCommand
  | RallyCommand
  | FireCommand
  | AttackCommand
  | HoldCommand
  | PointOrderCommand
  | WaypointCommand
  | BuyPowerCommand
  | CastCommand;

/** A superweapon use under way (section 3.6): public, every player sees its marker. */
export type SuperweaponStrike = {
  readonly player: number;
  readonly source: number; // entity index of the superweapon when it fired
  readonly typeIndex: number; // its type
  readonly x: number; // fixed-point target
  readonly y: number;
  readonly anchor: number; // reinforce: the entity index of the target structure, else -1
  readonly nextTick: number; // tick of the next shot (the first one ends the warning)
  readonly shotsLeft: number;
};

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
export type BuildRefusal = 'defeated' | 'not-buildable' | 'limit' | 'requires' | 'credits' | 'placement';

/** Why a buyPower command would fail now (section 3.4), in the order of the checks. */
export type BuyRefusal = 'defeated' | 'faction' | 'owned' | 'rank' | 'points';

/** Why a cast command would fail now (section 3.4), in the order of the checks. */
export type CastRefusal = 'defeated' | 'not-owned' | 'cooldown' | 'headquarters' | 'target' | 'units';

/**
 * A power effect under way at a point (section 3.4), public to every player: a strike before it
 * lands, a jam, smoke or heal area while it lasts.
 */
export type PowerZone = {
  readonly player: number;
  readonly power: number; // index into config.powers
  readonly x: number; // fixed point
  readonly y: number;
  readonly startTick: number; // the tick of the cast
  readonly endTick: number; // a strike lands at this tick; an area lasts while tick < endTick
};

/** Why a fire command would fail now (section 3.6), in the order of the checks. */
export type FireRefusal = 'defeated' | 'structure' | 'charging' | 'target';

/** Why a train command would fail now: the first failed check of match-spec section 4.5, in that order. */
export type TrainRefusal =
  | 'defeated'
  | 'structure'
  | 'not-produced'
  | 'researched'
  | 'researching'
  | 'requires'
  | 'pads-full'
  | 'credits'
  | 'queue-full'
  | 'unit-cap';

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
  // Jets (milestone-1 section 3.5, air.ts), per entity; AIR_NONE (0), NO_ENTITY and NO_PAD for other entities.
  readonly airState: Uint8Array; // AIR_FLYING, AIR_RETURNING or AIR_DOCKED
  readonly ammo: Int32Array; // shots (or bombs) left in the clip
  readonly home: Int32Array; // the air building whose pad the jet owns, or NO_ENTITY
  readonly pad: Int32Array; // the pad of `home` it owns, or NO_PAD (-1)
  // Rally points: per structure, fixed point; rallyX is NO_RALLY (-1) when it has none.
  readonly rallyX: Int32Array;
  readonly rallyY: Int32Array;
  // Unit orders (read by the play layer to draw them): the order kind (ORDER_*: 0 none, 1 move,
  // 2 attack-move, 3 attack, 4 hold, 5 guard, 6 patrol, 7 attack ground) and its goal, fixed point.
  readonly order: Uint8Array;
  readonly goalX: Int32Array;
  readonly goalY: Int32Array;
  /** The entity an attack order chases, or NO_ENTITY (-1). */
  readonly attackTarget: Int32Array;
  /** A patrol's other end, fixed point. */
  readonly patrolX: Int32Array;
  readonly patrolY: Int32Array;
  /**
   * Queued orders after the current one: wpCount per entity; entry k of entity i at i * WAYPOINT_LIMIT + k:
   * wpOrder (WAYPOINT_*), wpX, wpY (the point; for an attack wpX is the target's serial), wpRef (move:
   * arrival radius; attack: target entity; capture: point).
   */
  readonly wpCount: Uint8Array;
  readonly wpOrder: Uint8Array;
  readonly wpX: Int32Array;
  readonly wpY: Int32Array;
  readonly wpRef: Int32Array;
  // Rank powers (milestone-1 section 3.4, powers.ts).
  readonly merit: Int32Array; // per player: the cost of every enemy entity its forces destroyed
  // further fields are private to the simulation
};
