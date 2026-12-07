// Terrain: seeded value-noise heights, one ground mesh, colours baked once, fog-of-war darkening.
// Contract: docs/spike/render-spec.md, sections 4 and 5.
import { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { MaterialPluginBase } from '@babylonjs/core/Materials/materialPluginBase.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import type { BaseTexture } from '@babylonjs/core/Materials/Textures/baseTexture.js';
import type { MaterialDefines } from '@babylonjs/core/Materials/materialDefines.js';
import type { UniformBuffer } from '@babylonjs/core/Materials/uniformBuffer.js';
import type { Scene } from '@babylonjs/core/scene.js';
import { MAP_SIZE } from './types.ts';
import type { RenderContext } from './types.ts';

export type Terrain = {
  /** Height of the drawn surface at a map position; positions outside the map are clamped to the edge. */
  heightAt(x: number, z: number): number;
  /**
   * Darkens the terrain by a single-channel mask (red channel, 1 = visible, 0 = hidden), or removes the darkening.
   * The mask covers the whole map: u = x / MAP_SIZE, v = z / MAP_SIZE, so with invertY = false data row 0 is z = 0.
   */
  setFogTexture(texture: BaseTexture | null): void;
  dispose(): void;
};

/** Vertices per side: one per tile corner. */
const GRID = MAP_SIZE + 1;
const CENTER = MAP_SIZE / 2;

/** Radius of the flat battle area around the map centre, and where the hills reach full height. */
const FLAT_RADIUS = 70;
const HILL_RADIUS = 112;
const HILL_HEIGHT = 18;
const FLAT_UNDULATION = 0.35;
const OCTAVE_CELLS = [48, 24, 12, 6];

/** 4 texels per tile: sharp enough at the closest zoom. */
const COLOR_TEXTURE_SIZE = 1024;
const COLOR_ANISOTROPY = 8;

// Painted colour bands, sRGB 0..1.
const SAND = [0.8, 0.71, 0.5] as const;
const GRASS = [0.4, 0.55, 0.25] as const;
const DRY_GRASS = [0.55, 0.6, 0.3] as const;
const DIRT = [0.54, 0.42, 0.29] as const;
const ROCK = [0.6, 0.56, 0.52] as const;

/** Brightness of unexplored terrain, before the gamma-to-linear conversion. */
const FOG_HIDDEN_BRIGHTNESS = 0.5;
const FOG_SAMPLER = 'terrainFogMask';

export function createTerrain(ctx: Omit<RenderContext, 'heightAt'>): Terrain {
  const seed = ctx.options.seed;
  const heights = generateHeights(seed);
  const normals = computeNormals(heights);
  const heightAt = (x: number, z: number): number => sampleSurface(heights, x, z);

  const colorTexture = bakeColorTexture(ctx.scene, heights, normals, seed);
  const material = new StandardMaterial('terrain', ctx.scene);
  material.diffuseTexture = colorTexture;
  material.specularColor = Color3.Black();
  const fog = new TerrainFogPlugin(material);

  const mesh = buildMesh(ctx.scene, heights, normals);
  mesh.material = material;
  mesh.receiveShadows = true;

  return {
    heightAt,
    setFogTexture: (texture) => fog.setMask(texture),
    dispose(): void {
      mesh.dispose();
      material.dispose();
      colorTexture.dispose();
    },
  };
}

// ---------------------------------------------------------------------------------------------
// Heights

/** Integer hash of a lattice point to [0, 1). */
function latticeValue(ix: number, iz: number, seed: number): number {
  let h = Math.imul(ix, 0x27d4eb2d) ^ Math.imul(iz, 0x165667b1) ^ Math.imul(seed, 0x9e3779b1);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/** Value noise in [0, 1) with one lattice point every `cell` units. */
function valueNoise(x: number, z: number, cell: number, seed: number): number {
  const gx = x / cell;
  const gz = z / cell;
  const ix = Math.floor(gx);
  const iz = Math.floor(gz);
  const tx = smoothstep(0, 1, gx - ix);
  const tz = smoothstep(0, 1, gz - iz);
  const bottom = lerp(latticeValue(ix, iz, seed), latticeValue(ix + 1, iz, seed), tx);
  const top = lerp(latticeValue(ix, iz + 1, seed), latticeValue(ix + 1, iz + 1, seed), tx);
  return lerp(bottom, top, tz);
}

/** Sum of octaves, normalised back to [0, 1). Each octave uses its own seed so they do not line up. */
function fractalNoise(x: number, z: number, seed: number): number {
  let sum = 0;
  let weight = 0;
  let amplitude = 1;
  for (let octave = 0; octave < OCTAVE_CELLS.length; octave++) {
    sum += amplitude * valueNoise(x, z, OCTAVE_CELLS[octave], seed + octave * 1013);
    weight += amplitude;
    amplitude *= 0.5;
  }
  return sum / weight;
}

function distanceFromCenter(x: number, z: number): number {
  return Math.hypot(x - CENTER, z - CENTER);
}

/** Heights at the tile corners, row-major by z: index = z * GRID + x. */
function generateHeights(seed: number): Float32Array {
  const heights = new Float32Array(GRID * GRID);
  for (let z = 0; z < GRID; z++) {
    for (let x = 0; x < GRID; x++) {
      const hillShare = smoothstep(FLAT_RADIUS, HILL_RADIUS, distanceFromCenter(x, z));
      const hills = HILL_HEIGHT * 2 * (fractalNoise(x, z, seed) - 0.4);
      const undulation = FLAT_UNDULATION * (valueNoise(x, z, 32, seed + 7) - 0.5);
      heights[z * GRID + x] = hillShare * hills + undulation;
    }
  }
  return heights;
}

/** Vertex normals from central differences of the height grid, packed xyz. */
function computeNormals(heights: Float32Array): Float32Array {
  const normals = new Float32Array(GRID * GRID * 3);
  const last = GRID - 1;
  for (let z = 0; z < GRID; z++) {
    for (let x = 0; x < GRID; x++) {
      const x0 = Math.max(0, x - 1);
      const x1 = Math.min(last, x + 1);
      const z0 = Math.max(0, z - 1);
      const z1 = Math.min(last, z + 1);
      const slopeX = (heights[z * GRID + x1] - heights[z * GRID + x0]) / (x1 - x0);
      const slopeZ = (heights[z1 * GRID + x] - heights[z0 * GRID + x]) / (z1 - z0);
      const inverseLength = 1 / Math.sqrt(slopeX * slopeX + 1 + slopeZ * slopeZ);
      const i = (z * GRID + x) * 3;
      normals[i] = -slopeX * inverseLength;
      normals[i + 1] = inverseLength;
      normals[i + 2] = -slopeZ * inverseLength;
    }
  }
  return normals;
}

/**
 * Height on the drawn triangles: each tile is split along its (x, z) to (x+1, z+1) diagonal,
 * exactly as in buildMesh, so units stand on the visible surface.
 */
function sampleSurface(heights: Float32Array, x: number, z: number): number {
  const cx = Math.min(MAP_SIZE, Math.max(0, x));
  const cz = Math.min(MAP_SIZE, Math.max(0, z));
  const ix = Math.min(MAP_SIZE - 1, Math.floor(cx));
  const iz = Math.min(MAP_SIZE - 1, Math.floor(cz));
  const tx = cx - ix;
  const tz = cz - iz;
  const i00 = iz * GRID + ix;
  const h00 = heights[i00];
  const h11 = heights[i00 + GRID + 1];
  if (tx >= tz) {
    const h10 = heights[i00 + 1];
    return h00 + tx * (h10 - h00) + tz * (h11 - h10);
  }
  const h01 = heights[i00 + GRID];
  return h00 + tz * (h01 - h00) + tx * (h11 - h01);
}

// ---------------------------------------------------------------------------------------------
// Mesh

function buildMesh(scene: Scene, heights: Float32Array, normals: Float32Array): Mesh {
  const positions = new Float32Array(GRID * GRID * 3);
  const uvs = new Float32Array(GRID * GRID * 2);
  for (let z = 0; z < GRID; z++) {
    for (let x = 0; x < GRID; x++) {
      const v = z * GRID + x;
      positions[v * 3] = x;
      positions[v * 3 + 1] = heights[v];
      positions[v * 3 + 2] = z;
      uvs[v * 2] = x / MAP_SIZE;
      uvs[v * 2 + 1] = z / MAP_SIZE;
    }
  }

  // Two triangles per tile, wound so that the front faces point up in Babylon's left-handed system.
  const indices = new Uint32Array(MAP_SIZE * MAP_SIZE * 6);
  let k = 0;
  for (let z = 0; z < MAP_SIZE; z++) {
    for (let x = 0; x < MAP_SIZE; x++) {
      const v00 = z * GRID + x;
      const v10 = v00 + 1;
      const v01 = v00 + GRID;
      const v11 = v01 + 1;
      indices[k++] = v00;
      indices[k++] = v10;
      indices[k++] = v11;
      indices[k++] = v00;
      indices[k++] = v11;
      indices[k++] = v01;
    }
  }

  const vertexData = new VertexData();
  vertexData.positions = positions;
  vertexData.normals = normals;
  vertexData.uvs = uvs;
  vertexData.indices = indices;

  const mesh = new Mesh('terrain', scene);
  vertexData.applyToMesh(mesh, false);
  // The terrain never moves and is not picked: selection works in screen space.
  mesh.isPickable = false;
  mesh.freezeWorldMatrix();
  mesh.doNotSyncBoundingInfo = true;
  return mesh;
}

// ---------------------------------------------------------------------------------------------
// Colours

/** Bilinear sample of a per-vertex grid (heights, or one component of the packed normals). */
function sampleGrid(grid: Float32Array, stride: number, offset: number, x: number, z: number): number {
  const ix = Math.min(MAP_SIZE - 1, Math.floor(x));
  const iz = Math.min(MAP_SIZE - 1, Math.floor(z));
  const tx = x - ix;
  const tz = z - iz;
  const i00 = (iz * GRID + ix) * stride + offset;
  const i01 = i00 + GRID * stride;
  const bottom = lerp(grid[i00], grid[i00 + stride], tx);
  const top = lerp(grid[i01], grid[i01 + stride], tx);
  return lerp(bottom, top, tz);
}

/** RGBA texture over the whole map: two grass shades, worn dirt patches (more in the battle area), sand in hollows, rock on slopes and peaks. */
function bakeColorTexture(scene: Scene, heights: Float32Array, normals: Float32Array, seed: number): RawTexture {
  const size = COLOR_TEXTURE_SIZE;
  const texelSize = MAP_SIZE / size;
  const pixels = new Uint8Array(size * size * 4);
  const color = [0, 0, 0];
  for (let row = 0; row < size; row++) {
    const z = (row + 0.5) * texelSize;
    for (let col = 0; col < size; col++) {
      const x = (col + 0.5) * texelSize;
      const height = sampleGrid(heights, 1, 0, x, z);
      const slope = 1 - sampleGrid(normals, 3, 1, x, z);
      terrainColor(color, x, z, height, slope, seed);
      const p = (row * size + col) * 4;
      pixels[p] = Math.round(color[0] * 255);
      pixels[p + 1] = Math.round(color[1] * 255);
      pixels[p + 2] = Math.round(color[2] * 255);
      pixels[p + 3] = 255;
    }
  }
  const texture = RawTexture.CreateRGBATexture(pixels, size, size, scene, true, false, Texture.TRILINEAR_SAMPLINGMODE);
  texture.wrapU = Texture.CLAMP_ADDRESSMODE;
  texture.wrapV = Texture.CLAMP_ADDRESSMODE;
  texture.anisotropicFilteringLevel = COLOR_ANISOTROPY;
  return texture;
}

function terrainColor(out: number[], x: number, z: number, height: number, slope: number, seed: number): void {
  const dryness = smoothstep(0.35, 0.75, valueNoise(x, z, 40, seed + 53));
  const battleWear = 0.15 * (1 - smoothstep(30, 80, distanceFromCenter(x, z)));
  // A fine octave makes the patch edges ragged; narrow blend ranges keep the bands clear.
  const patches =
    0.66 * valueNoise(x, z, 20, seed + 101) + 0.26 * valueNoise(x, z, 6, seed + 151) + 0.08 * valueNoise(x, z, 1.5, seed + 173);
  const dirt = smoothstep(0.62, 0.67, patches + battleWear);
  const sand = 1 - smoothstep(-1.5, -0.9, height + 0.6 * (valueNoise(x, z, 4, seed + 191) - 0.5));
  const rock = Math.max(smoothstep(0.09, 0.13, slope), smoothstep(10, 12, height));
  // Soft brightness variation gives the flat colours a painted look.
  const shade = 0.92 + 0.1 * valueNoise(x, z, 4, seed + 211) + 0.06 * valueNoise(x, z, 0.75, seed + 223);
  for (let c = 0; c < 3; c++) {
    let value = lerp(GRASS[c], DRY_GRASS[c], dryness);
    value = lerp(value, DIRT[c], dirt);
    value = lerp(value, SAND[c], sand);
    value = lerp(value, ROCK[c], rock);
    out[c] = Math.min(1, value * shade);
  }
}

// ---------------------------------------------------------------------------------------------
// Fog of war

/** Multiplies the lit terrain colour by the fog mask, sampled from the world position. */
class TerrainFogPlugin extends MaterialPluginBase {
  private mask: BaseTexture | null = null;

  constructor(material: StandardMaterial) {
    super(material, 'TerrainFog', 200, { TERRAIN_FOG: false });
    this._enable(true);
  }

  setMask(mask: BaseTexture | null): void {
    // Only switching between "mask" and "no mask" changes the shader.
    const shaderChanges = (mask === null) !== (this.mask === null);
    this.mask = mask;
    if (shaderChanges) this.markAllDefinesAsDirty();
  }

  override getClassName(): string {
    return 'TerrainFogPlugin';
  }

  override prepareDefines(defines: MaterialDefines): void {
    defines['TERRAIN_FOG'] = this.mask !== null;
  }

  override isReadyForSubMesh(): boolean {
    return this.mask === null || this.mask.isReady();
  }

  override getSamplers(samplers: string[]): void {
    samplers.push(FOG_SAMPLER);
  }

  override bindForSubMesh(uniformBuffer: UniformBuffer): void {
    if (this.mask !== null) uniformBuffer.setTexture(FOG_SAMPLER, this.mask);
  }

  override hasTexture(texture: BaseTexture): boolean {
    return texture === this.mask;
  }

  override getActiveTextures(activeTextures: BaseTexture[]): void {
    if (this.mask !== null) activeTextures.push(this.mask);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== 'fragment') return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef TERRAIN_FOG
uniform sampler2D ${FOG_SAMPLER};
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FOG: `
#ifdef TERRAIN_FOG
color.rgb *= mix(${FOG_HIDDEN_BRIGHTNESS.toFixed(3)}, 1.0, texture2D(${FOG_SAMPLER}, vPositionW.xz / ${MAP_SIZE.toFixed(1)}).r);
#endif
`,
    };
  }
}
