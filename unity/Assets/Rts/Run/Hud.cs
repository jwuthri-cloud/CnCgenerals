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
        private const int FONT_HUD = 12;         // .play-hud
        private const int FONT_LABEL = 10;       // .play-label, end table head
        private const int FONT_VALUE = 14;       // .play-value
        private const int FONT_BUTTON = 11;      // .play-button
        private const int FONT_TITLE = 13;       // .play-selection-title
        private const int FONT_HINT = 11;        // .play-hint
        private const int FONT_COMMAND = 10;     // .play-command-label, .play-command-detail
        private const int FONT_SMALL = 9;        // .play-command-reason, .play-command-hotkey
        private const int FONT_END_TITLE = 28;   // .play-end-title
        private const int FONT_END_BUTTON = 13;  // .play-again
        private const int FONT_STATUS = 11;      // #status

        /// A pressed button: the 1 px border plus the 1 px inset ring of play.css.
        private const double PRESSED_BORDER = 2;
        /// Side padding of the end card (play.css: padding 22px 30px).
        private const double END_PAD_X = 30;
        private const int GRID_COLUMN_COUNT = (int)GRID_COLUMNS;

        // Boxes inside a command button, from its top left corner (padding 5 6, border 1, label padding-right 14).
        private const double CELL_LABEL_X = 7, CELL_LABEL_Y = 5, CELL_LABEL_WIDTH = 64, CELL_LABEL_HEIGHT = 26;
        private const double CELL_DETAIL_X = 7, CELL_DETAIL_Y = 31, CELL_DETAIL_WIDTH = 78, CELL_DETAIL_HEIGHT = 13;
        private const double CELL_REASON_X = 6, CELL_REASON_Y = 44, CELL_REASON_WIDTH = 82, CELL_REASON_HEIGHT = 12;
        private const double CELL_HOTKEY_X = 74, CELL_HOTKEY_Y = 4, CELL_HOTKEY_WIDTH = 12, CELL_HOTKEY_HEIGHT = 11;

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
            double side = MinimapSize(clientWidth);
            // hud.ts:72-79.
            if (nowMs - lastRefreshMs >= REFRESH_INTERVAL_MS)
            {
                lastRefreshMs = nowMs;
                Snapshot snapshot = LatestSnapshot();
                RefreshStats(snapshot);
                if (deps.controller != null) RefreshCommands(snapshot);
                raster.Draw((int)Round(side * MINIMAP_RASTER_SCALE), snapshot, deps.sight, deps.camera.ViewCorners());
            }

            // Draw order: top bar, minimap, messages, command bar, end screen (z-index 5 over the command bar),
            // drag box (z-index 15), status (z-index 20).
            frame.count = 0;
            regionCount = 0;
            commandRegionStart = 0;
            commandRegionEnd = 0;
            LayOutTopBar(clientWidth);
            LayOutMinimap(side);
            LayOutMessages(clientWidth);
            if (deps.controller != null) LayOutCommandBar(clientWidth);
            if (endResult != null) LayOutEnd(clientWidth);
            if (dragShown) Panel(dragLeft, dragTop, dragRight - dragLeft, dragBottom - dragTop, DRAG_FILL, DRAG_LINE, BORDER);
            LayOutStatus(clientWidth, statusLine);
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
            int structureRow = controller.selectionKind == "structure" && rows.Length == 1 ? rows[0] : -1;
            panel = rows.Length == 0 ? HudTextModule.EMPTY_PANEL : PanelOf(snapshot, rows, structureRow);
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
            bool producer = false;
            if (structureRow >= 0)
            {
                StructureDef structure = deps.unitTypes[snapshot.typeIndex[structureRow]].structure;
                producer = structure != null && structure.produces.Length > 0;
            }
            return HudTextModule.PanelContent_(summary, producer ? HudModelModule.QueueOf(snapshot, structureRow, deps.unitTypes) : null);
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

        /// top-bar.ts: the stats on the left, the clock in the free space between the groups (justify-content:
        /// space-between), then the speed buttons, the pause button and the frames per second on the right.
        private void LayOutTopBar(double clientWidth)
        {
            double barWidth = clientWidth - 2 * MARGIN;
            Panel(MARGIN, MARGIN, barWidth, TOP_BAR_HEIGHT, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_TOP, null, MARGIN, MARGIN, barWidth, TOP_BAR_HEIGHT);
            double centre = MARGIN + TOP_BAR_HEIGHT / 2;

            double x = MARGIN + BORDER + TOP_PAD_X;
            double leftEnd = x;
            if (deps.viewer != null)
            {
                // top-bar.ts:85-91.
                x = Stat(x, centre, "CREDITS", CREDITS_LABEL, creditsText[0], CREDITS_VALUE, GOLD) + GROUP_GAP;
                leftEnd = Stat(x, centre, "UNITS", UNITS_LABEL, unitsText[0], UNITS_VALUE_VIEWER, TEXT_BRIGHT);
            }
            else
            {
                // top-bar.ts:93-104: per player the name in the team colour, then credits, units and structures.
                for (int p = 0; p < playerCount; p++)
                {
                    if (p > 0) x = leftEnd + GROUP_GAP;
                    AddText(x, centre - VALUE_HEIGHT / 2, PLAYER_NAME_WIDTH, VALUE_HEIGHT, playerColors[p], playerNames[p], FONT_HUD, true, HudAlign.MiddleLeft, false);
                    x += PLAYER_NAME_WIDTH + PLAYER_GAP;
                    x = Stat(x, centre, "CREDITS", CREDITS_LABEL, creditsText[p], CREDITS_VALUE, GOLD) + PLAYER_GAP;
                    x = Stat(x, centre, "UNITS", UNITS_LABEL, unitsText[p], UNITS_VALUE_WATCH, TEXT_BRIGHT) + PLAYER_GAP;
                    leftEnd = Stat(x, centre, "STRUCTURES", STRUCTURES_LABEL, structuresText[p], STRUCTURES_VALUE, TEXT_BRIGHT);
                }
            }

            double fpsX = clientWidth - MARGIN - BORDER - TOP_PAD_X - (FPS_LABEL + STAT_GAP + FPS_VALUE);
            double pauseX = fpsX - GROUP_GAP - PAUSE_BUTTON_WIDTH;
            double rightStart = pauseX;
            for (int i = 0; i < speeds.Length; i++) rightStart -= SpeedButtonWidth(speeds[i]) + SPEED_GAP;

            double clockWidth = TIME_LABEL + STAT_GAP + TIME_VALUE;
            Stat(leftEnd + (rightStart - leftEnd - clockWidth) / 2, centre, "TIME", TIME_LABEL, clockText, TIME_VALUE, TEXT_BRIGHT);

            // top-bar.ts:76: a speed button is pressed when its speed is the view's speed.
            double buttonTop = centre - BUTTON_HEIGHT / 2;
            int shownSpeed = deps.view.speed;
            double speedX = rightStart;
            for (int i = 0; i < speeds.Length; i++)
            {
                double width = SpeedButtonWidth(speeds[i]);
                HudRegion region = Button(speedKeys[i], ACTION_SPEED, speedX, buttonTop, width, BUTTON_HEIGHT, speedTexts[i], speeds[i] == shownSpeed, FONT_BUTTON);
                region.speed = speeds[i];
                speedX += width + SPEED_GAP;
            }
            // top-bar.ts:62-66: "Resume" and pressed while paused.
            bool paused = deps.paused();
            Button(KEY_PAUSE, ACTION_PAUSE, pauseX, buttonTop, PAUSE_BUTTON_WIDTH, BUTTON_HEIGHT, paused ? "Resume" : "Pause", paused, FONT_BUTTON);
            Stat(fpsX, centre, "FPS", FPS_LABEL, fpsText, FPS_VALUE, TEXT_BRIGHT);
        }

        private static double SpeedButtonWidth(int speed)
        {
            return speed == ProtocolModule.SPEED_MAX ? MAX_BUTTON_WIDTH : SPEED_BUTTON_WIDTH;
        }

        /// The minimap panel at the bottom left and its picture.
        private void LayOutMinimap(double side)
        {
            double outer = side + 2 * (MINIMAP_PAD + BORDER);
            double panelY = InputFrame.CLIENT_HEIGHT - MARGIN - outer;
            Panel(MARGIN, panelY, outer, outer, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_MINIMAP, null, MARGIN, panelY, outer, outer);
            minimapX = MARGIN + BORDER + MINIMAP_PAD;
            minimapY = InputFrame.CLIENT_HEIGHT - MARGIN - BORDER - MINIMAP_PAD - side;
            minimapLayout.size = side;
            AddImage(minimapX, minimapY, side, side, MINIMAP_IMAGE);
            AddRegion(KEY_MINIMAP, ACTION_MINIMAP, minimapX, minimapY, side, side);
        }

        /// messages.ts: one centred line per notice, in the order of first show. They do not take the pointer.
        private void LayOutMessages(double clientWidth)
        {
            double x = clientWidth / 2 - MESSAGE_WIDTH / 2;
            for (int i = 0; i < messages.count; i++)
            {
                double y = TOP_BAR_BOTTOM + MESSAGE_TOP_OFFSET + i * (MESSAGE_HEIGHT + MESSAGE_GAP);
                Panel(x, y, MESSAGE_WIDTH, MESSAGE_HEIGHT, PANEL_BG, MESSAGE_LINE, BORDER);
                AddText(x, y, MESSAGE_WIDTH, MESSAGE_HEIGHT, TEXT_BRIGHT, messages.TextAt(i), FONT_HUD, true, HudAlign.MiddleCenter, false);
            }
        }

        /// The command bar at the bottom right: the selection panel, then the grid of three columns.
        private void LayOutCommandBar(double clientWidth)
        {
            int entryCount = shownEntries.Count;
            int gridRows = (entryCount + GRID_COLUMN_COUNT - 1) / GRID_COLUMN_COUNT;
            double rowsHeight = gridRows == 0 ? 0 : gridRows * CELL_HEIGHT + (gridRows - 1) * CELL_GAP;
            List<PanelLine> lines = panel.lines;
            double linesHeight = 0;
            for (int i = 0; i < lines.Count; i++) linesHeight += LineHeight(lines[i]) + (i > 0 ? LINE_GAP : 0);
            double inset = BORDER + SELECTION_PAD_Y;
            // The hint is hidden when empty (play.css: .play-hint:empty), so it takes no room then.
            double natural = inset + TITLE_HEIGHT + SELECTION_GAP + linesHeight + (hint.Length > 0 ? SELECTION_GAP + HINT_HEIGHT : 0) + inset;
            double lineHeight = Max(SELECTION_MIN_HEIGHT, Max(natural, rowsHeight));

            double edge = BORDER + COMMAND_PAD;
            double columnsWidth = GRID_COLUMNS * CELL_WIDTH + (GRID_COLUMNS - 1) * CELL_GAP;
            double barWidth = 2 * edge + SELECTION_WIDTH + COMMAND_GAP + columnsWidth;
            double barHeight = lineHeight + 2 * edge;
            double x0 = clientWidth - MARGIN - barWidth;
            double y0 = InputFrame.CLIENT_HEIGHT - MARGIN - barHeight;
            commandRegionStart = regionCount;
            Panel(x0, y0, barWidth, barHeight, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_COMMAND, null, x0, y0, barWidth, barHeight);

            double sx = x0 + edge;
            double sy = y0 + edge;
            Panel(sx, sy, SELECTION_WIDTH, lineHeight, SELECTION_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_SELECTION, null, sx, sy, SELECTION_WIDTH, lineHeight);
            double ix = sx + BORDER + SELECTION_PAD_X;
            double innerWidth = SELECTION_WIDTH - 2 * (BORDER + SELECTION_PAD_X);
            AddText(ix, sy + inset, innerWidth, TITLE_HEIGHT, TEXT_BRIGHT, panel.title, FONT_TITLE, true, HudAlign.MiddleLeft, false);
            double ly = sy + inset + TITLE_HEIGHT + SELECTION_GAP;
            for (int i = 0; i < lines.Count; i++)
            {
                PanelLine line = lines[i];
                AddText(ix, ly, innerWidth, LINE_TEXT_HEIGHT, TEXT, line.label, FONT_HUD, false, HudAlign.MiddleLeft, false);
                AddText(ix, ly, innerWidth, LINE_TEXT_HEIGHT, DIM, line.value, FONT_HUD, false, HudAlign.MiddleRight, false);
                if (line.bar != null)
                {
                    double fill = line.bar.Value;
                    if (!(fill >= 0 && fill <= 1)) throw new SimException("match HUD: the bar of line " + line.key + " must be 0 to 1, got " + fill);
                    double barY = ly + LINE_TEXT_HEIGHT + BAR_GAP;
                    AddRect(ix, barY, innerWidth, BAR_HEIGHT, BAR_TRACK);
                    AddRect(ix, barY, innerWidth * fill, BAR_HEIGHT, BarColor(line));
                }
                ly += LineHeight(line) + LINE_GAP;
            }
            // The hint sits at the bottom (margin-top: auto). The item stays when the hint is empty.
            AddText(ix, sy + lineHeight - inset - HINT_HEIGHT, innerWidth, HINT_HEIGHT, DIM, hint, FONT_HINT, false, HudAlign.LowerLeft, true);

            gridX = sx + SELECTION_WIDTH + COMMAND_GAP;
            gridY = sy;
            gridWidth = columnsWidth;
            gridHeight = rowsHeight;
            for (int i = 0; i < entryCount; i++)
            {
                double bx = gridX + (i % GRID_COLUMN_COUNT) * (CELL_WIDTH + CELL_GAP);
                double by = gridY + (i / GRID_COLUMN_COUNT) * (CELL_HEIGHT + CELL_GAP);
                CommandButton(shownEntries[i], bx, by);
            }
            commandRegionEnd = regionCount;
        }

        private static double LineHeight(PanelLine line)
        {
            return LINE_TEXT_HEIGHT + (line.bar != null ? BAR_GAP + BAR_HEIGHT : 0);
        }

        private static uint BarColor(PanelLine line)
        {
            switch (line.barKind)
            {
                case "health": return GREEN;
                case "progress": return GOLD;
                default: throw new SimException("match HUD: unknown bar kind " + (line.barKind ?? "null") + " of line " + line.key);
            }
        }

        /// One grid button, always nine items. A disabled button that is not active fades to 55 % (play.css).
        private void CommandButton(GridEntry entry, double bx, double by)
        {
            int percent = !entry.enabled && !entry.active ? DISABLED_PERCENT : 100;
            Panel(bx, by, CELL_WIDTH, CELL_HEIGHT, Fade(BUTTON_BG, percent), Fade(entry.active ? BLUE : PANEL_LINE, percent), entry.active ? PRESSED_BORDER : BORDER);
            AddText(bx + CELL_LABEL_X, by + CELL_LABEL_Y, CELL_LABEL_WIDTH, CELL_LABEL_HEIGHT, Fade(TEXT_BRIGHT, percent), entry.label, FONT_COMMAND, true, HudAlign.UpperLeft, true);
            AddText(bx + CELL_DETAIL_X, by + CELL_DETAIL_Y, CELL_DETAIL_WIDTH, CELL_DETAIL_HEIGHT, Fade(GOLD, percent), entry.detail ?? "", FONT_COMMAND, false, HudAlign.MiddleLeft, false);
            AddText(bx + CELL_REASON_X, by + CELL_REASON_Y, CELL_REASON_WIDTH, CELL_REASON_HEIGHT, Fade(REASON, percent), entry.reason ?? "", FONT_SMALL, false, HudAlign.MiddleLeft, false);
            AddText(bx + CELL_HOTKEY_X, by + CELL_HOTKEY_Y, CELL_HOTKEY_WIDTH, CELL_HOTKEY_HEIGHT, Fade(DIM, percent), entry.hotkey ?? "", FONT_SMALL, false, HudAlign.UpperRight, false);
            HudRegion region = AddRegion(entry.key, entry.action, bx, by, CELL_WIDTH, CELL_HEIGHT);
            region.enabled = entry.enabled;
            region.typeId = entry.typeId;
        }

        /// end-screen.ts: a backdrop over everything that takes the pointer, and a centred card with the title, the
        /// game time, a table of the players and the "Play again" button.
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
            Panel(cx, cy, END_CARD_WIDTH, cardHeight, PANEL_BG, PANEL_LINE, BORDER);

            double innerX = cx + END_PAD_X;
            double innerWidth = END_CARD_WIDTH - 2 * END_PAD_X;
            double y = cy + END_PAD_Y;
            AddText(innerX, y, innerWidth, END_TITLE_HEIGHT, endTitleColor, endTitle, FONT_END_TITLE, true, HudAlign.MiddleCenter, false);
            y += END_TITLE_HEIGHT + END_GAP;
            AddText(innerX, y, innerWidth, END_TIME_HEIGHT, DIM, endTime, FONT_HUD, false, HudAlign.MiddleCenter, false);
            y += END_TIME_HEIGHT + END_GAP;

            double tableX = clientWidth / 2 - (END_COLUMN_0 + END_COLUMN_1 + END_COLUMN_2) / 2;
            double column1 = tableX + END_COLUMN_0;
            double column2 = column1 + END_COLUMN_1;
            AddText(tableX, y, END_COLUMN_0, END_HEAD_HEIGHT, DIM, "PLAYER", FONT_LABEL, false, HudAlign.MiddleCenter, false);
            AddText(column1, y, END_COLUMN_1, END_HEAD_HEIGHT, DIM, "UNITS LEFT", FONT_LABEL, false, HudAlign.MiddleCenter, false);
            AddText(column2, y, END_COLUMN_2, END_HEAD_HEIGHT, DIM, "STRUCTURES LEFT", FONT_LABEL, false, HudAlign.MiddleCenter, false);
            y += END_HEAD_HEIGHT;
            for (int p = 0; p < players; p++)
            {
                AddText(tableX + END_CELL_PAD, y, END_COLUMN_0 - 2 * END_CELL_PAD, END_ROW_HEIGHT, endColors[p], endNames[p], FONT_HUD, true, HudAlign.MiddleLeft, false);
                AddText(column1, y, END_COLUMN_1, END_ROW_HEIGHT, TEXT, endUnits[p], FONT_HUD, false, HudAlign.MiddleCenter, false);
                AddText(column2, y, END_COLUMN_2, END_ROW_HEIGHT, TEXT, endStructures[p], FONT_HUD, false, HudAlign.MiddleCenter, false);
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
            double top = TOP_BAR_BOTTOM + STATUS_TOP_OFFSET;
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
            double side = Max(0, height - 2 * thickness);
            AddRect(x, y, width, height, fill);
            AddRect(x, y, width, thickness, line);
            AddRect(x, y + height - thickness, width, thickness, line);
            AddRect(x, y + thickness, thickness, side, line);
            AddRect(x + width - thickness, y + thickness, thickness, side, line);
        }

        /// A top bar or end screen button: a panel and its centred text (six items), and its region.
        private HudRegion Button(string key, string action, double x, double y, double width, double height, string text, bool pressed, int fontSize)
        {
            Panel(x, y, width, height, BUTTON_BG, pressed ? BLUE : PANEL_LINE, pressed ? PRESSED_BORDER : BORDER);
            AddText(x, y, width, height, pressed ? WHITE : TEXT, text, fontSize, false, HudAlign.MiddleCenter, false);
            return AddRegion(key, action, x, y, width, height);
        }

        /// A stat of the top bar: the label (upper case), then the value. Returns the right edge of the value.
        private double Stat(double x, double centre, string label, double labelWidth, string value, double valueWidth, uint valueColor)
        {
            AddText(x, centre - LABEL_HEIGHT / 2, labelWidth, LABEL_HEIGHT, DIM, label, FONT_LABEL, false, HudAlign.MiddleLeft, false);
            double valueX = x + labelWidth + STAT_GAP;
            AddText(valueX, centre - VALUE_HEIGHT / 2, valueWidth, VALUE_HEIGHT, valueColor, value, FONT_VALUE, true, HudAlign.MiddleLeft, false);
            return valueX + valueWidth;
        }

        private void AddRect(double x, double y, double width, double height, uint color)
        {
            HudItem item = NextItem();
            item.kind = HudItemKind.Rect;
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
            Place(item, x, y, width, height, color);
            item.text = text;
            item.fontSize = fontSize;
            item.bold = bold;
            item.align = align;
            item.wrap = wrap;
            item.image = null;
        }

        private void AddImage(double x, double y, double width, double height, string image)
        {
            HudItem item = NextItem();
            item.kind = HudItemKind.Image;
            Place(item, x, y, width, height, WHITE);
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
