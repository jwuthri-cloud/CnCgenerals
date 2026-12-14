// Selection, modes and orders of the human player (play-spec section 9). It reads the latest
// snapshot through the view and sends intents; it never reads the DOM.

import { MATCH_UPGRADES } from '../data/match-data.ts';
import { WAYPOINT_ATTACK, WAYPOINT_ATTACK_MOVE, WAYPOINT_CAPTURE, WAYPOINT_MOVE, type BuildRefusal, type UnitTypeDef } from '../sim/index.ts';
import { POINT_FIELDS, type EntityRef, type Snapshot } from './protocol.ts';
import type { Controller, ControllerDeps, GroundPoint, Hit, MarkerKind, Mode } from './types.ts';
import { toFixedPoint, toWorld } from './convert.ts';
import { buildButtons, fireButton, knowsPoint, powerButtons, trainButtons } from './hud-model.ts';

const GROUP_COUNT = 9;
/** The placement probe is repeated after this many ticks, because credits and units change. */
const PROBE_REFRESH_TICKS = 6;
const BUILD_REFUSALS: readonly BuildRefusal[] = ['defeated', 'not-buildable', 'limit', 'requires', 'credits', 'placement'];
const IDLE: Mode = Object.freeze({ kind: 'idle' });
/** A right-click this close (world units, from the point's centre) to a capture point orders a capture. */
const POINT_PICK_RADIUS = 1;

type SelectionKind = Controller['selectionKind'];
type PlaceMode = Extract<Mode, { kind: 'place' }>;
type TargetMode = Extract<Mode, { kind: 'target' }>;

function sameRefs(a: readonly EntityRef[], b: readonly EntityRef[]): boolean {
  return a.length === b.length && a.every((ref, i) => ref.id === b[i].id && ref.serial === b[i].serial);
}

function containsRef(list: readonly EntityRef[], ref: EntityRef): boolean {
  return list.some((entry) => entry.id === ref.id && entry.serial === ref.serial);
}

function copyRefs(refs: readonly EntityRef[]): EntityRef[] {
  return refs.map((ref) => ({ id: ref.id, serial: ref.serial }));
}

function isUnitMode(mode: Mode): boolean {
  return mode.kind === 'attackMove' || mode.kind === 'patrol' || mode.kind === 'guard' || mode.kind === 'forceFire';
}

function checkGroup(group: number): number {
  if (!Number.isInteger(group) || group < 1 || group > GROUP_COUNT) throw new Error(`controller: group must be 1 to ${GROUP_COUNT}, got ${group}`);
  return group - 1;
}

export function createController(deps: ControllerDeps): Controller {
  const { viewer, view, unitTypes, map } = deps;
  let selection: readonly EntityRef[] = [];
  let selectionKind: SelectionKind = 'none';
  let mode: Mode = IDLE;
  let revision = 0;
  const groups: EntityRef[][] = Array.from({ length: GROUP_COUNT }, () => []);
  let lastRequest = 0;
  let lastProbeTick = 0;
  /** World point of the last pointer move over the ground or an entity; null over nothing. */
  let lastPointer: GroundPoint | null = null;

  // --- Snapshot access -------------------------------------------------------------------------

  function requireLatest(): Snapshot {
    const snapshot = view.latest;
    if (snapshot === null) throw new Error('controller: no snapshot yet');
    return snapshot;
  }

  function typeOf(snapshot: Snapshot, row: number): UnitTypeDef {
    const unitType = unitTypes[snapshot.typeIndex[row]];
    if (unitType === undefined) throw new Error(`controller: row ${row} has unknown type index ${snapshot.typeIndex[row]}`);
    return unitType;
  }

  function checkRow(snapshot: Snapshot, row: number): void {
    if (!Number.isInteger(row) || row < 0 || row >= snapshot.count) {
      throw new Error(`controller: row ${row} is outside the latest snapshot (${snapshot.count} rows)`);
    }
  }

  function isStructure(snapshot: Snapshot, row: number): boolean {
    return typeOf(snapshot, row).structure !== undefined;
  }

  function isOwnUnit(snapshot: Snapshot, row: number): boolean {
    return snapshot.owner[row] === viewer && !isStructure(snapshot, row);
  }

  function refAt(snapshot: Snapshot, row: number): EntityRef {
    return { id: snapshot.id[row], serial: snapshot.serial[row] };
  }

  /** The world point of a ground or entity hit (an entity at its latest position); null for none. */
  function pointOf(hit: Hit): GroundPoint | null {
    if (hit.kind === 'ground') return { x: hit.x, z: hit.z };
    if (hit.kind === 'none') return null;
    const snapshot = requireLatest();
    checkRow(snapshot, hit.row);
    return { x: toWorld(snapshot.x[hit.row]), z: toWorld(snapshot.y[hit.row]) };
  }

  /** The row of the structure that is the whole selection, or -1. */
  function selectedStructureRow(): number {
    return selectionKind === 'structure' ? view.rowOf(selection[0]) : -1;
  }

  // --- State changes ---------------------------------------------------------------------------

  function setSelection(refs: readonly EntityRef[], kind: SelectionKind): void {
    const nextKind: SelectionKind = refs.length === 0 ? 'none' : kind;
    if (nextKind === selectionKind && sameRefs(refs, selection)) return;
    selection = Object.freeze(copyRefs(refs));
    selectionKind = nextKind;
    revision++;
    // A unit order mode needs units to give the order to.
    if (isUnitMode(mode) && selectionKind !== 'units') setMode(IDLE);
    // Targeting needs its superweapon to stay the selection.
    if (mode.kind === 'target' && (selectionKind !== 'structure' || selection[0].id !== mode.structure.id || selection[0].serial !== mode.structure.serial)) setMode(IDLE);
  }

  function clearSelection(): void {
    setSelection([], 'none');
  }

  function setMode(next: Mode): void {
    // The page reports the pointer only in place mode, so a position from an earlier placement
    // says nothing about where the pointer is when the next placement starts.
    if (mode.kind === 'place' && next.kind !== 'place') lastPointer = null;
    mode = next;
    revision++;
  }

  function toIdle(): void {
    if (mode.kind !== 'idle') setMode(IDLE);
  }

  // --- Orders ----------------------------------------------------------------------------------

  function sendUnitOrder(type: 'move' | 'attackMove' | 'guard' | 'patrol' | 'attackGround', point: GroundPoint, marker: MarkerKind): void {
    deps.send({
      type,
      units: copyRefs(selection),
      x: toFixedPoint(point.x, map.width),
      y: toFixedPoint(point.z, map.height),
    });
    deps.marker(point.x, point.z, marker);
  }

  /** A shift-queued move or attack-move to the point. */
  function sendWaypoint(order: number, point: GroundPoint, marker: MarkerKind): void {
    deps.send({
      type: 'waypoint',
      units: copyRefs(selection),
      order,
      x: toFixedPoint(point.x, map.width),
      y: toFixedPoint(point.z, map.height),
      target: null,
      point: -1,
    });
    deps.marker(point.x, point.z, marker);
  }

  /** Attack the entity of row `row` (with shift: queued), with an attack marker at it. */
  function sendAttack(row: number, shift: boolean): void {
    const snapshot = requireLatest();
    const target = refAt(snapshot, row);
    if (shift) deps.send({ type: 'waypoint', units: copyRefs(selection), order: WAYPOINT_ATTACK, x: 0, y: 0, target, point: -1 });
    else deps.send({ type: 'attack', units: copyRefs(selection), target });
    deps.marker(toWorld(snapshot.x[row]), toWorld(snapshot.y[row]), 'attack');
  }

  /** Force-fire: an entity hit (own ones too) is attacked, a ground hit is fired at. */
  function forceFire(hit: Hit): void {
    if (hit.kind === 'entity') {
      checkRow(requireLatest(), hit.row);
      sendAttack(hit.row, false);
    } else if (hit.kind === 'ground') {
      sendUnitOrder('attackGround', { x: hit.x, z: hit.z }, 'attack');
    }
  }

  function capturePointAt(hit: Hit): number {
    if (mode.kind !== 'idle' || selectionKind !== 'units' || hit.kind !== 'ground') return -1;
    const snapshot = requireLatest();
    const infantry = selection.some((ref) => {
      const row = view.rowOf(ref);
      return row >= 0 && typeOf(snapshot, row).vehicle !== true;
    });
    if (!infantry) return -1;
    let best = -1;
    let bestDistSq = POINT_PICK_RADIUS * POINT_PICK_RADIUS;
    for (let k = 0; k * POINT_FIELDS < snapshot.points.length; k++) {
      const at = k * POINT_FIELDS;
      if (snapshot.points[at + 3] === viewer) continue;
      const dx = hit.x - (snapshot.points[at + 1] + 0.5);
      const dz = hit.z - (snapshot.points[at + 2] + 0.5);
      const distSq = dx * dx + dz * dz;
      if (distSq <= bestDistSq && (best === -1 || distSq < bestDistSq)) {
        best = k;
        bestDistSq = distSq;
      }
    }
    return best;
  }

  function orderFromIdle(hit: Hit, shift: boolean, ctrl: boolean): void {
    if (ctrl) {
      forceFire(hit);
      return;
    }
    const capture = capturePointAt(hit);
    if (capture >= 0) {
      const snapshot = requireLatest();
      if (shift) deps.send({ type: 'waypoint', units: copyRefs(selection), order: WAYPOINT_CAPTURE, x: 0, y: 0, target: null, point: capture });
      else deps.send({ type: 'capture', units: copyRefs(selection), point: capture });
      deps.marker(snapshot.points[capture * POINT_FIELDS + 1] + 0.5, snapshot.points[capture * POINT_FIELDS + 2] + 0.5, 'move');
      return;
    }
    const point = pointOf(hit);
    if (point === null) return;
    if (hit.kind === 'entity' && requireLatest().owner[hit.row] !== viewer) sendAttack(hit.row, shift);
    else if (shift) sendWaypoint(WAYPOINT_MOVE, point, 'move');
    else sendUnitOrder('move', point, 'move');
  }

  /** A left click in a unit order mode. */
  function unitModeClick(hit: Hit, shift: boolean): void {
    if (mode.kind === 'forceFire') {
      forceFire(hit);
      toIdle();
      return;
    }
    const point = pointOf(hit);
    if (point === null) return;
    if (mode.kind === 'attackMove' && shift) {
      sendWaypoint(WAYPOINT_ATTACK_MOVE, point, 'attack');
      return;
    }
    if (mode.kind === 'attackMove') sendUnitOrder('attackMove', point, 'attack');
    else if (mode.kind === 'patrol') sendUnitOrder('patrol', point, 'patrol');
    else sendUnitOrder('guard', point, 'guard');
    toIdle();
  }

  /** A ground hit with a production structure selected sets its rally point; an entity hit does not. */
  function rallyFromIdle(hit: Hit): void {
    const row = selectedStructureRow();
    if (row < 0 || hit.kind !== 'ground') return;
    const snapshot = requireLatest();
    if ((typeOf(snapshot, row).structure?.produces.length ?? 0) === 0) return;
    deps.send({ type: 'rally', structure: refAt(snapshot, row), x: toFixedPoint(hit.x, map.width), y: toFixedPoint(hit.z, map.height) });
    deps.marker(hit.x, hit.z, 'move');
  }

  // --- Placement -------------------------------------------------------------------------------

  function placeMode(): PlaceMode | null {
    return mode.kind === 'place' ? mode : null;
  }

  function sendProbe(place: PlaceMode, tile: { x: number; y: number }): void {
    lastRequest++;
    lastProbeTick = requireLatest().tick;
    deps.probe(lastRequest, place.typeIndex, tile.x, tile.y);
  }

  /** Top-left tile of a footprint centred near (x, z), kept inside the map. */
  function footprintTile(point: GroundPoint, footprint: number): { x: number; y: number } {
    const clamp = (value: number, side: number): number => Math.min(Math.max(Math.round(value - footprint / 2), 0), side - footprint);
    return { x: clamp(point.x, map.width), y: clamp(point.z, map.height) };
  }

  /** Moves the ghost to a tile and asks the worker about it. */
  function placeAt(place: PlaceMode, tile: { x: number; y: number }): void {
    const next: PlaceMode = { ...place, tile, refusal: 'pending' };
    setMode(next);
    sendProbe(next, tile);
  }

  function isBuildEnabled(typeIndex: number): boolean {
    const snapshot = view.latest;
    if (snapshot === null) return false;
    return buildButtons(snapshot, viewer, unitTypes).some((button) => button.typeIndex === typeIndex && button.enabled);
  }

  function placeClick(place: PlaceMode, shift: boolean): void {
    if (place.refusal !== null || place.tile === null) {
      deps.notify('cannot-place');
      return;
    }
    deps.send({ type: 'build', typeIndex: place.typeIndex, tileX: place.tile.x, tileY: place.tile.y });
    if (shift) placeAt(place, place.tile);
    else toIdle();
  }

  // --- Superweapon targeting (milestone-1 section 3.6) -----------------------------------------

  /**
   * Fires at the clicked point. A reinforce needs a hit on an own Headquarters or Forward Post (an
   * anchor of the superweapon) and aims at its centre; a miss tells the player and keeps the mode.
   */
  function targetClick(target: TargetMode, hit: Hit): void {
    const snapshot = requireLatest();
    const row = view.rowOf(target.structure);
    if (row < 0) {
      toIdle();
      return;
    }
    let point = pointOf(hit);
    if (target.reinforce) {
      const anchors = unitTypes[snapshot.typeIndex[row]].structure?.superweapon?.anchors ?? [];
      const own = ownHitRow(hit);
      if (own < 0 || !anchors.includes(snapshot.typeIndex[own]) || snapshot.constructionLeft[own] !== 0) {
        deps.notify('cannot-target');
        return;
      }
      point = { x: toWorld(snapshot.x[own]), z: toWorld(snapshot.y[own]) };
    }
    if (point === null) return;
    deps.send({ type: 'fire', structure: target.structure, x: toFixedPoint(point.x, map.width), y: toFixedPoint(point.z, map.height) });
    deps.marker(point.x, point.z, 'attack');
    toIdle();
  }

  // --- Rank powers (milestone-1 section 3.4) ----------------------------------------------------

  /** Casts the power of the mode at the clicked point; a known-point power on an unknown point tells the player and keeps the mode. */
  function powerClick(power: Extract<Mode, { kind: 'power' }>, hit: Hit): void {
    const point = pointOf(hit);
    if (point === null) return;
    const x = toFixedPoint(point.x, map.width);
    const y = toFixedPoint(point.z, map.height);
    if (power.known && !knowsPoint(requireLatest(), viewer, x, y, map.width, map.height)) {
      deps.notify('not-known');
      return;
    }
    deps.send({ type: 'cast', power: power.power, x, y, units: [] });
    deps.marker(point.x, point.z, 'attack');
    toIdle();
  }

  // --- Selection rules -------------------------------------------------------------------------

  /** The row of an entity hit on one of the viewer's entities, else -1. */
  function ownHitRow(hit: Hit): number {
    if (hit.kind !== 'entity') return -1;
    const snapshot = requireLatest();
    checkRow(snapshot, hit.row);
    return snapshot.owner[hit.row] === viewer ? hit.row : -1;
  }

  function selectClick(hit: Hit, shift: boolean): void {
    const row = ownHitRow(hit);
    if (row < 0) {
      if (!shift) clearSelection();
      return;
    }
    const snapshot = requireLatest();
    const ref = refAt(snapshot, row);
    if (isStructure(snapshot, row)) setSelection([ref], 'structure');
    else if (!shift || selectionKind !== 'units') setSelection([ref], 'units');
    else if (containsRef(selection, ref)) setSelection(selection.filter((entry) => entry.id !== ref.id || entry.serial !== ref.serial), 'units');
    else setSelection([...selection, ref], 'units');
  }

  function ownUnitRefs(rows: readonly number[]): EntityRef[] {
    const snapshot = requireLatest();
    const refs: EntityRef[] = [];
    for (const row of rows) {
      checkRow(snapshot, row);
      if (!isOwnUnit(snapshot, row)) continue;
      const ref = refAt(snapshot, row);
      if (!containsRef(refs, ref)) refs.push(ref);
    }
    return refs;
  }

  /** Keeps the entities that still live and belong to the viewer. */
  function liveOwn(refs: readonly EntityRef[]): EntityRef[] {
    const snapshot = requireLatest();
    return refs.filter((ref) => {
      const row = view.rowOf(ref);
      return row >= 0 && snapshot.owner[row] === viewer;
    });
  }

  function kindOfRefs(refs: readonly EntityRef[]): SelectionKind {
    if (refs.length === 0) return 'none';
    const snapshot = requireLatest();
    return isStructure(snapshot, view.rowOf(refs[0])) ? 'structure' : 'units';
  }

  function repeatProbeIfStale(snapshot: Snapshot): void {
    const place = placeMode();
    if (place !== null && place.tile !== null && snapshot.tick - lastProbeTick >= PROBE_REFRESH_TICKS) sendProbe(place, place.tile);
  }

  function reportRejected(snapshot: Snapshot): void {
    const before = view.previous;
    if (before !== null && snapshot.rejected[viewer] > before.rejected[viewer]) deps.notify('rejected');
  }

  return {
    get selection() {
      return selection;
    },
    get selectionKind() {
      return selectionKind;
    },
    get mode() {
      return mode;
    },
    get revision() {
      return revision;
    },

    onSnapshot() {
      const snapshot = requireLatest();
      const kept = liveOwn(selection);
      if (kept.length !== selection.length) setSelection(kept, selectionKind);
      for (let i = 0; i < GROUP_COUNT; i++) groups[i] = liveOwn(groups[i]);
      repeatProbeIfStale(snapshot);
      reportRejected(snapshot);
    },

    leftClick(hit, shift) {
      const place = placeMode();
      if (place !== null) {
        placeClick(place, shift);
        return;
      }
      if (mode.kind === 'target') {
        targetClick(mode, hit);
        return;
      }
      if (mode.kind === 'power') {
        powerClick(mode, hit);
        return;
      }
      if (isUnitMode(mode)) {
        unitModeClick(hit, shift);
        return;
      }
      selectClick(hit, shift);
    },

    doubleClick(hit, onScreen) {
      if (hit.kind !== 'entity') return;
      const snapshot = requireLatest();
      checkRow(snapshot, hit.row);
      if (!isOwnUnit(snapshot, hit.row)) return;
      const typeIndex = snapshot.typeIndex[hit.row];
      const sameType = onScreen.filter((row) => {
        checkRow(snapshot, row);
        return snapshot.typeIndex[row] === typeIndex;
      });
      // The hit unit may project just outside the window, so it can be missing from onScreen.
      if (!sameType.includes(hit.row)) sameType.push(hit.row);
      setSelection(ownUnitRefs(sameType.sort((a, b) => a - b)), 'units');
    },

    boxSelect(rows, shift) {
      const refs = ownUnitRefs(rows);
      if (!shift) setSelection(refs, 'units');
      else if (refs.length === 0) return;
      else if (selectionKind === 'units') setSelection([...selection, ...refs.filter((ref) => !containsRef(selection, ref))], 'units');
      else setSelection(refs, 'units');
    },

    rightClick(hit, shift = false, ctrl = false) {
      if (mode.kind !== 'idle') {
        toIdle();
        return;
      }
      if (selectionKind === 'units') orderFromIdle(hit, shift, ctrl);
      else if (selectionKind === 'structure') rallyFromIdle(hit);
    },

    pointerMove(hit) {
      lastPointer = pointOf(hit);
      const place = placeMode();
      if (place === null || lastPointer === null) return;
      const tile = footprintTile(lastPointer, place.footprint);
      if (place.tile !== null && place.tile.x === tile.x && place.tile.y === tile.y) return;
      placeAt(place, tile);
    },

    startAttackMove() {
      if (selectionKind === 'units' && mode.kind !== 'attackMove') setMode({ kind: 'attackMove' });
    },

    startPatrol() {
      if (selectionKind === 'units' && mode.kind !== 'patrol') setMode({ kind: 'patrol' });
    },

    startGuard() {
      if (selectionKind === 'units' && mode.kind !== 'guard') setMode({ kind: 'guard' });
    },

    startForceFire() {
      if (selectionKind === 'units' && mode.kind !== 'forceFire') setMode({ kind: 'forceFire' });
    },

    stop() {
      if (selectionKind === 'units') deps.send({ type: 'stop', units: copyRefs(selection) });
    },

    hold() {
      if (selectionKind === 'units') deps.send({ type: 'hold', units: copyRefs(selection) });
    },

    startPlacing(typeIndex) {
      if (!Number.isInteger(typeIndex) || typeIndex < 0 || typeIndex >= unitTypes.length) {
        throw new Error(`controller: unknown type index ${typeIndex}`);
      }
      if (!isBuildEnabled(typeIndex)) return;
      const footprint = unitTypes[typeIndex].structure?.footprint;
      if (footprint === undefined) throw new Error(`controller: type ${unitTypes[typeIndex].id} has a build button but no footprint`);
      const place: PlaceMode = { kind: 'place', typeIndex, footprint, tile: null, refusal: 'pending' };
      if (lastPointer === null) setMode(place);
      else placeAt(place, footprintTile(lastPointer, footprint));
    },

    startTargeting() {
      const row = selectedStructureRow();
      if (row < 0) return;
      const button = fireButton(requireLatest(), viewer, row);
      if (button === null || !button.enabled) return;
      setMode({ kind: 'target', structure: { ...selection[0] }, reinforce: button.reinforce });
    },

    buyPower(power) {
      const button = powerButtons(requireLatest(), viewer).find((b) => b.power === power);
      if (button !== undefined && button.state === 'buy') deps.send({ type: 'buyPower', power });
    },

    usePower(power) {
      const button = powerButtons(requireLatest(), viewer).find((b) => b.power === power);
      if (button === undefined || button.state !== 'ready') return;
      if (button.aim === 'none') deps.send({ type: 'cast', power, x: 0, y: 0, units: [] });
      else if (button.aim === 'units') {
        if (selectionKind === 'units') deps.send({ type: 'cast', power, x: 0, y: 0, units: copyRefs(selection) });
      } else setMode({ kind: 'power', power, radius: button.radius, known: button.aim === 'known' });
    },

    train(typeIndex) {
      // From unitTypes.length on: the research of an upgrade of the match data (section 3.3).
      if (!Number.isInteger(typeIndex) || typeIndex < 0 || typeIndex >= unitTypes.length + MATCH_UPGRADES.length) {
        throw new Error(`controller: unknown type index ${typeIndex}`);
      }
      const row = selectedStructureRow();
      if (row < 0) return;
      const snapshot = requireLatest();
      const enabled = trainButtons(snapshot, viewer, unitTypes, deps.maxUnitsPerPlayer, row).some(
        (button) => button.typeIndex === typeIndex && button.enabled,
      );
      if (enabled) deps.send({ type: 'train', structure: refAt(snapshot, row), typeIndex });
    },

    cancelEntry(slot) {
      const row = selectedStructureRow();
      if (row < 0) return;
      const snapshot = requireLatest();
      if (Number.isInteger(slot) && slot >= 0 && slot < snapshot.queueLength[row]) {
        deps.send({ type: 'cancel', structure: refAt(snapshot, row), slot });
      }
    },

    cancel() {
      if (mode.kind !== 'idle') toIdle();
      else clearSelection();
    },

    assignGroup(group) {
      groups[checkGroup(group)] = copyRefs(selection);
    },

    recallGroup(group) {
      const live = liveOwn(groups[checkGroup(group)]);
      if (live.length > 0) setSelection(live, kindOfRefs(live));
    },

    onProbe(request, refusal) {
      if (refusal !== null && !BUILD_REFUSALS.includes(refusal)) throw new Error(`controller: unknown build refusal ${String(refusal)}`);
      const place = placeMode();
      if (place === null || request !== lastRequest || place.refusal === refusal) return;
      setMode({ ...place, refusal });
    },

    capturePointAt,

    orderTo(x, z) {
      if (selectionKind !== 'units') return;
      if (mode.kind === 'attackMove') {
        sendUnitOrder('attackMove', { x, z }, 'attack');
        toIdle();
      } else {
        sendUnitOrder('move', { x, z }, 'move');
      }
    },
  };
}
