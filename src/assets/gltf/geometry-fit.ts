// fitToGame: from glTF model axes to the game's model axes, size and placement.
//
// Axes. glTF is right-handed: +Y up, the model's front is +Z, so its left side is +X. The game uses Babylon.js's
// left-handed axes: +Y up, a model's front is +X (facing 0 looks along +X, facing PI/2 along +Z), so its left
// side is +Z. Keeping front, up and left, the mapping is a swap of X and Z:
//
//   game (x, y, z) = glTF (z, y, x)
//
// Winding. glTF front faces are counter-clockwise: (b - a) x (c - a) points out of the front in glTF axes. The swap
// is a mirror (determinant -1), and a mirror reverses the cross product of the mapped edges: after it,
// (b - a) x (c - a), computed with the same formula, points into the model. That is Babylon.js's front-face rule
// for a left-handed scene (the terrain in src/render/terrain.ts is wound the same way), so the indices are kept as
// they are. The yaw is a rotation and the size a positive uniform scale; neither changes the winding.
//
// Yaw. A positive `yawDegrees` turns the model the way the game's facing angle grows: the front moves from +X
// towards +Z.
//
// Placement. The body keeps its pivot at the model origin, so the ground and centre offset goes into its vertices.
// Every other part gets the whole transform on its pivot, and only the axis map, yaw and scale on its vertices,
// so that it still turns around its own origin.
import type { FlatPart, FlatPrimitive } from './geometry.ts';
import { BODY_PART } from './geometry-mesh.ts';

type Bounds = { minX: number; maxX: number; minY: number; minZ: number; maxZ: number };

/** The linear part of the fit: axis swap, then yaw. Maps glTF (x, y, z) to game axes (without scale). */
type AxisMap = { cos: number; sin: number };

type Offset = readonly [number, number, number];

export function fitToGame(parts: readonly FlatPart[], options: { length: number; yawDegrees: number }): FlatPart[] {
  const { length, yawDegrees } = options;
  if (!Number.isFinite(length) || length <= 0) {
    throw new Error(`model length ${length} must be a positive finite number`);
  }
  if (!Number.isFinite(yawDegrees)) {
    throw new Error(`yaw ${yawDegrees} degrees is not a finite number`);
  }
  const yaw = (yawDegrees * Math.PI) / 180;
  const axes: AxisMap = { cos: Math.cos(yaw), sin: Math.sin(yaw) };
  const bounds = modelBounds(parts, axes);
  const side = Math.max(bounds.maxX - bounds.minX, bounds.maxZ - bounds.minZ);
  if (!Object.values(bounds).every(Number.isFinite) || !Number.isFinite(side)) {
    throw new Error('model bounds are not finite numbers (a vertex or pivot is infinite, NaN or too large)');
  }
  if (!(side > 0)) {
    throw new Error('model has no horizontal extent, so it cannot be scaled to a length');
  }
  const scale = length / side;
  const offset: [number, number, number] = [
    (-scale * (bounds.minX + bounds.maxX)) / 2,
    -scale * bounds.minY,
    (-scale * (bounds.minZ + bounds.maxZ)) / 2,
  ];
  return parts.map((part) => {
    if (part.name === BODY_PART) {
      if (part.pivot.some((value) => value !== 0)) {
        throw new Error(`the '${BODY_PART}' part must have its pivot at (0, 0, 0), not (${part.pivot.join(', ')})`);
      }
      return {
        name: part.name,
        pivot: [0, 0, 0],
        primitives: part.primitives.map((primitive) => fitPrimitive(primitive, axes, scale, offset)),
      };
    }
    const pivot = mapPoint(axes, part.pivot[0], part.pivot[1], part.pivot[2]);
    return {
      name: part.name,
      pivot: [pivot[0] * scale + offset[0], pivot[1] * scale + offset[1], pivot[2] * scale + offset[2]],
      primitives: part.primitives.map((primitive) => fitPrimitive(primitive, axes, scale, [0, 0, 0])),
    };
  });
}

function mapPoint(axes: AxisMap, x: number, y: number, z: number): [number, number, number] {
  return [z * axes.cos - x * axes.sin, y, z * axes.sin + x * axes.cos];
}

/** Bounds in game axes (before scale) of every vertex at its rest position: pivot + vertex. */
function modelBounds(parts: readonly FlatPart[], axes: AxisMap): Bounds {
  const bounds: Bounds = { minX: Infinity, maxX: -Infinity, minY: Infinity, minZ: Infinity, maxZ: -Infinity };
  let vertices = 0;
  for (const part of parts) {
    const [px, py, pz] = part.pivot;
    for (const { positions } of part.primitives) {
      vertices += positions.length / 3;
      for (let i = 0; i < positions.length; i += 3) {
        const x = px + positions[i];
        const y = py + positions[i + 1];
        const z = pz + positions[i + 2];
        const gx = z * axes.cos - x * axes.sin;
        const gz = z * axes.sin + x * axes.cos;
        bounds.minX = Math.min(bounds.minX, gx);
        bounds.maxX = Math.max(bounds.maxX, gx);
        bounds.minY = Math.min(bounds.minY, y);
        bounds.minZ = Math.min(bounds.minZ, gz);
        bounds.maxZ = Math.max(bounds.maxZ, gz);
      }
    }
  }
  if (vertices === 0) {
    throw new Error('model has no vertices to fit');
  }
  return bounds;
}

function fitPrimitive(primitive: FlatPrimitive, axes: AxisMap, scale: number, offset: Offset): FlatPrimitive {
  return {
    material: primitive.material,
    positions: mapVectors(primitive.positions, axes, scale, offset),
    // Rotation and mirror are orthogonal and the scale is uniform, so normals map like directions, unscaled.
    normals: mapVectors(primitive.normals, axes, 1, [0, 0, 0]),
    uvs: primitive.uvs === null ? null : primitive.uvs.slice(),
    colors: primitive.colors === null ? null : primitive.colors.slice(),
    indices: primitive.indices.slice(),
  };
}

/** Maps every 3-vector of `source`: axis map and yaw, then times `scale`, plus `offset`. */
function mapVectors(source: Float32Array, axes: AxisMap, scale: number, offset: Offset): Float32Array {
  const out = new Float32Array(source.length);
  const { cos, sin } = axes;
  const [ox, oy, oz] = offset;
  for (let i = 0; i < source.length; i += 3) {
    const x = source[i];
    const z = source[i + 2];
    out[i] = (z * cos - x * sin) * scale + ox;
    out[i + 1] = source[i + 1] * scale + oy;
    out[i + 2] = (z * sin + x * cos) * scale + oz;
  }
  return out;
}
