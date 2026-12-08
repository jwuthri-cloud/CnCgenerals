// The oracle of the part "camera" (docs/unity/unity-layer.md, section 7.7): writes dotnet/oracle/run/camera.txt.
// It runs the TypeScript camera (src/render/match/camera.ts, screen-mapper.ts and pixel-ray.ts) on Babylon.js's
// NullEngine with the camera of src/render/scene.ts. The engine uses 64-bit matrices, so the numbers are the exact
// maths of the browser engine. The browser uses 32-bit matrices, which differ by up to about 0.003 pixels.
// The C# test is dotnet/Rts.Port.Tests/RunCameraTest.cs. It compares with a tolerance of 2 micro-units.
//
// Script lines of a section (one camera at a time; "create" replaces it):
//   map <name> ...                              a map of the play layer's format (mapLine of lib/play-lines.mjs)
//   create <map> <pixelWidth> <pixelHeight>     a new camera over the map           => state
//   viewport <pixelWidth> <pixelHeight>         a new size of the canvas            => client width
//   pose                                        => eye, forward, up, right, field of view (degrees), aspect, near, far
//   ground <clientX> <clientY>                  ScreenMapper.groundAt               => x z, or null
//   project <x> <y> <z>                         ScreenMapper.project                => client x y, or null
//   height <x> <z>                              ScreenMapper.heightAt
//   corners                                     CameraControl.viewCorners           => four times x z
//   lookAt <x> <z>, pan <across> <ahead>, zoom <pixels>, update <dtMs>             => state
//   radius <r>                                  the radius set without the wheel    => state
// The state is: target x, target z, target height, radius.
import { readFileSync } from 'node:fs';
import { Logger } from '@babylonjs/core/Misc/logger.js';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import { createMatchCamera, wheelEventPixels, zoomedRadius } from '../../../src/render/match/camera.ts';
import { createScreenMapper } from '../../../src/render/match/screen-mapper.ts';
import { createHeightfield } from '../../../src/play/heightfield.ts';
import { mapRender } from '../../../test/helpers/snapshots.ts';
import { R, Text, sampler } from './lib/format.mjs';
import { mapLine } from './lib/play-lines.mjs';

export const name = 'camera';

// src/render/scene.ts keeps the camera constants private. This file repeats them and fails when scene.ts changes them.
const SCENE_LINES = [
  'const CAMERA_BETA = (40 * Math.PI) / 180;',
  'const CAMERA_START_RADIUS = 110;',
  'const CAMERA_FOV = 0.8;',
  'const CAMERA_NEAR = 1;',
  'const CAMERA_FAR = 800;',
  "new ArcRotateCamera('camera', -Math.PI / 2, CAMERA_BETA, CAMERA_START_RADIUS,",
];
const CAMERA_BETA = (40 * Math.PI) / 180;
const CAMERA_START_RADIUS = 110;
const CAMERA_FOV = 0.8;
const CAMERA_NEAR = 1;
const CAMERA_FAR = 800;
/** The client canvas is always 1080 units high (docs/unity/unity-layer.md, section 7.2). */
const CLIENT_HEIGHT = 1080;

function checkSceneConstants() {
  const text = readFileSync(new URL('../../../src/render/scene.ts', import.meta.url), 'utf8');
  for (const line of SCENE_LINES) {
    if (!text.includes(line)) throw new Error(`camera oracle: src/render/scene.ts no longer holds "${line}"`);
  }
}

/**
 * The browser's camera parts on a NullEngine. The canvas rectangle is in client units and the engine's size is in
 * pixels, as in the browser. pixel-ray.ts keeps the rectangle object that it reads first, so a new viewport writes
 * that object in place.
 */
function createRig(map, pixelWidth, pixelHeight) {
  const engine = new NullEngine({
    renderWidth: pixelWidth,
    renderHeight: pixelHeight,
    textureSize: 256,
    deterministicLockstep: false,
    lockstepMaxSteps: 1,
    useHighPrecisionMatrix: true,
  });
  try {
    const scene = new Scene(engine);
    const camera = new ArcRotateCamera('camera', -Math.PI / 2, CAMERA_BETA, CAMERA_START_RADIUS, new Vector3(0, 0, 0), scene);
    camera.fov = CAMERA_FOV;
    camera.minZ = CAMERA_NEAR;
    camera.maxZ = CAMERA_FAR;
    const clientWidth = (pixelWidth * CLIENT_HEIGHT) / pixelHeight;
    const rect = { left: 0, top: 0, width: clientWidth, height: CLIENT_HEIGHT, right: clientWidth, bottom: CLIENT_HEIGHT };
    const canvas = { getBoundingClientRect: () => rect };
    const ctx = { engine: { getRenderingCanvas: () => canvas, onResizeObservable: { add() {} } }, camera, scene };
    const mapper = createScreenMapper(ctx, createHeightfield(map));
    const control = createMatchCamera(ctx, map, mapper);
    return { engine, camera, rect, mapper, control };
  } catch (error) {
    engine.dispose();
    throw error;
  }
}

/**
 * A new canvas size. NullEngine.setSize does nothing without a canvas, so this writes the sizes that
 * getRenderWidth and getRenderHeight read, and checks that they did.
 */
function setViewport(rig, pixelWidth, pixelHeight) {
  rig.engine._options.renderWidth = pixelWidth;
  rig.engine._options.renderHeight = pixelHeight;
  if (rig.engine.getRenderWidth() !== pixelWidth || rig.engine.getRenderHeight() !== pixelHeight) {
    throw new Error('camera oracle: the NullEngine no longer reads its size from _options; change setViewport');
  }
  const clientWidth = (pixelWidth * CLIENT_HEIGHT) / pixelHeight;
  rig.rect.width = clientWidth;
  rig.rect.right = clientWidth;
  return clientWidth;
}

const state = (rig) => `${R(rig.control.target.x)} ${R(rig.control.target.z)} ${R(rig.camera.target.y)} ${R(rig.camera.radius)}`;
const groundText = (point) => (point === null ? 'null' : `${R(point.x)} ${R(point.z)}`);
const pixelText = (point) => (point === null ? 'null' : `${R(point.x)} ${R(point.y)}`);

/** The view matrix of Babylon (LookAtLH) holds the axes in its columns: right m0 m4 m8, up m1 m5 m9, forward m2 m6 m10. */
function poseText(rig) {
  // getViewMatrix also moves the arc-rotate camera's position to its target, angles and radius.
  const m = rig.camera.getViewMatrix().m;
  const eye = rig.camera.position;
  const values = [eye.x, eye.y, eye.z, m[2], m[6], m[10], m[1], m[5], m[9], m[0], m[4], m[8]];
  values.push((rig.camera.fov * 180) / Math.PI, rig.rect.width / CLIENT_HEIGHT, rig.camera.minZ, rig.camera.maxZ);
  return values.map(R).join(' ');
}

/** One section of script lines. `create` replaces the camera; a failed `create` leaves none. */
class Script {
  constructor(t, section) {
    t.section(section);
    this.t = t;
    this.maps = new Map();
    this.rig = null;
  }

  map(mapName, map) {
    mapLine(this.t, mapName, map);
    this.maps.set(mapName, map);
  }

  create(mapName, pixelWidth, pixelHeight) {
    this.t.run(`create ${mapName} ${pixelWidth} ${pixelHeight}`, () => {
      if (this.rig !== null) this.rig.engine.dispose();
      this.rig = null;
      this.rig = createRig(this.maps.get(mapName), pixelWidth, pixelHeight);
      return state(this.rig);
    });
  }

  viewport(pixelWidth, pixelHeight) {
    this.t.run(`viewport ${pixelWidth} ${pixelHeight}`, () => R(setViewport(this.rig, pixelWidth, pixelHeight)));
  }

  pose() {
    this.t.run('pose', () => poseText(this.rig));
  }

  ground(clientX, clientY) {
    this.t.run(`ground ${String(clientX)} ${String(clientY)}`, () => groundText(this.rig.mapper.groundAt(clientX, clientY)));
  }

  project(x, y, z) {
    this.t.run(`project ${String(x)} ${String(y)} ${String(z)}`, () => pixelText(this.rig.mapper.project(x, y, z)));
  }

  height(x, z) {
    this.t.run(`height ${String(x)} ${String(z)}`, () => R(this.rig.mapper.heightAt(x, z)));
  }

  corners() {
    this.t.run('corners', () => this.rig.control.viewCorners().map(groundText).join(' '));
  }

  lookAt(x, z) {
    this.t.run(`lookAt ${String(x)} ${String(z)}`, () => {
      this.rig.control.lookAt(x, z);
      return state(this.rig);
    });
  }

  pan(across, ahead) {
    this.t.run(`pan ${String(across)} ${String(ahead)}`, () => {
      this.rig.control.setPan(across, ahead);
      return state(this.rig);
    });
  }

  zoom(pixels) {
    this.t.run(`zoom ${String(pixels)}`, () => {
      this.rig.control.zoom(pixels);
      return state(this.rig);
    });
  }

  update(dtMs) {
    this.t.run(`update ${String(dtMs)}`, () => {
      this.rig.control.update(dtMs);
      return state(this.rig);
    });
  }

  /** play-page.ts writes camera.radius in watch mode. Only values in [18, 95]: the C# camera refuses others. */
  radius(r) {
    if (!(r >= 18 && r <= 95)) throw new Error(`camera oracle: radius ${r} is outside [18, 95]`);
    this.t.run(`radius ${String(r)}`, () => {
      this.rig.camera.radius = r;
      return state(this.rig);
    });
  }

  end() {
    if (this.rig !== null) this.rig.engine.dispose();
    this.rig = null;
  }
}

/** A map of one height everywhere (height steps). */
function levelMap(width, height, step) {
  return mapRender(width, height, new Array(width * height).fill(step));
}

function wheelSection(t) {
  t.section('wheel');
  for (const pixels of [0, 1, -1, 99.5, 100, 101, 300, -300, -0.25, NaN, Infinity, -Infinity]) {
    t.run(`wheel ${String(pixels)}`, () => R(wheelEventPixels(pixels)));
  }
}

function zoomedRadiusSection(t) {
  t.section('zoomed radius');
  const cases = [[45, 0], [45, 100], [45, -100], [45, -700], [18, -100], [95, 100], [30.5, 37.25], [60, -1e-9], [45, 350], [94, 50]];
  for (const [radius, pixels] of cases) t.run(`zoomed ${String(radius)} ${String(pixels)}`, () => R(zoomedRadius(radius, pixels)));
}

/** A flat map 32 x 24 at height 1.0: the hand-checked numbers of the camera, the moves and the refused inputs. */
function flatSection(t) {
  const s = new Script(t, 'flat');
  s.map('flat', levelMap(32, 24, 10));
  s.create('flat', 1920, 1080);
  s.pose();
  s.project(16, 1, 12);
  s.project(17, 1, 12);
  s.project(16, 1, 13);
  s.project(16, 2, 12);
  s.project(16, 40, -20); // behind the eye
  for (const [clientX, clientY] of [[960, 540], [0, 0], [1920, 0], [1920, 1080], [0, 1080], [480, 270]]) s.ground(clientX, clientY);
  s.height(16, 12);
  s.height(0.5, 23.75);
  s.corners();
  s.lookAt(-5, 100);
  s.lookAt(16, 12);
  s.pan(1, 0);
  s.update(100);
  s.pan(0, 0);
  s.zoom(300);
  s.zoom(300);
  s.update(0);
  s.pan(1.5, 0);
  s.pan(NaN, 0);
  s.lookAt(NaN, 3);
  s.ground(NaN, 3);
  s.zoom(Infinity);
  s.corners();
  // Each refused input on its own: the check of each value and each sign.
  s.pan(-1.5, 0);
  s.pan(0, 1.5);
  s.pan(0, -1.5);
  s.pan(0, NaN);
  s.lookAt(3, NaN);
  s.lookAt(Infinity, 3);
  s.lookAt(3, -Infinity);
  s.ground(3, NaN);
  s.ground(3, Infinity);
  // A refused pan keeps the last accepted one: the target moves by 0.5 of a step, not 1.5.
  s.pan(0, 0.5);
  s.pan(0, 1.5);
  s.update(100);
  // The smallest radius is allowed.
  s.radius(18);
  s.end();
}

/** A hilly map 64 x 48 seen through four canvas sizes, sampled camera states, then a fixed script to the map's edge. */
function hillsSection(t) {
  const width = 64;
  const height = 48;
  const heights = Array.from({ length: width * height }, (_, k) => Math.round(80 + 70 * Math.sin((k % width) / 5) * Math.cos(Math.floor(k / width) / 4)));
  const s = new Script(t, 'hills');
  s.map('hills', mapRender(width, height, heights));
  const sample = sampler(0x5eed0c01);
  for (const [pixelWidth, pixelHeight] of [[1920, 1080], [1000, 700], [2560, 1600], [1366, 768]]) {
    const clientWidth = (pixelWidth * CLIENT_HEIGHT) / pixelHeight;
    s.create('hills', pixelWidth, pixelHeight);
    s.pose();
    for (let j = 0; j <= 4; j++) {
      for (let i = 0; i <= 4; i++) s.ground((clientWidth * i) / 4, (CLIENT_HEIGHT * j) / 4);
    }
    s.ground(100.25, 800);
    s.corners();
    for (let k = 0; k < 6; k++) {
      s.lookAt(sample.real(-10, 74, 840), sample.real(-10, 58, 680));
      s.radius(sample.real(18, 95, 770));
      s.pose();
      for (let n = 0; n < 6; n++) s.ground(sample.real(-50, clientWidth + 50, 1000), sample.real(-50, CLIENT_HEIGHT + 50, 1000));
      for (let n = 0; n < 6; n++) s.project(sample.real(-10, 74, 1000), sample.real(-5, 80, 1000), sample.real(-30, 58, 1000));
    }
    s.pan(1, -0.5);
    s.update(16.5);
    s.update(100);
    for (let n = 0; n < 3; n++) s.zoom(-100);
    s.update(33);
    s.pan(-1, 1);
    for (let n = 0; n < 5; n++) s.update(100);
    s.radius(95);
    s.corners();
    s.viewport(1000, 700);
    s.corners();
    s.pose();
  }
  // The height of the ground at a point and at its mirror (x and z swapped): the two differ on this map.
  s.height(10.25, 40.5);
  s.height(40.5, 10.25);
  s.end();
}

/** The smallest map: the target cannot move, and every view corner comes from the miss rule. */
function smallSection(t) {
  const s = new Script(t, 'small');
  s.map('small', levelMap(8, 8, 10));
  s.create('small', 1920, 1080);
  s.lookAt(0, 100);
  s.pan(1, 1);
  s.update(100);
  s.corners();
  s.ground(960, 540);
  s.end();
}

function createErrorsSection(t) {
  const s = new Script(t, 'create errors');
  s.map('narrow', levelMap(7, 12, 10));
  s.map('short', levelMap(12, 7, 10));
  s.create('narrow', 1920, 1080);
  s.create('short', 1920, 1080);
  s.end();
}

export function write() {
  checkSceneConstants();
  // The log level is a global of Babylon, and the part files run in one process. This file hides the messages (the
  // engine's banner) and keeps warnings and errors. At the end it puts back the log functions it found.
  const logs = { Log: Logger.Log, Warn: Logger.Warn, Error: Logger.Error };
  Logger.LogLevels = Logger.WarningLogLevel | Logger.ErrorLogLevel;
  try {
    const t = new Text();
    wheelSection(t);
    zoomedRadiusSection(t);
    flatSection(t);
    hillsSection(t);
    smallSection(t);
    createErrorsSection(t);
    return t.toString();
  } finally {
    Logger.Log = logs.Log;
    Logger.Warn = logs.Warn;
    Logger.Error = logs.Error;
  }
}
