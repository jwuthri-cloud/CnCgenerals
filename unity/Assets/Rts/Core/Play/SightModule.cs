// Port of src/play/sight.ts (docs/unity/port-conventions.md).
// What one player sees: the fog of war, the entities that are drawn and the structures it
// knows of (play-spec section 8). With viewer null everything is in view.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Play.TypesModule;

namespace Rts.Play
{
    public static class SightModule
    {
        // internal: class Sight (same file, other class) uses it as SightModule.HALF_TILE.
        internal const int HALF_TILE = FP_ONE >> 2; // 512, fixed point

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
        /// Other players' structures as they were when last drawn, by entity key.
        /// TS: Map<number, SeenStructure>. Lookups only: never iterated (conventions section 5).
        private readonly Dictionary<long, SeenStructure> remembered;
        /// The insertion order of the TS Map: a new key is appended; a set on a present key keeps its place; delete removes it.
        private readonly List<long> rememberedKeys;
        /// TS: Set<number> drawnNow. Lookups only (Clear, Add, Contains).
        private readonly HashSet<long> drawnNow;

        internal Sight(int width, int height, UnitTypeDef[] unitTypes, int? viewer)
        {
            this.width = width;
            this.height = height;
            this.unitTypes = unitTypes;
            this.viewer = viewer;
            tiles = FilledBytes(width * height, (byte)(viewer == null ? VISION_VISIBLE : VISION_UNSEEN));
            // TS: a subarray of length 0 of a buffer of 256 entries. C# has no views: see ResizeDrawn.
            drawn = new byte[0];
            structures = new List<SeenStructure>();
            remembered = new Dictionary<long, SeenStructure>();
            rememberedKeys = new List<long>();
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

        /// Marks every tile whose centre is within `reach` (fixed point) of the point (x, y).
        /// C#: long arithmetic; a squared reach passes 2^31.
        private void Reveal(int x, int y, long reach)
        {
            long reachSquared = reach * reach;
            // JS: Math.floor of a value that may be negative: FloorDiv. The results lie near the map: they fit an int.
            int firstX = (int)Max(0L, FloorDiv((long)x - reach, FP_ONE));
            int lastX = (int)Min(width - 1L, FloorDiv((long)x + reach, FP_ONE));
            int firstY = (int)Max(0L, FloorDiv((long)y - reach, FP_ONE));
            int lastY = (int)Min(height - 1L, FloorDiv((long)y + reach, FP_ONE));
            for (int tileY = firstY; tileY <= lastY; tileY++)
            {
                long dy = (long)tileY * FP_ONE + SightModule.HALF_TILE - y;
                for (int tileX = firstX; tileX <= lastX; tileX++)
                {
                    long dx = (long)tileX * FP_ONE + SightModule.HALF_TILE - x;
                    if (dx * dx + dy * dy <= reachSquared) tiles[tileY * width + tileX] = (byte)VISION_VISIBLE;
                }
            }
        }

        private void UpdateTiles(Snapshot snapshot, int player)
        {
            for (int tile = 0; tile < tiles.Length; tile++)
            {
                if (tiles[tile] == VISION_VISIBLE) tiles[tile] = (byte)VISION_EXPLORED;
            }
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != player) continue;
                UnitTypeDef unitType = TypeOf(snapshot, row);
                long reach = unitType.structure == null ? unitType.sight : (long)unitType.sight + unitType.radius;
                Reveal(snapshot.x[row], snapshot.y[row], reach);
            }
        }

        /// TS returns { tileX, tileY }: out parameters in C#.
        private void FootprintCorner(Snapshot snapshot, int row, int footprint, out int tileX, out int tileY)
        {
            // JS: a real division by FP_ONE, then Number.isInteger. C#: the remainder test on the exact long
            // numerator, then an exact division (truncation is right for negatives too, as nothing is cut).
            long nx = (long)snapshot.x[row] - (long)footprint * SightModule.HALF_TILE;
            long ny = (long)snapshot.y[row] - (long)footprint * SightModule.HALF_TILE;
            if (nx % FP_ONE != 0 || ny % FP_ONE != 0)
            {
                throw new SimException("sight: structure at row " + row + " is not centred on its footprint");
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
            FootprintCorner(snapshot, row, footprint, out tileX, out tileY);
            return AnyTileInView(tileX, tileY, footprint);
        }

        /// TS: seenStructure; the name clashes with the type SeenStructure. A new object on every call.
        private SeenStructure SeenStructure_(Snapshot snapshot, int row, int footprint, bool current)
        {
            // Same order as the TS literal: ref, typeIndex, owner, then the footprint corner (may throw).
            EntityRef ref_ = new EntityRef { id = snapshot.id[row], serial = snapshot.serial[row] };
            int typeIndex = snapshot.typeIndex[row];
            int owner = snapshot.owner[row];
            int tileX;
            int tileY;
            FootprintCorner(snapshot, row, footprint, out tileX, out tileY);
            return new SeenStructure
            {
                ref_ = ref_,
                typeIndex = typeIndex,
                owner = owner,
                tileX = tileX,
                tileY = tileY,
                hp = snapshot.hp[row],
                constructionLeft = snapshot.constructionLeft[row],
                current = current,
                row = current ? row : -1,
            };
        }

        /// TS: a subarray of a buffer that grows by doubling. C# has no array views: `drawn` has exactly
        /// `count` entries, a new array when the count changes. Every update writes all entries before a read.
        private void ResizeDrawn(int count)
        {
            if (drawn.Length != count) drawn = new byte[count];
        }

        /// A remembered structure is forgotten once one of its tiles is in view and it is not drawn there now.
        /// TS: for..of over the Map with delete of the current entry; C#: an index loop over the keys in
        /// insertion order that does not advance on a delete.
        private void ForgetDisproved()
        {
            for (int i = 0; i < rememberedKeys.Count;)
            {
                long key = rememberedKeys[i];
                SeenStructure memory = remembered[key];
                if (!drawnNow.Contains(key) && AnyTileInView(memory.tileX, memory.tileY, FootprintOf(memory.typeIndex)))
                {
                    remembered.Remove(key);
                    rememberedKeys.RemoveAt(i);
                }
                else
                {
                    i += 1;
                }
            }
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
                int footprint = structure.footprint;
                list.Add(SeenStructure_(snapshot, row, footprint, true));
                if (snapshot.owner[row] != player)
                {
                    // TS: Object.freeze(seenStructure(...)): a second object, never the current one.
                    SeenStructure memory = SeenStructure_(snapshot, row, footprint, false);
                    long key = SightModule.EntityKey(memory.ref_);
                    // TS Map.set: a new key goes to the end; a present key keeps its place.
                    if (!remembered.ContainsKey(key)) rememberedKeys.Add(key);
                    remembered[key] = memory;
                    drawnNow.Add(key);
                }
            }
            ForgetDisproved();
            for (int i = 0; i < rememberedKeys.Count; i++)
            {
                long key = rememberedKeys[i];
                if (!drawnNow.Contains(key)) list.Add(remembered[key]);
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
                if (structure != null) list.Add(SeenStructure_(snapshot, row, structure.footprint, true));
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
