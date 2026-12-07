// Heads-up display of the render benchmark (docs/spike/render-spec.md, section 5 "HUD"): plain DOM and CSS
// over the canvas.
//
// `root` receives the HUD layer, a full-size layer positioned inside it. The layer lets pointer events through
// to `root`, and only its panels catch them. The minimap shows +x to the right and +z up.
import type { UnitFeed } from './types.ts';
import {
  KIND_COUNT,
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_HARVESTER,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  MAP_SIZE,
} from './types.ts';

const MINIMAP_CSS_SIZE = 180;
const MINIMAP_MAX_DPR = 2;
const MINIMAP_INTERVAL_MS = 100;
const MINIMAP_DOT_TILES = 2.2;
const MAP_EDGE_TILES = 8;
const FPS_WINDOW_MS = 500;

const TEAM_COLORS = ['#2f6fe4', '#d8433a'];

/** Portrait titles by unit kind, plural. */
const KIND_NAMES = buildKindNames();

function buildKindNames(): string[] {
  const names = new Array<string>(KIND_COUNT);
  names[KIND_INFANTRY_RIFLE] = 'Riflemen';
  names[KIND_INFANTRY_ROCKET] = 'Rocket soldiers';
  names[KIND_VEHICLE_SCOUT] = 'Scout cars';
  names[KIND_VEHICLE_TANK] = 'Tanks';
  names[KIND_VEHICLE_HARVESTER] = 'Harvesters';
  return names;
}
const START_CREDITS = 5000;
const CREDITS_PER_SECOND = 37;
const POWER_PRODUCED = 400;
const POWER_BASE_USE = 180;
const POWER_USE_PER_UNIT = 0.2;

const COMMANDS: ReadonlyArray<readonly [label: string, hotkey: string]> = [
  ['Move', 'M'],
  ['Attack', 'A'],
  ['Stop', 'S'],
  ['Guard', 'G'],
  ['Patrol', 'P'],
  ['Scatter', 'X'],
  ['Deploy', 'D'],
  ['Repair', 'R'],
  ['Sell', 'L'],
  ['Build', 'B'],
  ['Train', 'T'],
  ['Rally', 'Y'],
];

const STYLE = `
.hud {
  position: absolute; inset: 0; pointer-events: none; user-select: none; z-index: 10;
  font: 500 12px/1.3 system-ui, -apple-system, "Segoe UI", sans-serif; color: #d5dce6;
  font-variant-numeric: tabular-nums;
  --hud-bg: rgba(15, 19, 26, 0.88); --hud-line: rgba(255, 255, 255, 0.09); --hud-dim: #8793a3;
}
.hud-panel {
  position: absolute; pointer-events: auto; background: var(--hud-bg);
  border: 1px solid var(--hud-line); border-radius: 8px; box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
}
.hud-top {
  top: 8px; left: 8px; right: 8px; height: 34px; padding: 0 14px;
  display: flex; align-items: center; justify-content: space-between; gap: 24px;
}
.hud-group { display: flex; align-items: center; gap: 22px; }
.hud-stat { display: flex; align-items: baseline; gap: 7px; white-space: nowrap; }
.hud-label { color: var(--hud-dim); font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase; }
.hud-value { font-size: 14px; font-weight: 600; color: #f1f4f8; }
.hud-credits { color: #f2c14e; }
.hud-power-bar { width: 72px; height: 6px; border-radius: 3px; background: rgba(255, 255, 255, 0.1); overflow: hidden; align-self: center; }
.hud-power-fill { height: 100%; background: #5fc46d; }
.hud-team-0 { color: ${TEAM_COLORS[0]}; }
.hud-team-1 { color: ${TEAM_COLORS[1]}; }
.hud-minimap { left: 8px; bottom: 8px; padding: 6px; }
.hud-minimap canvas { display: block; width: ${MINIMAP_CSS_SIZE}px; height: ${MINIMAP_CSS_SIZE}px; border-radius: 4px; }
.hud-command { right: 8px; bottom: 8px; padding: 8px; display: flex; gap: 8px; }
.hud-portrait {
  width: 112px; display: flex; flex-direction: column; gap: 6px; padding: 6px;
  border: 1px solid var(--hud-line); border-radius: 6px; background: rgba(255, 255, 255, 0.03);
}
.hud-portrait canvas { display: block; width: 100px; height: 100px; border-radius: 4px; }
.hud-portrait-name { font-weight: 600; color: #f1f4f8; }
.hud-grid { display: grid; grid-template-columns: repeat(4, 64px); grid-template-rows: repeat(3, 52px); gap: 5px; }
.hud-button {
  position: relative; padding: 0; border: 1px solid var(--hud-line); border-radius: 6px; cursor: pointer;
  background: linear-gradient(#232b37, #1a212b); color: #d5dce6; font: inherit; font-size: 11px;
}
.hud-button:hover { border-color: rgba(255, 255, 255, 0.28); background: linear-gradient(#2b3442, #1f2732); }
.hud-button.hud-active { border-color: ${TEAM_COLORS[0]}; box-shadow: inset 0 0 0 1px ${TEAM_COLORS[0]}; color: #fff; }
.hud-hotkey { position: absolute; top: 3px; right: 5px; font-size: 9px; color: var(--hud-dim); }
`;

/**
 * `selected` holds feed indices of the selected units (the set that createSelection keeps up to date). The
 * portrait shows the selection, or the whole battle group of player 0 when nothing is selected.
 */
export function createHud(root: HTMLElement, feed: UnitFeed, selected: ReadonlySet<number>): { update(nowMs: number): void } {
  const layer = element('div', 'hud');
  const style = document.createElement('style');
  style.textContent = STYLE;

  const credits = stat('Credits', 'hud-credits');
  const power = stat('Power');
  const powerFill = element('div', 'hud-power-fill');
  power.root.append(withChild(element('div', 'hud-power-bar'), powerFill));
  const blueUnits = stat('Blue', 'hud-team-0');
  const redUnits = stat('Red', 'hud-team-1');
  const fps = stat('FPS');
  const top = element('div', 'hud-panel hud-top');
  top.append(group(credits.root, power.root), group(blueUnits.root, redUnits.root, fps.root));

  const minimap = createMinimap(feed);
  const portrait = createPortrait();
  const command = element('div', 'hud-panel hud-command');
  command.append(portrait.root, createCommandGrid());

  layer.append(style, top, minimap.root, command);
  root.append(layer);

  let firstMs = -1;
  let lastRedrawMs = -Infinity;
  let fpsWindowStart = -1;
  let fpsFrames = 0;
  // Counted during the minimap redraw, shown in the top bar and the portrait.
  const unitsByOwner = new Int32Array(2);
  const selectedByKind = new Int32Array(KIND_COUNT);

  function updatePortrait(): void {
    if (selected.size === 0) {
      setText(portrait.name, 'Battle group');
      setText(portrait.count, `${unitsByOwner[0]} units`);
      return;
    }
    selectedByKind.fill(0);
    for (const unit of selected) {
      if (unit < feed.count) selectedByKind[feed.kind[unit]]++;
    }
    let dominant = 0;
    for (let kind = 1; kind < KIND_COUNT; kind++) {
      if (selectedByKind[kind] > selectedByKind[dominant]) dominant = kind;
    }
    setText(portrait.name, KIND_NAMES[dominant]);
    setText(portrait.count, `${selected.size} selected`);
  }

  function updateFps(nowMs: number): void {
    if (fpsWindowStart < 0) fpsWindowStart = nowMs;
    fpsFrames++;
    const elapsed = nowMs - fpsWindowStart;
    if (elapsed < FPS_WINDOW_MS) return;
    setText(fps.value, String(Math.round((fpsFrames * 1000) / elapsed)));
    fpsWindowStart = nowMs;
    fpsFrames = 0;
  }

  function updateStats(nowMs: number): void {
    const seconds = (nowMs - firstMs) / 1000;
    setText(credits.value, formatThousands(START_CREDITS + Math.floor(seconds * CREDITS_PER_SECOND)));
    const used = Math.min(POWER_PRODUCED, Math.round(POWER_BASE_USE + feed.count * POWER_USE_PER_UNIT));
    setText(power.value, `${used} / ${POWER_PRODUCED}`);
    powerFill.style.width = `${(100 * used) / POWER_PRODUCED}%`;
    setText(blueUnits.value, String(unitsByOwner[0]));
    setText(redUnits.value, String(unitsByOwner[1]));
    updatePortrait();
  }

  function update(nowMs: number): void {
    if (firstMs < 0) firstMs = nowMs;
    updateFps(nowMs);
    if (nowMs - lastRedrawMs < MINIMAP_INTERVAL_MS) return;
    lastRedrawMs = nowMs;
    minimap.draw(unitsByOwner);
    updateStats(nowMs);
  }

  return { update };
}

type Stat = { root: HTMLElement; value: HTMLElement };

function stat(label: string, valueClass = ''): Stat {
  const root = element('div', 'hud-stat');
  const value = element('span', `hud-value ${valueClass}`.trim(), '-');
  root.append(element('span', 'hud-label', label), value);
  return { root, value };
}

function group(...children: HTMLElement[]): HTMLElement {
  const root = element('div', 'hud-group');
  root.append(...children);
  return root;
}

function createCommandGrid(): HTMLElement {
  const grid = element('div', 'hud-grid');
  for (const [label, hotkey] of COMMANDS) {
    const button = element('button', 'hud-button', label);
    button.setAttribute('type', 'button');
    button.append(element('span', 'hud-hotkey', hotkey));
    grid.append(button);
  }
  // The spike has no command handling: a click only marks the chosen command.
  grid.addEventListener('click', (event) => {
    const button = (event.target as HTMLElement).closest('.hud-button');
    if (!button) return;
    for (const other of grid.children) other.classList.toggle('hud-active', other === button);
  });
  return grid;
}

function createPortrait(): { root: HTMLElement; name: HTMLElement; count: HTMLElement } {
  const root = element('div', 'hud-portrait');
  const canvas = document.createElement('canvas');
  canvas.width = 100;
  canvas.height = 100;
  drawPortrait(context2d(canvas));
  const name = element('div', 'hud-portrait-name', 'Battle group');
  const count = element('div', 'hud-label', '-');
  root.append(canvas, name, count);
  return { root, name, count };
}

/** A simple top-down tank emblem in the player 0 colour. */
function drawPortrait(ctx: CanvasRenderingContext2D): void {
  const sky = ctx.createLinearGradient(0, 0, 0, 100);
  sky.addColorStop(0, '#26303d');
  sky.addColorStop(1, '#141921');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 100, 100);
  ctx.fillStyle = '#2a2f36';
  ctx.fillRect(22, 20, 14, 62);
  ctx.fillRect(64, 20, 14, 62);
  ctx.fillStyle = TEAM_COLORS[0];
  ctx.fillRect(32, 26, 36, 50);
  ctx.fillStyle = '#5b8ef0';
  ctx.beginPath();
  ctx.arc(50, 54, 13, 0, 2 * Math.PI);
  ctx.fill();
  ctx.fillStyle = '#2a2f36';
  ctx.fillRect(47, 10, 6, 38);
}

function createMinimap(feed: UnitFeed): { root: HTMLElement; draw(unitsByOwner: Int32Array): void } {
  const dpr = Math.min(window.devicePixelRatio, MINIMAP_MAX_DPR);
  const pixels = Math.round(MINIMAP_CSS_SIZE * dpr);
  const canvas = document.createElement('canvas');
  canvas.width = pixels;
  canvas.height = pixels;
  const ctx = context2d(canvas);
  const background = createMinimapBackground(pixels);
  const scale = pixels / MAP_SIZE;
  const dot = MINIMAP_DOT_TILES * scale;
  const root = element('div', 'hud-panel hud-minimap');
  root.append(canvas);

  function draw(unitsByOwner: Int32Array): void {
    ctx.drawImage(background, 0, 0);
    unitsByOwner.fill(0);
    for (let o = 0; o < 2; o++) {
      ctx.fillStyle = TEAM_COLORS[o];
      for (let i = 0; i < feed.count; i++) {
        if (feed.owner[i] !== o) continue;
        unitsByOwner[o]++;
        ctx.fillRect(feed.x[i] * scale - dot / 2, (MAP_SIZE - feed.z[i]) * scale - dot / 2, dot, dot);
      }
    }
  }

  return { root, draw };
}

/** Dark ground with a faint tile grid and a darker band for the unusable map edge. Drawn once. */
function createMinimapBackground(pixels: number): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = pixels;
  canvas.height = pixels;
  const ctx = context2d(canvas);
  const scale = pixels / MAP_SIZE;
  const ground = ctx.createRadialGradient(pixels / 2, pixels / 2, 0, pixels / 2, pixels / 2, pixels * 0.7);
  ground.addColorStop(0, '#3d4a35');
  ground.addColorStop(1, '#232b22');
  ctx.fillStyle = ground;
  ctx.fillRect(0, 0, pixels, pixels);

  ctx.strokeStyle = 'rgba(255, 255, 255, 0.06)';
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let tile = 32; tile < MAP_SIZE; tile += 32) {
    const at = Math.round(tile * scale) + 0.5;
    ctx.moveTo(at, 0);
    ctx.lineTo(at, pixels);
    ctx.moveTo(0, at);
    ctx.lineTo(pixels, at);
  }
  ctx.stroke();

  const edge = MAP_EDGE_TILES * scale;
  ctx.fillStyle = 'rgba(0, 0, 0, 0.35)';
  ctx.fillRect(0, 0, pixels, edge);
  ctx.fillRect(0, pixels - edge, pixels, edge);
  ctx.fillRect(0, edge, edge, pixels - 2 * edge);
  ctx.fillRect(pixels - edge, edge, edge, pixels - 2 * edge);
  return canvas;
}

function context2d(canvas: HTMLCanvasElement): CanvasRenderingContext2D {
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('HUD: 2D canvas context is not available');
  return ctx;
}

function element(tag: string, className: string, text?: string): HTMLElement {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function withChild(parent: HTMLElement, child: HTMLElement): HTMLElement {
  parent.append(child);
  return parent;
}

function setText(node: HTMLElement, text: string): void {
  if (node.textContent !== text) node.textContent = text;
}

function formatThousands(value: number): string {
  return value.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}
