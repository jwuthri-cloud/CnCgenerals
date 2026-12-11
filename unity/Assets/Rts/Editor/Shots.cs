// Draws a camera once into an sRGB render target and writes the picture as a PNG
// (docs/unity/unity-layer.md, section 5; docs/spike/engine-trial-spec.md, appendix A.6).
//
// The camera is drawn with a standard render request of the active render pipeline. The
// Universal Render Pipeline draws the shadow maps inside the same request, so one draw is enough.
using System;
using System.IO;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;

namespace Rts.Editor
{
    public static class Shots
    {
        /// 8 bits per colour, sRGB. The texture of the read-back must have the same format.
        private const GraphicsFormat COLOR_FORMAT = GraphicsFormat.R8G8B8A8_SRGB;
        private const int DEPTH_BITS = 24;

        /// Draws `camera` into a render target of width x height pixels and writes it to `pngPath`
        /// (relative paths start at the project folder). Throws when something fails.
        public static void Capture(Camera camera, int width, int height, string pngPath)
        {
            if (camera == null) throw new ArgumentNullException("camera", "Shots.Capture: no camera.");
            if (width <= 0 || height <= 0)
            {
                throw new ArgumentOutOfRangeException("width", "Shots.Capture: the size " + width + " x " + height + " is not positive.");
            }
            if (string.IsNullOrEmpty(pngPath)) throw new ArgumentException("Shots.Capture: no path for the picture.", "pngPath");
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
            {
                throw new InvalidOperationException("Shots.Capture: there is no graphics device. Do not start the editor with -nographics for this step.");
            }
            if (GraphicsSettings.currentRenderPipeline == null)
            {
                throw new InvalidOperationException("Shots.Capture: the built-in render pipeline is active. Run ProjectSetup.Apply() first.");
            }
            RenderPipeline.StandardRequest request = new RenderPipeline.StandardRequest();
            // This call also makes the pipeline object when no frame has been drawn yet (batch mode).
            if (!RenderPipeline.SupportsRenderRequest(camera, request))
            {
                throw new InvalidOperationException("Shots.Capture: the active render pipeline does not support a standard render request for the camera \"" + camera.name + "\".");
            }

            RenderTexture previousActive = RenderTexture.active;
            RenderTexture previousTarget = camera.targetTexture;
            bool previousAsync = UnityEditor.ShaderUtil.allowAsyncCompilation;
            RenderTexture target = null;
            Texture2D readBack = null;
            try
            {
                RenderTextureDescriptor descriptor = new RenderTextureDescriptor(width, height, RenderTextureFormat.ARGB32, DEPTH_BITS, 1, RenderTextureReadWrite.Default);
                descriptor.graphicsFormat = COLOR_FORMAT;
                descriptor.msaaSamples = 4; // as the pipeline (ProjectSetup.MsaaSamples)
                descriptor.useMipMap = false;
                target = new RenderTexture(descriptor);
                target.name = "Shots.Capture";
                if (!target.Create())
                {
                    throw new InvalidOperationException("Shots.Capture: the render target of " + width + " x " + height + " could not be made.");
                }
                if (target.graphicsFormat != COLOR_FORMAT)
                {
                    throw new InvalidOperationException("Shots.Capture: the render target has the format " + target.graphicsFormat + ", not " + COLOR_FORMAT + ".");
                }

                // Compile every shader that the draw needs before it draws, so that no object
                // is drawn with the placeholder shader.
                UnityEditor.ShaderUtil.allowAsyncCompilation = false;
                camera.aspect = (float)width / height;
                request.destination = target;
                // Measured in round 3: with shaders compiled in the same session, the first draw
                // gives every glTF material one flat colour; the second draw is right. So the first
                // draw only warms up, and the second is the picture.
                RenderPipeline.SubmitRenderRequest(camera, request);
                RenderPipeline.SubmitRenderRequest(camera, request);

                // linear = false: the texture holds sRGB values, as the render target does.
                readBack = new Texture2D(width, height, TextureFormat.RGBA32, false, false);
                if (readBack.graphicsFormat != target.graphicsFormat)
                {
                    throw new InvalidOperationException("Shots.Capture: the read-back texture has the format " + readBack.graphicsFormat + ", the render target " + target.graphicsFormat + ".");
                }
                RenderTexture.active = target;
                readBack.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
                // The pages of ReadPixels and EncodeToPNG both call Apply after ReadPixels.
                readBack.Apply(false, false);

                byte[] png = ImageConversion.EncodeToPNG(readBack);
                if (png == null || png.Length == 0)
                {
                    throw new InvalidOperationException("Shots.Capture: the PNG encoder returned no data.");
                }
                string folder = Path.GetDirectoryName(Path.GetFullPath(pngPath));
                if (!string.IsNullOrEmpty(folder)) Directory.CreateDirectory(folder);
                File.WriteAllBytes(pngPath, png);
            }
            finally
            {
                RenderTexture.active = previousActive;
                camera.targetTexture = previousTarget;
                // The camera had no fixed aspect before (the model row scene sets none).
                camera.ResetAspect();
                UnityEditor.ShaderUtil.allowAsyncCompilation = previousAsync;
                if (readBack != null) UnityEngine.Object.DestroyImmediate(readBack, false);
                if (target != null)
                {
                    target.Release();
                    UnityEngine.Object.DestroyImmediate(target, false);
                }
            }
        }
    }
}
