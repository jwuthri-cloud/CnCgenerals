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
        private const int FONT_CLOCK = 18;
        private const int FONT_PANEL_TITLE = 20;
        private const int FONT_TINY = 8;
        private const double PANEL_BAR_HEIGHT = 8;
        private const double INFO_MAX_WIDTH = 560;
        private const double UNIT_CELL = 46, UNIT_CELL_GAP = 4;
        private const uint EMPTY_SLOT = 0x0D1B2CFF, EMPTY_SLOT_LINE = 0x46C8FF30;
        /// MatchApp's status while the match runs: the line shows only for the end or an error.
        private const string STATUS_ERROR = "ERROR";
        /// The image of an "icon:<typeId>" item: a picture of the type's model, made by the display driver.
        public const string ICON_PREFIX = "icon:";
        private const string KEY_PANEL_CONSOLE = "panel:console";

        /// A pressed button: the 1 px border plus the 1 px inset ring of play.css.
        private const double PRESSED_BORDER = 2;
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

        /// The top: game controls on the left (speeds, pause, frames per second), the clock in the middle, the
        /// resources on the right (per player in watch mode).
        private void LayOutTopBar(double clientWidth)
        {
            double y = MARGIN;
            double h = TOP_PANEL_HEIGHT;
            double centre = y + h / 2;
            double buttonTop = centre - BUTTON_HEIGHT / 2;

            // Left: the game controls.
            double controlsWidth = 12 + PAUSE_BUTTON_WIDTH + GROUP_GAP + FPS_LABEL + STAT_GAP + FPS_VALUE + 12;
            for (int i = 0; i < speeds.Length; i++) controlsWidth += SpeedButtonWidth(speeds[i]) + SPEED_GAP;
            Panel(MARGIN, y, controlsWidth, h, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_TOP, null, MARGIN, y, controlsWidth, h);
            int shownSpeed = deps.view.speed;
            double x = MARGIN + 12;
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
            Panel(clockX, y, CLOCK_WIDTH, h, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_TOP, null, clockX, y, CLOCK_WIDTH, h);
            AddText(clockX, y, CLOCK_WIDTH, h, TEXT_BRIGHT, clockText, FONT_CLOCK, true, HudAlign.MiddleCenter, false);

            // Right: the resources.
            double statsWidth;
            if (deps.viewer != null)
            {
                statsWidth = 14 + CREDITS_LABEL + STAT_GAP + CREDITS_VALUE + GROUP_GAP + UNITS_LABEL + STAT_GAP + UNITS_VALUE_VIEWER + 14;
            }
            else
            {
                double perPlayer = PLAYER_NAME_WIDTH + PLAYER_GAP + CREDITS_LABEL + STAT_GAP + CREDITS_VALUE + PLAYER_GAP
                    + UNITS_LABEL + STAT_GAP + UNITS_VALUE_WATCH + PLAYER_GAP + STRUCTURES_LABEL + STAT_GAP + STRUCTURES_VALUE;
                statsWidth = 14 + playerCount * perPlayer + (playerCount - 1) * GROUP_GAP + 14;
            }
            double statsX = clientWidth - MARGIN - statsWidth;
            Panel(statsX, y, statsWidth, h, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_TOP, null, statsX, y, statsWidth, h);
            x = statsX + 14;
            if (deps.viewer != null)
            {
                x = Stat(x, centre, "CREDITS", CREDITS_LABEL, creditsText[0], CREDITS_VALUE, GOLD) + GROUP_GAP;
                Stat(x, centre, "UNITS", UNITS_LABEL, unitsText[0], UNITS_VALUE_VIEWER, TEXT_BRIGHT);
            }
            else
            {
                for (int p = 0; p < playerCount; p++)
                {
                    if (p > 0) x += GROUP_GAP;
                    AddText(x, centre - VALUE_HEIGHT / 2, PLAYER_NAME_WIDTH, VALUE_HEIGHT, playerColors[p], playerNames[p], FONT_HUD, true, HudAlign.MiddleLeft, false);
                    x += PLAYER_NAME_WIDTH + PLAYER_GAP;
                    x = Stat(x, centre, "CREDITS", CREDITS_LABEL, creditsText[p], CREDITS_VALUE, GOLD) + PLAYER_GAP;
                    x = Stat(x, centre, "UNITS", UNITS_LABEL, unitsText[p], UNITS_VALUE_WATCH, TEXT_BRIGHT) + PLAYER_GAP;
                    x = Stat(x, centre, "STRUCTURES", STRUCTURES_LABEL, structuresText[p], STRUCTURES_VALUE, TEXT_BRIGHT);
                }
            }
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

        /// The console across the bottom of the screen, with a light along its top edge. It takes the pointer.
        private void LayOutConsole(double clientWidth)
        {
            double top = ConsoleTop();
            AddSkin(0, top - 14, clientWidth, 28, HOVER_GLOW, HudSkin.Glow);
            AddSkin(0, top, clientWidth, CONSOLE_HEIGHT, CONSOLE_BG, HudSkin.Panel);
            AddRect(0, top, clientWidth, CONSOLE_TRIM_HEIGHT, CONSOLE_TRIM);
            AddRegion(KEY_PANEL_CONSOLE, null, 0, top, clientWidth, CONSOLE_HEIGHT);
        }

        /// The minimap at the left of the console.
        private void LayOutMinimap(double side)
        {
            double outer = side + 2 * (MINIMAP_PAD + BORDER);
            double panelX = CONSOLE_PAD;
            double panelY = ConsoleTop() + (CONSOLE_HEIGHT - outer) / 2;
            Panel(panelX, panelY, outer, outer, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_MINIMAP, null, panelX, panelY, outer, outer);
            minimapX = panelX + BORDER + MINIMAP_PAD;
            minimapY = panelY + BORDER + MINIMAP_PAD;
            minimapLayout.size = side;
            AddImage(minimapX, minimapY, side, side, MINIMAP_IMAGE, WHITE);
            AddRegion(KEY_MINIMAP, ACTION_MINIMAP, minimapX, minimapY, side, side);
        }

        /// The notices: a feed above the console, the newest at the bottom. They do not take the pointer.
        private void LayOutMessages(double clientWidth)
        {
            double x = CONSOLE_PAD + MinimapOuter() + CONSOLE_GAP;
            for (int i = 0; i < messages.count; i++)
            {
                double y = ConsoleTop() - 16 - (messages.count - i) * (FEED_HEIGHT + FEED_GAP);
                Panel(x, y, FEED_WIDTH, FEED_HEIGHT, PANEL_BG, MESSAGE_LINE, BORDER);
                AddText(x + 12, y, FEED_WIDTH - 24, FEED_HEIGHT, TEXT_BRIGHT, messages.TextAt(i), FONT_HUD, true, HudAlign.MiddleLeft, false);
            }
        }

        private static double MinimapOuter()
        {
            return MINIMAP_SIDE + 2 * (MINIMAP_PAD + BORDER);
        }

        /// The selection in the middle of the console (a picture of the first type, the title, the lines with their
        /// bars, the hint) and the command card at its right (CARD_COLUMNS square buttons per row).
        private void LayOutCommandBar(double clientWidth)
        {
            double top = ConsoleTop();
            int entryCount = shownEntries.Count;
            int columns = (int)CARD_COLUMNS;
            int gridRows = (entryCount + columns - 1) / columns;
            double cardWidth = 2 * CARD_PAD + CARD_COLUMNS * CARD_CELL + (CARD_COLUMNS - 1) * CARD_GAP;
            double cardHeight = 2 * CARD_PAD + CARD_ROWS * CARD_CELL + (CARD_ROWS - 1) * CARD_GAP;
            double cardX = clientWidth - CONSOLE_PAD - cardWidth;
            double cardY = top + (CONSOLE_HEIGHT - cardHeight) / 2;
            commandRegionStart = regionCount;
            Panel(cardX, cardY, cardWidth, cardHeight, PANEL_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_COMMAND, null, cardX, cardY, cardWidth, cardHeight);

            // The selection.
            double sx = CONSOLE_PAD + MinimapOuter() + CONSOLE_GAP;
            double sy = top + 12;
            double sw = Max(0, cardX - CONSOLE_GAP - sx);
            double sh = CONSOLE_HEIGHT - 24;
            Panel(sx, sy, sw, sh, SELECTION_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_SELECTION, null, sx, sy, sw, sh);
            double px = sx + SELECTION_TEXT_PAD;
            double py = sy + (sh - PORTRAIT_SIDE) / 2;
            AddSkin(px, py, PORTRAIT_SIDE, PORTRAIT_SIDE, PORTRAIT_BG, HudSkin.Panel);
            if (panel.typeIndex >= 0 && panel.typeIndex < deps.unitTypes.Length)
            {
                AddImage(px + 4, py + 4, PORTRAIT_SIDE - 8, PORTRAIT_SIDE - 8, ICON_PREFIX + deps.unitTypes[panel.typeIndex].id, WHITE);
            }
            AddSkin(px, py, PORTRAIT_SIDE, PORTRAIT_SIDE, PANEL_LINE, HudSkin.Frame);

            double ix = px + PORTRAIT_SIDE + PORTRAIT_GAP;
            double innerWidth = Max(0, Min(INFO_MAX_WIDTH, sx + sw - SELECTION_TEXT_PAD - ix));
            double ly = sy + 14;
            AddText(ix, ly, innerWidth, 28, TEXT_BRIGHT, panel.title, FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
            ly += 28 + 10;
            List<PanelLine> lines = panel.lines;
            if (selectedTypes.Count > 1)
            {
                SelectionGrid(ix, ly, Max(0, sx + sw - SELECTION_TEXT_PAD - ix), sy + sh - 12 - ly, lines);
                lines = NO_LINES;
            }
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
                    AddRect(ix, barY, innerWidth, PANEL_BAR_HEIGHT, BAR_TRACK);
                    AddSkin(ix, barY, innerWidth * fill, PANEL_BAR_HEIGHT, BarColor(line), HudSkin.Bar);
                    ly += BAR_GAP + PANEL_BAR_HEIGHT;
                }
                ly += LINE_TEXT_HEIGHT + LINE_GAP + 2;
            }
            AddText(ix, sy + sh - 12 - HINT_HEIGHT, innerWidth, HINT_HEIGHT, DIM, hint, FONT_HINT, false, HudAlign.LowerLeft, true);

            // The command card.
            gridX = cardX + CARD_PAD;
            gridY = cardY + CARD_PAD;
            gridWidth = CARD_COLUMNS * CARD_CELL + (CARD_COLUMNS - 1) * CARD_GAP;
            gridHeight = gridRows == 0 ? 0 : gridRows * CARD_CELL + (gridRows - 1) * CARD_GAP;
            // The empty slots of the card, dim, so the grid reads as a grid.
            int slotCount = (int)(CARD_COLUMNS * CARD_ROWS);
            for (int i = entryCount; i < slotCount; i++)
            {
                double ex = gridX + (i % columns) * (CARD_CELL + CARD_GAP);
                double ey = gridY + (i / columns) * (CARD_CELL + CARD_GAP);
                AddSkin(ex, ey, CARD_CELL, CARD_CELL, EMPTY_SLOT, HudSkin.Button);
                AddSkin(ex, ey, CARD_CELL, CARD_CELL, EMPTY_SLOT_LINE, HudSkin.Frame);
            }
            for (int i = 0; i < entryCount; i++)
            {
                double bx = gridX + (i % columns) * (CARD_CELL + CARD_GAP);
                double by = gridY + (i / columns) * (CARD_CELL + CARD_GAP);
                CommandButton(shownEntries[i], bx, by);
            }
            commandRegionEnd = regionCount;
        }

        /// Watch mode: the console shows one column per player (name, credits, units, structures).
        private void LayOutObserver(double clientWidth)
        {
            double top = ConsoleTop();
            double sx = CONSOLE_PAD + MinimapOuter() + CONSOLE_GAP;
            double sy = top + 12;
            double sw = Max(0, clientWidth - CONSOLE_PAD - sx);
            double sh = CONSOLE_HEIGHT - 24;
            Panel(sx, sy, sw, sh, SELECTION_BG, PANEL_LINE, BORDER);
            AddRegion(KEY_PANEL_SELECTION, null, sx, sy, sw, sh);
            AddText(sx + 20, sy + 12, 300, 28, DIM, "OBSERVER", FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
            double column = Min(360, (sw - 40) / Max(1, playerCount));
            for (int p = 0; p < playerCount; p++)
            {
                double cx = sx + 20 + p * column;
                double cy = sy + 56;
                AddRect(cx, cy, 4, 120, playerColors[p]);
                AddText(cx + 16, cy, column - 30, 30, playerColors[p], playerNames[p].ToUpperInvariant(), FONT_PANEL_TITLE, true, HudAlign.MiddleLeft, false);
                Stat(cx + 16, cy + 50, "CREDITS", CREDITS_LABEL + 20, creditsText[p], CREDITS_VALUE + 20, GOLD);
                Stat(cx + 16, cy + 76, "UNITS", CREDITS_LABEL + 20, unitsText[p], CREDITS_VALUE + 20, TEXT_BRIGHT);
                Stat(cx + 16, cy + 102, "STRUCTURES", CREDITS_LABEL + 20, structuresText[p], CREDITS_VALUE + 20, TEXT_BRIGHT);
            }
        }

        private static readonly List<PanelLine> NO_LINES = new List<PanelLine>();

        /// Several units selected: one tab per type (the group lines, "3 x Rifleman"), then one small picture per unit,
        /// framed and underlined in the colour of its health. Past three rows, a "+N" cell.
        private void SelectionGrid(double x, double y, double width, double height, List<PanelLine> groupLines)
        {
            double tabX = x;
            for (int i = 0; i < groupLines.Count; i++)
            {
                double tabWidth = 18 + 6.5 * groupLines[i].label.Length;
                if (tabX + tabWidth > x + width) break;
                AddSkin(tabX, y, tabWidth, 22, i == 0 ? 0x1F5A9CFFu : BUTTON_BG, HudSkin.Button);
                AddSkin(tabX, y, tabWidth, 22, i == 0 ? BLUE : PANEL_LINE, HudSkin.Frame);
                AddText(tabX, y, tabWidth, 22, i == 0 ? WHITE : TEXT, groupLines[i].label, FONT_HUD, true, HudAlign.MiddleCenter, false);
                tabX += tabWidth + 6;
            }
            double gridTop = y + 30;
            int columns = (int)Max(1, Floor((width + UNIT_CELL_GAP) / (UNIT_CELL + UNIT_CELL_GAP)));
            int rows = (int)Max(1, Floor((height - 30 + UNIT_CELL_GAP) / (UNIT_CELL + UNIT_CELL_GAP)));
            int room = columns * rows;
            int count = selectedTypes.Count;
            int shown = count <= room ? count : room - 1;
            for (int i = 0; i < shown; i++)
            {
                double cx = x + (i % columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double cy = gridTop + (i / columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double health = selectedHealth[i];
                uint healthColor = health > 0.6 ? GREEN : health > 0.3 ? GOLD : RED;
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, BUTTON_BG, HudSkin.Button);
                AddImage(cx + 2, cy + 2, UNIT_CELL - 4, UNIT_CELL - 4, ICON_PREFIX + deps.unitTypes[selectedTypes[i]].id, WHITE);
                AddRect(cx + 3, cy + UNIT_CELL - 6, (UNIT_CELL - 6) * health, 3, healthColor);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, Fade(healthColor, 75), HudSkin.Frame);
            }
            if (shown < count)
            {
                double cx = x + (shown % columns) * (UNIT_CELL + UNIT_CELL_GAP);
                double cy = gridTop + (shown / columns) * (UNIT_CELL + UNIT_CELL_GAP);
                AddSkin(cx, cy, UNIT_CELL, UNIT_CELL, EMPTY_SLOT, HudSkin.Button);
                AddText(cx, cy, UNIT_CELL, UNIT_CELL, TEXT_BRIGHT, "+" + (count - shown).ToString(CultureInfo.InvariantCulture), FONT_VALUE, true, HudAlign.MiddleCenter, false);
            }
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

        /// One square button of the command card: a glassy face, the picture of its type (or its label), the cost,
        /// the hotkey in a badge, the reason when disabled, a glow when the pointer is on it or it is active.
        private void CommandButton(GridEntry entry, double bx, double by)
        {
            double c = CARD_CELL;
            int percent = !entry.enabled && !entry.active ? DISABLED_PERCENT : 100;
            AddSkin(bx, by, c, c, Fade(BUTTON_BG, percent), HudSkin.Button);
            if (entry.typeId != null)
            {
                AddImage(bx + 3, by + 3, c - 6, c - 6, ICON_PREFIX + entry.typeId, entry.enabled ? WHITE : Fade(0x9AA7B4FFu, 70));
                AddRect(bx + 1, by + c - 17, c - 2, 16, HOTKEY_BG);
                AddText(bx + 4, by + c - 17, c - 8, 16, Fade(TEXT_BRIGHT, percent), entry.label, FONT_SMALL, true, HudAlign.MiddleLeft, false);
                if (entry.detail != null)
                {
                    AddText(bx + 4, by + 2, c - 22, 13, Fade(GOLD, percent), CostOf(entry.detail), FONT_COMMAND, true, HudAlign.UpperLeft, false);
                }
            }
            else
            {
                AddText(bx + 3, by + 3, c - 6, c - 6, Fade(TEXT_BRIGHT, percent), entry.label, FONT_COMMAND, true, HudAlign.MiddleCenter, true);
            }
            if (entry.hotkey != null)
            {
                AddRect(bx + c - 16, by + 2, 14, 14, HOTKEY_BG);
                AddText(bx + c - 16, by + 2, 14, 14, Fade(TEXT_BRIGHT, percent), entry.hotkey, FONT_SMALL, true, HudAlign.MiddleCenter, false);
            }
            if (!entry.enabled && !string.IsNullOrEmpty(entry.reason))
            {
                AddText(bx + 3, by + 16, c - 6, c - 34, REASON, entry.reason, FONT_TINY, true, HudAlign.MiddleCenter, true);
            }
            if (entry.active) AddSkin(bx - 6, by - 6, c + 12, c + 12, ACTIVE_GLOW, HudSkin.Glow);
            else if (entry.enabled && Hovered(bx, by, c, c)) AddSkin(bx - 6, by - 6, c + 12, c + 12, HOVER_GLOW, HudSkin.Glow);
            AddSkin(bx, by, c, c, Fade(entry.active ? BLUE : PANEL_LINE, percent), HudSkin.Frame);
            HudRegion region = AddRegion(entry.key, entry.action, bx, by, c, c);
            region.enabled = entry.enabled;
            region.typeId = entry.typeId;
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

        /// The end screen: a backdrop over everything that takes the pointer, and a centred card with the title, the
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
            AddSkin(cx - 24, cy - 24, END_CARD_WIDTH + 48, cardHeight + 48, HOVER_GLOW, HudSkin.Glow);
            Panel(cx, cy, END_CARD_WIDTH, cardHeight, PANEL_BG, PANEL_LINE, BORDER);

            double innerX = cx + END_PAD_X;
            double innerWidth = END_CARD_WIDTH - 2 * END_PAD_X;
            double y = cy + END_PAD_Y;
            AddText(innerX, y, innerWidth, END_TITLE_HEIGHT, endTitleColor, endTitle.ToUpperInvariant(), FONT_END_TITLE, true, HudAlign.MiddleCenter, false);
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

        /// A top bar or end screen button: a panel and its centred text (six items), and its region.
        private HudRegion Button(string key, string action, double x, double y, double width, double height, string text, bool pressed, int fontSize)
        {
            AddSkin(x, y, width, height, pressed ? 0x1F5A9CFFu : BUTTON_BG, HudSkin.Button);
            if (Hovered(x, y, width, height)) AddSkin(x - 4, y - 4, width + 8, height + 8, HOVER_GLOW, HudSkin.Glow);
            AddSkin(x, y, width, height, pressed ? BLUE : PANEL_LINE, HudSkin.Frame);
            AddText(x, y, width, height, pressed ? WHITE : TEXT, text, fontSize, true, HudAlign.MiddleCenter, false);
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
            AddSkin(x, y, width, height, color, HudSkin.Flat);
        }

        private void AddSkin(double x, double y, double width, double height, uint color, HudSkin skin)
        {
            HudItem item = NextItem();
            item.kind = HudItemKind.Rect;
            item.skin = skin;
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
