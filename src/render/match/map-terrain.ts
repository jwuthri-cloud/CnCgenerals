// Ground of the match map: one mesh with a vertex per tile corner and per tile centre (ground-geometry.ts: the drawn
// ground follows heightAt to within a sixteenth of a tile's corner twist), colours baked once from the blend
// weights, a flat water surface, and fog-of-war darkening (contract: docs/spike/play-spec.md, section 11 "Terrain").
//
// Orientation: tile (tileX, tileY) covers world x in [tileX, tileX + 1) and z in [tileY, tileY + 1); row 0 of every
// map array is tileY 0 = z 0. Both textures on the ground (the baked colours here, the fog mask of fog-texture.ts)
// are created with invertY = false, so their pixel row 0 is v = 0, and the mesh uses u = x / width, v = z / height:
// pixel row r of the colour texture covers z in [r, r + 1) / TEXELS_PER_TILE.
import { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import type { Scene } from '@babylonjs/core/scene.js';
import { HEIGHT_SCALE, type Heightfield, type MapRender } from '../../play/types.ts';
import type { Terrain } from '../terrain.ts';
import type { RenderContext } from '../types.ts';
import { MatchFogPlugin } from './fog-plugin.ts';
import { groundGeometry } from './ground-geometry.ts';

const TEXELS_PER_TILE = 4;
const COLOR_ANISOTROPY = 8;

// Painted colours, sRGB 0..1 (StandardMaterial works in gamma space).
const GRASS = [0.4, 0.55, 0.25] as const;
const DIRT = [0.54, 0.42, 0.29] as const;
const ROCK = [0.6, 0.56, 0.52] as const;
/** Wet sand under and at the edge of the water. */
const SHORE = [0.62, 0.57, 0.42] as const;
const WATER = new Color3(0.16, 0.36, 0.52);
const WATER_SPECULAR = new Color3(0.45, 0.45, 0.42);

/** Height difference between neighbouring corners where the slope turns fully to rock, in world units. */
const ROCK_SLOPE_START = 0.35;
const ROCK_SLOPE_FULL = 0.7;
/** The highest ground is this much lighter than the lowest. */
const HEIGHT_LIGHTEN = 0.14;
/** Per-texel brightness jitter, so the flat colours look painted. */
const TEXEL_JITTER = 0.05;

export function createMapTerrain(ctx: Omit<RenderContext, 'heightAt'>, map: MapRender, ground: Heightfield): Terrain {
  checkGround(map, ground);
  const colorTexture = bakeColorTexture(ctx.scene, map, ground);

  const groundMaterial = new StandardMaterial('match-ground', ctx.scene);
  groundMaterial.diffuseTexture = colorTexture;
  groundMaterial.specularColor = Color3.Black();
  const groundFog = new MatchFogPlugin(groundMaterial, map);
  const groundMesh = buildGroundMesh(ctx.scene, ground);
  groundMesh.material = groundMaterial;
  groundMesh.receiveShadows = true;

  const waterMaterial = new StandardMaterial('match-water', ctx.scene);
  waterMaterial.diffuseColor = WATER;
  waterMaterial.specularColor = WATER_SPECULAR;
  waterMaterial.specularPower = 64;
  const waterFog = new MatchFogPlugin(waterMaterial, map);
  const waterMesh = buildWaterMesh(ctx.scene, ground);
  waterMesh.material = waterMaterial;
  waterMesh.receiveShadows = true;

  return {
    heightAt: (x, z) => ground.heightAt(x, z),
    setFogTexture(texture): void {
      groundFog.setMask(texture);
      waterFog.setMask(texture);
    },
    dispose(): void {
      groundMesh.dispose();
      waterMesh.dispose();
      groundMaterial.dispose();
      waterMaterial.dispose();
      colorTexture.dispose();
    },
  };
}

function checkGround(map: MapRender, ground: Heightfield): void {
  if (ground.width !== map.width || ground.height !== map.height) {
    throw new Error(`createMapTerrain: the heightfield is ${ground.width} x ${ground.height}, the map ${map.width} x ${map.height}`);
  }
  const corners = (map.width + 1) * (map.height + 1);
  if (ground.corners.length !== corners) {
    throw new Error(`createMapTerrain: expected ${corners} corner heights, got ${ground.corners.length}`);
  }
}

// ---------------------------------------------------------------------------------------------
// Meshes

function buildGroundMesh(scene: Scene, ground: Heightfield): Mesh {
  const geometry = groundGeometry(ground);
  const vertexData = new VertexData();
  vertexData.positions = geometry.positions;
  vertexData.normals = geometry.normals;
  vertexData.uvs = geometry.uvs;
  vertexData.indices = geometry.indices;
  const mesh = new Mesh('match-ground', scene);
  vertexData.applyToMesh(mesh, false);
  // The ground never moves and is not picked: picking.ts works on the heightfield.
  mesh.isPickable = false;
  mesh.freezeWorldMatrix();
  return mesh;
}

/** A flat quad over the whole map at the water height; the ground above the water hides it. */
function buildWaterMesh(scene: Scene, ground: Heightfield): Mesh {
  const { width, height, waterHeight } = ground;
  const vertexData = new VertexData();
  vertexData.positions = [0, waterHeight, 0, width, waterHeight, 0, width, waterHeight, height, 0, waterHeight, height];
  vertexData.normals = [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0];
  vertexData.indices = [0, 1, 2, 0, 2, 3];
  const mesh = new Mesh('match-water', scene);
  vertexData.applyToMesh(mesh, false);
  mesh.isPickable = false;
  mesh.freezeWorldMatrix();
  return mesh;
}

// ---------------------------------------------------------------------------------------------
// Colours

/** Per tile, 0..1: how much rock shows. Full on impassable dry ground (too steep), else by the corner slope. */
function rockShares(map: MapRender, ground: Heightfield): Float32Array {
  const { width, height, corners } = ground;
  const columns = width + 1;
  const shares = new Float32Array(width * height);
  for (let tileY = 0; tileY < height; tileY++) {
    for (let tileX = 0; tileX < width; tileX++) {
      const tile = tileY * width + tileX;
      const dry = map.heights[tile] >= map.waterLevel;
      if (dry && map.passable[tile] === 0) {
        shares[tile] = 1;
        continue;
      }
      const c = tileY * columns + tileX;
      const h00 = corners[c];
      const h10 = corners[c + 1];
      const h01 = corners[c + columns];
      const h11 = corners[c + columns + 1];
      const drop = Math.max(Math.abs(h10 - h00), Math.abs(h11 - h01), Math.abs(h01 - h00), Math.abs(h11 - h10));
      shares[tile] = smoothstep(ROCK_SLOPE_START, ROCK_SLOPE_FULL, drop);
    }
  }
  return shares;
}

/** Bilinear sample of a per-tile value between tile centres, clamped at the map edge. */
function sampleTiles(values: ArrayLike<number>, stride: number, offset: number, width: number, height: number, x: number, z: number): number {
  const gx = Math.min(width - 1, Math.max(0, x - 0.5));
  const gz = Math.min(height - 1, Math.max(0, z - 0.5));
  const ix = Math.min(width - 2, Math.floor(gx));
  const iz = Math.min(height - 2, Math.floor(gz));
  if (ix < 0 || iz < 0) return values[(Math.round(gz) * width + Math.round(gx)) * stride + offset];
  const tx = gx - ix;
  const tz = gz - iz;
  const at = (cx: number, cz: number): number => values[(cz * width + cx) * stride + offset];
  const bottom = at(ix, iz) + (at(ix + 1, iz) - at(ix, iz)) * tx;
  const top = at(ix, iz + 1) + (at(ix + 1, iz + 1) - at(ix, iz + 1)) * tx;
  return bottom + (top - bottom) * tz;
}

function bakeColorTexture(scene: Scene, map: MapRender, ground: Heightfield): RawTexture {
  const { width, height } = map;
  const textureWidth = width * TEXELS_PER_TILE;
  const textureHeight = height * TEXELS_PER_TILE;
  const rock = rockShares(map, ground);
  const wet = Float32Array.from(map.heights, (step) => (step < map.waterLevel ? 1 : 0));
  const lightness = 1 / Math.max(ground.maxHeight, HEIGHT_SCALE);
  const pixels = new Uint8Array(textureWidth * textureHeight * 4);
  const color = [0, 0, 0];
  for (let row = 0; row < textureHeight; row++) {
    const z = (row + 0.5) / TEXELS_PER_TILE;
    for (let column = 0; column < textureWidth; column++) {
      const x = (column + 0.5) / TEXELS_PER_TILE;
      blendColor(color, map, x, z);
      const rockShare = sampleTiles(rock, 1, 0, width, height, x, z);
      const wetShare = sampleTiles(wet, 1, 0, width, height, x, z);
      const shade = 1 - HEIGHT_LIGHTEN / 2 + HEIGHT_LIGHTEN * ground.heightAt(x, z) * lightness + TEXEL_JITTER * (texelNoise(column, row) - 0.5);
      const p = (row * textureWidth + column) * 4;
      for (let c = 0; c < 3; c++) {
        let value = color[c] + (ROCK[c] - color[c]) * rockShare;
        value += (SHORE[c] - value) * wetShare;
        pixels[p + c] = Math.round(Math.min(1, Math.max(0, value * shade)) * 255);
      }
      pixels[p + 3] = 255;
    }
  }
  // invertY = false: pixel row 0 is v = 0, which the mesh puts at z = 0 (see the comment at the top).
  const texture = RawTexture.CreateRGBATexture(pixels, textureWidth, textureHeight, scene, true, false, Texture.TRILINEAR_SAMPLINGMODE);
  texture.name = 'match-ground-colors';
  texture.wrapU = Texture.CLAMP_ADDRESSMODE;
  texture.wrapV = Texture.CLAMP_ADDRESSMODE;
  texture.anisotropicFilteringLevel = COLOR_ANISOTROPY;
  return texture;
}

/**
 * Grass, dirt and rock mixed by the blend weights of blend.png (red, green, blue), smoothed between tile centres.
 * buildMapRender rejects a pixel without weight, so the total is never 0.
 */
function blendColor(out: number[], map: MapRender, x: number, z: number): void {
  const grass = sampleTiles(map.blend, 4, 0, map.width, map.height, x, z);
  const dirt = sampleTiles(map.blend, 4, 1, map.width, map.height, x, z);
  const rock = sampleTiles(map.blend, 4, 2, map.width, map.height, x, z);
  const total = grass + dirt + rock;
  for (let c = 0; c < 3; c++) {
    out[c] = (GRASS[c] * grass + DIRT[c] * dirt + ROCK[c] * rock) / total;
  }
}

/** Hash of a texel to [0, 1). */
function texelNoise(column: number, row: number): number {
  let h = Math.imul(column + 1, 0x27d4eb2d) ^ Math.imul(row + 1, 0x165667b1);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h ^= h >>> 13;
  return (h >>> 0) / 4294967296;
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}
