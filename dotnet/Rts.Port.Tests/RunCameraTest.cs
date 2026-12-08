// The test of the part "camera" (docs/unity/unity-layer.md, section 7.7). It has two kinds of checks:
// - The cases of dotnet/oracle/run/camera.txt. tools/port/run-oracles/camera.mjs writes them from the TypeScript camera
//   on Babylon.js. The C# camera computes the same view with closed formulas, so the last bits may differ: the
//   comparison allows 2 micro-units.
// - Hand checks of what the oracle cannot show: the checks that only the C# camera makes, reused objects, the pose
//   axes, and round trips between pixels and the ground. The expected numbers come from the formulas written next to
//   them, and were confirmed with the TypeScript camera on Babylon.js.
using System;
using System.Collections.Generic;
using System.Globalization;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunCameraTest
    {
        private const string KEY = "camera";

        // Angles of the camera: it looks down at 50 degrees, so forward = (0, -cos 40, sin 40) and up = (0, sin 40, cos 40).
        private const double COS_40 = 0.766044443118978;
        private const double SIN_40 = 0.6427876096865393;
        /// 1 / tan(CAMERA_FOV / 2): the y scale of the projection.
        private const double PROJECTION_SCALE = 2.3652224200391103;

        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, KEY, report, Produce, true);
            HandChecks(report);
        }

        // ---------------------------------------------------------------- the oracle

        /// The lines of one section, in the formats of camera.mjs. A section holds at most one camera; "create"
        /// replaces it, and a failed "create" leaves none.
        private static void Produce(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> grounds = new Dictionary<string, Heightfield>();
            MatchCamera camera = null;
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    if (!line.StartsWith("map ", StringComparison.Ordinal)) throw new FormatException("not a camera line: " + line);
                    string mapName;
                    MapRender map = Lines.ParseMap(line, out mapName);
                    grounds[mapName] = HeightfieldModule.CreateHeightfield(map);
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "wheel":
                    {
                        Words(w, 2);
                        double pixels = Lines.Real(w[1]);
                        t.Case(input, () => Lines.R(MatchCamera.WheelEventPixels(pixels)));
                        break;
                    }
                    case "zoomed":
                    {
                        Words(w, 3);
                        double radius = Lines.Real(w[1]);
                        double pixels = Lines.Real(w[2]);
                        t.Case(input, () => Lines.R(MatchCamera.ZoomedRadius(radius, pixels)));
                        break;
                    }
                    case "create":
                    {
                        Words(w, 4);
                        Heightfield ground = GroundOf(grounds, w[1]);
                        double clientWidth = ClientWidth(w[2], w[3]);
                        t.Case(input, () =>
                        {
                            camera = null;
                            camera = new MatchCamera(ground, clientWidth);
                            return State(camera);
                        });
                        break;
                    }
                    case "viewport":
                    {
                        Words(w, 3);
                        MatchCamera c = Need(camera);
                        double clientWidth = ClientWidth(w[1], w[2]);
                        t.Case(input, () =>
                        {
                            c.SetViewport(clientWidth);
                            return Lines.R(c.clientWidth);
                        });
                        break;
                    }
                    case "pose":
                    {
                        Words(w, 1);
                        MatchCamera c = Need(camera);
                        t.Case(input, () => PoseText(c));
                        break;
                    }
                    case "ground":
                    {
                        Words(w, 3);
                        MatchCamera c = Need(camera);
                        double clientX = Lines.Real(w[1]);
                        double clientY = Lines.Real(w[2]);
                        t.Case(input, () => GroundText(c.GroundAt(clientX, clientY)));
                        break;
                    }
                    case "project":
                    {
                        Words(w, 4);
                        MatchCamera c = Need(camera);
                        double x = Lines.Real(w[1]);
                        double y = Lines.Real(w[2]);
                        double z = Lines.Real(w[3]);
                        t.Case(input, () => PixelText(c.Project(x, y, z)));
                        break;
                    }
                    case "height":
                    {
                        Words(w, 3);
                        MatchCamera c = Need(camera);
                        double x = Lines.Real(w[1]);
                        double z = Lines.Real(w[2]);
                        t.Case(input, () => Lines.R(c.HeightAt(x, z)));
                        break;
                    }
                    case "corners":
                    {
                        Words(w, 1);
                        MatchCamera c = Need(camera);
                        t.Case(input, () => CornersText(c.ViewCorners()));
                        break;
                    }
                    case "lookAt":
                    {
                        Words(w, 3);
                        MatchCamera c = Need(camera);
                        double x = Lines.Real(w[1]);
                        double z = Lines.Real(w[2]);
                        t.Case(input, () =>
                        {
                            c.LookAt(x, z);
                            return State(c);
                        });
                        break;
                    }
                    case "pan":
                    {
                        Words(w, 3);
                        MatchCamera c = Need(camera);
                        double across = Lines.Real(w[1]);
                        double ahead = Lines.Real(w[2]);
                        t.Case(input, () =>
                        {
                            c.SetPan(across, ahead);
                            return State(c);
                        });
                        break;
                    }
                    case "zoom":
                    {
                        Words(w, 2);
                        MatchCamera c = Need(camera);
                        double pixels = Lines.Real(w[1]);
                        t.Case(input, () =>
                        {
                            c.Zoom(pixels);
                            return State(c);
                        });
                        break;
                    }
                    case "update":
                    {
                        Words(w, 2);
                        MatchCamera c = Need(camera);
                        double dtMs = Lines.Real(w[1]);
                        t.Case(input, () =>
                        {
                            c.Update(dtMs);
                            return State(c);
                        });
                        break;
                    }
                    case "radius":
                    {
                        Words(w, 2);
                        MatchCamera c = Need(camera);
                        double radius = Lines.Real(w[1]);
                        t.Case(input, () =>
                        {
                            c.SetRadius(radius);
                            return State(c);
                        });
                        break;
                    }
                    default:
                        throw new FormatException("unknown camera case: " + input);
                }
            }
        }

        private static void Words(string[] words, int count)
        {
            if (words.Length != count) throw new FormatException("\"" + string.Join(" ", words) + "\" needs " + count + " words");
        }

        private static Heightfield GroundOf(Dictionary<string, Heightfield> grounds, string mapName)
        {
            Heightfield ground;
            if (!grounds.TryGetValue(mapName, out ground)) throw new FormatException("no map line for \"" + mapName + "\" before this case");
            return ground;
        }

        private static MatchCamera Need(MatchCamera camera)
        {
            if (camera == null) throw new FormatException("no camera: the section has no successful create before this case");
            return camera;
        }

        /// The client width of a canvas size in pixels: pixelWidth * 1080 / pixelHeight, in the order of camera.mjs.
        private static double ClientWidth(string pixelWidth, string pixelHeight)
        {
            return (Lines.Real(pixelWidth) * InputFrame.CLIENT_HEIGHT) / Lines.Real(pixelHeight);
        }

        /// Target x, target z, target height, radius.
        private static string State(MatchCamera camera)
        {
            return Lines.R(camera.target.x) + " " + Lines.R(camera.target.z) + " " + Lines.R(camera.targetHeight) + " " + Lines.R(camera.radius);
        }

        /// Eye, forward, up, right, field of view in degrees, aspect, near, far.
        private static string PoseText(MatchCamera camera)
        {
            CameraPose p = new CameraPose();
            camera.WritePose(p);
            double[] values =
            {
                p.eyeX, p.eyeY, p.eyeZ, p.forwardX, p.forwardY, p.forwardZ, p.upX, p.upY, p.upZ, p.rightX, p.rightY, p.rightZ,
                p.fieldOfViewDegrees, p.aspect, p.near, p.far,
            };
            List<string> words = new List<string>();
            foreach (double value in values) words.Add(Lines.R(value));
            return string.Join(" ", words);
        }

        private static string GroundText(GroundPoint point)
        {
            return point == null ? "null" : Lines.R(point.x) + " " + Lines.R(point.z);
        }

        private static string PixelText(ScreenPoint point)
        {
            return point == null ? "null" : Lines.R(point.x) + " " + Lines.R(point.y);
        }

        private static string CornersText(GroundPoint[] corners)
        {
            List<string> words = new List<string>();
            foreach (GroundPoint corner in corners) words.Add(GroundText(corner));
            return string.Join(" ", words);
        }

        // ---------------------------------------------------------------- hand checks

        private static void HandChecks(Report report)
        {
            // The map "flat" of the oracle: 32 x 24 tiles, height step 10, so the ground is at 1.0 everywhere.
            Heightfield flat = LevelGround(32, 24, 10);
            MatchCamera camera = new MatchCamera(flat, 1920);

            // Start over the map centre with the start radius.
            Near(report, "start target x", camera.target.x, 16, 0);
            Near(report, "start target z", camera.target.z, 12, 0);
            Near(report, "start target height", camera.targetHeight, 1, 1e-12);
            Near(report, "start radius", camera.radius, 45, 0);
            MatchCamera odd = new MatchCamera(LevelGround(9, 11, 10), 1920);
            Near(report, "an odd map side gives a half tile: x", odd.target.x, 4.5, 0);
            Near(report, "an odd map side gives a half tile: z", odd.target.z, 5.5, 0);

            // The pose: eye = target + 45 * (0, cos 40, -sin 40).
            CameraPose pose = new CameraPose();
            camera.WritePose(pose);
            Near(report, "eye x", pose.eyeX, 16, 1e-9);
            Near(report, "eye y = 1 + 45 cos 40", pose.eyeY, 35.47199994035401, 1e-9);
            Near(report, "eye z = 12 - 45 sin 40", pose.eyeZ, -16.925442435894265, 1e-9);
            Near(report, "forward x", pose.forwardX, 0, 1e-12);
            Near(report, "forward y", pose.forwardY, -COS_40, 1e-12);
            Near(report, "forward z", pose.forwardZ, SIN_40, 1e-12);
            Near(report, "up x", pose.upX, 0, 1e-12);
            Near(report, "up y", pose.upY, SIN_40, 1e-12);
            Near(report, "up z", pose.upZ, COS_40, 1e-12);
            Near(report, "right x", pose.rightX, 1, 1e-12);
            Near(report, "right y", pose.rightY, 0, 1e-12);
            Near(report, "right z", pose.rightZ, 0, 1e-12);
            Near(report, "forward . up", Dot(pose.forwardX, pose.forwardY, pose.forwardZ, pose.upX, pose.upY, pose.upZ), 0, 1e-12);
            Near(report, "forward . right", Dot(pose.forwardX, pose.forwardY, pose.forwardZ, pose.rightX, pose.rightY, pose.rightZ), 0, 1e-12);
            Near(report, "up . right", Dot(pose.upX, pose.upY, pose.upZ, pose.rightX, pose.rightY, pose.rightZ), 0, 1e-12);
            Near(report, "length of forward", Math.Sqrt(Dot(pose.forwardX, pose.forwardY, pose.forwardZ, pose.forwardX, pose.forwardY, pose.forwardZ)), 1, 1e-12);
            Near(report, "length of up", Math.Sqrt(Dot(pose.upX, pose.upY, pose.upZ, pose.upX, pose.upY, pose.upZ)), 1, 1e-12);
            Near(report, "length of right", Math.Sqrt(Dot(pose.rightX, pose.rightY, pose.rightZ, pose.rightX, pose.rightY, pose.rightZ)), 1, 1e-12);
            Near(report, "field of view = 0.8 rad in degrees", pose.fieldOfViewDegrees, 45.83662361046586, 1e-12);
            Near(report, "aspect = 1920 / 1080", pose.aspect, 1920.0 / 1080.0, 1e-15);
            Near(report, "near", pose.near, 1, 0);
            Near(report, "far", pose.far, 800, 0);

            // Projections. The target is at depth 45 in the centre of the canvas. One unit along x is 1 / 45 of the
            // depth: x = 960 + 540 * PROJECTION_SCALE / 45.
            NearPixel(report, "project the target", camera.Project(16, 1, 12), 960, 540, 1e-9);
            NearPixel(report, "project one unit right of the target", camera.Project(17, 1, 12), 960 + (540 * PROJECTION_SCALE) / 45, 540, 1e-9);
            // One unit along +z: depth 45 + sin 40, height on the screen cos 40: y = 540 - 540 * scale * cos 40 / (45 + sin 40).
            NearPixel(report, "project one unit beyond the target", camera.Project(16, 1, 13), 960, 518.5638122316941, 1e-9);
            // One unit up: depth 45 - cos 40, height on the screen sin 40: y = 540 - 540 * scale * sin 40 / (45 - cos 40).
            NearPixel(report, "project one unit above the target", camera.Project(16, 2, 12), 960, 521.4400216039594, 1e-9);
            report.Check(camera.Project(pose.eyeX - pose.forwardX, pose.eyeY - pose.forwardY, pose.eyeZ - pose.forwardZ) == null,
                "camera / project a point behind the eye", "expected null");
            report.Check(camera.Project(pose.eyeX, pose.eyeY, pose.eyeZ) == null, "camera / project the eye (depth 0)", "expected null");

            // The offset from the centre in client units does not change with the canvas width: 1000 x 700 pixels give
            // a client width of 1000 * 1080 / 700, and the point one unit right is again 540 * scale / 45 from the centre.
            MatchCamera narrow = new MatchCamera(flat, 1920);
            narrow.SetViewport((1000 * 1080.0) / 700);
            NearPixel(report, "project after a new viewport", narrow.Project(17, 1, 12), (1000 * 1080.0) / 700 / 2 + (540 * PROJECTION_SCALE) / 45, 540, 1e-9);
            CameraPose narrowPose = new CameraPose();
            narrow.WritePose(narrowPose);
            Near(report, "aspect after a new viewport", narrowPose.aspect, 1000.0 / 700.0, 1e-15);

            // The centre pixel looks at the target. The march refines to 0.25 / 2^8 world units.
            GroundPoint centre = camera.GroundAt(960, 540);
            report.Check(centre != null, "camera / ground under the centre pixel", "expected a point, got null");
            if (centre != null)
            {
                Near(report, "ground under the centre pixel: x", centre.x, 16, 0.002);
                Near(report, "ground under the centre pixel: z", centre.z, 12, 0.002);
            }
            RoundTrips(report);

            // The wheel: one event counts at most one notch either way.
            Near(report, "wheel 300", MatchCamera.WheelEventPixels(300), 100, 0);
            Near(report, "wheel -0.5", MatchCamera.WheelEventPixels(-0.5), -0.5, 0);
            Throws(report, "wheel NaN", () => MatchCamera.WheelEventPixels(double.NaN));
            // 45 * exp(100 * ln(45 / 18) / 700) = 45 * (45 / 18)^(1 / 7).
            Near(report, "zoomed radius 45, 100", MatchCamera.ZoomedRadius(45, 100), 51.293352647141845, 1e-12);
            Near(report, "zoomed radius 45, -700", MatchCamera.ZoomedRadius(45, -700), 18, 1e-12);
            Near(report, "zoomed radius 95, 100", MatchCamera.ZoomedRadius(95, 100), 95, 0);
            MatchCamera zoomed = new MatchCamera(flat, 1920);
            zoomed.Zoom(300);
            zoomed.Update(0);
            Near(report, "one event of 300 pixels zooms one notch", zoomed.radius, 51.293352647141845, 1e-12);

            // Pan: 0.9 * 45 * 100 / 1000 = 4.05 units in 100 ms at full input.
            MatchCamera panned = new MatchCamera(flat, 1920);
            panned.SetPan(1, 0);
            panned.Update(100);
            Near(report, "pan right for 100 ms", panned.target.x, 20.05, 1e-12);
            Near(report, "pan right keeps z", panned.target.z, 12, 0);

            // The target stays 4 tiles inside the map, and the object of `target` stays the same.
            GroundPoint before = camera.target;
            camera.LookAt(-5, 100);
            Near(report, "look at a point outside the map: x", camera.target.x, 4, 0);
            Near(report, "look at a point outside the map: z", camera.target.z, 20, 0);
            report.Check(object.ReferenceEquals(before, camera.target), "camera / target is the same object after LookAt", "a new object");

            // Refused inputs.
            Throws(report, "pan 1.5", () => camera.SetPan(1.5, 0));
            Throws(report, "pan NaN", () => camera.SetPan(double.NaN, 0));
            Throws(report, "look at NaN", () => camera.LookAt(double.NaN, 1));
            Throws(report, "zoom NaN", () => camera.Zoom(double.NaN));
            Throws(report, "ground at an infinite pixel", () => camera.GroundAt(double.PositiveInfinity, 0));
            // Cast itself refuses a pixel that is not finite (pixel-ray.ts:36). GroundAt cannot show it: the ground
            // picking also throws on a ray that is not finite.
            Throws(report, "cast at an infinite client x", () => camera.Cast(double.PositiveInfinity, 540, new double[3], new double[3]));
            Throws(report, "cast at a NaN client y", () => camera.Cast(960, double.NaN, new double[3], new double[3]));
            Throws(report, "cast at an infinite client y", () => camera.Cast(960, double.NegativeInfinity, new double[3], new double[3]));
            Throws(report, "cast into arrays of 2", () => camera.Cast(960, 540, new double[2], new double[3]));
            // Each array must have exactly 3 entries: a short direction, and a long origin or direction, are refused too.
            Throws(report, "cast into a direction array of 2", () => camera.Cast(960, 540, new double[3], new double[2]));
            Throws(report, "cast into an origin array of 4", () => camera.Cast(960, 540, new double[4], new double[3]));
            Throws(report, "cast into a direction array of 4", () => camera.Cast(960, 540, new double[3], new double[4]));
            Throws(report, "radius 17.9", () => camera.SetRadius(17.9));
            Throws(report, "radius 95.1", () => camera.SetRadius(95.1));
            Throws(report, "radius NaN", () => camera.SetRadius(double.NaN));
            Throws(report, "update -1", () => camera.Update(-1));
            Throws(report, "update NaN", () => camera.Update(double.NaN));
            Throws(report, "viewport 0", () => camera.SetViewport(0));
            // A negative width is refused, not only 0.
            Throws(report, "viewport -1920", () => camera.SetViewport(-1920));
            Throws(report, "viewport NaN", () => camera.SetViewport(double.NaN));
            Throws(report, "viewport infinite", () => camera.SetViewport(double.PositiveInfinity));
            Throws(report, "a new camera with client width 0", () => new MatchCamera(flat, 0));
            Throws(report, "a map 7 tiles wide", () => new MatchCamera(LevelGround(7, 12, 10), 1920));
            Throws(report, "a map 7 tiles high", () => new MatchCamera(LevelGround(12, 7, 10), 1920));
            camera.SetRadius(95);
            Near(report, "radius 95 is allowed", camera.radius, 95, 0);

            // A refused time step changes nothing. Without the check, both steps would still throw: the target z becomes
            // NaN (0 * step), and the ground height refuses it. Before that throw, the wheel zooms and an infinite step
            // moves the target x to the edge.
            MatchCamera refused = new MatchCamera(flat, 1920);
            refused.SetPan(1, 0);
            refused.Zoom(100);
            Throws(report, "update infinite", () => refused.Update(double.PositiveInfinity));
            Throws(report, "update NaN with a pending wheel", () => refused.Update(double.NaN));
            Near(report, "a refused update keeps the radius", refused.radius, 45, 0);
            Near(report, "a refused update keeps the target", refused.target.x, 16, 0);
            // The pending wheel counts at the next accepted update: 45 * (45 / 18)^(1 / 7), as above.
            refused.Update(0);
            Near(report, "a refused update keeps the pending wheel", refused.radius, 51.293352647141845, 1e-12);

            // The corners come in one reused array of four points.
            GroundPoint[] first = camera.ViewCorners();
            GroundPoint[] second = camera.ViewCorners();
            report.Check(object.ReferenceEquals(first, second), "camera / ViewCorners reuses its array", "a new array");
            report.Check(second.Length == 4, "camera / ViewCorners has 4 points", "got " + second.Length);
        }

        /// A level map 64 x 48 at height 1.0 with the camera over its centre. For a 9 x 9 grid of pixels:
        /// - the ground point under the pixel projects back to the pixel (the point lies on the pixel's ray);
        /// - the far end of the pixel's ray projects back to the pixel.
        /// Points within 0.01 of the map's edge are skipped: a ray that enters through a side face below the ground
        /// gives a point on that face.
        private static void RoundTrips(Report report)
        {
            Heightfield level = LevelGround(64, 48, 10);
            MatchCamera camera = new MatchCamera(level, 1920);
            double[] origin = new double[3];
            double[] direction = new double[3];
            int checkedPoints = 0;
            double worstGround = 0;
            double worstCast = 0;
            for (int j = 0; j <= 8; j++)
            {
                for (int i = 0; i <= 8; i++)
                {
                    double clientX = (1920.0 * i) / 8;
                    double clientY = (1080.0 * j) / 8;
                    camera.Cast(clientX, clientY, origin, direction);
                    ScreenPoint far = camera.Project(origin[0] + direction[0], origin[1] + direction[1], origin[2] + direction[2]);
                    worstCast = Math.Max(worstCast, Distance(far, clientX, clientY));
                    GroundPoint point = camera.GroundAt(clientX, clientY);
                    if (point == null) continue;
                    if (!(point.x > 0.01 && point.x < level.width - 0.01 && point.z > 0.01 && point.z < level.height - 0.01)) continue;
                    checkedPoints++;
                    ScreenPoint back = camera.Project(point.x, camera.HeightAt(point.x, point.z), point.z);
                    worstGround = Math.Max(worstGround, Distance(back, clientX, clientY));
                }
            }
            // With the formulas, 57 of the 81 pixels hit inside the map.
            report.Check(checkedPoints >= 50, "camera / round trips: pixels that hit inside the map", "got " + checkedPoints + ", expected at least 50");
            report.Check(worstGround <= 0.1, "camera / round trip pixel -> ground -> pixel", "largest error " + Show(worstGround) + " client units, expected at most 0.1");
            report.Check(worstCast <= 1e-6, "camera / the far end of a ray projects to its pixel", "largest error " + Show(worstCast) + " client units, expected at most 1e-6");
        }

        /// The distance from a projected point to a pixel; +Infinity when the point has no pixel.
        private static double Distance(ScreenPoint point, double clientX, double clientY)
        {
            if (point == null) return double.PositiveInfinity;
            double dx = point.x - clientX;
            double dy = point.y - clientY;
            return Math.Sqrt(dx * dx + dy * dy);
        }

        /// A map with one height step on every tile, blend 0 and every tile passable.
        private static Heightfield LevelGround(int width, int height, byte step)
        {
            int tiles = width * height;
            byte[] heights = new byte[tiles];
            byte[] passable = new byte[tiles];
            for (int i = 0; i < tiles; i++)
            {
                heights[i] = step;
                passable[i] = 1;
            }
            return HeightfieldModule.CreateHeightfield(new MapRender
            {
                width = width,
                height = height,
                heights = heights,
                blend = new byte[tiles * 4],
                passable = passable,
                waterLevel = 0,
            });
        }

        private static double Dot(double ax, double ay, double az, double bx, double by, double bz)
        {
            return ax * bx + ay * by + az * bz;
        }

        private static string Show(double value)
        {
            return value.ToString("R", CultureInfo.InvariantCulture);
        }

        /// NaN never passes.
        private static void Near(Report report, string name, double actual, double expected, double tolerance)
        {
            report.Check(Math.Abs(actual - expected) <= tolerance, "camera / " + name, "got " + Show(actual) + ", expected " + Show(expected) + " within " + Show(tolerance));
        }

        private static void NearPixel(Report report, string name, ScreenPoint actual, double x, double y, double tolerance)
        {
            if (actual == null)
            {
                report.Fail("camera / " + name, "got null, expected (" + Show(x) + ", " + Show(y) + ")");
                return;
            }
            Near(report, name + ": x", actual.x, x, tolerance);
            Near(report, name + ": y", actual.y, y, tolerance);
        }

        /// The camera refuses with a SimException; any other exception, or none, fails.
        private static void Throws(Report report, string name, Action action)
        {
            try
            {
                action();
            }
            catch (SimException)
            {
                report.Pass();
                return;
            }
            catch (Exception error)
            {
                report.Fail("camera / " + name, "threw " + error.GetType().Name + " instead of SimException: " + error.Message);
                return;
            }
            report.Fail("camera / " + name, "did not throw");
        }
    }
}
