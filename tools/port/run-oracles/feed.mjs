// Cases of the part "feed" (docs/unity/unity-layer.md, section 7.4) from the TypeScript code. The driver
// tools/port/write-run-oracles.mjs writes them to dotnet/oracle/run/feed.txt; dotnet/Rts.Port.Tests/RunFeedTest.cs
// writes the same text from Rts.Run.MatchFeed and Rts.Run.FeedGeometry.
//
// Sources of the expected values:
// - src/render/match/feed.ts: kindOfTypeId, and createMatchFeed for the drawn rows, their kinds and hit point bytes.
// - src/render/units/vehicle-matrices.ts: writeVehicleMatrices, with Float64Array outputs, for the vehicle axes.
// - src/render/units/instancing.ts: slotPhase. src/render/match/team-colors.ts: teamColor.
// - src/render/match/footprint.ts: footprintGround. The play layer: view, sight, heightfield, session, snapshot.
// - infantry.ts, structures.ts and resources.ts make engine objects, so their rules are written here in a few lines
//   each, with the TypeScript line in a comment.
// Two rules are new in the Unity build on purpose: the facing is interpolated along the shorter arc (feed.ts:92
// draws the latest facing), and the clip phase comes from the entity id (infantry.ts:148 uses the feed index).
// A third came with slice 8: aircraft fly (Rts.Run.AirPose, written here in a few lines): their y adds the drawn
// flight height, and their yaw and axes are the drawn turn and bank.
//
// Line formats, the same on both sides. A word "key=value" must be equal in both texts. A bare integer word is a
// real in micro-units that went through Sin, Cos, Atan2 or Sqrt; the C# test lets it differ by 2 micro-units.
//   kinds          kind <typeId> => k=<n|none>
//   slot phase     phase <n> => p=R
//   colours        team <owner> => c=<hex>          shade <hex> <factor> => c=<hex>
//   vehicle basis  map line, then  basis <map> <x> <z> <facing> => y R forward R R R up R R R side R R R
//                                  turret <map> <x> <z> <facing> <aim> => turret R R R
//   upright        upright <radians> => forward R R R up R R R side R R R
//   cases          definition lines: map, snapshot (lib/play-lines.mjs), types, nodes, push, pushview
//                  setup <scene> map= types= nodes= viewer= speed= => ok
//                  frame <scene> <nowMs> <stepMs> => alpha=R seconds=R units=<n> structures=<n> shown=<n>
//                  and after a frame that did not throw, one line per entry (below)
//   frames watch   heights <name> width= height= water= runs=<value>x<count>,...
//                  frame <tick> <nowMs> <stepMs> => (as in cases), then the entry lines
// Entry lines:
//   u <id>:<serial> key= t= k= o= s= r= c= x= y= z= clip= phase= health= yaw R aim R turret R forward R R R up R R R side R R R
//   st <id>:<serial> key= t= o= cur= r= c= x= y= z= grow= slab=<centre>,<height>,<side> mat= health= build=
//   rs <i> shown= x= y= z= scale= yaw= amount=      (every value after shown= is "-" when the node is not shown)
// Colours are 8 upper-case hex digits 0xRRGGBBAA. `yaw` and `turret` of a unit are Unity degrees; `aim` is radians.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createAiPlayer } from '../../../src/ai/index.ts';
import { MATCH_UNIT_TYPES } from '../../../src/data/match-data.ts';
import { MAP_SOURCE_FILES, parseMapFile, readMapSources } from '../../../src/match/map-file.ts';
import { createHeightfield } from '../../../src/play/heightfield.ts';
import { createSession } from '../../../src/play/session.ts';
import { createSight } from '../../../src/play/sight.ts';
import { takeSnapshot } from '../../../src/play/snapshot.ts';
import { createMatchView } from '../../../src/play/view.ts';
import { createMatchFeed, kindOfTypeId } from '../../../src/render/match/feed.ts';
import { SLAB_RISE, footprintGround } from '../../../src/render/match/footprint.ts';
import { buildMapRender } from '../../../src/render/match/map-loader.ts';
import { teamColor } from '../../../src/render/match/team-colors.ts';
import { KIND_INFANTRY_RIFLE, KIND_INFANTRY_ROCKET } from '../../../src/render/types.ts';
import { slotPhase } from '../../../src/render/units/instancing.ts';
import { writeVehicleMatrices } from '../../../src/render/units/vehicle-matrices.ts';
import { FP_ONE, STATE_ATTACKING, STATE_IDLE, STATE_MOVING } from '../../../src/sim/index.ts';
import { footprintCentre, makeSnapshot, mapRender } from '../../../test/helpers/snapshots.ts';
import { decodePng } from '../../lib/png.mjs';
import { R, Text, attempt, bool, list, runs } from './lib/format.mjs';
import { mapLine, snapshotLine } from './lib/play-lines.mjs';

export const name = 'feed';

const root = fileURLToPath(new URL('../../..', import.meta.url));

const FULL_HP = 255; // feed.ts:29
const NO_BAR = -1; // MatchFeed.NO_BAR: no health bar is due
const COMPLETE = -1; // MatchFeed.COMPLETE: not under construction
const GROW_START = 0.15; // structures.ts:47
const REMEMBERED_SHADE = 0.55; // structures.ts:49
const SLAB_MARGIN = 0.1; // structures.ts:43
const SLAB_SINK = 0.3; // structures.ts:44
const PILE_MIN_SCALE = 0.35; // resources.ts:27 (MIN_SCALE)
// Material indices of Rts.Run.MatchMaterials (a table of the Unity build): the slab, and the slab as last seen.
const SLAB = 4;
const SLAB_REMEMBERED = 5;
// Clip by unit state, infantry.ts:62-68: idle, walk, fire (MatchFeed.CLIP_IDLE, CLIP_WALK, CLIP_FIRE).
const CLIP_BY_STATE = new Map([
  [STATE_IDLE, 0],
  [STATE_MOVING, 1],
  [STATE_ATTACKING, 2],
]);
// The capacity of createMatchFeed: above every count of these cases. The Unity feed grows its arrays instead.
const FEED_CAPACITY = 1 << 16;

// The watched session of tools/port/write-play-oracles.mjs, and the frames drawn from it.
const SEED = 4;
const WATCH_MAX_TICKS = 54_000;
const FRAMES_UNTIL_TICK = 9000;
const FRAMES_EVERY = 300;

// ---------------------------------------------------------------- text helpers

function hexOf(rgba) {
  return (rgba >>> 0).toString(16).toUpperCase().padStart(8, '0');
}

/** The army colour 0xRRGGBBAA of team-colors.ts (sRGB bytes, alpha 255). Throws for an owner without a colour. */
function teamRgba(owner) {
  return (parseInt(teamColor(owner).toHexString().slice(1), 16) * 256 + 255) >>> 0;
}

/** Each of r, g, b times `factor`, rounded to a byte (structures.ts:141-145, :295-299); alpha kept. */
function shade(rgba, factor) {
  const channel = (shift) => Math.min(255, Math.max(0, Math.round(((rgba >>> shift) & 255) * factor)));
  return ((channel(24) << 24) | (channel(16) << 16) | (channel(8) << 8) | (rgba & 255)) >>> 0;
}

function keyOf(id, serial) {
  return id * 2 ** 32 + serial;
}

function axesText(forward, up, side) {
  return `forward ${forward.map(R).join(' ')} up ${up.map(R).join(' ')} side ${side.map(R).join(' ')}`;
}

/** The rows of an upright model turned by `yaw` radians (infantry.ts:282-300, writeUprightMatrix at scale 1). */
function uprightAxes(yaw) {
  const cos = Math.cos(yaw);
  const sin = Math.sin(yaw);
  return [
    [cos, 0, sin],
    [0, 1, 0],
    [-sin, 0, cos],
  ];
}

/** The rows of a vehicle hull: writeVehicleMatrices into a Float64Array, so that the rows stay doubles. */
function vehicleAxes(heightAt, x, z, facing) {
  const hull = new Float64Array(16);
  writeVehicleMatrices(heightAt, hull, null, [0, 0, 0], 0, x, z, facing, facing);
  return [Array.from(hull.subarray(0, 3)), Array.from(hull.subarray(4, 7)), Array.from(hull.subarray(8, 11))];
}

// ---------------------------------------------------------------- the frame of a feed

/** What MatchFeed keeps between frames: the clip clock and the memory of the resource nodes (resources.ts:61-62). */
function createModel(view, sight, ground, unitTypes, nodes) {
  return {
    airPoses: new Map(),
    airFrame: 0,
    frameSeconds: 0,
    lastGameSeconds: -1,
    view,
    sight,
    ground,
    heightAt: (x, z) => ground.heightAt(x, z),
    unitTypes,
    nodes,
    // feed.ts:39-52 throws here for a unit type that is not a structure and has no kind.
    feed: createMatchFeed(view, sight, unitTypes, FEED_CAPACITY),
    seconds: 0,
    explored: new Uint8Array(nodes.length),
    seen: new Int32Array(nodes.length),
  };
}

function unitLine(m, latest, row, kind, hpByte, alpha) {
  const { view } = m;
  const position = view.positionOf(row, alpha, { x: 0, z: 0 });
  const x = position.x;
  const z = position.z;
  const y = m.ground.heightAt(x, z); // vehicle-matrices.ts:31, infantry.ts:147
  // The facing, interpolated along the shorter arc (new in the Unity build); a new entity keeps its latest facing.
  const latestFacing = latest.facing[row];
  const previousRow = view.previousRow(row);
  let facingSteps = latestFacing;
  if (previousRow >= 0) {
    const previousFacing = view.previous.facing[previousRow];
    const delta = ((latestFacing - previousFacing + 512) & 1023) - 512;
    facingSteps = previousFacing + delta * alpha;
    if (facingSteps < 0) facingSteps += 1024;
    else if (facingSteps >= 1024) facingSteps -= 1024;
  }
  const facing = (facingSteps * 2 * Math.PI) / 1024; // feed.ts:30, :92
  // The aim, feed.ts:112-119, between interpolated positions.
  const target = latest.targetRow[row];
  let aim = facing;
  if (target >= 0) {
    if (target >= latest.count) throw new Error(`match feed: target row ${target} is outside the snapshot`);
    const at = view.positionOf(target, alpha, { x: 0, z: 0 });
    const dx = at.x - x;
    const dz = at.z - z;
    aim = dx === 0 && dz === 0 ? facing : Math.atan2(dz, dx);
  }
  const state = latest.state[row];
  const infantry = kind === KIND_INFANTRY_RIFLE || kind === KIND_INFANTRY_ROCKET;
  // A soldier turns his whole body to the aim while he fires (infantry.ts:145-146).
  const firing = infantry && state === STATE_ATTACKING;
  const body = firing ? aim : facing;
  // Unity yaw: -360 f / 1024 for a facing f (contract 7.2); -radians * 180 / PI for an aim.
  const yaw = firing ? (-aim * 180) / Math.PI : -(facingSteps * 360) / 1024;
  const [forward, up, side] = infantry ? uprightAxes(body) : vehicleAxes(m.heightAt, x, z, body);
  const turret = (-(aim - body) * 180) / Math.PI; // vehicle-matrices.ts:60: the turret turns by aim - facing
  const air = m.unitTypes[latest.typeIndex[row]].air;
  if (air !== undefined) {
    const pose = airPose(m, keyOf(latest.id[row], latest.serial[row]), air, latest.air?.[row] ?? 0, yaw);
    const q = poseRotation(pose.yaw, pose.bank);
    return unitText(m, latest, row, kind, hpByte, x, y + pose.height, z, state, pose.yaw, aim, turret, [rotate(q, 1, 0, 0), rotate(q, 0, 1, 0), rotate(q, 0, 0, 1)]);
  }
  return unitText(m, latest, row, kind, hpByte, x, y, z, state, yaw, aim, turret, [forward, up, side]);
}

// Rts.Run.AirPose (new in the Unity build, slice 8).
const AIR = { HELICOPTER_HEIGHT: 2.4, JET_HEIGHT: 3.6, CLIMB_RATE: 3, JET_TURN_RATE: 220, HELICOPTER_TURN_RATE: 150, BANK_PER_TURN_RATE: 0.3, JET_MAX_BANK: 55, HELICOPTER_MAX_BANK: 20, BANK_FOLLOW: 5 };
const AIR_DOCKED = 3;

function airPose(m, key, air, airState, yaw) {
  let memory = m.airPoses.get(key);
  if (memory === undefined) {
    memory = { height: 0, yaw: 0, bank: 0, frame: 0 };
    m.airPoses.set(key, memory);
  }
  const docked = airState === AIR_DOCKED;
  const height = !air.jet ? AIR.HELICOPTER_HEIGHT : docked ? 0 : AIR.JET_HEIGHT;
  const target = docked ? 0 : yaw;
  const seconds = m.frameSeconds;
  if (memory.frame === 0) {
    memory.height = height;
    memory.yaw = target;
    memory.bank = 0;
  } else {
    const climb = AIR.CLIMB_RATE * seconds;
    memory.height += Math.max(-climb, Math.min(climb, height - memory.height));
    let turn = (target - memory.yaw) % 360;
    if (turn > 180) turn -= 360;
    else if (turn < -180) turn += 360;
    const maxTurn = (air.jet ? AIR.JET_TURN_RATE : AIR.HELICOPTER_TURN_RATE) * seconds;
    const step = Math.max(-maxTurn, Math.min(maxTurn, turn));
    const wrapped = (memory.yaw + step) % 360;
    memory.yaw = wrapped < 0 ? wrapped + 360 : wrapped;
    const rate = seconds > 0 ? step / seconds : 0;
    const maxBank = air.jet ? AIR.JET_MAX_BANK : AIR.HELICOPTER_MAX_BANK;
    const bank = docked || memory.height <= 0 ? 0 : Math.max(-maxBank, Math.min(maxBank, -rate * AIR.BANK_PER_TURN_RATE));
    memory.bank += (bank - memory.bank) * Math.min(1, AIR.BANK_FOLLOW * seconds);
  }
  memory.frame = m.airFrame;
  return memory;
}

/** Yaw about +y, then bank about the body's +x, as a quaternion (x, y, z, w): AirPose.Rotation. */
function poseRotation(yawDegrees, bankDegrees) {
  const yaw = (yawDegrees * Math.PI) / 360;
  const bank = (bankDegrees * Math.PI) / 360;
  const [ax, ay, az, aw] = [0, Math.sin(yaw), 0, Math.cos(yaw)];
  const [bx, by, bz, bw] = [Math.sin(bank), 0, 0, Math.cos(bank)];
  return [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz];
}

/** FeedGeometry.Rotate: (vx, vy, vz) turned by the unit quaternion q. */
function rotate([qx, qy, qz, qw], vx, vy, vz) {
  const tx = 2 * (qy * vz - qz * vy);
  const ty = 2 * (qz * vx - qx * vz);
  const tz = 2 * (qx * vy - qy * vx);
  return [vx + qw * tx + (qy * tz - qz * ty), vy + qw * ty + (qz * tx - qx * tz), vz + qw * tz + (qx * ty - qy * tx)];
}

function unitText(m, latest, row, kind, hpByte, x, y, z, state, yaw, aim, turret, [forward, up, side]) {
  const clip = CLIP_BY_STATE.get(state);
  if (clip === undefined) throw new Error(`match feed: unknown unit state ${state}`);
  const id = latest.id[row];
  const serial = latest.serial[row];
  const owner = latest.owner[row];
  const colour = hexOf(teamRgba(owner));
  // A bar is due when the byte is below 255 (health-bars.ts:60-62); its fraction is byte / 255 (:141).
  const health = hpByte < FULL_HP ? hpByte / 255 : NO_BAR;
  return (
    `u ${id}:${serial} key=${keyOf(id, serial)} t=${latest.typeIndex[row]} k=${kind} o=${owner} s=${state} r=${row} c=${colour}` +
    ` x=${R(x)} y=${R(y)} z=${R(z)} clip=${clip} phase=${R(slotPhase(id))} health=${R(health)}` +
    ` yaw ${R(yaw)} aim ${R(aim)} turret ${R(turret)} ${axesText(forward, up, side)}`
  );
}

function structureLine(m, seen) {
  const type = m.unitTypes[seen.typeIndex];
  if (type === undefined || type.structure === undefined) throw new Error(`match feed: type index ${seen.typeIndex} is not a structure type`);
  const footprint = type.structure.footprint;
  const ground = footprintGround(m.heightAt, seen.tileX, seen.tileY, footprint, { min: 0, max: 0 });
  const top = ground.max + SLAB_RISE; // structures.ts:139
  const bottom = ground.min - SLAB_SINK; // structures.ts:140
  const x = seen.tileX + footprint / 2; // structures.ts:136-137
  const z = seen.tileY + footprint / 2;
  // structures.ts:326-330, with buildTicks of :272.
  const buildTicks = type.build?.ticks ?? 0;
  let progress = null;
  if (seen.constructionLeft > 0) {
    if (buildTicks === 0) throw new Error(`structures: type index ${seen.typeIndex} is under construction but has no build time`);
    progress = Math.min(1, Math.max(0, 1 - seen.constructionLeft / buildTicks));
  }
  const grow = progress === null ? 1 : GROW_START + (1 - GROW_START) * progress; // structures.ts:148
  const health = seen.hp < type.maxHp || progress !== null ? Math.min(1, Math.max(0, seen.hp / type.maxHp)) : NO_BAR; // :155-156
  const team = teamRgba(seen.owner);
  const colour = hexOf(seen.current ? team : shade(team, REMEMBERED_SHADE)); // structures.ts:141, :295-299
  const slab = `${R((top + bottom) / 2)},${R(top - bottom)},${R(footprint + 2 * SLAB_MARGIN)}`; // structures.ts:143
  const { id, serial } = seen.ref;
  return (
    `st ${id}:${serial} key=${keyOf(id, serial)} t=${seen.typeIndex} o=${seen.owner} cur=${bool(seen.current)} r=${seen.row} c=${colour}` +
    ` x=${R(x)} y=${R(top)} z=${R(z)} grow=${R(grow)} slab=${slab} mat=${seen.current ? SLAB : SLAB_REMEMBERED}` +
    ` health=${R(health)} build=${R(progress === null ? COMPLETE : progress)}`
  );
}

function hiddenNodeLine(i) {
  return `rs ${i} shown=false x=- y=- z=- scale=- yaw=- amount=-`;
}

function nodeLines(m, amounts) {
  if (amounts.length !== m.nodes.length) throw new Error(`resource nodes: ${amounts.length} amounts for ${m.nodes.length} nodes`);
  return m.nodes.map((node, i) => {
    const x = node.tileX + 0.5; // resources.ts:69-70
    const z = node.tileY + 0.5;
    if (m.sight.isVisible(x, z)) {
      // resources.ts:71-74
      m.explored[i] = 1;
      m.seen[i] = amounts[i];
    }
    if (m.explored[i] === 0 || m.seen[i] <= 0) return hiddenNodeLine(i); // resources.ts:75
    const fraction = Math.min(1, m.seen[i] / node.amount); // resources.ts:76
    const scale = PILE_MIN_SCALE + (1 - PILE_MIN_SCALE) * fraction;
    // resources.ts:77, :90-104: a turn of slotPhase(i) * 2 PI radians maps +x to (cos t, 0, -sin t): +t in Unity degrees.
    const yaw = slotPhase(i) * 360;
    return `rs ${i} shown=true x=${R(x)} y=${R(m.ground.heightAt(x, z))} z=${R(z)} scale=${R(scale)} yaw=${R(yaw)} amount=${R(Math.max(0, fraction))}`;
  });
}

/** One MatchFeed.Update(view.Alpha(nowMs), stepMs). Returns the summary and the entry lines; throws as the feed does. */
function frameOf(m, nowMs, stepMs) {
  // The clip clock moves by the frame step; a negative or non-finite step throws (baked-clips.ts:54-61).
  if (!Number.isFinite(stepMs) || stepMs < 0) throw new Error(`match feed: bad time step ${stepMs}`);
  m.seconds += stepMs / 1000;
  const alpha = m.view.alpha(nowMs); // feed.ts:73-76
  const latest = m.view.latest;
  const lines = [];
  if (latest === null) {
    // feed.ts:81-82: nothing is drawn before the first snapshot.
    for (let i = 0; i < m.nodes.length; i++) lines.push(hiddenNodeLine(i));
    return { summary: summaryText(alpha, m.seconds, 0, 0, 0), lines };
  }
  if (m.sight.drawn.length !== latest.count) throw new Error('match feed: sight was not updated for the latest snapshot');
  m.feed.update(nowMs);
  m.airFrame += 1;
  // AirPose moves in game time: the latest tick plus alpha, in seconds.
  const gameSeconds = (latest.tick + alpha) / 30;
  m.frameSeconds = m.lastGameSeconds < 0 ? 0 : Math.max(0, gameSeconds - m.lastGameSeconds);
  m.lastGameSeconds = gameSeconds;
  for (let entry = 0; entry < m.feed.count; entry++) {
    lines.push(unitLine(m, latest, m.feed.row[entry], m.feed.kind[entry], m.feed.hp[entry], alpha));
  }
  for (const [key, memory] of m.airPoses) if (memory.frame !== m.airFrame) m.airPoses.delete(key);
  const structures = m.sight.structures.map((seen) => structureLine(m, seen));
  const nodes = nodeLines(m, latest.resourceAmount);
  const shown = nodes.filter((line) => line.includes(' shown=true ')).length;
  lines.push(...structures, ...nodes);
  return { summary: summaryText(alpha, m.seconds, m.feed.count, structures.length, shown), lines };
}

function summaryText(alpha, seconds, units, structures, shown) {
  return `alpha=${R(alpha)} seconds=${R(seconds)} units=${units} structures=${structures} shown=${shown}`;
}

/** "<input> => <summary>" and the entry lines, or "<input> => throws". */
function frameLines(input, m, nowMs, stepMs) {
  let frame = null;
  const output = attempt(() => {
    frame = frameOf(m, nowMs, stepMs);
    return frame.summary;
  });
  return [`${input} => ${output}`, ...(frame === null ? [] : frame.lines)];
}

// ---------------------------------------------------------------- sections

function kindLines(t) {
  t.section('kinds');
  const ids = [...MATCH_UNIT_TYPES.map((type) => type.id), 'constructor', 'tower', ''];
  for (const id of ids) {
    t.run(`kind ${id}`, () => {
      const kind = kindOfTypeId(id);
      return `k=${kind === undefined ? 'none' : kind}`;
    });
  }
}

function phaseLines(t) {
  t.section('slot phase');
  for (const slot of [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 100, 255, 65535, 2147483646, 2147483647]) {
    t.run(`phase ${slot}`, () => `p=${R(slotPhase(slot))}`);
  }
}

function colourLines(t) {
  t.section('colours');
  for (const owner of [0, 1, 2, -1]) t.run(`team ${owner}`, () => `c=${hexOf(teamRgba(owner))}`);
  const shades = [
    ['2F6FE4FF', 0.55],
    ['D8433AFF', 0.55],
    ['FFFFFFFF', 0.22],
    ['FFFFFFFF', 0.121],
    ['80808080', 1],
    ['FF0000FF', 0],
    ['FF8040C0', 1.5],
    // A half rounds up (Math.round): 45 * 0.5 = 22.5 gives 23. A negative product clamps to 0.
    ['2D2D2DFF', 0.5],
    ['FF8040C0', -0.5],
  ];
  for (const [hex, factor] of shades) t.run(`shade ${hex} ${String(factor)}`, () => `c=${hexOf(shade(parseInt(hex, 16) >>> 0, factor))}`);
}

const TILT_HEIGHTS = [0, 40, 255, 3, 90, 17, 120, 200, 60, 5, 0, 33, 250, 10, 70, 140, 30, 0, 255, 255, 80, 20, 160, 45, 0, 0, 100, 220, 15, 60];

// x, z, facing and aim in radians: inside tiles, on corners and tile centres, on the map edge, outside the map (the
// heights are clamped), facings 0, PI / 2, PI, -2 and 7, and aims across the 180 degree line.
const TILT_POINTS = [
  [1.3, 2.1, 0, 0.4],
  [2.5, 2.5, Math.PI / 2, Math.PI],
  [2, 3, Math.PI, -Math.PI + 0.01],
  [0, 0, -2, Math.PI - 0.01],
  [6, 5, 7, 1],
  [-1, 2.2, 0.3, -2.9],
  [7.5, -0.5, 1.2, 3],
  [3.7, 4.9, -2, 2.5],
  [4.25, 1.75, 5.5, -1],
  [0.5, 4.5, 2.2, 2.2],
  [5.9, 0.1, -0.7, 0],
  [3, 2, 4, -3.1],
];

function basisLines(t) {
  t.section('vehicle basis');
  const map = mapLine(t, 'tilt', mapRender(6, 5, TILT_HEIGHTS));
  const ground = createHeightfield(map);
  const heightAt = (x, z) => ground.heightAt(x, z);
  for (const [x, z, facing] of TILT_POINTS) {
    t.run(`basis tilt ${String(x)} ${String(z)} ${String(facing)}`, () => {
      const hull = new Float64Array(16);
      writeVehicleMatrices(heightAt, hull, null, [0, 0, 0], 0, x, z, facing, facing);
      return `y ${R(hull[13])} ${axesText(Array.from(hull.subarray(0, 3)), Array.from(hull.subarray(4, 7)), Array.from(hull.subarray(8, 11)))}`;
    });
  }
  for (const [x, z, facing, aim] of TILT_POINTS) {
    t.run(`turret tilt ${String(x)} ${String(z)} ${String(facing)} ${String(aim)}`, () => {
      const hull = new Float64Array(16);
      const turret = new Float64Array(16);
      writeVehicleMatrices(heightAt, hull, turret, [0, 0, 0], 0, x, z, facing, aim);
      return `turret ${R(turret[0])} ${R(turret[1])} ${R(turret[2])}`;
    });
  }
}

function uprightLines(t) {
  t.section('upright');
  for (const yaw of [0, 0.3, Math.PI, -2, 5]) {
    t.run(`upright ${String(yaw)}`, () => {
      const [forward, up, side] = uprightAxes(yaw);
      return axesText(forward, up, side);
    });
  }
}

/** A fixed-point coordinate of a world position in tiles. */
function fx(world) {
  return Math.round(world * FP_ONE);
}

/** A section of hand-made scenes: definition lines, then setups, pushes and frames. */
function caseLines(t) {
  t.section('cases');
  const maps = new Map();
  const typeLists = new Map([['match', MATCH_UNIT_TYPES]]);
  const nodeLists = new Map();
  const snapshots = new Map();
  const scenes = new Map();

  const defineMap = (mapName, map) => maps.set(mapName, mapLine(t, mapName, map));
  // "types <name> <id>:<maxHp>:<footprint or ->:<build ticks or ->,...": only the fields the feed and the sight
  // of a spectator read.
  const defineTypes = (listName, specs) => {
    t.line(`types ${listName} ${list(specs, ([id, maxHp, footprint, ticks]) => `${id}:${maxHp}:${footprint ?? '-'}:${ticks ?? '-'}`)}`);
    typeLists.set(
      listName,
      specs.map(([id, maxHp, footprint, ticks]) => ({
        id,
        maxHp,
        ...(footprint === null ? {} : { structure: { footprint } }),
        ...(ticks === null ? {} : { build: { ticks } }),
      })),
    );
  };
  const defineNodes = (listName, nodes) => {
    t.line(`nodes ${listName} ${list(nodes, (n) => `${n.tileX}:${n.tileY}:${n.amount}`)}`);
    nodeLists.set(listName, nodes);
  };
  const defineSnapshot = (snapshotName, spec) => snapshots.set(snapshotName, snapshotLine(t, snapshotName, spec));
  const setup = (scene, mapName, typesName, nodesName, viewer, speed) =>
    t.run(`setup ${scene} map=${mapName} types=${typesName} nodes=${nodesName} viewer=${viewer === null ? 'null' : viewer} speed=${speed}`, () => {
      const map = maps.get(mapName);
      const types = typeLists.get(typesName);
      const sight = createSight({ width: map.width, height: map.height }, types, viewer);
      scenes.set(scene, createModel(createMatchView(speed), sight, createHeightfield(map), types, nodeLists.get(nodesName)));
      return 'ok';
    });
  // The view and the sight take the snapshot, as MatchApp does after each "snapshot" event.
  const push = (scene, snapshotName, nowMs) => {
    t.line(`push ${scene} ${snapshotName} ${String(nowMs)}`);
    const model = scenes.get(scene);
    model.view.push(snapshots.get(snapshotName), nowMs);
    model.sight.update(snapshots.get(snapshotName));
  };
  // Only the view takes it: the sight is one snapshot behind.
  const pushView = (scene, snapshotName, nowMs) => {
    t.line(`pushview ${scene} ${snapshotName} ${String(nowMs)}`);
    scenes.get(scene).view.push(snapshots.get(snapshotName), nowMs);
  };
  const frame = (scene, nowMs, stepMs) => {
    for (const line of frameLines(`frame ${scene} ${String(nowMs)} ${String(stepMs)}`, scenes.get(scene), nowMs, stepMs)) t.line(line);
  };

  // Type indices of MATCH_UNIT_TYPES.
  const index = (id) => MATCH_UNIT_TYPES.findIndex((type) => type.id === id);
  const HQ = index('usa_headquarters');
  const BARRACKS = index('usa_training_ground');
  const FACTORY = index('usa_vehicle_plant');
  const HARVESTER = index('usa_cargo_hauler');
  const RIFLE = index('usa_rifleman');
  const ROCKET = index('usa_missile_team');
  const SCOUT = index('usa_recon_car');
  const TANK = index('usa_strike_tank');

  defineMap('hills', mapRender(12, 8, Array.from({ length: 96 }, (_, tile) => (tile * 37 + (tile % 7) * 11) % 256)));
  defineMap('wide', mapRender(40, 8, Array.from({ length: 320 }, (_, tile) => (tile % 40) * 3 + (tile % 3) * 20)));
  defineNodes('none', []);
  defineNodes('three', [
    { tileX: 1, tileY: 6, amount: 5000 },
    { tileX: 10, tileY: 0, amount: 3000 },
    { tileX: 6, tileY: 7, amount: 1000 },
  ]);
  defineNodes('far', [
    { tileX: 25, tileY: 2, amount: 1000 },
    { tileX: 38, tileY: 5, amount: 2000 },
    { tileX: 3, tileY: 3, amount: 1500 },
  ]);
  defineTypes('zero', [
    ['depot', 500, 2, null],
    ['usa_rifleman', 100, null, 150],
  ]);
  defineTypes('tower', [['tower', 100, null, 10]]);

  // No snapshot yet, then one snapshot (no previous): latest positions and facings, alpha 1. Resource nodes:
  // amount 0 is not shown; an amount above the full amount gives the fraction 1.
  setup('basic', 'hills', 'match', 'three', null, 1);
  frame('basic', 0, 0);
  defineSnapshot('basic0', {
    tick: 0,
    resourceAmount: [5000, 0, 1200],
    entities: [
      { id: 1, typeIndex: RIFLE, owner: 0, x: fx(1.5), y: fx(1.25), facing: 100 },
      { id: 2, typeIndex: TANK, owner: 1, x: fx(5.2), y: fx(3.7), facing: 700, state: STATE_MOVING, hp: 400 },
      { id: 3, typeIndex: HQ, owner: 0, x: footprintCentre(2, 4), y: footprintCentre(2, 4), hp: 3000 },
      { id: 4, typeIndex: HARVESTER, owner: 0, x: fx(9.5), y: fx(1.5), facing: 300, cargo: 50, hp: 300 },
    ],
  });
  push('basic', 'basic0', 1000);
  frame('basic', 1010, 16);
  frame('basic', 1100, 40);

  // Turns between two snapshots three ticks apart (100 ms at speed 1): 1020 -> 4, 4 -> 1020, a turn of exactly 512,
  // a new entity (no previous row), an id reused with a new serial (no previous row).
  setup('turns', 'hills', 'match', 'none', null, 1);
  defineSnapshot('turns0', {
    tick: 10,
    entities: [
      { id: 1, typeIndex: SCOUT, owner: 0, x: fx(2), y: fx(2), facing: 1020, state: STATE_MOVING, hp: 160 },
      { id: 2, typeIndex: SCOUT, owner: 0, x: fx(3), y: fx(2), facing: 4, state: STATE_MOVING, hp: 160 },
      { id: 3, typeIndex: TANK, owner: 1, x: fx(4), y: fx(2), facing: 0, state: STATE_MOVING, hp: 400 },
      { id: 5, typeIndex: RIFLE, owner: 0, x: fx(5), y: fx(3), facing: 0, state: STATE_MOVING },
      { id: 6, typeIndex: RIFLE, owner: 1, x: fx(7), y: fx(5), facing: 200 },
    ],
  });
  defineSnapshot('turns1', {
    tick: 13,
    entities: [
      { id: 1, typeIndex: SCOUT, owner: 0, x: fx(2.1), y: fx(2.05), facing: 4, state: STATE_MOVING, hp: 160 },
      { id: 2, typeIndex: SCOUT, owner: 0, x: fx(3.2), y: fx(1.9), facing: 1020, state: STATE_MOVING, hp: 160 },
      { id: 3, typeIndex: TANK, owner: 1, x: fx(4), y: fx(2.3), facing: 512, state: STATE_MOVING, hp: 400 },
      { id: 4, typeIndex: ROCKET, owner: 1, x: fx(6), y: fx(6), facing: 50, hp: 90 },
      { id: 5, typeIndex: RIFLE, owner: 0, x: fx(5.3), y: fx(3.3), facing: 256, state: STATE_MOVING },
      { id: 6, serial: 2, typeIndex: RIFLE, owner: 0, x: fx(7.5), y: fx(5.5), facing: 600 },
    ],
  });
  push('turns', 'turns0', 1000);
  push('turns', 'turns1', 2000);
  for (const [nowMs, stepMs] of [[2000, 0], [2025, 25], [2050, 25], [2075, 25], [2100, 25], [2400, 100]]) frame('turns', nowMs, stepMs);

  // Targets and states: a tank with a target (turret turn), a tank whose target stands on its point (aim = facing),
  // a harvester (no target), a rifleman attacking (body = aim, clip fire), moving (walk) and idle; hit points 400 of
  // 400 (no bar), 1 of 400 (byte 1), 0 (byte 1), 50 of 100, 89 of 90, 399 of 400 (byte 254).
  setup('combat', 'hills', 'match', 'none', null, 1);
  const combat = (tick, shift) => ({
    tick,
    entities: [
      { id: 1, typeIndex: TANK, owner: 0, x: fx(2 + shift), y: fx(2), facing: 0, state: STATE_ATTACKING, targetRow: 2, hp: 400 },
      { id: 2, typeIndex: TANK, owner: 0, x: fx(5), y: fx(5), facing: 300 + shift * 100, state: STATE_ATTACKING, targetRow: 3, hp: 1 },
      { id: 3, typeIndex: RIFLE, owner: 1, x: fx(4 - shift), y: fx(3 + shift), facing: 10, state: STATE_ATTACKING, targetRow: 0, hp: 0 },
      { id: 4, typeIndex: RIFLE, owner: 1, x: fx(5), y: fx(5), facing: 900, state: STATE_MOVING, hp: 50 },
      { id: 5, typeIndex: ROCKET, owner: 1, x: fx(1), y: fx(1 + shift), facing: 512, hp: 89 },
      { id: 6, typeIndex: HARVESTER, owner: 0, x: fx(8 + shift), y: fx(6), facing: 800, state: STATE_MOVING, hp: 300 },
      { id: 7, typeIndex: TANK, owner: 1, x: fx(10), y: fx(1.5), facing: 128, hp: 399 },
      { id: 8, typeIndex: SCOUT, owner: 1, x: fx(11), y: fx(7), facing: 640, state: STATE_ATTACKING, targetRow: 6, hp: 160 },
    ],
  });
  defineSnapshot('combat0', combat(0, 0));
  defineSnapshot('combat1', combat(3, 0.5));
  push('combat', 'combat0', 500);
  push('combat', 'combat1', 600);
  frame('combat', 630, 30);
  frame('combat', 700, 70);

  // Structures: complete and full, damaged, under construction with 1 tick left, with exactly the build time left
  // (progress 0) and with more than the build time left (progress clamped to 0).
  setup('builds', 'hills', 'match', 'none', null, 1);
  defineSnapshot('builds0', {
    tick: 5,
    entities: [
      { id: 1, typeIndex: HQ, owner: 0, x: footprintCentre(0, 4), y: footprintCentre(0, 4), hp: 3000 },
      { id: 2, typeIndex: BARRACKS, owner: 1, x: footprintCentre(5, 3), y: footprintCentre(0, 3), hp: 600 },
      { id: 3, typeIndex: FACTORY, owner: 0, x: footprintCentre(0, 3), y: footprintCentre(4, 3), hp: 900, constructionLeft: 1 },
      { id: 4, typeIndex: BARRACKS, owner: 0, x: footprintCentre(4, 3), y: footprintCentre(4, 3), hp: 120, constructionLeft: 450 },
      { id: 5, typeIndex: FACTORY, owner: 1, x: footprintCentre(8, 3), y: footprintCentre(4, 3), hp: 1, constructionLeft: 900 },
      { id: 9, typeIndex: RIFLE, owner: 1, x: fx(9.5), y: fx(1.5), facing: 700 },
    ],
  });
  push('builds', 'builds0', 0);
  frame('builds', 5, 5);

  // Fog for player 0: an enemy headquarters seen, then remembered (as last seen: darker, row -1, old hit points);
  // an enemy barracks never seen; an own factory under construction. Nodes: one seen and then out of view with a
  // lower amount (the seen amount stays), one never seen, one seen with amount 0 (not shown).
  setup('fog', 'wide', 'match', 'far', 0, 1);
  const fog = (tick, rifleX, hqHp, amounts) => ({
    tick,
    resourceAmount: amounts,
    entities: [
      { id: 1, typeIndex: RIFLE, owner: 0, x: fx(rifleX), y: fx(4.5), facing: 512, state: STATE_MOVING },
      { id: 2, typeIndex: HQ, owner: 1, x: footprintCentre(28, 4), y: footprintCentre(2, 4), hp: hqHp },
      { id: 3, typeIndex: BARRACKS, owner: 1, x: footprintCentre(35, 3), y: footprintCentre(4, 3), hp: 1200 },
      { id: 4, typeIndex: RIFLE, owner: 1, x: fx(29.5), y: fx(6.5), facing: 300 },
      { id: 5, typeIndex: FACTORY, owner: 0, x: footprintCentre(1, 3), y: footprintCentre(1, 3), hp: 400, constructionLeft: 375 },
    ],
  });
  // The fog is the simulation's vision, carried by the snapshot: fog1 has what the simulation would
  // give after fog0, the tiles seen at fog0 remembered and the headquarters as it was seen then.
  const FOG_MAP = { width: 40, height: 8 };
  defineSnapshot('fog0', { ...fog(0, 24.5, 2000, [800, 2000, 0]), map: FOG_MAP });
  const fog1 = { ...fog(3, 3.5, 1500, [500, 2000, 0]), map: FOG_MAP };
  const area = FOG_MAP.width * FOG_MAP.height;
  const seenNow = makeSnapshot(fog1).vision;
  const seenBefore = snapshots.get('fog0').vision;
  fog1.vision = [0, 1].map((p) =>
    Array.from({ length: area }, (_, tile) => (seenNow[p * area + tile] === 2 ? 2 : seenBefore[p * area + tile] === 0 ? 0 : 1)),
  );
  fog1.memory = [{ player: 0, id: 2, typeIndex: HQ, owner: 1, x: footprintCentre(28, 4), y: footprintCentre(2, 4), hp: 2000 }];
  defineSnapshot('fog1', fog1);
  push('fog', 'fog0', 0);
  frame('fog', 10, 10);
  push('fog', 'fog1', 100);
  frame('fog', 150, 50);
  frame('fog', 300, 100);

  // Errors. Each scene ends with its throw.
  defineSnapshot('small', { tick: 1, resourceAmount: [1, 2], entities: [{ id: 0, typeIndex: RIFLE, owner: 0, x: fx(1), y: fx(1) }] });
  setup('badnodes', 'hills', 'match', 'three', null, 1);
  push('badnodes', 'small', 0);
  frame('badnodes', 0, 0);

  defineSnapshot('depot', { tick: 1, entities: [{ id: 0, typeIndex: 0, owner: 0, x: footprintCentre(1, 2), y: footprintCentre(1, 2), constructionLeft: 5 }] });
  setup('zero', 'hills', 'zero', 'none', null, 1);
  push('zero', 'depot', 0);
  frame('zero', 0, 0);

  setup('tower', 'hills', 'tower', 'none', null, 1);

  defineSnapshot('two', { tick: 1, entities: [{ id: 0, typeIndex: RIFLE, owner: 0, x: fx(1), y: fx(1) }, { id: 1, typeIndex: RIFLE, owner: 1, x: fx(2), y: fx(2) }] });
  defineSnapshot('three', {
    tick: 2,
    entities: [
      { id: 0, typeIndex: RIFLE, owner: 0, x: fx(1), y: fx(1) },
      { id: 1, typeIndex: RIFLE, owner: 1, x: fx(2), y: fx(2) },
      { id: 2, typeIndex: RIFLE, owner: 1, x: fx(3), y: fx(3) },
    ],
  });
  setup('stale', 'hills', 'match', 'none', null, 1);
  push('stale', 'two', 0);
  pushView('stale', 'three', 50);
  frame('stale', 60, 10);

  setup('steps', 'hills', 'match', 'none', null, 1);
  frame('steps', 0, -1);
  frame('steps', 0, Number.NaN);
  frame('steps', 0, Infinity);
  push('steps', 'two', 0);
  frame('steps', 10, 0);

  defineSnapshot('badtarget', { tick: 1, entities: [{ id: 0, typeIndex: TANK, owner: 0, x: fx(1), y: fx(1), hp: 400, state: STATE_ATTACKING, targetRow: 5 }] });
  setup('badtarget', 'hills', 'match', 'none', null, 1);
  push('badtarget', 'badtarget', 0);
  frame('badtarget', 0, 0);

  defineSnapshot('badstate', { tick: 1, entities: [{ id: 0, typeIndex: RIFLE, owner: 0, x: fx(1), y: fx(1), state: 3 }] });
  setup('badstate', 'hills', 'match', 'none', null, 1);
  push('badstate', 'badstate', 0);
  frame('badstate', 0, 0);

  defineSnapshot('owner2', { tick: 1, credits: [0, 0, 0], entities: [{ id: 0, typeIndex: RIFLE, owner: 2, x: fx(1), y: fx(1) }] });
  setup('owner2', 'hills', 'match', 'none', null, 1);
  push('owner2', 'owner2', 0);
  frame('owner2', 0, 0);

  // The clock moves by each step also before the first snapshot (baked-clips.ts:54-61). A structure under
  // construction at full hit points still has a bar (structures.ts:155): 1200 of 1200, 100 of 450 ticks left.
  defineSnapshot('fullbuild', {
    tick: 1,
    entities: [{ id: 0, typeIndex: BARRACKS, owner: 0, x: footprintCentre(2, 3), y: footprintCentre(2, 3), hp: 1200, constructionLeft: 100 }],
  });
  setup('early', 'hills', 'match', 'none', null, 1);
  frame('early', 0, 20);
  frame('early', 5, 12.5);
  push('early', 'fullbuild', 10);
  frame('early', 20, 16);
}

/** A PNG file as the browser decodes it for map-loader.ts: RGBA, 4 bytes per pixel (grey g gives g, g, g, 255). */
function rgbaImage(bytes) {
  const image = decodePng(new Uint8Array(bytes));
  const pixels = image.width * image.height;
  const data = new Uint8Array(pixels * 4);
  for (let p = 0; p < pixels; p++) {
    const at = p * image.channels;
    const [r, g, b, a] =
      image.channels === 1
        ? [image.data[at], image.data[at], image.data[at], 255]
        : image.channels === 3
          ? [image.data[at], image.data[at + 1], image.data[at + 2], 255]
          : [image.data[at], image.data[at + 1], image.data[at + 2], image.data[at + 3]];
    data.set([r, g, b, a], p * 4);
  }
  return { width: image.width, height: image.height, data };
}

/** The map render of maps/spike-crossing, as the match page builds it (map-loader.ts). */
function spikeCrossing() {
  const folder = join(root, 'maps', 'spike-crossing');
  const read = (file) => readFileSync(join(folder, file));
  const mapJson = JSON.parse(read('map.json').toString('utf8'));
  const sourceHashes = Object.fromEntries(MAP_SOURCE_FILES.map((file) => [file, createHash('sha256').update(read(file)).digest('hex')]));
  const render = buildMapRender({
    mapJson,
    entitiesJson: JSON.parse(read('entities.json').toString('utf8')),
    sourceHashes,
    heightImage: rgbaImage(read('height.png')),
    blendImage: rgbaImage(read('blend.png')),
  });
  return { mapJson, render };
}

/**
 * The watched session of seed 4 on maps/spike-crossing. Every tick its snapshot goes into one view (speed 1) at
 * nowMs = tick * 100 / 3 and into the sight of each viewer. At every tick that is a multiple of FRAMES_EVERY, up to
 * FRAMES_UNTIL_TICK: a frame at nowMs + 10 (step 16.5; 0 for the first frame) and one at nowMs + 50 (step 40).
 */
function frameSections(t) {
  const { mapJson, render } = spikeCrossing();
  const map = parseMapFile(mapJson);
  const session = createSession({ seed: SEED, map, mapSources: readMapSources(mapJson), humanPlayer: null, maxTicks: WATCH_MAX_TICKS }, createAiPlayer);
  const ground = createHeightfield(render);
  const view = createMatchView(1);
  const heightsLine = `heights spike-crossing width=${render.width} height=${render.height} water=${String(render.waterLevel)} runs=${runs(render.heights)}`;
  const viewers = [null, 0].map((viewer) => ({
    viewer,
    lines: [heightsLine],
    model: createModel(view, createSight({ width: render.width, height: render.height }, MATCH_UNIT_TYPES, viewer), ground, MATCH_UNIT_TYPES, map.resources),
  }));
  let first = true;
  for (;;) {
    const tick = session.world.tick;
    const snapshot = takeSnapshot(session);
    const arrivalMs = (tick * 100) / 3;
    view.push(snapshot, arrivalMs);
    for (const { model } of viewers) model.sight.update(snapshot);
    if (tick % FRAMES_EVERY === 0) {
      for (const [offsetMs, stepMs] of [[10, first ? 0 : 16.5], [50, 40]]) {
        const nowMs = arrivalMs + offsetMs;
        for (const { model, lines } of viewers) lines.push(...frameLines(`frame ${tick} ${String(nowMs)} ${String(stepMs)}`, model, nowMs, stepMs));
      }
      first = false;
    }
    if (tick >= FRAMES_UNTIL_TICK || session.over) break;
    session.step();
  }
  for (const { viewer, lines } of viewers) {
    t.section(`frames watch viewer ${viewer === null ? 'null' : viewer}`);
    for (const line of lines) t.line(line);
  }
}

export function write() {
  const t = new Text();
  kindLines(t);
  phaseLines(t);
  colourLines(t);
  basisLines(t);
  uprightLines(t);
  caseLines(t);
  frameSections(t);
  return t.toString();
}
