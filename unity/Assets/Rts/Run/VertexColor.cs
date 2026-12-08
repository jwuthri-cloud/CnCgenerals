// Vertex colours of the meshes that Rts.Run fills, such as the overlay (docs/unity/unity-layer.md, section 7.2).
// Hand-written; no TypeScript twin.
// The project renders in linear colour. Unity converts colour constants and sRGB textures to linear. This class
// assumes that Unity passes mesh vertex colours to the shader as they are: no documentation page says so, and the
// first test round in Unity checks it. The TypeScript gives its colours as sRGB components, so this class makes them
// linear-light bytes, and the display driver copies the bytes unchanged.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public static class VertexColor
    {
        /// An sRGB component in [0, 1] (clamped first) as a linear-light byte, by the sRGB transfer function:
        /// linear = s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ^ 2.4; byte = Round(linear * 255).
        /// Throws for NaN.
        public static byte LinearByte(double srgb)
        {
            if (double.IsNaN(srgb)) throw new SimException("vertex color: an sRGB component is NaN");
            double s = Min(1, Max(0, srgb));
            double linear = s <= 0.04045 ? s / 12.92 : Pow((s + 0.055) / 1.055, 2.4);
            return (byte)Round(linear * 255);
        }

        /// An alpha in [0, 1] (clamped first) as a byte: Round(alpha * 255). Alpha is not converted. Throws for NaN.
        public static byte AlphaByte(double alpha)
        {
            if (double.IsNaN(alpha)) throw new SimException("vertex color: an alpha is NaN");
            double a = Min(1, Max(0, alpha));
            return (byte)Round(a * 255);
        }
    }
}
