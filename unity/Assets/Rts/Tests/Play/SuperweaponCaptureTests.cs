// The capture of the superweapon preview (Rts.Game.SuperweaponPreview): for each of the four superweapons, eight frames
// at fixed times of its animation, drawn with the game camera at 1920 x 1080 and put at half size into one contact
// sheet of 4 x 2 frames, docs/art/superweapons/<model>.jpg (left to right, then top to bottom, in time order). Two of
// the frames are close-ups over the building at the closest zoom of the game camera.
//
// Explicit: the test round does not run it (the superweapons are not in the rules yet, and the round checks only its
// own play-mode tests). Run it by name, see docs/art/superweapons/README.md. The animation is stepped with a fixed
// frame time, so the sheets are the same on each run.
using System;
using System.Collections;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using Rts.Run;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture]
    public sealed class SuperweaponCaptureTests
    {
        private const int WIDTH = 1920;
        private const int HEIGHT = 1080;
        private const int COLUMNS = 4;
        private const int ROWS = 2;
        private const float STEP = 1f / 30f;
        private const int QUALITY = 88;
        /// The eight times of each kind, seconds after the order (SuperweaponFx gives the timings), in order; CLOSE marks
        /// the close-ups.
        private static readonly float[][] TIMES =
        {
            new[] { 1.5f, 2.8f, 3.3f, 3.7f, 7.5f, 8.88f, 9.6f, 12f },
            new[] { 1.15f, 1.7f, 2.9f, 4.8f, 6.9f, 10.6f, 13f, 16.2f },
            new[] { 2.2f, 3.0f, 3.86f, 5f, 6.3f, 7.86f, 10.4f, 15f },
            new[] { 1f, 2.3f, 2.6f, 4.2f, 9f, 10.5f, 13.5f, 17.5f },
        };
        private static readonly int[][] CLOSE =
        {
            new[] { 1, 2 },
            new[] { 0, 1 },
            new[] { 1, 5 },
            new[] { 1, 4 },
        };

        [UnityTest, Explicit("A visual preview, not a check of the round: run it by name."), Timeout(1800000)]
        public IEnumerator CaptureContactSheets()
        {
#if UNITY_EDITOR
            bool previousAsync = UnityEditor.ShaderUtil.allowAsyncCompilation;
            UnityEditor.ShaderUtil.allowAsyncCompilation = false;
#endif
            RenderTexture full = Target(WIDTH, HEIGHT, 4);
            RenderTexture half = Target(WIDTH / 2, HEIGHT / 2, 1);
            GameObject root = new GameObject("SuperweaponCapture");
            InputFrame input = new InputFrame();
            MatchBoot boot = root.AddComponent<MatchBoot>();
            boot.options = new MatchBootOptions
            {
                config = MatchConfig.Create(SuperweaponPreview.SEED, SuperweaponPreview.MAP, true, MatchConfig.DEFAULT_SPEED, null),
                target = full,
                clockMs = () => 0.0,
                input = (app, last) => { input.Clear(); input.SetScreen(WIDTH, HEIGHT); return input; },
            };
            SuperweaponPreview preview = root.AddComponent<SuperweaponPreview>();
            preview.manual = true;
            try
            {
                for (int waited = 0; !preview.ready; waited++)
                {
                    if (boot.startError != null) Assert.Fail("MatchBoot could not start: " + boot.startError);
                    if (waited > 600) Assert.Fail("MatchBoot gave no frame in 600 frames");
                    yield return null;
                }
                // The terrain, the props and the HUD are made in the first frames.
                for (int i = 0; i < 20; i++) yield return null;

                string folder = Path.GetFullPath(Path.Combine(Application.dataPath, "..", "..", "docs", "art", "superweapons"));
                Directory.CreateDirectory(folder);
                for (int k = 0; k < SuperweaponPreview.MODELS.Length; k++)
                {
                    preview.Play((SuperweaponKind)k);
                    Texture2D sheet = new Texture2D(COLUMNS * WIDTH / 2, ROWS * HEIGHT / 2, TextureFormat.RGBA32, false, false);
                    try
                    {
                        for (int f = 0; f < TIMES[k].Length; f++)
                        {
                            preview.closeUp = Array.IndexOf(CLOSE[k], f) >= 0;
                            while (preview.current.time < TIMES[k][f] - 1e-4f) preview.Advance(STEP);
                            preview.Advance(0f); // puts the camera for this frame
                            Draw(boot.matchCamera, full, half);
                            RenderTexture.active = half;
                            sheet.ReadPixels(new Rect(0, 0, WIDTH / 2, HEIGHT / 2), (f % COLUMNS) * WIDTH / 2, (ROWS - 1 - f / COLUMNS) * HEIGHT / 2, false);
                            RenderTexture.active = null;
                        }
                        sheet.Apply(false, false);
                        File.WriteAllBytes(Path.Combine(folder, SuperweaponPreview.MODELS[k] + ".jpg"), ImageConversion.EncodeToJPG(sheet, QUALITY));
                    }
                    finally
                    {
                        UnityEngine.Object.Destroy(sheet);
                    }
                    yield return null;
                }
                Assert.AreEqual(0, boot.loggedErrors, "MatchBoot logged errors; see the log");
            }
            finally
            {
                boot.matchCamera.targetTexture = null;
                UnityEngine.Object.Destroy(root);
                full.Release();
                half.Release();
#if UNITY_EDITOR
                UnityEditor.ShaderUtil.allowAsyncCompilation = previousAsync;
#endif
            }
        }

        /// Draws the camera into `full` (twice: the first draw after new materials only warms the shaders up, see
        /// Rts.Editor.Shots) and scales it down into `half`.
        private static void Draw(Camera camera, RenderTexture full, RenderTexture half)
        {
            Canvas.ForceUpdateCanvases();
            RenderPipeline.StandardRequest request = new RenderPipeline.StandardRequest { destination = full };
            RenderPipeline.SubmitRenderRequest(camera, request);
            RenderPipeline.SubmitRenderRequest(camera, request);
            Graphics.Blit(full, half);
        }

        private static RenderTexture Target(int width, int height, int msaa)
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(width, height, RenderTextureFormat.ARGB32, 24, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = GraphicsFormat.R8G8B8A8_SRGB;
            descriptor.msaaSamples = msaa;
            descriptor.useMipMap = false;
            RenderTexture target = new RenderTexture(descriptor);
            if (!target.Create()) throw new InvalidOperationException("SuperweaponCaptureTests: no render target of " + width + " x " + height);
            return target;
        }
    }
}
