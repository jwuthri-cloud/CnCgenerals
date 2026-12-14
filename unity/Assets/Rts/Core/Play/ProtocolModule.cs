// Port of src/play/protocol.ts (docs/unity/port-conventions.md).
// Messages between the match page and its worker, the snapshot the worker sends after a tick,
// and the replay file (contract: docs/spike/play-spec.md, sections 6 and 7).
// Types and constants only: this file runs nothing.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using Rts.Matches;

namespace Rts.Play
{
    public static class ProtocolModule
    {
        /// The replay stores a world hash after every HASH_INTERVAL_TICKS ticks.
        public const int HASH_INTERVAL_TICKS = 300;
        /// Numbers per entry of Snapshot.memory.
        public const int MEMORY_FIELDS = 9;
        /// Steps per row of Snapshot.path: the current order and WAYPOINT_LIMIT queued ones.
        public const int PATH_STEPS = 9;
        /// Numbers per row of Snapshot.path.
        public const int PATH_FIELDS = 1 + 3 * PATH_STEPS;
        /// A path step to capture a point (after the ORDER_* kinds).
        public const int PATH_CAPTURE = 8;
        /// Numbers per player of Snapshot.power.
        public const int POWER_FIELDS = 7;
        /// Numbers per point of Snapshot.points.
        public const int POINT_FIELDS = 7;
        /// Numbers per superweapon of Snapshot.superweapons.
        public const int SUPERWEAPON_FIELDS = 6;
        /// Numbers per use of Snapshot.strikes.
        public const int STRIKE_FIELDS = 6;
        /// Numbers per player of Snapshot.ranks.
        public const int RANK_FIELDS = 3;
        /// Numbers per player and power of Snapshot.powers.
        public const int POWER_STATE_FIELDS = 2;
        /// Numbers per effect of Snapshot.zones.
        public const int ZONE_FIELDS = 6;
        /// Tick limit of a match on the page: 2 hours of game time.
        public const int PLAY_MAX_TICKS = 216000;
        public const int REPLAY_FORMAT = 1;

        /// C# only (no TS constant): TS Speed = 1 | 2 | 4 | 8 | 'max' is an int in C#, and 'max' is SPEED_MAX.
        /// -1 is no numeric speed, so it cannot be mistaken for one, and 0 stays an invalid speed
        /// (the TS test `view.speed = 0` must throw "unknown speed"). `speed === 'max'` becomes `speed == SPEED_MAX`.
        /// Never do arithmetic on SPEED_MAX: every TS use tests for 'max' first.
        public const int SPEED_MAX = -1;
        /// Game speed as a multiple of 30 ticks per second; SPEED_MAX runs as fast as the worker can.
        /// TS: readonly Speed[]; callers must not write it.
        public static readonly int[] SPEEDS = { 1, 2, 4, 8, SPEED_MAX };
    }

    // TS Speed (1 | 2 | 4 | 8 | 'max') has no C# type: it is an int, one of SPEEDS (see SPEED_MAX). `Speed | null` is int?.

    /// An entity across slot reuse. `id` is the entity index of the simulation; `serial` counts the
    /// entities that have used that index (the first one has serial 1).
    public sealed class EntityRef
    {
        public int id; // entity index in [0, capacity - 1], capacity <= 65535
        public uint serial; // Uint32 of Snapshot.serial / Session.serial; >= 1 for a live entity
    }

    /// TS: PlayerIntent = move | attackMove | stop | build | train | cancel | capture | rally. `type` says which fields are used.
    /// What the human player asks for. The session turns it into a Command of the simulation.
    public sealed class PlayerIntent
    {
        public string type; // "move", "attackMove", "stop", "build", "train", "capture", "cancel", "rally", "fire",
                            // "attack", "hold", "guard", "patrol", "attackGround", "waypoint"
        public EntityRef[] units; // the unit orders; null for build, train, cancel, rally and fire
        public int x; // move, attackMove, rally, fire: fixed point in [0, width * 1024 - 1]; 0 otherwise
        public int y; // move, attackMove, rally, fire: fixed point in [0, height * 1024 - 1]; 0 otherwise
        public int typeIndex; // build, train
        public int tileX; // build: top-left tile of the footprint
        public int tileY; // build
        public EntityRef structure; // train, cancel, rally: the producing structure; fire: the superweapon; null otherwise
        public int point; // capture: index into Snapshot.points
        public int slot; // cancel: index into the structure's queue
        /// attack: the target (an own one is a force-fire); waypoint: the target of an attack, null for the other orders.
        public EntityRef target;
        /// waypoint: WAYPOINT_MOVE or WAYPOINT_ATTACK_MOVE to (x, y) (target null, point -1); WAYPOINT_ATTACK of
        /// `target` (x = y = 0, point -1); WAYPOINT_CAPTURE of `point` (x = y = 0, target null).
        public int order;
        /// buyPower, cast: index into the match's powers (section 3.4); cast also uses x, y (0 when unaimed) and units.
        public int power;
    }

    /// The world after a tick, for the page. Row r of every per-entity array describes one live
    /// entity; rows are in ascending entity index. Positions are fixed point (1 tile = 1024).
    /// All values are integers. Typed arrays become plain arrays (conventions 12.4).
    public sealed class Snapshot
    {
        public int tick; // world.tick: the number of ticks done
        public bool over; // the match is over; no later snapshot follows
        public int count; // live entities = length of every per-entity array
        public ushort[] id; // Uint16Array: entity index
        public uint[] serial; // Uint32Array
        public byte[] typeIndex; // Uint8Array (WorldState.typeIndex is ushort[]: stored with (byte); the session checks <= 255 types)
        public byte[] owner; // Uint8Array
        public byte[] state; // Uint8Array: STATE_IDLE, STATE_MOVING or STATE_ATTACKING of Rts.Sim.ConstantsModule
        public int[] x; // Int32Array, fixed point
        public int[] y; // Int32Array, fixed point
        public ushort[] facing; // Uint16Array: 0..1023; 0 points to +x, 256 to +y
        public int[] hp; // Int32Array
        public int[] targetRow; // Int32Array: row of the entity's target in this snapshot, or -1
        public int[] constructionLeft; // Int32Array: ticks until a structure is complete; 0 = complete or not a structure
        public int[] cargo; // Int32Array: credits a harvester carries
        public byte[] queueLength; // Uint8Array: entries in the production queue of a structure
        /// Uint8Array: QUEUE_LIMIT type indices per row (QUEUE_LIMIT of Rts.Sim.ConstantsModule), first entry first;
        /// length count * QUEUE_LIMIT; entry (row, slot) at row * QUEUE_LIMIT + slot; entries past queueLength are 0.
        public byte[] queueTypes;
        public int[] queueTicksLeft; // Int32Array: ticks left of the first queue entry; 0 with a non-empty queue = waits for a free exit tile
        public int[] credits; // Int32Array, per player
        public int[] rejected; // Int32Array, per player
        public byte[] defeated; // Uint8Array, per player; 1 = defeated
        public int[] resourceAmount; // Int32Array: credits left per resource node, in the order of the map file
        /// Int32Array, optional: what each type costs each player now (production learning included); player p's
        /// costs start at p * types. Null in hand-made snapshots; then the HUD shows the list price.
        public int[] unitCosts;
        /// Uint8Array, optional: research of each upgrade of the match data by each player (RESEARCH_NONE,
        /// RESEARCH_QUEUED or RESEARCH_DONE of UpgradesModule); player p's start at p * upgrades. Null in
        /// hand-made snapshots; then nothing is researched.
        public byte[] upgrades;
        /// Int32Array, optional: max hit points of each row with its owner's upgrades. Null in hand-made snapshots; then the type's.
        public int[] maxHp;
        /// Uint8Array, optional: aircraft (milestone-1 section 3.5), per row: the jet state (AIR_NONE 0,
        /// AIR_FLYING 1, AIR_RETURNING 2, AIR_DOCKED 3 of ConstantsModule). Null in hand-made snapshots; then every row is 0.
        public byte[] air;
        /// Uint8Array, optional: per row, an air building's free pads (0 for other rows). Null in hand-made snapshots.
        public byte[] freePads;
        /// Int32Array, optional: veterancy level of each row, 0 or 1 to 3. Null in hand-made snapshots; then 0.
        public int[] level;
        /// Int32Array, optional: the rally point of each row, 2 numbers each: x, y fixed point; x is NO_RALLY (-1)
        /// for a row without one. Null in hand-made snapshots; then no row has one.
        public int[] rally;
        /// Int32Array, optional: the orders of each row, PATH_FIELDS numbers each: the number of steps n (0 to
        /// PATH_STEPS), then n steps of kind, x, y (fixed point): the current order first, then the queued ones.
        /// Kinds: the ORDER_* codes (1 move, 2 attack-move, 3 attack: at the target's position, 4 hold: at the unit,
        /// 5 guard, 6 patrol: its goal, then its other end, 7 attack ground) and PATH_CAPTURE. null in hand-made snapshots.
        public int[] path;
        /// Vision of the simulation (VisionModule): per player, width * height codes VISION_UNSEEN,
        /// VISION_REMEMBERED or VISION_SEEN, row-major; player p's tiles start at p * width * height.
        public byte[] vision; // Uint8Array
        /// The enemy structures each player knows of, MEMORY_FIELDS numbers each: player, entity id,
        /// serial, type index, owner, x, y (fixed-point centre), hit points, construction ticks left;
        /// by player, then in the order of the simulation.
        public int[] memory; // Int32Array
        /// Power per player (PowerModule), POWER_FIELDS numbers each: supply, demand, level, effective
        /// level (POWER_NORMAL, POWER_SHORT, POWER_BLACKOUT), grace ticks left, speed percent, switched off (0 or 1).
        public int[] power; // Int32Array
        /// Capture points (CaptureModule), POINT_FIELDS numbers each, in the order of the map file:
        /// kind (POINT_PUMP, POINT_RADAR), tileX, tileY, owner (-1 = neutral), capture ticks so far,
        /// ticks the capture needs (0 while nobody captures), captor player (-1 = none).
        public int[] points; // Int32Array
        /// Superweapons (SuperweaponsModule), public to every player: SUPERWEAPON_FIELDS numbers per
        /// live superweapon structure, by entity index: entity id, owner, type index, charge ticks left
        /// (0 = ready), paused (1 while complete, charging and its owner's power is off), construction
        /// ticks left. Null in hand-made snapshots; then there are none.
        public int[] superweapons; // Int32Array, optional
        /// The superweapon uses under way, in firing order, STRIKE_FIELDS numbers each: owner, type index
        /// of the superweapon, target x, y (fixed point), ticks to the next shot (the first ends the
        /// warning), shots left. Null in hand-made snapshots; then there are none.
        public int[] strikes; // Int32Array, optional
        /// The match option `superweapons` is off: no superweapon can be built. TS optional: false = left out (on).
        public bool superweaponsOff;
        /// Player rank (PowersModule, section 3.4), RANK_FIELDS numbers per player: merit, rank (1 up),
        /// command points not spent. Null in hand-made snapshots; then every player is rank 1.
        public int[] ranks; // Int32Array, optional
        /// Rank powers, POWER_STATE_FIELDS numbers per player and power (at (player * powers + power) *
        /// POWER_STATE_FIELDS): owned (0 or 1), cooldown ticks left (0 = ready). Null: none owned.
        public int[] powers; // Int32Array, optional
        /// Per player and boost stat (BOOST_* of the simulation): ticks left of the boost; 0 = off.
        public int[] boosts; // Int32Array, optional
        /// The power effects at a point under way (strikes before they land, jam, smoke and heal areas),
        /// public to every player, ZONE_FIELDS numbers each: caster, power, x, y (fixed point), ticks to
        /// the end (a strike: to its landing), ticks since the cast.
        public int[] zones; // Int32Array, optional
    }

    /// TS: PlayRequest (page to worker), union on `kind`. Fields per variant:
    ///   "start": seed, mapJson, humanPlayer, speed
    ///   "intent": intent
    ///   "speed": speed
    ///   "pause": paused
    ///   "probe": request, typeIndex, tileX, tileY (would a build of this type at this tile pass its checks now?
    ///            Answered by a "probe" PlayEvent with the same request number). TS ProbeRequest = this class with kind "probe".
    ///   "saveReplay": no field (asks for the replay up to now; answered by a "replay" PlayEvent)
    public sealed class PlayRequest
    {
        public string kind; // "start", "intent", "speed", "pause", "probe", "saveReplay"
        public long seed; // start: CreateMatch checks [0, UINT32_MAX]; long as MatchOptions.seed (conventions 10.2)
        public JsonValue mapJson; // start: the parsed map.json (TS unknown)
        public int? humanPlayer; // start: player index, null = spectator
        public int speed; // start, speed: 1, 2, 4, 8 or SPEED_MAX
        public PlayerIntent intent; // intent
        public bool paused; // pause
        public int request; // probe: request number (the controller counts up from 1)
        public int typeIndex; // probe
        public int tileX; // probe
        public int tileY; // probe
    }

    /// TS: PlayEvent (worker to page), union on `kind`. Fields per variant:
    ///   "snapshot": snapshot
    ///   "probe": request, refusal
    ///   "replay": replay
    ///   "ended": result (sent once, after the last snapshot and before the final "replay" event)
    ///   "error": message (the worker stopped)
    public sealed class PlayEvent
    {
        public string kind; // "snapshot", "probe", "replay", "ended", "error"
        public Snapshot snapshot; // snapshot
        public int request; // probe: the number of the PlayRequest
        public string refusal; // probe: BuildRefusal text ("defeated", "not-buildable", "requires", "credits", "placement") or null = would pass
        public ReplayFile replay; // replay
        public MatchResult result; // ended (Rts.Matches.MatchResult)
        public string message; // error
    }

    /// Everything needed to run a match again: the seed, the map's identity and the human player's
    /// commands. The hashes let a second run prove that it is the same match.
    public sealed class ReplayFile
    {
        public int format; // TS: typeof REPLAY_FORMAT; always REPLAY_FORMAT
        public long seed; // in [0, UINT32_MAX]; long as MatchOptions.seed (conventions 10.2)
        public string mapName;
        /// SHA-256 of the map's source files, copied from map.json: the replay runs only on that map.
        /// TS Record<string, string>. A Dictionary has no JS key order: for ordered output go through
        /// Rts.Matches.MapFileModule.MAP_SOURCE_FILES (conventions section 11).
        public Dictionary<string, string> mapSources;
        public int? humanPlayer; // player index or null
        /// The human player's commands as scheduled, in the order they were submitted; seq = position in this list.
        public Command[] commands; // Rts.Sim.Command (TS AnyCommand[]); each one a copy, never shared with the world
        public int endTick; // world.tick when the replay was taken, [0, PLAY_MAX_TICKS]
        public uint[] hashes; // HashWorld at ticks 300, 600, ... up to endTick; length endTick / HASH_INTERVAL_TICKS
        public uint finalHash; // HashWorld at endTick, without the commands that wait for endTick
        public MatchResult result; // the result when the match was over at endTick, else null
    }
}
