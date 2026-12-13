// Pure rules of the match page input (docs/spike/play-spec.md, section 12 "Input"): which key means
// what, click against drag, the double-click rule and screen-edge pan. No DOM access here, so the
// rules can be tested in Node.

import { FP_ONE } from '../../sim/index.ts';
import type { UnitTypeDef } from '../../sim/index.ts';
import type { Snapshot } from '../../play/protocol.ts';
import type { GroundPoint } from '../../play/types.ts';

/** A press and release at most this far apart (CSS pixels) is a click, not a drag. */
export const CLICK_SLOP_PX = 4;
/** Two clicks at most this far apart in time and space are a double click. */
export const DOUBLE_CLICK_MS = 300;
export const DOUBLE_CLICK_SLOP_PX = 6;
/** In full screen the camera pans while the pointer is this close to a screen edge. */
export const EDGE_PAN_PX = 12;

/** WheelEvent.deltaMode values and the pixels one unit of each stands for. */
const WHEEL_MODE_PIXEL = 0;
const WHEEL_MODE_LINE = 1;
const WHEEL_MODE_PAGE = 2;
const WHEEL_LINE_PIXELS = 16;
const WHEEL_PAGE_PIXELS = 800;

/** Letters of the command buttons: A, S, D, G, L and K for unit orders, then the build and train buttons by position. */
export const COMMAND_HOTKEYS: readonly string[] = ['A', 'S', 'D', 'G', 'L', 'K', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', 'Q', 'W', 'E', 'R', 'T', 'Y'];

export type PointerSample = { timeMs: number; x: number; y: number };

export function isClick(startX: number, startY: number, endX: number, endY: number): boolean {
  return withinDistance(endX - startX, endY - startY, CLICK_SLOP_PX);
}

/** `previous` is the last click that was not part of a double click, or null. */
export function isDoubleClick(previous: PointerSample | null, current: PointerSample): boolean {
  if (previous === null) return false;
  const elapsed = current.timeMs - previous.timeMs;
  return elapsed >= 0 && elapsed <= DOUBLE_CLICK_MS && withinDistance(current.x - previous.x, current.y - previous.y, DOUBLE_CLICK_SLOP_PX);
}

function withinDistance(dx: number, dy: number, limit: number): boolean {
  return dx * dx + dy * dy <= limit * limit;
}

export type Box = { left: number; top: number; right: number; bottom: number };

export function boxBetween(startX: number, startY: number, endX: number, endY: number): Box {
  return { left: Math.min(startX, endX), top: Math.min(startY, endY), right: Math.max(startX, endX), bottom: Math.max(startY, endY) };
}

/** The fields of a KeyboardEvent that the rules read. */
export type KeyInput = { key: string; code: string; ctrlKey: boolean; metaKey: boolean; altKey: boolean; repeat: boolean };

export type KeyCommand =
  /** Press the command button that shows this hotkey letter. */
  | { kind: 'hotkey'; letter: string }
  | { kind: 'cancel' }
  | { kind: 'recall-group'; group: number }
  | { kind: 'assign-group'; group: number }
  | { kind: 'centre-base' }
  | { kind: 'pause' }
  | { kind: 'full-screen' };

/**
 * The one-shot command of a key press, or null. `commands` is false in watch mode: then only pause
 * and full screen remain. Auto-repeat never repeats a one-shot command. Ctrl, Cmd or Alt turn every
 * key off except Ctrl or Cmd with a digit, which stores a group.
 */
export function keyCommand(input: KeyInput, commands: boolean): KeyCommand | null {
  if (input.repeat) return null;
  const group = groupDigit(input.code);
  if (group !== null) {
    if (!commands || input.altKey) return null;
    return input.ctrlKey || input.metaKey ? { kind: 'assign-group', group } : { kind: 'recall-group', group };
  }
  if (input.ctrlKey || input.metaKey || input.altKey) return null;
  const letter = input.key.length === 1 ? input.key.toUpperCase() : '';
  if (letter === 'P') return { kind: 'pause' };
  if (letter === 'F') return { kind: 'full-screen' };
  if (!commands) return null;
  if (input.key === 'Escape') return { kind: 'cancel' };
  if (letter === 'H' || input.code === 'Space') return { kind: 'centre-base' };
  if (COMMAND_HOTKEYS.includes(letter)) return { kind: 'hotkey', letter };
  return null;
}

/** Group number of the digit keys 1 to 9 of the main row, by position (independent of the layout), or null. */
function groupDigit(code: string): number | null {
  const match = /^Digit([1-9])$/.exec(code);
  return match === null ? null : Number(match[1]);
}

export type PanDirection = 'left' | 'right' | 'up' | 'down';

export function panDirection(code: string): PanDirection | null {
  switch (code) {
    case 'ArrowLeft': return 'left';
    case 'ArrowRight': return 'right';
    case 'ArrowUp': return 'up';
    case 'ArrowDown': return 'down';
    default: return null;
  }
}

/** Pan input in [-1, 1]: `across` to the right, `ahead` away from the viewer (up on the screen). */
export type PanInput = { across: number; ahead: number };

export function edgePan(x: number, y: number, width: number, height: number): PanInput {
  const across = x < EDGE_PAN_PX ? -1 : x >= width - EDGE_PAN_PX ? 1 : 0;
  const ahead = y < EDGE_PAN_PX ? 1 : y >= height - EDGE_PAN_PX ? -1 : 0;
  return { across, ahead };
}

/** Held arrow keys plus the edge pan, each axis clamped to [-1, 1]. */
export function combinePan(held: ReadonlySet<PanDirection>, edge: PanInput): PanInput {
  const across = Number(held.has('right')) - Number(held.has('left')) + edge.across;
  const ahead = Number(held.has('up')) - Number(held.has('down')) + edge.ahead;
  return { across: clampUnit(across), ahead: clampUnit(ahead) };
}

function clampUnit(value: number): number {
  return Math.min(1, Math.max(-1, value));
}

export function wheelPixels(deltaY: number, deltaMode: number): number {
  switch (deltaMode) {
    case WHEEL_MODE_PIXEL: return deltaY;
    case WHEEL_MODE_LINE: return deltaY * WHEEL_LINE_PIXELS;
    case WHEEL_MODE_PAGE: return deltaY * WHEEL_PAGE_PIXELS;
    default: throw new Error(`unknown wheel delta mode ${deltaMode}`);
  }
}

/** World centre of the player's structure with the lowest entity index, or null when it has none. */
export function firstStructureCentre(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[]): GroundPoint | null {
  // Rows are in ascending entity index, so the first match is the lowest index.
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] !== player) continue;
    const unitType = unitTypes[snapshot.typeIndex[row]];
    if (unitType === undefined) throw new Error(`snapshot row ${row} has unknown type index ${snapshot.typeIndex[row]}`);
    if (unitType.structure === undefined) continue;
    return { x: snapshot.x[row] / FP_ONE, z: snapshot.y[row] / FP_ONE };
  }
  return null;
}
