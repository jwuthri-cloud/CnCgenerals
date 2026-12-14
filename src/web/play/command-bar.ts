// Command bar of the match page (docs/spike/play-spec.md, section 12): the selection panel and the
// command grid. Buttons stay the same DOM nodes while they stay in the grid; the grid changes its
// set of buttons only while no pointer is pressed on it, so that a click is never lost.

import { MATCH_UPGRADES } from '../../data/match-data.ts';
import type { UnitTypeDef } from '../../sim/index.ts';
import type { Snapshot } from '../../play/protocol.ts';
import type { Controller, MatchView, Mode } from '../../play/types.ts';
import { TYPE_LABELS, queueOf, shownBuildButtons, summarize, trainButtons } from '../../play/hud-model.ts';
import { GRID_REVISION_ATTRIBUTE, button, element, hasKeys, setAttribute, setHidden, setText, setWidthPercent, syncChildren } from './dom.ts';
import { EMPTY_PANEL, commandEntries, panelContent } from './hud-text.ts';
import type { GridEntry, PanelContent, PanelLine } from './hud-text.ts';

export type CommandBarDeps = {
  viewer: number;
  view: MatchView;
  controller: Controller;
  unitTypes: readonly UnitTypeDef[];
  maxUnitsPerPlayer: number;
};

export type CommandBar = { readonly root: HTMLElement; update(snapshot: Snapshot): void; dispose(): void };

export function createCommandBar(deps: CommandBarDeps): CommandBar {
  const { controller, unitTypes } = deps;
  // A research button's id is an upgrade's; its code is types + u (section 3.3).
  const typeIndexById = new Map([
    ...unitTypes.map((unitType, index): [string, number] => [unitType.id, index]),
    ...MATCH_UPGRADES.map((upgrade, u): [string, number] => [upgrade.id, unitTypes.length + u]),
  ]);

  const root = element('div', 'play-panel play-command');
  const panel = element('div', 'play-selection');
  const title = element('div', 'play-selection-title');
  const lines = element('div', 'play-selection-lines');
  const hint = element('div', 'play-hint');
  panel.append(title, lines, hint);
  const grid = element('div', 'play-grid');
  root.append(panel, grid);

  let shownRevision = -1;
  let shownTick = -1;
  let pressedOnGrid = false;
  // Set when a grid change waited for a released pointer; the next update builds it.
  let gridBehind = false;

  grid.addEventListener('pointerdown', onGridPointerDown);
  grid.addEventListener('click', onGridClick);
  lines.addEventListener('wheel', onLinesWheel, { passive: true });
  window.addEventListener('pointerup', onPointerReleased);
  window.addEventListener('pointercancel', onPointerReleased);

  function onGridPointerDown(event: PointerEvent): void {
    if (event.button === 0) pressedOnGrid = true;
  }

  function onPointerReleased(): void {
    pressedOnGrid = false;
  }

  /** On narrow or short windows the lines can be longer than the panel: then the wheel scrolls them instead of zooming the camera. */
  function onLinesWheel(event: WheelEvent): void {
    if (lines.scrollHeight > lines.clientHeight) event.stopPropagation();
  }

  function onGridClick(event: MouseEvent): void {
    const target = (event.target as HTMLElement).closest('button');
    if (target === null || target.disabled) return;
    switch (target.dataset.action) {
      case 'attack-move': controller.startAttackMove(); return;
      case 'stop': controller.stop(); return;
      case 'hold': controller.hold(); return;
      case 'guard': controller.startGuard(); return;
      case 'patrol': controller.startPatrol(); return;
      case 'force-fire': controller.startForceFire(); return;
      case 'build': controller.startPlacing(typeIndexOf(target)); return;
      case 'train': controller.train(typeIndexOf(target)); return;
      default: throw new Error(`command button with unknown action ${JSON.stringify(target.dataset.action)}`);
    }
  }

  function typeIndexOf(target: HTMLElement): number {
    const id = target.dataset.type;
    const index = id === undefined ? undefined : typeIndexById.get(id);
    if (index === undefined) throw new Error(`command button with unknown type ${JSON.stringify(id)}`);
    return index;
  }

  function update(snapshot: Snapshot): void {
    const revision = controller.revision;
    if (revision === shownRevision && snapshot.tick === shownTick && !gridBehind) return;
    shownRevision = revision;
    shownTick = snapshot.tick;
    const rows = selectedRows();
    const structureRow = controller.selectionKind === 'structure' && rows.length === 1 ? rows[0] : -1;
    showPanel(rows.length === 0 ? EMPTY_PANEL : panelOf(snapshot, rows, structureRow));
    setText(hint, modeHint(controller.mode, unitTypes));
    showGrid(gridEntries(snapshot, structureRow), revision);
  }

  function selectedRows(): number[] {
    const rows: number[] = [];
    for (const ref of controller.selection) {
      const row = deps.view.rowOf(ref);
      if (row >= 0) rows.push(row);
    }
    return rows;
  }

  function panelOf(snapshot: Snapshot, rows: readonly number[], structureRow: number): PanelContent {
    const summary = summarize(snapshot, rows, unitTypes);
    const producer = structureRow >= 0 && (unitTypes[snapshot.typeIndex[structureRow]].structure?.produces.length ?? 0) > 0;
    return panelContent(summary, producer ? queueOf(snapshot, structureRow, unitTypes) : null);
  }

  function gridEntries(snapshot: Snapshot, structureRow: number): GridEntry[] {
    const train = structureRow >= 0 ? trainButtons(snapshot, deps.viewer, unitTypes, deps.maxUnitsPerPlayer, structureRow) : [];
    const build = shownBuildButtons(snapshot, deps.viewer, unitTypes, controller.selectionKind, structureRow);
    return commandEntries(controller.selectionKind, controller.mode, train, build);
  }

  function showPanel(content: PanelContent): void {
    setText(title, content.title);
    syncChildren(lines, content.lines, (line) => line.key, createLine, updateLine);
  }

  function showGrid(entries: readonly GridEntry[], revision: number): void {
    const sameButtons = hasKeys(grid, entries.map((entry) => entry.key));
    gridBehind = !sameButtons && pressedOnGrid;
    if (gridBehind) return;
    syncChildren(grid, entries, (entry) => entry.key, createCommandButton, updateCommandButton);
    setAttribute(grid, GRID_REVISION_ATTRIBUTE, String(revision));
  }

  function dispose(): void {
    grid.removeEventListener('pointerdown', onGridPointerDown);
    grid.removeEventListener('click', onGridClick);
    lines.removeEventListener('wheel', onLinesWheel);
    window.removeEventListener('pointerup', onPointerReleased);
    window.removeEventListener('pointercancel', onPointerReleased);
    root.remove();
  }

  return { root, update, dispose };
}

function modeHint(mode: Mode, unitTypes: readonly UnitTypeDef[]): string {
  switch (mode.kind) {
    case 'idle': return '';
    case 'attackMove': return 'Attack move: left click a target point; Shift + click queues more. Right click or Esc cancels.';
    case 'patrol': return 'Patrol: left click the far end. Right click or Esc cancels.';
    case 'guard': return 'Guard: left click a point or a unit. Right click or Esc cancels.';
    case 'forceFire': return 'Force fire: left click the ground or any unit. Right click or Esc cancels.';
    case 'place': return `Place the ${typeLabel(unitTypes, mode.typeIndex)}: left click to build, hold Shift to build more. Right click or Esc cancels.`;
    case 'target': return mode.reinforce ? 'Call reserves: left click an own Headquarters or Forward Post.' : 'Fire: left click a target point. Right click or Esc cancels.';
    case 'power': return mode.known ? 'Power: left click a point you see or a remembered enemy structure. Right click or Esc cancels.' : 'Power: left click any point. Right click or Esc cancels.';
  }
}

function typeLabel(unitTypes: readonly UnitTypeDef[], typeIndex: number): string {
  const unitType = unitTypes[typeIndex];
  const label = unitType === undefined ? undefined : TYPE_LABELS[unitType.id];
  if (label === undefined) throw new Error(`no label for type index ${typeIndex}`);
  return label;
}

function createLine(): HTMLElement {
  const node = element('div', 'play-line');
  const bar = element('div', 'play-bar');
  bar.append(element('div', 'play-bar-fill'));
  node.append(element('span', 'play-line-label'), element('span', 'play-line-value'), bar);
  return node;
}

function updateLine(node: HTMLElement, line: PanelLine): void {
  const [label, value, bar] = Array.from(node.children) as HTMLElement[];
  setText(label, line.label);
  setText(value, line.value);
  setHidden(bar, line.bar === null);
  setAttribute(bar, 'data-kind', line.barKind);
  if (line.bar !== null) setWidthPercent(bar.firstElementChild as HTMLElement, line.bar);
}

function createCommandButton(): HTMLElement {
  const node = button('play-command-button');
  node.append(
    element('span', 'play-command-label'),
    element('span', 'play-command-detail'),
    element('span', 'play-command-reason'),
    element('span', 'play-command-hotkey'),
  );
  return node;
}

function updateCommandButton(node: HTMLElement, entry: GridEntry): void {
  const target = node as HTMLButtonElement;
  const [label, detail, reason, hotkey] = Array.from(target.children) as HTMLElement[];
  setAttribute(target, 'data-action', entry.action);
  setAttribute(target, 'data-type', entry.typeId);
  setAttribute(target, 'data-hotkey', entry.hotkey);
  setAttribute(target, 'title', entry.title);
  if (target.disabled === entry.enabled) target.disabled = !entry.enabled;
  target.classList.toggle('play-active', entry.active);
  setText(label, entry.label);
  setText(detail, entry.detail ?? '');
  setHidden(detail, entry.detail === null);
  setText(reason, entry.reason ?? '');
  setHidden(reason, entry.reason === null);
  setText(hotkey, entry.hotkey ?? '');
}
