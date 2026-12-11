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
    }

    /// The HUD of one match. Build lays out a frame; the pointer and hotkey calls use the regions of the last Build,
    /// which is the frame the person saw.
    public sealed class Hud : HudInput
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
        private const int FONT_END_TITLE = 28;   // .play-end-title
        private const int FONT_END_BUTTON = 13;  // .play-again
        private const int FONT_STATUS = 11;      // #status
        private const int FONT_CLOCK = 24;
        private const int FONT_PANEL_TITLE = 26;
        private const int FONT_STAT = 20;
        private const int FONT_TOOLTIP_TITLE = 20;
        private const int FONT_TINY = 10;
        private const double PANEL_BAR_HEIGHT = 8;
        private const double INFO_MAX_WIDTH = 520;
        private const double UNIT_CELL = 50, UNIT_CELL_GAP = 5;
        /// The side of a glyph of the top bar.
        private const double GLYPH = 20;
        /// The middle line of the top housings.
        private const double TOP_CENTRE = 23;
        /// MatchApp's status while the match runs: the line shows only for the end or an error.
        private const string STATUS_ERROR = "ERROR";
        /// The image of an "icon:<typeId>" item: a picture of the type's model, made by the display driver.
        public const string ICON_PREFIX = "icon:";
        private const string KEY_PANEL_CONSOLE = "panel:console";

        /// Side padding of the end card (play.css: padding 22px 30px).
        private const double END_PAD_X = 30;

        // Region keys and actions (HudRegion).
        private const string KEY_PANEL_TOP = "panel:top";
        private const string KEY_PANEL_MINIMAP = "panel:minimap";
        private const string KEY_PANEL_COMMAND = "panel:command";
        private const string KEY_PANEL_SELECTION = "panel:selection";
        private const string KEY_PANEL_END = "panel:end";
        private const string KEY_PAUSE = "pause";
        private const string KEY_MINIMAP = "minimap";
        private const string KEY_PLAY_AGAIN = "play-again";
        private const string ACTION_SPEED = "speed";
        private const string ACTION_PAUSE = "pause";
        private const string ACTION_MINIMAP = "minimap";
        private const string ACTION_NEW_MATCH = "new-match";
        private const string ACTION_ATTACK_MOVE = "attack-move";
        private const string ACTION_STOP = "stop";
        private const string ACTION_BUILD = "build";
        private const string ACTION_TRAIN = "train";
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
        private readonly List<double> selectedHealth = new List<double>();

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
            double side = MinimapSize(clientWidth);
            // hud.ts:72-79.
            if (nowMs - lastRefreshMs >= REFRESH_INTERVAL_MS)
            {
                lastRefreshMs = nowMs;
                Snapshot snapshot = LatestSnapshot();
                RefreshStats(snapshot);
                if (deps.viewer != null) RefreshPings(snapshot, nowMs, side);
                if (deps.controller != null) RefreshCommands(snapshot);
                raster.Draw((int)Round(side * MINIMAP_RASTER_SCALE), snapshot, deps.sight, deps.camera.ViewCorners());
            }

            // Draw order: top bar, minimap, messages, command bar, end screen (z-index 5 over the command bar),
            // drag box (z-index 15), status (z-index 20).
            frame.count = 0;
            regionCount = 0;
            commandRegionStart = 0;
            commandRegionEnd = 0;
            LayOutConsole(clientWidth);
            LayOutTopBar(clientWidth);
            LayOutMinimap(side);
            LayOutMessages(clientWidth);
            if (deps.controller != null) LayOutCommandBar(clientWidth);
            else LayOutObserver(clientWidth);
            if (endResult != null) LayOutEnd(clientWidth);
            if (dragShown) Panel(dragLeft, dragTop, dragRight - dragLeft, dragBottom - dragTop, DRAG_FILL, DRAG_LINE, BORDER);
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
            endTitleColor = key == "victory" ? GOLD : key == "defeat" ? RED : TEXT_BRIGHT;
            endTime = "Game time " + HudModelModule.FormatClock(result.ticks);
            endNames = names;
            endColors = colors;
            endUnits = units;
            endStructures = structures;
            endResult = result;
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
            if (region.key == key && region.enabled) Run(region.action, region.speed, region.typeId);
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
        public bool PressHotkey(string letter)
        {
            if (letter == null) throw new SimException("match HUD: the hotkey letter must not be null");
            if (deps.controller == null) return false;
            RefreshCommands(LatestSnapshot());
            if (gridBehind) return false;
            for (int i = 0; i < shownEntries.Count; i++)
            {
                GridEntry entry = shownEntries[i];
                if (entry.hotkey != letter) continue;
                if (!entry.enabled) return false;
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
                unitsText[0] = stats.units.ToString(CultureInfo.InvariantCulture) + " / " + stats.unitCap.ToString(CultureInfo.InvariantCulture);
                unitsShare = stats.unitCap > 0 ? Max(0, Min(1, stats.units / (double)stats.unitCap)) : 0;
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
            fpsText = IntegerText(Round(deps.frameRate()));
        }

        /// command-bar.ts:80-90. Skips the work when the controller and the snapshot are the ones shown and the grid
        /// is not behind.
        private void RefreshCommands(Snapshot snapshot)
        {
            Controller controller = deps.controller;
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
                selectedHealth.Add(Max(0, Min(1, snapshot.hp[rows[i]] / (double)Js.Max(1, deps.unitTypes[type].maxHp))));
            }
            int structureRow = controller.selectionKind == "structure" && rows.Length == 1 ? rows[0] : -1;
            panel = rows.Length == 0 ? HudTextModule.EMPTY_PANEL : PanelOf(snapshot, rows, structureRow);
            queue = structureRow >= 0 && Produces(snapshot, structureRow) ? HudModelModule.QueueOf(snapshot, structureRow, deps.unitTypes) : null;
            hint = ModeHint(controller.mode);
            ShowGrid(GridEntries(snapshot, controller, structureRow));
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
            return structure != null && structure.produces.Length > 0;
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
            nextHp.Clear();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != viewer) continue;
                long key = ((long)snapshot.id[row] << 32) | snapshot.serial[row];
                int hp = snapshot.hp[row];
                nextHp[key] = hp;
                int before;
                if (!lastHp.TryGetValue(key, out before) || hp >= before) continue;
                double[] at = MinimapModelModule.WorldToMinimap(minimapLayout, ConvertModule.ToWorld(snapshot.x[row]), ConvertModule.ToWorld(snapshot.y[row]));
                if (NearPing(at[0], at[1], now)) continue;
                pings.Add(new Ping { x = at[0], y = at[1], startMs = now });
            }
            Dictionary<long, int> swap = lastHp;
            lastHp = nextHp;
            nextHp = swap;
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

        /// command-bar.ts:107-110: train buttons only for the structure row; build buttons always.
        private List<GridEntry> GridEntries(Snapshot snapshot, Controller controller, int structureRow)
        {
            int viewer = deps.viewer.Value;
            List<ButtonState> train = structureRow >= 0
                ? HudModelModule.TrainButtons(snapshot, viewer, deps.unitTypes, deps.maxUnitsPerPlayer, structureRow)
                : new List<ButtonState>();
            return HudTextModule.CommandEntries(controller.selectionKind, controller.mode, train, HudModelModule.BuildButtons(snapshot, viewer, deps.unitTypes));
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
                case "attackMove": return "Attack move: left click a target point. Right click or Esc cancels.";
                case "place": return "Place the " + TypeLabel(mode.typeIndex) + ": left click to build, hold Shift to build more. Right click or Esc cancels.";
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
        private void Run(string action, int speed, string typeId)
        {
            switch (action)
            {
                case ACTION_SPEED: deps.setSpeed(speed); return;
                case ACTION_PAUSE: deps.setPaused(!deps.paused()); return;
                case ACTION_NEW_MATCH: deps.newMatch(); return;
                case ACTION_ATTACK_MOVE: RequireController().StartAttackMove(); return;
                case ACTION_STOP: RequireController().Stop(); return;
                case ACTION_BUILD: RequireController().StartPlacing(TypeIndexOf(typeId)); return;
                case ACTION_TRAIN: RequireController().Train(TypeIndexOf(typeId)); return;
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

        // --- Layout --------------------------------------------------------------------------------

        /// The top: three armour housings that hang from the top edge, each with an accent light under it: the game
        /// controls on the left, the clock in the middle, the resources on the right (per player in watch mode).
        private void LayOutTopBar(double clientWidth)
        {
            double centre = TOP_CENTRE;
            double buttonTop = centre - BUTTON_HEIGHT / 2;

            // Left: the game controls.
            double controlsWidth = TOP_PAD_X + PAUSE_BUTTON_WIDTH + GROUP_GAP + FPS_LABEL + STAT_GAP + FPS_VALUE + TOP_PAD_X;
            for (int i = 0; i < speeds.Length; i++) controlsWidth += SpeedButtonWidth(speeds[i]) + SPEED_GAP;
            TopHousing(0, controlsWidth);
            int shownSpeed = deps.view.speed;
            double x = TOP_PAD_X;
            for (int i = 0; i < speeds.Length; i++)
            {
                double width = SpeedButtonWidth(speeds[i]);
                HudRegion region = Button(speedKeys[i], ACTION_SPEED, x, buttonTop, width, BUTTON_HEIGHT, speedTexts[i], speeds[i] == shownSpeed, FONT_BUTTON);
                region.speed = speeds[i];
                x += width + SPEED_GAP;
            }
            bool paused = deps.paused();
            Button(KEY_PAUSE, ACTION_PAUSE, x, buttonTop, PAUSE_BUTTON_WIDTH, BUTTON_HEIGHT, paused ? "Resume" : "Pause", paused, FONT_BUTTON);
            Stat(x + PAUSE_BUTTON_WIDTH + GROUP_GAP, centre, "FPS", FPS_LABEL, fpsText, FPS_VALUE, TEXT_BRIGHT);

            // Middle: the clock.
            double clockX = clientWidth / 2 - CLOCK_WIDTH / 2;
            TopHousing(clockX, CLOCK_WIDTH);
            AddSkin(clockX + 26, centre - 9, 18, 18, ENGRAVE, HudSkin.Clock);
            AddText(clockX + 50, centre - 14, CLOCK_WIDTH - 64, 28, TEXT_BRIGHT, clockText, FONT_CLOCK, true, HudAlign.MiddleLeft, false);

            // Right: the resources.
            if (deps.viewer != null)
            {
                double width = TOP_PAD_X + GLYPH + 6 + CREDITS_VALUE + GROUP_GAP + GLYPH + 6 + UNITS_VALUE_VIEWER + TOP_PAD_X;
                double statsX = clientWidth - width;
                TopHousing(statsX, width);
                x = GlyphStat(statsX + TOP_PAD_X, centre, HudSkin.Credits, GOLD, creditsText[0], CREDITS_VALUE, GOLD, FONT_STAT);
                Groove(x + GROUP_GAP / 2, centre);
                double unitsX = x + GROUP_GAP;
                GlyphStat(unitsX, centre, HudSkin.Units, ENGRAVE, unitsText[0], UNITS_VALUE_VIEWER, TEXT_BRIGHT, FONT_STAT);
                // The share of the unit cap in use, a thin bar under the count.
                double barX = unitsX + GLYPH + 6, barY = centre + 12;
                AddRect(barX, barY, UNITS_VALUE_VIEWER - 6, 3, BAR_TRACK);
                AddRect(barX, barY, (UNITS_VALUE_VIEWER - 6) * unitsShare, 3, unitsShare >= 0.9 ? RED : ACCENT);
            }
            else
            {
                double perPlayer = PLAYER_NAME_WIDTH + PLAYER_GAP + GLYPH + 4 + CREDITS_VALUE + PLAYER_GAP + GLYPH + 4 + UNITS_VALUE_WATCH
                    + PLAYER_GAP + STRUCTURES_LABEL + STAT_GAP + STRUCTURES_VALUE;
                double width = TOP_PAD_X + playerCount * perPlayer + (playerCount - 1) * GROUP_GAP + TOP_PAD_X;
                double statsX = clientWidth - width;
                TopHousing(statsX, width);
                x = statsX + TOP_PAD_X;
                for (int p = 0; p < playerCount; p++)
                {
                    if (p > 0)
                    {
                        Groove(x + GROUP_GAP / 2, centre);
                        x += GROUP_GAP;
                    }
                    AddText(x, centre - VALUE_HEIGHT / 2, PLAYER_NAME_WIDTH, VALUE_HEIGHT, playerColors[p], playerNames[p].ToUpperInvariant(), FONT_VALUE, true, HudAlign.MiddleLeft, false);
                    x += PLAYER_NAME_WIDTH + PLAYER_GAP;
                    x = GlyphStat(x, centre, HudSkin.Credits, GOLD, creditsText[p], CREDITS_VALUE, GOLD, FONT_VALUE) + PLAYER_GAP;
                    x = GlyphStat(x, centre, HudSkin.Units, ENGRAVE, unitsText[p], UNITS_VALUE_WATCH, TEXT_BRIGHT, FONT_VALUE) + PLAYER_GAP;
                    x = Stat(x, centre, "BASE", STRUCTURES_LABEL, structuresText[p], STRUCTURES_VALUE, TEXT_BRIGHT);
                }
            }
        }

        /// A housing of the top: armour that hangs from the top edge, an accent light along its lower edge.
        /// It takes the pointer.
        private void TopHousing(double x, double width)
        {
            double bottom = TOP_PANEL_HEIGHT + MARGIN;
            AddSkin(x - 8, -10, width + 16, bottom + 10, METAL, HudSkin.Plate);
            AddRect(x + 18, bottom - 1, Max(0, width - 36), 2, ACCENT);
            AddSkin(x + 12, bottom - 4, Max(0, width - 24), 10, Fade(ACCENT, 35), HudSkin.Glow);
            AddRegion(KEY_PANEL_TOP, null, Max(0, x), 0, width, bottom);
        }

        /// An engraved groove between two groups of the top bar.
        private void Groove(double x, double centre)
        {
            AddRect(x - 1, centre - 12, 1, 24, 0x00000099);
            AddRect(x, centre - 12, 1, 24, 0xFFFFFF22);
        }

        /// A glyph, then a value. Returns the right edge of the value.
        private double GlyphStat(double x, double centre, HudSkin glyph, uint glyphColor, string value, double valueWidth, uint valueColor, int fontSize)
        {
            AddSkin(x, centre - GLYPH / 2, GLYPH, GLYPH, glyphColor, glyph);
            double valueX = x + GLYPH + 6;
            AddText(valueX, centre - 13, valueWidth, 26, valueColor, value, fontSize, true, HudAlign.MiddleLeft, false);
            return valueX + valueWidth;
        }

        private static double SpeedButtonWidth(int speed)
        {
            return speed == ProtocolModule.SPEED_MAX ? MAX_BUTTON_WIDTH : SPEED_BUTTON_WIDTH;
        }

        /// The top edge of the bottom console.
        private static double ConsoleTop()
        {
            return InputFrame.CLIENT_HEIGHT - CONSOLE_HEIGHT;
        }

        /// The console across the bottom of the screen: a shadow on the ground above it, then brushed armour.
        /// It takes the pointer.
        private void LayOutConsole(double clientWidth)
        {
            double top = ConsoleTop();
            AddSkin(0, top - 44, clientWidth, 44, 0x000000B0, HudSkin.Shade);
            AddSkin(-8, top, clientWidth + 16, CONSOLE_HEIGHT + 10, METAL, HudSkin.Plate);
            AddRegion(KEY_PANEL_CONSOLE, null, 0, top, clientWidth, CONSOLE_HEIGHT);
        }

        /// A raised housing of the console: a lighter plate that rises HOUSING_RISE above it. Its rise takes the pointer.
        private void Housing(double x, double width)
        {
            double top = ConsoleTop() - HOUSING_RISE;
            AddSkin(x, top, width, CONSOLE_HEIGHT + HOUSING_RISE + 10, METAL_RAISED, HudSkin.Plate);
            AddRegion(KEY_PANEL_CONSOLE, null, Max(0, x), top, width, HOUSING_RISE);
        }

        /// The minimap in its housing at the left of the console: a bezel, accent brackets at the corners, the alert
        /// pings over the picture.
        private void LayOutMinimap(double side)
        {
            double top = ConsoleTop();
            minimapX = BEZEL + 10;
            minimapY = top + 16;
            Housing(-10, minimapX + side + BEZEL + 20);
            AddText(minimapX, top - HOUSING_RISE + 1, side, 15, ENGRAVE, "SECTOR MAP", FONT_LABEL, true, HudAlign.MiddleLeft, false);
            AddRegion(KEY_PANEL_MINIMAP, null, minimapX - BEZEL, minimapY - BEZEL, side + 2 * BEZEL, side + 2 * BEZEL);
            minimapLayout.size = side;
            AddImage(minimapX, minimapY, side, side, MINIMAP_IMAGE, WHITE);
            bool alert = LayOutPings();
            Brackets(minimapX, minimapY, side, side, alert ? RED : ACCENT);
            AddSkin(minimapX - BEZEL, minimapY - BEZEL, side + 2 * BEZEL, side + 2 * BEZEL, METAL_RAISED, HudSkin.Bezel);
            AddRegion(KEY_MINIMAP, ACTION_MINIMAP, minimapX, minimapY, side, side);
        }

        /// Two rings that grow and fade at each ping, and a dot. True while a ping is younger than half its life.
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
                    AddSkin(minimapX + ping.x - r, minimapY + ping.y - r, 2 * r, 2 * r, Fade(RED, (int)Round(100 * (1 - t) * (1 - age))), HudSkin.Ring);
                }
                AddSkin(minimapX + ping.x - 3, minimapY + ping.y - 3, 6, 6, RED, HudSkin.Glow);
            }
            return fresh;
        }

        /// Corner brackets inside a box: an L of two thin bars at each corner.
        private void Brackets(double x, double y, double width, double height, uint color)
        {
            const double arm = 14, thick = 2;
            AddRect(x, y, arm, thick, color);
            AddRect(x, y, thick, arm, color);
            AddRect(x + width - arm, y, arm, thick, color);
            AddRect(x + width - thick, y, thick, arm, color);
            AddRect(x, y + height - thick, arm, thick, color);
            AddRect(x, y + height - arm, thick, arm, color);
            AddRect(x + width - arm, y + height - thick, arm, thick, color);
            AddRect(x + width - thick, y + height - arm, thick, arm, color);
        }

        /// The notices: a feed above the console, the newest at the bottom. They do not take the pointer.
        private void LayOutMessages(double clientWidth)
        {
            double x = MinimapRight() + CONSOLE_GAP;
            for (int i = 0; i < messages.count; i++)
            {
                double y = ConsoleTop() - HOUSING_RISE - 12 - (messages.count - i) * (FEED_HEIGHT + FEED_GAP);
                AddSkin(x, y, FEED_WIDTH, FEED_HEIGHT, 0x0A121BE6, HudSkin.Recess);
                AddRect(x, y, 3, FEED_HEIGHT, RED);
                AddText(x + 12, y, FEED_WIDTH - 24, FEED_HEIGHT, TEXT_BRIGHT, messages.TextAt(i), FONT_VALUE, true, HudAlign.MiddleLeft, false);
            }
        }

        /// The right edge of the minimap housing.
        private static double MinimapRight()
        {
            return BEZEL + 10 + MINIMAP_SIDE + BEZEL + 10;
        }

        /// The selection screen in the middle of the console and the command card in its housing at the right.
        private void LayOutCommandBar(double clientWidth)
        {
            double top = ConsoleTop();
            int entryCount = shownEntries.Count;
            int columns = (int)CARD_COLUMNS;
            int gridRows = (entryCount + columns - 1) / columns;
            double inset = BEZEL + CARD_PAD;
            double cardWidth = 2 * inset + CARD_COLUMNS * CARD_CELL + (CARD_COLUMNS - 1) * CARD_GAP;
            double cardHeight = 2 * inset + CARD_ROWS * CARD_CELL + (CARD_ROWS - 1) * CARD_GAP;
            double cardX = clientWidth - 10 - cardWidth;
            double cardY = top - HOUSING_RISE + 8;
            Housing(cardX - 10, cardWidth + 30);
            commandRegionStart = regionCount;
            AddSkin(cardX + BEZEL, cardY + BEZEL, cardWidth - 2 * BEZEL, cardHeight - 2 * BEZEL, SCREEN, HudSkin.Recess);
            AddSkin(cardX, cardY, cardWidth, cardHeight, METAL_RAISED, HudSkin.Bezel);
            AddRegion(KEY_PANEL_COMMAND, null, cardX, cardY, cardWidth, cardHeight);

            // The selection.
            double sx = MinimapRight() + CONSOLE_GAP;
            double sy = top + 10;
            double sw = Max(0, cardX - 10 - CONSOLE_GAP - sx);
            double sh = CONSOLE_HEIGHT - 20;
            AddSkin(sx + BEZEL, sy + BEZEL, Max(0, sw - 2 * BEZEL), sh - 2 * BEZEL, SCREEN, HudSkin.Recess);
            AddSkin(sx, sy, sw, sh, METAL_RAISED, HudSkin.Bezel);
            AddRegion(KEY_PANEL_SELECTION, null, sx, sy, sw, sh);
            LayOutSelection(sx + BEZEL, sy + BEZEL, Max(0, sw - 2 * BEZEL), sh - 2 * BEZEL);
            if (hint.Length > 0)
            {
                // The mode hint: a banner above the selection screen. It does not take the pointer.
                double bw = Min(Max(0, sw - 40), 820);
                double bx = sx + (sw - bw) / 2, by = top - HOUSING_RISE - 46;
                AddSkin(bx, by, bw, 34, 0x0A121BEE, HudSkin.Recess);
                AddSkin(bx, by, bw, 34, Fade(ACCENT, 80), HudSkin.Frame);
                AddText(bx + 14, by, bw - 28, 34, TEXT_BRIGHT, hint, FONT_VALUE, true, HudAlign.MiddleCenter, false);
            }

            // The command card: sockets for the empty places, then the buttons.
            gridX = cardX + inset;
            gridY = cardY + inset;
            gridWidth = CARD_COLUMNS * CARD_CELL + (CARD_COLUMNS - 1) * CARD_GAP;
            gridHeight = gridRows == 0 ? 0 : gridRows * CARD_CELL + (gridRows - 1) * CARD_GAP;
            int slotCount = (int)(CARD_COLUMNS * CARD_ROWS);
            for (int i = entryCount; i < slotCount; i++)
            {
                double ex = gridX + (i % columns) * (CARD_CELL + CARD_GAP);
                double ey = gridY + (i / columns) * (CARD_CELL + CARD_GAP);
                AddSkin(ex, ey, CARD_CELL, CARD_CELL, SOCKET, HudSkin.Recess);
            }
            int hovered = -1;
            for (int i = 0; i < entryCount; i++)
            {
                double bx = gridX + (i % columns) * (CARD_CELL + CARD_GAP);
                double by = gridY + (i / columns) * (CARD_CELL + CARD_GAP);
                if (CommandButton(shownEntries[i], bx, by)) hovered = i;
            }
            commandRegionEnd = regionCount;
            if (hovered >= 0) Tooltip(shownEntries[hovered], clientWidth - 10, cardY - HOUSING_RISE - 8);
        }

        /// What the selection screen shows: the portrait, then the name, the rank, the role, the lines with their bars,
        /// and at the bottom the production queue of a structure or the numbers of the type. Several units: a grid.
        private void LayOutSelection(double rx, double ry, double rw, double rh)
        {
            double side = rh - 16;
            double px = rx + 8, py = ry + 8;
            int typeIndex = panel.typeIndex >= 0 && panel.typeIndex < deps.unitTypes.Length ? panel.typeIndex : -1;
            Portrait(px, py, side, typeIndex);
            double ix = px + side + 18;
            double right = rx + rw - 14;
            double iw = Max(0, Min(INFO_MAX_WIDTH, right - ix));
            if (typeIndex < 0)
            {
                AddText(ix, ry + 10, iw, 32, DIM, "NO SELECTION", FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
                AddText(ix, ry + 48, iw, 60, ENGRAVE, "Left click a unit or a structure, or drag a box around units.", FONT_VALUE, false, HudAlign.UpperLeft, true);
                return;
            }
            bool several = selectedTypes.Count > 1;
            AddText(ix, ry + 6, Max(0, iw - 96), 32, TEXT_BRIGHT, panel.title.ToUpperInvariant(), FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
            if (several)
            {
                SelectionGrid(ix, ry + 46, Max(0, right - ix), rh - 54, panel.lines);
                return;
            }
            RankSlot(ix + iw - 84, ry + 8);
            AddText(ix, ry + 36, iw, 20, ENGRAVE, RoleOf(deps.unitTypes[typeIndex].id), FONT_VALUE, false, HudAlign.MiddleLeft, false);

            double ly = ry + 64;
            List<PanelLine> lines = panel.lines;
            for (int i = 0; i < lines.Count; i++)
            {
                PanelLine line = lines[i];
                if (line.key.StartsWith("queue", StringComparison.Ordinal)) continue; // the queue strip shows them
                AddText(ix, ly, iw, 16, ENGRAVE, line.label.ToUpperInvariant(), FONT_LABEL, true, HudAlign.MiddleLeft, false);
                AddText(ix, ly, iw, 16, TEXT_BRIGHT, line.value, FONT_HUD, true, HudAlign.MiddleRight, false);
                if (line.bar != null)
                {
                    double fill = line.bar.Value;
                    if (!(fill >= 0 && fill <= 1)) throw new SimException("match HUD: the bar of line " + line.key + " must be 0 to 1, got " + fill);
                    double barY = ly + 18;
                    AddRect(ix, barY, iw, PANEL_BAR_HEIGHT, BAR_TRACK);
                    AddSkin(ix, barY, iw * fill, PANEL_BAR_HEIGHT, BarColor(line, fill), HudSkin.Bar);
                }
                ly += 32;
            }
            // The queue or the numbers go in a second column when the screen is wide enough, else at the bottom.
            double columnX = ix + iw + 28, columnWidth = right - columnX;
            bool wide = columnWidth >= 280;
            if (queue != null) QueueStrip(wide ? columnX : ix, wide ? ry + 10 : ry + rh - 8 - 64, wide ? columnWidth : iw);
            else if (wide) Stats(columnX, ry + 10, columnWidth, 2, deps.unitTypes[typeIndex]);
            else Stats(ix, ry + rh - 8 - 42, iw, 4, deps.unitTypes[typeIndex]);
        }

        /// The picture of the type in a lit studio box, or the faction mark when nothing is selected.
        private void Portrait(double x, double y, double side, int typeIndex)
        {
            AddRect(x, y, side, side, PORTRAIT_BG);
            AddSkin(x + side * 0.08, y + side * 0.04, side * 0.84, side * 0.7, Fade(ACCENT, 16), HudSkin.Glow);
            AddSkin(x, y + side * 0.55, side, side * 0.45, 0x000000A0, HudSkin.Shade);
            if (typeIndex >= 0) AddImage(x, y, side, side, ICON_PREFIX + deps.unitTypes[typeIndex].id, WHITE);
            else AddSkin(x + side * 0.3, y + side * 0.32, side * 0.4, side * 0.3, Fade(ACCENT, 30), HudSkin.Chevron);
            AddSkin(x, y, side, side, Fade(ACCENT, 50), HudSkin.Frame);
        }

        /// Three rank chevrons in a socket. The simulation has no veterancy yet, so all three are off.
        private void RankSlot(double x, double y)
        {
            AddSkin(x, y, 84, 28, SOCKET, HudSkin.Recess);
            for (int i = 0; i < 3; i++) AddSkin(x + 10 + i * 22, y + 6, 20, 16, RANK_OFF, HudSkin.Chevron);
        }

        /// The numbers of a type in cells of `columns` per row: damage, range and speed for an armed unit; sight for
        /// the others; always the armour.
        private void Stats(double x, double y, double width, int columns, UnitTypeDef type)
        {
            int n = 0;
            if (type.weapon != null)
            {
                statLabels[n] = "DAMAGE"; statValues[n++] = type.weapon.damage.ToString(CultureInfo.InvariantCulture);
                statLabels[n] = "RANGE"; statValues[n++] = Tiles(type.weapon.range);
            }
            else
            {
                statLabels[n] = "SIGHT"; statValues[n++] = Tiles(type.sight);
            }
            if (type.speed > 0) { statLabels[n] = "SPEED"; statValues[n++] = Tiles(type.speed * (double)ConstantsModule.TICKS_PER_SECOND); }
            statLabels[n] = "ARMOR";
            statValues[n++] = type.armorClass >= 0 && type.armorClass < ARMOR_NAMES.Length ? ARMOR_NAMES[type.armorClass] : "-";
            double cell = (width - (columns - 1) * 6) / columns;
            for (int i = 0; i < n; i++)
            {
                double cx = x + (i % columns) * (cell + 6);
                double cy = y + (i / columns) * 48;
                AddSkin(cx, cy, cell, 42, SOCKET, HudSkin.Recess);
                AddText(cx + 10, cy + 3, cell - 14, 15, ENGRAVE, statLabels[i], FONT_LABEL, true, HudAlign.MiddleLeft, false);
                AddText(cx + 10, cy + 17, cell - 14, 22, TEXT_BRIGHT, statValues[i], FONT_STAT, true, HudAlign.MiddleLeft, false);
            }
        }

        /// Fixed point (1024 per tile) to tiles with at most one decimal.
        private static string Tiles(double fixedPoint)
        {
            return (Round(fixedPoint / 1024.0 * 10) / 10).ToString("0.#", CultureInfo.InvariantCulture);
        }

        /// The production queue of the selected structure: a socket per place, the first with a clock wipe and its percent.
        private void QueueStrip(double x, double y, double width)
        {
            AddText(x, y, width, 16, ENGRAVE, "PRODUCTION", FONT_LABEL, true, HudAlign.MiddleLeft, false);
            double slot = 46;
            y += 18;
            for (int i = 0; i < ConstantsModule.QUEUE_LIMIT; i++)
            {
                double qx = x + i * (slot + 6);
                AddSkin(qx, y, slot, slot, SOCKET, HudSkin.Recess);
                if (i < queue.entries.Count)
                {
                    AddImage(qx + 2, y + 2, slot - 4, slot - 4, ICON_PREFIX + deps.unitTypes[queue.entries[i].typeIndex].id, WHITE);
                    if (i == 0)
                    {
                        AddSweep(qx + 2, y + 2, slot - 4, slot - 4, 1 - Max(0, Min(1, queue.progress)));
                        string text = queue.waiting ? "WAIT" : IntegerText(Floor(Max(0, Min(1, queue.progress)) * 100)) + "%";
                        AddText(qx, y, slot, slot, queue.waiting ? REASON : WHITE, text, FONT_VALUE, true, HudAlign.MiddleCenter, false);
                    }
                    AddSkin(qx, y, slot, slot, i == 0 ? ACCENT : Fade(ACCENT, 40), HudSkin.Frame);
                }
                else
                {
                    AddText(qx, y, slot, slot, RANK_OFF, (i + 1).ToString(CultureInfo.InvariantCulture), FONT_VALUE, true, HudAlign.MiddleCenter, false);
                }
            }
        }

        /// Watch mode: the selection screen shows one column per player (name, credits, units, structures).
        private void LayOutObserver(double clientWidth)
        {
            double top = ConsoleTop();
            double sx = MinimapRight() + CONSOLE_GAP;
            double sy = top + 10;
            double sw = Max(0, clientWidth - 10 - sx);
            double sh = CONSOLE_HEIGHT - 20;
            AddSkin(sx + BEZEL, sy + BEZEL, Max(0, sw - 2 * BEZEL), sh - 2 * BEZEL, SCREEN, HudSkin.Recess);
            AddSkin(sx, sy, sw, sh, METAL_RAISED, HudSkin.Bezel);
            AddRegion(KEY_PANEL_SELECTION, null, sx, sy, sw, sh);
            AddText(sx + 30, sy + 20, 300, 28, ENGRAVE, "OBSERVER", FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
            double column = Min(360, (sw - 60) / Max(1, playerCount));
            for (int p = 0; p < playerCount; p++)
            {
                double cx = sx + 30 + p * column;
                double cy = sy + 60;
                AddRect(cx, cy, 4, 120, playerColors[p]);
                AddText(cx + 16, cy, column - 30, 30, playerColors[p], playerNames[p].ToUpperInvariant(), FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
                GlyphStat(cx + 16, cy + 50, HudSkin.Credits, GOLD, creditsText[p], CREDITS_VALUE + 20, GOLD, FONT_STAT);
                GlyphStat(cx + 16, cy + 78, HudSkin.Units, ENGRAVE, unitsText[p], CREDITS_VALUE + 20, TEXT_BRIGHT, FONT_STAT);
                Stat(cx + 16, cy + 106, "BASE", GLYPH + 6, structuresText[p], CREDITS_VALUE + 20, TEXT_BRIGHT);
            }
        }

        /// Several units selected: one tab per type (the group lines, "3 x Rifleman"), then one small picture per unit,
        /// in a socket, underlined in the colour of its health. Past the last row, a "+N" cell.
        private void SelectionGrid(double x, double y, double width, double height, List<PanelLine> groupLines)
        {
            double tabX = x;
            for (int i = 0; i < groupLines.Count; i++)
            {
                double tabWidth = 22 + 7 * groupLines[i].label.Length;
                if (tabX + tabWidth > x + width) break;
                AddSkin(tabX, y, tabWidth, 24, i == 0 ? KEY_HOVER : KEY_FACE, i == 0 ? HudSkin.KeyDown : HudSkin.Key);
                AddText(tabX, y, tabWidth, 24, i == 0 ? ACCENT : TEXT, groupLines[i].label, FONT_HUD, true, HudAlign.MiddleCenter, false);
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
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, SOCKET, HudSkin.Recess);
                AddImage(cx + 1, cy + 1, UNIT_CELL - 2, UNIT_CELL - 2, ICON_PREFIX + deps.unitTypes[selectedTypes[i]].id, WHITE);
                AddRect(cx + 4, cy + UNIT_CELL - 7, UNIT_CELL - 8, 3, BAR_TRACK);
                AddRect(cx + 4, cy + UNIT_CELL - 7, (UNIT_CELL - 8) * health, 3, healthColor);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, Fade(healthColor, 55), HudSkin.Frame);
            }
            if (shown < count)
            {
                double cx = x + (shown % columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double cy = gridTop + (shown / columns) * (UNIT_CELL + UNIT_CELL_GAP);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, SOCKET, HudSkin.Recess);
                AddText(cx, cy, UNIT_CELL, UNIT_CELL, TEXT_BRIGHT, "+" + (count - shown).ToString(CultureInfo.InvariantCulture), FONT_STAT, true, HudAlign.MiddleCenter, false);
            }
        }

        private static uint HealthColor(double share)
        {
            return share > 0.6 ? GREEN : share > 0.3 ? GOLD : RED;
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

        /// One button of the command card: a machined key with a picture window, the cost, the hotkey on a key cap,
        /// the label on a dark band, and its states: hover, pressed, active, disabled with its reason, and the clock
        /// wipe of a unit in production with the count in the queue. Returns true when the pointer is on it.
        private bool CommandButton(GridEntry entry, double bx, double by)
        {
            double c = CARD_CELL;
            bool hover = Hovered(bx, by, c, c);
            bool down = hover && pressedKey == entry.key && entry.enabled;
            double shift = down ? 1 : 0;
            uint face = !entry.enabled && !entry.active ? KEY_OFF : hover || entry.active ? KEY_HOVER : KEY_FACE;
            if (entry.active) AddSkin(bx - 7, by - 7, c + 14, c + 14, ACTIVE_GLOW, HudSkin.Glow);
            AddSkin(bx, by, c, c, face, down || entry.active ? HudSkin.KeyDown : HudSkin.Key);
            double wx = bx + 4 + shift, wy = by + 4 + shift, ws = c - 8;
            if (entry.typeId != null)
            {
                AddRect(wx, wy, ws, ws, entry.enabled ? PORTRAIT_BG : 0x0A0F15FF);
                if (entry.enabled) AddSkin(wx + 4, wy + 2, ws - 8, ws - 16, Fade(ACCENT, hover ? 45 : 25), HudSkin.Glow);
                AddImage(wx - 2, wy - 2, ws + 4, ws + 4, ICON_PREFIX + entry.typeId, entry.enabled ? WHITE : 0x6A737CB0);
                int queued = QueuedCount(entry);
                if (queued > 0 && deps.unitTypes[queue.entries[0].typeIndex].id == entry.typeId)
                {
                    AddSweep(wx, wy, ws, ws, 1 - Max(0, Min(1, queue.progress)));
                }
                AddSkin(wx, wy + ws - 20, ws, 20, 0x000000E0, HudSkin.Shade);
                AddText(wx + 3, wy + ws - 16, ws - 6, 15, entry.enabled ? TEXT_BRIGHT : DIM, entry.label, FONT_SMALL, true, HudAlign.MiddleLeft, false);
                if (entry.detail != null)
                {
                    AddRect(wx, wy, 34, 15, 0x000000B0);
                    AddSkin(wx + 2, wy + 2, 11, 11, entry.enabled ? GOLD : DIM, HudSkin.Credits);
                    AddText(wx + 14, wy, 22, 15, entry.enabled ? GOLD : DIM, CostOf(entry.detail), FONT_SMALL, true, HudAlign.MiddleLeft, false);
                }
                if (queued > 0)
                {
                    AddRect(wx, wy + 17, 20, 16, ACCENT);
                    AddText(wx, wy + 17, 20, 16, 0x0A121BFF, queued.ToString(CultureInfo.InvariantCulture), FONT_HUD, true, HudAlign.MiddleCenter, false);
                }
            }
            else
            {
                AddText(wx + 2, wy + 2, ws - 4, ws - 4, entry.enabled ? TEXT_BRIGHT : DIM, entry.label, FONT_HUD, true, HudAlign.MiddleCenter, true);
            }
            if (entry.hotkey != null)
            {
                AddSkin(bx + c - 19 + shift, by + 3 + shift, 16, 16, 0x343C46FF, HudSkin.Key);
                AddText(bx + c - 19 + shift, by + 3 + shift, 16, 16, entry.enabled ? ACCENT : DIM, entry.hotkey, FONT_SMALL, true, HudAlign.MiddleCenter, false);
            }
            if (!entry.enabled && !string.IsNullOrEmpty(entry.reason))
            {
                AddText(wx + 2, wy + 14, ws - 4, ws - 32, REASON, entry.reason, FONT_TINY, true, HudAlign.MiddleCenter, true);
            }
            if (entry.active) AddSkin(bx, by, c, c, ACCENT, HudSkin.Frame);
            else if (hover && entry.enabled) AddSkin(bx, by, c, c, Fade(ACCENT, 85), HudSkin.Frame);
            HudRegion region = AddRegion(entry.key, entry.action, bx, by, c, c);
            region.enabled = entry.enabled;
            region.typeId = entry.typeId;
            return hover;
        }

        /// How many of this train button's type wait in the selected structure's queue; 0 for other buttons.
        private int QueuedCount(GridEntry entry)
        {
            if (queue == null || entry.action != ACTION_TRAIN) return 0;
            int count = 0;
            for (int i = 0; i < queue.entries.Count; i++)
            {
                if (deps.unitTypes[queue.entries[i].typeIndex].id == entry.typeId) count++;
            }
            return count;
        }

        /// The tooltip of a command button, above the command card, with its right edge at `right` and its bottom
        /// at `bottom`: the name, the cost and the time, the role, the hotkey, the reason when it is disabled.
        /// It does not take the pointer.
        private void Tooltip(GridEntry entry, double right, double bottom)
        {
            const double width = 320, pad = 14;
            string role = entry.typeId != null ? RoleOf(entry.typeId) : entry.title;
            bool reason = !entry.enabled && !string.IsNullOrEmpty(entry.reason);
            double height = pad + 26 + (entry.detail != null ? 24 : 0) + 40 + (reason ? 20 : 0) + pad;
            double x = right - width, y = bottom - height;
            AddSkin(x - 6, y - 6, width + 12, height + 12, 0x00000080, HudSkin.Glow);
            AddSkin(x, y, width, height, 0x0C141DF2, HudSkin.Recess);
            AddSkin(x, y, width, height, Fade(ACCENT, 70), HudSkin.Frame);
            AddRect(x + 1, y + 1, 4, height - 2, ACCENT);
            double tx = x + pad + 4, tw = width - 2 * pad - 4, ty = y + pad;
            AddText(tx, ty, tw, 26, TEXT_BRIGHT, entry.label.ToUpperInvariant(), FONT_TOOLTIP_TITLE, true, HudAlign.MiddleLeft, false);
            if (entry.hotkey != null)
            {
                AddSkin(x + width - pad - 22, ty + 2, 22, 22, 0x343C46FF, HudSkin.Key);
                AddText(x + width - pad - 22, ty + 2, 22, 22, ACCENT, entry.hotkey, FONT_VALUE, true, HudAlign.MiddleCenter, false);
            }
            ty += 26;
            if (entry.detail != null)
            {
                int dot = entry.detail.IndexOf('·');
                string cost = CostOf(entry.detail);
                string time = dot < 0 ? "" : entry.detail.Substring(dot + 1).Trim();
                AddSkin(tx, ty + 4, 15, 15, GOLD, HudSkin.Credits);
                AddText(tx + 20, ty, 80, 22, GOLD, cost, FONT_VALUE, true, HudAlign.MiddleLeft, false);
                AddSkin(tx + 96, ty + 4, 15, 15, ENGRAVE, HudSkin.Clock);
                AddText(tx + 116, ty, 100, 22, TEXT, time, FONT_VALUE, true, HudAlign.MiddleLeft, false);
                ty += 24;
            }
            AddText(tx, ty, tw, 40, TEXT, role, FONT_VALUE, false, HudAlign.UpperLeft, true);
            ty += 40;
            if (reason) AddText(tx, ty, tw, 20, REASON, entry.reason, FONT_HUD, true, HudAlign.MiddleLeft, false);
        }

        /// The short role of a type, for the selection screen and the tooltips.
        private static string RoleOf(string typeId)
        {
            string role;
            return typeId != null && TYPE_ROLES.TryGetValue(typeId, out role) ? role : "";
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

        /// The end screen: a backdrop over everything that takes the pointer, and a centred armour card with the
        /// title, the game time, a table of the players and the "Play again" button.
        private void LayOutEnd(double clientWidth)
        {
            double screenHeight = InputFrame.CLIENT_HEIGHT;
            AddRect(0, 0, clientWidth, screenHeight, END_BACKDROP);
            AddRegion(KEY_PANEL_END, null, 0, 0, clientWidth, screenHeight);

            int players = endNames.Length;
            double cardHeight = END_PAD_Y + END_TITLE_HEIGHT + END_GAP + END_TIME_HEIGHT + END_GAP + END_HEAD_HEIGHT
                + players * END_ROW_HEIGHT + END_GAP + END_BUTTON_MARGIN + END_BUTTON_HEIGHT + END_PAD_Y;
            double cx = clientWidth / 2 - END_CARD_WIDTH / 2;
            double cy = screenHeight / 2 - cardHeight / 2;
            AddSkin(cx - 30, cy - 30, END_CARD_WIDTH + 60, cardHeight + 60, 0x000000C0, HudSkin.Glow);
            AddSkin(cx - 14, cy - 14, END_CARD_WIDTH + 28, cardHeight + 28, METAL, HudSkin.Plate);
            AddSkin(cx, cy, END_CARD_WIDTH, cardHeight, SCREEN, HudSkin.Recess);
            AddRect(cx + 20, cy + 1, END_CARD_WIDTH - 40, 2, endTitleColor);

            double innerX = cx + END_PAD_X;
            double innerWidth = END_CARD_WIDTH - 2 * END_PAD_X;
            double y = cy + END_PAD_Y;
            AddText(innerX, y, innerWidth, END_TITLE_HEIGHT, endTitleColor, endTitle.ToUpperInvariant(), FONT_END_TITLE, true, HudAlign.MiddleCenter, false);
            y += END_TITLE_HEIGHT + END_GAP;
            AddText(innerX, y, innerWidth, END_TIME_HEIGHT, ENGRAVE, endTime, FONT_HUD, false, HudAlign.MiddleCenter, false);
            y += END_TIME_HEIGHT + END_GAP;

            double tableX = clientWidth / 2 - (END_COLUMN_0 + END_COLUMN_1 + END_COLUMN_2) / 2;
            double column1 = tableX + END_COLUMN_0;
            double column2 = column1 + END_COLUMN_1;
            AddText(tableX, y, END_COLUMN_0, END_HEAD_HEIGHT, ENGRAVE, "PLAYER", FONT_LABEL, true, HudAlign.MiddleCenter, false);
            AddText(column1, y, END_COLUMN_1, END_HEAD_HEIGHT, ENGRAVE, "UNITS LEFT", FONT_LABEL, true, HudAlign.MiddleCenter, false);
            AddText(column2, y, END_COLUMN_2, END_HEAD_HEIGHT, ENGRAVE, "STRUCTURES LEFT", FONT_LABEL, true, HudAlign.MiddleCenter, false);
            y += END_HEAD_HEIGHT;
            for (int p = 0; p < players; p++)
            {
                AddText(tableX + END_CELL_PAD, y, END_COLUMN_0 - 2 * END_CELL_PAD, END_ROW_HEIGHT, endColors[p], endNames[p], FONT_VALUE, true, HudAlign.MiddleLeft, false);
                AddText(column1, y, END_COLUMN_1, END_ROW_HEIGHT, TEXT, endUnits[p], FONT_VALUE, false, HudAlign.MiddleCenter, false);
                AddText(column2, y, END_COLUMN_2, END_ROW_HEIGHT, TEXT, endStructures[p], FONT_VALUE, false, HudAlign.MiddleCenter, false);
                y += END_ROW_HEIGHT;
            }
            double buttonY = cy + cardHeight - END_PAD_Y - END_BUTTON_HEIGHT;
            Button(KEY_PLAY_AGAIN, ACTION_NEW_MATCH, clientWidth / 2 - END_BUTTON_WIDTH / 2, buttonY, END_BUTTON_WIDTH, END_BUTTON_HEIGHT, "Play again", false, FONT_END_BUTTON);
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

        /// A rectangle and its border of thickness `thickness`, drawn over the fill as CSS does. Five items.
        private void Panel(double x, double y, double width, double height, uint fill, uint line, double thickness)
        {
            // A dark face with cut corners and a glowing edge (two items); `thickness` thickens the edge when pressed.
            AddSkin(x, y, width, height, fill, HudSkin.Panel);
            AddSkin(x, y, width, height, line, HudSkin.Frame);
            if (thickness > BORDER) AddSkin(x - 4, y - 4, width + 8, height + 8, ACTIVE_GLOW, HudSkin.Glow);
        }

        /// A top bar or end screen button: a machined key and its centred text, and its region. `pressed` is a
        /// state that stays (the shown speed, the pause): the key stays pushed in and its text takes the accent colour.
        private HudRegion Button(string key, string action, double x, double y, double width, double height, string text, bool pressed, int fontSize)
        {
            bool hover = Hovered(x, y, width, height);
            bool down = pressed || (hover && pressedKey == key);
            AddSkin(x, y, width, height, hover ? KEY_HOVER : KEY_FACE, down ? HudSkin.KeyDown : HudSkin.Key);
            if (pressed) AddRect(x + 6, y + height - 4, width - 12, 2, ACCENT);
            AddText(x, y + (down ? 1 : 0), width, height, pressed ? ACCENT : TEXT_BRIGHT, text, fontSize, true, HudAlign.MiddleCenter, false);
            return AddRegion(key, action, x, y, width, height);
        }

        /// A stat: the label (upper case, engraved), then the value. Returns the right edge of the value.
        private double Stat(double x, double centre, string label, double labelWidth, string value, double valueWidth, uint valueColor)
        {
            AddText(x, centre - LABEL_HEIGHT / 2, labelWidth, LABEL_HEIGHT, ENGRAVE, label, FONT_LABEL, true, HudAlign.MiddleLeft, false);
            double valueX = x + labelWidth + STAT_GAP;
            AddText(valueX, centre - VALUE_HEIGHT / 2, valueWidth, VALUE_HEIGHT, valueColor, value, FONT_VALUE, true, HudAlign.MiddleLeft, false);
            return valueX + valueWidth;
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

        private static void Place(HudItem item, double x, double y, double width, double height, uint color)
        {
            item.x = x;
            item.y = y;
            item.width = width;
            item.height = height;
            item.color = color;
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
