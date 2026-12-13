// What a click picks in the Unity build: forgiving, the way strategy games pick. The rules of src/play/hit-test.ts
// (Rts.Play.HitTester, the oracle's) pick a unit only within 16 client units of a point 0.6 above its feet, and a
// structure only by the ground point under the pointer, so the roof and the upper walls of a building pick the ground
// behind it. This picker is the view's own and changes no rule of the match:
// - a unit is a vertical segment from its feet to its top; its pick circle is the drawn body, at least
//   MIN_UNIT_RADIUS client units, so small infantry is easy to click at any zoom;
// - a structure is a box over its footprint up to the top of its drawn model: the roof and the walls pick it;
// - units come before structures, and among units the one nearest the pointer wins;
// - a drag box takes the viewer's units whose pick circle touches it.
// MatchInput picks with it, and MatchApp uses it for the cursor and the hover ring, so all three agree.
using System;
using System.Collections.Generic;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.ConvertModule;
using static Rts.Run.FootprintModule;

namespace Rts.Run
{
    public sealed class Picker
    {
        /// The smallest pick circle of a unit, client units (a screen 1080 units high).
        public const double MIN_UNIT_RADIUS = 14;
        /// The pick circle is this much wider than the unit's drawn radius.
        public const double UNIT_SLACK = 1.15;
        /// Until the model is measured (SetUnitSizes): a unit's height is this many times its data radius, and at
        /// least MIN_UNIT_HEIGHT (world units).
        public const double UNIT_HEIGHT_PER_RADIUS = 2.0, MIN_UNIT_HEIGHT = 0.8;

        private readonly MatchView view;
        private readonly Sight sight;
        private readonly MatchCamera camera;
        private readonly Heightfield ground;
        private readonly UnitTypeDef[] unitTypes;
        private readonly int? viewer;
        /// Per type index: the height of the drawn model above the footprint's highest ground; 0 for units.
        private readonly double[] tops;
        /// Per type index: a unit model's drawn half length and height (world units); 0 = not known, the data is used.
        private readonly double[] drawnRadius, drawnHeight;
        private readonly CameraPose pose = new CameraPose();
        private readonly double[] origin = new double[3], direction = new double[3];
        private readonly FootprintGround footprint = new FootprintGround();

        public Picker(MatchView view, Sight sight, MatchCamera camera, Heightfield ground, UnitTypeDef[] unitTypes, int? viewer)
        {
            this.view = view ?? throw new SimException("picker: the view is null");
            this.sight = sight ?? throw new SimException("picker: the sight is null");
            this.camera = camera ?? throw new SimException("picker: the camera is null");
            this.ground = ground ?? throw new SimException("picker: the ground is null");
            this.unitTypes = unitTypes ?? throw new SimException("picker: the unit types are null");
            this.viewer = viewer;
            tops = new double[unitTypes.Length];
            drawnRadius = new double[unitTypes.Length];
            drawnHeight = new double[unitTypes.Length];
            for (int t = 0; t < unitTypes.Length; t++)
            {
                tops[t] = unitTypes[t].structure == null ? 0 : OverlayStyle.StructureModelHeight(unitTypes[t].id);
            }
        }

        /// The drawn tops of the structure models (EntityViews.structureTop): a value above 0 replaces the default.
        public void SetStructureTops(float[] modelTops)
        {
            for (int t = 0; t < modelTops.Length && t < tops.Length; t++)
            {
                if (modelTops[t] > 0f && unitTypes[t].structure != null) tops[t] = modelTops[t];
            }
        }

        /// The drawn size of the unit models (EntityViews.unitRadius and unitHeight); a value above 0 replaces the data.
        public void SetUnitSizes(float[] radii, float[] heights)
        {
            for (int t = 0; t < radii.Length && t < drawnRadius.Length; t++) if (radii[t] > 0f) drawnRadius[t] = radii[t];
            for (int t = 0; t < heights.Length && t < drawnHeight.Length; t++) if (heights[t] > 0f) drawnHeight[t] = heights[t];
        }

        /// The height of a structure type's drawn model above its footprint's highest ground; 0 for a unit type.
        public double TopOf(int typeIndex)
        {
            return tops[typeIndex];
        }

        /// A drawn unit whose pick circle holds the pixel (the nearest), else a current structure whose box the ray
        /// of the pixel meets (the nearest to the eye), else the ground point, else none.
        public Hit HitAt(double clientX, double clientY)
        {
            Snapshot snapshot = Usable();
            if (snapshot != null)
            {
                camera.WritePose(pose);
                int best = -1;
                double bestDistance = double.PositiveInfinity;
                for (int row = 0; row < snapshot.count; row++)
                {
                    if (sight.drawn[row] != 1 || unitTypes[snapshot.typeIndex[row]].structure != null) continue;
                    double distance = UnitDistance(snapshot, row, clientX, clientY, out double radius);
                    if (distance <= radius && distance < bestDistance)
                    {
                        best = row;
                        bestDistance = distance;
                    }
                }
                if (best >= 0) return new Hit { kind = "entity", row = best };
                int structure = StructureAt(clientX, clientY);
                if (structure >= 0) return new Hit { kind = "entity", row = structure };
            }
            GroundPoint point = camera.GroundAt(clientX, clientY);
            if (point == null) return new Hit { kind = "none" };
            return new Hit { kind = "ground", x = point.x, z = point.z };
        }

        /// Rows of the viewer's units (not structures) whose pick circle touches the box, ascending. The corners may
        /// come in any order.
        public int[] UnitsInBox(double left, double top, double right, double bottom)
        {
            Snapshot snapshot = Usable();
            if (viewer == null || snapshot == null) return new int[0];
            camera.WritePose(pose);
            double minX = Math.Min(left, right), maxX = Math.Max(left, right);
            double minY = Math.Min(top, bottom), maxY = Math.Max(top, bottom);
            List<int> rows = new List<int>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != viewer.Value || unitTypes[snapshot.typeIndex[row]].structure != null) continue;
                if (!UnitScreen(snapshot, row, out double cx, out double cy, out double radius)) continue;
                double dx = cx - Math.Max(minX, Math.Min(cx, maxX));
                double dy = cy - Math.Max(minY, Math.Min(cy, maxY));
                if (dx * dx + dy * dy <= radius * radius) rows.Add(row);
            }
            return rows.ToArray();
        }

        /// The pick circle of a unit on the screen: the middle of its body and the radius, client units. False when
        /// the unit is behind the eye.
        public bool UnitScreen(Snapshot snapshot, int row, out double centreX, out double centreY, out double radius)
        {
            centreX = centreY = radius = 0;
            if (!Segment(snapshot, row, out ScreenPoint feet, out ScreenPoint head, out radius)) return false;
            centreX = (feet.x + head.x) / 2;
            centreY = (feet.y + head.y) / 2;
            return true;
        }

        /// The latest snapshot when the sight describes it, else null.
        private Snapshot Usable()
        {
            Snapshot snapshot = view.latest;
            return snapshot != null && sight.drawn.Length == snapshot.count ? snapshot : null;
        }

        /// Distance from the pixel to the unit's body segment on the screen; infinity when it is behind the eye.
        private double UnitDistance(Snapshot snapshot, int row, double x, double y, out double radius)
        {
            if (!Segment(snapshot, row, out ScreenPoint a, out ScreenPoint b, out radius)) return double.PositiveInfinity;
            double sx = b.x - a.x, sy = b.y - a.y;
            double length2 = sx * sx + sy * sy;
            double t = length2 > 0 ? Math.Max(0, Math.Min(1, ((x - a.x) * sx + (y - a.y) * sy) / length2)) : 0;
            double dx = x - (a.x + t * sx), dy = y - (a.y + t * sy);
            return Math.Sqrt(dx * dx + dy * dy);
        }

        /// The unit's feet and top on the screen and its pick radius (client units). Needs `pose` written.
        private bool Segment(Snapshot snapshot, int row, out ScreenPoint feet, out ScreenPoint head, out double radius)
        {
            double x = ToWorld(snapshot.x[row]), z = ToWorld(snapshot.y[row]);
            double y = camera.HeightAt(x, z);
            int type = snapshot.typeIndex[row];
            double worldRadius = drawnRadius[type] > 0 ? drawnRadius[type] : (double)unitTypes[type].radius / ConstantsModule.FP_ONE;
            double height = drawnHeight[type] > 0 ? drawnHeight[type] : Math.Max(MIN_UNIT_HEIGHT, UNIT_HEIGHT_PER_RADIUS * worldRadius);
            feet = camera.Project(x, y, z);
            head = camera.Project(x, y + height, z);
            radius = 0;
            if (feet == null || head == null) return false;
            // The drawn radius: the screen length of one radius across the view, at the middle of the body.
            double my = y + height / 2;
            ScreenPoint middle = camera.Project(x, my, z);
            ScreenPoint side = camera.Project(x + pose.rightX * worldRadius, my + pose.rightY * worldRadius, z + pose.rightZ * worldRadius);
            double drawn = middle == null || side == null ? 0 : Math.Sqrt((side.x - middle.x) * (side.x - middle.x) + (side.y - middle.y) * (side.y - middle.y));
            radius = Math.Max(MIN_UNIT_RADIUS, UNIT_SLACK * drawn);
            return true;
        }

        /// The current structure whose box (footprint, from its lowest ground to its model's top) the ray of the
        /// pixel meets first, or -1.
        private int StructureAt(double clientX, double clientY)
        {
            camera.Cast(clientX, clientY, origin, direction);
            int best = -1;
            double bestT = double.PositiveInfinity;
            foreach (SeenStructure seen in sight.structures)
            {
                if (!seen.current || seen.typeIndex < 0 || seen.typeIndex >= unitTypes.Length) continue;
                StructureDef structure = unitTypes[seen.typeIndex].structure;
                if (structure == null) continue;
                int side = structure.footprint;
                FootprintGround_(ground.HeightAt, seen.tileX, seen.tileY, side, footprint);
                double t = RayBox(seen.tileX, footprint.min, seen.tileY, seen.tileX + side, footprint.max + tops[seen.typeIndex], seen.tileY + side);
                if (t < bestT)
                {
                    best = seen.row;
                    bestT = t;
                }
            }
            return best;
        }

        /// The ray parameter where the ray (origin, direction) enters the box, or infinity when it misses (slab test).
        private double RayBox(double x0, double y0, double z0, double x1, double y1, double z1)
        {
            double enter = 0, exit = double.PositiveInfinity;
            double[] low = { x0, y0, z0 }, high = { x1, y1, z1 };
            for (int axis = 0; axis < 3; axis++)
            {
                double o = origin[axis], d = direction[axis];
                if (d == 0)
                {
                    if (o < low[axis] || o > high[axis]) return double.PositiveInfinity;
                    continue;
                }
                double a = (low[axis] - o) / d, b = (high[axis] - o) / d;
                enter = Math.Max(enter, Math.Min(a, b));
                exit = Math.Min(exit, Math.Max(a, b));
            }
            return enter <= exit ? enter : double.PositiveInfinity;
        }
    }
}
