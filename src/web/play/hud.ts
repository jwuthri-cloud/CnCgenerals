// Heads-up display of the match page (docs/spike/play-spec.md, section 12): top bar, command bar,
// minimap, messages and end screen, as plain DOM over the canvas.
//
// `root` is the overlay that takes the pointer for the game. The HUD layer inside it lets the
// pointer through; only its panels take their own clicks. The DOM changes at most 10 times per second.

import type { ResourceNode, UnitTypeDef } from '../../sim/index.ts';
import type { MatchResult } from '../../match/match.ts';
import type { Snapshot, Speed } from '../../play/protocol.ts';
import type { CameraControl, Controller, MapRender, MatchView, Notice, Sight } from '../../play/types.ts';
import { createCommandBar } from './command-bar.ts';
import type { CommandBar } from './command-bar.ts';
import { element } from './dom.ts';
import { createEndScreen } from './end-screen.ts';
import { createMessages } from './messages.ts';
import { createMinimap } from './minimap.ts';
import { createTopBar } from './top-bar.ts';

const REFRESH_INTERVAL_MS = 100;
/** CSS variable of public/play.css: #status and the messages sit below the top bar, which wraps on narrow windows. */
const TOP_BAR_BOTTOM_VARIABLE = '--play-top-bar-bottom';

export type HudDeps = {
  viewer: number | null;
  view: MatchView; sight: Sight; controller: Controller | null;    // controller is null in watch mode
  camera: CameraControl; map: MapRender; nodes: readonly ResourceNode[];
  unitTypes: readonly UnitTypeDef[]; maxUnitsPerPlayer: number;
  speeds: readonly Speed[];
  setSpeed(speed: Speed): void; setPaused(paused: boolean): void;
  /** The page's pause state; the P key changes it too, so the pause button reads it here. */
  paused(): boolean;
  frameRate(): number;
};

export type PlayHud = {
  update(nowMs: number): void;
  /** Rebuilds the command bar now when the controller or the snapshot changed, outside the 10 per second limit. */
  refreshCommands(): void;
  notify(notice: Notice): void;
  showEnd(result: MatchResult): void;
  dispose(): void;
};

/**
 * `deps.viewer` is the player whose credits and buttons the HUD shows: the human player whenever
 * there is a controller (also when the sight shows everything), null only in watch mode.
 * The view must hold the first snapshot already.
 */
export function createPlayHud(root: HTMLElement, deps: HudDeps): PlayHud {
  const { viewer, controller } = deps;
  if (controller !== null && viewer === null) throw new Error('match HUD: a controller needs a viewer (the human player)');
  const first = latestSnapshot(deps);

  const layer = element('div', 'play-hud');
  // Buttons take no focus on press: keys keep going to the game, and Space never presses a button.
  layer.addEventListener('mousedown', preventButtonFocus);

  const topBar = createTopBar(deps, first.credits.length);
  const minimap = createMinimap({ map: deps.map, nodes: deps.nodes, unitTypes: deps.unitTypes, sight: deps.sight, camera: deps.camera, controller });
  const commandBar: CommandBar | null = controller === null || viewer === null
    ? null
    : createCommandBar({ viewer, view: deps.view, controller, unitTypes: deps.unitTypes, maxUnitsPerPlayer: deps.maxUnitsPerPlayer });
  const messages = createMessages();
  const endScreen = createEndScreen(viewer);
  layer.append(topBar.root, minimap.root, messages.root, endScreen.root);
  if (commandBar !== null) layer.append(commandBar.root);
  root.append(layer);
  const topBarWatch = watchTopBarBottom(topBar.root);

  let lastRefreshMs = -Infinity;

  function update(nowMs: number): void {
    if (nowMs - lastRefreshMs < REFRESH_INTERVAL_MS) return;
    lastRefreshMs = nowMs;
    const snapshot = latestSnapshot(deps);
    topBar.update(snapshot);
    commandBar?.update(snapshot);
    minimap.draw(snapshot);
  }

  function dispose(): void {
    layer.removeEventListener('mousedown', preventButtonFocus);
    topBarWatch.disconnect();
    document.documentElement.style.removeProperty(TOP_BAR_BOTTOM_VARIABLE);
    commandBar?.dispose();
    minimap.dispose();
    messages.dispose();
    layer.remove();
  }

  function refreshCommands(): void {
    commandBar?.update(latestSnapshot(deps));
  }

  return { update, refreshCommands, notify: messages.show, showEnd: endScreen.show, dispose };
}

function latestSnapshot(deps: HudDeps): Snapshot {
  const snapshot = deps.view.latest;
  if (snapshot === null) throw new Error('match HUD: the view has no snapshot yet');
  return snapshot;
}

/** Keeps the CSS variable at the bottom edge of the top bar, whose height changes when it wraps. */
function watchTopBarBottom(topBar: HTMLElement): ResizeObserver {
  const observer = new ResizeObserver(() => {
    document.documentElement.style.setProperty(TOP_BAR_BOTTOM_VARIABLE, `${topBar.getBoundingClientRect().bottom}px`);
  });
  observer.observe(topBar);
  return observer;
}

function preventButtonFocus(event: MouseEvent): void {
  if ((event.target as HTMLElement).closest('button') !== null) event.preventDefault();
}
