// Port of src/play/types.ts (docs/unity/port-conventions.md).
// Shared types of the match page's main thread (contract: docs/spike/play-spec.md, sections 8 to 11).
// Types and constants only. No engine types: positions are plain numbers in world units
// (1 world unit = 1 tile; world x = simulation x / 1024, world z = simulation y / 1024, y is up).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Play
{
    public static class TypesModule
    {
        /// World height of one step of height.png.
        public const double HEIGHT_SCALE = 0.1;

        public const int VISION_UNSEEN = 0;
        public const int VISION_EXPLORED = 1;
        public const int VISION_VISIBLE = 2;
    }

    // TS string unions (no C# type, they stay `string` with the same texts):
    //   MarkerKind   = "move" | "attack"
    //   Notice       = "rejected" | "cannot-place" | "cannot-target" (short messages for the player)
    //   ButtonReason = "credits" | "requires" | "pads-full" | "queue-full" | "unit-cap" | "researched" | "researching" | "limit"
    //   Controller['selectionKind'] = "none" | "units" | "structure"
    //
    // Objects with methods are declared next to the function that makes them (as WorldState lives in WorldModule.cs);
    // this file does NOT declare them: Heightfield -> HeightfieldModule.cs, MatchView -> ViewModule.cs,
    // Sight and MapSize -> SightModule.cs, HitTester -> HitTestModule.cs, Controller -> ControllerModule.cs.

    /// What the page needs of a map besides the simulation's map.json. All arrays are row-major, row 0 = tileY 0.
    public sealed class MapRender
    {
        public int width; // tiles
        public int height; // tiles
        public byte[] heights; // Uint8Array: one value per tile, from height.png (height steps 0..255)
        public byte[] blend; // Uint8Array: 4 values per tile, from blend.png: red = grass, green = dirt, blue = rock weight, alpha 255
        public byte[] passable; // Uint8Array: one value per tile, from map.json: 1 = ground units may enter
        public double waterLevel; // real (the loader gives an integer step in [0, 255]); from entities.json, in height steps: tiles below it are water
    }

    /// A point on the ground in world units (1 = one tile). Mutable: MatchView.PositionOf writes into one.
    public sealed class GroundPoint
    {
        public double x; // world units
        public double z; // world units
    }

    /// A structure as the viewer knows it.
    public sealed class SeenStructure
    {
        public EntityRef ref_; // TS: ref (C# keyword)
        public int typeIndex;
        public int owner;
        public int tileX; // top-left tile of the footprint
        public int tileY;
        public int hp;
        public int constructionLeft; // ticks
        public bool current; // false: an enemy structure as it was last seen; none of its tiles is in view now
        public int row; // row in the latest snapshot; -1 when `current` is false
    }

    /// A pixel in client coordinates. TS: the anonymous { x: number; y: number } of ScreenMapper.project.
    public sealed class ScreenPoint
    {
        public double x; // pixels
        public double y; // pixels
    }

    /// Screen and ground, both ways. Pixels are client coordinates (as in PointerEvent.clientX). An interface:
    /// the engine layer implements it (outside Rts.Core), and tests use a fake.
    public interface ScreenMapper
    {
        /// The ground point under a pixel, or null when the ray does not meet the map.
        GroundPoint GroundAt(double clientX, double clientY);
        /// The pixel of a world point, or null when the point is behind the camera.
        ScreenPoint Project(double x, double y, double z);
        double HeightAt(double x, double z);
    }

    /// An interface: the engine layer implements it (outside Rts.Core). No file of Rts.Play calls it.
    public interface CameraControl
    {
        /// Pan input from keys or screen edges, each in [-1, 1]: `across` to the right, `ahead` away from the viewer.
        void SetPan(double across, double ahead);
        /// Wheel movement in pixels; positive zooms out.
        void Zoom(double pixels);
        /// Centres the view on a world point (clamped to the map).
        void LookAt(double x, double z);
        /// TS: Readonly<GroundPoint>; callers must not write it.
        GroundPoint target { get; }
        /// The ground points under the canvas corners: top-left, top-right, bottom-right, bottom-left (4 entries).
        /// A corner whose ray does not meet the map gives the nearest point on the map's edge along that ray.
        GroundPoint[] ViewCorners();
        void Update(double dtMs); // milliseconds
    }

    /// A selection mark on the ground: a ring for a unit, a square outline for a structure. `size` is the diameter or the side.
    public sealed class RingItem
    {
        public double x; // world units
        public double z;
        public double size; // RING_SCALE * radius / 1024 for a unit; the footprint (an integer) for a structure
        public bool square;
    }

    /// The footprint shown while the player places a structure.
    public sealed class GhostState
    {
        public int tileX;
        public int tileY;
        public int footprint; // tiles
        public string state; // "ok", "blocked", "pending"
    }

    /// TS: Hit, union on `kind`: what is under the pointer.
    ///   "entity": row (a row of the latest snapshot whose entity is drawn)
    ///   "ground": x, z
    ///   "none": no field
    public sealed class Hit
    {
        public string kind; // "entity", "ground", "none"
        public int row; // entity; 0 otherwise
        public double x; // ground: world units; 0 otherwise
        public double z; // ground
    }

    /// A tile. TS: the anonymous { x: number; y: number } of Mode.tile and of the controller's footprintTile.
    public sealed class TilePoint
    {
        public int x; // tile column (may be negative when the map side is below the footprint)
        public int y; // tile row
    }

    /// TS: Mode, union on `kind`: what the next pointer action means. Treat a Mode as an immutable value:
    /// a change makes a new Mode (TS spreads `{ ...place, tile, refusal }`), never writes an existing one.
    ///   "idle": no field
    ///   "attackMove": no field (the next left click orders an attack-move)
    ///   "place": typeIndex, footprint, tile, refusal. The player places a structure. `tile` is the top-left
    ///            tile under the pointer (null before the pointer has met the ground). `refusal`: null = can be
    ///            built there, "pending" = the worker has not answered yet for this tile, else a BuildRefusal text.
    public sealed class Mode
    {
        public string kind; // "idle", "attackMove", "patrol", "guard", "forceFire", "place", "target", "power"
        public int typeIndex; // place
        public int footprint; // place: tiles
        public TilePoint tile; // place: null before the pointer has met the ground
        public string refusal; // place: null, "pending", or "defeated" | "not-buildable" | "limit" | "requires" | "credits" | "placement"
        /// target: the next left click fires the selected superweapon (milestone-1 section 3.6) at the point;
        /// a reinforce (Reserve Depot) only on an own Headquarters or Forward Post.
        public EntityRef structure; // target
        public bool reinforce; // target
        /// power: the next left click uses rank power `power` (milestone-1 section 3.4) at the point; `radius`
        /// in world units for the circle at the pointer; `known`: only a point the viewer sees or remembers.
        public int power; // power
        public double radius; // power
        public bool known; // power
    }

    /// TS: ControllerDeps. A deps object of functions: delegate fields with the same names (conventions 12.6).
    public sealed class ControllerDeps
    {
        public int viewer; // the human player
        public MatchView view; // ViewModule.cs
        public Sight sight; // SightModule.cs (unused by the controller)
        public UnitTypeDef[] unitTypes; // Rts.Sim.UnitTypeDef
        public int maxUnitsPerPlayer; // MatchStart.maxUnitsPerPlayer
        public MapSize map; // SightModule.cs: { width, height } in tiles
        public Action<PlayerIntent> send;
        /// Asks the worker whether a build would pass; the answer comes back through Controller.OnProbe.
        public Action<int, int, int, int> probe; // (request, typeIndex, tileX, tileY)
        /// Shows where an order goes.
        public Action<double, double, string> marker; // (x, z, kind): world units, MarkerKind text
        public Action<string> notify; // Notice text
    }

    // TS Controller (selection, modes and orders of the human player; rules: play-spec section 9) is the class
    // Controller of ControllerModule.cs.

    /// One build or train button of the command bar.
    public sealed class ButtonState
    {
        public int typeIndex;
        public string id; // type id of the match data, for example "barracks"
        public string label;
        public int cost; // credits
        public int seconds; // build or training time in seconds of game time, rounded up (Math.ceil)
        public string hotkey; // one upper-case letter
        public bool enabled;
        public string reason; // ButtonReason text: why the button is disabled; null when enabled
        public string[] missing; // labels of the required structures the player does not own, for reason "requires"
        public string effect; // a research button (typeIndex = types + upgrade): the exact effect text (section 3.3); TS optional: null = undefined
    }

    /// TS: the anonymous entry type of QueueView.entries.
    public sealed class QueueEntry
    {
        public int typeIndex;
        public string label;
    }

    public sealed class QueueView
    {
        public List<QueueEntry> entries; // first entry first
        public double progress; // progress of the first entry, 0 to 1
        public bool waiting; // the first entry is done and waits for a free exit tile
    }

    /// TS: SelectionSummary['groups'][number].
    public sealed class SelectionGroup
    {
        public int typeIndex;
        public string label;
        public int count;
        public int hp; // sum over the group
        public int maxHp; // sum over the group
    }

    /// TS: SelectionSummary['single']['cargo']: harvester credits carried and capacity.
    public sealed class SelectionCargo
    {
        public int carried;
        public int capacity;
    }

    /// TS: SelectionSummary['single'] (non-null part).
    public sealed class SelectionSingle
    {
        public int hp;
        public int maxHp;
        public int level; // veterancy level 0 to 3
        public string levelName; // its name; "" at level 0
        public SelectionCargo cargo; // harvester: credits carried and capacity; null when not a harvester
        public double? construction; // structure under construction: 0 to 1; null when complete or not a structure
    }

    public sealed class SelectionSummary
    {
        public string title; // for example "Tank", "3 Riflemen", "5 units", "Barracks"
        public List<SelectionGroup> groups; // one line per type in the selection, by ascending type index
        public SelectionSingle single; // set when exactly one entity is selected, else null
    }

    public sealed class PlayerStats
    {
        public int credits;
        public int units;
        public int unitCap;
        public int structures;
        public bool defeated;
    }

    /// The power bar of the top bar (milestone-1 section 3.1).
    public sealed class PowerView
    {
        /// The player has supply or demand: false for a faction without a power layer, and the bar is hidden.
        public bool shown;
        public int supply;
        public int demand;
        /// "normal", "short" or "blackout", from supply and demand alone (the bar's colour).
        public string level;
        /// Whole seconds of grace left (USA), rounded up; 0 when no grace timer runs.
        public int graceSeconds;
        /// Production speed percent.
        public int speed;
        /// What the power level switches off now, for the tooltip; empty when nothing is off. Read only.
        public string[] switchedOff;
        /// The minimap is drawn: false while the power is short or out.
        public bool minimap;
    }

    /// One superweapon in the top bar (milestone-1 section 3.6): every player sees every countdown.
    public sealed class SuperweaponCountdown
    {
        public int owner;
        public int typeIndex;
        public string label;
        /// Whole seconds of charge left, rounded up; 0 when ready.
        public int seconds;
        /// "building" (under construction), "charging", "paused" (its owner's power is off) or "ready".
        public string state;
    }

    /// The public 3 s marker of a superweapon use (section 3.6), in world units.
    public sealed class StrikeMarker
    {
        public int owner;
        public int typeIndex;
        public double x;
        public double z;
        /// World units: the circle the effect can reach (radius plus spread).
        public double radius;
        /// Seconds to the next shot, rounded up; the first shot ends the warning.
        public int seconds;
        public int shotsLeft;
        /// The effect has started (the warning is over).
        public bool started;
    }

    /// The fire button of a selected own superweapon.
    /// The rank panel (milestone-1 section 3.4): the viewer's rank, merit and command points.
    public sealed class RankPanel
    {
        public int rank;
        public int topRank;
        public int merit;
        /// Merit of the next rank; null at the top rank.
        public int? nextMerit;
        public int points;
    }

    /// One rank power of the viewer's faction, in data order.
    public sealed class PowerButton
    {
        public int power; // index into the match's powers
        public string id;
        public string label;
        public string text;
        public string hotkey;
        /// The rank it needs.
        public int rank;
        /// "ready" and "cooldown" (owned); "buy" (a command point and the rank are there); "rank" (the
        /// rank is not); "points" (no point left).
        public string state;
        /// Seconds of cooldown left, rounded up; 0 otherwise.
        public int seconds;
        public int cooldownSeconds;
        /// What a use names: "none", "any" point, a "known" point, or the selected "units".
        public string aim;
        /// World units: the circle of an aimed power (0 for none).
        public double radius;
    }

    /// A power effect at a point under way (public): a strike before it lands, a jam, smoke or heal area.
    public sealed class PowerMarker
    {
        public int owner;
        public int power;
        public string label;
        public string kind; // "strike", "jam", "smoke" or "heal"
        public double x;
        public double z;
        /// World units.
        public double radius;
        /// Seconds to the landing (a strike) or to the end, rounded up.
        public int seconds;
        /// Ticks since the cast and ticks it lasts in all, for the drawing.
        public int age;
        public int length;
    }

    public sealed class FireButton
    {
        public string label;
        public bool enabled;
        /// Seconds of charge left (0 when ready), rounded up.
        public int seconds;
        /// null when enabled; else "building", "charging" or "paused".
        public string reason;
        /// A Reserve Depot: the target is an own Headquarters or Forward Post.
        public bool reinforce;
    }
}
