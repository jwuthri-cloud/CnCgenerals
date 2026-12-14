// Units of measure (contract section 3).
export const TICKS_PER_SECOND = 30;
export const FP_SHIFT = 10;
export const FP_ONE = 1024;

// Public unit states.
export const STATE_IDLE = 0;
export const STATE_MOVING = 1;
export const STATE_ATTACKING = 2;

// Private order kinds, stored per entity.
export const ORDER_NONE = 0;
export const ORDER_MOVE = 1;
export const ORDER_ATTACK_MOVE = 2;
/** Attack one entity (attackTarget): chase it while it lives and its owner sees it, never switch. */
export const ORDER_ATTACK = 3;
/** Hold position: fire at what comes in weapon range, never move. */
export const ORDER_HOLD = 4;
/** Guard the goal point: fight enemies within GUARD_RADIUS of it, then come back. */
export const ORDER_GUARD = 5;
/** Patrol: attack-move to the goal, then back to patrolX/patrolY, and again. */
export const ORDER_PATROL = 6;
/** Force-fire at the ground: move into weapon range of the goal point and fire at it. */
export const ORDER_GROUND = 7;

// Queued orders (shift): per unit, at most WAYPOINT_LIMIT entries after the current order.
export const WAYPOINT_LIMIT = 8;
export const WAYPOINT_MOVE = 1;
export const WAYPOINT_ATTACK_MOVE = 2;
export const WAYPOINT_ATTACK = 3;
export const WAYPOINT_CAPTURE = 4;
/** A guard order engages enemies within this distance of its point. */
export const GUARD_RADIUS = 8 * FP_ONE;

export const NO_ENTITY = -1;
export const NO_FIELD = -1;

export const DEFAULT_MAX_ENTITIES = 8192;
export const MAX_ENTITIES_LIMIT = 65535;
export const MAX_MAP_SIDE = 4096;
export const MAX_PLAYERS = 255;

// A unit searches for a target on ticks where (index + tick) % ACQUIRE_INTERVAL == 0.
export const ACQUIRE_INTERVAL = 8;

// Speed plus the separation cap stays below one tile, so one movement step crosses at most
// one tile border per axis; the slide test relies on it.
export const MAX_SPEED = FP_ONE >> 1;

// Body radius cap: keeps the arrival-radius products far below 2^52.
export const MAX_RADIUS = FP_ONE * 16;

// Separation: each unit of an overlapping pair moves away by a quarter of the overlap,
// and the summed push of one unit is capped per axis and per tick.
export const SEPARATION_SHIFT = 2;
export const SEPARATION_MAX_PUSH = 96;

// Separation grid cell: 2 tiles, which covers the reach of two bodies of typical radius.
export const SEPARATION_CELL_TILES_SHIFT = 1;
// Target acquisition grid cell: 8 tiles, close to the sight of the spike's unit types.
export const ACQUISITION_CELL_TILES_SHIFT = 3;

export const FLOW_CACHE_SIZE = 64;

// Per-tick engagement of a unit with its target, decided in combat and used by movement.
export const ENGAGE_NONE = 0;
export const ENGAGE_HOLD = 1; // target in weapon range: stand and fire
export const ENGAGE_CHASE = 2; // target in sight, out of range: move toward it

// A chasing unit gives up its target after this many ticks without getting closer to it,
// for example when terrain blocks the way. It then ignores that target until the target
// leaves its sight, dies or comes into weapon range, or the unit gets a new command.
export const CHASE_PATIENCE_TICKS = 2 * TICKS_PER_SECOND;
// chaseBest value while a unit is not chasing.
export const NO_CHASE = 2147483647;

// Match rules (docs/spike/match-spec.md, section 4).
export const INT32_MAX = 2147483647;
export const QUEUE_LIMIT = 5;
export const BUILD_RANGE = 14 * FP_ONE;
// Tiles around a footprint searched for an exit tile: Chebyshev distance 1, then 2, then 3.
export const EXIT_RING_LIMIT = 3;
// A harvester that waits (no node, no drop-off, no free dock tile) tries again on ticks where
// (index + tick) % HARVEST_RETRY_INTERVAL == 0.
export const HARVEST_RETRY_INTERVAL = 30;
// Arrival radius of the moves a harvester orders itself.
export const HARVEST_ARRIVE_RADIUS = FP_ONE;
// Reach that counts as "at the node" and as "at the drop-off" (added to the structure radius).
export const HARVEST_REACH = FP_ONE + (FP_ONE >> 1);

// Harvester states. A harvester without a harvester block keeps HARVEST_NONE.
export const HARVEST_NONE = 0;
export const HARVEST_SEEK = 1; // look for a node now
export const HARVEST_SEEK_WAIT = 2; // no node with credits: look again on the retry tick
export const HARVEST_TO_NODE = 3;
export const HARVEST_GATHER = 4;
export const HARVEST_RETURN_WAIT = 5; // no drop-off or dock tile: look again on the retry tick
export const HARVEST_TO_DOCK = 6;
export const HARVEST_COMMANDED = 7; // follows a player's command; seeks again when it ends

export const NO_NODE = -1;
export const NO_TILE = -1;

// Validation bounds of the match data (section 4.11).
export const MAX_FOOTPRINT = 8;
export const MAX_BUILD_COST = 1000000;
export const MAX_BUILD_TICKS = 100000;
export const MAX_RESOURCE_NODES = 4096;
export const MAX_RESOURCE_AMOUNT = 1000000000;
export const MAX_START_CREDITS = 1000000000;
export const MAX_HARVEST_CAPACITY = 1000000000;
export const MAX_GATHER_TICKS = 100000;

// Vision (milestone-1 section 3.8). Per player and tile: never seen, remembered (seen before),
// or seen now. These codes are the VISION_* codes of the play layer.
export const VISION_UNSEEN = 0;
export const VISION_REMEMBERED = 1;
export const VISION_SEEN = 2;
// A tile stays seen now for this many ticks after its last viewer leaves, so it does not flicker.
export const VISION_LINGER_TICKS = 2 * TICKS_PER_SECOND;
// seenTick of a tile that was never seen.
export const NEVER_SEEN = -1;

// Power grid (milestone-1 section 3.1). Levels compare supply with demand.
export const POWER_NORMAL = 0; // supply >= demand (0 and 0 is normal)
export const POWER_SHORT = 1; // demand / 2 <= supply < demand
export const POWER_BLACKOUT = 2; // supply < demand / 2
// Production speed in percent per level; a build progress counter gains it per tick, one build tick per 100.
export const SPEED_NORMAL = 100;
export const SPEED_SHORT = 75;
export const SPEED_BLACKOUT = 60;
export const MAX_POWER = 100000;

// Capture points (milestone-1 section 3.7): neutral map objects that infantry captures.
export const POINT_PUMP = 0; // Pump Station: income while owned, a bonus to its first captor
export const POINT_RADAR = 1; // Radar Mast: reveals a circle around it while owned
export const POINT_KINDS = 2;
export const NO_POINT = -1;
export const NEUTRAL = -1; // owner of a point no player owns
export const MAX_CAPTURE_POINTS = 64;
export const CAPTURE_NEUTRAL_TICKS = 10 * TICKS_PER_SECOND;
export const CAPTURE_ENEMY_TICKS = 20 * TICKS_PER_SECOND;
// The captor stays within this distance of the point's centre (one tile, measured to the tile's edge).
export const CAPTURE_RANGE = FP_ONE + (FP_ONE >> 1);
// Progress pauses while an enemy infantry unit is within this distance of the point's centre.
export const CAPTURE_PAUSE_RANGE = 3 * FP_ONE;
export const PUMP_INCOME = 20; // credits per payment, before the owner's contracts bonus
export const PUMP_INCOME_TICKS = 2 * TICKS_PER_SECOND;
export const PUMP_FIRST_BONUS = 300; // once per point, to the first player who captures it
export const RADAR_SIGHT = 14 * FP_ONE;

// Income buildings (milestone-1 section 3.10) pay every INCOME_TICKS; the Crypto Farm counts full minutes.
export const INCOME_TICKS = 2 * TICKS_PER_SECOND;
export const INCOME_MINUTE_TICKS = 60 * TICKS_PER_SECOND;
export const MAX_OIL_SEEPS = 64;
// Upgrades (milestone-1 section 3.3).
export const MAX_UPGRADES = 64;
export const MAX_UPGRADE_AMOUNT = 1000;
// Aircraft (milestone-1 section 3.5). Jet states; a ground unit, a helicopter and a structure keep AIR_NONE.
export const AIR_NONE = 0;
export const AIR_FLYING = 1; // in the field: fights like any unit while its clip lasts
export const AIR_RETURNING = 2; // flies home to its pad (with no pad: hovers over its nearest own drop-off)
export const AIR_DOCKED = 3; // on its pad, inside its building: cannot be hit, rearms, dies with the building
export const NO_PAD = -1;
export const MAX_PADS = 16;
export const MAX_CLIP = 100;
// A returning jet docks, and a bomber drops a bomb, within this distance of its point.
export const AIR_REACH = FP_ONE >> 2;
// A jet with no pad looks for a free one on ticks where (index + tick) % HOME_RETRY_INTERVAL == 0.
export const HOME_RETRY_INTERVAL = 30;
// Superweapons (milestone-1 section 3.6): how a shot picks what it hits.
export const SW_AIM_POINT = 0;
export const SW_AIM_UNIT = 1;
export const SW_AIM_REINFORCE = 2;
export const NO_ANCHOR = -1;
// Rank powers (milestone-1 section 3.4). What a power does (PowerDef.kind).
export const POWER_CREDITS = 0; // amount credits at once
export const POWER_STRIKE = 1; // after delayTicks, damage within radius of the point
export const POWER_BOOST = 2; // a player-wide boost of `stat` by amount for durationTicks
export const POWER_SPAWN = 3; // units appear at the player's Headquarters
export const POWER_SCOUT = 4; // units fly from the Headquarters to the point, stay durationTicks there, then leave
export const POWER_AIR_COVER = 5; // units appear over the point, guard it for durationTicks, then leave
export const POWER_JAM = 6; // enemy armed entities within radius cannot fire for durationTicks
export const POWER_PROMOTE = 7; // up to `count` listed own units gain one level
export const POWER_SMOKE = 8; // tiles within radius are never seen now by the caster's enemies for durationTicks
export const POWER_HEAL = 9; // own units within radius regain amount percent of max HP over durationTicks
export const POWER_KINDS = 10;
// What a power is aimed at (PowerDef.aim).
export const POWER_AIM_NONE = 0; // no target
export const POWER_AIM_ANY = 1; // any point of the map
export const POWER_AIM_KNOWN = 2; // a point the player sees now or a remembered enemy structure (section 3.4)
export const POWER_AIM_UNITS = 3; // a list of own units
// Boost stats (POWER_BOOST): per player, one slot each.
export const BOOST_SPEED = 0; // unit speed, percent in the bonus channel
export const BOOST_REACH = 1; // sight and weapon range, fixed point
export const BOOST_PRODUCTION = 2; // production speed, percent of the power step's speed
export const BOOST_HARVEST = 3; // harvesters gather this many times faster
export const BOOST_RAID = 4; // damage against harvesters and structures, percent in the bonus channel
export const BOOST_SURVEY = 5; // every enemy harvester is seen
export const BOOST_STATS = 6;
export const MAX_POWERS = 64;
export const MAX_RANKS = 16;
// A heal pulse every this many ticks (POWER_HEAL).
export const HEAL_PULSE_TICKS = TICKS_PER_SECOND;
// Air cover and scouts spawn this far apart around their point (fixed point).
export const SUMMON_SPACING = FP_ONE;

// Unit veterancy (milestone-1 section 3.4). Levels 1 to 3 (Seasoned, Proven, Ace) at these multiples
// of the unit's own cost in XP; each level adds to the bonus channel; a promotion heals.
export const VETERANCY_XP_MULTIPLES: readonly number[] = [1, 3, 6];
export const VETERANCY_MAX_LEVEL = 3;
export const VETERANCY_HP_PERCENT = 15; // max HP per level
export const VETERANCY_DAMAGE_PERCENT = 12; // weapon damage per level
export const PROMOTION_HEAL_PERCENT = 25; // of the new max HP, per level gained
export const KILL_XP_LEVEL_PERCENT = 50; // kill XP = victim cost * (100 + this * victim level) / 100

// A structure without a rally point (RallyCommand).
export const NO_RALLY = -1;
