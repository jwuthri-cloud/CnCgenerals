// The play-mode tests of picking and the cursor: a person's click on the screen must select what the cursor
// points at. One match of a person, drawn into a 1440 x 900 target (not 1920 x 1080, and not 16:9), so the client
// width is 1728. Each pointer position is a pixel from Unity's own camera (WorldToScreenPoint), sent through an
// InputFrame as the mouse would be, so the checks go through the same chain as live play:
// Unity pixel -> client units -> MatchInput -> Picker -> Controller.
// 1. A press and release a few pixels off a small unit's centre, with the camera at its farthest, selects it; the
//    hover row and the cursor agree before the click.
// 2. A click on a structure's roof selects the structure (the old rule picked the ground behind it).
// 3. A drag box that stops short of a unit's centre but touches its pick circle takes it.
// 4. The drawn cursor puts its hotspot at the screen pixel of the pick point, and the hotspot is the arrow tip
//    and the reticle centre.
// Writes unity/Report/play/picking-hover.png: a close view of a small unit with the pointer near its edge, its
// hover ring, and the cursor drawn in at the pointer (the cursor's canvas is not in the camera's picture).
using System;
using System.Collections;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using Rts.Play;
using Rts.Run;
using Rts.Sim;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture]
    public sealed class PickingTests
    {
        private const int WIDTH = 1440, HEIGHT = 900;
        private const int TIMEOUT_MS = 300000;
        private const int START_MAX_FRAMES = 600;
        private const int SETTLE_FRAMES = 3;
        /// The pixels off the unit's centre of test 1.
        private const float OFF_X = 6, OFF_Y = 4;

        private GameObject root;
        private MatchBoot boot;
        private RenderTexture target;
        private readonly InputFrame frame = new InputFrame();
        /// The pointer of the frames to come, in target pixels (origin at the bottom left), and the left button.
        private Vector2 pointer = new Vector2(WIDTH / 2f, HEIGHT / 2f);
        private bool press, release;

        [UnityTearDown]
        public IEnumerator Destroy()
        {
            MatchCursors.Dispose();
            if (boot != null && boot.matchCamera != null) boot.matchCamera.targetTexture = null;
            if (root != null) UnityEngine.Object.Destroy(root);
            root = null;
            boot = null;
            yield return null;
            if (target != null)
            {
                target.Release();
                UnityEngine.Object.Destroy(target);
                target = null;
            }
        }

        [UnityTest, Timeout(TIMEOUT_MS)]
        public IEnumerator ClickPicksWhatTheCursorPointsAt()
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(WIDTH, HEIGHT, RenderTextureFormat.ARGB32, 24, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = GraphicsFormat.R8G8B8A8_SRGB;
            descriptor.msaaSamples = 4;
            target = new RenderTexture(descriptor);
            Assert.IsTrue(target.Create(), "the render target of " + WIDTH + " x " + HEIGHT + " could not be made");
            root = new GameObject("PickingTests");
            boot = root.AddComponent<MatchBoot>();
            boot.options = new MatchBootOptions
            {
                config = MatchConfig.Create(PlayMatchTests.WATCH_SEED, PlayMatchTests.MAP, false, MatchConfig.DEFAULT_SPEED, null),
                target = target,
                clockMs = () => boot.frames * ScriptedPerson.FRAME_MS,
                input = NextInput,
            };
            for (int waited = 0; boot.lastOutput == null; waited++)
            {
                Assert.IsNull(boot.startError, "MatchBoot could not start the match");
                Assert.Less(waited, START_MAX_FRAMES, "MatchBoot gave no frame output");
                yield return null;
            }
            MatchApp app = boot.app;
            Assert.AreEqual(WIDTH * InputFrame.CLIENT_HEIGHT / HEIGHT, app.camera.clientWidth, 1e-9, "the client width of a 1440 x 900 view");

            // ---- 1. a small unit, the camera at its farthest
            int unit = SmallestOwnUnit(app);
            Assert.GreaterOrEqual(unit, 0, "the person has a unit");
            EntityRef unitRef = RefOf(app, unit);
            Vector3 feet = WorldOf(app, unit);
            app.camera.SetRadius(MatchCamera.MAX_RADIUS);
            app.camera.LookAt(feet.x, feet.z);
            for (int i = 0; i < SETTLE_FRAMES; i++) yield return null;
            unit = app.view.RowOf(unitRef);
            Vector3 body = WorldOf(app, unit) + Vector3.up * 0.4f;
            Vector3 pixel = boot.matchCamera.WorldToScreenPoint(body);
            pointer = new Vector2(pixel.x + OFF_X, pixel.y + OFF_Y);
            yield return null;
            unit = app.view.RowOf(unitRef);
            InputFrame now = Build();
            Assert.AreEqual(unit, app.HoverRow(now, out bool hostile), "the hover ring is on the unit a few pixels off its centre");
            Assert.IsFalse(hostile, "the unit is the person's");
            Hit hover = app.picker.HitAt(now.pointerX, now.pointerY);
            Assert.AreEqual("entity", hover.kind, "the pick a few pixels off the unit");
            Assert.AreEqual(unit, hover.row, "the pick a few pixels off the unit");
            yield return Click();
            AssertSelected(app, "units", unitRef, "a click " + OFF_X + ", " + OFF_Y + " pixels off a small unit's centre at the farthest zoom");

            // ---- 3. a drag box that stops short of the unit's centre but touches its pick circle
            Assert.IsTrue(app.picker.UnitScreen(app.view.latest, unit, out double cx, out double cy, out double r), "the unit is in front of the eye");
            int[] boxed = app.picker.UnitsInBox(cx + r * 0.5, cy - 100, cx + 200, cy + 100);
            CollectionAssert.Contains(boxed, unit, "a box that touches the pick circle takes the unit");
            boxed = app.picker.UnitsInBox(cx + r * 1.05, cy - 100, cx + 200, cy + 100);
            CollectionAssert.DoesNotContain(boxed, unit, "a box past the pick circle does not");

            // ---- 2. a structure's roof
            SeenStructure building = OwnStructure(app);
            Assert.IsNotNull(building, "the person has a structure");
            int side = app.unitTypes[building.typeIndex].structure.footprint;
            float centreX = building.tileX + side / 2f, centreZ = building.tileY + side / 2f;
            app.camera.SetRadius((MatchCamera.MIN_RADIUS + MatchCamera.MAX_RADIUS) / 2);
            app.camera.LookAt(centreX, centreZ);
            for (int i = 0; i < SETTLE_FRAMES; i++) yield return null;
            float roof = 0;
            for (int tx = 0; tx < side; tx++)
            {
                for (int tz = 0; tz < side; tz++) roof = Mathf.Max(roof, (float)app.ground.HeightAt(building.tileX + tx, building.tileY + tz));
            }
            roof += 0.9f * (float)app.picker.TopOf(building.typeIndex);
            pixel = boot.matchCamera.WorldToScreenPoint(new Vector3(centreX, roof, centreZ));
            pointer = new Vector2(pixel.x, pixel.y);
            yield return null;
            now = Build();
            GroundPoint under = app.camera.GroundAt(now.pointerX, now.pointerY);
            bool offFootprint = under == null || !(under.x >= building.tileX && under.x < building.tileX + side && under.z >= building.tileY && under.z < building.tileY + side);
            Debug.Log("PickingTests: the roof pixel's ground point is " + (offFootprint ? "off" : "on") + " the footprint (off: the old rule missed it)");
            Hit roofHit = app.picker.HitAt(now.pointerX, now.pointerY);
            if (roofHit.kind == "entity" && roofHit.row != building.row)
            {
                Assert.Inconclusive("a unit stands in front of the roof; units come first");
            }
            yield return Click();
            AssertSelected(app, "structure", building.ref_, "a click on the roof of " + app.unitTypes[building.typeIndex].id);

            // ---- picture: a small unit close up, the pointer near the edge of its pick circle
            yield return HoverPicture(app, unitRef);

            // ---- 4. the drawn cursor's hotspot is at the screen pixel of the pick point
            if (Screen.height <= 0) Assert.Inconclusive("no screen in this run: the cursor canvas cannot be laid out");
            foreach (string kind in new[] { "select", "move", "attack" })
            {
                MatchCursors.Show(kind, 700.25, 410.5);
                Canvas.ForceUpdateCanvases();
                yield return null;
                Canvas.ForceUpdateCanvases();
                Assert.IsTrue(MatchCursors.ShownAt(out Vector2 at, out float sizePixels), "the cursor shows");
                float scale = Screen.height / (float)InputFrame.CLIENT_HEIGHT;
                Vector2 expected = new Vector2(700.25f * scale, Screen.height - 410.5f * scale);
                Assert.AreEqual(expected.x, at.x, 0.5f, kind + ": the hotspot's screen x");
                Assert.AreEqual(expected.y, at.y, 0.5f, kind + ": the hotspot's screen y");
                Assert.AreEqual(MatchCursors.SIZE * scale, sizePixels, 0.5f, kind + ": the size scales with the screen");
            }
            Texture2D arrow = MatchCursors.TextureOf("select");
            Vector2 tip = MatchCursors.Hotspot("select");
            Assert.Greater(Alpha(arrow, tip.x + 0.5f, tip.y + 0.5f), 0.5f, "the arrow covers its hotspot");
            Assert.Less(Alpha(arrow, tip.x - 0.75f, tip.y - 0.75f), 0.5f, "the hotspot is the arrow's visible tip: nothing up and left of it");
            Texture2D reticle = MatchCursors.TextureOf("attack");
            Vector2 centre = MatchCursors.Hotspot("attack");
            Assert.Greater(Alpha(reticle, centre.x, centre.y), 0.5f, "the attack reticle's dot is at its hotspot");
            Assert.AreEqual(0, boot.loggedErrors, "MatchBoot logged errors; see the log");
        }

        /// The coverage of a cursor texture at a point in shape units (32 across, from the top left).
        private static float Alpha(Texture2D texture, float x, float y)
        {
            return texture.GetPixelBilinear(x / 32f, 1f - y / 32f).a;
        }

        private IEnumerator HoverPicture(MatchApp app, EntityRef unitRef)
        {
            int row = app.view.RowOf(unitRef);
            if (row < 0) yield break;
            Vector3 feet = WorldOf(app, row);
            app.camera.SetRadius(MatchBoot.LOOK_START_RADIUS); // the zoom a match starts at: units are small on the screen
            app.camera.LookAt(feet.x, feet.z);
            for (int i = 0; i < SETTLE_FRAMES; i++) yield return null;
            row = app.view.RowOf(unitRef);
            if (row < 0 || !app.picker.UnitScreen(app.view.latest, row, out double cx, out double cy, out double r)) yield break;
            // Near the edge of the pick circle, on a side where no other unit is nearer (harvesters start side by side).
            double clientX = cx, clientY = cy;
            for (int k = 0; k < 8; k++)
            {
                double angle = k * Math.PI / 4;
                double x = cx + 0.8 * r * Math.Cos(angle), y = cy + 0.8 * r * Math.Sin(angle);
                Hit hit = app.picker.HitAt(x, y);
                if (hit.kind == "entity" && hit.row == row)
                {
                    clientX = x;
                    clientY = y;
                    break;
                }
            }
            float toPixels = HEIGHT / (float)InputFrame.CLIENT_HEIGHT;
            pointer = new Vector2((float)clientX * toPixels, HEIGHT - (float)clientY * toPixels);
            yield return null;
            yield return null;
            string path = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "play", "picking-hover.png");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, path);
            string kind = app.CursorKind(clientX, clientY);
            DrawCursor(path, kind, (float)clientX * toPixels, (float)clientY * toPixels, MatchCursors.SIZE * toPixels);
            Assert.AreEqual(row, app.HoverRow(Build(), out bool _), "the pointer near the unit's edge hovers it");
        }

        /// Draws the cursor of `kind` into the picture with its hotspot at (x, y) pixels from the top left.
        internal static void DrawCursor(string path, string kind, float x, float y, float size)
        {
            Texture2D picture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            picture.LoadImage(File.ReadAllBytes(path));
            Texture2D cursor = MatchCursors.TextureOf(kind);
            Vector2 hotspot = MatchCursors.Hotspot(kind) / 32f * size;
            int left = Mathf.RoundToInt(x - hotspot.x), top = Mathf.RoundToInt(y - hotspot.y), side = Mathf.CeilToInt(size);
            for (int j = 0; j < side; j++)
            {
                for (int i = 0; i < side; i++)
                {
                    int px = left + i, py = picture.height - 1 - (top + j);
                    if (px < 0 || py < 0 || px >= picture.width || py >= picture.height) continue;
                    Color c = cursor.GetPixelBilinear((i + 0.5f) / size, 1f - (j + 0.5f) / size);
                    Color under = picture.GetPixel(px, py);
                    picture.SetPixel(px, py, Color.Lerp(under, new Color(c.r, c.g, c.b, 1), c.a));
                }
            }
            File.WriteAllBytes(path, picture.EncodeToPNG());
            UnityEngine.Object.Destroy(picture);
        }

        /// The input of each frame: the pointer, and a press or a release when asked.
        private InputFrame NextInput(MatchApp app, FrameOutput last)
        {
            InputFrame built = Build();
            built.left.pressed = press;
            built.left.held = press;
            built.left.released = release;
            press = release = false;
            return built;
        }

        private InputFrame Build()
        {
            frame.Clear();
            frame.focused = true;
            frame.SetScreen(WIDTH, HEIGHT);
            frame.SetPointerFromScreen(pointer.x, pointer.y);
            return frame;
        }

        /// A press in one frame and a release in the next, at the pointer; then one more frame for the controller.
        private IEnumerator Click()
        {
            press = true;
            yield return null;
            release = true;
            yield return null;
            yield return null;
        }

        private static void AssertSelected(MatchApp app, string kind, EntityRef expected, string what)
        {
            Controller controller = app.controller;
            Assert.AreEqual(kind, controller.selectionKind, what + ": the selection kind");
            Assert.AreEqual(1, controller.selection.Length, what + ": one thing selected");
            Assert.AreEqual(app.view.RowOf(expected), app.view.RowOf(controller.selection[0]), what + ": the thing selected");
        }

        private static Vector3 WorldOf(MatchApp app, int row)
        {
            Snapshot s = app.view.latest;
            float x = (float)ConvertModule.ToWorld(s.x[row]), z = (float)ConvertModule.ToWorld(s.y[row]);
            return new Vector3(x, (float)app.ground.HeightAt(x, z), z);
        }

        private static EntityRef RefOf(MatchApp app, int row)
        {
            return new EntityRef { id = app.view.latest.id[row], serial = app.view.latest.serial[row] };
        }

        /// The person's unit (not a structure) with the smallest radius, or -1.
        private static int SmallestOwnUnit(MatchApp app)
        {
            Snapshot s = app.view.latest;
            int best = -1;
            for (int row = 0; row < s.count; row++)
            {
                UnitTypeDef type = app.unitTypes[s.typeIndex[row]];
                if (s.owner[row] != app.viewer || type.structure != null || app.sight.drawn[row] != 1) continue;
                if (best < 0 || type.radius < app.unitTypes[s.typeIndex[best]].radius) best = row;
            }
            return best;
        }

        /// The person's first current structure.
        private static SeenStructure OwnStructure(MatchApp app)
        {
            foreach (SeenStructure seen in app.sight.structures)
            {
                if (seen.current && seen.owner == app.viewer) return seen;
            }
            return null;
        }
    }
}
