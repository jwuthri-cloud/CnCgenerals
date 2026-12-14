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
        // The power bar of the top bar (milestone-1 section 3.1): the panel and the bar of supply against demand.
        public const double POWER_WIDTH = 232, POWER_BAR = 84;
        public const double STRUCTURES_LABEL = 34, STRUCTURES_VALUE = 28;
        public const double TIME_LABEL = 30, TIME_VALUE = 52;
        public const double FPS_LABEL = 24, FPS_VALUE = 32;

        // The minimap side is clamp(MINIMAP_MIN, min(width - COMMAND_WIDTH - MINIMAP_SIDE_ROOM, 28 % of the height), MINIMAP_MAX).
        public const double MINIMAP_MIN = 120, MINIMAP_MAX = 200, MINIMAP_HEIGHT_SHARE = 0.28;
        public const double COMMAND_WIDTH = 304, MINIMAP_SIDE_ROOM = 46;

        // The bottom console (client units). It spans the screen: the minimap on the left, the selection in the
        // middle, the command card of CARD_COLUMNS x CARD_ROWS square buttons on the right.
        public const double CONSOLE_HEIGHT = 240, CONSOLE_TRIM_HEIGHT = 3, CONSOLE_PAD = 8, CONSOLE_GAP = 10;
        public const double MINIMAP_SIDE = 176;
        public const double CARD_COLUMNS = 5, CARD_ROWS = 3, CARD_CELL = 60, CARD_GAP = 6, CARD_PAD = 11;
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

        // The glass HUD: thin panels of frosted glass that float over the battlefield, hairline edges, warm white
        // type on neutral greys, and one restrained accent, amber, for what is live, chosen or yours to act on.
        // Health and alerts keep their own colours (mint, amber, red).
        public const uint INK = 0xF1ECE2FF, INK_DIM = 0xB4AEA2FF, INK_FAINT = 0x7F7A70FF, WHITE = 0xFFFFFFFF;
        public const uint ACCENT = 0xF0A63AFF, ACCENT_TEXT = 0xF7C374FF;
        public const uint RED = 0xE5483BFF, MINT = 0x8ED8A6FF, GOLD = 0xF3C164FF;
        /// The tint of the glass (the shader mixes it with the blurred scene), its hairline, and a stronger hairline.
        public const uint GLASS = 0x0A0C0EFF, HAIR = 0xFFFFFF30, HAIR_STRONG = 0xFFFFFF5C;
        /// Faces of keys and cells: plain, under the pointer, disabled; the track of a bar; an empty socket.
        public const uint FACE = 0x1B1E22D0, FACE_HOVER = 0x2B2F34E6, FACE_OFF = 0x121416B0, TRACK = 0xFFFFFF1A, SOCKET = 0xFFFFFF0C;
        /// The soft shadow under a floating panel.
        public const uint DROP = 0x0000005C;
        public const uint SHORT = 0xF0584AFF, REASON = 0xFF9A7AFF, END_BACKDROP = 0x05060899, STATUS_BG = 0x0F131ABF;
        public const uint DRAG_LINE = 0xF6EEDCC0, DRAG_FILL = 0xF6EEDC14;
        public const uint MINIMAP_SURROUND = 0x0C0D0EFF, MINIMAP_NODE = 0xCDEFF5FF, MINIMAP_OUTLINE = 0xFFFFFFE6;
        /// Old names that dotnet/Rts.Port.Tests/RunHudTest.cs still compiles against (that test checks the browser
        /// layout and is out of date). ponytail: drop them when the test is rewritten for the glass HUD.
        public const uint TEXT = INK_DIM, TEXT_BRIGHT = INK, DIM = INK_FAINT, BLUE = 0x3D8BFFFF, GREEN = MINT;
        public const uint BUTTON_BG = FACE, PANEL_BG = GLASS, PANEL_LINE = HAIR;
        /// The screen margin of the floating panels, the gap between them, and the height of the bottom dock.
        public const double EDGE = 16, DOCK_GAP = 12, DOCK_HEIGHT = 214;
        /// The top strip: its distance from the top edge and its height.
        public const double TOP_Y = 14, TOP_HEIGHT = 40;
        /// Alert pings: their life, the time before another ping near the same place, and how near is near (minimap units).
        public const double PING_MS = 2400, PING_GAP_MS = 5000, PING_NEAR = 24;
        /// The names of the armour classes of units.json, by index.
        public static readonly string[] ARMOR_NAMES = { "Infantry", "Light", "Heavy", "Structure", "Air" };
        /// What each type is for, in a few words: the selection screen and the tooltips show it.
        public static readonly IReadOnlyDictionary<string, string> TYPE_ROLES = new Dictionary<string, string>
        {
            { "usa_headquarters", "Command centre. Trains Cargo Haulers and takes their cargo." },
            { "usa_training_ground", "Trains infantry." },
            { "usa_vehicle_plant", "Builds vehicles." },
            { "usa_fuel_cell_array", "Power +40. A deficit has no effect for its first 20 s." },
            { "usa_missile_battery", "Powered defence: missiles against ground and air." },
            { "usa_research_lab", "Researches the four USA upgrades. Needed for the Long Rifle and Guided Howitzer." },
            { "usa_oil_well", "Income on an oil seep: 30 credits every 2 s with Contracts. Low hit points." },
            { "usa_flight_line", "Trains aircraft. 3 jet pads: each jet owns one and rearms there." },
            { "usa_attack_helicopter", "Hovering gunship: rockets against ground. Stays in the field." },
            { "usa_strike_jet", "Two heavy missiles per sortie, then home to its pad to rearm." },
            { "usa_glide_strike_silo", "Superweapon: one glide warhead, 1,400 Blast within 2.5 tiles. Charges 320 s, then 280 s." },
            { "usa_cargo_hauler", "Harvester: medium load, fast." },
            { "usa_rifleman", "Basic infantry with a rifle. Strong against infantry." },
            { "usa_missile_team", "Guided missiles against vehicles; also hits aircraft." },
            { "usa_recon_car", "Fast wheeled scout with long sight." },
            { "usa_strike_tank", "Main battle tank: fast for its weight, costly." },
            { "usa_repair_truck", "Repairs own vehicles within 3 tiles. No weapon." },
            { "usa_long_rifle", "Sniper: very long range against infantry, long sight." },
            { "usa_missile_car", "Wheeled tank hunter with long-range missiles; light armour." },
            { "usa_guided_howitzer", "Precision artillery: long range, small blast; needs others to spot." },
            { "china_headquarters", "Command centre. Trains Ore Loaders and takes their cargo." },
            { "china_infantry_hall", "Trains infantry." },
            { "china_vehicle_works", "Builds vehicles." },
            { "china_grid_station", "Power +100. At 150% of demand, production is 15% faster." },
            { "china_cannon_tower", "Powered defence: a cannon against ground targets." },
            { "china_planning_bureau", "Researches the China upgrades. Needed for the Mortar Crew." },
            { "china_coal_mine", "Income: 15 credits every 2 s, and power +20." },
            { "china_drone_hangar", "Trains drones. 5 jet pads: each jet drone owns one and rearms there." },
            { "china_strike_drone", "Cheap unmanned jet: three missiles per sortie against ground." },
            { "china_escort_drone", "Unmanned air-to-air jet. Hits aircraft only." },
            { "china_spotter_drone", "Hovering unarmed drone with long sight: spots for the artillery." },
            { "china_drone_bomber", "Attack-move: a run of 4 bombs along its line, then home. Needs the Planning Bureau." },
            { "china_swarm_launcher", "Superweapon: 24 munitions over 12 s, each 120 Rocket on an enemy unit within 8 tiles." },
            { "china_ore_loader", "Harvester: small load, cheap, quick to fill." },
            { "china_rifle_trooper", "Basic infantry, the cheapest in the game." },
            { "china_rocket_trooper", "Anti-tank infantry, ground only." },
            { "china_drone_launcher", "Launches strike drones: long-range splash fire; needs others to spot." },
            { "china_line_tank", "Main battle tank: cheaper and lighter than the others." },
            { "china_aa_missile_carrier", "Anti-air missiles. Hits aircraft only." },
            { "china_mortar_crew", "Cheap indirect fire against infantry; needs others to spot." },
            { "soviet_headquarters", "Command centre. Trains Ore Carriers and takes their cargo." },
            { "soviet_muster_hall", "Trains infantry." },
            { "soviet_tank_works", "Builds vehicles." },
            { "soviet_gun_emplacement", "Defence with its own generator: a heavy gun against ground targets." },
            { "soviet_engineering_bureau", "Researches the Soviet upgrades. Needed for the Assault Gunner." },
            { "soviet_crypto_farm", "Income: 10 credits every 2 s, 2 more for each minute it stands, up to 30." },
            { "soviet_rotor_pad", "Trains helicopters. No pad limit." },
            { "soviet_assault_helicopter", "Armoured helicopter: rockets against ground." },
            { "soviet_heavy_gunship", "Very tough helicopter: autocannon against infantry and light vehicles." },
            { "soviet_siege_cannon", "Superweapon: 3 shells 4 s apart, each 500 Blast within 3 tiles. Own generator." },
            { "soviet_ore_carrier", "Harvester: large load, armoured, slow." },
            { "soviet_motor_rifleman", "Basic infantry, tougher than the others." },
            { "soviet_rocket_gunner", "Anti-tank infantry, ground only." },
            { "soviet_breakthrough_tank", "Heavy tank: slow, the most hit points." },
            { "soviet_salvo_track", "Rocket artillery: the longest range, splash; needs others to spot." },
            { "soviet_aa_gun_track", "Rapid-fire anti-air gun; also hits ground." },
            { "soviet_assault_gunner", "Armoured infantry with a thermobaric launcher: splash against infantry." },
            { "soviet_fighting_track", "Tracked autocannon carrier." },
            { "iraq_headquarters", "Command centre. Trains Ore Runners and takes their cargo." },
            { "iraq_infantry_camp", "Trains infantry. Takes harvester cargo, like every Iraq structure." },
            { "iraq_motor_pool", "Builds vehicles. Takes harvester cargo, like every Iraq structure." },
            { "iraq_gun_post", "Powered defence: a quick cannon against ground targets. Takes harvester cargo." },
            { "iraq_staff_college", "Researches the Iraq upgrades. Needed for the Wheel Gun. Takes harvester cargo." },
            { "iraq_trade_bazaar", "Income: 12 credits every 2 s, and 15% of the cost of every enemy unit destroyed." },
            { "iraq_jet_apron", "Trains aircraft. 4 jet pads: each jet owns one and rearms there. Takes harvester cargo." },
            { "iraq_ground_attack_jet", "Cannon jet: four bursts per sortie, then home to its pad." },
            { "iraq_pursuit_jet", "Fast air-to-air jet. Hits aircraft only." },
            { "iraq_scout_helicopter", "Light, fast helicopter with long sight and light guns." },
            { "usa_kite", "Unarmed survey drone of the Survey Kite power: circles a point, then leaves." },
            { "china_cover_drone", "Strike Drone of the Air Cover power: guards a point, then leaves." },
            { "iraq_forward_post", "Small, cheap drop-off that extends the build range. Does not keep you in the match." },
            { "iraq_reserve_depot", "Superweapon: a Seasoned battle group appears at your Headquarters or a Forward Post." },
            { "iraq_generator_truck", "Power +45 after standing still for 3 s; none while it moves. No weapon." },
            { "iraq_ore_runner", "Harvester: small load, the fastest." },
            { "iraq_patrol_soldier", "Basic infantry, the fastest on foot." },
            { "iraq_launcher_crew", "Anti-tank infantry, ground only." },
            { "iraq_fast_attack_car", "Fast wheeled raider with a machine gun, long sight." },
            { "iraq_cavalry_tank", "Main battle tank: the fastest tank, lighter gun." },
            { "iraq_air_defence_truck", "Long-range anti-air missiles. Hits aircraft only." },
            { "iraq_recovery_crew", "Repairs one own vehicle within 2 tiles. No weapon." },
            { "iraq_wheel_gun", "8-wheeled assault gun: big gun, fast, light armour." },
        };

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
