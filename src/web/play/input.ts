// Mouse and keyboard of the match page (docs/spike/play-spec.md, section 12 "Input"). The pointer
// acts on the game only when it presses the overlay itself, not a HUD panel inside it. The rules
// that need no DOM are in input-rules.ts.

import { MATCH_UNIT_TYPES } from '../../data/match-data.ts';
import { isHeadquarters } from '../../play/hud-model.ts';
import type { Snapshot } from '../../play/protocol.ts';
import type { CameraControl, Controller, GroundPoint, Hit, HitTester, MatchView } from '../../play/types.ts';
import { GRID_REVISION_ATTRIBUTE, GRID_SELECTOR, capturePointer, element } from './dom.ts';
import {
  boxBetween,
  combinePan,
  edgePan,
  firstStructureCentre,
  isClick,
  isDoubleClick,
  keyCommand,
  panDirection,
  wheelPixels,
} from './input-rules.ts';
import type { KeyCommand, PanDirection, PointerSample } from './input-rules.ts';

export type InputDeps = {
  overlay: HTMLElement;
  controller: Controller | null;   // null in watch mode
  hitTester: HitTester;
  camera: CameraControl;
  view: MatchView;
  togglePause(): void;
  /** The ground point under a pixel (ScreenMapper.groundAt): the placement ghost follows the ground, not the units on it. */
  groundAt(clientX: number, clientY: number): GroundPoint | null;
  /** Rebuilds the command grid now if it is behind the controller, so that a hotkey presses what the state shows. */
  refreshCommands(): void;
};

/** The human player is player 0 (play-spec section 13); the input has no other source for it. */
const HUMAN_PLAYER = 0;
const LEFT_BUTTON = 0;
const RIGHT_BUTTON = 2;

type Drag = { pointerId: number; startX: number; startY: number };

export function createInput(deps: InputDeps): { update(): void; dispose(): void } {
  const { overlay, controller, hitTester, camera } = deps;
  const heldPan = new Set<PanDirection>();
  const box = element('div', 'play-drag-box');
  box.hidden = true;
  overlay.append(box);

  // Last pointer position over the window; `onOverlay` = over the overlay itself, not a HUD panel.
  const pointer = { known: false, x: 0, y: 0, onOverlay: false };
  let drag: Drag | null = null;
  let lastClick: PointerSample | null = null;

  function onPointerDown(event: PointerEvent): void {
    if (controller === null || event.target !== overlay) return;
    if (event.button === RIGHT_BUTTON) {
      lastClick = null;
      controller.rightClick(hitTester.hitAt(event.clientX, event.clientY), event.shiftKey, event.ctrlKey || event.metaKey);
      return;
    }
    if (event.button !== LEFT_BUTTON) return;
    const modeKind = controller.mode.kind;
    if (modeKind === 'place' || modeKind === 'attackMove' || modeKind === 'patrol' || modeKind === 'guard' || modeKind === 'forceFire') {
      lastClick = null;
      controller.leftClick(hitTester.hitAt(event.clientX, event.clientY), event.shiftKey);
      return;
    }
    drag = { pointerId: event.pointerId, startX: event.clientX, startY: event.clientY };
    capturePointer(overlay, event.pointerId);
  }

  function onPointerMove(event: PointerEvent): void {
    pointer.known = true;
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    pointer.onOverlay = event.target === overlay;
    if (drag !== null && event.pointerId === drag.pointerId) showBox(drag, event.clientX, event.clientY);
  }

  function onPointerUp(event: PointerEvent): void {
    if (controller === null || drag === null || event.pointerId !== drag.pointerId) return;
    const { startX, startY } = drag;
    endDrag();
    const x = event.clientX;
    const y = event.clientY;
    if (!isClick(startX, startY, x, y)) {
      lastClick = null;
      const area = boxBetween(startX, startY, x, y);
      controller.boxSelect(hitTester.unitsInBox(area.left, area.top, area.right, area.bottom), event.shiftKey);
      return;
    }
    const click: PointerSample = { timeMs: event.timeStamp, x, y };
    const hit = hitTester.hitAt(x, y);
    if (isDoubleClick(lastClick, click)) {
      lastClick = null;
      controller.doubleClick(hit, hitTester.unitsInBox(0, 0, window.innerWidth, window.innerHeight));
    } else {
      lastClick = click;
      controller.leftClick(hit, event.shiftKey);
    }
  }

  function onPointerAbort(event: PointerEvent): void {
    if (drag !== null && event.pointerId === drag.pointerId) endDrag();
  }

  function showBox(current: Drag, x: number, y: number): void {
    if (isClick(current.startX, current.startY, x, y)) {
      box.hidden = true;
      return;
    }
    const area = boxBetween(current.startX, current.startY, x, y);
    box.style.left = `${area.left}px`;
    box.style.top = `${area.top}px`;
    box.style.width = `${area.right - area.left}px`;
    box.style.height = `${area.bottom - area.top}px`;
    box.hidden = false;
  }

  function endDrag(): void {
    drag = null;
    box.hidden = true;
  }

  function onContextMenu(event: MouseEvent): void {
    event.preventDefault();
  }

  function onWheel(event: WheelEvent): void {
    event.preventDefault();
    camera.zoom(wheelPixels(event.deltaY, event.deltaMode));
  }

  function onKeyDown(event: KeyboardEvent): void {
    if (isTextField(event.target)) return;
    const direction = panDirection(event.code);
    if (direction !== null) {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      heldPan.add(direction);
      event.preventDefault();
      return;
    }
    const command = keyCommand(event, controller !== null);
    if (command === null) return;
    event.preventDefault();
    run(command);
  }

  function onKeyUp(event: KeyboardEvent): void {
    const direction = panDirection(event.code);
    if (direction !== null) heldPan.delete(direction);
  }

  // Keys released while the window has no focus never send keyup.
  function onBlur(): void {
    heldPan.clear();
  }

  function onPointerLeaveWindow(event: PointerEvent): void {
    if (event.relatedTarget === null) pointer.known = false;
  }

  function run(command: KeyCommand): void {
    switch (command.kind) {
      case 'pause': deps.togglePause(); return;
      case 'full-screen': toggleFullScreen(); return;
    }
    if (controller === null) throw new Error(`key command ${command.kind} needs a controller`);
    switch (command.kind) {
      case 'hotkey': pressCommandButton(controller, command.letter); return;
      case 'cancel': controller.cancel(); return;
      case 'recall-group': controller.recallGroup(command.group); return;
      case 'assign-group': controller.assignGroup(command.group); return;
      case 'centre-base': centreOnBase(); return;
    }
  }

  /**
   * A hotkey presses the button that shows it, so a key and a click take the same path. The grid
   * is brought up to date first; it stays behind only while a pointer is pressed on it, and then
   * it may show other buttons, so the key does nothing.
   */
  function pressCommandButton(active: Controller, letter: string): void {
    deps.refreshCommands();
    const grid = overlay.querySelector<HTMLElement>(GRID_SELECTOR);
    if (grid === null || grid.getAttribute(GRID_REVISION_ATTRIBUTE) !== String(active.revision)) return;
    grid.querySelector<HTMLButtonElement>(`button[data-hotkey="${letter}"]`)?.click();
  }

  function centreOnBase(): void {
    const snapshot = deps.view.latest;
    if (snapshot === null) return;
    const centre = firstStructureCentre(snapshot, HUMAN_PLAYER, MATCH_UNIT_TYPES);
    if (centre !== null) camera.lookAt(centre.x, centre.z);
    selectHeadquarters(snapshot);
  }

  /** H also selects the headquarters, so its structure buttons are one key away from any selection. */
  function selectHeadquarters(snapshot: Snapshot): void {
    if (controller === null || controller.mode.kind !== 'idle') return;
    for (let row = 0; row < snapshot.count; row++) {
      if (snapshot.owner[row] === HUMAN_PLAYER && isHeadquarters(MATCH_UNIT_TYPES[snapshot.typeIndex[row]], MATCH_UNIT_TYPES)) {
        controller.leftClick({ kind: 'entity', row }, false);
        return;
      }
    }
  }

  function update(): void {
    const edge = document.fullscreenElement !== null && pointer.known
      ? edgePan(pointer.x, pointer.y, window.innerWidth, window.innerHeight)
      : { across: 0, ahead: 0 };
    const pan = combinePan(heldPan, edge);
    camera.setPan(pan.across, pan.ahead);
    updatePlacement();
  }

  /**
   * The placement ghost follows the ground under the pointer every frame: the camera can move
   * the ground under a still pointer (wheel, keys, minimap, edge pan). The controller probes
   * only when the tile changes.
   */
  function updatePlacement(): void {
    if (controller === null || controller.mode.kind !== 'place') return;
    if (!pointer.known || !pointer.onOverlay) return;
    controller.pointerMove(groundHit(deps.groundAt(pointer.x, pointer.y)));
  }

  overlay.addEventListener('pointerdown', onPointerDown);
  overlay.addEventListener('pointerup', onPointerUp);
  overlay.addEventListener('pointercancel', onPointerAbort);
  overlay.addEventListener('lostpointercapture', onPointerAbort);
  overlay.addEventListener('contextmenu', onContextMenu);
  overlay.addEventListener('wheel', onWheel, { passive: false });
  window.addEventListener('pointermove', onPointerMove);
  window.addEventListener('pointerout', onPointerLeaveWindow);
  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('keyup', onKeyUp);
  window.addEventListener('blur', onBlur);

  function dispose(): void {
    overlay.removeEventListener('pointerdown', onPointerDown);
    overlay.removeEventListener('pointerup', onPointerUp);
    overlay.removeEventListener('pointercancel', onPointerAbort);
    overlay.removeEventListener('lostpointercapture', onPointerAbort);
    overlay.removeEventListener('contextmenu', onContextMenu);
    overlay.removeEventListener('wheel', onWheel);
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerout', onPointerLeaveWindow);
    window.removeEventListener('keydown', onKeyDown);
    window.removeEventListener('keyup', onKeyUp);
    window.removeEventListener('blur', onBlur);
    camera.setPan(0, 0);
    box.remove();
  }

  return { update, dispose };
}

function groundHit(point: GroundPoint | null): Hit {
  return point === null ? { kind: 'none' } : { kind: 'ground', x: point.x, z: point.z };
}

function isTextField(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement;
}

function toggleFullScreen(): void {
  const request = document.fullscreenElement === null ? document.documentElement.requestFullscreen() : document.exitFullscreen();
  request.catch((error: unknown) => {
    console.error(`full screen: ${error instanceof Error ? error.message : String(error)}`);
  });
}
