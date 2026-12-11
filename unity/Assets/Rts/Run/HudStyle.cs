// Sizes and colours of the heads-up display (hand-written; docs/unity/unity-layer.md, part hud).
// The values come from public/play.css and src/web/play/minimap.ts. Sizes are client units: the screen is
// InputFrame.CLIENT_HEIGHT units high, so every CSS pixel of play.css is one client unit. Colours are
// 0xRRGGBBAA in sRGB; a CSS alpha a becomes round(a * 255) with halves up.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;

namespace Rts.Run
{
    public static class HudStyle
    {
        public const double MARGIN = 8;              // panels from the screen edges (play.css:39, :61, :66)
        public const double BORDER = 1;              // panel border (play.css:34)
        public const double TOP_BAR_HEIGHT = 38;     // play.css:39
        public const double TOP_BAR_BOTTOM = 46;     // play.css:4
        public const double TOP_PAD_X = 16;          // play.css:39
        public const double GROUP_GAP = 18;          // play.css:43
        public const double SPEED_GAP = 4;           // play.css:50
        public const double PLAYER_GAP = 12;         // play.css:44
        public const double STAT_GAP = 6;            // play.css:46
        public const double LABEL_HEIGHT = 16;       // box of a 10 px label
        public const double VALUE_HEIGHT = 20;       // box of a 14 px value
        public const double BUTTON_HEIGHT = 26;      // top bar buttons
        public const double SPEED_BUTTON_WIDTH = 38; // the buttons of speeds 1 to 8
        public const double MAX_BUTTON_WIDTH = 46;   // "Max"
        public const double PAUSE_BUTTON_WIDTH = 70; // "Resume" fits
        public const double PLAYER_NAME_WIDTH = 56;
        // Stat label widths (10 px upper case) and value widths (14 px).
        public const double CREDITS_LABEL = 52, CREDITS_VALUE = 64;
        public const double UNITS_LABEL = 38, UNITS_VALUE_VIEWER = 72, UNITS_VALUE_WATCH = 32;
        public const double STRUCTURES_LABEL = 34, STRUCTURES_VALUE = 28;
        public const double TIME_LABEL = 30, TIME_VALUE = 52;
        public const double FPS_LABEL = 24, FPS_VALUE = 32;

        // The minimap side is clamp(MINIMAP_MIN, min(width - COMMAND_WIDTH - MINIMAP_SIDE_ROOM, 28 % of the height), MINIMAP_MAX).
        public const double MINIMAP_MIN = 120, MINIMAP_MAX = 200, MINIMAP_HEIGHT_SHARE = 0.28;
        public const double COMMAND_WIDTH = 304, MINIMAP_SIDE_ROOM = 46;

        // The bottom console (client units). It spans the screen: the minimap on the left, the selection in the
        // middle, the command card of CARD_COLUMNS x CARD_ROWS square buttons on the right.
        public const double CONSOLE_HEIGHT = 240, CONSOLE_TRIM_HEIGHT = 3, CONSOLE_PAD = 8, CONSOLE_GAP = 10;
        public const double MINIMAP_SIDE = 204;
        public const double CARD_COLUMNS = 5, CARD_ROWS = 3, CARD_CELL = 62, CARD_GAP = 6, CARD_PAD = 6;
        public const double PORTRAIT_SIDE = 150, PORTRAIT_GAP = 14, SELECTION_TEXT_PAD = 12;
        public const double TOP_PANEL_HEIGHT = 38, CLOCK_WIDTH = 150, FEED_WIDTH = 300, FEED_HEIGHT = 26, FEED_GAP = 4;
        public const double MINIMAP_PAD = 6;
        public const double MINIMAP_RASTER_SCALE = 2; // MAX_DEVICE_PIXEL_RATIO of minimap.ts

        public const double COMMAND_PAD = 8, COMMAND_GAP = 8;
        public const double SELECTION_WIDTH = 176, SELECTION_MIN_HEIGHT = 120;
        public const double SELECTION_PAD_X = 8, SELECTION_PAD_Y = 7, SELECTION_GAP = 5;
        public const double TITLE_HEIGHT = 17, LINE_TEXT_HEIGHT = 16, LINE_GAP = 4, BAR_GAP = 2, BAR_HEIGHT = 4;
        public const double HINT_HEIGHT = 72;        // 5 lines of 11 px at line-height 1.3
        public const double GRID_COLUMNS = 3, CELL_WIDTH = 92, CELL_HEIGHT = 60, CELL_GAP = 5;
        public const double MESSAGE_WIDTH = 160, MESSAGE_HEIGHT = 26, MESSAGE_GAP = 4, MESSAGE_TOP_OFFSET = 38;
        public const double STATUS_TOP_OFFSET = 8, STATUS_PAD_X = 10, STATUS_PAD_Y = 2;
        public const double STATUS_CHAR_WIDTH = 6.6, STATUS_LINE_HEIGHT = 17.6, STATUS_MAX_SHARE = 0.9;
        public const double END_CARD_WIDTH = 360, END_PAD_Y = 22, END_GAP = 10, END_TITLE_HEIGHT = 36, END_TIME_HEIGHT = 16;
        public const double END_HEAD_HEIGHT = 21, END_ROW_HEIGHT = 24, END_COLUMN_0 = 100, END_COLUMN_1 = 100, END_COLUMN_2 = 120;
        public const double END_BUTTON_WIDTH = 110, END_BUTTON_HEIGHT = 31, END_BUTTON_MARGIN = 6, END_CELL_PAD = 10;

        // The console look: deep steel-blue panels with a cyan edge light, glassy buttons, gold resources.
        public const uint PANEL_BG = 0x0A1424F2, PANEL_LINE = 0x46C8FFB0;
        public const uint TEXT = 0xCFE3F2FF, TEXT_BRIGHT = 0xF2FAFFFF, DIM = 0x7F97ADFF, WHITE = 0xFFFFFFFF;
        public const uint BLUE = 0x3D8BFFFF, RED = 0xE4483CFF, GOLD = 0xFFC94AFF, GREEN = 0x45E07AFF;
        public const uint BUTTON_BG = 0x16304CFF, SELECTION_BG = 0x08101CE6, BAR_TRACK = 0x0B1A2AFF, REASON = 0xFF8A7AFF;
        public const uint CONSOLE_BG = 0x070E1AF5, CONSOLE_TRIM = 0x46C8FFE0, HOVER_GLOW = 0x7FE0FF66, ACTIVE_GLOW = 0x5FB2FFB0;
        public const uint PORTRAIT_BG = 0x0B1622FF, HOTKEY_BG = 0x000000A0;
        public const int DISABLED_PERCENT = 55;
        public const uint MESSAGE_LINE = 0xD8433A99, END_BACKDROP = 0x080A0E8C, STATUS_BG = 0x0F131ABF;
        // The armoured console: gunmetal plates (tints of HudSkin.Plate and Bezel, which are grey), dark glass screens,
        // machined keys, labels engraved in light steel, and one faction accent for lights, brackets and active keys.
        public const uint METAL = 0x6A7480FF, METAL_RAISED = 0x87929EFF, SCREEN = 0x2C3D4EFF, SOCKET = 0x55606EFF;
        public const uint KEY_FACE = 0x5A6470FF, KEY_HOVER = 0x77838FFF, KEY_OFF = 0x353B43FF;
        public const uint ENGRAVE = 0x9AABBDFF, RANK_OFF = 0x3A4553FF;
        /// The faction accent: steel blue for the USA. ponytail: one faction plays today; a table by faction when the
        /// simulation has factions (China red, Soviet amber).
        public const uint ACCENT = 0x5CB8FFFF;
        /// How far the minimap and command housings rise above the console; the width of a bezel.
        public const double HOUSING_RISE = 14, BEZEL = 12;
        /// Alert pings: their life, the time before another ping near the same place, and how near is near (minimap units).
        public const double PING_MS = 2400, PING_GAP_MS = 5000, PING_NEAR = 24;
        /// The names of the armour classes of units.json, by index.
        public static readonly string[] ARMOR_NAMES = { "Infantry", "Light", "Heavy", "Structure" };
        /// What each type is for, in a few words: the selection screen and the tooltips show it.
        public static readonly IReadOnlyDictionary<string, string> TYPE_ROLES = new Dictionary<string, string>
        {
            { "headquarters", "Command centre. Trains harvesters and takes their cargo." },
            { "barracks", "Trains infantry." },
            { "factory", "Builds vehicles." },
            { "harvester", "Gathers crystals and brings them home." },
            { "infantry_rifle", "Light infantry with a rifle. Strong against infantry." },
            { "infantry_rocket", "Infantry with a rocket launcher. Hits vehicles hard." },
            { "vehicle_scout", "Fast armed car for scouting. Strong against infantry." },
            { "vehicle_tank", "Main battle tank. Heavy armour; its shells break vehicles and structures." },
        };
        public const uint DRAG_LINE = 0x6EFF8CE6, DRAG_FILL = 0x6EFF8C1F;
        public const uint MINIMAP_SURROUND = 0x0D1117FF, MINIMAP_NODE = 0xF2C14EFF, MINIMAP_OUTLINE = 0xFFFFFFE6;

        /// World units between the camera and the HUD canvas: twice MatchCamera.CAMERA_NEAR, so the canvas lies past
        /// the near plane and in front of the world.
        public const double CANVAS_PLANE_DISTANCE = 2;
        /// Operating-system fonts for the HUD, in the order of preference.
        public static readonly string[] FONT_NAMES = { "Avenir Next Condensed", "DIN Alternate", "Bahnschrift", "Roboto Condensed", "Arial", "Helvetica", "Liberation Sans", "DejaVu Sans", "Noto Sans" };
        /// The default size of the font that HudView makes; each Text sets its own size.
        public const int FONT_SIZE = 12;

        /// "#rrggbb" (lower or upper case) to 0xRRGGBBFF. Anything else throws.
        public static uint ColorOf(string hex)
        {
            if (hex == null || hex.Length != 7 || hex[0] != '#')
            {
                throw new SimException("hud: a colour must be \"#rrggbb\", got " + (hex == null ? "null" : "\"" + hex + "\""));
            }
            uint rgb = 0;
            for (int i = 1; i < 7; i++)
            {
                rgb = (rgb << 4) | (uint)HexDigit(hex, hex[i]);
            }
            return (rgb << 8) | 0xFF;
        }

        private static int HexDigit(string hex, char c)
        {
            if (c >= '0' && c <= '9') return c - '0';
            if (c >= 'a' && c <= 'f') return c - 'a' + 10;
            if (c >= 'A' && c <= 'F') return c - 'A' + 10;
            throw new SimException("hud: a colour must be \"#rrggbb\", got \"" + hex + "\"");
        }

        /// Alpha times percent / 100, rounded half up: (a * percent + 50) / 100. The colour channels stay.
        /// A CSS opacity on a whole button becomes this fade on each of its items.
        public static uint Fade(uint color, int percent)
        {
            if (percent < 0 || percent > 100) throw new SimException("hud: a fade must be 0 to 100 percent, got " + percent);
            uint alpha = color & 0xFF;
            uint faded = (alpha * (uint)percent + 50) / 100;
            return (color & 0xFFFFFF00) | faded;
        }

        /// The minimap side S in client units for a screen width (play.css:28):
        /// clamp(120, min(width - 304 - 46, 0.28 * 1080), 200).
        public static double MinimapSize(double clientWidth)
        {
            if (!JsNumber.IsFinite(clientWidth)) throw new SimException("hud: the client width must be finite, got " + clientWidth);
            // The console keeps the minimap at one size.
            return MINIMAP_SIDE;
        }

        /// The names of FONT_NAMES found in `installed` (Font.GetOSInstalledFontNames of the display driver),
        /// in FONT_NAMES order. Throws when none is installed.
        public static string[] PickFonts(string[] installed)
        {
            if (installed == null) throw new SimException("hud: the list of installed fonts is null");
            int found = 0;
            bool[] present = new bool[FONT_NAMES.Length];
            for (int i = 0; i < FONT_NAMES.Length; i++)
            {
                for (int j = 0; j < installed.Length; j++)
                {
                    if (string.Equals(installed[j], FONT_NAMES[i], StringComparison.Ordinal))
                    {
                        present[i] = true;
                        found++;
                        break;
                    }
                }
            }
            if (found == 0)
            {
                throw new SimException("hud: none of the fonts " + string.Join(", ", FONT_NAMES) + " is installed");
            }
            string[] names = new string[found];
            int next = 0;
            for (int i = 0; i < FONT_NAMES.Length; i++)
            {
                if (present[i])
                {
                    names[next] = FONT_NAMES[i];
                    next++;
                }
            }
            return names;
        }
    }
}
