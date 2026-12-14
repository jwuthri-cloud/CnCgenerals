// Port of src/sim/constants.ts (docs/unity/port-conventions.md).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;

namespace Rts.Sim
{
    public static class ConstantsModule
    {
        // Units of measure (contract section 3).
        public const int TICKS_PER_SECOND = 30;
        public const int FP_SHIFT = 10;
        public const int FP_ONE = 1024;

        // Public unit states.
        public const int STATE_IDLE = 0;
        public const int STATE_MOVING = 1;
        public const int STATE_ATTACKING = 2;

        // Private order kinds, stored per entity.
        public const int ORDER_NONE = 0;
        public const int ORDER_MOVE = 1;
        public const int ORDER_ATTACK_MOVE = 2;
        /// Attack one entity (attackTarget): chase it while it lives and its owner sees it, never switch.
        public const int ORDER_ATTACK = 3;
        /// Hold position: fire at what comes in weapon range, never move.
        public const int ORDER_HOLD = 4;
        /// Guard the goal point: fight enemies within GUARD_RADIUS of it, then come back.
        public const int ORDER_GUARD = 5;
        /// Patrol: attack-move to the goal, then back to patrolX/patrolY, and again.
        public const int ORDER_PATROL = 6;
        /// Force-fire at the ground: move into weapon range of the goal point and fire at it.
        public const int ORDER_GROUND = 7;

        // Queued orders (shift): per unit, at most WAYPOINT_LIMIT entries after the current order.
        public const int WAYPOINT_LIMIT = 8;
        public const int WAYPOINT_MOVE = 1;
        public const int WAYPOINT_ATTACK_MOVE = 2;
        public const int WAYPOINT_ATTACK = 3;
        public const int WAYPOINT_CAPTURE = 4;
        /// A guard order engages enemies within this distance of its point.
        public const int GUARD_RADIUS = 8 * FP_ONE;

        public const int NO_ENTITY = -1;
        public const int NO_FIELD = -1;

        public const int DEFAULT_MAX_ENTITIES = 8192;
        public const int MAX_ENTITIES_LIMIT = 65535;
        public const int MAX_MAP_SIDE = 4096;
        public const int MAX_PLAYERS = 255;

        // A unit searches for a target on ticks where (index + tick) % ACQUIRE_INTERVAL == 0.
        public const int ACQUIRE_INTERVAL = 8;

        // Speed plus the separation cap stays below one tile, so one movement step crosses at most
        // one tile border per axis; the slide test relies on it.
        public const int MAX_SPEED = FP_ONE >> 1; // 512

        // Body radius cap: keeps the arrival-radius products far below 2^52.
        public const int MAX_RADIUS = FP_ONE * 16; // 16384

        // Separation: each unit of an overlapping pair moves away by a quarter of the overlap,
        // and the summed push of one unit is capped per axis and per tick.
        public const int SEPARATION_SHIFT = 2;
        public const int SEPARATION_MAX_PUSH = 96;

        // Separation grid cell: 2 tiles, which covers the reach of two bodies of typical radius.
        public const int SEPARATION_CELL_TILES_SHIFT = 1;
        // Target acquisition grid cell: 8 tiles, close to the sight of the spike's unit types.
        public const int ACQUISITION_CELL_TILES_SHIFT = 3;

        public const int FLOW_CACHE_SIZE = 64;

        // Per-tick engagement of a unit with its target, decided in combat and used by movement.
        public const int ENGAGE_NONE = 0;
        public const int ENGAGE_HOLD = 1; // target in weapon range: stand and fire
        public const int ENGAGE_CHASE = 2; // target in sight, out of range: move toward it

        // A chasing unit gives up its target after this many ticks without getting closer to it,
        // for example when terrain blocks the way. It then ignores that target until the target
        // leaves its sight, dies or comes into weapon range, or the unit gets a new command.
        public const int CHASE_PATIENCE_TICKS = 2 * TICKS_PER_SECOND; // 60
        // chaseBest value while a unit is not chasing.
        public const int NO_CHASE = 2147483647;

        // Match rules (docs/spike/match-spec.md, section 4).
        public const int INT32_MAX = 2147483647;
        public const int QUEUE_LIMIT = 5;
        public const int BUILD_RANGE = 14 * FP_ONE; // 14336
        // Tiles around a footprint searched for an exit tile: Chebyshev distance 1, then 2, then 3.
        public const int EXIT_RING_LIMIT = 3;
        // A harvester that waits (no node, no drop-off, no free dock tile) tries again on ticks where
        // (index + tick) % HARVEST_RETRY_INTERVAL == 0.
        public const int HARVEST_RETRY_INTERVAL = 30;
        // Arrival radius of the moves a harvester orders itself.
        public const int HARVEST_ARRIVE_RADIUS = FP_ONE;
        // Reach that counts as "at the node" and as "at the drop-off" (added to the structure radius).
        public const int HARVEST_REACH = FP_ONE + (FP_ONE >> 1); // 1536

        // Harvester states. A harvester without a harvester block keeps HARVEST_NONE.
        public const int HARVEST_NONE = 0;
        public const int HARVEST_SEEK = 1; // look for a node now
        public const int HARVEST_SEEK_WAIT = 2; // no node with credits: look again on the retry tick
        public const int HARVEST_TO_NODE = 3;
        public const int HARVEST_GATHER = 4;
        public const int HARVEST_RETURN_WAIT = 5; // no drop-off or dock tile: look again on the retry tick
        public const int HARVEST_TO_DOCK = 6;
        public const int HARVEST_COMMANDED = 7; // follows a player's command; seeks again when it ends

        public const int NO_NODE = -1;
        public const int NO_TILE = -1;

        // Validation bounds of the match data (section 4.11).
        public const int MAX_FOOTPRINT = 8;
        public const int MAX_BUILD_COST = 1000000;
        public const int MAX_BUILD_TICKS = 100000;
        public const int MAX_RESOURCE_NODES = 4096;
        public const int MAX_RESOURCE_AMOUNT = 1000000000;
        public const int MAX_START_CREDITS = 1000000000;
        public const int MAX_HARVEST_CAPACITY = 1000000000;
        public const int MAX_GATHER_TICKS = 100000;

        // Vision (milestone-1 section 3.8). Per player and tile: never seen, remembered (seen before),
        // or seen now. These codes are the VISION_* codes of the play layer.
        public const int VISION_UNSEEN = 0;
        public const int VISION_REMEMBERED = 1;
        public const int VISION_SEEN = 2;
        // A tile stays seen now for this many ticks after its last viewer leaves, so it does not flicker.
        public const int VISION_LINGER_TICKS = 2 * TICKS_PER_SECOND; // 60
        // seenTick of a tile that was never seen.
        public const int NEVER_SEEN = -1;

        // Power grid (milestone-1 section 3.1). Levels compare supply with demand.
        public const int POWER_NORMAL = 0; // supply >= demand (0 and 0 is normal)
        public const int POWER_SHORT = 1; // demand / 2 <= supply < demand
        public const int POWER_BLACKOUT = 2; // supply < demand / 2
        // Production speed in percent per level; a build progress counter gains it per tick, one build tick per 100.
        public const int SPEED_NORMAL = 100;
        public const int SPEED_SHORT = 75;
        public const int SPEED_BLACKOUT = 60;
        public const int MAX_POWER = 100000;

        // Capture points (milestone-1 section 3.7): neutral map objects that infantry captures.
        public const int POINT_PUMP = 0; // Pump Station: income while owned, a bonus to its first captor
        public const int POINT_RADAR = 1; // Radar Mast: reveals a circle around it while owned
        public const int POINT_KINDS = 2;
        public const int NO_POINT = -1;
        public const int NEUTRAL = -1; // owner of a point no player owns
        public const int MAX_CAPTURE_POINTS = 64;
        public const int CAPTURE_NEUTRAL_TICKS = 10 * TICKS_PER_SECOND;
        public const int CAPTURE_ENEMY_TICKS = 20 * TICKS_PER_SECOND;
        // The captor stays within this distance of the point's centre (one tile, measured to the tile's edge).
        public const int CAPTURE_RANGE = FP_ONE + (FP_ONE >> 1);
        // Progress pauses while an enemy infantry unit is within this distance of the point's centre.
        public const int CAPTURE_PAUSE_RANGE = 3 * FP_ONE;
        public const int PUMP_INCOME = 20; // credits per payment, before the owner's contracts bonus
        public const int PUMP_INCOME_TICKS = 2 * TICKS_PER_SECOND;
        public const int PUMP_FIRST_BONUS = 300; // once per point, to the first player who captures it
        public const int RADAR_SIGHT = 14 * FP_ONE;

        // Income buildings (milestone-1 section 3.10) pay every INCOME_TICKS; the Crypto Farm counts full minutes.
        public const int INCOME_TICKS = 2 * TICKS_PER_SECOND;
        public const int INCOME_MINUTE_TICKS = 60 * TICKS_PER_SECOND;
        public const int MAX_OIL_SEEPS = 64;
        // Upgrades (milestone-1 section 3.3).
        public const int MAX_UPGRADES = 64;
        public const int MAX_UPGRADE_AMOUNT = 1000;
        // Aircraft (milestone-1 section 3.5). Jet states; a ground unit, a helicopter and a structure keep AIR_NONE.
        public const int AIR_NONE = 0;
        public const int AIR_FLYING = 1; // in the field: fights like any unit while its clip lasts
        public const int AIR_RETURNING = 2; // flies home to its pad (with no pad: hovers over its nearest own drop-off)
        public const int AIR_DOCKED = 3; // on its pad, inside its building: cannot be hit, rearms, dies with the building
        public const int NO_PAD = -1;
        public const int MAX_PADS = 16;
        public const int MAX_CLIP = 100;
        // A returning jet docks, and a bomber drops a bomb, within this distance of its point.
        public const int AIR_REACH = FP_ONE >> 2;
        // A jet with no pad looks for a free one on ticks where (index + tick) % HOME_RETRY_INTERVAL == 0.
        public const int HOME_RETRY_INTERVAL = 30;
        // Superweapons (milestone-1 section 3.6): how a shot picks what it hits.
        public const int SW_AIM_POINT = 0;
        public const int SW_AIM_UNIT = 1;
        public const int SW_AIM_REINFORCE = 2;
        public const int NO_ANCHOR = -1;
        // Rank powers (milestone-1 section 3.4). What a power does (PowerDef.kind).
        public const int POWER_CREDITS = 0; // amount credits at once
        public const int POWER_STRIKE = 1; // after delayTicks, damage within radius of the point
        public const int POWER_BOOST = 2; // a player-wide boost of `stat` by amount for durationTicks
        public const int POWER_SPAWN = 3; // units appear at the player's Headquarters
        public const int POWER_SCOUT = 4; // units fly from the Headquarters to the point, stay durationTicks there, then leave
        public const int POWER_AIR_COVER = 5; // units appear over the point, guard it for durationTicks, then leave
        public const int POWER_JAM = 6; // enemy armed entities within radius cannot fire for durationTicks
        public const int POWER_PROMOTE = 7; // up to `count` listed own units gain one level
        public const int POWER_SMOKE = 8; // tiles within radius are never seen now by the caster's enemies for durationTicks
        public const int POWER_HEAL = 9; // own units within radius regain amount percent of max HP over durationTicks
        public const int POWER_KINDS = 10;
        // What a power is aimed at (PowerDef.aim).
        public const int POWER_AIM_NONE = 0; // no target
        public const int POWER_AIM_ANY = 1; // any point of the map
        public const int POWER_AIM_KNOWN = 2; // a point the player sees now or a remembered enemy structure (section 3.4)
        public const int POWER_AIM_UNITS = 3; // a list of own units
        // Boost stats (POWER_BOOST): per player, one slot each.
        public const int BOOST_SPEED = 0; // unit speed, percent in the bonus channel
        public const int BOOST_REACH = 1; // sight and weapon range, fixed point
        public const int BOOST_PRODUCTION = 2; // production speed, percent of the power step's speed
        public const int BOOST_HARVEST = 3; // harvesters gather this many times faster
        public const int BOOST_RAID = 4; // damage against harvesters and structures, percent in the bonus channel
        public const int BOOST_SURVEY = 5; // every enemy harvester is seen
        public const int BOOST_STATS = 6;
        public const int MAX_POWERS = 64;
        public const int MAX_RANKS = 16;
        // A heal pulse every this many ticks (POWER_HEAL).
        public const int HEAL_PULSE_TICKS = TICKS_PER_SECOND;
        // Air cover and scouts spawn this far apart around their point (fixed point).
        public const int SUMMON_SPACING = FP_ONE;

        // Unit veterancy (milestone-1 section 3.4). Levels 1 to 3 (Seasoned, Proven, Ace) at these multiples
        // of the unit's own cost in XP; each level adds to the bonus channel; a promotion heals.
        public static readonly int[] VETERANCY_XP_MULTIPLES = { 1, 3, 6 };
        public const int VETERANCY_MAX_LEVEL = 3;
        public const int VETERANCY_HP_PERCENT = 15; // max HP per level
        public const int VETERANCY_DAMAGE_PERCENT = 12; // weapon damage per level
        public const int PROMOTION_HEAL_PERCENT = 25; // of the new max HP, per level gained
        public const int KILL_XP_LEVEL_PERCENT = 50; // kill XP = victim cost * (100 + this * victim level) / 100

        // A structure without a rally point (RallyCommand).
        public const int NO_RALLY = -1;
    }
}
