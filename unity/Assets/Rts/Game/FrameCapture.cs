// Draws a camera once into an sRGB render target and writes the picture as a PNG, in play mode
// (docs/unity/unity-layer.md, 7.7). The steps are those of Rts.Editor.Shots.Capture without the
// editor-only lines. The camera's aspect is not changed: it follows the pose of Rts.Run.
using System;
using System.IO;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public static class FrameCapture
    {
        /// 8 bits per colour, sRGB. The texture of the read-back has the same format.
        private const GraphicsFormat COLOR_FORMAT = GraphicsFormat.R8G8B8A8_SRGB;
        private const int DEPTH_BITS = 24;
        private const int MIP_COUNT = 1;
        /// As the pipeline (ProjectSetup.MsaaSamples): a render target sets the camera's MSAA. ReadPixels reads the resolved picture.
        private const int MSAA_SAMPLES = 4;

        /// Draws `camera` into a new render target of width x height pixels and writes it to `pngPath`.
        /// The size must have the aspect of the camera's pixel size, because the canvas of the heads-up display
        /// is laid out for that size. Relative paths start at the working folder of the process.
        /// Call it in play mode after the frame was drawn (after `yield return null`). Throws when something fails.
        public static void WritePng(Camera camera, int width, int height, string pngPath)
        {
            if (camera == null) throw new InvalidOperationException("FrameCapture.WritePng: the camera is null.");
            if (width <= 0 || height <= 0)
            {
                throw new InvalidOperationException("FrameCapture.WritePng: the size " + width + " x " + height + " is not positive.");
            }
            if (string.IsNullOrEmpty(pngPath)) throw new InvalidOperationException("FrameCapture.WritePng: the path of the picture is empty.");
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
            {
                throw new InvalidOperationException("FrameCapture.WritePng: there is no graphics device. Do not start Unity with -nographics for the play-mode tests.");
            }
            if (GraphicsSettings.currentRenderPipeline == null)
            {
                throw new InvalidOperationException("FrameCapture.WritePng: the built-in render pipeline is active. Run Rts.Editor.ProjectSetup.Apply() first.");
            }
            long aspectDifference = (long)width * camera.pixelHeight - (long)height * camera.pixelWidth;
            if (Math.Abs(aspectDifference) > Math.Max(width, height))
            {
                throw new InvalidOperationException("FrameCapture.WritePng: the picture of " + width + " x " + height
                    + " does not have the aspect of the camera \"" + camera.name + "\", which draws " + camera.pixelWidth
                    + " x " + camera.pixelHeight + " pixels. Ask for a picture of the camera's aspect.");
            }
            RenderPipeline.StandardRequest request = new RenderPipeline.StandardRequest();
            if (!RenderPipeline.SupportsRenderRequest(camera, request))
            {
                throw new InvalidOperationException("FrameCapture.WritePng: the active render pipeline does not support a standard render request for the camera \""
                    + camera.name + "\".");
            }

            RenderTexture previousActive = RenderTexture.active;
            RenderTexture target = null;
            Texture2D readBack = null;
            try
            {
                RenderTextureDescriptor descriptor = new RenderTextureDescriptor(width, height, RenderTextureFormat.ARGB32, DEPTH_BITS, MIP_COUNT, RenderTextureReadWrite.Default);
                descriptor.graphicsFormat = COLOR_FORMAT;
                descriptor.msaaSamples = MSAA_SAMPLES;
                descriptor.useMipMap = false;
                target = new RenderTexture(descriptor);
                if (!target.Create())
                {
                    throw new InvalidOperationException("FrameCapture.WritePng: the render target of " + width + " x " + height + " could not be made.");
                }
                if (target.graphicsFormat != COLOR_FORMAT)
                {
                    throw new InvalidOperationException("FrameCapture.WritePng: the render target has the format " + target.graphicsFormat + ", not " + COLOR_FORMAT + ".");
                }

                // The canvas of the heads-up display gets the layout of this frame before the draw.
                Canvas.ForceUpdateCanvases();
                request.destination = target;
                RenderPipeline.SubmitRenderRequest(camera, request);

                // linear = false: the texture holds sRGB values, as the render target does.
                readBack = new Texture2D(width, height, TextureFormat.RGBA32, false, false);
                if (readBack.graphicsFormat != target.graphicsFormat)
                {
                    throw new InvalidOperationException("FrameCapture.WritePng: the read-back texture has the format " + readBack.graphicsFormat
                        + ", the render target " + target.graphicsFormat + ".");
                }
                RenderTexture.active = target;
                readBack.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
                // The pages of ReadPixels and EncodeToPNG both call Apply after ReadPixels.
                readBack.Apply(false, false);

                byte[] png = ImageConversion.EncodeToPNG(readBack);
                if (png == null || png.Length == 0)
                {
                    throw new InvalidOperationException("FrameCapture.WritePng: the PNG encoder returned no data.");
                }
                string folder = Path.GetDirectoryName(Path.GetFullPath(pngPath));
                if (!string.IsNullOrEmpty(folder)) Directory.CreateDirectory(folder);
                File.WriteAllBytes(pngPath, png);
            }
            finally
            {
                RenderTexture.active = previousActive;
                if (readBack != null) UnityEngine.Object.Destroy(readBack);
                if (target != null)
                {
                    target.Release();
                    UnityEngine.Object.Destroy(target);
                }
            }
        }
    }
}
