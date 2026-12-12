// Port of src/play/sight.ts (docs/unity/port-conventions.md).
// What one player sees: the fog of war, the entities that are drawn and the structures it
// knows of (play-spec section 8). The fog and the remembered structures are the simulation's
// vision (src/sim/vision.ts), carried by the snapshot: one computation for the picture and the
// rules. With viewer null everything is in view.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Play.TypesModule;
using static Rts.Play.ProtocolModule;

namespace Rts.Play
{
    public static class SightModule
    {
        // internal: class Sight (same file, other class) uses it as SightModule.HALF_TILE.
        internal const int HALF_TILE = FP_ONE >> 1; // 512, fixed point

        /// Above any serial (a Uint32), so that `id * SERIAL_SPAN + serial` names one entity across slot reuse.
        // TS: 2 ** 32. Above the int range: long.
        internal const long SERIAL_SPAN = 4294967296L;

        /// The key is below 2^48: a long holds it exactly, as the JS number does.
        internal static long EntityKey(EntityRef ref_) // ref_: TS `ref` (C# keyword)
        {
            return (long)ref_.id * SERIAL_SPAN + ref_.serial;
        }

        /// JS: Number.isInteger is always true for an int; only the range check is left.
        private static void CheckMapSize(MapSize map)
        {
            foreach (int side in new int[] { map.width, map.height })
            {
                if (side < 1) throw new SimException("sight: map sides must be positive integers, got " + map.width + " x " + map.height);
            }
        }

        private static void CheckViewer(int? viewer)
        {
            if (viewer != null && viewer.Value < 0)
            {
                throw new SimException("sight: viewer must be null or a player index, got " + viewer.Value);
            }
        }

        public static Sight CreateSight(MapSize map, UnitTypeDef[] unitTypes, int? viewer)
        {
            CheckMapSize(map);
            CheckViewer(viewer);
            // width * height is an int; a map above 2^31 tiles throws OverflowException in the checked build.
            return new Sight(map.width, map.height, unitTypes, viewer);
        }
    }

    /// TS: type MapSize = { width: number; height: number } (not exported in TS). Public because CreateSight
    /// takes it and ControllerDeps.map uses it (one shared class; the controller test passes one object to both).
    public sealed class MapSize
    {
        public int width;  // tiles, >= 1 after CheckMapSize
        public int height; // tiles, >= 1
    }

    /// What one player sees: the fog of war, the drawn rows and the known structures (TS: type Sight of
    /// src/play/types.ts, made by createSight). With viewer null (a spectator) everything is in view.
    /// TS: the object literal of createSight; its closures become methods, the captured state becomes fields.
    public sealed class Sight
    {
        public readonly int? viewer;  // TS: number | null
        public readonly byte[] tiles; // TS: Uint8Array, width * height, row-major: VISION_UNSEEN, VISION_EXPLORED or VISION_VISIBLE

        /// TS: getter over `let drawn` (a subarray). Per row of the last update's snapshot: 1 = drawn, 0 = not.
        /// C#: exactly snapshot.count entries (no array views); HitTester compares its Length with count.
        public byte[] drawn { get; private set; }

        /// TS: getter over `let structures`. A new list after each update; for a player sorted by entity key.
        /// Callers must not change the list or its items.
        public List<SeenStructure> structures { get; private set; }

        private readonly int width;  // tiles
        private readonly int height; // tiles
        private readonly UnitTypeDef[] unitTypes;
        /// TS: Set<number> drawnNow. Lookups only (Clear, Add, Contains).
        private readonly HashSet<long> drawnNow;

        internal Sight(int width, int height, UnitTypeDef[] unitTypes, int? viewer)
        {
            this.width = width;
            this.height = height;
            this.unitTypes = unitTypes;
            this.viewer = viewer;
            tiles = FilledBytes(width * height, (byte)(viewer == null ? TypesModule.VISION_VISIBLE : TypesModule.VISION_UNSEEN));
            // TS: a subarray of length 0 of a buffer of 256 entries. C# has no views: see ResizeDrawn.
            drawn = new byte[0];
            structures = new List<SeenStructure>();
            drawnNow = new HashSet<long>();
        }

        private UnitTypeDef TypeOf(Snapshot snapshot, int row)
        {
            int typeIndex = snapshot.typeIndex[row];
            // TS: unitTypes[typeIndex] === undefined. typeIndex is a byte, never negative.
            if (typeIndex >= unitTypes.Length) throw new SimException("sight: row " + row + " has unknown type index " + typeIndex);
            return unitTypes[typeIndex];
        }

        private int FootprintOf(int typeIndex)
        {
            // TS: unitTypes[typeIndex]?.structure?.footprint === undefined.
            if (typeIndex < 0 || typeIndex >= unitTypes.Length || unitTypes[typeIndex].structure == null)
            {
                throw new SimException("sight: type index " + typeIndex + " is not a structure type");
            }
            return unitTypes[typeIndex].structure.footprint;
        }

        /// Tile coordinate of a fixed-point position on one axis.
        private int TileOf(int fixed_, int side, string what) // fixed_: TS `fixed` (C# keyword)
        {
            // JS: Math.floor(fixed / FP_ONE); fixed may be negative (x = -5 gives -1 and throws).
            int tile = FloorDiv(fixed_, FP_ONE);
            if (tile < 0 || tile >= side) throw new SimException("sight: " + what + " position " + fixed_ + " is outside the map");
            return tile;
        }

        /// Copies the viewer's tiles from the simulation's vision.
        private void UpdateTiles(Snapshot snapshot, int player)
        {
            int area = width * height;
            int players = snapshot.credits.Length;
            // long: players * area may pass 2^31 only for a wrong snapshot; the check must not throw an overflow first.
            if (snapshot.vision.Length != (long)players * area)
            {
                throw new SimException("sight: the snapshot has " + snapshot.vision.Length + " vision entries, a " + width + " x " + height
                    + " map of " + players + " players needs " + ((long)players * area));
            }
            Array.Copy(snapshot.vision, player * area, tiles, 0, area);
        }

        /// TS returns { tileX, tileY }: out parameters in C#.
        private static void FootprintCorner(int x, int y, int footprint, string what, out int tileX, out int tileY)
        {
            // JS: a real division by FP_ONE, then Number.isInteger. C#: the remainder test on the exact long
            // numerator, then an exact division (truncation is right for negatives too, as nothing is cut).
            long nx = (long)x - (long)footprint * SightModule.HALF_TILE;
            long ny = (long)y - (long)footprint * SightModule.HALF_TILE;
            if (nx % FP_ONE != 0 || ny % FP_ONE != 0)
            {
                throw new SimException("sight: " + what + " is not centred on its footprint");
            }
            tileX = (int)(nx / FP_ONE);
            tileY = (int)(ny / FP_ONE);
        }

        private bool AnyTileInView(int tileX, int tileY, int footprint)
        {
            for (int y = Max(0, tileY); y < Min(height, tileY + footprint); y++)
            {
                for (int x = Max(0, tileX); x < Min(width, tileX + footprint); x++)
                {
                    if (tiles[y * width + x] == VISION_VISIBLE) return true;
                }
            }
            return false;
        }

        /// A unit that attacks one of the player's entities is drawn even under the fog, so that the
        /// player sees what hits it. Its tile stays as it is.
        private bool AttacksPlayer(Snapshot snapshot, int row, int player)
        {
            if (snapshot.state[row] != STATE_ATTACKING) return false;
            int target = snapshot.targetRow[row];
            if (target == -1) return false;
            if (target < 0 || target >= snapshot.count)
            {
                throw new SimException("sight: row " + row + " has target row " + target + ", the snapshot has " + snapshot.count + " rows");
            }
            return snapshot.owner[target] == player;
        }

        private bool IsDrawn(Snapshot snapshot, int row, int player)
        {
            if (snapshot.owner[row] == player) return true;
            // TS: typeOf(snapshot, row).structure?.footprint === undefined.
            StructureDef structure = TypeOf(snapshot, row).structure;
            if (structure == null)
            {
                int unitTileX = TileOf(snapshot.x[row], width, "unit");
                int unitTileY = TileOf(snapshot.y[row], height, "unit");
                return tiles[unitTileY * width + unitTileX] == VISION_VISIBLE || AttacksPlayer(snapshot, row, player);
            }
            int footprint = structure.footprint;
            int tileX;
            int tileY;
            FootprintCorner(snapshot.x[row], snapshot.y[row], footprint, "structure at row " + row, out tileX, out tileY);
            return AnyTileInView(tileX, tileY, footprint);
        }

        /// TS: seenStructure; the name clashes with the type SeenStructure. A new object on every call.
        private SeenStructure SeenStructure_(Snapshot snapshot, int row, int footprint)
        {
            // Same order as the TS literal: ref, typeIndex, owner, then the footprint corner (may throw).
            EntityRef ref_ = new EntityRef { id = snapshot.id[row], serial = snapshot.serial[row] };
            int typeIndex = snapshot.typeIndex[row];
            int owner = snapshot.owner[row];
            int tileX;
            int tileY;
            FootprintCorner(snapshot.x[row], snapshot.y[row], footprint, "structure at row " + row, out tileX, out tileY);
            return new SeenStructure
            {
                ref_ = ref_,
                typeIndex = typeIndex,
                owner = owner,
                tileX = tileX,
                tileY = tileY,
                hp = snapshot.hp[row],
                constructionLeft = snapshot.constructionLeft[row],
                current = true,
                row = row,
            };
        }

        /// Entry `k` of snapshot.memory as a structure that is not drawn now.
        private SeenStructure RememberedStructure(int[] memory, int k)
        {
            int at = k * MEMORY_FIELDS;
            int typeIndex = memory[at + 3];
            // Same order as the TS literal: ref, typeIndex, owner, then the footprint corner (may throw).
            // The serial is a non-negative Int32 of the snapshot: the cast to uint is exact.
            EntityRef ref_ = new EntityRef { id = memory[at + 1], serial = (uint)memory[at + 2] };
            int owner = memory[at + 4];
            int tileX;
            int tileY;
            FootprintCorner(memory[at + 5], memory[at + 6], FootprintOf(typeIndex), "remembered structure " + k, out tileX, out tileY);
            return new SeenStructure
            {
                ref_ = ref_,
                typeIndex = typeIndex,
                owner = owner,
                tileX = tileX,
                tileY = tileY,
                hp = memory[at + 7],
                constructionLeft = memory[at + 8],
                current = false,
                row = -1,
            };
        }

        /// TS: a subarray of a buffer that grows by doubling. C# has no array views: `drawn` has exactly
        /// `count` entries, a new array when the count changes. Every update writes all entries before a read.
        private void ResizeDrawn(int count)
        {
            if (drawn.Length != count) drawn = new byte[count];
        }

        private void UpdateAsPlayer(Snapshot snapshot, int player)
        {
            UpdateTiles(snapshot, player);
            drawnNow.Clear();
            List<SeenStructure> list = new List<SeenStructure>();
            for (int row = 0; row < snapshot.count; row++)
            {
                bool visible = IsDrawn(snapshot, row, player);
                drawn[row] = (byte)(visible ? 1 : 0);
                StructureDef structure = TypeOf(snapshot, row).structure;
                if (!visible || structure == null) continue;
                SeenStructure seen = SeenStructure_(snapshot, row, structure.footprint);
                list.Add(seen);
                drawnNow.Add(SightModule.EntityKey(seen.ref_));
            }
            int[] memory = snapshot.memory;
            if (memory.Length % MEMORY_FIELDS != 0)
            {
                throw new SimException("sight: snapshot.memory has " + memory.Length + " numbers, not a multiple of " + MEMORY_FIELDS);
            }
            for (int k = 0; k < memory.Length / MEMORY_FIELDS; k++)
            {
                if (memory[k * MEMORY_FIELDS] != player) continue;
                SeenStructure remembered = RememberedStructure(memory, k);
                if (!drawnNow.Contains(SightModule.EntityKey(remembered.ref_))) list.Add(remembered);
            }
            // JS: list.sort((a, b) => entityKey(a.ref) - entityKey(b.ref)), a stable sort.
            StableSort(list, (a, b) => Compare(SightModule.EntityKey(a.ref_), SightModule.EntityKey(b.ref_)));
            structures = list;
        }

        private void UpdateAsSpectator(Snapshot snapshot)
        {
            // TS: drawn.fill(1)
            for (int i = 0; i < drawn.Length; i++) drawn[i] = 1;
            List<SeenStructure> list = new List<SeenStructure>();
            for (int row = 0; row < snapshot.count; row++)
            {
                StructureDef structure = TypeOf(snapshot, row).structure;
                if (structure != null) list.Add(SeenStructure_(snapshot, row, structure.footprint));
            }
            structures = list;
        }

        public void Update(Snapshot snapshot)
        {
            if (viewer != null && viewer.Value >= snapshot.credits.Length)
            {
                throw new SimException("sight: viewer " + viewer.Value + " is not a player of the snapshot (" + snapshot.credits.Length + " players)");
            }
            ResizeDrawn(snapshot.count);
            if (viewer == null) UpdateAsSpectator(snapshot);
            else UpdateAsPlayer(snapshot, viewer.Value);
        }

        /// Is the tile under this world position in view now? Throws on a non-finite x or z.
        public bool IsVisible(double x, double z)
        {
            if (!IsFinite(x) || !IsFinite(z)) throw new SimException("sight: isVisible needs a finite point, got (" + x + ", " + z + ")");
            if (x < 0 || z < 0 || x >= width || z >= height) return false;
            // The casts are exact: both floors lie in [0, side - 1] after the range test (-0.0 gives 0).
            return tiles[(int)Floor(z) * width + (int)Floor(x)] == VISION_VISIBLE;
        }
    }
}
