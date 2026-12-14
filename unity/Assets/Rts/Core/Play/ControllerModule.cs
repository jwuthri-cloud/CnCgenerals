// Port of src/play/controller.ts (docs/unity/port-conventions.md).
// Selection, modes and orders of the human player (play-spec section 9). It reads the latest
// snapshot through the view and sends intents; it never reads the DOM.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Play.ConvertModule;
using static Rts.Play.HudModelModule;

namespace Rts.Play
{
    public static class ControllerModule
    {
        // internal, not private: class Controller (same file, another class) reads them as ControllerModule.X.
        internal const int GROUP_COUNT = 9;
        /// The placement probe is repeated after this many ticks, because credits and units change.
        internal const int PROBE_REFRESH_TICKS = 6;
        // TS: readonly BuildRefusal[]; the texts of the BuildRefusal union (Sim/TypesModule.cs comment), in that order.
        internal static readonly string[] BUILD_REFUSALS = { "defeated", "not-buildable", "limit", "requires", "credits", "placement" };
        // TS: Object.freeze({ kind: 'idle' }). One shared instance (no freeze in C#): nobody may change its fields.
        internal static readonly Mode IDLE = new Mode { kind = "idle" };
        /// A right-click this close (world units, from the point's centre) to a capture point orders a capture.
        internal const double POINT_PICK_RADIUS = 1;

        // TS: a.length === b.length && a.every((ref, i) => ...).
        internal static bool SameRefs(IList<EntityRef> a, IList<EntityRef> b)
        {
            if (a.Count != b.Count) return false;
            for (int i = 0; i < a.Count; i++)
            {
                if (!(a[i].id == b[i].id && a[i].serial == b[i].serial)) return false;
            }
            return true;
        }

        // TS: list.some(...).
        internal static bool ContainsRef(IList<EntityRef> list, EntityRef ref_) // ref_: TS `ref` (C# keyword)
        {
            for (int i = 0; i < list.Count; i++)
            {
                EntityRef entry = list[i];
                if (entry.id == ref_.id && entry.serial == ref_.serial) return true;
            }
            return false;
        }

        /// New EntityRef objects: an intent and the stored selection never share the caller's array or objects.
        internal static EntityRef[] CopyRefs(IList<EntityRef> refs)
        {
            EntityRef[] copy = new EntityRef[refs.Count];
            for (int i = 0; i < refs.Count; i++)
            {
                EntityRef ref_ = refs[i];
                copy[i] = new EntityRef { id = ref_.id, serial = ref_.serial };
            }
            return copy;
        }

        /// A unit order mode: attack-move, patrol, guard or force-fire.
        public static bool IsUnitMode(Mode mode)
        {
            return mode.kind == "attackMove" || mode.kind == "patrol" || mode.kind == "guard" || mode.kind == "forceFire";
        }

        /// Returns group - 1. JS: Number.isInteger is always true for an int; only the range check is left.
        internal static int CheckGroup(int group)
        {
            if (group < 1 || group > GROUP_COUNT)
            {
                throw new SimException("controller: group must be 1 to " + GROUP_COUNT + ", got " + group);
            }
            return group - 1;
        }

        public static Controller CreateController(ControllerDeps deps)
        {
            return new Controller(deps);
        }
    }

    // TS type aliases with no C# type of their own:
    //   SelectionKind = Controller['selectionKind'] -> string: "none", "units" or "structure".
    //   PlaceMode = Extract<Mode, { kind: 'place' }> -> Mode with kind == "place".

    /// Selection, modes and orders of the human player. Rules: play-spec section 9.
    /// TS: the type Controller of src/play/types.ts, made by the object literal of createController;
    /// its closures become methods, the captured state becomes fields.
    public sealed class Controller
    {
        private readonly ControllerDeps deps; // send, probe, marker, notify, maxUnitsPerPlayer are read from deps at each use
        private readonly int viewer;          // TS: const { viewer, view, unitTypes, map } = deps (read once)
        private readonly MatchView view;
        private readonly UnitTypeDef[] unitTypes;
        private readonly MapSize map;

        /// Live entities of the viewer: units only, or exactly one structure. Callers must not change it.
        public EntityRef[] selection { get; private set; }
        /// "none", "units" or "structure".
        public string selectionKind { get; private set; }
        /// Never changed in place: every change makes a new Mode (or IDLE).
        public Mode mode { get; private set; }
        /// Grows by 1 on every change of the selection or the mode.
        public int revision { get; private set; }

        private readonly EntityRef[][] groups; // GROUP_COUNT entries, each a fresh EntityRef[0] at start
        private int lastRequest;               // counts probes from 0; the first probe sends 1
        private int lastProbeTick;             // snapshot tick of the last probe
        /// World point of the last pointer move over the ground or an entity; null over nothing.
        private GroundPoint lastPointer;

        internal Controller(ControllerDeps deps)
        {
            this.deps = deps;
            viewer = deps.viewer;
            view = deps.view;
            unitTypes = deps.unitTypes;
            map = deps.map;
            selection = new EntityRef[0];
            selectionKind = "none";
            mode = ControllerModule.IDLE;
            revision = 0;
            groups = new EntityRef[ControllerModule.GROUP_COUNT][];
            for (int i = 0; i < ControllerModule.GROUP_COUNT; i++) groups[i] = new EntityRef[0];
            lastRequest = 0;
            lastProbeTick = 0;
            lastPointer = null;
        }

        // --- Snapshot access -------------------------------------------------------------------------

        private Snapshot RequireLatest()
        {
            Snapshot snapshot = view.latest;
            if (snapshot == null) throw new SimException("controller: no snapshot yet");
            return snapshot;
        }

        private UnitTypeDef TypeOf(Snapshot snapshot, int row)
        {
            // TS: unitTypes[snapshot.typeIndex[row]] === undefined: out of range, or a hole (null in C#).
            // A Uint8Array value is never negative.
            int t = snapshot.typeIndex[row];
            if (t >= unitTypes.Length || unitTypes[t] == null) throw new SimException("controller: row " + row + " has unknown type index " + t);
            return unitTypes[t];
        }

        private void CheckRow(Snapshot snapshot, int row)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (row < 0 || row >= snapshot.count)
            {
                throw new SimException("controller: row " + row + " is outside the latest snapshot (" + snapshot.count + " rows)");
            }
        }

        private bool IsStructure(Snapshot snapshot, int row)
        {
            return TypeOf(snapshot, row).structure != null;
        }

        private bool IsOwnUnit(Snapshot snapshot, int row)
        {
            return snapshot.owner[row] == viewer && !IsStructure(snapshot, row);
        }

        private EntityRef RefAt(Snapshot snapshot, int row)
        {
            return new EntityRef { id = snapshot.id[row], serial = snapshot.serial[row] };
        }

        /// The world point of a ground or entity hit (an entity at its latest position); null for none.
        private GroundPoint PointOf(Hit hit)
        {
            if (hit.kind == "ground") return new GroundPoint { x = hit.x, z = hit.z };
            if (hit.kind == "none") return null;
            Snapshot snapshot = RequireLatest();
            CheckRow(snapshot, hit.row);
            // ToWorld takes a double: the int positions widen.
            return new GroundPoint { x = ToWorld(snapshot.x[hit.row]), z = ToWorld(snapshot.y[hit.row]) };
        }

        /// The row of the structure that is the whole selection, or -1.
        private int SelectedStructureRow()
        {
            return selectionKind == "structure" ? view.RowOf(selection[0]) : -1;
        }

        // --- State changes ---------------------------------------------------------------------------

        private void SetSelection(IList<EntityRef> refs, string kind)
        {
            string nextKind = refs.Count == 0 ? "none" : kind;
            if (nextKind == selectionKind && ControllerModule.SameRefs(refs, selection)) return;
            selection = ControllerModule.CopyRefs(refs);
            selectionKind = nextKind;
            revision++;
            // A unit order mode needs units to give the order to.
            if (ControllerModule.IsUnitMode(mode) && selectionKind != "units") SetMode(ControllerModule.IDLE);
            // Targeting needs its superweapon to stay the selection.
            if (mode.kind == "target" && (selectionKind != "structure" || selection[0].id != mode.structure.id || selection[0].serial != mode.structure.serial)) SetMode(ControllerModule.IDLE);
        }

        private void ClearSelection()
        {
            SetSelection(new EntityRef[0], "none");
        }

        private void SetMode(Mode next)
        {
            // The page reports the pointer only in place mode, so a position from an earlier placement
            // says nothing about where the pointer is when the next placement starts.
            if (mode.kind == "place" && next.kind != "place") lastPointer = null;
            mode = next;
            revision++;
        }

        private void ToIdle()
        {
            if (mode.kind != "idle") SetMode(ControllerModule.IDLE);
        }

        // --- Orders ----------------------------------------------------------------------------------

        /// `type`: "move", "attackMove", "guard", "patrol" or "attackGround"; `marker`: MarkerKind text.
        private void SendUnitOrder(string type, GroundPoint point, string marker)
        {
            // Initializer order as the TS literal: units, x, y. ToFixedPoint throws before anything is sent.
            deps.send(new PlayerIntent
            {
                type = type,
                units = ControllerModule.CopyRefs(selection),
                x = ToFixedPoint(point.x, map.width),
                y = ToFixedPoint(point.z, map.height),
            });
            deps.marker(point.x, point.z, marker);
        }

        /// A shift-queued move or attack-move to the point.
        private void SendWaypoint(int order, GroundPoint point, string marker)
        {
            deps.send(new PlayerIntent
            {
                type = "waypoint",
                units = ControllerModule.CopyRefs(selection),
                order = order,
                x = ToFixedPoint(point.x, map.width),
                y = ToFixedPoint(point.z, map.height),
                target = null,
                point = -1,
            });
            deps.marker(point.x, point.z, marker);
        }

        /// Attack the entity of row `row` (with shift: queued), with an attack marker at it.
        private void SendAttack(int row, bool shift)
        {
            Snapshot snapshot = RequireLatest();
            EntityRef target = RefAt(snapshot, row);
            if (shift)
            {
                deps.send(new PlayerIntent { type = "waypoint", units = ControllerModule.CopyRefs(selection), order = ConstantsModule.WAYPOINT_ATTACK, x = 0, y = 0, target = target, point = -1 });
            }
            else
            {
                deps.send(new PlayerIntent { type = "attack", units = ControllerModule.CopyRefs(selection), target = target });
            }
            deps.marker(ToWorld(snapshot.x[row]), ToWorld(snapshot.y[row]), "attack");
        }

        /// Force-fire: an entity hit (own ones too) is attacked, a ground hit is fired at.
        private void ForceFire(Hit hit)
        {
            if (hit.kind == "entity")
            {
                CheckRow(RequireLatest(), hit.row);
                SendAttack(hit.row, false);
            }
            else if (hit.kind == "ground")
            {
                SendUnitOrder("attackGround", new GroundPoint { x = hit.x, z = hit.z }, "attack");
            }
        }

        /// A left click in a unit order mode.
        private void UnitModeClick(Hit hit, bool shift)
        {
            if (mode.kind == "forceFire")
            {
                ForceFire(hit);
                ToIdle();
                return;
            }
            GroundPoint point = PointOf(hit);
            if (point == null) return;
            if (mode.kind == "attackMove" && shift)
            {
                SendWaypoint(ConstantsModule.WAYPOINT_ATTACK_MOVE, point, "attack");
                return;
            }
            if (mode.kind == "attackMove") SendUnitOrder("attackMove", point, "attack");
            else if (mode.kind == "patrol") SendUnitOrder("patrol", point, "patrol");
            else SendUnitOrder("guard", point, "guard");
            ToIdle();
        }

        /// The capture point a right-click on `hit` orders the selection to capture now (milestone-1
        /// section 3.7), or -1: idle mode, own infantry selected, the ground within 1 tile of the centre
        /// of a point the viewer does not own; the nearest such point, ties to the lower index.
        public int CapturePointAt(Hit hit)
        {
            if (mode.kind != "idle" || selectionKind != "units" || hit.kind != "ground") return -1;
            Snapshot snapshot = RequireLatest();
            bool infantry = false;
            foreach (EntityRef ref_ in selection)
            {
                int row = view.RowOf(ref_);
                if (row >= 0 && TypeOf(snapshot, row).vehicle != true)
                {
                    infantry = true;
                    break;
                }
            }
            if (!infantry) return -1;
            int best = -1;
            double bestDistSq = ControllerModule.POINT_PICK_RADIUS * ControllerModule.POINT_PICK_RADIUS;
            for (int k = 0; k * ProtocolModule.POINT_FIELDS < snapshot.points.Length; k++)
            {
                int at = k * ProtocolModule.POINT_FIELDS;
                if (snapshot.points[at + 3] == viewer) continue;
                double dx = hit.x - (snapshot.points[at + 1] + 0.5);
                double dz = hit.z - (snapshot.points[at + 2] + 0.5);
                double distSq = dx * dx + dz * dz;
                if (distSq <= bestDistSq && (best == -1 || distSq < bestDistSq))
                {
                    best = k;
                    bestDistSq = distSq;
                }
            }
            return best;
        }

        private void OrderFromIdle(Hit hit, bool shift, bool ctrl)
        {
            if (ctrl)
            {
                ForceFire(hit);
                return;
            }
            int capture = CapturePointAt(hit);
            if (capture >= 0)
            {
                Snapshot snapshot = RequireLatest();
                if (shift)
                {
                    deps.send(new PlayerIntent { type = "waypoint", units = ControllerModule.CopyRefs(selection), order = ConstantsModule.WAYPOINT_CAPTURE, x = 0, y = 0, target = null, point = capture });
                }
                else
                {
                    deps.send(new PlayerIntent { type = "capture", units = ControllerModule.CopyRefs(selection), point = capture });
                }
                deps.marker(snapshot.points[capture * ProtocolModule.POINT_FIELDS + 1] + 0.5, snapshot.points[capture * ProtocolModule.POINT_FIELDS + 2] + 0.5, "move");
                return;
            }
            GroundPoint point = PointOf(hit);
            if (point == null) return;
            if (hit.kind == "entity" && RequireLatest().owner[hit.row] != viewer) SendAttack(hit.row, shift);
            else if (shift) SendWaypoint(ConstantsModule.WAYPOINT_MOVE, point, "move");
            else SendUnitOrder("move", point, "move");
        }

        /// A ground hit with a production structure selected sets its rally point; an entity hit does not.
        private void RallyFromIdle(Hit hit)
        {
            int row = SelectedStructureRow();
            if (row < 0 || hit.kind != "ground") return;
            Snapshot snapshot = RequireLatest();
            StructureDef structure = TypeOf(snapshot, row).structure;
            if ((structure == null ? 0 : structure.produces.Length) == 0) return;
            // Initializer order as the TS literal: structure, x, y. ToFixedPoint throws before anything is sent.
            deps.send(new PlayerIntent
            {
                type = "rally",
                structure = RefAt(snapshot, row),
                x = ToFixedPoint(hit.x, map.width),
                y = ToFixedPoint(hit.z, map.height),
            });
            deps.marker(hit.x, hit.z, "move");
        }

        // --- Placement -------------------------------------------------------------------------------

        private Mode PlaceMode()
        {
            return mode.kind == "place" ? mode : null;
        }

        private void SendProbe(Mode place, TilePoint tile)
        {
            lastRequest++;
            lastProbeTick = RequireLatest().tick;
            deps.probe(lastRequest, place.typeIndex, tile.x, tile.y);
        }

        /// Top-left tile of a footprint centred near (x, z), kept inside the map.
        private TilePoint FootprintTile(GroundPoint point, int footprint)
        {
            // TS: Math.min(Math.max(Math.round(value - footprint / 2), 0), side - footprint). The division keeps
            // its fraction (footprint / 2.0); JsNumber.Round rounds a half up as JavaScript does. The result is an
            // integer (negative when side < footprint). A NaN point would throw at the checked (int) cast.
            int Clamp(double value, int side)
            {
                return (int)JsNumber.Min(JsNumber.Max(JsNumber.Round(value - footprint / 2.0), 0), side - footprint);
            }
            return new TilePoint { x = Clamp(point.x, map.width), y = Clamp(point.z, map.height) };
        }

        /// Moves the ghost to a tile and asks the worker about it.
        private void PlaceAt(Mode place, TilePoint tile)
        {
            // TS: { ...place, tile, refusal: 'pending' }: a new Mode; the tile object is shared.
            Mode next = new Mode { kind = place.kind, typeIndex = place.typeIndex, footprint = place.footprint, tile = tile, refusal = "pending" };
            SetMode(next);
            SendProbe(next, tile);
        }

        private bool IsBuildEnabled(int typeIndex)
        {
            Snapshot snapshot = view.latest;
            if (snapshot == null) return false;
            // TS: buildButtons(...).some(...): the whole list is built first.
            List<ButtonState> buttons = BuildButtons(snapshot, viewer, unitTypes);
            for (int i = 0; i < buttons.Count; i++)
            {
                ButtonState button = buttons[i];
                if (button.typeIndex == typeIndex && button.enabled) return true;
            }
            return false;
        }

        private void PlaceClick(Mode place, bool shift)
        {
            if (place.refusal != null || place.tile == null)
            {
                deps.notify("cannot-place");
                return;
            }
            deps.send(new PlayerIntent { type = "build", typeIndex = place.typeIndex, tileX = place.tile.x, tileY = place.tile.y });
            if (shift) PlaceAt(place, place.tile);
            else ToIdle();
        }

        // --- Superweapon targeting (milestone-1 section 3.6) -----------------------------------------

        /// Fires at the clicked point. A reinforce needs a hit on an own Headquarters or Forward Post (an
        /// anchor of the superweapon) and aims at its centre; a miss tells the player and keeps the mode.
        private void TargetClick(Mode target, Hit hit)
        {
            Snapshot snapshot = RequireLatest();
            int row = view.RowOf(target.structure);
            if (row < 0)
            {
                ToIdle();
                return;
            }
            GroundPoint point = PointOf(hit);
            if (target.reinforce)
            {
                int[] anchors = unitTypes[snapshot.typeIndex[row]].structure?.superweapon?.anchors ?? new int[0];
                int own = OwnHitRow(hit);
                if (own < 0 || !Js.Includes(anchors, (int)snapshot.typeIndex[own]) || snapshot.constructionLeft[own] != 0)
                {
                    deps.notify("cannot-target");
                    return;
                }
                point = new GroundPoint { x = ToWorld(snapshot.x[own]), z = ToWorld(snapshot.y[own]) };
            }
            if (point == null) return;
            deps.send(new PlayerIntent
            {
                type = "fire",
                structure = new EntityRef { id = target.structure.id, serial = target.structure.serial },
                x = ToFixedPoint(point.x, map.width),
                y = ToFixedPoint(point.z, map.height),
            });
            deps.marker(point.x, point.z, "attack");
            ToIdle();
        }

        // --- Rank powers (milestone-1 section 3.4) ----------------------------------------------------

        /// Casts the power of the mode at the clicked point; a known-point power on an unknown point tells the player and keeps the mode.
        private void PowerClick(Mode power, Hit hit)
        {
            GroundPoint point = PointOf(hit);
            if (point == null) return;
            int x = ToFixedPoint(point.x, map.width);
            int y = ToFixedPoint(point.z, map.height);
            if (power.known && !HudModelModule.KnowsPoint(RequireLatest(), viewer, x, y, map.width, map.height))
            {
                deps.notify("not-known");
                return;
            }
            deps.send(new PlayerIntent { type = "cast", power = power.power, x = x, y = y, units = new EntityRef[0] });
            deps.marker(point.x, point.z, "attack");
            ToIdle();
        }

        // --- Selection rules -------------------------------------------------------------------------

        /// The row of an entity hit on one of the viewer's entities, else -1.
        private int OwnHitRow(Hit hit)
        {
            if (hit.kind != "entity") return -1;
            Snapshot snapshot = RequireLatest();
            CheckRow(snapshot, hit.row);
            return snapshot.owner[hit.row] == viewer ? hit.row : -1;
        }

        private void SelectClick(Hit hit, bool shift)
        {
            int row = OwnHitRow(hit);
            if (row < 0)
            {
                if (!shift) ClearSelection();
                return;
            }
            Snapshot snapshot = RequireLatest();
            EntityRef ref_ = RefAt(snapshot, row);
            if (IsStructure(snapshot, row)) SetSelection(new EntityRef[] { ref_ }, "structure");
            else if (!shift || selectionKind != "units") SetSelection(new EntityRef[] { ref_ }, "units");
            else if (ControllerModule.ContainsRef(selection, ref_))
            {
                // TS: selection.filter((entry) => entry.id !== ref.id || entry.serial !== ref.serial)
                List<EntityRef> without = new List<EntityRef>();
                foreach (EntityRef entry in selection)
                {
                    if (entry.id != ref_.id || entry.serial != ref_.serial) without.Add(entry);
                }
                SetSelection(without, "units");
            }
            else
            {
                // TS: [...selection, ref]
                List<EntityRef> added = new List<EntityRef>(selection);
                added.Add(ref_);
                SetSelection(added, "units");
            }
        }

        private List<EntityRef> OwnUnitRefs(IList<int> rows)
        {
            Snapshot snapshot = RequireLatest();
            List<EntityRef> refs = new List<EntityRef>();
            for (int i = 0; i < rows.Count; i++)
            {
                int row = rows[i];
                CheckRow(snapshot, row);
                if (!IsOwnUnit(snapshot, row)) continue;
                EntityRef ref_ = RefAt(snapshot, row);
                if (!ControllerModule.ContainsRef(refs, ref_)) refs.Add(ref_);
            }
            return refs;
        }

        /// Keeps the entities that still live and belong to the viewer (the same EntityRef objects, no copy).
        private EntityRef[] LiveOwn(IList<EntityRef> refs)
        {
            Snapshot snapshot = RequireLatest();
            List<EntityRef> kept = new List<EntityRef>();
            for (int i = 0; i < refs.Count; i++)
            {
                EntityRef ref_ = refs[i];
                int row = view.RowOf(ref_);
                if (row >= 0 && snapshot.owner[row] == viewer) kept.Add(ref_);
            }
            return kept.ToArray();
        }

        private string KindOfRefs(IList<EntityRef> refs)
        {
            if (refs.Count == 0) return "none";
            Snapshot snapshot = RequireLatest();
            return IsStructure(snapshot, view.RowOf(refs[0])) ? "structure" : "units";
        }

        private void RepeatProbeIfStale(Snapshot snapshot)
        {
            Mode place = PlaceMode();
            if (place != null && place.tile != null && snapshot.tick - lastProbeTick >= ControllerModule.PROBE_REFRESH_TICKS) SendProbe(place, place.tile);
        }

        private void ReportRejected(Snapshot snapshot)
        {
            Snapshot before = view.previous;
            // A viewer outside the per-player arrays reads undefined in JS (false); C# throws (conventions 11).
            if (before != null && snapshot.rejected[viewer] > before.rejected[viewer]) deps.notify("rejected");
        }

        // --- Public members --------------------------------------------------------------------------

        /// Call after every snapshot: drops dead entities, repeats the placement probe, reports rejected commands.
        public void OnSnapshot()
        {
            Snapshot snapshot = RequireLatest();
            EntityRef[] kept = LiveOwn(selection);
            if (kept.Length != selection.Length) SetSelection(kept, selectionKind);
            for (int i = 0; i < ControllerModule.GROUP_COUNT; i++) groups[i] = LiveOwn(groups[i]);
            RepeatProbeIfStale(snapshot);
            ReportRejected(snapshot);
        }

        public void LeftClick(Hit hit, bool shift)
        {
            Mode place = PlaceMode();
            if (place != null)
            {
                PlaceClick(place, shift);
                return;
            }
            if (mode.kind == "target")
            {
                TargetClick(mode, hit);
                return;
            }
            if (mode.kind == "power")
            {
                PowerClick(mode, hit);
                return;
            }
            if (ControllerModule.IsUnitMode(mode))
            {
                UnitModeClick(hit, shift);
                return;
            }
            SelectClick(hit, shift);
        }

        /// `onScreen`: rows of the viewer's units that are on screen now (HitTester.UnitsInBox).
        public void DoubleClick(Hit hit, int[] onScreen)
        {
            if (hit.kind != "entity") return;
            Snapshot snapshot = RequireLatest();
            CheckRow(snapshot, hit.row);
            if (!IsOwnUnit(snapshot, hit.row)) return;
            int typeIndex = snapshot.typeIndex[hit.row];
            // TS: onScreen.filter((row) => { checkRow(snapshot, row); return ...; })
            List<int> sameType = new List<int>();
            for (int i = 0; i < onScreen.Length; i++)
            {
                int row = onScreen[i];
                CheckRow(snapshot, row);
                if (snapshot.typeIndex[row] == typeIndex) sameType.Add(row);
            }
            // The hit unit may project just outside the window, so it can be missing from onScreen.
            if (!Js.Includes(sameType, hit.row)) sameType.Add(hit.row);
            // TS: sameType.sort((a, b) => a - b), in place.
            Js.StableSort(sameType, (a, b) => Js.Compare(a, b));
            SetSelection(OwnUnitRefs(sameType), "units");
        }

        public void BoxSelect(int[] rows, bool shift)
        {
            List<EntityRef> refs = OwnUnitRefs(rows);
            if (!shift) SetSelection(refs, "units");
            else if (refs.Count == 0) return;
            else if (selectionKind == "units")
            {
                // TS: [...selection, ...refs.filter((ref) => !containsRef(selection, ref))]
                List<EntityRef> grown = new List<EntityRef>(selection);
                for (int i = 0; i < refs.Count; i++)
                {
                    if (!ControllerModule.ContainsRef(selection, refs[i])) grown.Add(refs[i]);
                }
                SetSelection(grown, "units");
            }
            else SetSelection(refs, "units");
        }

        /// In a mode: leaves it. Units selected: move, attack an enemy entity, or capture (never a rally); with
        /// shift the order is queued after the current ones (a waypoint); with ctrl a force-fire: an entity hit,
        /// own ones too, is attacked, a ground hit is fired at. A production structure selected: a hit on the
        /// ground sets its rally point; a hit on an entity does nothing.
        public void RightClick(Hit hit, bool shift = false, bool ctrl = false)
        {
            if (mode.kind != "idle")
            {
                ToIdle();
                return;
            }
            if (selectionKind == "units") OrderFromIdle(hit, shift, ctrl);
            else if (selectionKind == "structure") RallyFromIdle(hit);
        }

        public void PointerMove(Hit hit)
        {
            lastPointer = PointOf(hit);
            Mode place = PlaceMode();
            if (place == null || lastPointer == null) return;
            TilePoint tile = FootprintTile(lastPointer, place.footprint);
            if (place.tile != null && place.tile.x == tile.x && place.tile.y == tile.y) return;
            PlaceAt(place, tile);
        }

        public void StartAttackMove()
        {
            if (selectionKind == "units" && mode.kind != "attackMove") SetMode(new Mode { kind = "attackMove" });
        }

        public void StartPatrol()
        {
            if (selectionKind == "units" && mode.kind != "patrol") SetMode(new Mode { kind = "patrol" });
        }

        public void StartGuard()
        {
            if (selectionKind == "units" && mode.kind != "guard") SetMode(new Mode { kind = "guard" });
        }

        public void StartForceFire()
        {
            if (selectionKind == "units" && mode.kind != "forceFire") SetMode(new Mode { kind = "forceFire" });
        }

        /// Drops the orders and targets of the selected units; they still fight what comes in sight.
        public void Stop()
        {
            if (selectionKind == "units") deps.send(new PlayerIntent { type = "stop", units = ControllerModule.CopyRefs(selection) });
        }

        /// Hold position: the selected units fire at what comes in range and never move.
        public void Hold()
        {
            if (selectionKind == "units") deps.send(new PlayerIntent { type = "hold", units = ControllerModule.CopyRefs(selection) });
        }

        public void StartPlacing(int typeIndex)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (typeIndex < 0 || typeIndex >= unitTypes.Length)
            {
                throw new SimException("controller: unknown type index " + typeIndex);
            }
            if (!IsBuildEnabled(typeIndex)) return;
            // TS: unitTypes[typeIndex].structure?.footprint === undefined
            StructureDef structure = unitTypes[typeIndex].structure;
            if (structure == null) throw new SimException("controller: type " + unitTypes[typeIndex].id + " has a build button but no footprint");
            int footprint = structure.footprint;
            Mode place = new Mode { kind = "place", typeIndex = typeIndex, footprint = footprint, tile = null, refusal = "pending" };
            if (lastPointer == null) SetMode(place);
            else PlaceAt(place, FootprintTile(lastPointer, footprint));
        }

        /// Starts the targeting mode when the selection is the viewer's charged superweapon.
        public void StartTargeting()
        {
            int row = SelectedStructureRow();
            if (row < 0) return;
            FireButton button = HudModelModule.FireButton_(RequireLatest(), viewer, row);
            if (button == null || !button.enabled) return;
            SetMode(new Mode { kind = "target", structure = new EntityRef { id = selection[0].id, serial = selection[0].serial }, reinforce = button.reinforce });
        }

        /// Buys rank power `power` (an index into the match's powers) when its button says "buy".
        public void BuyPower(int power)
        {
            foreach (PowerButton button in HudModelModule.PowerButtons(RequireLatest(), viewer))
            {
                if (button.power == power && button.state == "buy") deps.send(new PlayerIntent { type = "buyPower", power = power });
            }
        }

        /// Uses rank power `power` when it is ready: at once without an aim; on the selected own units for
        /// Field Promotion; else starts the power mode (the next left click aims it).
        public void UsePower(int power)
        {
            PowerButton button = null;
            foreach (PowerButton b in HudModelModule.PowerButtons(RequireLatest(), viewer))
            {
                if (b.power == power) button = b;
            }
            if (button == null || button.state != "ready") return;
            if (button.aim == "none") deps.send(new PlayerIntent { type = "cast", power = power, x = 0, y = 0, units = new EntityRef[0] });
            else if (button.aim == "units")
            {
                if (selectionKind == "units") deps.send(new PlayerIntent { type = "cast", power = power, x = 0, y = 0, units = ControllerModule.CopyRefs(selection) });
            }
            else SetMode(new Mode { kind = "power", power = power, radius = button.radius, known = button.aim == "known" });
        }

        /// Queues one unit at the selected structure.
        public void Train(int typeIndex)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            // From unitTypes.length on: the research of an upgrade of the match data (section 3.3).
            if (typeIndex < 0 || typeIndex >= unitTypes.Length + Rts.Data.MatchDataModule.MATCH_UPGRADES.Length)
            {
                throw new SimException("controller: unknown type index " + typeIndex);
            }
            int row = SelectedStructureRow();
            if (row < 0) return;
            Snapshot snapshot = RequireLatest();
            // TS: trainButtons(...).some(...): the whole list is built first.
            List<ButtonState> buttons = TrainButtons(snapshot, viewer, unitTypes, deps.maxUnitsPerPlayer, row);
            bool enabled = false;
            for (int i = 0; i < buttons.Count; i++)
            {
                ButtonState button = buttons[i];
                if (button.typeIndex == typeIndex && button.enabled)
                {
                    enabled = true;
                    break;
                }
            }
            if (enabled) deps.send(new PlayerIntent { type = "train", structure = RefAt(snapshot, row), typeIndex = typeIndex });
        }

        /// Cancels entry `slot` of the selected structure's queue; its cost comes back in full.
        public void CancelEntry(int slot)
        {
            int row = SelectedStructureRow();
            if (row < 0) return;
            Snapshot snapshot = RequireLatest();
            if (slot >= 0 && slot < snapshot.queueLength[row])
            {
                deps.send(new PlayerIntent { type = "cancel", structure = RefAt(snapshot, row), slot = slot });
            }
        }

        /// Leaves the mode; in idle mode clears the selection.
        public void Cancel()
        {
            if (mode.kind != "idle") ToIdle();
            else ClearSelection();
        }

        public void AssignGroup(int group)
        {
            groups[ControllerModule.CheckGroup(group)] = ControllerModule.CopyRefs(selection);
        }

        /// The stored group (1 to 9), dead entities already dropped by OnSnapshot. Read only: for the HUD's army list.
        public EntityRef[] GroupOf(int group)
        {
            return groups[ControllerModule.CheckGroup(group)];
        }

        public void RecallGroup(int group)
        {
            // The stored group is not replaced here.
            EntityRef[] live = LiveOwn(groups[ControllerModule.CheckGroup(group)]);
            if (live.Length > 0) SetSelection(live, KindOfRefs(live));
        }

        /// `refusal`: a BuildRefusal text, or null = the build would pass.
        public void OnProbe(int request, string refusal)
        {
            // "pending" is no BuildRefusal: it throws too.
            if (refusal != null && !Js.Includes(ControllerModule.BUILD_REFUSALS, refusal))
            {
                throw new SimException("controller: unknown build refusal " + refusal);
            }
            Mode place = PlaceMode();
            if (place == null || request != lastRequest || place.refusal == refusal) return;
            // TS: { ...place, refusal }: a new Mode; the tile object is shared.
            SetMode(new Mode { kind = place.kind, typeIndex = place.typeIndex, footprint = place.footprint, tile = place.tile, refusal = refusal });
        }

        /// An order to a world point without a hit test (minimap): attack-move in attackMove mode, else move.
        public void OrderTo(double x, double z)
        {
            if (selectionKind != "units") return;
            if (mode.kind == "attackMove")
            {
                SendUnitOrder("attackMove", new GroundPoint { x = x, z = z }, "attack");
                ToIdle();
            }
            else
            {
                SendUnitOrder("move", new GroundPoint { x = x, z = z }, "move");
            }
        }
    }
}
