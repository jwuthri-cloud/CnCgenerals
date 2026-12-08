// Port of src/play/hit-test.ts (docs/unity/port-conventions.md).
// What is under a pixel, and which own units a screen box holds (play-spec section 8, "Hit test").
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Play.ConvertModule;

namespace Rts.Play
{
    public static class HitTestModule
    {
        /// A unit is picked at this height above the ground, near the middle of its body.
        // internal: class HitTester (same file) uses it as HitTestModule.PICK_HEIGHT.
        internal const double PICK_HEIGHT = 0.6;
        // internal: HitTester uses it. Its square (256) starts the real-valued bestSquared.
        internal const int PICK_RADIUS_PX = 16;

        public static HitTester CreateHitTester(HitTesterDeps deps)
        {
            return new HitTester(deps);
        }
    }

    /// TS: export type HitTesterDeps. No functions in it: a plain class with the same field names.
    public sealed class HitTesterDeps
    {
        public MatchView view;
        public Sight sight;
        public ScreenMapper mapper; // interface of TypesModule.cs
        public UnitTypeDef[] unitTypes;
        public int? viewer; // TS: number | null; null = a spectator (UnitsInBox gives an empty array)
    }

    /// What is under a pixel, and which own units a screen box holds (TS: type HitTester of src/play/types.ts,
    /// made by createHitTester). The deps are copied once in the constructor (TS destructures them at once).
    public sealed class HitTester
    {
        private readonly MatchView view;
        private readonly Sight sight;
        private readonly ScreenMapper mapper;
        private readonly UnitTypeDef[] unitTypes;
        private readonly int? viewer;

        internal HitTester(HitTesterDeps deps)
        {
            view = deps.view;
            sight = deps.sight;
            mapper = deps.mapper;
            unitTypes = deps.unitTypes;
            viewer = deps.viewer;
        }

        private UnitTypeDef TypeOf(Snapshot snapshot, int row)
        {
            // TS: unitTypes[snapshot.typeIndex[row]] === undefined. The index is a byte, never negative.
            if (snapshot.typeIndex[row] >= unitTypes.Length)
            {
                throw new SimException("hit test: row " + row + " has unknown type index " + snapshot.typeIndex[row]);
            }
            return unitTypes[snapshot.typeIndex[row]];
        }

        /// The latest snapshot, which the sight must describe.
        private Snapshot LatestSnapshot()
        {
            Snapshot snapshot = view.latest;
            if (snapshot != null && sight.drawn.Length != snapshot.count)
            {
                throw new SimException("hit test: the sight has " + sight.drawn.Length + " rows but the latest snapshot has " + snapshot.count + "; update the sight after each push");
            }
            return snapshot;
        }

        /// Screen pixel of the unit at `row`, at its latest position. TS: { x; y } | null.
        private ScreenPoint ProjectUnit(Snapshot snapshot, int row)
        {
            double x = ToWorld(snapshot.x[row]);
            double z = ToWorld(snapshot.y[row]);
            // Same order as the TS: HeightAt runs before Project.
            return mapper.Project(x, mapper.HeightAt(x, z) + HitTestModule.PICK_HEIGHT, z);
        }

        private int NearestUnit(Snapshot snapshot, double clientX, double clientY)
        {
            int best = -1;
            double bestSquared = HitTestModule.PICK_RADIUS_PX * HitTestModule.PICK_RADIUS_PX;
            for (int row = 0; row < snapshot.count; row++)
            {
                if (sight.drawn[row] != 1 || TypeOf(snapshot, row).structure != null) continue;
                ScreenPoint pixel = ProjectUnit(snapshot, row);
                if (pixel == null) continue;
                // JS: (a - b) ** 2. V8's pow with the exponent 2 is a * a (checked in node).
                double dx = pixel.x - clientX;
                double dy = pixel.y - clientY;
                double squared = dx * dx + dy * dy;
                if (squared < bestSquared || (best < 0 && squared == bestSquared))
                {
                    best = row;
                    bestSquared = squared;
                }
            }
            return best;
        }

        private int StructureAt(double x, double z)
        {
            foreach (SeenStructure seen in sight.structures)
            {
                if (!seen.current) continue;
                // TS: unitTypes[seen.typeIndex]?.structure?.footprint === undefined.
                if (seen.typeIndex < 0 || seen.typeIndex >= unitTypes.Length || unitTypes[seen.typeIndex].structure == null)
                {
                    throw new SimException("hit test: seen structure of type index " + seen.typeIndex + " is not a structure type");
                }
                int footprint = unitTypes[seen.typeIndex].structure.footprint;
                if (x >= seen.tileX && x < seen.tileX + footprint && z >= seen.tileY && z < seen.tileY + footprint) return seen.row;
            }
            return -1;
        }

        /// A drawn unit near the pixel, else a drawn structure whose footprint holds the ground point, else the ground point, else none.
        public Hit HitAt(double clientX, double clientY)
        {
            Snapshot snapshot = LatestSnapshot();
            if (snapshot != null)
            {
                int unit = NearestUnit(snapshot, clientX, clientY);
                if (unit >= 0) return new Hit { kind = "entity", row = unit };
            }
            GroundPoint point = mapper.GroundAt(clientX, clientY);
            if (point == null) return new Hit { kind = "none" };
            int structure = snapshot == null ? -1 : StructureAt(point.x, point.z);
            if (structure >= 0) return new Hit { kind = "entity", row = structure };
            return new Hit { kind = "ground", x = point.x, z = point.z };
        }

        /// Rows of the viewer's units (not structures) whose position projects into the box, ascending.
        /// The corners may come in any order (a drag can go up or left).
        public int[] UnitsInBox(double left, double top, double right, double bottom)
        {
            Snapshot snapshot = LatestSnapshot();
            if (viewer == null || snapshot == null) return new int[0];
            double minX = Min(left, right);
            double maxX = Max(left, right);
            double minY = Min(top, bottom);
            double maxY = Max(top, bottom);
            List<int> rows = new List<int>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != viewer.Value || TypeOf(snapshot, row).structure != null) continue;
                ScreenPoint pixel = ProjectUnit(snapshot, row);
                if (pixel != null && pixel.x >= minX && pixel.x <= maxX && pixel.y >= minY && pixel.y <= maxY) rows.Add(row);
            }
            return rows.ToArray();
        }
    }
}
