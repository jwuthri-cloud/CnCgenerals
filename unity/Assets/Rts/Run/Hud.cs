// The heads-up display of the match (hand-written; docs/unity/unity-layer.md, part hud).
// It turns the match state into a HudFrame of rectangles, texts and one image, keeps the regions that take the
// pointer, and runs the actions of clicks and hotkeys. It holds the rules of src/web/play/hud.ts, command-bar.ts,
// top-bar.ts, end-screen.ts, the pointer rules of minimap.ts, and the layout of public/play.css as fixed boxes.
using System;
using System.Collections.Generic;
using System.Globalization;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;
using Rts.Data;
using static Rts.Play.JsNumber;
using static Rts.Run.HudStyle;

namespace Rts.Run
{
    /// What the HUD reads and calls. TS: HudDeps of src/web/play/hud.ts, plus newMatch (the browser reloads the page).
    public sealed class HudDeps
    {
        public int? viewer;              // the human player; null only in watch mode
        public MatchView view;           // must hold a snapshot
        public Sight sight;
        public Controller controller;    // null in watch mode
        public CameraControl camera;     // the MatchCamera: LookAt, ViewCorners
        public MatchCamera projector;    // the same camera: world to client points, for the army badges; may be null
        public MapRender map;
        public ResourceNode[] nodes;     // in the order of the map file
        public UnitTypeDef[] unitTypes;
        public int maxUnitsPerPlayer;
        public int[] speeds;             // MatchConfig.speedChoices
        public Action<int> setSpeed;
        public Action<bool> setPaused;
        public Func<bool> paused;        // the pause state, which the P key also changes
        public Func<double> frameRate;   // frames per second over the last frames
        public Action newMatch;          // "Play again"
        public Action<bool> press;       // a left release over the pressed button: true when enabled; may be null
    }

    /// The HUD of one match. Build lays out a frame; the pointer and hotkey calls use the regions of the last Build,
    /// which is the frame the person saw.
    public sealed partial class Hud : HudInput
    {
        /// The top bar, the command bar and the minimap refresh at most this often (hud.ts:19, :72-79).
        public const double REFRESH_INTERVAL_MS = 100;

        private const int INITIAL_ITEMS = 256;

        // Font sizes of play.css, in client units.
        private const int FONT_HUD = 13;         // .play-hud
        private const int FONT_LABEL = 11;       // .play-label, end table head
        private const int FONT_VALUE = 15;       // .play-value
        private const int FONT_BUTTON = 14;      // .play-button
        private const int FONT_TITLE = 13;       // .play-selection-title
        private const int FONT_HINT = 11;        // .play-hint
        private const int FONT_COMMAND = 10;     // .play-command-label, .play-command-detail
        private const int FONT_SMALL = 11;       // .play-command-reason, .play-command-hotkey
        private const int FONT_END_TITLE = 40;   // .play-end-title
        private const int FONT_END_BUTTON = 13;  // .play-again
        private const int FONT_STATUS = 11;      // #status
        private const int FONT_CLOCK = 26;
        private const int FONT_PANEL_TITLE = 28;
        private const int FONT_STAT = 22;
        private const int FONT_TOOLTIP_TITLE = 20;
        private const int FONT_TINY = 10;
        private const double PANEL_BAR_HEIGHT = 6;
        private const double UNIT_CELL = 44, UNIT_CELL_GAP = 6;
        private const double SELECTION_PANEL_WIDTH = 620, PAUSE_WIDTH = 74, END_WIDTH = 420;
        private const uint RANK_OFF = 0xFFFFFF2A;
        // Motion, in milliseconds: the panels ease in, the selection slides in on a change, keys light under the
        // pointer, the speed light slides, the credits count, their changes drop and fade, the minimap scan line
        // sweeps, the LIVE mark blinks.
        private const double INTRO_MS = 700, SELECTION_MS = 320, HOVER_MS = 70, SLIDE_MS = 70, COUNT_MS = 240;
        private const double DELTA_MS = 1600, SCAN_MS = 3600, BLINK_MS = 1400;
        private const int MAX_DELTAS = 3;
        /// The hover light of the tooltip of a button is kept under this prefix and the button's key.
        private const string TOOLTIP_KEY = "tooltip:";
        /// MatchApp's status while the match runs: the line shows only for the end or an error.
        private const string STATUS_ERROR = "ERROR";
        /// The image of an "icon:<typeId>" item: a picture of the type's model, made by the display driver.
        public const string ICON_PREFIX = "icon:";
        /// The image of a "live:<typeId>" item: the type's model turning, as a camera feed (the selection panel).
        public const string LIVE_PREFIX = "live:";

        /// Side padding of the end card (play.css: padding 22px 30px).
        private const double END_PAD_X = 30;

        // Region keys and actions (HudRegion).
        private const string KEY_PANEL_TOP = "panel:top";
        private const string KEY_PANEL_MINIMAP = "panel:minimap";
        private const string KEY_PANEL_POWER = "panel:power";
        private const string KEY_PANEL_COMMAND = "panel:command";
        private const string KEY_PANEL_SELECTION = "panel:selection";
        private const string KEY_PANEL_END = "panel:end";
        private const string KEY_PAUSE = "pause";
        private const string KEY_MINIMAP = "minimap";
        private const string KEY_PLAY_AGAIN = "play-again";
        private const string ACTION_SPEED = "speed";
        private const string ACTION_PAUSE = "pause";
        private const string ACTION_ZOOM_IN = "zoom-in";    // new: the zoom buttons on the minimap panel
        private const string ACTION_ZOOM_OUT = "zoom-out";
        private const string KEY_ZOOM_IN = "zoom-in";
        private const string KEY_ZOOM_OUT = "zoom-out";
        /// new: the one-time hint of the controls (ShowHint): it fades in, stays, and fades out over this time.
        public const double HINT_MS = 7000;
        private const double HINT_FADE_MS = 600;
        private string hintText;
        private double hintStartMs = double.NaN;
        private const string ACTION_RECALL_GROUP = "recall-group";
        private static readonly string[] ASSIGN_HINTS = { "Ctrl 1 to assign", "Ctrl 2 to assign", "Ctrl 3 to assign", "Ctrl 4 to assign", "Ctrl 5 to assign", "Ctrl 6 to assign", "Ctrl 7 to assign", "Ctrl 8 to assign", "Ctrl 9 to assign" };
        private static readonly string[] KEY_ARMIES = { "army:1", "army:2", "army:3", "army:4", "army:5", "army:6", "army:7", "army:8", "army:9" };
        private const string ACTION_MINIMAP = "minimap";
        private const string ACTION_NEW_MATCH = "new-match";
        private const string ACTION_ATTACK_MOVE = "attack-move";
        private const string ACTION_STOP = "stop";
        private const string ACTION_HOLD = "hold";
        private const string ACTION_GUARD = "guard";
        private const string ACTION_PATROL = "patrol";
        private const string ACTION_FORCE_FIRE = "force-fire";
        private const string ACTION_BUILD = "build";
        private const string ACTION_TRAIN = "train";
        /// A cell of the production queue strip; `group` is its slot. A click cancels it with a full refund.
        private const string ACTION_UNQUEUE = "unqueue";
        private const string MINIMAP_IMAGE = "minimap";

        private readonly HudDeps deps;
        private readonly int playerCount;              // players of the first snapshot (hud.ts:58)
        private readonly int[] speeds;
        private readonly string[] speedKeys;
        private readonly string[] speedTexts;
        private readonly string[] playerNames;         // watch mode: the name of each player
        private readonly uint[] playerColors;          // watch mode: the team colour of each player
        private readonly Dictionary<string, int> typeIndexById = new Dictionary<string, int>(); // lookups only
        private readonly HudMessages messages = new HudMessages();
        private readonly MinimapRaster raster;
        private readonly MinimapLayout minimapLayout;  // the displayed minimap, for the pointer
        private readonly HudFrame frame;
        private readonly List<HudRegion> regions = new List<HudRegion>();
        private int regionCount;
        private double lastRefreshMs = double.NegativeInfinity;
        // The last pointer position that TakesPointer saw, for the hover light of the buttons.
        private double hoverX = -1;
        private double hoverY = -1;

        // Top bar texts, made only at a refresh. One entry for the viewer, one per player in watch mode.
        private readonly string[] creditsText;
        private readonly string[] unitsText;
        private readonly string[] structuresText;
        private string clockText = "-";
        private string fpsText = "-";

        // Command bar (command-bar.ts:36-40).
        private int shownRevision = -1;
        private int shownTick = -1;
        private bool pressedOnGrid;
        private bool gridBehind;                       // a grid change waits for a released pointer
        private PanelContent panel = HudTextModule.EMPTY_PANEL;
        private string hint = "";
        private List<GridEntry> shownEntries = new List<GridEntry>();
        // The queue of the selected structure when it produces something, else null.
        private QueueView queue;
        // The units of the viewer over the unit cap, 0 to 1.
        private double unitsShare;
        // The viewer's power (milestone-1 section 3.1): the bar of the top bar, its tooltip and the minimap switch.
        // Null in watch mode: no viewer, no bar, the minimap stays on.
        private PowerView power;
        private string powerText = "";
        private string graceText = "";
        // The stat cells of the selection screen, reused.
        private readonly string[] statLabels = new string[4];
        private readonly string[] statValues = new string[4];
        // The time of this Build, for the pings.
        private double nowMs;
        // Alert pings on the minimap: where the viewer's entities lost health. The health of the last refresh by
        // entity (id and serial), and the one being made.
        private readonly List<Ping> pings = new List<Ping>();
        private Dictionary<long, int> lastHp = new Dictionary<long, int>();
        private Dictionary<long, int> nextHp = new Dictionary<long, int>();
        // The selected units of the last refresh, for the grid of the selection panel: type index and health share.
        private readonly List<int> selectedTypes = new List<int>();
        private const int ARMY_COUNT = 9;
        private readonly Dictionary<int, int> armyTypeCounts = new Dictionary<int, int>();
        private readonly long[] armyKeys = new long[ARMY_COUNT];
        private readonly string[] armyCountText = new string[ARMY_COUNT];
        private readonly string[] armyText = new string[ARMY_COUNT];
        private readonly string[] armyIcon = new string[ARMY_COUNT];   // ICON_PREFIX + the main type id; null when empty
        private readonly double[] armyHealth = new double[ARMY_COUNT]; // mean health share of the army, 0..1
        private int lastRecallGroup;
        private double lastRecallMs = double.NegativeInfinity;
        private const double DOUBLE_RECALL_MS = 380;
        private const int EVENT_LIMIT = 4;
        private const double EVENT_MS = 6000, EVENT_WIDTH = 280, EVENT_HEIGHT = 28, ATTACK_EVENT_GAP_MS = 8000;
        private static readonly string[] KEY_EVENTS = { "event:0", "event:1", "event:2", "event:3" };
        private const string ACTION_EVENT = "event";
        private readonly List<HudEvent> events = new List<HudEvent>();
        private HashSet<long> lastBuilding = new HashSet<long>(), nextBuilding = new HashSet<long>();
        private double lastAttackEventMs = double.NegativeInfinity;
        private readonly List<double> selectedHealth = new List<double>();

        // Motion: the time of the first and of the last Build, the step of this one, the offset and opacity that new
        // items get, and the eased values that carry from frame to frame.
        private double startMs = double.NaN;
        private double lastBuildMs = double.NaN;
        private double frameMs;
        private double motionX;
        private double motionY;
        private double motionAlpha = 1;
        private readonly Dictionary<string, double> hoverLight = new Dictionary<string, double>();
        private double speedLightX = double.NaN;
        private double speedLightWidth = double.NaN;
        // The credits of the viewer: the last refresh, the counting value and its text, and the changes that drop.
        private bool creditsKnown;
        private int creditsTarget;
        private double creditsShown = double.NaN;
        private int creditsShownValue = int.MinValue;
        private string creditsShownText = "-";
        private readonly List<Delta> deltas = new List<Delta>();
        // The selection: what it is, and when it last changed (the slide and the flash of the feed).
        private string selectionKey = "";
        private double selectionChangeMs = double.NegativeInfinity;
        private double endShownMs;
        // Texts made at a refresh: the camera's place on the map, the time code of the feed.
        private string cameraText = "";
        private int cameraGridX = -1;
        private int cameraGridZ = -1;
        private string timecodeText = "";
        private readonly string[] cameraNames;
        /// Per type index: the card's "weak against" line, made once; "" for a type with no weak class.
        private readonly string[] weakLines;
        private readonly Dictionary<string, string> trackedTexts = new Dictionary<string, string>();

        // Places of the last Build that the pointer rules need.
        private double minimapX;
        private double minimapY;
        private double gridX;
        private double gridY;
        private double gridWidth;
        private double gridHeight;
        private int commandRegionStart;
        private int commandRegionEnd;

        // Pointer state.
        private string pressedKey;                     // the button under the left press, or null
        private bool minimapDrag;

        // Drag box of the input part.
        private bool dragShown;
        private double dragLeft;
        private double dragTop;
        private double dragRight;
        private double dragBottom;

        // End screen, made by ShowEnd.
        private MatchResult endResult;
        private string endTitle;
        private uint endTitleColor;
        private string endTime;
        private string[] endNames;
        private uint[] endColors;
        private string[] endUnits;
        private string[] endStructures;

        /// The checks of hud.ts:51 and :98-101; makes the MinimapRaster.
        public Hud(HudDeps deps)
        {
            if (deps == null) throw new SimException("match HUD: deps must not be null");
            Require(deps.view, "view");
            Require(deps.sight, "sight");
            Require(deps.camera, "camera");
            Require(deps.map, "map");
            Require(deps.nodes, "nodes");
            Require(deps.unitTypes, "unitTypes");
            Require(deps.speeds, "speeds");
            Require(deps.setSpeed, "setSpeed");
            Require(deps.setPaused, "setPaused");
            Require(deps.paused, "paused");
            Require(deps.frameRate, "frameRate");
            Require(deps.newMatch, "newMatch");
            if (deps.controller != null && deps.viewer == null)
            {
                throw new SimException("match HUD: a controller needs a viewer (the human player)");
            }
            this.deps = deps;
            Snapshot first = LatestSnapshot();
            playerCount = first.credits.Length;

            speeds = Js.Copy(deps.speeds);
            speedKeys = new string[speeds.Length];
            speedTexts = new string[speeds.Length];
            for (int i = 0; i < speeds.Length; i++)
            {
                int speed = speeds[i];
                if (!Js.Includes(ProtocolModule.SPEEDS, speed)) throw new SimException("match HUD: unknown speed " + speed);
                // top-bar.ts:115-119: "Max" for the highest speed, else the factor and U+00D7.
                bool max = speed == ProtocolModule.SPEED_MAX;
                string number = speed.ToString(CultureInfo.InvariantCulture);
                speedKeys[i] = max ? "speed:max" : "speed:" + number;
                speedTexts[i] = max ? "Max" : number + "\u00D7";
            }

            int statRows = deps.viewer == null ? playerCount : 1;
            creditsText = Filled(statRows);
            unitsText = Filled(statRows);
            structuresText = Filled(statRows);
            playerNames = new string[deps.viewer == null ? playerCount : 0];
            playerColors = new uint[playerNames.Length];
            for (int p = 0; p < playerNames.Length; p++)
            {
                playerNames[p] = HudTextModule.PlayerName(p);
                playerColors[p] = ColorOf(HudTextModule.TeamColor(p));
            }

            // command-bar.ts:25: a later type with the same id wins, as in a JS Map.
            for (int i = 0; i < deps.unitTypes.Length; i++)
            {
                string id = deps.unitTypes[i].id;
                if (id == null) throw new SimException("match HUD: unit type " + i + " has no id");
                typeIndexById[id] = i;
            }
            // A research button's id is an upgrade's; its code is types + u (section 3.3).
            UpgradeDef[] upgrades = MatchDataModule.MATCH_DATA.upgrades;
            for (int u = 0; u < upgrades.Length; u++) typeIndexById[upgrades[u].id] = deps.unitTypes.Length + u;

            cameraNames = new string[deps.unitTypes.Length];
            weakLines = new string[deps.unitTypes.Length];
            raster = new MinimapRaster(deps.map, deps.nodes, deps.unitTypes);
            minimapLayout = new MinimapLayout { size = MINIMAP_MAX, mapWidth = deps.map.width, mapHeight = deps.map.height };
            HudItem[] items = new HudItem[INITIAL_ITEMS];
            for (int i = 0; i < items.Length; i++) items[i] = new HudItem();
            frame = new HudFrame { items = items, count = 0, minimap = raster };
        }

        /// True once ShowEnd was called.
        public bool endShown
        {
            get { return endResult != null; }
        }

        /// The layout of this frame. Refreshes the stats, the command bar and the minimap raster when
        /// nowMs - lastRefreshMs >= REFRESH_INTERVAL_MS (the first call always). Returns the same HudFrame each call.
        /// statusLine: the status, then one line per later error, joined with "\n".
        public HudFrame Build(double nowMs, double clientWidth, string statusLine)
        {
            if (!IsFinite(nowMs)) throw new SimException("match HUD: nowMs must be finite, got " + nowMs);
            if (!IsFinite(clientWidth) || clientWidth <= 0)
            {
                throw new SimException("match HUD: the client width must be finite and above 0, got " + clientWidth);
            }
            if (statusLine == null) throw new SimException("match HUD: the status line must not be null");

            messages.Expire(nowMs);
            this.nowMs = nowMs;
            if (double.IsNaN(startMs)) startMs = nowMs;
            frameMs = double.IsNaN(lastBuildMs) ? 0 : Max(0, Min(100, nowMs - lastBuildMs));
            lastBuildMs = nowMs;
            double side = MinimapSize(clientWidth);
            // hud.ts:72-79.
            if (nowMs - lastRefreshMs >= REFRESH_INTERVAL_MS)
            {
                lastRefreshMs = nowMs;
                Snapshot snapshot = LatestSnapshot();
                RefreshStats(snapshot);
                RefreshSuperweapons(snapshot, nowMs);
                RefreshPowers(snapshot);
                if (deps.viewer != null) RefreshPings(snapshot, nowMs, side);
                if (deps.viewer != null) RefreshAlerts(snapshot, nowMs);
                if (deps.controller != null) RefreshCommands(snapshot);
                raster.Draw((int)Round(side * MINIMAP_RASTER_SCALE), snapshot, deps.sight, deps.camera.ViewCorners());
            }

            if (creditsKnown)
            {
                // The credits count towards their value.
                creditsShown = double.IsNaN(creditsShown) ? creditsTarget : Approach(creditsShown, creditsTarget, COUNT_MS);
                if (Abs(creditsShown - creditsTarget) < 0.5) creditsShown = creditsTarget;
                int shown = (int)Round(creditsShown);
                if (shown != creditsShownValue)
                {
                    creditsShownValue = shown;
                    creditsShownText = shown.ToString(CultureInfo.InvariantCulture);
                }
            }

            // Draw order: top bar, minimap, command bar (with the hint and the tooltip), messages, end screen,
            // drag box, status.
            frame.count = 0;
            regionCount = 0;
            commandRegionStart = 0;
            commandRegionEnd = 0;
            if (deps.controller != null && deps.projector != null) ArmyBadges(clientWidth);
            if (deps.viewer != null && deps.projector != null) PowerBadges(clientWidth);
            LayOutTopBar(clientWidth);
            LayOutSuperweapons(clientWidth);
            LayOutPowers();
            LayOutMinimap(side);
            if (deps.viewer != null) LayOutEvents();
            if (deps.controller != null) LayOutCommandBar(clientWidth);
            if (deps.controller != null) PlacementTip();
            LayOutMessages(clientWidth);
            LayOutHint(clientWidth);
            if (endResult != null) LayOutEnd(clientWidth);
            if (dragShown) DragBox(dragLeft, dragTop, dragRight, dragBottom);
            // The status line shows only an error; the end screen tells the result.
            if (statusLine.StartsWith(STATUS_ERROR, StringComparison.Ordinal)) LayOutStatus(clientWidth, statusLine);
            return frame;
        }

        /// The topmost region of the last Build under the point, or null.
        public HudRegion HitAt(double x, double y)
        {
            int index = HitIndex(x, y);
            return index < 0 ? null : regions[index];
        }

        /// The region with this key in the last Build, or null.
        public HudRegion FindRegion(string key)
        {
            for (int i = 0; i < regionCount; i++)
            {
                if (regions[i].key == key) return regions[i];
            }
            return null;
        }

        /// A notice of the controller ("rejected", "cannot-place"), shown from nowMs for HudMessages.SHOW_MS.
        public void Notify(string notice, double nowMs)
        {
            messages.Show(notice, nowMs);
        }

        /// Shows the end screen from the next Build on. A second call replaces the result (end-screen.ts:16-31).
        public void ShowEnd(MatchResult result)
        {
            if (result == null) throw new SimException("match HUD: the match result must not be null");
            if (result.players == null) throw new SimException("match HUD: the match result has no players");
            string key = HudTextModule.EndResultKey(result, deps.viewer);
            int count = result.players.Length;
            string[] names = new string[count];
            uint[] colors = new uint[count];
            string[] units = new string[count];
            string[] structures = new string[count];
            for (int p = 0; p < count; p++)
            {
                // end-screen.ts:41-47: "(you)" after the viewer's name, the name in the team colour.
                string name = HudTextModule.PlayerName(p);
                names[p] = deps.viewer == p ? name + " (you)" : name;
                colors[p] = ColorOf(HudTextModule.TeamColor(p));
                units[p] = result.players[p].units.ToString(CultureInfo.InvariantCulture);
                structures[p] = result.players[p].structures.ToString(CultureInfo.InvariantCulture);
            }
            endTitle = HudTextModule.EndTitle(key);
            // play.css: the title is gold for a victory and red for a defeat.
            endTitleColor = key == "victory" ? GOLD : key == "defeat" ? RED : INK;
            endTime = "Game time " + HudModelModule.FormatClock(result.ticks);
            endNames = names;
            endColors = colors;
            endUnits = units;
            endStructures = structures;
            endResult = result;
            endShownMs = nowMs;
        }

        // --- HudInput ------------------------------------------------------------------------------

        /// True when a region of the last Build is under the point: a panel takes the pointer there.
        /// False before the first Build. True everywhere while the end screen shows.
        public bool TakesPointer(double clientX, double clientY)
        {
            hoverX = clientX;
            hoverY = clientY;
            return HitIndex(clientX, clientY) >= 0;
        }

        /// Left on a button remembers it; left on the minimap moves the camera and starts a minimap drag; right on the
        /// minimap orders the selection there (minimap.ts:75-87). A left press in the grid keeps its buttons until the
        /// release (command-bar.ts:48-50).
        public void PointerDown(int button, double clientX, double clientY)
        {
            int index = HitIndex(clientX, clientY);
            if (index < 0) return;
            HudRegion region = regions[index];
            if (button == MatchInput.LEFT_BUTTON)
            {
                if (region.action == ACTION_MINIMAP)
                {
                    minimapDrag = true;
                    LookAtMinimap(clientX, clientY);
                }
                else if (region.action != null)
                {
                    pressedKey = region.key;
                }
                if (index >= commandRegionStart && index < commandRegionEnd && InGrid(clientX, clientY)) pressedOnGrid = true;
            }
            else if (button == MatchInput.RIGHT_BUTTON && region.action == ACTION_MINIMAP && deps.controller != null)
            {
                GroundPoint point = MinimapPoint(clientX, clientY);
                deps.controller.OrderTo(point.x, point.z);
            }
            else if (button == MatchInput.RIGHT_BUTTON && deps.controller != null)
            {
                // Right click on a queue cell, or on a train or research button with entries queued, cancels: the
                // cell's entry, or the button's last queued entry. The refund shows as a credit change.
                int slot = region.action == ACTION_UNQUEUE ? region.group : region.action == ACTION_TRAIN ? LastQueuedSlot(region.typeId) : -1;
                if (slot >= 0) deps.controller.CancelEntry(slot);
            }
        }

        /// While a minimap drag runs, the camera follows the point (clamped to the map), also outside the minimap
        /// (the canvas captures the pointer, minimap.ts:89-91).
        public void PointerMove(double clientX, double clientY)
        {
            if (minimapDrag) LookAtMinimap(clientX, clientY);
        }

        /// Any release ends the grid wait (command-bar.ts:52-54). A left release ends the minimap drag and, over the
        /// same enabled button as the press, runs its action: a DOM click.
        public void PointerUp(int button, double clientX, double clientY)
        {
            pressedOnGrid = false;
            if (button != MatchInput.LEFT_BUTTON) return;
            minimapDrag = false;
            string key = pressedKey;
            pressedKey = null;
            if (key == null) return;
            int index = HitIndex(clientX, clientY);
            if (index < 0) return;
            HudRegion region = regions[index];
            if (region.key == key && deps.press != null) deps.press(region.enabled);
            if (region.key == key && region.enabled)
            {
                if (region.action == ACTION_RECALL_GROUP) RecallArmy(region.group);
                else if (region.action == ACTION_UNQUEUE) RequireController().CancelEntry(region.group);
                else if (region.action == ACTION_EVENT) { if (region.group < events.Count && !double.IsNaN(events[region.group].x)) deps.camera.LookAt(events[region.group].x, events[region.group].z); }
                else if (region.action == ACTION_SELECT_UNIT) SelectCell(region.group);
                else if (region.action == ACTION_POWER) PressPower(region.group);
                else Run(region.action, region.speed, region.typeId);
            }
            else if (region.key == key) RefusedButton(key);
        }

        /// The gesture ends with no action: the press, the minimap drag and the grid wait are forgotten.
        public void PointerCancel()
        {
            pressedKey = null;
            minimapDrag = false;
            pressedOnGrid = false;
        }

        /// Brings the command grid up to date, then presses the enabled button that shows this letter (input.ts:182-187).
        /// False with no controller, while the grid is behind the controller, with no such button, or when it is disabled.
        /// Selects army `group` (1 to 9), as its digit key does. The same army again within DOUBLE_RECALL_MS also
        /// centres the camera on it.
        public void RecallArmy(int group)
        {
            Controller controller = RequireController();
            controller.RecallGroup(group);
            bool twice = group == lastRecallGroup && nowMs - lastRecallMs <= DOUBLE_RECALL_MS;
            lastRecallGroup = group;
            lastRecallMs = twice ? double.NegativeInfinity : nowMs;
            if (!twice) return;
            Snapshot snapshot = LatestSnapshot();
            EntityRef[] refs = controller.GroupOf(group);
            double sx = 0, sz = 0;
            int n = 0;
            for (int i = 0; i < refs.Length; i++)
            {
                int row = deps.view.RowOf(refs[i]);
                if (row < 0) continue;
                sx += ConvertModule.ToWorld(snapshot.x[row]);
                sz += ConvertModule.ToWorld(snapshot.y[row]);
                n++;
            }
            if (n > 0) deps.camera.LookAt(sx / n, sz / n);
        }

        public bool PressHotkey(string letter)
        {
            if (letter == null) throw new SimException("match HUD: the hotkey letter must not be null");
            if (deps.controller == null) return false;
            if (letter.Length > 1) return PressPowerHotkey(letter); // F5 to F8 (HudPowers.cs)
            RefreshCommands(LatestSnapshot());
            if (gridBehind) return false;
            for (int i = 0; i < shownEntries.Count; i++)
            {
                GridEntry entry = shownEntries[i];
                if (entry.hotkey != letter) continue;
                if (!entry.enabled)
                {
                    RefusedButton(entry.key);
                    return false;
                }
                Run(entry.action, 0, entry.typeId);
                return true;
            }
            return false;
        }

        /// The selection box of a drag on the world, drawn by the next Build. Client units.
        public void ShowDragBox(bool shown, double left, double top, double right, double bottom)
        {
            if (shown && !(IsFinite(left) && IsFinite(top) && left <= right && top <= bottom && IsFinite(right) && IsFinite(bottom)))
            {
                throw new SimException("match HUD: a drag box needs finite edges with left <= right and top <= bottom, got "
                    + left + ", " + top + ", " + right + ", " + bottom);
            }
            dragShown = shown;
            dragLeft = left;
            dragTop = top;
            dragRight = right;
            dragBottom = bottom;
        }

        // --- Refresh -------------------------------------------------------------------------------

        private Snapshot LatestSnapshot()
        {
            // hud.ts:98-101.
            Snapshot snapshot = deps.view.latest;
            if (snapshot == null) throw new SimException("match HUD: the view has no snapshot yet");
            return snapshot;
        }

        /// The texts of the top bar (top-bar.ts:68-79). Strings are made only here.
        private void RefreshStats(Snapshot snapshot)
        {
            if (deps.viewer != null)
            {
                PlayerStats stats = HudModelModule.PlayerStats_(snapshot, deps.viewer.Value, deps.unitTypes, deps.maxUnitsPerPlayer);
                creditsText[0] = stats.credits.ToString(CultureInfo.InvariantCulture);
                if (creditsKnown && stats.credits != creditsTarget) AddDelta(stats.credits - creditsTarget);
                creditsTarget = stats.credits;
                creditsKnown = true;
                unitsText[0] = stats.units.ToString(CultureInfo.InvariantCulture) + " / " + stats.unitCap.ToString(CultureInfo.InvariantCulture);
                unitsShare = stats.unitCap > 0 ? Max(0, Min(1, stats.units / (double)stats.unitCap)) : 0;
                power = HudModelModule.PowerView_(snapshot, deps.viewer.Value);
                powerText = power.supply.ToString(CultureInfo.InvariantCulture) + " / " + power.demand.ToString(CultureInfo.InvariantCulture);
                graceText = power.graceSeconds > 0 ? "GRACE " + power.graceSeconds.ToString(CultureInfo.InvariantCulture) + "s" : "";
            }
            else
            {
                for (int p = 0; p < playerCount; p++)
                {
                    PlayerStats stats = HudModelModule.PlayerStats_(snapshot, p, deps.unitTypes, deps.maxUnitsPerPlayer);
                    creditsText[p] = stats.credits.ToString(CultureInfo.InvariantCulture);
                    unitsText[p] = stats.units.ToString(CultureInfo.InvariantCulture);
                    structuresText[p] = stats.structures.ToString(CultureInfo.InvariantCulture);
                }
            }
            clockText = HudModelModule.FormatClock(snapshot.tick);
            timecodeText = clockText + ":" + (snapshot.tick % ConstantsModule.TICKS_PER_SECOND).ToString("00", CultureInfo.InvariantCulture);
            // 0 means no frame time yet, the frame times are off, or no time passed between the frames (a picture
            // tool that draws at one time): no rate to show, so the readout shows a dash rather than a false 0.
            double rate = deps.frameRate();
            fpsText = rate > 0 ? IntegerText(Round(rate)) : "-";
            // The middle of the camera's view on the ground, in tiles: a grid reference over the minimap.
            GroundPoint[] corners = deps.camera.ViewCorners();
            double cx = 0, cz = 0;
            for (int i = 0; i < corners.Length; i++)
            {
                cx += corners[i].x;
                cz += corners[i].z;
            }
            int gx = (int)Max(0, Floor(cx / Max(1, corners.Length)));
            int gz = (int)Max(0, Floor(cz / Max(1, corners.Length)));
            if (gx != cameraGridX || gz != cameraGridZ || cameraText.Length == 0)
            {
                cameraGridX = gx;
                cameraGridZ = gz;
                cameraText = gx.ToString("000", CultureInfo.InvariantCulture) + " \u00B7 " + gz.ToString("000", CultureInfo.InvariantCulture);
            }
        }

        /// A change of the viewer's credits, shown dropping under them: "+500" in amber, a spend in grey.
        private void AddDelta(int amount)
        {
            if (deltas.Count == MAX_DELTAS) deltas.RemoveAt(0);
            string text = (amount > 0 ? "+" : "\u2212") + Math.Abs(amount).ToString(CultureInfo.InvariantCulture);
            deltas.Add(new Delta { amount = amount, text = text, startMs = nowMs });
        }

        private sealed class Delta
        {
            public int amount;
            public string text;
            public double startMs;
        }

        /// command-bar.ts:80-90. Skips the work when the controller and the snapshot are the ones shown and the grid
        /// is not behind.
        private void RefreshCommands(Snapshot snapshot)
        {
            Controller controller = deps.controller;
            RefreshArmies(snapshot, controller);
            int revision = controller.revision;
            if (revision == shownRevision && snapshot.tick == shownTick && !gridBehind) return;
            shownRevision = revision;
            shownTick = snapshot.tick;
            int[] rows = SelectedRows(controller);
            selectedTypes.Clear();
            selectedHealth.Clear();
            for (int i = 0; i < rows.Length; i++)
            {
                int type = snapshot.typeIndex[rows[i]];
                selectedTypes.Add(type);
                selectedHealth.Add(Max(0, Min(1, snapshot.hp[rows[i]] / (double)Js.Max(1, HudModelModule.MaxHpOf(snapshot, rows[i], deps.unitTypes[type])))));
            }
            int structureRow = controller.selectionKind == "structure" && rows.Length == 1 ? rows[0] : -1;
            panel = rows.Length == 0 ? HudTextModule.EMPTY_PANEL : PanelOf(snapshot, rows, structureRow);
            string key = panel.title + "|" + panel.typeIndex.ToString(CultureInfo.InvariantCulture) + "|" + rows.Length.ToString(CultureInfo.InvariantCulture);
            if (key != selectionKey)
            {
                selectionKey = key;
                selectionChangeMs = nowMs;
            }
            queue = structureRow >= 0 && Produces(snapshot, structureRow) ? HudModelModule.QueueOf(snapshot, structureRow, deps.unitTypes) : null;
            hint = ModeHint(controller.mode);
            ShowGrid(GridEntries(snapshot, controller, structureRow));
        }

        /// The armies 1 to 9 (the control groups): how many units, and the type most of them are. The text is made
        /// again only when one of them changes.
        private void RefreshArmies(Snapshot snapshot, Controller controller)
        {
            for (int g = 0; g < ARMY_COUNT; g++)
            {
                EntityRef[] refs = controller.GroupOf(g + 1);
                armyTypeCounts.Clear();
                int count = 0, mainType = -1, mainCount = 0;
                double health = 0;
                for (int i = 0; i < refs.Length; i++)
                {
                    int row = deps.view.RowOf(refs[i]);
                    if (row < 0) continue;
                    count++;
                    int type = snapshot.typeIndex[row];
                    health += Max(0, Min(1, snapshot.hp[row] / (double)Js.Max(1, HudModelModule.MaxHpOf(snapshot, row, deps.unitTypes[type]))));
                    int seen;
                    armyTypeCounts.TryGetValue(type, out seen);
                    armyTypeCounts[type] = ++seen;
                    if (seen > mainCount) { mainCount = seen; mainType = type; }
                }
                armyHealth[g] = count == 0 ? 0 : health / count;
                long key = count == 0 ? 0 : ((long)count << 40) | ((long)armyTypeCounts.Count << 20) | (uint)mainType;
                if (key == armyKeys[g] && armyCountText[g] != null) continue;
                armyKeys[g] = key;
                armyCountText[g] = count.ToString(CultureInfo.InvariantCulture) + (count == 1 ? " unit" : " units");
                armyIcon[g] = count == 0 ? null : ICON_PREFIX + deps.unitTypes[mainType].id;
                armyText[g] = count == 0 ? "Empty"
                    : armyTypeCounts.Count == 1 ? TypeLabel(mainType)
                    : TypeLabel(mainType) + " +" + (armyTypeCounts.Count - 1).ToString(CultureInfo.InvariantCulture);
            }
        }

        /// command-bar.ts:92-99: the rows of the selected entities that are in the latest snapshot.
        private int[] SelectedRows(Controller controller)
        {
            List<int> rows = new List<int>();
            EntityRef[] selection = controller.selection;
            for (int i = 0; i < selection.Length; i++)
            {
                int row = deps.view.RowOf(selection[i]);
                if (row >= 0) rows.Add(row);
            }
            return rows.ToArray();
        }

        /// command-bar.ts:101-105: queue lines only for a structure that produces something.
        private PanelContent PanelOf(Snapshot snapshot, int[] rows, int structureRow)
        {
            SelectionSummary summary = HudModelModule.Summarize(snapshot, rows, deps.unitTypes);
            bool producer = structureRow >= 0 && Produces(snapshot, structureRow);
            return HudTextModule.PanelContent_(summary, producer ? HudModelModule.QueueOf(snapshot, structureRow, deps.unitTypes) : null);
        }

        private bool Produces(Snapshot snapshot, int structureRow)
        {
            StructureDef structure = deps.unitTypes[snapshot.typeIndex[structureRow]].structure;
            // A tech building only researches; its queue shows too, so research can be cancelled from it.
            return structure != null && (structure.produces.Length > 0 || (structure.researches?.Length ?? 0) > 0);
        }

        /// A ping where an entity of the viewer lost health since the last refresh, unless a ping younger than
        /// PING_GAP_MS is within PING_NEAR minimap units. Pings older than PING_MS go.
        private void RefreshPings(Snapshot snapshot, double now, double side)
        {
            for (int i = pings.Count - 1; i >= 0; i--)
            {
                if (now - pings[i].startMs >= PING_MS) pings.RemoveAt(i);
            }
            int viewer = deps.viewer.Value;
            minimapLayout.size = side;
            bool primed = lastHp.Count > 0;
            nextHp.Clear();
            nextBuilding.Clear();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != viewer) continue;
                long key = ((long)snapshot.id[row] << 32) | snapshot.serial[row];
                int hp = snapshot.hp[row];
                nextHp[key] = hp;
                int typeIndex = snapshot.typeIndex[row];
                bool structure = deps.unitTypes[typeIndex].structure != null;
                double wx = ConvertModule.ToWorld(snapshot.x[row]), wz = ConvertModule.ToWorld(snapshot.y[row]);
                if (snapshot.constructionLeft[row] > 0) nextBuilding.Add(key);
                else if (lastBuilding.Contains(key)) AddEvent(ALERT_CONSTRUCTION_COMPLETE, TypeLabel(typeIndex) + " complete", MINT, wx, wz, now);
                int before;
                if (!lastHp.TryGetValue(key, out before))
                {
                    if (primed && !structure) AddEvent(ALERT_UNIT_READY, TypeLabel(typeIndex) + " ready", INK, wx, wz, now);
                    continue;
                }
                if (hp >= before) continue;
                double[] at = MinimapModelModule.WorldToMinimap(minimapLayout, wx, wz);
                if (NearPing(at[0], at[1], now)) continue;
                pings.Add(new Ping { x = at[0], y = at[1], startMs = now });
                if (now - lastAttackEventMs >= ATTACK_EVENT_GAP_MS)
                {
                    lastAttackEventMs = now;
                    AddEvent(structure ? ALERT_BASE_UNDER_ATTACK : ALERT_UNITS_UNDER_ATTACK, structure ? "Base under attack" : "Units under attack", RED, wx, wz, now);
                }
            }
            Dictionary<long, int> swap = lastHp;
            lastHp = nextHp;
            nextHp = swap;
            HashSet<long> buildingSwap = lastBuilding;
            lastBuilding = nextBuilding;
            nextBuilding = buildingSwap;
        }

        /// The event feed: glass lines above the minimap, newest at the bottom; they slide in and fade out after
        /// EVENT_MS. A click centres the camera on the place of the event.
        private void LayOutEvents()
        {
            for (int i = events.Count - 1; i >= 0; i--)
            {
                if (nowMs - events[i].startMs >= EVENT_MS) events.RemoveAt(i);
            }
            double y = DockTop() - 10;
            for (int i = events.Count - 1; i >= 0; i--)
            {
                HudEvent e = events[i];
                double age = nowMs - e.startMs;
                double enter = Ease(e.startMs, 220);
                double alpha = Min(enter, Min(1, (EVENT_MS - age) / 600));
                y -= EVENT_HEIGHT + 5;
                Motion(-18 * (1 - enter), 0, alpha);
                bool hover = Hovered(EDGE, y, EVENT_WIDTH, EVENT_HEIGHT);
                GlassPanel(EDGE, y, EVENT_WIDTH, EVENT_HEIGHT, null, false);
                if (hover) AddSkin(EDGE, y, EVENT_WIDTH, EVENT_HEIGHT, 0xFFFFFF10, HudSkin.Chip);
                AddRect(EDGE + 1, y + 6, 2, EVENT_HEIGHT - 12, e.colour);
                AddText(EDGE + 12, y, EVENT_WIDTH - 20, EVENT_HEIGHT, hover ? WHITE : INK, e.text, FONT_HUD, true, HudAlign.MiddleLeft, false);
                AddRegion(KEY_EVENTS[i], ACTION_EVENT, EDGE, y, EVENT_WIDTH, EVENT_HEIGHT).group = i;
            }
            Still();
        }

        private sealed class HudEvent
        {
            public string text;
            public uint colour;
            public double x, z;    // world units: where a click looks
            public double startMs;
        }

        private bool NearPing(double x, double y, double now)
        {
            for (int i = 0; i < pings.Count; i++)
            {
                Ping ping = pings[i];
                if (now - ping.startMs < PING_GAP_MS && Abs(ping.x - x) < PING_NEAR && Abs(ping.y - y) < PING_NEAR) return true;
            }
            return false;
        }

        /// An alert ping on the minimap: minimap units from its top left, and its start time.
        private sealed class Ping
        {
            public double x;
            public double y;
            public double startMs;
        }

        /// command-bar.ts gridEntries: train buttons only for the structure row; build buttons with nothing or the
        /// headquarters selected (HudModelModule.ShownBuildButtons).
        private List<GridEntry> GridEntries(Snapshot snapshot, Controller controller, int structureRow)
        {
            int viewer = deps.viewer.Value;
            List<ButtonState> train = structureRow >= 0
                ? HudModelModule.TrainButtons(snapshot, viewer, deps.unitTypes, deps.maxUnitsPerPlayer, structureRow)
                : new List<ButtonState>();
            List<ButtonState> build = HudModelModule.ShownBuildButtons(snapshot, viewer, deps.unitTypes, controller.selectionKind, structureRow);
            List<GridEntry> entries = HudTextModule.CommandEntries(controller.selectionKind, controller.mode, train, build);
            // A selected own superweapon (slice 10): its fire button first (HudSuperweapons.cs).
            GridEntry fire = FireEntry(snapshot, controller, structureRow);
            if (fire != null) entries.Insert(0, fire);
            return entries;
        }

        /// command-bar.ts:117-123: while the left button is pressed on the grid, a new set of buttons waits, and the
        /// shown buttons keep their states.
        private void ShowGrid(List<GridEntry> entries)
        {
            bool sameButtons = entries.Count == shownEntries.Count;
            for (int i = 0; sameButtons && i < entries.Count; i++)
            {
                sameButtons = entries[i].key == shownEntries[i].key;
            }
            gridBehind = !sameButtons && pressedOnGrid;
            if (gridBehind) return;
            shownEntries = entries;
        }

        /// command-bar.ts:137-143.
        private string ModeHint(Mode mode)
        {
            switch (mode.kind)
            {
                case "idle": return "";
                case "attackMove": return "Attack move: left click a target point; Shift + click queues more. Right click or Esc cancels.";
                case "patrol": return "Patrol: left click the far end. Right click or Esc cancels.";
                case "guard": return "Guard: left click a point or a unit. Right click or Esc cancels.";
                case "forceFire": return "Force fire: left click the ground or any unit. Right click or Esc cancels.";
                case "place": return "Place the " + TypeLabel(mode.typeIndex) + ": left click to build, hold Shift to build more. Right click or Esc cancels.";
                case "power": return PowerHint(mode);
                case "target": return mode.reinforce ? "Call reserves: left click an own Headquarters or Forward Post. Right click or Esc cancels." : "Fire: left click a target point. Right click or Esc cancels.";
                default: throw new SimException("match HUD: unknown mode " + mode.kind);
            }
        }

        /// command-bar.ts:145-150.
        private string TypeLabel(int typeIndex)
        {
            UnitTypeDef[] unitTypes = deps.unitTypes;
            if (typeIndex < 0 || typeIndex >= unitTypes.Length || unitTypes[typeIndex] == null || unitTypes[typeIndex].id == null)
            {
                throw new SimException("match HUD: no label for type index " + typeIndex);
            }
            string label;
            if (!HudModelModule.TYPE_LABELS.TryGetValue(unitTypes[typeIndex].id, out label))
            {
                throw new SimException("match HUD: no label for type index " + typeIndex);
            }
            return label;
        }

        // --- Actions -------------------------------------------------------------------------------

        /// The click of a button: top-bar.ts:50-60, end-screen.ts:22, command-bar.ts:61-71.
        private const double ZOOM_BUTTON = 24;

        private void Run(string action, int speed, string typeId)
        {
            switch (action)
            {
                case ACTION_ZOOM_IN: (deps.camera as MatchCamera)?.ZoomStep(-1); return;
                case ACTION_ZOOM_OUT: (deps.camera as MatchCamera)?.ZoomStep(1); return;
                case ACTION_SPEED: deps.setSpeed(speed); return;
                case ACTION_PAUSE: deps.setPaused(!deps.paused()); return;
                case ACTION_NEW_MATCH: deps.newMatch(); return;
                case ACTION_ATTACK_MOVE: RequireController().StartAttackMove(); return;
                case ACTION_STOP: RequireController().Stop(); return;
                case ACTION_HOLD: RequireController().Hold(); return;
                case ACTION_GUARD: RequireController().StartGuard(); return;
                case ACTION_PATROL: RequireController().StartPatrol(); return;
                case ACTION_FORCE_FIRE: RequireController().StartForceFire(); return;
                case ACTION_BUILD: RequireController().StartPlacing(TypeIndexOf(typeId)); return;
                case ACTION_TRAIN: RequireController().Train(TypeIndexOf(typeId)); return;
                case ACTION_FIRE: RequireController().StartTargeting(); return;
                default: throw new SimException("match HUD: command button with unknown action \"" + action + "\"");
            }
        }

        private Controller RequireController()
        {
            if (deps.controller == null) throw new SimException("match HUD: a command button needs a controller");
            return deps.controller;
        }

        /// command-bar.ts:73-78.
        private int TypeIndexOf(string typeId)
        {
            int index;
            if (typeId == null || !typeIndexById.TryGetValue(typeId, out index))
            {
                throw new SimException("match HUD: command button with unknown type " + (typeId == null ? "null" : "\"" + typeId + "\""));
            }
            return index;
        }

        /// minimap.ts:68-73 and :98-101: the world point under a pointer on the displayed minimap, clamped to the map.
        private GroundPoint MinimapPoint(double clientX, double clientY)
        {
            return MinimapModelModule.MinimapToWorld(minimapLayout, clientX - minimapX, clientY - minimapY);
        }

        private void LookAtMinimap(double clientX, double clientY)
        {
            GroundPoint point = MinimapPoint(clientX, clientY);
            deps.camera.LookAt(point.x, point.z);
        }

        private bool InGrid(double x, double y)
        {
            return x >= gridX && x < gridX + gridWidth && y >= gridY && y < gridY + gridHeight;
        }

        private int HitIndex(double x, double y)
        {
            // The last region appended is the topmost.
            for (int i = regionCount - 1; i >= 0; i--)
            {
                if (regions[i].Contains(x, y)) return i;
            }
            return -1;
        }

        // --- Motion --------------------------------------------------------------------------------

        /// Sets the offset and opacity that AddSkin, AddText and AddImage give what they add. Regions never move: the
        /// pointer always meets the resting layout.
        private void Motion(double dx, double dy, double alpha)
        {
            motionX = dx;
            motionY = dy;
            motionAlpha = Max(0, Min(1, alpha));
        }

        private void Still()
        {
            Motion(0, 0, 1);
        }

        /// 0 to 1 over `ms` from `fromMs`, eased out (cubic).
        private double Ease(double fromMs, double ms)
        {
            double t = Max(0, Min(1, (nowMs - fromMs) / ms));
            double u = 1 - t;
            return 1 - u * u * u;
        }

        /// `value` moved towards `target` for this frame, with the time constant `ms`.
        private double Approach(double value, double target, double ms)
        {
            return value + (target - value) * (1 - Math.Exp(-frameMs / ms));
        }

        /// The light of a key under the pointer, 0 to 1, eased towards `on`.
        private double HoverOf(string key, bool on)
        {
            double value;
            hoverLight.TryGetValue(key, out value);
            value = Approach(value, on ? 1 : 0, HOVER_MS);
            if (value < 0.004) value = 0;
            hoverLight[key] = value;
            return value;
        }

        // --- Layout --------------------------------------------------------------------------------

        /// The top edge of the bottom dock of floating panels.
        private static double DockTop()
        {
            return InputFrame.CLIENT_HEIGHT - EDGE - DOCK_HEIGHT;
        }

        /// The left edge of the selection panel, right of the minimap panel.
        private static double SelectionLeft()
        {
            return EDGE + MINIMAP_SIDE + 24 + DOCK_GAP;
        }

        /// A floating glass panel: a soft shadow, the frosted glass, a hairline edge and, with `brackets`, amber
        /// brackets at the two square corners. With a key, it takes the pointer.
        private void GlassPanel(double x, double y, double width, double height, string key, bool brackets)
        {
            AddSkin(x - 12, y - 6, width + 24, height + 26, DROP, HudSkin.Glow);
            AddSkin(x, y, width, height, GLASS, HudSkin.Glass);
            AddSkin(x, y, width, height, HAIR, HudSkin.Edge);
            if (brackets)
            {
                const double arm = 16, thick = 1.5;
                AddRect(x + width - arm, y, arm, thick, ACCENT);
                AddRect(x + width - thick, y, thick, arm, ACCENT);
                AddRect(x, y + height - thick, arm, thick, ACCENT);
                AddRect(x, y + height - arm, thick, arm, ACCENT);
            }
            if (key != null) AddRegion(key, null, x, y, width, height);
        }

        /// A small label: upper case, tracked, faint.
        private void Label(double x, double centre, double width, string text, HudAlign align)
        {
            AddText(x, centre - 8, width, 16, INK_FAINT, TrackedUpper(text), FONT_TINY, true, align, false);
        }

        /// The top: three glass strips. Left, the speeds as one segmented control with a sliding light, the pause key
        /// and the frame rate; middle, the clock; right, the credits (counting) and the units (per player in watch mode).
        private void LayOutTopBar(double clientWidth)
        {
            Still();
            // A soft shade from the top edge, so the strips read over bright ground.
            AddSkin(0, 0, clientWidth, 110, 0x00000040, HudSkin.ShadeUp);
            double intro = Ease(startMs, INTRO_MS);
            Motion(0, -14 * (1 - intro), intro);
            double y = TOP_Y, height = TOP_HEIGHT, mid = TOP_Y + TOP_HEIGHT / 2;

            double segments = 0;
            for (int i = 0; i < speeds.Length; i++) segments += SegmentWidth(speeds[i]);
            double leftWidth = 14 + 44 + segments + 10 + PAUSE_WIDTH + 14 + 54 + 10;
            GlassPanel(EDGE, y, leftWidth, height, KEY_PANEL_TOP, false);
            Label(EDGE + 14, mid, 44, "Speed", HudAlign.MiddleLeft);
            double sx = EDGE + 14 + 44;
            AddSkin(sx, mid - 12, segments, 24, 0x0000005A, HudSkin.Chip);
            int shownSpeed = deps.view.speed;
            double lightX = sx, lightWidth = SegmentWidth(speeds[0]), cx = sx;
            for (int i = 0; i < speeds.Length; i++)
            {
                double w = SegmentWidth(speeds[i]);
                if (speeds[i] == shownSpeed) { lightX = cx; lightWidth = w; }
                cx += w;
            }
            speedLightX = double.IsNaN(speedLightX) ? lightX : Approach(speedLightX, lightX, SLIDE_MS);
            speedLightWidth = double.IsNaN(speedLightWidth) ? lightWidth : Approach(speedLightWidth, lightWidth, SLIDE_MS);
            AddSkin(speedLightX + 2, mid - 10, speedLightWidth - 4, 20, Fade(ACCENT, 24), HudSkin.Chip);
            AddRect(speedLightX + 9, mid + 8, speedLightWidth - 18, 1.5, ACCENT);
            cx = sx;
            for (int i = 0; i < speeds.Length; i++)
            {
                double w = SegmentWidth(speeds[i]);
                bool chosen = speeds[i] == shownSpeed;
                double light = HoverOf(speedKeys[i], Hovered(cx, mid - 12, w, 24));
                AddText(cx, mid - 12, w, 24, chosen ? INK : Mix(INK_DIM, INK, light), speedTexts[i], FONT_BUTTON, true, HudAlign.MiddleCenter, false);
                HudRegion region = AddRegion(speedKeys[i], ACTION_SPEED, cx, mid - 12, w, 24);
                region.speed = speeds[i];
                cx += w;
            }
            double px = sx + segments + 10;
            bool paused = deps.paused();
            KeyButton(KEY_PAUSE, ACTION_PAUSE, px, mid - 12, PAUSE_WIDTH, 24, paused ? "RESUME" : "PAUSE", paused, FONT_LABEL);
            double fx = px + PAUSE_WIDTH + 14;
            Label(fx, mid, 24, "fps", HudAlign.MiddleLeft);
            Digits(fx + 24, mid - 11, 22, 7.5, INK_DIM, fpsText, FONT_VALUE, false, HudAlign.MiddleLeft);

            // Middle: the clock, and an amber tick under it.
            double clockX = clientWidth / 2 - CLOCK_WIDTH / 2;
            GlassPanel(clockX, y, CLOCK_WIDTH, height, KEY_PANEL_TOP, false);
            AddSkin(clockX + 20, mid - 8, 16, 16, INK_FAINT, HudSkin.Clock);
            Digits(clockX + CLOCK_WIDTH / 2 + 12, mid - 15, 30, 13, INK, clockText, FONT_CLOCK, false, HudAlign.MiddleCenter);
            AddRect(clientWidth / 2 - 18, y + height + 5, 36, 1.5, ACCENT);

            // Right: the resources.
            if (deps.viewer != null)
            {
                double width = 14 + 20 + 8 + CREDITS_VALUE + 16 + 18 + 8 + UNITS_VALUE_VIEWER + 12;
                double rx = clientWidth - EDGE - width;
                GlassPanel(rx, y, width, height, KEY_PANEL_TOP, false);
                double gx = rx + 14;
                AddSkin(gx, mid - 10, 20, 20, ACCENT, HudSkin.Credits);
                double vx = gx + 28;
                Digits(vx, mid - 14, 28, 11, ACCENT_TEXT, creditsShownText, FONT_STAT, false, HudAlign.MiddleLeft);
                LayOutDeltas(vx, y + height + 2);
                double divider = vx + CREDITS_VALUE + 8;
                AddRect(divider, mid - 11, 1, 22, HAIR);
                double ux = divider + 8;
                AddSkin(ux, mid - 9, 18, 18, INK_FAINT, HudSkin.Units);
                Digits(ux + 26, mid - 14, 26, 9, INK, unitsText[0], FONT_VALUE + 2, false, HudAlign.MiddleLeft);
                // The share of the unit cap in use.
                AddRect(ux + 26, mid + 11, UNITS_VALUE_VIEWER - 8, 2, TRACK);
                AddRect(ux + 26, mid + 11, (UNITS_VALUE_VIEWER - 8) * unitsShare, 2, unitsShare >= 0.9 ? RED : ACCENT);
                if (power != null && power.shown) LayOutPower(rx - 10 - POWER_WIDTH, y, height);
            }
            else
            {
                double perPlayer = 3 + 8 + PLAYER_NAME_WIDTH + PLAYER_GAP + 18 + 4 + CREDITS_VALUE + PLAYER_GAP + 18 + 4 + UNITS_VALUE_WATCH
                    + PLAYER_GAP + STRUCTURES_LABEL + STAT_GAP + STRUCTURES_VALUE;
                double width = 14 + playerCount * perPlayer + (playerCount - 1) * GROUP_GAP + 14;
                double x = clientWidth - EDGE - width;
                GlassPanel(x, y, width, height, KEY_PANEL_TOP, false);
                x += 14;
                for (int p = 0; p < playerCount; p++)
                {
                    if (p > 0)
                    {
                        AddRect(x + GROUP_GAP / 2, mid - 11, 1, 22, HAIR);
                        x += GROUP_GAP;
                    }
                    AddRect(x, mid - 9, 3, 18, playerColors[p]);
                    x += 3 + 8;
                    AddText(x, mid - 12, PLAYER_NAME_WIDTH, 24, INK, TrackedUpper(playerNames[p]), FONT_LABEL, true, HudAlign.MiddleLeft, false);
                    x += PLAYER_NAME_WIDTH + PLAYER_GAP;
                    AddSkin(x, mid - 9, 18, 18, ACCENT, HudSkin.Credits);
                    Digits(x + 22, mid - 12, 24, 8, ACCENT_TEXT, creditsText[p], FONT_VALUE, false, HudAlign.MiddleLeft);
                    x += 22 + CREDITS_VALUE + PLAYER_GAP;
                    AddSkin(x, mid - 9, 18, 18, INK_FAINT, HudSkin.Units);
                    Digits(x + 22, mid - 12, 24, 8, INK, unitsText[p], FONT_VALUE, false, HudAlign.MiddleLeft);
                    x += 22 + UNITS_VALUE_WATCH + PLAYER_GAP;
                    Label(x, mid, STRUCTURES_LABEL, "Base", HudAlign.MiddleLeft);
                    Digits(x + STRUCTURES_LABEL + STAT_GAP, mid - 12, 24, 8, INK, structuresText[p], FONT_VALUE, false, HudAlign.MiddleLeft);
                    x += STRUCTURES_LABEL + STAT_GAP + STRUCTURES_VALUE;
                }
            }
            Still();
        }

        /// The colour of a power level: mint when normal, amber when short, red in a blackout.
        public static uint PowerColor(string level)
        {
            return level == "normal" ? MINT : level == "short" ? ACCENT : RED;
        }

        /// The power bar left of the resources: "Power", supply / demand, a bar of supply against demand in the
        /// level's colour, and the USA grace timer. Hovered, a tooltip lists what the power level switches off.
        private void LayOutPower(double x, double y, double height)
        {
            double mid = y + height / 2;
            GlassPanel(x, y, POWER_WIDTH, height, KEY_PANEL_POWER, false);
            uint colour = PowerColor(power.level);
            Label(x + 14, mid, 44, "Power", HudAlign.MiddleLeft);
            double vx = x + 14 + 46;
            Digits(vx, mid - 14, 26, 9, colour, powerText, FONT_VALUE, false, HudAlign.MiddleLeft);
            double share = power.demand == 0 ? 1 : Min(1, power.supply / (double)power.demand);
            AddRect(vx, mid + 11, POWER_BAR, 2, TRACK);
            AddRect(vx, mid + 11, POWER_BAR * share, 2, colour);
            if (graceText.Length > 0)
            {
                AddText(vx + POWER_BAR + 6, mid - 12, POWER_WIDTH - (vx + POWER_BAR + 6 - x) - 8, 24, ACCENT_TEXT, graceText, FONT_LABEL, true, HudAlign.MiddleLeft, false);
            }
            bool hovered = Hovered(x, y, POWER_WIDTH, height);
            double light = HoverOf(TOOLTIP_KEY + KEY_PANEL_POWER, hovered);
            if (light > 0) PowerTooltip(x, y + height + 10, light);
        }

        /// Supply, demand, the production speed, the grace left, and what the power level switches off now (section 3.1).
        private void PowerTooltip(double x, double y, double light)
        {
            const double width = 300, pad = 16;
            int lines = 3 + (power.switchedOff.Length > 0 ? power.switchedOff.Length : 1) + (power.graceSeconds > 0 ? 1 : 0);
            double height = pad + 28 + lines * 20 + pad - 6;
            Motion(0, -8 * (1 - light), light);
            GlassPanel(x, y, width, height, null, true);
            double tx = x + pad, tw = width - 2 * pad, ty = y + pad - 4;
            AddText(tx, ty, tw, 30, PowerColor(power.level), "POWER " + power.level.ToUpperInvariant(), FONT_TOOLTIP_TITLE, true, HudAlign.MiddleLeft, false);
            ty += 30;
            AddRect(tx, ty, tw, 1, HAIR);
            ty += 4;
            AddText(tx, ty, tw, 20, INK_DIM, "Supply " + power.supply.ToString(CultureInfo.InvariantCulture) + ", demand " + power.demand.ToString(CultureInfo.InvariantCulture),
                FONT_HUD, false, HudAlign.MiddleLeft, false);
            ty += 20;
            AddText(tx, ty, tw, 20, INK_DIM, "Production speed " + power.speed.ToString(CultureInfo.InvariantCulture) + "%", FONT_HUD, false, HudAlign.MiddleLeft, false);
            ty += 20;
            if (power.graceSeconds > 0)
            {
                AddText(tx, ty, tw, 20, ACCENT_TEXT, "Grace: no penalty for " + power.graceSeconds.ToString(CultureInfo.InvariantCulture) + " s more", FONT_HUD, true,
                    HudAlign.MiddleLeft, false);
                ty += 20;
            }
            if (power.switchedOff.Length == 0)
            {
                AddText(tx, ty, tw, 20, INK_DIM, "Nothing is switched off", FONT_HUD, false, HudAlign.MiddleLeft, false);
            }
            else
            {
                AddText(tx, ty, tw, 20, REASON, "Switched off:", FONT_HUD, true, HudAlign.MiddleLeft, false);
                for (int i = 0; i < power.switchedOff.Length; i++)
                {
                    ty += 20;
                    AddText(tx + 12, ty, tw - 12, 20, REASON, power.switchedOff[i], FONT_HUD, false, HudAlign.MiddleLeft, false);
                }
            }
            Still();
        }

        /// The changes of the credits: each drops from under the credits and fades.
        private void LayOutDeltas(double x, double y)
        {
            for (int i = deltas.Count - 1; i >= 0; i--)
            {
                double age = (nowMs - deltas[i].startMs) / DELTA_MS;
                if (age >= 1)
                {
                    deltas.RemoveAt(i);
                    continue;
                }
                double fade = 1 - age * age;
                int slot = deltas.Count - 1 - i;
                AddText(x, y + 2 + 10 * age + slot * 15, CREDITS_VALUE + 30, 16, FadeBy(deltas[i].amount > 0 ? ACCENT_TEXT : INK_DIM, fade),
                    deltas[i].text, FONT_VALUE, true, HudAlign.MiddleLeft, false);
            }
        }

        private static double SegmentWidth(int speed)
        {
            return speed == ProtocolModule.SPEED_MAX ? MAX_BUTTON_WIDTH : SPEED_BUTTON_WIDTH;
        }

        /// The minimap in its glass panel at the bottom left: the desert-toned map under a faint grid, an amber scan
        /// line that sweeps down, the alert pings, accent brackets that turn red on an alert, and the camera's place.
        private void LayOutMinimap(double side)
        {
            double top = DockTop();
            double intro = Ease(startMs + 80, INTRO_MS);
            Motion(0, 26 * (1 - intro), intro);
            GlassPanel(EDGE, top, side + 24, DOCK_HEIGHT, KEY_PANEL_MINIMAP, false);
            minimapX = EDGE + 12;
            minimapY = top + DOCK_HEIGHT - 12 - side;
            Label(minimapX, top + 14, side / 2, "Tactical", HudAlign.MiddleLeft);
            // new: zoom out and in, right of the grid reference (the wheel, a trackpad and - / = do the same).
            double zoomX = minimapX + side - 2 * ZOOM_BUTTON;
            KeyButton(KEY_ZOOM_OUT, ACTION_ZOOM_OUT, zoomX, top + 4, ZOOM_BUTTON - 2, 20, "-", false, FONT_BUTTON);
            KeyButton(KEY_ZOOM_IN, ACTION_ZOOM_IN, zoomX + ZOOM_BUTTON, top + 4, ZOOM_BUTTON - 2, 20, "+", false, FONT_BUTTON);
            AddText(minimapX + side / 2 - 2 * ZOOM_BUTTON - 4, top + 6, side / 2, 16, INK_DIM, cameraText, FONT_TINY, true, HudAlign.MiddleRight, false);
            minimapLayout.size = side;
            AddRect(minimapX - 1, minimapY - 1, side + 2, side + 2, 0x000000B0);
            if (power != null && !power.minimap)
            {
                // Short of power (section 3.1): the minimap is off; it shows no map, no pings and takes no pointer.
                AddRect(minimapX, minimapY, side, side, 0x0A0B0CF0);
                AddText(minimapX, minimapY, side, side, RED, "MINIMAP OFFLINE\nLOW POWER", FONT_LABEL, true, HudAlign.MiddleCenter, true);
                Outline(minimapX, minimapY, side, side, HAIR);
                Brackets(minimapX - 4, minimapY - 4, side + 8, side + 8, RED, 12, 1.5);
                Still();
                return;
            }
            AddImage(minimapX, minimapY, side, side, MINIMAP_IMAGE, WHITE);
            for (int i = 1; i < 4; i++)
            {
                double g = side * i / 4;
                AddRect(minimapX + g, minimapY, 1, side, 0xFFFFFF10);
                AddRect(minimapX, minimapY + g, side, 1, 0xFFFFFF10);
            }
            double scan = minimapY + side * ((nowMs % SCAN_MS + SCAN_MS) % SCAN_MS) / SCAN_MS;
            double trail = Min(40, scan - minimapY);
            if (trail > 0) AddSkin(minimapX, scan - trail, side, trail, Fade(ACCENT, 16), HudSkin.Shade);
            AddRect(minimapX, scan, side, 1, Fade(ACCENT, 70));
            bool alert = LayOutPings();
            Outline(minimapX, minimapY, side, side, HAIR);
            Brackets(minimapX - 4, minimapY - 4, side + 8, side + 8, alert ? RED : ACCENT, 12, 1.5);
            AddRegion(KEY_MINIMAP, ACTION_MINIMAP, minimapX, minimapY, side, side);
            Still();
        }

        /// Two red rings that grow and fade at each ping, and a glowing dot. True while a ping is younger than half its life.
        private bool LayOutPings()
        {
            bool fresh = false;
            for (int i = 0; i < pings.Count; i++)
            {
                Ping ping = pings[i];
                double age = (nowMs - ping.startMs) / PING_MS;
                if (age < 0 || age >= 1) continue;
                if (age < 0.5) fresh = true;
                for (int ring = 0; ring < 2; ring++)
                {
                    double t = (age * 2 + ring * 0.5) % 1;
                    double r = 4 + 20 * t;
                    AddSkin(minimapX + ping.x - r, minimapY + ping.y - r, 2 * r, 2 * r, FadeBy(RED, (1 - t) * (1 - age)), HudSkin.Ring);
                }
                AddSkin(minimapX + ping.x - 6, minimapY + ping.y - 6, 12, 12, FadeBy(RED, 1 - age), HudSkin.Light);
            }
            return fresh;
        }

        /// Corner brackets just inside a box: an L of two thin bars at each corner.
        private void Brackets(double x, double y, double width, double height, uint color, double arm, double thick)
        {
            AddRect(x, y, arm, thick, color);
            AddRect(x, y, thick, arm, color);
            AddRect(x + width - arm, y, arm, thick, color);
            AddRect(x + width - thick, y, thick, arm, color);
            AddRect(x, y + height - thick, arm, thick, color);
            AddRect(x, y + height - arm, thick, arm, color);
            AddRect(x + width - arm, y + height - thick, arm, thick, color);
            AddRect(x + width - thick, y + height - arm, thick, arm, color);
        }

        /// A one-unit line around a box, inside it.
        private void Outline(double x, double y, double width, double height, uint color)
        {
            AddRect(x, y, width, 1, color);
            AddRect(x, y + height - 1, width, 1, color);
            AddRect(x, y + 1, 1, height - 2, color);
            AddRect(x + width - 1, y + 1, 1, height - 2, color);
        }

        /// The notices: small glass strips above the selection panel, the newest at the bottom. They do not take the pointer.
        private void LayOutMessages(double clientWidth)
        {
            Still();
            double x = SelectionLeft();
            for (int i = 0; i < messages.count; i++)
            {
                double y = DockTop() - 14 - (messages.count - i) * (FEED_HEIGHT + 6);
                GlassPanel(x, y, FEED_WIDTH, FEED_HEIGHT, null, false);
                AddRect(x + 1, y + 7, 2, FEED_HEIGHT - 14, RED);
                AddText(x + 14, y, FEED_WIDTH - 24, FEED_HEIGHT, INK, messages.TextAt(i), FONT_VALUE, true, HudAlign.MiddleLeft, false);
            }
        }

        /// new: shows `text` once, centred under the top bar, from the next Build for HINT_MS. Null hides it.
        public void ShowHint(string text)
        {
            hintText = text;
            hintStartMs = double.NaN;
        }

        /// Whether the hint shows in the last Build.
        public bool hintShown
        {
            get { return hintText != null; }
        }

        private void LayOutHint(double clientWidth)
        {
            if (hintText == null) return;
            if (double.IsNaN(hintStartMs)) hintStartMs = nowMs;
            double age = nowMs - hintStartMs;
            if (age >= HINT_MS)
            {
                hintText = null;
                return;
            }
            double alpha = Min(1, Min(age / HINT_FADE_MS, (HINT_MS - age) / HINT_FADE_MS));
            const double width = 560, height = 40;
            double x = (clientWidth - width) / 2, y = 120;
            Motion(0, 8 * (1 - alpha), alpha);
            GlassPanel(x, y, width, height, null, true);
            AddText(x, y, width, height, INK, hintText, FONT_VALUE, true, HudAlign.MiddleCenter, false);
            Still();
        }

        /// The selection panel right of the minimap and the command card at the bottom right, with the mode hint and
        /// the tooltip of the button under the pointer above them.
        private void LayOutCommandBar(double clientWidth)
        {
            double top = DockTop();
            int entryCount = shownEntries.Count;
            int columns = (int)CARD_COLUMNS;
            int gridRows = (entryCount + columns - 1) / columns;
            double cardWidth = 2 * CARD_PAD + CARD_COLUMNS * CARD_CELL + (CARD_COLUMNS - 1) * CARD_GAP;
            double cardX = clientWidth - EDGE - cardWidth;

            double sx = SelectionLeft();
            double sw = Max(0, Min(SELECTION_PANEL_WIDTH, cardX - DOCK_GAP - sx));
            double intro = Ease(startMs + 160, INTRO_MS);
            Motion(0, 26 * (1 - intro), intro);
            GlassPanel(sx, top, sw, DOCK_HEIGHT, KEY_PANEL_SELECTION, true);
            LayOutSelection(sx, top, sw, DOCK_HEIGHT);

            intro = Ease(startMs + 240, INTRO_MS);
            Motion(0, 26 * (1 - intro), intro);
            commandRegionStart = regionCount;
            GlassPanel(cardX, top, cardWidth, DOCK_HEIGHT, KEY_PANEL_COMMAND, true);
            gridX = cardX + CARD_PAD;
            gridY = top + CARD_PAD;
            gridWidth = CARD_COLUMNS * CARD_CELL + (CARD_COLUMNS - 1) * CARD_GAP;
            gridHeight = gridRows == 0 ? 0 : gridRows * CARD_CELL + (gridRows - 1) * CARD_GAP;
            int slotCount = (int)(CARD_COLUMNS * CARD_ROWS);
            for (int i = entryCount; i < slotCount; i++)
            {
                AddSkin(gridX + (i % columns) * (CARD_CELL + CARD_GAP), gridY + (i / columns) * (CARD_CELL + CARD_GAP), CARD_CELL, CARD_CELL, SOCKET, HudSkin.Facet);
            }
            int hovered = -1;
            for (int i = 0; i < entryCount; i++)
            {
                double bx = gridX + (i % columns) * (CARD_CELL + CARD_GAP);
                double by = gridY + (i / columns) * (CARD_CELL + CARD_GAP);
                if (CommandButton(shownEntries[i], bx, by)) hovered = i;
            }
            commandRegionEnd = regionCount;
            Still();

            if (hint.Length > 0)
            {
                // The mode hint: a glass banner in the middle, above the dock. It does not take the pointer.
                double bw = Min(760, clientWidth - 2 * EDGE - 40);
                double bx = clientWidth / 2 - bw / 2, by = top - 54;
                GlassPanel(bx, by, bw, 38, null, false);
                AddRect(clientWidth / 2 - 30, by + 36, 60, 1.5, ACCENT);
                AddText(bx + 16, by, bw - 32, 38, INK, hint, FONT_VALUE, true, HudAlign.MiddleCenter, false);
            }
            if (hovered >= 0) Tooltip(shownEntries[hovered], clientWidth - EDGE, top - 12, HoverOf(TOOLTIP_KEY + shownEntries[hovered].key, true));
        }

        /// What the selection panel shows: the live camera feed of the type, then the name, the armour and the rank,
        /// the role, the lines with their bars, and at the bottom the production queue of a structure or the numbers of
        /// the type. Several units: tabs per type and a grid of the units. When the selection changes, the feed flashes
        /// and the text slides in.
        private void LayOutSelection(double x, double y, double width, double height)
        {
            double side = height - 28;
            double px = x + 14, py = y + 14;
            int typeIndex = panel.typeIndex >= 0 && panel.typeIndex < deps.unitTypes.Length ? panel.typeIndex : -1;
            double change = Ease(selectionChangeMs, SELECTION_MS);
            double baseX = motionX, baseY = motionY, baseAlpha = motionAlpha;
            if (typeIndex < 0)
            {
                Motion(baseX + 16 * (1 - change), baseY, baseAlpha * change);
                Armies(px, py, x + width - 14 - px, side);
                Motion(baseX, baseY, baseAlpha);
                return;
            }
            Feed(px, py, side, typeIndex, change);
            Motion(baseX + 16 * (1 - change), baseY, baseAlpha * change);
            double ix = px + side + 18;
            double right = x + width - 16;
            double iw = Max(0, right - ix);
            UnitTypeDef type = deps.unitTypes[typeIndex];
            AddText(ix, py - 4, Max(0, iw - 64), 36, INK, panel.title.ToUpperInvariant(), FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
            if (selectedTypes.Count > 1)
            {
                SelectionGrid(ix, py + 40, iw, side - 40, panel.lines);
                Motion(baseX, baseY, baseAlpha);
                return;
            }
            RankMarks(right - 52, py + 8, LevelOfPanel(panel));
            string armour = type.armorClass >= 0 && type.armorClass < ARMOR_NAMES.Length ? ARMOR_NAMES[type.armorClass] : "-";
            double chip = 22 + 6.5 * armour.Length;
            AddSkin(ix, py + 36, chip, 18, 0xFFFFFF16, HudSkin.Chip);
            AddText(ix, py + 36, chip, 18, INK_DIM, TrackedUpper(armour), FONT_TINY, true, HudAlign.MiddleCenter, false);
            AddText(ix + chip + 10, py + 36, Max(0, iw - chip - 10), 18, INK_DIM, RoleOf(type.id), FONT_HUD, false, HudAlign.MiddleLeft, false);

            double ly = py + 70;
            if (weakLines[typeIndex] == null)
            {
                string weak = WeakAgainst(type, Rts.Data.MatchDataModule.MATCH_ARMOR_TABLE);
                weakLines[typeIndex] = weak.Length == 0 ? "" : TrackedUpper("Weak against " + weak);
            }
            if (weakLines[typeIndex].Length > 0)
            {
                AddText(ix, py + 58, iw, 16, RED, weakLines[typeIndex], FONT_TINY, true, HudAlign.MiddleLeft, false);
                ly += 18;
            }
            List<PanelLine> lines = panel.lines;
            for (int i = 0; i < lines.Count; i++)
            {
                PanelLine line = lines[i];
                if (line.key.StartsWith("queue", StringComparison.Ordinal)) continue; // the queue strip shows them
                if (line.key == "level") continue; // the chevrons show it
                if (ly > py + side - 82) break; // the bottom row needs the room
                AddText(ix, ly, iw, 16, INK_FAINT, TrackedUpper(line.label), FONT_TINY, true, HudAlign.MiddleLeft, false);
                Value(right, ly - 3, 20, 7.5, INK, line.value, FONT_VALUE, HudAlign.MiddleRight);
                if (line.bar != null)
                {
                    double fill = line.bar.Value;
                    if (!(fill >= 0 && fill <= 1)) throw new SimException("match HUD: the bar of line " + line.key + " must be 0 to 1, got " + fill);
                    AddSkin(ix, ly + 20, iw, PANEL_BAR_HEIGHT, TRACK, HudSkin.Bar);
                    AddSkin(ix, ly + 20, iw * fill, PANEL_BAR_HEIGHT, BarColor(line, fill), HudSkin.Bar);
                }
                ly += 34;
            }
            double bottom = py + side - 46;
            if (queue != null) QueueStrip(ix, bottom, iw);
            else Stats(ix, bottom, iw, type);
            Motion(baseX, baseY, baseAlpha);
        }

        /// The live picture of the type as a camera feed: the turning model, a blinking LIVE mark, the camera number,
        /// the time code, thin brackets. A change of selection flashes it and wipes a line down it.
        private void Feed(double x, double y, double side, int typeIndex, double change)
        {
            if (typeIndex >= 0)
            {
                AddImage(x, y, side, side, LIVE_PREFIX + deps.unitTypes[typeIndex].id, WHITE);
            }
            else
            {
                AddRect(x, y, side, side, 0x0D0E10FF);
                AddSkin(x + side * 0.32, y + side * 0.34, side * 0.36, side * 0.26, 0xFFFFFF14, HudSkin.Chevron);
                AddText(x, y + side * 0.62, side, 18, INK_FAINT, TrackedUpper("No signal"), FONT_TINY, true, HudAlign.MiddleCenter, false);
            }
            if (change < 1)
            {
                AddRect(x, y, side, side, FadeBy(0xF1ECE2FF, 0.3 * (1 - change)));
                AddRect(x, y + (side - 2) * change, side, 2, FadeBy(ACCENT, 1 - change));
            }
            bool on = (nowMs % BLINK_MS + BLINK_MS) % BLINK_MS < BLINK_MS * 0.65;
            AddSkin(x + 10, y + 11, 7, 7, typeIndex >= 0 && on ? RED : 0xFFFFFF30, HudSkin.Chip);
            AddText(x + 22, y + 6, 40, 16, typeIndex >= 0 ? INK : INK_FAINT, TrackedUpper("Live"), FONT_TINY, true, HudAlign.MiddleLeft, false);
            if (typeIndex >= 0)
            {
                AddText(x + side - 70, y + 6, 60, 16, INK_FAINT, CameraName(typeIndex), FONT_TINY, true, HudAlign.MiddleRight, false);
                AddText(x + 10, y + side - 22, side - 20, 16, INK_DIM, timecodeText, FONT_TINY, true, HudAlign.MiddleLeft, false);
            }
            Brackets(x + 5, y + 5, side - 10, side - 10, 0xF1ECE266, 10, 1);
            Outline(x, y, side, side, HAIR);
        }

        /// "CAM 01" for type index 0, made once per type.
        private string CameraName(int typeIndex)
        {
            if (cameraNames[typeIndex] == null) cameraNames[typeIndex] = TrackedUpper("Cam " + (typeIndex + 1).ToString("00", CultureInfo.InvariantCulture));
            return cameraNames[typeIndex];
        }

        /// Three rank chevrons. The simulation has no veterancy yet, so all three are off.
        /// Three chevrons, the first `level` of them lit (veterancy, milestone-1 section 3.4); a lit level also names
        /// itself to their left (Seasoned, Proven, Ace).
        private void RankMarks(double x, double y, int level)
        {
            for (int i = 0; i < 3; i++) AddSkin(x + i * 17, y, 15, 12, i < level ? ACCENT : RANK_OFF, HudSkin.Chevron);
            if (level > 0) AddText(x - 104, y - 2, 98, 16, ACCENT_TEXT, TrackedUpper(HudModelModule.LEVEL_NAMES[level]), FONT_TINY, true, HudAlign.MiddleRight, false);
        }

        /// The veterancy level that the panel's "level" line names; 0 without one.
        private static int LevelOfPanel(PanelContent panel)
        {
            foreach (PanelLine line in panel.lines)
            {
                if (line.key == "level") return Js.Max(0, Array.IndexOf(HudModelModule.LEVEL_NAMES, line.value));
            }
            return 0;
        }

        /// The numbers of a type in one row of cells split by hairlines: damage, range and speed for an armed unit;
        /// sight for the others; always the armour.
        private void Stats(double x, double y, double width, UnitTypeDef type)
        {
            int n = 0;
            if (type.weapon != null)
            {
                statLabels[n] = "Damage"; statValues[n++] = type.weapon.damage.ToString(CultureInfo.InvariantCulture);
                statLabels[n] = "Range"; statValues[n++] = Tiles(type.weapon.range);
            }
            else
            {
                statLabels[n] = "Sight"; statValues[n++] = Tiles(type.sight);
            }
            if (type.speed > 0) { statLabels[n] = "Speed"; statValues[n++] = Tiles(type.speed * (double)ConstantsModule.TICKS_PER_SECOND); }
            statLabels[n] = "Armor";
            statValues[n++] = type.armorClass >= 0 && type.armorClass < ARMOR_NAMES.Length ? ARMOR_NAMES[type.armorClass] : "-";
            AddRect(x, y - 8, width, 1, HAIR);
            double cell = width / n;
            for (int i = 0; i < n; i++)
            {
                double cx = x + i * cell + (i > 0 ? 14 : 0);
                if (i > 0) AddRect(x + i * cell, y + 2, 1, 38, HAIR);
                AddText(cx, y, cell - 14, 16, INK_FAINT, TrackedUpper(statLabels[i]), FONT_TINY, true, HudAlign.MiddleLeft, false);
                AddText(cx, y + 15, cell - 14, 28, INK, statValues[i], FONT_STAT, false, HudAlign.MiddleLeft, false);
            }
        }

        /// Fixed point (1024 per tile) to tiles with at most one decimal.
        private static string Tiles(double fixedPoint)
        {
            return (Round(fixedPoint / 1024.0 * 10) / 10).ToString("0.#", CultureInfo.InvariantCulture);
        }

        /// The production queue of the selected structure: a cell per place, the first with a clock wipe, an amber line
        /// and its percent in large figures.
        private void QueueStrip(double x, double y, double width)
        {
            AddRect(x, y - 8, width, 1, HAIR);
            Label(x, y + 6, 120, "Production", HudAlign.MiddleLeft);
            const double cell = 34;
            double cy = y + 14;
            double progress = Max(0, Min(1, queue.progress));
            for (int i = 0; i < ConstantsModule.QUEUE_LIMIT; i++)
            {
                double qx = x + 112 + i * (cell + 6);
                if (i < queue.entries.Count)
                {
                    AddSkin(qx, cy - 12, cell, cell, i == 0 ? FACE_HOVER : FACE, HudSkin.Facet);
                    int entry = queue.entries[i].typeIndex;
                    // A research entry (types + u) has no model to picture: its name instead (slice 6).
                    if (entry >= deps.unitTypes.Length) AddText(qx + 2, cy - 10, cell - 4, cell - 4, INK, queue.entries[i].label.ToUpperInvariant(), FONT_TINY, true, HudAlign.MiddleCenter, true);
                    else AddImage(qx + 1, cy - 11, cell - 2, cell - 2, ICON_PREFIX + deps.unitTypes[entry].id, WHITE);
                    if (i == 0)
                    {
                        AddSweep(qx + 1, cy - 11, cell - 2, cell - 2, 1 - progress);
                        AddRect(qx, cy + cell - 10, cell * progress, 2, ACCENT);
                    }
                    AddSkin(qx, cy - 12, cell, cell, i == 0 ? Fade(ACCENT, 90) : HAIR, HudSkin.Edge);
                    if (deps.controller != null) AddRegion("unqueue:" + i, ACTION_UNQUEUE, qx, cy - 12, cell, cell).group = i;
                }
                else
                {
                    AddSkin(qx, cy - 12, cell, cell, SOCKET, HudSkin.Facet);
                    AddText(qx, cy - 12, cell, cell, INK_FAINT, CHARACTERS['1' + i], FONT_TINY, true, HudAlign.MiddleCenter, false);
                }
            }
            if (queue.entries.Count > 0)
            {
                double tx = x + 112 + ConstantsModule.QUEUE_LIMIT * (cell + 6) + 6;
                if (queue.waiting) AddText(tx, cy - 14, Max(0, x + width - tx), 36, REASON, TrackedUpper("Wait"), FONT_VALUE, true, HudAlign.MiddleRight, false);
                else Digits(x + width, cy - 14, 36, 11, ACCENT_TEXT, IntegerText(Floor(progress * 100)) + "%", FONT_STAT, false, HudAlign.MiddleRight);
            }
        }

        /// Watch mode: the selection panel shows one column per player (name, credits, units, structures).
        /// Nothing selected: the armies 1 to 9 (the control groups), three by three. A click selects that army, like
        /// its digit key; Ctrl and a digit stores the selection as that army.
        private void Armies(double x, double y, double width, double height)
        {
            Label(x + 2, y + 6, 200, "Armies", HudAlign.MiddleLeft);
            const double gap = 6, head = 20;
            double cw = (width - 2 * gap) / 3, ch = (height - head - 2 * gap) / 3;
            for (int g = 0; g < ARMY_COUNT; g++)
            {
                double cx = x + (g % 3) * (cw + gap), cy = y + head + (g / 3) * (ch + gap);
                bool filled = armyKeys[g] != 0;
                bool hover = filled && Hovered(cx, cy, cw, ch);
                double light = HoverOf(KEY_ARMIES[g], hover);
                AddSkin(cx, cy, cw, ch, filled ? Mix(FACE, FACE_HOVER, light) : FACE_OFF, HudSkin.Chip);
                if (filled)
                {
                    // The mean health of the army, a thin bar along the bottom in its health colour.
                    AddRect(cx + 8, cy + ch - 3, cw - 16, 2, 0xFFFFFF14);
                    AddRect(cx + 8, cy + ch - 3, (cw - 16) * armyHealth[g], 2, HealthColor(armyHealth[g]));
                }
                AddText(cx + 6, cy, 22, ch, filled ? ACCENT_TEXT : INK_FAINT, CHARACTERS['1' + g], FONT_STAT, true, HudAlign.MiddleCenter, false);
                if (armyText[g] == null) continue;
                if (!filled)
                {
                    AddText(cx + 40, cy, cw - 48, ch, INK_FAINT, ASSIGN_HINTS[g], FONT_LABEL, false, HudAlign.MiddleLeft, false);
                    continue;
                }
                double icon = ch - 12;
                AddSkin(cx + 32, cy + 5, icon, icon, 0x00000060, HudSkin.Chip);
                if (armyIcon[g] != null) AddImage(cx + 32, cy + 5, icon, icon, armyIcon[g], Mix(0xD4D4D4FF, WHITE, light));
                double tx = cx + 38 + icon;
                AddText(tx, cy + ch / 2 - 18, cx + cw - 6 - tx, 18, INK, armyText[g], FONT_HUD, true, HudAlign.MiddleLeft, false);
                AddText(tx, cy + ch / 2, cx + cw - 6 - tx, 16, INK_DIM, armyCountText[g], FONT_LABEL, false, HudAlign.MiddleLeft, false);
                AddRegion(KEY_ARMIES[g], ACTION_RECALL_GROUP, cx, cy, cw, ch).group = g + 1;
            }
        }

        /// Over each unit of an army, a small chip with the army's digit, drawn under the panels. From the latest
        /// snapshot, so a moving unit's chip trails it by up to a tick.
        private void ArmyBadges(double screenWidth)
        {
            Snapshot snapshot = LatestSnapshot();
            for (int g = 0; g < ARMY_COUNT; g++)
            {
                EntityRef[] refs = deps.controller.GroupOf(g + 1);
                for (int i = 0; i < refs.Length; i++)
                {
                    int row = deps.view.RowOf(refs[i]);
                    if (row < 0) continue;
                    double wx = ConvertModule.ToWorld(snapshot.x[row]), wz = ConvertModule.ToWorld(snapshot.y[row]);
                    bool structure = deps.unitTypes[snapshot.typeIndex[row]].structure != null;
                    ScreenPoint p = deps.projector.Project(wx, deps.projector.HeightAt(wx, wz) + (structure ? 4.0 : 2.4), wz);
                    if (p == null || p.x < -20 || p.x > screenWidth + 20 || p.y < -20 || p.y > InputFrame.CLIENT_HEIGHT + 20) continue;
                    AddSkin(p.x - 7, p.y - 7, 14, 14, 0x0E0F10C8, HudSkin.Chip);
                    AddText(p.x - 7, p.y - 7, 14, 14, ACCENT_TEXT, CHARACTERS['1' + g], FONT_TINY + 1, true, HudAlign.MiddleCenter, false);
                }
            }
        }

        /// Several units selected: one chip per type (the group lines, "3 x Rifleman"), then one small picture per unit
        /// on a dark cell, underlined in the colour of its health. Past the last row, a "+N" cell.
        private void SelectionGrid(double x, double y, double width, double height, List<PanelLine> groupLines)
        {
            double tabX = x;
            for (int i = 0; i < groupLines.Count; i++)
            {
                double tabWidth = 22 + 7 * groupLines[i].label.Length;
                if (tabX + tabWidth > x + width) break;
                AddSkin(tabX, y, tabWidth, 22, i == 0 ? Fade(ACCENT, 22) : 0xFFFFFF12, HudSkin.Chip);
                AddText(tabX, y, tabWidth, 22, i == 0 ? ACCENT_TEXT : INK_DIM, groupLines[i].label, FONT_HUD, true, HudAlign.MiddleCenter, false);
                tabX += tabWidth + 6;
            }
            double gridTop = y + 32;
            int columns = (int)Max(1, Floor((width + UNIT_CELL_GAP) / (UNIT_CELL + UNIT_CELL_GAP)));
            int rows = (int)Max(1, Floor((height - 32 + UNIT_CELL_GAP) / (UNIT_CELL + UNIT_CELL_GAP)));
            int room = columns * rows;
            int count = selectedTypes.Count;
            int shown = count <= room ? count : room - 1;
            for (int i = 0; i < shown; i++)
            {
                double cx = x + (i % columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double cy = gridTop + (i / columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double health = selectedHealth[i];
                uint healthColor = HealthColor(health);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, FACE, HudSkin.Facet);
                AddImage(cx + 1, cy + 1, UNIT_CELL - 2, UNIT_CELL - 2, ICON_PREFIX + deps.unitTypes[selectedTypes[i]].id, WHITE);
                AddRect(cx + 5, cy + UNIT_CELL - 6, UNIT_CELL - 10, 2, TRACK);
                AddRect(cx + 5, cy + UNIT_CELL - 6, (UNIT_CELL - 10) * health, 2, healthColor);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, Hovered(cx, cy, UNIT_CELL, UNIT_CELL) ? ACCENT : HAIR, HudSkin.Edge);
                UnitCellRegion(i, cx, cy);
            }
            if (shown < count)
            {
                double cx = x + (shown % columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double cy = gridTop + (shown / columns) * (UNIT_CELL + UNIT_CELL_GAP);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, SOCKET, HudSkin.Facet);
                AddText(cx, cy, UNIT_CELL, UNIT_CELL, INK, "+" + (count - shown).ToString(CultureInfo.InvariantCulture), FONT_STAT, false, HudAlign.MiddleCenter, false);
            }
        }

        /// Mint above 60 %, amber above 30 %, red below: the colours of the bars in the world too (OverlayStyle).
        private static uint HealthColor(double share)
        {
            return share > 0.6 ? MINT : share > 0.3 ? ACCENT : RED;
        }

        private static uint BarColor(PanelLine line, double fill)
        {
            switch (line.barKind)
            {
                case "health": return HealthColor(fill);
                case "progress": return ACCENT;
                default: throw new SimException("match HUD: unknown bar kind " + (line.barKind ?? "null") + " of line " + line.key);
            }
        }

        /// One button of the command card: a dark cell with the model's picture, the cost in amber, the hotkey, and
        /// its states. Under the pointer the cell lights, the picture rises and the edge turns amber, all eased; pressed,
        /// it sinks; active, it keeps an amber edge and glow; disabled, the picture dims and the reason shows; a unit in
        /// production gets a clock wipe, an amber line and its count in the queue. Returns true when the pointer is on it.
        private bool CommandButton(GridEntry entry, double bx, double by)
        {
            double c = CARD_CELL;
            bool hover = Hovered(bx, by, c, c);
            double light = HoverOf(entry.key, hover && entry.enabled);
            bool down = hover && pressedKey == entry.key && entry.enabled;
            double inset = down ? 2 : 0;
            double x = bx + inset, y = by + inset, s = c - 2 * inset;
            if (entry.active || light > 0) AddSkin(x - 10, y - 10, s + 20, s + 20, FadeBy(ACCENT, entry.active ? 0.5 : 0.3 * light), HudSkin.Light);
            AddSkin(x, y, s, s, !entry.enabled && !entry.active ? FACE_OFF : Mix(FACE, FACE_HOVER, entry.active ? 1 : light), HudSkin.Facet);
            if (entry.typeId != null)
            {
                double lift = 2 * light;
                // A research button (slice 6) names an upgrade, which has no model to picture: its name instead.
                if (IsUpgradeId(entry.typeId)) AddText(x + 4, y + 4 - lift, s - 8, s - 30, entry.enabled ? Mix(INK_DIM, INK, light) : INK_FAINT, entry.label.ToUpperInvariant(), FONT_TINY, true, HudAlign.MiddleCenter, true);
                else AddImage(x + 1, y + 1 - lift, s - 2, s - 2, ICON_PREFIX + entry.typeId, entry.enabled ? Mix(0xD4D4D4FF, WHITE, light) : 0x60636AA0);
                int queued = QueuedCount(entry);
                if (queued > 0 && EntryId(queue.entries[0].typeIndex) == entry.typeId)
                {
                    double progress = Max(0, Min(1, queue.progress));
                    AddSweep(x + 1, y + 1, s - 2, s - 2, 1 - progress);
                    AddRect(x + 4, y + s - 4, (s - 8) * progress, 2, ACCENT);
                }
                AddSkin(x, y + s - 22, s, 22, 0x000000B8, HudSkin.Shade);
                if (entry.detail != null)
                {
                    // Short of credits: the cost turns red. Any other reason (a missing building, a full queue, the
                    // unit cap) shows as a lock; the words are in the tooltip.
                    bool poor = !entry.enabled && entry.reason == HudTextModule.REASON_CREDITS;
                    uint costColour = entry.enabled ? ACCENT_TEXT : poor ? SHORT : INK_FAINT;
                    AddSkin(x + 5, y + s - 15, 10, 10, entry.enabled ? ACCENT : poor ? SHORT : INK_FAINT, HudSkin.Credits);
                    Digits(x + 17, y + s - 18, 16, 5.5, costColour, CostOf(entry.detail), FONT_TINY + 1, true, HudAlign.MiddleLeft);
                }
                if (!entry.enabled && !entry.active && entry.reason != null && entry.reason != HudTextModule.REASON_CREDITS) Lock(x + s / 2, y + s / 2 - 8);
                if (queued > 0)
                {
                    AddSkin(x + 4, y + 4, 18, 16, ACCENT, HudSkin.Chip);
                    AddText(x + 4, y + 4, 18, 16, 0x15120CFF, CHARACTERS['0' + Js.Min(9, queued)], FONT_LABEL, true, HudAlign.MiddleCenter, false);
                }
            }
            else
            {
                AddText(x + 4, y + 4, s - 8, s - 8, entry.enabled ? Mix(INK_DIM, INK, light) : INK_FAINT, entry.label.ToUpperInvariant(), FONT_LABEL, true, HudAlign.MiddleCenter, true);
            }
            if (entry.hotkey != null)
            {
                AddSkin(x + s - 18, y + 4, 14, 14, 0x00000070, HudSkin.Chip);
                AddText(x + s - 18, y + 4, 14, 14, entry.enabled ? Mix(INK_DIM, ACCENT_TEXT, light) : INK_FAINT, entry.hotkey, FONT_TINY, true, HudAlign.MiddleCenter, false);
            }
            AddSkin(x, y, s, s, entry.active ? ACCENT : Mix(HAIR, Fade(ACCENT, 85), light), HudSkin.Edge);
            HudRegion region = AddRegion(entry.key, entry.action, bx, by, c, c);
            region.enabled = entry.enabled;
            region.typeId = entry.typeId;
            return hover;
        }

        /// A small padlock centred on (cx, cy): a disabled product button whose reason is not the credits.
        private void Lock(double cx, double cy)
        {
            AddSkin(cx - 13, cy - 13, 26, 26, 0x000000A0, HudSkin.Chip);
            AddSkin(cx - 5, cy - 8, 10, 9, INK_DIM, HudSkin.Edge);
            AddRect(cx - 7, cy - 2, 14, 10, INK_DIM);
            AddRect(cx - 1, cy + 1, 2, 4, 0x15120CFF);
        }

        /// How many of this train button's type wait in the selected structure's queue; 0 for other buttons.
        private int QueuedCount(GridEntry entry)
        {
            if (queue == null || entry.action != ACTION_TRAIN) return 0;
            int count = 0;
            for (int i = 0; i < queue.entries.Count; i++)
            {
                if (EntryId(queue.entries[i].typeIndex) == entry.typeId) count++;
            }
            return count;
        }

        /// The slot of the last entry of this type in the selected structure's queue, or -1.
        private int LastQueuedSlot(string typeId)
        {
            if (queue == null || typeId == null) return -1;
            for (int i = queue.entries.Count - 1; i >= 0; i--)
            {
                if (EntryId(queue.entries[i].typeIndex) == typeId) return i;
            }
            return -1;
        }

        private static bool IsUpgradeId(string id)
        {
            foreach (UpgradeDef upgrade in MatchDataModule.MATCH_DATA.upgrades) if (upgrade.id == id) return true;
            return false;
        }

        /// The id of a queue entry: a unit type's, or for types + u the id of upgrade u (section 3.3).
        private string EntryId(int entry)
        {
            int types = deps.unitTypes.Length;
            return entry < types ? deps.unitTypes[entry].id : MatchDataModule.MATCH_DATA.upgrades[entry - types].id;
        }

        /// The tooltip of a command button, a glass card above the command card with its right edge at `right` and its
        /// bottom at `bottom`: the name and the hotkey, the cost and the time, the role, the reason when it is disabled.
        /// It eases in with `light`. It does not take the pointer.
        private void Tooltip(GridEntry entry, double right, double bottom, double light)
        {
            const double width = 300, pad = 16;
            string role = entry.typeId != null ? RoleOf(entry.typeId) : entry.title;
            bool reason = !entry.enabled && !string.IsNullOrEmpty(entry.reason);
            double height = pad + 28 + (entry.detail != null ? 26 : 0) + 40 + (reason ? 20 : 0) + pad - 6;
            double x = right - width, y = bottom - height;
            Motion(0, 8 * (1 - light), light);
            GlassPanel(x, y, width, height, null, true);
            double tx = x + pad, tw = width - 2 * pad, ty = y + pad - 4;
            AddText(tx, ty, tw - 30, 30, INK, entry.label.ToUpperInvariant(), FONT_TOOLTIP_TITLE, true, HudAlign.MiddleLeft, false);
            if (entry.hotkey != null)
            {
                AddSkin(x + width - pad - 22, ty + 4, 22, 22, 0x0000007A, HudSkin.Chip);
                AddSkin(x + width - pad - 22, ty + 4, 22, 22, Fade(ACCENT, 70), HudSkin.Edge);
                AddText(x + width - pad - 22, ty + 4, 22, 22, ACCENT_TEXT, entry.hotkey, FONT_VALUE, true, HudAlign.MiddleCenter, false);
            }
            ty += 30;
            if (entry.detail != null)
            {
                int dot = entry.detail.IndexOf('·');
                string time = dot < 0 ? "" : entry.detail.Substring(dot + 1).Trim();
                AddSkin(tx, ty + 4, 15, 15, ACCENT, HudSkin.Credits);
                Digits(tx + 21, ty, 22, 8, ACCENT_TEXT, CostOf(entry.detail), FONT_VALUE, true, HudAlign.MiddleLeft);
                AddSkin(tx + 96, ty + 4, 15, 15, INK_FAINT, HudSkin.Clock);
                AddText(tx + 117, ty, 100, 22, INK_DIM, time, FONT_VALUE, true, HudAlign.MiddleLeft, false);
                ty += 26;
            }
            AddRect(tx, ty, tw, 1, HAIR);
            AddText(tx, ty + 6, tw, 38, INK_DIM, role, FONT_HUD + 1, false, HudAlign.UpperLeft, true);
            ty += 40;
            if (reason) AddText(tx, ty, tw, 20, REASON, entry.reason, FONT_HUD, true, HudAlign.MiddleLeft, false);
            Still();
        }

        /// The short role of a type, for the selection panel and the tooltips.
        /// The armour classes a weapon hits for INEFFECTIVE_PERCENT or less, or cannot target at all (its target flag),
        /// as "Heavy, Structure, Air" (docs/design/milestone-1.md, section 3.2); "" for an unarmed type.
        public static string WeakAgainst(UnitTypeDef type, int[][] armorTable)
        {
            if (type.weapon == null) return "";
            int[] row = armorTable[type.weapon.damageType];
            List<string> names = new List<string>();
            for (int a = 0; a < row.Length && a < ARMOR_NAMES.Length; a++)
            {
                bool canTarget = ((type.weapon.targets >> a) & 1) == 1;
                if (!canTarget || row[a] <= Rts.Data.IndexModule.INEFFECTIVE_PERCENT) names.Add(ARMOR_NAMES[a]);
            }
            return string.Join(", ", names);
        }

        /// A research button's id is an upgrade's: its role is the upgrade's exact effect text (section 3.3).
        private static string RoleOf(string typeId)
        {
            string role;
            if (typeId != null && TYPE_ROLES.TryGetValue(typeId, out role)) return role;
            UpgradeDef[] upgrades = MatchDataModule.MATCH_DATA.upgrades;
            for (int u = 0; u < upgrades.Length; u++)
            {
                if (upgrades[u].id == typeId) return MatchDataModule.MATCH_DATA.upgradeTexts[u];
            }
            return "";
        }

        /// The cost part of a detail "<cost> · <seconds> s".
        private static string CostOf(string detail)
        {
            int dot = detail.IndexOf('·');
            return dot < 0 ? detail : detail.Substring(0, dot).Trim();
        }

        private bool Hovered(double x, double y, double width, double height)
        {
            return hoverX >= x && hoverX < x + width && hoverY >= y && hoverY < y + height;
        }

        /// The end screen: a dark veil over everything that takes the pointer, and a centred glass card that rises in,
        /// with the tracked title, the game time, a table of the players and the "Play again" key.
        private void LayOutEnd(double clientWidth)
        {
            Still();
            double screenHeight = InputFrame.CLIENT_HEIGHT;
            double rise = Ease(endShownMs, INTRO_MS);
            AddRect(0, 0, clientWidth, screenHeight, FadeBy(END_BACKDROP, rise));
            AddRegion(KEY_PANEL_END, null, 0, 0, clientWidth, screenHeight);

            int players = endNames.Length;
            double cardHeight = END_PAD_Y + END_TITLE_HEIGHT + END_GAP + END_TIME_HEIGHT + END_GAP + END_HEAD_HEIGHT
                + players * END_ROW_HEIGHT + END_GAP + END_BUTTON_MARGIN + END_BUTTON_HEIGHT + END_PAD_Y;
            double cx = clientWidth / 2 - END_WIDTH / 2;
            double cy = screenHeight / 2 - cardHeight / 2;
            Motion(0, 20 * (1 - rise), rise);
            GlassPanel(cx, cy, END_WIDTH, cardHeight, null, true);

            double innerX = cx + END_PAD_X;
            double innerWidth = END_WIDTH - 2 * END_PAD_X;
            double y = cy + END_PAD_Y;
            AddText(innerX, y - 4, innerWidth, END_TITLE_HEIGHT + 8, endTitleColor, TrackedUpper(endTitle), FONT_END_TITLE, true, HudAlign.MiddleCenter, false);
            AddRect(clientWidth / 2 - 36, y + END_TITLE_HEIGHT + 4, 72, 1.5, endTitleColor);
            y += END_TITLE_HEIGHT + END_GAP;
            AddText(innerX, y, innerWidth, END_TIME_HEIGHT, INK_DIM, endTime, FONT_HUD, false, HudAlign.MiddleCenter, false);
            y += END_TIME_HEIGHT + END_GAP;

            double tableX = clientWidth / 2 - (END_COLUMN_0 + END_COLUMN_1 + END_COLUMN_2) / 2;
            double column1 = tableX + END_COLUMN_0;
            double column2 = column1 + END_COLUMN_1;
            AddText(tableX, y, END_COLUMN_0, END_HEAD_HEIGHT, INK_FAINT, TrackedUpper("Player"), FONT_TINY, true, HudAlign.MiddleCenter, false);
            AddText(column1, y, END_COLUMN_1, END_HEAD_HEIGHT, INK_FAINT, TrackedUpper("Units left"), FONT_TINY, true, HudAlign.MiddleCenter, false);
            AddText(column2, y, END_COLUMN_2, END_HEAD_HEIGHT, INK_FAINT, TrackedUpper("Structures left"), FONT_TINY, true, HudAlign.MiddleCenter, false);
            y += END_HEAD_HEIGHT;
            AddRect(tableX, y, END_COLUMN_0 + END_COLUMN_1 + END_COLUMN_2, 1, HAIR);
            for (int p = 0; p < players; p++)
            {
                AddText(tableX + END_CELL_PAD, y, END_COLUMN_0 - 2 * END_CELL_PAD, END_ROW_HEIGHT, endColors[p], endNames[p], FONT_VALUE, true, HudAlign.MiddleLeft, false);
                Digits(column1 + END_COLUMN_1 / 2, y + 2, END_ROW_HEIGHT - 4, 8, INK, endUnits[p], FONT_VALUE, false, HudAlign.MiddleCenter);
                Digits(column2 + END_COLUMN_2 / 2, y + 2, END_ROW_HEIGHT - 4, 8, INK, endStructures[p], FONT_VALUE, false, HudAlign.MiddleCenter);
                y += END_ROW_HEIGHT;
            }
            double buttonY = cy + cardHeight - END_PAD_Y - END_BUTTON_HEIGHT;
            KeyButton(KEY_PLAY_AGAIN, ACTION_NEW_MATCH, clientWidth / 2 - END_BUTTON_WIDTH / 2, buttonY, END_BUTTON_WIDTH, END_BUTTON_HEIGHT, TrackedUpper("Play again"), false, FONT_END_BUTTON);
            Still();
        }

        /// The selection box of a drag: a faint warm fill, a hairline, amber corner ticks.
        private void DragBox(double left, double top, double right, double bottom)
        {
            Still();
            double width = right - left, height = bottom - top;
            AddRect(left, top, width, height, DRAG_FILL);
            Outline(left, top, width, height, DRAG_LINE);
            double arm = Min(12, Min(width, height) / 2);
            if (arm >= 2) Brackets(left - 3, top - 3, width + 6, height + 6, ACCENT, arm, 1.5);
        }

        /// The status line under the top bar (play.html #status). The browser font is monospace at 0.6 em, so the width
        /// is the longest paragraph times STATUS_CHAR_WIDTH, at most 90 % of the screen; longer paragraphs wrap.
        private void LayOutStatus(double clientWidth, string statusLine)
        {
            int longest = 0;
            int run = 0;
            for (int i = 0; i < statusLine.Length; i++)
            {
                if (statusLine[i] == '\n')
                {
                    longest = Js.Max(longest, run);
                    run = 0;
                }
                else
                {
                    run++;
                }
            }
            longest = Js.Max(longest, run);
            // The text width comes first, so that the longest paragraph gives exactly one line.
            double textWidth = Min(STATUS_MAX_SHARE * clientWidth - 2 * STATUS_PAD_X, longest * STATUS_CHAR_WIDTH);
            double boxWidth = textWidth + 2 * STATUS_PAD_X;
            int lineCount = 0;
            run = 0;
            for (int i = 0; i <= statusLine.Length; i++)
            {
                if (i == statusLine.Length || statusLine[i] == '\n')
                {
                    lineCount += LinesOf(run, textWidth);
                    run = 0;
                }
                else
                {
                    run++;
                }
            }
            double boxHeight = lineCount * STATUS_LINE_HEIGHT + 2 * STATUS_PAD_Y;
            double left = clientWidth / 2 - boxWidth / 2;
            double top = MARGIN + TOP_PANEL_HEIGHT + STATUS_TOP_OFFSET;
            AddRect(left, top, boxWidth, boxHeight, STATUS_BG);
            AddText(left + STATUS_PAD_X, top + STATUS_PAD_Y, textWidth, boxHeight - 2 * STATUS_PAD_Y, TEXT, statusLine, FONT_STATUS, true, HudAlign.UpperLeft, true);
        }

        /// Lines of one paragraph of the status: at least one.
        private static int LinesOf(int chars, double textWidth)
        {
            if (chars == 0 || textWidth <= 0) return 1;
            return (int)Max(1, Ceil(chars * STATUS_CHAR_WIDTH / textWidth));
        }

        // --- Items and regions ---------------------------------------------------------------------

        /// A small key of the top bar or the end card: a chip face that lights under the pointer, its centred text and
        /// its region. `on` is a state that stays (the pause): amber text over an amber underline.
        private HudRegion KeyButton(string key, string action, double x, double y, double width, double height, string text, bool on, int fontSize)
        {
            bool hover = Hovered(x, y, width, height);
            double light = HoverOf(key, hover);
            double inset = hover && pressedKey == key ? 1 : 0;
            AddSkin(x + inset, y + inset, width - 2 * inset, height - 2 * inset, Mix(FACE, FACE_HOVER, light), HudSkin.Chip);
            AddSkin(x + inset, y + inset, width - 2 * inset, height - 2 * inset, Mix(0xFFFFFF14, Fade(ACCENT, 70), on ? 1 : light * 0.6), HudSkin.Chip);
            if (on) AddRect(x + 10, y + height - 3, width - 20, 1.5, ACCENT);
            AddText(x, y + inset, width, height, on ? ACCENT_TEXT : Mix(INK_DIM, INK, light), text, fontSize, true, HudAlign.MiddleCenter, false);
            return AddRegion(key, action, x, y, width, height);
        }

        /// Tabular figures: each character of `text` in its own cell, digits `cell` wide and separators narrower, so
        /// numbers do not jitter as they change. `x` is the left edge, the centre or the right edge, by `align`
        /// (MiddleLeft, MiddleCenter, MiddleRight). Returns the width.
        private double Digits(double x, double y, double height, double cell, uint color, string text, int fontSize, bool bold, HudAlign align)
        {
            double width = 0;
            for (int i = 0; i < text.Length; i++) width += CellOf(text[i], cell);
            double cx = align == HudAlign.MiddleRight ? x - width : align == HudAlign.MiddleCenter ? x - width / 2 : x;
            for (int i = 0; i < text.Length; i++)
            {
                char ch = text[i];
                double w = CellOf(ch, cell);
                if (ch != ' ') AddText(cx, y, w, height, color, ch < CHARACTERS.Length ? CHARACTERS[ch] : ch.ToString(), fontSize, bold, HudAlign.MiddleCenter, false);
                cx += w;
            }
            return width;
        }

        private static double CellOf(char c, double cell)
        {
            switch (c)
            {
                case ':': case '.': case ',': return cell * 0.45;
                case ' ': return cell * 0.4;
                case '/': return cell * 0.7;
                default: return cell;
            }
        }

        /// A value in tabular figures when it is made of figures, separators and spaces; else plain text.
        private void Value(double x, double y, double height, double cell, uint color, string text, int fontSize, HudAlign align)
        {
            for (int i = 0; i < text.Length; i++)
            {
                char c = text[i];
                if (!((c >= '0' && c <= '9') || c == ' ' || c == '/' || c == ':' || c == '.' || c == ',' || c == '%' || c == '+' || c == '-'))
                {
                    double width = 260;
                    AddText(align == HudAlign.MiddleRight ? x - width : x, y, width, height, color, text, fontSize, false, align, false);
                    return;
                }
            }
            Digits(x, y, height, cell, color, text, fontSize, false, align);
        }

        /// Upper case with a thin space between the letters: the tracking of the small labels. Made once per text.
        private string TrackedUpper(string text)
        {
            string tracked;
            if (trackedTexts.TryGetValue(text, out tracked)) return tracked;
            string upper = text.ToUpperInvariant();
            char[] chars = new char[Math.Max(0, upper.Length * 2 - 1)];
            for (int i = 0; i < upper.Length; i++)
            {
                chars[2 * i] = upper[i];
                if (i + 1 < upper.Length) chars[2 * i + 1] = ' ';
            }
            tracked = new string(chars);
            trackedTexts[text] = tracked;
            return tracked;
        }

        /// One-character strings for the tabular figures, made once.
        private static readonly string[] CHARACTERS = MakeCharacters();

        private static string[] MakeCharacters()
        {
            string[] characters = new string[128];
            for (int i = 0; i < characters.Length; i++) characters[i] = ((char)i).ToString();
            return characters;
        }

        /// The colour between `a` (t = 0) and `b` (t = 1), each channel and the alpha.
        private static uint Mix(uint a, uint b, double t)
        {
            if (t <= 0) return a;
            if (t >= 1) return b;
            uint result = 0;
            for (int shift = 0; shift < 32; shift += 8)
            {
                double ca = (a >> shift) & 0xFF, cb = (b >> shift) & 0xFF;
                result |= (uint)Round(ca + (cb - ca) * t) << shift;
            }
            return result;
        }

        /// The alpha times `share`, 0 to 1.
        private static uint FadeBy(uint color, double share)
        {
            double alpha = (color & 0xFF) * Max(0, Min(1, share));
            return (color & 0xFFFFFF00) | (uint)Round(alpha);
        }

        /// A clock wipe over a box: `covered` of it, 0 to 1, stays dark.
        private void AddSweep(double x, double y, double width, double height, double covered)
        {
            AddSkin(x, y, width, height, 0x000000B0, HudSkin.Sweep);
            frame.items[frame.count - 1].fill = covered;
        }

        private void AddRect(double x, double y, double width, double height, uint color)
        {
            AddSkin(x, y, width, height, color, HudSkin.Flat);
        }

        private void AddSkin(double x, double y, double width, double height, uint color, HudSkin skin)
        {
            HudItem item = NextItem();
            item.kind = HudItemKind.Rect;
            item.skin = skin;
            item.fill = 0;
            Place(item, x, y, width, height, color);
            item.text = null;
            item.fontSize = 0;
            item.bold = false;
            item.align = HudAlign.UpperLeft;
            item.wrap = false;
            item.image = null;
        }

        private void AddText(double x, double y, double width, double height, uint color, string text, int fontSize, bool bold, HudAlign align, bool wrap)
        {
            if (text == null) throw new SimException("match HUD: a text item needs a text");
            HudItem item = NextItem();
            item.kind = HudItemKind.Text;
            item.skin = HudSkin.Flat;
            item.fill = 0;
            Place(item, x, y, width, height, color);
            item.text = text;
            item.fontSize = fontSize;
            item.bold = bold;
            item.align = align;
            item.wrap = wrap;
            item.image = null;
        }

        private void AddImage(double x, double y, double width, double height, string image, uint tint)
        {
            HudItem item = NextItem();
            item.kind = HudItemKind.Image;
            item.skin = HudSkin.Flat;
            item.fill = 0;
            Place(item, x, y, width, height, tint);
            item.text = null;
            item.fontSize = 0;
            item.bold = false;
            item.align = HudAlign.UpperLeft;
            item.wrap = false;
            item.image = image;
        }

        /// The box and colour of an item, moved and faded by the current Motion.
        private void Place(HudItem item, double x, double y, double width, double height, uint color)
        {
            item.x = x + motionX;
            item.y = y + motionY;
            item.width = Max(0, width);
            item.height = Max(0, height);
            item.color = motionAlpha >= 1 ? color : FadeBy(color, motionAlpha);
        }

        /// The next reused item; the array doubles when it is full.
        private HudItem NextItem()
        {
            HudItem[] items = frame.items;
            if (frame.count == items.Length)
            {
                HudItem[] grown = new HudItem[items.Length * 2];
                Array.Copy(items, grown, items.Length);
                for (int i = items.Length; i < grown.Length; i++) grown[i] = new HudItem();
                frame.items = grown;
                items = grown;
            }
            HudItem item = items[frame.count];
            frame.count++;
            return item;
        }

        /// The next reused region, enabled, with no speed and no type.
        private HudRegion AddRegion(string key, string action, double x, double y, double width, double height)
        {
            if (regionCount == regions.Count) regions.Add(new HudRegion());
            HudRegion region = regions[regionCount];
            regionCount++;
            region.key = key;
            region.action = action;
            region.x = x;
            region.y = y;
            region.width = width;
            region.height = height;
            region.enabled = true;
            region.speed = 0;
            region.typeId = null;
            region.group = 0;
            return region;
        }

        // --- Helpers -------------------------------------------------------------------------------

        private static void Require(object value, string name)
        {
            if (value == null) throw new SimException("match HUD: deps." + name + " must not be null");
        }

        /// Stat texts before the first refresh (top-bar.ts:108). The first Build refreshes, so they never show.
        private static string[] Filled(int length)
        {
            string[] texts = new string[length];
            for (int i = 0; i < length; i++) texts[i] = "-";
            return texts;
        }

        /// String(x) of JavaScript for a rounded value: an integer, NaN or an infinity.
        private static string IntegerText(double value)
        {
            if (double.IsNaN(value)) return "NaN";
            if (double.IsInfinity(value)) return value > 0 ? "Infinity" : "-Infinity";
            return ((long)value).ToString(CultureInfo.InvariantCulture);
        }
    }
}
