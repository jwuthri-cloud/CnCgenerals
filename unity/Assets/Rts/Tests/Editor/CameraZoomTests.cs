// The zoom of the Unity build (MatchCamera.ZoomSmooth, ZoomStep, SetZoomHold, ZoomHome; PlayFeel.ZoomKeys; the
// one-time controls hint of MatchBoot): fractional trackpad values zoom in proportion and the right way, the keys
// zoom, the radius stays in [MIN_RADIUS, MAX_RADIUS], H's ZoomHome comes back, the zoom goes towards the pointer, and
// the hint shows once.
using NUnit.Framework;
using Rts.Game;
using Rts.Play;
using Rts.Run;
using UnityEngine;

namespace Rts.Tests
{
    public sealed class CameraZoomTests
    {
        private static MatchCamera FlatCamera()
        {
            const int width = 64, height = 64;
            byte[] heights = new byte[width * height];
            byte[] passable = new byte[width * height];
            for (int i = 0; i < passable.Length; i++) { heights[i] = 10; passable[i] = 1; }
            Heightfield ground = HeightfieldModule.CreateHeightfield(new MapRender
            {
                width = width,
                height = height,
                heights = heights,
                blend = new byte[width * height * 4],
                passable = passable,
                waterLevel = 0,
            });
            MatchCamera camera = new MatchCamera(ground, 1920);
            camera.SetLens(MatchBoot.LOOK_BETA_DEGREES * System.Math.PI / 180, MatchBoot.LOOK_FOV_DEGREES * System.Math.PI / 180);
            camera.homeRadius = MatchBoot.LOOK_START_RADIUS;
            camera.SetRadius(camera.homeRadius);
            return camera;
        }

        /// 60 frames of 16 ms with `perFrame` wheel pixels each frame, then a second for the ease to settle.
        private static void Scroll(MatchCamera camera, double perFrame, int frames)
        {
            for (int i = 0; i < frames; i++)
            {
                camera.ZoomSmooth(perFrame, false, 960, 540);
                camera.Update(16);
            }
            for (int i = 0; i < 60; i++) camera.Update(16);
        }

        [Test]
        public void FractionalScrollZoomsSmoothlyAndTheRightWay()
        {
            MatchCamera camera = FlatCamera();
            double start = camera.radius;
            // A trackpad swipe towards the screen: scroll y +0.05 a frame = -5 wheel pixels a frame = zoom in.
            InputFrame frame = new InputFrame();
            frame.SetWheelFromScroll(0.05);
            Assert.AreEqual(-5, frame.wheelPixels, 1e-9, "a fraction of a notch stays a fraction");
            double last = camera.radius;
            for (int i = 0; i < 30; i++)
            {
                camera.ZoomSmooth(frame.wheelPixels, false, 960, 540);
                camera.Update(16);
                Assert.LessOrEqual(camera.radius, last, "the radius only goes down while scrolling in");
                Assert.Less(last - camera.radius, 0.05 * start, "no jump: under 5% of the radius a frame");
                last = camera.radius;
            }
            for (int i = 0; i < 60; i++) camera.Update(16);
            // 30 x 5 = 150 pixels = 1.5 notches, in proportion.
            Assert.AreEqual(MatchCamera.ZoomedRadius(start, -150), camera.radius, 1e-6, "in proportion to the scroll");

            // The other way zooms out by the same amount.
            Scroll(camera, 5, 30);
            Assert.AreEqual(start, camera.radius, 1e-6, "scrolling back undoes it");
        }

        [Test]
        public void ANotchGlidesInsteadOfJumping()
        {
            MatchCamera camera = FlatCamera();
            double start = camera.radius;
            camera.ZoomSmooth(-MatchCamera.WHEEL_TICK_PIXELS, false, 960, 540);
            camera.Update(16);
            double goal = MatchCamera.ZoomedRadius(start, -MatchCamera.WHEEL_TICK_PIXELS);
            Assert.Greater(camera.radius, goal, "one frame later the radius is still on its way");
            Assert.Less(camera.radius, start, "but it moves at once");
            for (int i = 0; i < 60; i++) camera.Update(16);
            Assert.AreEqual(goal, camera.radius, 1e-9, "it settles on one notch");
        }

        [Test]
        public void ZoomKeysZoomWhileHeld()
        {
            InputFrame frame = new InputFrame();
            frame.AddKeyHeld("Equal");
            Assert.AreEqual(-1, PlayFeel.ZoomKeys(frame), "= zooms in");
            frame.Clear();
            frame.AddKeyHeld("NumpadAdd");
            Assert.AreEqual(-1, PlayFeel.ZoomKeys(frame), "numpad + zooms in");
            frame.Clear();
            frame.AddKeyHeld("Minus");
            Assert.AreEqual(1, PlayFeel.ZoomKeys(frame), "- zooms out");
            frame.Clear();
            frame.AddKeyHeld("NumpadSubtract");
            Assert.AreEqual(1, PlayFeel.ZoomKeys(frame), "numpad - zooms out");
            frame.Clear();
            frame.AddKeyHeld("Minus");
            frame.meta = true;
            Assert.AreEqual(0, PlayFeel.ZoomKeys(frame), "not with Cmd: the system's zoom");
            frame.Clear();
            Assert.AreEqual(0, PlayFeel.ZoomKeys(frame), "no key");

            MatchCamera camera = FlatCamera();
            double start = camera.radius;
            camera.SetZoomHold(-1);
            for (int i = 0; i < 30; i++) camera.Update(16);
            Assert.Less(camera.radius, start, "a held + zooms in");
            camera.SetZoomHold(0);
            for (int i = 0; i < 60; i++) camera.Update(16);
            double held = camera.radius;
            camera.SetZoomHold(1);
            for (int i = 0; i < 30; i++) camera.Update(16);
            Assert.Greater(camera.radius, held, "a held - zooms out");
        }

        [Test]
        public void ZoomStaysInItsLimits()
        {
            MatchCamera camera = FlatCamera();
            Scroll(camera, -1000, 200);
            Assert.AreEqual(MatchCamera.MIN_RADIUS, camera.radius, 1e-9, "closest");
            Scroll(camera, 1000, 200);
            Assert.AreEqual(MatchCamera.MAX_RADIUS, camera.radius, 1e-9, "farthest");
            camera.SetZoomHold(1);
            for (int i = 0; i < 300; i++) camera.Update(16);
            Assert.AreEqual(MatchCamera.MAX_RADIUS, camera.radius, 1e-9, "a held key stops at the limit");
            for (int i = 0; i < 40; i++) camera.ZoomStep(-1);
            camera.SetZoomHold(0);
            for (int i = 0; i < 120; i++) camera.Update(16);
            Assert.AreEqual(MatchCamera.MIN_RADIUS, camera.radius, 1e-9, "the buttons stop at the limit");
        }

        [Test]
        public void ZoomHomeComesBackToTheStartRadius()
        {
            MatchCamera camera = FlatCamera();
            Scroll(camera, 100, 6);
            Assert.Greater(camera.radius, MatchBoot.LOOK_START_RADIUS + 1);
            camera.ZoomHome();
            for (int i = 0; i < 60; i++) camera.Update(16);
            Assert.AreEqual(MatchBoot.LOOK_START_RADIUS, camera.radius, 1e-9, "H and Space ease back to the start zoom");
        }

        [Test]
        public void ZoomGoesTowardsThePointer()
        {
            MatchCamera camera = FlatCamera();
            camera.LookAt(32, 32);
            camera.Update(0);
            const double px = 1500, py = 300;
            GroundPoint before = camera.GroundAt(px, py);
            for (int i = 0; i < 10; i++)
            {
                camera.ZoomSmooth(-60, true, px, py);
                camera.Update(16);
            }
            for (int i = 0; i < 60; i++) camera.Update(16);
            GroundPoint after = camera.GroundAt(px, py);
            Assert.Less(camera.radius, MatchBoot.LOOK_START_RADIUS, "zoomed in");
            Assert.AreEqual(before.x, after.x, 0.05, "the ground under the pointer stays under it (x)");
            Assert.AreEqual(before.z, after.z, 0.05, "the ground under the pointer stays under it (z)");
        }

        [Test]
        public void TheControlsHintShowsOnce()
        {
            bool had = PlayerPrefs.HasKey(MatchBoot.CONTROLS_HINT_SEEN);
            int was = PlayerPrefs.GetInt(MatchBoot.CONTROLS_HINT_SEEN, 0);
            try
            {
                PlayerPrefs.DeleteKey(MatchBoot.CONTROLS_HINT_SEEN);
                Assert.IsTrue(MatchBoot.TakeControlsHint(), "the first match shows it");
                Assert.IsFalse(MatchBoot.TakeControlsHint(), "the next match does not");
                Assert.IsFalse(MatchBoot.TakeControlsHint(), "nor the one after");
            }
            finally
            {
                if (had) PlayerPrefs.SetInt(MatchBoot.CONTROLS_HINT_SEEN, was);
                else PlayerPrefs.DeleteKey(MatchBoot.CONTROLS_HINT_SEEN);
                PlayerPrefs.Save();
            }
        }
    }
}
