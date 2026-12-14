// Port of src/sim/types.ts (docs/unity/port-conventions.md).
// Public data types of the simulation (contract section 4).
// No static class: types.ts has no function and no constant.
// TS `World` is not declared here: it is `WorldState` in Sim/WorldModule.cs (conventions 4.1).
// TS string unions (no C# type, they stay `string` with the same texts):
//   CommandType  = "move" | "attackMove" | "stop"
//   BuildRefusal = "defeated" | "not-buildable" | "limit" | "requires" | "credits" | "placement"
//     (why a build command would fail now: the first failed check of match-spec section 4.4, in that order)
//   TrainRefusal = "defeated" | "structure" | "not-produced" | "researched" | "researching" | "requires" | "pads-full" | "credits" | "queue-full" | "unit-cap"
//     (why a train command would fail now: the first failed check of match-spec section 4.5, in that order)
//   FireRefusal  = "defeated" | "structure" | "charging" | "target"
//     (why a fire command would fail now (section 3.6), in the order of the checks)
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;

namespace Rts.Sim
{
    public sealed class MapData
    {
        public int width; // tiles
        public int height; // tiles
        public byte[] passable; // length width*height, row-major, 1 = ground units may enter
    }

    public sealed class WeaponDef
    {
        public int damage; // hit points per shot before armor
        public int damageType; // row index into armorTable
        public int targets; // bit mask of the armor classes it may target (bit a = class a), at least one bit
        public int range; // fixed point
        public int cooldownTicks; // ticks between shots, at least 1
        public int? minRange; // fixed point; no shot at a target nearer than this (to its edge); TS optional, default 0
        public int? splash; // fixed point; a hit also hits every non-own entity within this of the victim; default 0
        public bool? indirect; // acquires any enemy its owner sees now within weapon range, not only within sight
    }

    /// Present on a type that is a structure (match contract, docs/spike/match-spec.md, section 4).
    public sealed class StructureDef
    {
        public int footprint; // side of the square footprint, in tiles
        public bool dropOff; // harvesters unload here
        public int[] produces; // type indices this structure can train
        public bool? survival; // counts for survival (milestone-1 section 3.9); TS optional, default true
        public bool? powered; // its weapon fires only while its owner's power is on (section 3.1); default false
        public IncomeDef income; // an income building (section 3.10); TS optional: null = undefined
        public int[] researches; // a tech building: indices into config.upgrades it researches (section 3.3); TS optional: null = undefined
        public int? pads; // an air building: jet pads (section 3.5); each jet it trains owns one; TS optional, default 0
        public SuperweaponDef superweapon; // a superweapon (section 3.6); at most one per player; TS optional: null = undefined
    }

    /// Present on an aircraft (milestone-1 section 3.5): it flies in a straight line on the air layer,
    /// ignores blocked tiles and ground units, and is pushed apart only by other aircraft. A helicopter
    /// hovers and has unlimited ammunition. A jet has a clip of `clip` shots; when it is empty, or its
    /// target is gone after a shot, the jet flies home to its pad and rearms there: rearmTicks for a full
    /// clip. A jet with `runSpacing` drops its clip as bombs along a line (a bomb run): an attack-move
    /// starts the run at the order's point, heading away from the jet, one bomb every runSpacing.
    public sealed class AirDef
    {
        public bool jet;
        public int clip; // a jet: shots or bombs per sortie (at least 1); a helicopter: 0
        public int rearmTicks; // a jet: ticks on the pad to refill an empty clip (at least 1); a helicopter: 0
        public int runSpacing; // fixed point; > 0 only for a jet whose clip is a bomb run
    }

    /// A superweapon (milestone-1 section 3.6). It charges for firstTicks after it is placed (counting
    /// only while it is complete and its owner's power is on), then rechargeTicks after each use. A use
    /// targets a point; after warningTicks it fires `shots` shots, intervalTicks apart. Aim SW_AIM_POINT:
    /// each shot hits every enemy entity whose armour class `targets` allows within `radius` of its
    /// point (the target, or a seeded point within `spread` of it). SW_AIM_UNIT: each shot hits one
    /// seeded enemy unit (not a structure) within `spread` of the target. SW_AIM_REINFORCE: the target
    /// is an own complete structure of an `anchors` type, and `units` appear next to it.
    public sealed class SuperweaponDef
    {
        public int firstTicks;
        public int rechargeTicks;
        public int warningTicks;
        public int aim; // SW_AIM_POINT, SW_AIM_UNIT or SW_AIM_REINFORCE
        public int shots;
        public int intervalTicks;
        public int damage;
        public int damageType;
        public int targets; // armour class bit mask
        public int radius; // fixed point
        public int spread; // fixed point
        public int[] units; // type indices (reinforce)
        public int[] anchors; // structure type indices (reinforce)
    }

    /// A superweapon use under way (section 3.6): public, every player sees its marker. The port's
    /// Strike in Sim/WorldModule.cs is the mutable record; queries return copies.
    public sealed class SuperweaponStrike
    {
        public int player;
        public int source; // entity index of the superweapon when it fired
        public int typeIndex; // its type
        public int x; // fixed-point target
        public int y;
        public int anchor; // reinforce: the entity index of the target structure, else -1
        public int nextTick; // tick of the next shot (the first one ends the warning)
        public int shotsLeft;
    }

    /// Present on a unit that repairs own vehicles near it (Repair Truck, Recovery Crew).
    /// An income building (milestone-1 section 3.10): pays its owner every INCOME_TICKS while complete.
    public sealed class IncomeDef
    {
        public int credits; // per payment, before the owner's contracts bonus
        public int perMinute; // added to each payment for every full minute since completion ...
        public int cap; // ... up to this payment (credits when perMinute is 0)
        public int bountyPercent; // while complete: its owner gets this percent of the cost of each enemy unit it destroys
        public bool onSeep; // only on an oil seep, and only it may stand on one
    }

    /// A player-wide upgrade (milestone-1 section 3.3), as UpgradeDef of src/sim/types.ts. stat is one of
    /// "max_hp", "damage", "speed", "range", "sight", "power", "harvest", "repair_cap".
    public sealed class UpgradeDef
    {
        public string id; // unique name, for tools only
        public int cost;
        public int ticks;
        public string stat;
        public int amount;
        public int[] types; // type indices it changes; empty for a player stat
    }

    /// A rank power (milestone-1 section 3.4), as PowerDef of src/sim/types.ts: a POWER_* kind, a
    /// POWER_AIM_* aim and the fields its kind uses (the others are 0, empty or -1 for the anchor).
    public sealed class PowerDef
    {
        public string id; // unique name, for tools only
        public int faction; // index into SimConfig.factions
        public int rank; // the lowest rank (1 = the start rank) that may buy it
        public int cooldownTicks;
        public int kind;
        public int aim;
        public int stat;
        public int amount;
        public int radius; // fixed point
        public int durationTicks;
        public int delayTicks;
        public int damage;
        public int damageType;
        public int targets; // armour class bit mask
        public int[] units; // type indices
        public int count;
        public int anchor; // POWER_SPAWN and POWER_SCOUT: the structure type they start from (the Headquarters); else -1
    }

    /// A power effect at a point under way (section 3.4), public to every player.
    public sealed class PowerZone
    {
        public int player;
        public int power; // index into config.powers
        public int x; // fixed point
        public int y;
        public int startTick; // the tick of the cast
        public int endTick; // a strike lands at this tick; an area lasts while tick < endTick
    }

    /// An oil seep tile (section 3.10).
    public sealed class SeepTile
    {
        public int tileX;
        public int tileY;
    }

    public sealed class RepairDef
    {
        public int range; // fixed point, centre to centre
        public int hpPerSecond; // hit points per second for each repaired vehicle
        public bool single; // true: only the nearest damaged vehicle; false: every one in range
    }

    /// The mechanisms of one faction (milestone-1 section 2.1) as integers; 0 turns one off. A player's
    /// faction is SimConfig.playerFactions[player].
    public sealed class FactionDef
    {
        public int learningEvery; // production learning: each `learningEvery` units of one type trained ...
        public int learningPercent; // ... cut that type's cost by this percent ...
        public int learningMaxPercent; // ... down to this percent off
        public int fieldRepairCapPercent; // units out of combat heal up to this percent of max hit points ...
        public int fieldRepairDelayTicks; // ... once they have neither fired nor been hit for this long ...
        public int fieldRepairPercentPerSecond; // ... by this percent of max hit points per second (at least 1)
        public int refundPercent; // a destroyed vehicle returns this percent of its cost
        public int sharedXpPercent; // kill XP: other own armed units near the victim gain this percent of it ...
        public int sharedXpRadius; // ... within this distance (fixed point) of the victim
        public int hardeningPercent; // a unit gains damage taken * cost * this / (100 * max HP) XP (Soviet hardening, section 3.4)
        public int powerGraceTicks; // power (section 3.1): a deficit has no effect for this many ticks
        public int powerSurplusPercent; // supply at this percent of demand or more (supply > 0) ...
        public int powerSurplusSpeed; // ... gives this production speed percent instead of 100; 0 = no surplus rule
        public int powerParkTicks; // a unit with power supplies only after standing still this many ticks
        public int contractsPercent; // capture point income pays this percent more (USA Contracts, section 3.7)
    }

    /// Present on a type that gathers resources.
    public sealed class HarvesterDef
    {
        public int capacity; // credits carried per trip
        public int gatherTicks; // ticks to fill up at a resource node
    }

    /// Present on a type that a player can build (structure) or train (unit).
    public sealed class BuildDef
    {
        public int cost; // credits, paid when the command runs
        public int ticks; // construction or training time
        public int[] requires; // type indices of structures the player must own, complete
    }

    public sealed class UnitTypeDef
    {
        public string id; // unique name, for tools only
        public int armorClass; // column index into armorTable
        public int maxHp;
        public int radius; // fixed point, body radius for separation; for a structure: half the footprint side
        public int speed; // fixed point per tick; 0 for a structure
        public int sight; // fixed point, also the acquire range
        public WeaponDef weapon; // TS: WeaponDef | null
        public int? faction; // index into SimConfig.factions; only a player of that faction may build it
        /// Power (section 3.1): a structure gives this supply (> 0) or demand (< 0) while complete; a unit
        /// gives this supply (> 0 only) after standing still for its faction's powerParkTicks. TS optional, default 0.
        public int? power;
        public bool? vehicle; // a vehicle: repaired by repair units, refunded by recovery
        public RepairDef repair; // TS optional: null = undefined
        public AirDef air; // an aircraft (section 3.5); TS optional: null = undefined
        public StructureDef structure; // TS optional: null = undefined
        public HarvesterDef harvester; // TS optional: null = undefined
        public BuildDef build; // TS optional: null = undefined
    }

    /// A resource node: a tile that harvesters gather credits from. It is not an entity and blocks nothing.
    public sealed class ResourceNode
    {
        public int tileX;
        public int tileY;
        public int amount; // credits left
    }

    /// A capture point (milestone-1 section 3.7): a map object on one tile; it blocks nothing but structures.
    public sealed class CapturePoint
    {
        public int kind; // POINT_PUMP or POINT_RADAR
        public int tileX;
        public int tileY;
    }

    public sealed class SimConfig
    {
        public long seed; // unsigned 32-bit; long so that validateConfig can check [0, 4294967295] (conventions 10.2)
        public MapData map;
        public UnitTypeDef[] unitTypes;
        public int[][] armorTable; // [damageType][armorClass] -> percent
        public int[] playerTeams; // team id per player; same team = allies
        public int? maxEntities; // default 8192
        public ResourceNode[] resources; // default: none; TS optional: null = undefined
        public int? startCredits; // credits of every player at tick 0; default 0
        public int? maxUnitsPerPlayer; // cap on live plus queued non-structure entities per player; default: no cap
        public FactionDef[] factions; // with playerFactions; default: no faction mechanisms; TS optional: null = undefined
        public int[] playerFactions; // faction index per player; TS optional: null = undefined
        public CapturePoint[] capturePoints; // default: none; TS optional: null = undefined
        public UpgradeDef[] upgrades; // default: none; TS optional: null = undefined
        public SeepTile[] oilSeeps; // tiles where only an onSeep structure may stand; default: none; TS optional: null = undefined
        public bool? superweapons; // match option (section 3.6): false = no superweapon can be built; default true
        public PowerDef[] powers; // rank powers (section 3.4); default: none; TS optional: null = undefined
        public int[] rankMerit; // merit per rank from rank 1 (0); each rank above 1 gives one command point; default [0]
    }

    /// TS: AnyCommand = Command | BuildCommand | TrainCommand | CaptureCommand | CancelCommand | RallyCommand | FireCommand. `type` says which fields are used.
    /// FireCommand: fires superweapon `structure` (an entity index) at the fixed-point point (x, y) (section 3.6).
    /// CaptureCommand: orders infantry units to capture point `point` (an index into config.capturePoints).
    /// RallyCommand: sets the rally point (x, y) of production structure `structure`.
    /// Command: an order for units. BuildCommand: places a structure; (tileX, tileY) is the top-left
    /// tile of its footprint. TrainCommand: adds one unit of `typeIndex` to the production queue of
    /// `structure` (an entity index).
    public sealed class Command
    {
        public int tick; // tick at which the command runs; must be >= world.tick
        public int player;
        public int seq; // per-player sequence number, for a total order
        public string type; // "move", "attackMove", "stop", "build", "train", "capture", "cancel", "rally", "fire",
                            // "attack", "hold", "guard", "patrol", "attackGround", "waypoint"
        public int[] units; // unit orders: entity indices; dead or foreign units are ignored; null for build and train
        public int x; // move, attackMove, rally, fire: fixed point goal (ignored for "stop"); 0 for stop
        public int y;
        public int typeIndex; // build, train
        public int tileX; // build: top-left tile of the footprint
        public int tileY;
        public int structure; // train, cancel, rally: entity index of the producing structure; fire: the superweapon
        public int point; // capture: index into config.capturePoints
        public int slot; // cancel: index into the queue of `structure`, 0 = the entry in production
        public int target; // attack: entity index (an own one is a force-fire); waypoint: entity (attack), point (capture), else 0
        public int order; // waypoint: WAYPOINT_MOVE, WAYPOINT_ATTACK_MOVE, WAYPOINT_ATTACK or WAYPOINT_CAPTURE
        public int power; // buyPower, cast: index into config.powers (cast also uses x, y and units)
    }

    /// An enemy structure as a player last saw it (milestone-1 section 3.8, vision.ts). TS freezes it;
    /// nothing in the port writes it after VisionModule creates it.
    public sealed class StructureMemory
    {
        public int entity; // entity index
        public uint serial; // EntitySerials of the index when seen
        public int typeIndex;
        public int owner;
        public int x; // fixed point centre
        public int y;
        public int hp; // last known hit points
        public int constructionLeft;
    }
}
