// What is drawn of the world in each frame: the units, the structures and the resource nodes, as plain arrays that
// the display driver copies into Unity objects (docs/unity/unity-layer.md, section 7.4, part "feed"). Hand-written.
// It holds the rules of these TypeScript files; each rule below names its line:
// - src/render/match/feed.ts: the drawn rows, the kinds, the hit point byte, the aim.
// - src/render/units/vehicle-matrices.ts and infantry.ts: the tilt of a hull, the turret, the upright soldier, the
//   clip of each unit state. src/render/units/instancing.ts: slotPhase and the army colours.
// - src/render/units/baked-clips.ts: the clip clock. src/render/match/structures.ts: the slab, the growth while
//   built, the darker look of a structure as last seen, the bars. src/render/match/resources.ts: the memory of the
//   resource nodes, the size and the turn of a pile.
// Two rules are new in the Unity build: the facing is interpolated along the shorter arc (feed.ts:92 draws the latest
// facing), and the clip phase comes from the entity id (infantry.ts:148 uses the index in the feed).
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using Rts.Data;
using static Rts.Play.JsNumber;
using static Rts.Run.FootprintModule;

namespace Rts.Run
{
    /// The units to draw: entries 0..count-1, in snapshot row order (feed.ts:84). The arrays are kept between frames
    /// and grow by doubling; read only the first `count` entries. The display driver must not write them.
    public sealed class FeedUnits
    {
        public int count;
        public int[] id;                // entity index
        public uint[] serial;           // with id: one entity across slot reuse
        public long[] key;              // MatchFeed.KeyOf(id, serial)
        public int[] row;               // row in view.latest
        public int[] typeIndex;         // index into the match's unit types (prefab "Rts/Prefabs/<typeIds[typeIndex]>")
        public int[] kind;              // MatchFeed.KIND_*
        public int[] owner;             // player index
        public int[] state;             // ConstantsModule.STATE_*
        public uint[] colour;           // army colour 0xRRGGBBAA sRGB
        public double[] x;              // world units, interpolated
        public double[] y;              // ground height under (x, z)
        public double[] z;
        public double[] yawDegrees;     // body turn for Quaternion.Euler(0, yawDegrees, 0); on flat ground the same turn as rot*
        public double[] rotX;           // body rotation, Unity Quaternion(rotX, rotY, rotZ, rotW), unit length: the yaw
        public double[] rotY;           //   and, for a vehicle, the tilt to the ground
        public double[] rotZ;
        public double[] rotW;
        public double[] turretYawDegrees; // turret turn about the body's up axis, relative to the body, Unity sign
        public double[] aimRadians;     // world aim, simulation convention (0 = +x, PI / 2 = +z)
        public int[] clip;              // MatchFeed.CLIP_*
        public double[] clipPhase;      // [0, 1): offset of this copy in its clip, as a share of the clip's length
        public double[] health;         // (0, 1) when a bar is due, else MatchFeed.NO_BAR
        // Aircraft (new in slice 8, AirPose): y and the rotation above already carry the flight height and the bank.
        public double[] altitude;       // drawn height above the ground; 0 for a ground unit and a jet on its pad
        public long[] padHost;          // a docked jet: the key of the air building it stands on; else -1
        public int[] pad;               // a docked jet: its pad of padHost (0-based); else -1
    }

    /// The structures to draw: entries 0..count-1, in the order of Sight.structures. Same array rules as FeedUnits.
    public sealed class FeedStructures
    {
        public int count;
        public int[] id;
        public uint[] serial;
        public long[] key;              // MatchFeed.KeyOf(id, serial)
        public int[] row;               // row in view.latest; -1 when not current
        public int[] typeIndex;
        public int[] owner;
        public bool[] current;          // false: as last seen (none of its tiles in view)
        public uint[] colour;           // army colour, shaded by REMEMBERED_SHADE when not current
        public double[] x;              // footprint centre, world units
        public double[] y;              // slab top = model floor
        public double[] z;
        public double[] grow;           // height scale of the model: GROW_START..1, 1 when complete
        public double[] slabCentreY;    // centre of the slab box (a unit cube scaled by slabSide, slabHeight, slabSide)
        public double[] slabHeight;     // slab top - slab bottom
        public double[] slabSide;       // footprint + 2 * SLAB_MARGIN
        public int[] slabMaterial;      // MatchMaterials.SLAB or MatchMaterials.SLAB_REMEMBERED
        public double[] health;         // [0, 1] when a bar is due, else MatchFeed.NO_BAR
        public double[] construction;   // progress [0, 1] while built, else MatchFeed.COMPLETE
        /// The turret slot of a structure with a weapon (a defence, milestone-1 slice 4): its turn about the up axis,
        /// Unity sign, from the facing that the simulation turns toward the target. 0 for other structures and for
        /// one as last seen.
        public double[] turretYawDegrees;
    }

    /// One entry per node of the map file, in its order; count never changes. x, y, z and yawDegrees are fixed per
    /// node. While a node is not shown, scale is PILE_MIN_SCALE and amount is 0.
    public sealed class FeedResources
    {
        public int count;
        public bool[] shown;            // explored, and the remembered amount is above 0
        public double[] x;              // tile centre, world units
        public double[] y;              // ground height
        public double[] z;
        public double[] scale;          // uniform scale of the pile: PILE_MIN_SCALE..1
        public double[] yawDegrees;     // turn of the pile, for Quaternion.Euler(0, yawDegrees, 0)
        public double[] amount;         // remembered amount / full amount, [0, 1]
        public bool[] spent;            // explored, and the remembered amount is 0 (new in the Unity build: the empty pit)
    }

    /// One box of a crystal pile, in pile space (resources.ts:30-38). The driver makes a 1 x 1 x 1 cube per piece with
    /// localPosition (x, y, z), localRotation Euler(rxDegrees, ryDegrees, rzDegrees), localScale (width, height, depth).
    public sealed class CrystalPiece
    {
        public double width, height, depth;             // world units at pile scale 1
        public double x, y, z;                          // centre
        public double rxDegrees, ryDegrees, rzDegrees;  // the radians of the TypeScript times 180 / PI
        public int material;            // MatchMaterials.CRYSTAL_LIGHT, CRYSTAL_MID or CRYSTAL_DEEP
    }

    /// What is drawn of the world each frame. Made once by MatchApp; Update once per frame, after the snapshots of the
    /// frame went into the view and the sight.
    public sealed class MatchFeed
    {
        // Feed kinds (src/render/types.ts:12-18).
        public const int KIND_NONE = -1;            // a structure, or a type id the table does not list
        public const int KIND_INFANTRY_RIFLE = 0;
        public const int KIND_INFANTRY_ROCKET = 1;
        public const int KIND_VEHICLE_SCOUT = 2;
        public const int KIND_VEHICLE_TANK = 3;
        public const int KIND_VEHICLE_HARVESTER = 4;
        public const int KIND_COUNT = 5;

        // Clips (infantry.ts:62-68). CLIP_NAMES[clip] is the name of the clip on the Animation component.
        public const int CLIP_IDLE = 0;
        public const int CLIP_WALK = 1;
        public const int CLIP_FIRE = 2;
        public static readonly string[] CLIP_NAMES = { "idle", "walk", "fire" };
        /// Cross-fade between two clips of one copy, in seconds. New in the Unity build: the browser build switches at once.
        public const double CLIP_FADE_SECONDS = 0.15;

        public const int FULL_HP = 255;             // feed.ts:29
        public const double NO_BAR = -1;
        public const double COMPLETE = -1;
        public const int INITIAL_CAPACITY = 192;    // play-page.ts:52; the arrays grow beyond it
        public const double GROW_START = 0.15;      // structures.ts:47
        public const double REMEMBERED_SHADE = 0.55; // structures.ts:49
        public const double SLAB_MARGIN = 0.1;      // structures.ts:43
        public const double SLAB_SINK = 0.3;        // structures.ts:44
        public const double PILE_MIN_SCALE = 0.35;  // resources.ts:27

        /// Army colours by owner, 0xRRGGBBAA sRGB (contract section 5, team-colors.ts:5).
        public static readonly uint[] TEAM_COLOURS = { 0x2F6FE4FFu, 0xD8433AFFu };

        /// The five boxes of a pile, in the order of resources.ts:32-36; degrees computed from the TypeScript radians.
        public static readonly CrystalPiece[] CRYSTAL_PIECES =
        {
            Piece(0.22, 0.7, 0.22, 0, 0.32, 0, 0.1, 0.4, 0.08, MatchMaterials.CRYSTAL_LIGHT),
            Piece(0.18, 0.5, 0.18, 0.24, 0.2, 0.1, 0.2, 0.9, -0.35, MatchMaterials.CRYSTAL_MID),
            Piece(0.18, 0.46, 0.18, -0.22, 0.18, 0.14, -0.25, 0.2, 0.3, MatchMaterials.CRYSTAL_MID),
            Piece(0.16, 0.4, 0.16, 0.06, 0.15, -0.24, -0.35, 1.2, 0.1, MatchMaterials.CRYSTAL_DEEP),
            Piece(0.14, 0.32, 0.14, -0.12, 0.12, -0.18, 0.3, 0.6, 0.25, MatchMaterials.CRYSTAL_LIGHT),
        };

        /// Steps of a full turn of a facing (feed.ts:30: RADIANS_PER_FACING = 2 PI / 1024).
        private const int FACING_STEPS = 1024;
        private const int HALF_TURN_STEPS = 512;
        private const int FACING_MASK = 1023;
        /// id * SERIAL_SPAN + serial names one entity across slot reuse (as SightModule.EntityKey).
        private const long SERIAL_SPAN = 4294967296L;

        /// Type id per type index: the prefab name "Rts/Prefabs/<typeId>".
        public readonly string[] typeIds;
        public readonly FeedUnits units;
        public readonly FeedStructures structures;
        public readonly FeedResources resources;

        /// The shared clip clock in seconds: the sum of the steps given to Update, from 0. Never wrapped (Unity's
        /// WrapMode.Loop wraps the clip time). baked-clips.ts:54-61 moves its clock the same way.
        public double animationSeconds { get; private set; }

        private readonly MatchView view;
        private readonly Sight sight;
        private readonly Heightfield ground;
        private readonly Func<double, double, double> heightAt;
        private readonly UnitTypeDef[] unitTypes;
        private readonly ResourceNode[] nodes;
        /// Per type index: the feed kind, or KIND_NONE for a structure.
        private readonly int[] kinds;
        /// Per node: has its tile been in view, and its amount then (resources.ts:61-62).
        private readonly bool[] explored;
        private readonly int[] seenAmount;
        // Scratch values, so that a frame allocates nothing.
        private readonly GroundPoint position = new GroundPoint();
        private readonly GroundPoint targetPosition = new GroundPoint();
        private readonly double[] basis = new double[9];
        private readonly double[] rotation = new double[4];
        // Aircraft poses by entity key, kept between frames; frames counted for dropping the poses of gone keys.
        private readonly Dictionary<long, AirPose.Memory> airPoses = new Dictionary<long, AirPose.Memory>();
        private readonly List<long> goneAirKeys = new List<long>();
        private int airFrame;
        private double frameSeconds;
        // Game time of the last frame, in seconds (latest tick + alpha): AirPose moves in game time, so a jet lands as
        // fast, in ticks, at every speed. Negative before the first frame.
        private double lastGameSeconds = -1;
        private readonly FootprintGround footprintGround = new FootprintGround();

        /// Makes the feed. Throws SimException for a null argument and for a unit type that is not a structure and
        /// has no kind (feed.ts:39-52). `nodes` are the map file's nodes with their full amounts; the feed keeps the
        /// array and never writes it.
        public MatchFeed(MatchView view, Sight sight, Heightfield ground, UnitTypeDef[] unitTypes, ResourceNode[] nodes)
        {
            if (view == null) throw new SimException("match feed: the view is null");
            if (sight == null) throw new SimException("match feed: the sight is null");
            if (ground == null) throw new SimException("match feed: the ground is null");
            if (unitTypes == null) throw new SimException("match feed: the unit types are null");
            if (nodes == null) throw new SimException("match feed: the resource nodes are null");
            this.view = view;
            this.sight = sight;
            this.ground = ground;
            this.unitTypes = unitTypes;
            this.nodes = nodes;
            heightAt = ground.HeightAt;
            kinds = KindsOf(unitTypes);
            typeIds = new string[unitTypes.Length];
            for (int i = 0; i < unitTypes.Length; i++) typeIds[i] = unitTypes[i].id;
            units = NewUnits(INITIAL_CAPACITY);
            structures = NewStructures(INITIAL_CAPACITY);
            resources = NewResources(nodes, ground);
            explored = new bool[nodes.Length];
            seenAmount = new int[nodes.Length];
            animationSeconds = 0;
        }

        /// Rebuilds units, structures and resources from view.latest, view.previous, the sight and the ground.
        /// alpha: view.Alpha of this frame, in [0, 1]; MatchApp computes it once per frame for every part. stepMs: the
        /// frame step in milliseconds, finite and >= 0.
        /// Precondition: sight.Update ran on view.latest. Throws SimException when a rule cannot hold.
        public void Update(double alpha, double stepMs)
        {
            // baked-clips.ts:54-61: a negative or non-finite step throws; the clock moves by the step.
            if (!IsFinite(stepMs) || stepMs < 0)
            {
                throw new SimException("match feed: the time step must be a finite number of milliseconds at or above 0, got " + stepMs);
            }
            if (!IsFinite(alpha) || alpha < 0 || alpha > 1) throw new SimException("match feed: the blend factor must lie in [0, 1], got " + alpha);
            animationSeconds += stepMs / 1000;
            Snapshot latest = view.latest;
            if (latest == null)
            {
                // feed.ts:81-82: nothing is drawn before the first snapshot.
                Clear();
                return;
            }
            if (sight.drawn.Length != latest.count) throw new SimException("match feed: sight was not updated for the latest snapshot");
            airFrame += 1;
            double gameSeconds = (latest.tick + alpha) / ConstantsModule.TICKS_PER_SECOND;
            frameSeconds = lastGameSeconds < 0 ? 0 : Max(0, gameSeconds - lastGameSeconds);
            lastGameSeconds = gameSeconds;
            BuildUnits(latest, alpha);
            DropGoneAirPoses();
            BuildStructures();
            BuildResources(latest);
        }

        /// Sets units.count and structures.count to 0 and every resources.shown to false. The memory of the resource
        /// nodes stays; the next Update fills the arrays again.
        public void Clear()
        {
            units.count = 0;
            structures.count = 0;
            for (int i = 0; i < resources.count; i++) { resources.shown[i] = false; resources.spent[i] = false; }
        }

        /// The feed kind of a type id of the match data (feed.ts kindOfTypeId), or KIND_NONE for a structure or an
        /// unknown id. The kind follows the role (feed.ts builtInKind): harvesters, rocket infantry, other infantry,
        /// heavy vehicles (tanks), other vehicles (cars).
        public static int KindOfTypeId(string typeId)
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            for (int t = 0; t < types.Length; t++)
            {
                UnitTypeDef type = types[t];
                if (type.id != typeId) continue;
                if (type.structure != null) return KIND_NONE;
                if (type.harvester != null) return KIND_VEHICLE_HARVESTER;
                string armour = MatchDataModule.MATCH_DATA.armorClasses[type.armorClass];
                if (armour == "infantry")
                {
                    bool rocket = type.weapon != null && MatchDataModule.MATCH_DATA.damageTypes[type.weapon.damageType] == "rocket";
                    return rocket ? KIND_INFANTRY_ROCKET : KIND_INFANTRY_RIFLE;
                }
                return armour == "heavy" ? KIND_VEHICLE_TANK : KIND_VEHICLE_SCOUT;
            }
            return KIND_NONE;
        }

        /// id * 2^32 + serial: one key per entity across slot reuse. Exact in a long for every int id.
        public static long KeyOf(int id, uint serial)
        {
            return (long)id * SERIAL_SPAN + serial;
        }

        /// slotPhase of instancing.ts:174-180: a hash of the slot to [0, 1).
        public static double SlotPhase(int slot)
        {
            // JS: Math.imul(slot + 1, ...) wraps slot + 1 to 32 bits, so the wrap of int.MaxValue + 1 is the rule.
            int h = Js.Imul(unchecked(slot + 1), unchecked((int)0x9e3779b1));
            h ^= (int)(unchecked((uint)h) >> 16); // JS: h >>> 16
            h = Js.Imul(h, unchecked((int)0x85ebca6b));
            h ^= (int)(unchecked((uint)h) >> 13); // JS: h >>> 13
            return (double)unchecked((uint)h) / 4294967296.0; // JS: (h >>> 0) / 2^32
        }

        /// TEAM_COLOURS[owner]; throws SimException for another owner (team-colors.ts:9-12).
        public static uint TeamColour(int owner)
        {
            if (owner < 0 || owner >= TEAM_COLOURS.Length) throw new SimException("match feed: no team colour for owner " + owner);
            return TEAM_COLOURS[owner];
        }

        /// r, g, b each times `factor`, JsNumber.Round, clamped to [0, 255]; alpha unchanged (structures.ts:141-145,
        /// :295-299). Throws SimException for a factor that is not finite.
        public static uint ShadeColour(uint rgba, double factor)
        {
            if (!IsFinite(factor)) throw new SimException("match feed: the shade factor must be finite, got " + factor);
            uint r = ShadeChannel(rgba >> 24, factor);
            uint g = ShadeChannel(rgba >> 16, factor);
            uint b = ShadeChannel(rgba >> 8, factor);
            return (r << 24) | (g << 16) | (b << 8) | (rgba & 0xFFu);
        }

        private static uint ShadeChannel(uint shifted, double factor)
        {
            double value = Round((shifted & 0xFFu) * factor);
            // In [0, 255] after the clamp: the cast is exact.
            return (uint)Min(255, Max(0, value));
        }

        private static CrystalPiece Piece(double width, double height, double depth, double x, double y, double z, double rx, double ry, double rz, int material)
        {
            return new CrystalPiece
            {
                width = width,
                height = height,
                depth = depth,
                x = x,
                y = y,
                z = z,
                rxDegrees = rx * 180 / PI,
                ryDegrees = ry * 180 / PI,
                rzDegrees = rz * 180 / PI,
                material = material,
            };
        }

        /// Per type index: the feed kind, or KIND_NONE for a structure (feed.ts:39-52).
        private static int[] KindsOf(UnitTypeDef[] unitTypes)
        {
            int[] result = new int[unitTypes.Length];
            for (int typeIndex = 0; typeIndex < unitTypes.Length; typeIndex++)
            {
                UnitTypeDef type = unitTypes[typeIndex];
                if (type == null) throw new SimException("match feed: unit type " + typeIndex + " is null");
                if (type.structure != null)
                {
                    result[typeIndex] = KIND_NONE;
                    continue;
                }
                int kind = KindOfTypeId(type.id);
                if (kind == KIND_NONE) throw new SimException("match feed: unit type \"" + type.id + "\" has no drawn kind");
                result[typeIndex] = kind;
            }
            return result;
        }

        // ---------------------------------------------------------------- units

        private void BuildUnits(Snapshot latest, double alpha)
        {
            byte[] drawn = sight.drawn;
            units.count = 0;
            for (int row = 0; row < latest.count; row++)
            {
                int typeIndex = latest.typeIndex[row];
                if (typeIndex >= kinds.Length) throw new SimException("match feed: row " + row + " has unknown type index " + typeIndex);
                int kind = kinds[typeIndex];
                // feed.ts:86: a unit kind, drawn for the viewer.
                if (kind == KIND_NONE || drawn[row] != 1) continue;
                int entry = units.count;
                if (entry == units.id.Length) GrowUnits();
                WriteUnit(entry, latest, row, typeIndex, kind, alpha);
                units.count = entry + 1;
            }
        }

        private void WriteUnit(int entry, Snapshot latest, int row, int typeIndex, int kind, double alpha)
        {
            // view.ts:92-105: the interpolated position; a new entity stands at its latest position.
            view.PositionOf(row, alpha, position);
            double x = position.x;
            double z = position.z;
            double y = ground.HeightAt(x, z); // vehicle-matrices.ts:31, infantry.ts:147

            // The facing in steps, interpolated along the shorter arc (new in the Unity build). A turn of exactly half
            // a circle goes the negative way.
            double facingSteps = latest.facing[row];
            int previousRow = view.PreviousRow(row);
            if (previousRow >= 0)
            {
                int latestFacing = latest.facing[row];
                int previousFacing = view.previous.facing[previousRow];
                int delta = ((latestFacing - previousFacing + HALF_TURN_STEPS) & FACING_MASK) - HALF_TURN_STEPS; // in [-512, 511]
                facingSteps = previousFacing + delta * alpha;
                if (facingSteps < 0) facingSteps += FACING_STEPS;
                else if (facingSteps >= FACING_STEPS) facingSteps -= FACING_STEPS;
            }
            double facing = facingSteps * 2 * PI / FACING_STEPS; // feed.ts:30, :92

            double aim = AimOf(latest, row, x, z, facing, alpha);
            int state = latest.state[row];
            bool infantry = kind == KIND_INFANTRY_RIFLE || kind == KIND_INFANTRY_ROCKET; // infantry.ts:74-77
            // infantry.ts:145-146: a soldier turns his whole body to the aim while he fires.
            bool firing = infantry && state == ConstantsModule.STATE_ATTACKING;
            double body = firing ? aim : facing;
            // Contract 7.2: the yaw of a facing f is -360 f / 1024, written so that it holds to the last bit.
            double yaw = firing ? FeedGeometry.YawDegreesOfRadians(aim) : -(facingSteps * 360) / FACING_STEPS;

            // Vehicles tilt to the ground (vehicle-matrices.ts:31-54); soldiers stand upright (infantry.ts:281-301).
            if (infantry) FeedGeometry.UprightBasis(body, basis);
            else FeedGeometry.VehicleBasis(heightAt, x, z, body, basis);
            FeedGeometry.QuaternionOfBasis(basis, rotation);

            int id = latest.id[row];
            uint serial = latest.serial[row];
            int owner = latest.owner[row];
            units.id[entry] = id;
            units.serial[entry] = serial;
            units.key[entry] = KeyOf(id, serial);
            units.row[entry] = row;
            units.typeIndex[entry] = typeIndex;
            units.kind[entry] = kind;
            units.owner[entry] = owner;
            units.state[entry] = state;
            units.colour[entry] = TeamColour(owner);
            units.x[entry] = x;
            units.y[entry] = y;
            units.z[entry] = z;
            units.yawDegrees[entry] = yaw;
            units.rotX[entry] = rotation[0];
            units.rotY[entry] = rotation[1];
            units.rotZ[entry] = rotation[2];
            units.rotW[entry] = rotation[3];
            // vehicle-matrices.ts:60-81: the turret turns by aim - facing about the hull's up axis. No wrap, as the TS.
            units.turretYawDegrees[entry] = FeedGeometry.YawDegreesOfRadians(aim - body);
            units.aimRadians[entry] = aim;
            units.clip[entry] = ClipOf(state);
            units.clipPhase[entry] = SlotPhase(id); // instancing.ts:174-180, by entity id (new in the Unity build)
            // The snapshot's max hit points carry the owner's upgrades (section 3.3).
            units.health[entry] = HealthOf(latest.hp[row], HudModelModule.MaxHpOf(latest, row, unitTypes[typeIndex]));
            units.altitude[entry] = 0;
            units.padHost[entry] = -1;
            units.pad[entry] = -1;
            if (unitTypes[typeIndex].air != null) WriteAir(entry, latest, row, unitTypes[typeIndex], yaw);
        }

        /// An aircraft's drawn flight (AirPose): its pose memory steps one frame; y rises by the height and the
        /// rotation turns to the smoothed yaw and the bank. A docked jet names the air building and pad it stands on.
        private void WriteAir(int entry, Snapshot latest, int row, UnitTypeDef type, double yaw)
        {
            long key = units.key[entry];
            int airState = latest.air != null ? latest.air[row] : 0;
            if (!airPoses.TryGetValue(key, out AirPose.Memory memory))
            {
                memory = new AirPose.Memory();
                airPoses.Add(key, memory);
            }
            // A docked jet turns to face out of its building, along +x (yaw 0): the air buildings' pads are on that side.
            AirPose.Step(memory, type, airState, airState == ConstantsModule.AIR_DOCKED ? 0 : yaw, frameSeconds);
            memory.frame = airFrame;
            units.altitude[entry] = memory.height;
            units.y[entry] += memory.height;
            units.yawDegrees[entry] = memory.yawDegrees;
            AirPose.Rotation(memory.yawDegrees, memory.bankDegrees, rotation);
            units.rotX[entry] = rotation[0];
            units.rotY[entry] = rotation[1];
            units.rotZ[entry] = rotation[2];
            units.rotW[entry] = rotation[3];
            if (airState != ConstantsModule.AIR_DOCKED) return;
            for (int s = 0; s < latest.count; s++)
            {
                StructureDef structure = unitTypes[latest.typeIndex[s]].structure;
                if (structure == null || (structure.pads ?? 0) == 0 || latest.owner[s] != latest.owner[row]) continue;
                int radius = unitTypes[latest.typeIndex[s]].radius;
                if (Abs(latest.x[row] - latest.x[s]) > radius || Abs(latest.y[row] - latest.y[s]) > radius) continue;
                int k = AirPose.PadIndexAt(latest.x[s], latest.y[s], radius, structure.pads.Value, latest.x[row], ground.width, ground.height);
                if (k < 0 || latest.y[row] != latest.y[s]) continue;
                units.padHost[entry] = KeyOf(latest.id[s], latest.serial[s]);
                units.pad[entry] = k;
                return;
            }
        }

        /// Forgets the poses of aircraft that were not drawn this frame.
        private void DropGoneAirPoses()
        {
            goneAirKeys.Clear();
            foreach (KeyValuePair<long, AirPose.Memory> pair in airPoses)
            {
                if (pair.Value.frame != airFrame) goneAirKeys.Add(pair.Key);
            }
            foreach (long key in goneAirKeys) airPoses.Remove(key);
        }

        /// feed.ts:112-119, between interpolated positions: from the unit to its target; the facing when it has no
        /// target or stands on the target's point.
        private double AimOf(Snapshot latest, int row, double x, double z, double facing, double alpha)
        {
            int target = latest.targetRow[row];
            if (target < 0) return facing;
            if (target >= latest.count)
            {
                throw new SimException("match feed: row " + row + " has target row " + target + " outside the snapshot (" + latest.count + " rows)");
            }
            view.PositionOf(target, alpha, targetPosition);
            double dx = targetPosition.x - x;
            double dz = targetPosition.z - z;
            return dx == 0 && dz == 0 ? facing : Atan2(dz, dx);
        }

        /// infantry.ts:62-68: idle, walk, fire by unit state.
        private static int ClipOf(int state)
        {
            switch (state)
            {
                case ConstantsModule.STATE_IDLE: return CLIP_IDLE;
                case ConstantsModule.STATE_MOVING: return CLIP_WALK;
                case ConstantsModule.STATE_ATTACKING: return CLIP_FIRE;
                default: throw new SimException("match feed: unknown unit state " + state);
            }
        }

        /// feed.ts:96: the byte max(1, round(255 * hp / maxHp)), the product first, then a real division. A bar is due
        /// when the byte is below 255 (health-bars.ts:60-62); its fraction is byte / 255 (health-bars.ts:141).
        private static double HealthOf(int hp, int maxHp)
        {
            double hpByte = Max(1, Round((double)((long)FULL_HP * hp) / maxHp));
            return hpByte < FULL_HP ? hpByte / 255.0 : NO_BAR;
        }

        private void GrowUnits()
        {
            int capacity = units.id.Length * 2;
            units.id = Grown(units.id, capacity);
            units.serial = Grown(units.serial, capacity);
            units.key = Grown(units.key, capacity);
            units.row = Grown(units.row, capacity);
            units.typeIndex = Grown(units.typeIndex, capacity);
            units.kind = Grown(units.kind, capacity);
            units.owner = Grown(units.owner, capacity);
            units.state = Grown(units.state, capacity);
            units.colour = Grown(units.colour, capacity);
            units.x = Grown(units.x, capacity);
            units.y = Grown(units.y, capacity);
            units.z = Grown(units.z, capacity);
            units.yawDegrees = Grown(units.yawDegrees, capacity);
            units.rotX = Grown(units.rotX, capacity);
            units.rotY = Grown(units.rotY, capacity);
            units.rotZ = Grown(units.rotZ, capacity);
            units.rotW = Grown(units.rotW, capacity);
            units.turretYawDegrees = Grown(units.turretYawDegrees, capacity);
            units.aimRadians = Grown(units.aimRadians, capacity);
            units.clip = Grown(units.clip, capacity);
            units.clipPhase = Grown(units.clipPhase, capacity);
            units.health = Grown(units.health, capacity);
            units.altitude = Grown(units.altitude, capacity);
            units.padHost = Grown(units.padHost, capacity);
            units.pad = Grown(units.pad, capacity);
        }

        private static FeedUnits NewUnits(int capacity)
        {
            return new FeedUnits
            {
                count = 0,
                id = new int[capacity],
                serial = new uint[capacity],
                key = new long[capacity],
                row = new int[capacity],
                typeIndex = new int[capacity],
                kind = new int[capacity],
                owner = new int[capacity],
                state = new int[capacity],
                colour = new uint[capacity],
                x = new double[capacity],
                y = new double[capacity],
                z = new double[capacity],
                yawDegrees = new double[capacity],
                rotX = new double[capacity],
                rotY = new double[capacity],
                rotZ = new double[capacity],
                rotW = new double[capacity],
                turretYawDegrees = new double[capacity],
                aimRadians = new double[capacity],
                clip = new int[capacity],
                clipPhase = new double[capacity],
                health = new double[capacity],
                altitude = new double[capacity],
                padHost = new long[capacity],
                pad = new int[capacity],
            };
        }

        // ---------------------------------------------------------------- structures

        /// Sight.structures in list order: current, or as last seen (play-page.ts:402).
        private void BuildStructures()
        {
            List<SeenStructure> seen = sight.structures;
            structures.count = 0;
            for (int entry = 0; entry < seen.Count; entry++)
            {
                if (entry == structures.id.Length) GrowStructures();
                WriteStructure(entry, seen[entry]);
                structures.count = entry + 1;
            }
        }

        private void WriteStructure(int entry, SeenStructure seen)
        {
            int typeIndex = seen.typeIndex;
            if (typeIndex < 0 || typeIndex >= unitTypes.Length || unitTypes[typeIndex].structure == null)
            {
                throw new SimException("match feed: type index " + typeIndex + " is not a structure type");
            }
            UnitTypeDef type = unitTypes[typeIndex];
            int footprint = type.structure.footprint;
            // structures.ts:136-140 with footprint.ts: the slab top is the floor of the model.
            FootprintGround_(heightAt, seen.tileX, seen.tileY, footprint, footprintGround);
            double top = footprintGround.max + SLAB_RISE;
            double bottom = footprintGround.min - SLAB_SINK;

            // structures.ts:326-330: progress while built; complete when no construction is left.
            bool building = seen.constructionLeft > 0;
            double progress = COMPLETE;
            if (building)
            {
                int buildTicks = type.build == null ? 0 : type.build.ticks; // structures.ts:272
                if (buildTicks == 0) throw new SimException("match feed: type index " + typeIndex + " is under construction but has no build time");
                progress = Min(1, Max(0, 1 - (double)seen.constructionLeft / buildTicks));
            }

            // structures.ts:141, :295-299: a structure as last seen is darker, and so is its slab.
            uint team = TeamColour(seen.owner);
            int id = seen.ref_.id;
            uint serial = seen.ref_.serial;
            structures.id[entry] = id;
            structures.serial[entry] = serial;
            structures.key[entry] = KeyOf(id, serial);
            structures.row[entry] = seen.row;
            structures.typeIndex[entry] = typeIndex;
            structures.owner[entry] = seen.owner;
            structures.current[entry] = seen.current;
            structures.colour[entry] = seen.current ? team : ShadeColour(team, REMEMBERED_SHADE);
            structures.x[entry] = seen.tileX + footprint / 2.0;
            structures.y[entry] = top;
            structures.z[entry] = seen.tileY + footprint / 2.0;
            // structures.ts:148: the model grows in height from GROW_START to 1 while built.
            structures.grow[entry] = building ? GROW_START + (1 - GROW_START) * progress : 1;
            structures.slabCentreY[entry] = (top + bottom) / 2;
            structures.slabHeight[entry] = top - bottom;
            structures.slabSide[entry] = footprint + 2 * SLAB_MARGIN; // structures.ts:143
            structures.slabMaterial[entry] = seen.current ? MatchMaterials.SLAB : MatchMaterials.SLAB_REMEMBERED;
            // structures.ts:155-156: a bar when damaged or under construction.
            structures.health[entry] = seen.hp < type.maxHp || building ? Min(1, Max(0, (double)seen.hp / type.maxHp)) : NO_BAR;
            structures.construction[entry] = progress;
            // Contract 7.2: the yaw of a facing f is -360 f / 1024. The structure's root has no turn.
            structures.turretYawDegrees[entry] = type.weapon != null && seen.row >= 0 ? -(view.latest.facing[seen.row] * 360.0) / FACING_STEPS : 0;
        }

        private void GrowStructures()
        {
            int capacity = structures.id.Length * 2;
            structures.id = Grown(structures.id, capacity);
            structures.serial = Grown(structures.serial, capacity);
            structures.key = Grown(structures.key, capacity);
            structures.row = Grown(structures.row, capacity);
            structures.typeIndex = Grown(structures.typeIndex, capacity);
            structures.owner = Grown(structures.owner, capacity);
            structures.current = Grown(structures.current, capacity);
            structures.colour = Grown(structures.colour, capacity);
            structures.x = Grown(structures.x, capacity);
            structures.y = Grown(structures.y, capacity);
            structures.z = Grown(structures.z, capacity);
            structures.grow = Grown(structures.grow, capacity);
            structures.slabCentreY = Grown(structures.slabCentreY, capacity);
            structures.slabHeight = Grown(structures.slabHeight, capacity);
            structures.slabSide = Grown(structures.slabSide, capacity);
            structures.slabMaterial = Grown(structures.slabMaterial, capacity);
            structures.health = Grown(structures.health, capacity);
            structures.construction = Grown(structures.construction, capacity);
            structures.turretYawDegrees = Grown(structures.turretYawDegrees, capacity);
        }

        private static FeedStructures NewStructures(int capacity)
        {
            return new FeedStructures
            {
                count = 0,
                id = new int[capacity],
                serial = new uint[capacity],
                key = new long[capacity],
                row = new int[capacity],
                typeIndex = new int[capacity],
                owner = new int[capacity],
                current = new bool[capacity],
                colour = new uint[capacity],
                x = new double[capacity],
                y = new double[capacity],
                z = new double[capacity],
                grow = new double[capacity],
                slabCentreY = new double[capacity],
                slabHeight = new double[capacity],
                slabSide = new double[capacity],
                slabMaterial = new int[capacity],
                health = new double[capacity],
                construction = new double[capacity],
                turretYawDegrees = new double[capacity],
            };
        }

        // ---------------------------------------------------------------- resource nodes

        /// The fixed values of each node: the tile centre (resources.ts:69-70), the ground under it (:77) and the turn
        /// of its pile. A turn of slotPhase(i) * 2 PI radians maps the model's +x to (cos t, 0, -sin t) (resources.ts:77,
        /// :90-104), which is +t in Unity degrees.
        private static FeedResources NewResources(ResourceNode[] nodes, Heightfield ground)
        {
            int count = nodes.Length;
            FeedResources result = new FeedResources
            {
                count = count,
                shown = new bool[count],
                x = new double[count],
                y = new double[count],
                z = new double[count],
                scale = new double[count],
                yawDegrees = new double[count],
                amount = new double[count],
                spent = new bool[count],
            };
            for (int i = 0; i < count; i++)
            {
                ResourceNode node = nodes[i];
                if (node == null) throw new SimException("match feed: resource node " + i + " is null");
                double x = node.tileX + 0.5;
                double z = node.tileY + 0.5;
                result.x[i] = x;
                result.y[i] = ground.HeightAt(x, z);
                result.z[i] = z;
                result.yawDegrees[i] = SlotPhase(i) * 360;
                result.scale[i] = PILE_MIN_SCALE;
                result.amount[i] = 0;
            }
            return result;
        }

        /// resources.ts:66-79. The memory is updated every frame, also for the nodes that are not shown.
        private void BuildResources(Snapshot latest)
        {
            int[] amounts = latest.resourceAmount;
            if (amounts.Length != nodes.Length) throw new SimException("match feed: " + amounts.Length + " resource amounts for " + nodes.Length + " nodes");
            for (int i = 0; i < nodes.Length; i++)
            {
                // resources.ts:71-74: a node in view is explored, and its amount is remembered.
                if (sight.IsVisible(resources.x[i], resources.z[i]))
                {
                    explored[i] = true;
                    seenAmount[i] = amounts[i];
                }
                // resources.ts:75: shown when explored and the remembered amount is above 0.
                bool shown = explored[i] && seenAmount[i] > 0;
                resources.shown[i] = shown;
                resources.spent[i] = explored[i] && seenAmount[i] <= 0;
                if (!shown)
                {
                    resources.scale[i] = PILE_MIN_SCALE;
                    resources.amount[i] = 0;
                    continue;
                }
                // resources.ts:76: the pile shrinks with the remembered share of the full amount.
                double fraction = Min(1, (double)seenAmount[i] / nodes[i].amount);
                resources.scale[i] = PILE_MIN_SCALE + (1 - PILE_MIN_SCALE) * fraction;
                resources.amount[i] = Max(0, fraction);
            }
        }

        // ---------------------------------------------------------------- arrays

        /// A copy of `values` in a new array of `capacity` entries.
        private static T[] Grown<T>(T[] values, int capacity)
        {
            T[] result = new T[capacity];
            Array.Copy(values, result, values.Length);
            return result;
        }
    }
}
