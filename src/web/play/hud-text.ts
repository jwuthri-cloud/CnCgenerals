// Pure parts of the match HUD (docs/spike/play-spec.md, section 12): what the command grid holds,
// the lines of the selection panel, the end screen result and the short texts. No DOM access here,
// so these rules can be tested in Node.

import type { MatchResult } from '../../match/match.ts';
import type { ButtonState, Mode, Notice, QueueView, SelectionSummary } from '../../play/types.ts';

export const TEAM_COLORS: readonly string[] = ['#2f6fe4', '#d8433a'];
/** The team colours, darker: structures remembered under the fog. */
export const REMEMBERED_COLORS: readonly string[] = ['#1d438a', '#83291f'];
const PLAYER_NAMES: readonly string[] = ['Blue', 'Red'];

/**
 * Hotkeys of the build and train buttons by their position in the grid. Past N the top row, so every product
 * slot of the 5 x 3 command card of Rts.Run has a key (A, S, P, F and H are taken); the C# HUD added them first.
 */
export const POSITION_HOTKEYS: readonly string[] = ['Z', 'X', 'C', 'V', 'B', 'N', 'M', 'Q', 'W', 'E', 'R', 'T', 'Y'];

export function playerName(player: number): string {
  return lookUpPlayer(PLAYER_NAMES, player);
}

export function teamColor(player: number): string {
  return lookUpPlayer(TEAM_COLORS, player);
}

export function rememberedColor(player: number): string {
  return lookUpPlayer(REMEMBERED_COLORS, player);
}

function lookUpPlayer(table: readonly string[], player: number): string {
  const value = table[player];
  if (value === undefined) throw new Error(`the match page knows players 0 to ${table.length - 1}, got ${player}`);
  return value;
}

export function noticeText(notice: Notice): string {
  switch (notice) {
    case 'rejected': return 'Order rejected';
    case 'cannot-place': return 'Cannot build here';
    case 'cannot-target': return 'Target an own Headquarters or Forward Post';
    case 'not-known': return 'Target a point you see or a remembered enemy structure';
  }
}

/** 0 to 1 as a whole percentage, rounded down so that 100% means done. */
export function percentText(fraction: number): string {
  return `${Math.floor(Math.min(1, Math.max(0, fraction)) * 100)}%`;
}

export type GridAction = 'build' | 'train' | 'attack-move' | 'stop' | 'hold' | 'guard' | 'patrol' | 'force-fire';

/** One button of the command grid, ready to show. */
export type GridEntry = {
  /** Stable identity of the button across rebuilds. */
  key: string;
  action: GridAction;
  /** Type id for build and train buttons. */
  typeId: string | null;
  label: string;
  /** "500 · 15 s" for build and train buttons. */
  detail: string | null;
  hotkey: string | null;
  enabled: boolean;
  /** Why the button is disabled, in words. */
  reason: string | null;
  title: string;
  /** The order or the structure that the current mode is about to give. */
  active: boolean;
};

/**
 * The grid, in this order: the unit orders when units are selected (Attack move A, Stop S, Hold
 * position D, Guard G, Patrol L, Force fire K: letters no product button uses); the train
 * buttons of the selected structure (empty unless it is a complete production structure); then
 * the build buttons the selection shows (shownBuildButtons of hud-model.ts: with nothing or the
 * headquarters selected). Train and build buttons take their hotkeys from their position among
 * those buttons, so that no letter means two buttons.
 */
export function commandEntries(
  selectionKind: 'none' | 'units' | 'structure',
  mode: Mode,
  train: readonly ButtonState[],
  build: readonly ButtonState[],
): GridEntry[] {
  if (train.length > 0 && selectionKind !== 'structure') {
    throw new Error(`train buttons need a selected structure, the selection is "${selectionKind}"`);
  }
  const orders = selectionKind === 'units'
    ? [
        orderEntry('attack-move', 'Attack move', 'A', 'Move and fight every enemy on the way; Shift + click queues more', mode.kind === 'attackMove'),
        orderEntry('stop', 'Stop', 'S', 'Drop every order; the units still fight enemies that come in sight', false),
        orderEntry('hold', 'Hold position', 'D', 'Stay put: fire at enemies in range, never move to chase', false),
        orderEntry('guard', 'Guard', 'G', 'Guard a point: fight enemies that come near it, then return', mode.kind === 'guard'),
        orderEntry('patrol', 'Patrol', 'L', 'Patrol between here and a point, fighting on the way', mode.kind === 'patrol'),
        orderEntry('force-fire', 'Force fire', 'K', 'Fire at the ground or at any unit, own ones too (also Ctrl + right click)', mode.kind === 'forceFire'),
      ]
    : [];
  const shown = [
    ...train.map((button) => ({ button, action: 'train' as const })),
    ...build.map((button) => ({ button, action: 'build' as const })),
  ];
  const products = shown.map(({ button, action }, position) => {
    const active = action === 'build' && mode.kind === 'place' && mode.typeIndex === button.typeIndex;
    return productEntry(action, button, POSITION_HOTKEYS[position] ?? null, active);
  });
  return [...orders, ...products];
}

function orderEntry(action: 'attack-move' | 'stop' | 'hold' | 'guard' | 'patrol' | 'force-fire', label: string, hotkey: string, description: string, active: boolean): GridEntry {
  return { key: action, action, typeId: null, label, detail: null, hotkey, enabled: true, reason: null, title: `${label} [${hotkey}]: ${description}`, active };
}

function productEntry(action: 'build' | 'train', button: ButtonState, hotkey: string | null, active: boolean): GridEntry {
  const detail = `${button.cost} · ${button.seconds} s`;
  const reason = reasonText(button);
  const titleParts = [`${action === 'build' ? 'Build' : 'Train'} ${button.label}${hotkey === null ? '' : ` [${hotkey}]`}`, `${button.cost} credits, ${button.seconds} s`];
  if (button.effect !== undefined) titleParts.push(button.effect);
  if (reason !== null) titleParts.push(reason);
  return {
    key: `${action}:${button.id}`,
    action,
    typeId: button.id,
    label: button.label,
    detail,
    hotkey,
    enabled: button.enabled,
    reason,
    title: titleParts.join(' · '),
    active,
  };
}

export function reasonText(button: ButtonState): string | null {
  if (button.enabled) return null;
  switch (button.reason) {
    case 'credits': return 'Not enough credits';
    case 'requires':
      if (button.missing.length === 0) throw new Error(`button ${button.id}: reason "requires" with no missing structure`);
      return `Needs ${button.missing.join(', ')}`;
    case 'pads-full': return 'No free pad';
    case 'queue-full': return 'Queue is full';
    case 'unit-cap': return 'Unit limit reached';
    case 'researched': return 'Researched';
    case 'researching': return 'Researching';
    case 'limit': return 'One superweapon per player';
    case null: throw new Error(`button ${button.id} is disabled without a reason`);
  }
}

/** One line of the selection panel. `bar` is a fill fraction from 0 to 1. */
export type PanelLine = { key: string; label: string; value: string; bar: number | null; barKind: 'health' | 'progress' | null };

export type PanelContent = { title: string; lines: PanelLine[] };

export const EMPTY_PANEL: PanelContent = { title: 'Nothing selected', lines: [] };

/**
 * Lines of the selection panel: one per type for several entities; hit points, veterancy level
 * (from Seasoned up), cargo and construction for one entity; then the production queue when `queue` is given.
 */
export function panelContent(summary: SelectionSummary, queue: QueueView | null): PanelContent {
  const lines: PanelLine[] = [];
  const single = summary.single;
  if (single === null) {
    for (const group of summary.groups) {
      lines.push({ key: `group:${group.typeIndex}`, label: `${group.count} × ${group.label}`, value: `${group.hp} / ${group.maxHp}`, bar: fraction(group.hp, group.maxHp), barKind: 'health' });
    }
  } else {
    lines.push({ key: 'hp', label: 'Health', value: `${single.hp} / ${single.maxHp}`, bar: fraction(single.hp, single.maxHp), barKind: 'health' });
    if (single.level > 0) lines.push({ key: 'level', label: 'Veterancy', value: single.levelName, bar: null, barKind: null });
    if (single.cargo !== null) {
      lines.push({ key: 'cargo', label: 'Cargo', value: `${single.cargo.carried} / ${single.cargo.capacity}`, bar: fraction(single.cargo.carried, single.cargo.capacity), barKind: 'progress' });
    }
    if (single.construction !== null) {
      lines.push({ key: 'construction', label: 'Construction', value: percentText(single.construction), bar: single.construction, barKind: 'progress' });
    }
  }
  if (queue !== null) lines.push(...queueLines(queue));
  return { title: summary.title, lines };
}

function queueLines(queue: QueueView): PanelLine[] {
  if (queue.entries.length === 0) return [{ key: 'queue-empty', label: 'Queue', value: 'empty', bar: null, barKind: null }];
  return queue.entries.map((entry, position) => {
    if (position > 0) return { key: `queue:${position}`, label: `${position + 1}. ${entry.label}`, value: 'queued', bar: null, barKind: null };
    const value = queue.waiting ? 'waiting for space' : percentText(queue.progress);
    return { key: 'queue:0', label: `1. ${entry.label}`, value, bar: queue.progress, barKind: 'progress' };
  });
}

function fraction(part: number, whole: number): number {
  if (whole <= 0) throw new Error(`a bar needs a positive whole, got ${whole}`);
  return Math.min(1, Math.max(0, part / whole));
}

export type EndResultKey = 'victory' | 'defeat' | 'draw' | 'time-limit' | `winner-${number}`;

/** The `data-result` of the end screen: from the viewer's side when there is one, else the winner's colour. */
export function endResultKey(result: Pick<MatchResult, 'winner' | 'reason'>, viewer: number | null): EndResultKey {
  if (result.winner === null) {
    if (result.reason === 'elimination') throw new Error('a match that ended by elimination needs a winner');
    return result.reason;
  }
  if (viewer === null) return `winner-${result.winner}`;
  return result.winner === viewer ? 'victory' : 'defeat';
}

export function endTitle(key: EndResultKey): string {
  switch (key) {
    case 'victory': return 'Victory';
    case 'defeat': return 'Defeat';
    case 'draw': return 'Draw';
    case 'time-limit': return 'Time is up: no winner';
    default: return `${playerName(Number(key.slice('winner-'.length)))} wins`;
  }
}
