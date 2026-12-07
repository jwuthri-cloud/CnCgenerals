// Minimap of the match page (docs/spike/play-spec.md, section 12): +x to the right, +z up. The base
// picture is drawn once per canvas size; fog, resource nodes, structures, units and the camera
// outline are drawn on each redraw. Left press or drag moves the camera; right click orders the
// selection there. play.css sets the size on the page; the canvas draws at that size times the
// device pixel ratio, so that the floors in CSS pixels below hold at every size.

import { FP_ONE } from '../../sim/index.ts';
import type { ResourceNode, UnitTypeDef } from '../../sim/index.ts';
import type { Snapshot } from '../../play/protocol.ts';
import { VISION_UNSEEN } from '../../play/types.ts';
import type { CameraControl, Controller, GroundPoint, MapRender, Sight } from '../../play/types.ts';
import { minimapBase, minimapToWorld, worldToMinimap } from '../../play/minimap-model.ts';
import type { MinimapLayout } from '../../play/minimap-model.ts';
import { capturePointer, context2d, element } from './dom.ts';
import { rememberedColor, teamColor } from './hud-text.ts';
import { writeFogPixels } from './fog-pixels.ts';

const MAX_DEVICE_PIXEL_RATIO = 2;
const LEFT_BUTTON = 0;
const RIGHT_BUTTON = 2;
/** Sizes in tiles, with a floor in CSS pixels so that small things stay visible. */
const UNIT_DOT_TILES = 1.6;
const UNIT_DOT_MIN_CSS = 2;
const NODE_DOT_TILES = 1.2;
const NODE_DOT_MIN_CSS = 2;
const NODE_COLOR = '#f2c14e';
const OUTLINE_COLOR = 'rgba(255, 255, 255, 0.9)';
const OUTLINE_WIDTH_CSS = 1.25;

export type MinimapDeps = {
  map: MapRender;
  nodes: readonly ResourceNode[];
  unitTypes: readonly UnitTypeDef[];
  sight: Sight;
  camera: CameraControl;
  /** null in watch mode: then a right click does nothing. */
  controller: Controller | null;
};

export type Minimap = { readonly root: HTMLElement; draw(snapshot: Snapshot): void; dispose(): void };

type Rect = { left: number; top: number; width: number; height: number };

/** What depends on the canvas size on the page. */
type Geometry = { cssSize: number; layout: MinimapLayout; mapRect: Rect; tilePixels: number; base: HTMLCanvasElement };

export function createMinimap(deps: MinimapDeps): Minimap {
  const { map, unitTypes, sight } = deps;
  const scale = Math.min(window.devicePixelRatio, MAX_DEVICE_PIXEL_RATIO);

  const canvas = element('canvas', 'play-minimap-canvas');
  canvas.id = 'minimap';
  const ctx = context2d(canvas);
  const root = element('div', 'play-panel play-minimap');
  root.append(canvas);

  let geometry: Geometry | null = null;
  const fog = createTileCanvas(map.width, map.height);
  const fogImage = fog.ctx.createImageData(map.width, map.height);

  let dragPointer = -1;
  canvas.addEventListener('pointerdown', onPointerDown);
  canvas.addEventListener('pointermove', onPointerMove);
  canvas.addEventListener('pointerup', onPointerEnd);
  canvas.addEventListener('pointercancel', onPointerEnd);
  canvas.addEventListener('contextmenu', onContextMenu);

  function pointerToWorld(event: PointerEvent): GroundPoint {
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0) throw new Error('minimap: the canvas has no size on the page');
    const cssLayout: MinimapLayout = { size: rect.width, mapWidth: map.width, mapHeight: map.height };
    return minimapToWorld(cssLayout, event.clientX - rect.left, event.clientY - rect.top);
  }

  function onPointerDown(event: PointerEvent): void {
    if (event.button === LEFT_BUTTON) {
      dragPointer = event.pointerId;
      capturePointer(canvas, event.pointerId);
      lookAt(event);
    } else if (event.button === RIGHT_BUTTON && deps.controller !== null) {
      const point = pointerToWorld(event);
      deps.controller.orderTo(point.x, point.z);
    }
  }

  function onPointerMove(event: PointerEvent): void {
    if (event.pointerId === dragPointer) lookAt(event);
  }

  function onPointerEnd(event: PointerEvent): void {
    if (event.pointerId === dragPointer) dragPointer = -1;
  }

  function onContextMenu(event: MouseEvent): void {
    event.preventDefault();
  }

  function lookAt(event: PointerEvent): void {
    const point = pointerToWorld(event);
    deps.camera.lookAt(point.x, point.z);
  }

  /** The geometry for the canvas size on the page; a new size resizes the canvas and redraws the base picture. */
  function currentGeometry(): Geometry {
    const cssSize = canvas.clientWidth;
    if (cssSize <= 0) throw new Error('minimap: the canvas has no size on the page');
    if (geometry !== null && geometry.cssSize === cssSize) return geometry;
    const pixels = Math.round(cssSize * scale);
    canvas.width = pixels;
    canvas.height = pixels;
    const layout: MinimapLayout = { size: pixels, mapWidth: map.width, mapHeight: map.height };
    const mapRect = rectOfMap(layout);
    geometry = { cssSize, layout, mapRect, tilePixels: mapRect.width / map.width, base: createBasePicture(map, pixels, mapRect) };
    return geometry;
  }

  function draw(snapshot: Snapshot): void {
    const { layout, mapRect, tilePixels, base } = currentGeometry();
    ctx.drawImage(base, 0, 0);
    writeFogPixels(sight.tiles, map.width, map.height, fogImage.data);
    fog.ctx.putImageData(fogImage, 0, 0);
    ctx.drawImage(fog.canvas, mapRect.left, mapRect.top, mapRect.width, mapRect.height);
    drawNodes(snapshot, layout, tilePixels);
    drawStructures(layout);
    drawUnits(snapshot, layout, tilePixels);
    drawCameraOutline(layout);
  }

  function drawNodes(snapshot: Snapshot, layout: MinimapLayout, tilePixels: number): void {
    if (snapshot.resourceAmount.length !== deps.nodes.length) {
      throw new Error(`minimap: snapshot has ${snapshot.resourceAmount.length} resource amounts for ${deps.nodes.length} nodes`);
    }
    const size = Math.max(NODE_DOT_MIN_CSS * scale, NODE_DOT_TILES * tilePixels);
    ctx.fillStyle = NODE_COLOR;
    deps.nodes.forEach((node, i) => {
      if (snapshot.resourceAmount[i] <= 0) return;
      if (sight.tiles[node.tileY * map.width + node.tileX] === VISION_UNSEEN) return;
      const [x, y] = worldToMinimap(layout, node.tileX + 0.5, node.tileY + 0.5);
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
    });
  }

  function drawStructures(layout: MinimapLayout): void {
    for (const structure of sight.structures) {
      const footprint = unitTypes[structure.typeIndex]?.structure?.footprint;
      if (footprint === undefined) throw new Error(`minimap: type index ${structure.typeIndex} is not a structure type`);
      const [left, top] = worldToMinimap(layout, structure.tileX, structure.tileY + footprint);
      const [right, bottom] = worldToMinimap(layout, structure.tileX + footprint, structure.tileY);
      ctx.fillStyle = structure.current ? teamColor(structure.owner) : rememberedColor(structure.owner);
      ctx.fillRect(left, top, right - left, bottom - top);
    }
  }

  function drawUnits(snapshot: Snapshot, layout: MinimapLayout, tilePixels: number): void {
    if (sight.drawn.length < snapshot.count) {
      throw new Error(`minimap: sight has ${sight.drawn.length} rows for a snapshot of ${snapshot.count}; update the sight first`);
    }
    const size = Math.max(UNIT_DOT_MIN_CSS * scale, UNIT_DOT_TILES * tilePixels);
    for (let row = 0; row < snapshot.count; row++) {
      if (sight.drawn[row] !== 1) continue;
      if (unitTypes[snapshot.typeIndex[row]].structure !== undefined) continue;
      const [x, y] = worldToMinimap(layout, snapshot.x[row] / FP_ONE, snapshot.y[row] / FP_ONE);
      ctx.fillStyle = teamColor(snapshot.owner[row]);
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
    }
  }

  function drawCameraOutline(layout: MinimapLayout): void {
    const corners = deps.camera.viewCorners();
    if (corners.length !== 4) throw new Error(`minimap: the camera gave ${corners.length} view corners, expected 4`);
    ctx.beginPath();
    corners.forEach((corner, i) => {
      const [x, y] = worldToMinimap(layout, corner.x, corner.z);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.closePath();
    ctx.strokeStyle = OUTLINE_COLOR;
    ctx.lineWidth = OUTLINE_WIDTH_CSS * scale;
    ctx.stroke();
  }

  function dispose(): void {
    canvas.removeEventListener('pointerdown', onPointerDown);
    canvas.removeEventListener('pointermove', onPointerMove);
    canvas.removeEventListener('pointerup', onPointerEnd);
    canvas.removeEventListener('pointercancel', onPointerEnd);
    canvas.removeEventListener('contextmenu', onContextMenu);
    root.remove();
  }

  return { root, draw, dispose };
}

/** Where the map lies on the minimap: the model may leave a margin for a map that is not square. */
function rectOfMap(layout: MinimapLayout): Rect {
  const [left, top] = worldToMinimap(layout, 0, layout.mapHeight);
  const [right, bottom] = worldToMinimap(layout, layout.mapWidth, 0);
  if (!(right > left && bottom > top)) throw new Error('minimap: the layout does not put +x right and +z up');
  return { left, top, width: right - left, height: bottom - top };
}

/** The ground colours of `minimapBase`, scaled once to the minimap. */
function createBasePicture(map: MapRender, pixels: number, mapRect: Rect): HTMLCanvasElement {
  const colors = minimapBase(map);
  if (colors.length !== map.width * map.height * 4) {
    throw new Error(`minimap: base picture has ${colors.length} bytes for a ${map.width} x ${map.height} map`);
  }
  const tiles = createTileCanvas(map.width, map.height);
  const image = tiles.ctx.createImageData(map.width, map.height);
  image.data.set(colors);
  tiles.ctx.putImageData(image, 0, 0);

  const canvas = element('canvas', '');
  canvas.width = pixels;
  canvas.height = pixels;
  const ctx = context2d(canvas);
  ctx.fillStyle = '#0d1117';
  ctx.fillRect(0, 0, pixels, pixels);
  ctx.drawImage(tiles.canvas, mapRect.left, mapRect.top, mapRect.width, mapRect.height);
  return canvas;
}

function createTileCanvas(width: number, height: number): { canvas: HTMLCanvasElement; ctx: CanvasRenderingContext2D } {
  const canvas = element('canvas', '');
  canvas.width = width;
  canvas.height = height;
  return { canvas, ctx: context2d(canvas) };
}
