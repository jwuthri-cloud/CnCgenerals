// Top bar of the match page (docs/spike/play-spec.md, section 12): credits, units, game clock,
// speed and pause buttons, frames per second. In watch mode: credits, units and structures of
// both players in their colours.

import type { UnitTypeDef } from '../../sim/index.ts';
import type { Snapshot, Speed } from '../../play/protocol.ts';
import type { MatchView } from '../../play/types.ts';
import { formatClock, playerStats } from '../../play/hud-model.ts';
import { button, element, setAttribute, setText } from './dom.ts';
import { playerName, teamColor } from './hud-text.ts';

export type TopBarDeps = {
  /** The human player, or null in watch mode. */
  viewer: number | null;
  view: MatchView;
  unitTypes: readonly UnitTypeDef[];
  maxUnitsPerPlayer: number;
  speeds: readonly Speed[];
  setSpeed(speed: Speed): void;
  setPaused(paused: boolean): void;
  /** The page's pause state, which the P key also changes. */
  paused(): boolean;
  frameRate(): number;
};

export type TopBar = { readonly root: HTMLElement; update(snapshot: Snapshot): void };

type PlayerStatNodes = { player: number; credits: HTMLElement; units: HTMLElement; structures: HTMLElement | null };

export function createTopBar(deps: TopBarDeps, playerCount: number): TopBar {
  const root = element('div', 'play-panel play-top');
  const players = deps.viewer === null
    ? Array.from({ length: playerCount }, (_, player) => watchStats(player))
    : [viewerStats(deps.viewer)];
  const clock = stat('Time', 'clock');
  const speedButtons = deps.speeds.map((speed) => speedButton(speed));
  const pause = button('play-button play-pause', 'Pause');
  pause.dataset.action = 'pause';
  pause.title = 'Pause or resume the game [P]';
  const fps = stat('FPS', 'fps');

  const left = element('div', 'play-group');
  left.append(...players.map((entry) => entry.root));
  const speedGroup = element('div', 'play-group play-speeds');
  speedGroup.append(...speedButtons, pause);
  const right = element('div', 'play-group');
  right.append(speedGroup, fps.root);
  root.append(left, clock.root, right);

  speedGroup.addEventListener('click', (event) => {
    const target = (event.target as HTMLElement).closest('button');
    if (target === null) return;
    if (target === pause) {
      deps.setPaused(!deps.paused());
      showPause();
      return;
    }
    const index = speedButtons.indexOf(target);
    if (index >= 0) deps.setSpeed(deps.speeds[index]);
  });

  function showPause(): void {
    const paused = deps.paused();
    setText(pause, paused ? 'Resume' : 'Pause');
    setAttribute(pause, 'aria-pressed', String(paused));
  }

  function update(snapshot: Snapshot): void {
    for (const entry of players) {
      const stats = playerStats(snapshot, entry.nodes.player, deps.unitTypes, deps.maxUnitsPerPlayer);
      setText(entry.nodes.credits, String(stats.credits));
      setText(entry.nodes.units, entry.nodes.structures === null ? `${stats.units} / ${stats.unitCap}` : String(stats.units));
      if (entry.nodes.structures !== null) setText(entry.nodes.structures, String(stats.structures));
    }
    setText(clock.value, formatClock(snapshot.tick));
    speedButtons.forEach((node, index) => setAttribute(node, 'aria-pressed', String(deps.speeds[index] === deps.view.speed)));
    setText(fps.value, String(Math.round(deps.frameRate())));
    showPause();
  }

  showPause();
  return { root, update };
}

function viewerStats(player: number): { root: HTMLElement; nodes: PlayerStatNodes } {
  const credits = stat('Credits', 'credits', 'play-credits');
  const units = stat('Units', 'units');
  const root = element('div', 'play-group');
  root.append(credits.root, units.root);
  return { root, nodes: { player, credits: credits.value, units: units.value, structures: null } };
}

function watchStats(player: number): { root: HTMLElement; nodes: PlayerStatNodes } {
  const root = element('div', 'play-group play-player');
  root.dataset.player = String(player);
  const name = element('span', 'play-player-name', playerName(player));
  name.style.color = teamColor(player);
  const credits = stat('Credits', 'credits', 'play-credits');
  const units = stat('Units', 'units');
  const structures = stat('Structures', 'structures');
  for (const entry of [credits, units, structures]) entry.value.dataset.player = String(player);
  root.append(name, credits.root, units.root, structures.root);
  return { root, nodes: { player, credits: credits.value, units: units.value, structures: structures.value } };
}

function stat(label: string, name: string, valueClass = ''): { root: HTMLElement; value: HTMLElement } {
  const root = element('div', 'play-stat');
  const value = element('span', `play-value ${valueClass}`.trim(), '-');
  // On the value itself, so that automation reads the number without the label.
  value.dataset.stat = name;
  root.append(element('span', 'play-label', label), value);
  return { root, value };
}

function speedButton(speed: Speed): HTMLButtonElement {
  const node = button('play-button play-speed', speed === 'max' ? 'Max' : `${speed}×`);
  node.dataset.speed = String(speed);
  node.title = speed === 'max' ? 'Run as fast as possible' : `Game speed ${speed}×`;
  return node;
}
