// Shared types of the match page's main thread (contract: docs/spike/play-spec.md, sections 8 to 11).
// Types and constants only. No DOM and no Babylon.js: positions are plain numbers in world units
// (1 world unit = 1 tile; world x = simulation x / 1024, world z = simulation y / 1024, y is up).

import type { BuildRefusal, UnitTypeDef } from '../sim/index.ts';
import type { EntityRef, PlayerIntent, Snapshot, Speed } from './protocol.ts';

/** World height of one step of height.png. */
export const HEIGHT_SCALE = 0.1;

/** What the page needs of a map besides the simulation's map.json. All arrays are row-major, row 0 = tileY 0. */
export type MapRender = {
  /** Tiles. */
  width: number;
  height: number;
  /** One value per tile, from height.png. */
  heights: Uint8Array;
  /** 4 values per tile, from blend.png: red = grass, green = dirt, blue = rock weight, alpha 255. */
  blend: Uint8Array;
  /** One value per tile, from map.json: 1 = ground units may enter. */
  passable: Uint8Array;
  /** From entities.json, in height steps: tiles below it are water. */
  waterLevel: number;
};

export type GroundPoint = { x: number; z: number };

/** The drawn ground as a function. Built once per map. */
export type Heightfield = {
  readonly width: number;
  readonly height: number;
  /** (width + 1) * (height + 1) heights of the tile corners in world units, row-major. */
  readonly corners: Float32Array;
  /** Largest corner height. */
  readonly maxHeight: number;
  /** Height of the water surface in world units. */
  readonly waterHeight: number;
  /** Height of the ground at a world position; positions outside the map are clamped to its edge. */
  heightAt(x: number, z: number): number;
};

/** The two latest snapshots and the time between them. */
export type MatchView = {
  readonly latest: Snapshot | null;
  readonly previous: Snapshot | null;
  /** The speed the worker runs at; the page sets it when the speed changes. */
  speed: Speed;
  /** Takes a new snapshot; `nowMs` is its arrival time (performance.now()). */
  push(snapshot: Snapshot, nowMs: number): void;
  /** Factor in [0, 1] between `previous` and `latest` at `nowMs`. */
  alpha(nowMs: number): number;
  /** Row of an entity in `latest`, or -1 when it is gone (dead, or its index now has another serial). */
  rowOf(ref: EntityRef): number;
  /** Row in `previous` of the entity at `row` of `latest`, or -1 when it is new. */
  previousRow(row: number): number;
  /** World position of the entity at `row` of `latest`, interpolated from `previous` by `alpha`; writes and returns `out`. */
  positionOf(row: number, alpha: number, out: GroundPoint): GroundPoint;
};

// The vision codes of the simulation (src/sim/constants.ts): VISION_UNSEEN, VISION_REMEMBERED, VISION_SEEN.
export const VISION_UNSEEN = 0;
export const VISION_EXPLORED = 1;
export const VISION_VISIBLE = 2;

/** A structure as the viewer knows it. */
export type SeenStructure = {
  ref: EntityRef;
  typeIndex: number;
  owner: number;
  /** Top-left tile of the footprint. */
  tileX: number;
  tileY: number;
  hp: number;
  constructionLeft: number;
  /** false: an enemy structure as the viewer remembers it (simulation vision); none of its tiles is in view now. */
  current: boolean;
  /** Row in the latest snapshot; -1 when `current` is false. */
  row: number;
};

/** What one player sees: the fog of war and what is drawn. With viewer null (a spectator) everything is in view. */
export type Sight = {
  readonly viewer: number | null;
  /** Per tile, row-major: VISION_UNSEEN, VISION_EXPLORED or VISION_VISIBLE. */
  readonly tiles: Uint8Array;
  /** Per row of the snapshot of the last update: 1 when the entity is drawn. */
  readonly drawn: Uint8Array;
  /** Structures to draw: the viewer's own, enemy ones in view, and enemy ones as last seen. */
  readonly structures: readonly SeenStructure[];
  update(snapshot: Snapshot): void;
  /** Is the tile under this world position in view now? */
  isVisible(x: number, z: number): boolean;
};

/** Screen and ground, both ways. Pixels are client coordinates (as in PointerEvent.clientX). */
export type ScreenMapper = {
  /** The ground point under a pixel, or null when the ray does not meet the map. */
  groundAt(clientX: number, clientY: number): GroundPoint | null;
  /** The pixel of a world point, or null when the point is behind the camera. */
  project(x: number, y: number, z: number): { x: number; y: number } | null;
  heightAt(x: number, z: number): number;
};

export type CameraControl = {
  /** Pan input from keys or screen edges, each in [-1, 1]: `across` to the right, `ahead` away from the viewer. */
  setPan(across: number, ahead: number): void;
  /** Wheel movement in pixels; positive zooms out. */
  zoom(pixels: number): void;
  /** Centres the view on a world point (clamped to the map). */
  lookAt(x: number, z: number): void;
  readonly target: Readonly<GroundPoint>;
  /**
   * The ground points under the canvas corners: top-left, top-right, bottom-right, bottom-left.
   * A corner whose ray does not meet the map gives the nearest point on the map's edge along that ray.
   */
  viewCorners(): readonly GroundPoint[];
  update(dtMs: number): void;
};

/** A selection mark on the ground: a ring for a unit, a square outline for a structure. `size` is the diameter or the side. */
export type RingItem = { x: number; z: number; size: number; square: boolean };

/** The footprint shown while the player places a structure. */
export type GhostState = { tileX: number; tileY: number; footprint: number; state: 'ok' | 'blocked' | 'pending' };

export type MarkerKind = 'move' | 'attack' | 'patrol' | 'guard';

/** What is under the pointer. `row` is a row of the latest snapshot whose entity is drawn. */
export type Hit = { kind: 'entity'; row: number } | { kind: 'ground'; x: number; z: number } | { kind: 'none' };

export type HitTester = {
  /** A drawn unit near the pixel, else a drawn structure whose footprint holds the ground point, else the ground point, else none. */
  hitAt(clientX: number, clientY: number): Hit;
  /** Rows of the viewer's units (not structures) whose drawn position projects into the box, ascending. */
  unitsInBox(left: number, top: number, right: number, bottom: number): number[];
};

/** What the next pointer action means. */
export type Mode =
  | { kind: 'idle' }
  /** The next left click orders an attack-move (with shift: queues one and stays in the mode). */
  | { kind: 'attackMove' }
  /** The next left click orders a patrol between the units and the point. */
  | { kind: 'patrol' }
  /** The next left click orders a guard of the point (an entity hit: of its position). */
  | { kind: 'guard' }
  /** The next left click force-fires: an entity hit (own ones too) is attacked, the ground is fired at. */
  | { kind: 'forceFire' }
  /**
   * The player places a structure. `tile` is the top-left tile under the pointer (null before the
   * pointer has met the ground). `refusal`: null = can be built there, 'pending' = the worker has
   * not answered yet for this tile.
   */
  | { kind: 'place'; typeIndex: number; footprint: number; tile: { x: number; y: number } | null; refusal: BuildRefusal | 'pending' | null }
  /**
   * The next left click fires the selected superweapon (milestone-1 section 3.6) at the point; a
   * reinforce (Reserve Depot) only on an own Headquarters or Forward Post.
   */
  | { kind: 'target'; structure: EntityRef; reinforce: boolean }
  /**
   * The next left click uses rank power `power` (milestone-1 section 3.4) at the point; `radius` in
   * world units for the circle at the pointer; `known`: only a point the viewer sees or remembers.
   */
  | { kind: 'power'; power: number; radius: number; known: boolean };

/** Short messages for the player. */
export type Notice = 'rejected' | 'cannot-place' | 'cannot-target' | 'not-known';

export type ControllerDeps = {
  /** The human player. */
  viewer: number;
  view: MatchView;
  sight: Sight;
  unitTypes: readonly UnitTypeDef[];
  maxUnitsPerPlayer: number;
  map: { width: number; height: number };
  send(intent: PlayerIntent): void;
  /** Asks the worker whether a build would pass; the answer comes back through Controller.onProbe. */
  probe(request: number, typeIndex: number, tileX: number, tileY: number): void;
  /** Shows where an order goes. */
  marker(x: number, z: number, kind: MarkerKind): void;
  notify(notice: Notice): void;
};

/** Selection, modes and orders of the human player. Rules: play-spec section 9. */
export type Controller = {
  /** Live entities of the viewer: units only, or exactly one structure. */
  readonly selection: readonly EntityRef[];
  readonly selectionKind: 'none' | 'units' | 'structure';
  readonly mode: Mode;
  /** Grows by 1 on every change of the selection or the mode. */
  readonly revision: number;
  /** Call after every snapshot: drops dead entities, repeats the placement probe, reports rejected commands. */
  onSnapshot(): void;
  leftClick(hit: Hit, shift: boolean): void;
  /** `onScreen`: rows of the viewer's units that are on screen now. */
  doubleClick(hit: Hit, onScreen: readonly number[]): void;
  boxSelect(rows: readonly number[], shift: boolean): void;
  /**
   * In a mode: leaves it. Units selected: move, attack an enemy entity, or capture (never a rally);
   * with shift the order is queued after the current ones (a waypoint); with ctrl a force-fire: an
   * entity hit, own ones too, is attacked, a ground hit is fired at. A production structure
   * selected: a hit on the ground sets its rally point; a hit on an entity does nothing.
   */
  rightClick(hit: Hit, shift?: boolean, ctrl?: boolean): void;
  pointerMove(hit: Hit): void;
  startAttackMove(): void;
  startPatrol(): void;
  startGuard(): void;
  startForceFire(): void;
  /** Drops the orders and targets of the selected units; they still fight what comes in sight. */
  stop(): void;
  /** Hold position: the selected units fire at what comes in range and never move. */
  hold(): void;
  startPlacing(typeIndex: number): void;
  /** Starts the targeting mode when the selection is the viewer's charged superweapon. */
  startTargeting(): void;
  /** Buys rank power `power` (an index into the match's powers) when its button says 'buy'. */
  buyPower(power: number): void;
  /**
   * Uses rank power `power` when it is ready: at once without an aim; on the selected own units for
   * Field Promotion; else starts the power mode (the next left click aims it).
   */
  usePower(power: number): void;
  /** Queues one unit at the selected structure. */
  train(typeIndex: number): void;
  /** Cancels entry `slot` of the selected structure's queue; its cost comes back in full. */
  cancelEntry(slot: number): void;
  /** Leaves the mode; in idle mode clears the selection. */
  cancel(): void;
  assignGroup(group: number): void;
  recallGroup(group: number): void;
  onProbe(request: number, refusal: BuildRefusal | null): void;
  /** An order to a world point without a hit test (minimap): attack-move in attackMove mode, else move. */
  orderTo(x: number, z: number): void;
  /**
   * The capture point a right-click on `hit` orders the selection to capture now (milestone-1
   * section 3.7), or -1: idle mode, own infantry selected, the ground within 1 tile of the centre
   * of a point the viewer does not own; the nearest such point, ties to the lower index.
   */
  capturePointAt(hit: Hit): number;
};

export type ButtonReason = 'credits' | 'requires' | 'pads-full' | 'queue-full' | 'unit-cap' | 'researched' | 'researching' | 'limit';

/** One superweapon in the top bar (milestone-1 section 3.6): every player sees every countdown. */
export type SuperweaponCountdown = {
  readonly owner: number;
  readonly typeIndex: number;
  readonly label: string;
  /** Whole seconds of charge left, rounded up; 0 when ready. */
  readonly seconds: number;
  /** 'building' (under construction), 'charging', 'paused' (its owner's power is off) or 'ready'. */
  readonly state: 'building' | 'charging' | 'paused' | 'ready';
};

/** The public 3 s marker of a superweapon use (section 3.6), in world units. */
export type StrikeMarker = {
  readonly owner: number;
  readonly typeIndex: number;
  readonly x: number;
  readonly z: number;
  /** World units: the circle the effect can reach (radius plus spread). */
  readonly radius: number;
  /** Seconds to the next shot, rounded up; the first shot ends the warning. */
  readonly seconds: number;
  readonly shotsLeft: number;
  /** The effect has started (the warning is over). */
  readonly started: boolean;
};

/** The rank panel (milestone-1 section 3.4): the viewer's rank, merit and command points. */
export type RankPanel = {
  readonly rank: number;
  readonly topRank: number;
  readonly merit: number;
  /** Merit of the next rank; null at the top rank. */
  readonly nextMerit: number | null;
  readonly points: number;
};

/** One rank power of the viewer's faction, in data order. */
export type PowerButton = {
  readonly power: number; // index into the match's powers
  readonly id: string;
  readonly label: string;
  readonly text: string;
  readonly hotkey: string;
  /** The rank it needs. */
  readonly rank: number;
  /**
   * 'ready' and 'cooldown' (owned); 'buy' (a command point and the rank are there); 'rank' (the
   * rank is not); 'points' (no point left).
   */
  readonly state: 'ready' | 'cooldown' | 'buy' | 'rank' | 'points';
  /** Seconds of cooldown left, rounded up; 0 otherwise. */
  readonly seconds: number;
  readonly cooldownSeconds: number;
  /** What a use names: nothing, any point, a known point, or the selected units. */
  readonly aim: 'none' | 'any' | 'known' | 'units';
  /** World units: the circle of an aimed power (0 for none). */
  readonly radius: number;
};

/** A power effect at a point under way (public): a strike before it lands, a jam, smoke or heal area. */
export type PowerMarker = {
  readonly owner: number;
  readonly power: number;
  readonly label: string;
  readonly kind: 'strike' | 'jam' | 'smoke' | 'heal';
  readonly x: number;
  readonly z: number;
  /** World units. */
  readonly radius: number;
  /** Seconds to the landing (a strike) or to the end, rounded up. */
  readonly seconds: number;
  /** Ticks since the cast and ticks it lasts in all, for the drawing. */
  readonly age: number;
  readonly length: number;
};

/** The fire button of a selected own superweapon. */
export type FireButton = {
  readonly label: string;
  readonly enabled: boolean;
  /** Seconds of charge left (0 when ready), rounded up. */
  readonly seconds: number;
  /** null when enabled; else 'building', 'charging' or 'paused'. */
  readonly reason: 'building' | 'charging' | 'paused' | null;
  /** A Reserve Depot: the target is an own Headquarters or Forward Post. */
  readonly reinforce: boolean;
};

/** One build or train button of the command bar. */
export type ButtonState = {
  typeIndex: number;
  /** Type id of the match data, for example "barracks". */
  id: string;
  label: string;
  cost: number;
  /** Build or training time in seconds of game time, rounded up. */
  seconds: number;
  /** One upper-case letter. */
  hotkey: string;
  enabled: boolean;
  /** Why the button is disabled; null when enabled. */
  reason: ButtonReason | null;
  /** Labels of the required structures the player does not own, for reason 'requires'. */
  missing: string[];
  /** A research button (typeIndex = types + upgrade): the upgrade's exact effect text (section 3.3). */
  effect?: string;
};

export type QueueView = {
  entries: { typeIndex: number; label: string }[];
  /** Progress of the first entry, 0 to 1. */
  progress: number;
  /** The first entry is done and waits for a free exit tile. */
  waiting: boolean;
};

export type SelectionSummary = {
  /** For example "Tank", "3 Riflemen", "5 units", "Barracks". */
  title: string;
  /** One line per type in the selection, by ascending type index. */
  groups: { typeIndex: number; label: string; count: number; hp: number; maxHp: number }[];
  /** Set when exactly one entity is selected. */
  single: null | {
    hp: number;
    maxHp: number;
    /** Veterancy level 0 to 3, and its name ('' at level 0). */
    level: number;
    levelName: string;
    /** Harvester: credits carried and capacity. */
    cargo: { carried: number; capacity: number } | null;
    /** Structure under construction: 0 to 1; null when complete or not a structure. */
    construction: number | null;
  };
};

export type PlayerStats = { credits: number; units: number; unitCap: number; structures: number; defeated: boolean };

/** The power bar of the top bar (milestone-1 section 3.1). */
export type PowerView = {
  /** The player has supply or demand: false for a faction without a power layer, and the bar is hidden. */
  readonly shown: boolean;
  readonly supply: number;
  readonly demand: number;
  /** 'normal', 'short' or 'blackout', from supply and demand alone (the bar's colour). */
  readonly level: string;
  /** Whole seconds of grace left (USA), rounded up; 0 when no grace timer runs. */
  readonly graceSeconds: number;
  /** Production speed percent. */
  readonly speed: number;
  /** What the power level switches off now, for the tooltip; empty when nothing is off. */
  readonly switchedOff: readonly string[];
  /** The minimap is drawn: false while the power is short or out. */
  readonly minimap: boolean;
};
