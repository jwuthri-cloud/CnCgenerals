// The data that the heads-up display gives the display driver each frame (hand-written; docs/unity/unity-layer.md,
// part hud). Hud fills it; HudView copies it into UI objects. Client units: the screen is InputFrame.CLIENT_HEIGHT
// high and clientWidth wide, with the origin at the top left and y down.
using System;
using System.Collections.Generic;

namespace Rts.Run
{
    public enum HudItemKind { Rect, Text, Image }

    /// How the display driver draws a Rect: Flat is a plain rectangle; the others are made-in-code pictures tinted by
    /// the item colour: Panel (a dark gradient with cut corners), Frame (a glowing edge, clear inside), Button (a
    /// glassy face), Bar (a segmented bar), Glow (a soft light, for hover and active states).
    /// The armoured console: Plate (brushed, scratched armour that tiles, bevelled edges), Bezel (a raised metal frame
    /// with bolts, clear inside), Recess (a sunken dark glass screen), Key (a machined button), KeyDown (the same,
    /// pushed in), Sweep (a clock wipe that covers HudItem.fill of the box), Ring (a circle line), Shade (a soft
    /// black falloff, top dark). Glyphs, drawn in the box: Credits, Units, Clock, Chevron.
    /// The glass HUD: Glass (frosted glass that blurs the scene behind it, with two cut corners), Edge (the hairline
    /// outline of that shape, clear inside), Facet (the same shape, solid), Chip (a small rounded box), ShadeUp (a soft
    /// black falloff, dark at the top), Light (the Glow sprite as added light, bright enough to bloom).
    public enum HudSkin { Flat, Panel, Frame, Button, Bar, Glow, Plate, Bezel, Recess, Key, KeyDown, Sweep, Ring, Shade, Credits, Units, Clock, Chevron, Glass, Edge, Facet, Chip, ShadeUp, Light }

    /// The nine places of a text in its box. The names are those of UnityEngine.TextAnchor; HudView maps them by a switch.
    public enum HudAlign { UpperLeft, UpperCenter, UpperRight, MiddleLeft, MiddleCenter, MiddleRight, LowerLeft, LowerCenter, LowerRight }

    /// One thing to draw. Hud reuses these objects every frame, so a caller copies what it keeps.
    public sealed class HudItem
    {
        public HudItemKind kind;
        public double x, y, width, height; // client units, origin top left, y down; width and height >= 0
        public uint color;                 // 0xRRGGBBAA sRGB. Rect: fill. Text: text colour. Image: tint (always white)
        public string text;                // Text only (may be "", may hold "\n"); null otherwise
        public int fontSize;               // Text: client units; 0 otherwise
        public bool bold;                  // Text: weight 600 or more in play.css
        public HudAlign align;             // Text
        public bool wrap;                  // Text: true = word wrap inside the width; false = one line that may run past the box
        public string image;               // Image: "minimap", "icon:<typeId>" (a still picture of the type's model) or "live:<typeId>" (a turning model in a camera-feed look); null otherwise
        public HudSkin skin;               // Rect: how it is drawn; Flat otherwise
        public double fill;                // Rect with skin Sweep: the covered share, 0 to 1; 0 otherwise
    }

    /// A place that takes the pointer, from the last Hud.Build. Hud keeps these objects; callers only read them.
    public sealed class HudRegion
    {
        public string key;      // "panel:top", "panel:power", "panel:minimap", "panel:command", "panel:selection", "panel:end", "speed:1",
                                // "speed:2", "speed:4", "speed:8", "speed:max", "pause", "minimap", "attack-move", "stop",
                                // "build:<typeId>", "train:<typeId>", "play-again"
        public string action;   // null (a panel only blocks), "speed", "pause", "minimap", "attack-move", "stop", "build", "train", "unqueue", "new-match"
        public double x, y, width, height;
        public bool enabled;    // false for a disabled grid button; true otherwise
        public int speed;       // action "speed": 1, 2, 4, 8 or ProtocolModule.SPEED_MAX; 0 otherwise
        public string typeId;   // action "build" or "train"; null otherwise
        public int group;       // action "recall-group": 1 to 9; action "event": the line index; 0 otherwise

        /// Left and top edges are inside, right and bottom edges are outside.
        public bool Contains(double px, double py)
        {
            return px >= x && px < x + width && py >= y && py < y + height;
        }
    }

    /// The output of Hud.Build. One instance per Hud, reused every frame.
    public sealed class HudFrame
    {
        public HudItem[] items;       // in draw order, first drawn first; grows, never shrinks
        public int count;             // items in use
        public MinimapRaster minimap; // the picture of the image item "minimap"; the same object every frame
    }
}
