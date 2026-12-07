// Model geometry built from simple shapes: boxes and cylinders, painted with flat vertex colours.
import { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { CreateBoxVertexData } from '@babylonjs/core/Meshes/Builders/boxBuilder.js';
import { CreateCylinderVertexData } from '@babylonjs/core/Meshes/Builders/cylinderBuilder.js';
import { Matrix } from '@babylonjs/core/Maths/math.vector.js';

export type Vec3 = readonly [number, number, number];

/** sRGB colour, each channel 0..1, stored unconverted: StandardMaterial works in gamma space. */
export type Rgb = readonly [number, number, number];

/** Placement of a shape in model space: centre, then rotation in radians around X, Y and Z. */
export type Placement = {
  readonly at: Vec3;
  readonly rotate?: Vec3;
};

/** Axis a cylinder runs along. Builder cylinders run along Y. */
export type Axis = 'x' | 'y' | 'z';

const AXIS_ROTATION: Record<Axis, Vec3> = {
  x: [0, 0, Math.PI / 2],
  y: [0, 0, 0],
  z: [Math.PI / 2, 0, 0],
};

export function box(width: number, height: number, depth: number, color: Rgb, placement: Placement): VertexData {
  const data = CreateBoxVertexData({ width, height, depth });
  return finishShape(data, color, placementMatrix(placement));
}

export function cylinder(
  diameter: number,
  length: number,
  tessellation: number,
  axis: Axis,
  color: Rgb,
  placement: Placement,
): VertexData {
  const data = CreateCylinderVertexData({ diameter, height: length, tessellation });
  const [ax, ay, az] = AXIS_ROTATION[axis];
  const alongAxis = Matrix.RotationYawPitchRoll(ay, ax, az);
  return finishShape(data, color, alongAxis.multiply(placementMatrix(placement)));
}

/** Makes every vertex of the shape follow one bone with full weight. */
export function rigidToBone(data: VertexData, bone: number): VertexData {
  const vertexCount = vertexCountOf(data);
  const indices = new Float32Array(vertexCount * 4);
  const weights = new Float32Array(vertexCount * 4);
  for (let v = 0; v < vertexCount; v++) {
    indices[v * 4] = bone;
    weights[v * 4] = 1;
  }
  data.matricesIndices = indices;
  data.matricesWeights = weights;
  return data;
}

/** Merges shapes into one vertex data. All shapes must carry the same attributes. */
export function mergeShapes(shapes: readonly VertexData[]): VertexData {
  const [first, ...rest] = shapes;
  if (first === undefined) {
    throw new Error('mergeShapes: no shapes');
  }
  return first.merge(rest, true);
}

function placementMatrix(placement: Placement): Matrix {
  const [rx, ry, rz] = placement.rotate ?? [0, 0, 0];
  const [x, y, z] = placement.at;
  return Matrix.RotationYawPitchRoll(ry, rx, rz).multiply(Matrix.Translation(x, y, z));
}

function finishShape(data: VertexData, color: Rgb, transform: Matrix): VertexData {
  data.transform(transform);
  data.uvs = null;
  data.colors = solidColors(vertexCountOf(data), color);
  return data;
}

function solidColors(vertexCount: number, color: Rgb): Float32Array {
  const colors = new Float32Array(vertexCount * 4);
  for (let v = 0; v < vertexCount; v++) {
    colors[v * 4] = color[0];
    colors[v * 4 + 1] = color[1];
    colors[v * 4 + 2] = color[2];
    colors[v * 4 + 3] = 1;
  }
  return colors;
}

function vertexCountOf(data: VertexData): number {
  if (data.positions === null) {
    throw new Error('shape has no positions');
  }
  return data.positions.length / 3;
}
