// Writes the files that the C# port of the play layer is tested against (docs/unity/port-conventions.md,
// sections 9 and 12). The C# test is dotnet/Rts.Port.Tests/PlayTest.cs: keep the two files in step.
//
//   dotnet/oracle/play/session-watch.txt     a watch match (two computer players), seed 4, through the session API
//   dotnet/oracle/play/session-scripted.txt  seed 4, player 0 driven by a fixed script of intents, 3000 ticks
//   dotnet/oracle/play/sight.txt             fog, drawn rows and known structures: the two sessions and small cases
//   dotnet/oracle/play/hud-model.txt         buttons, queue, selection summary, player stats, clock, rings
//   dotnet/oracle/play/view.txt              the match view: push, alpha, rows, interpolated positions
//   dotnet/oracle/play/hit-test.txt          what is under a pixel, which own units a box holds
//   dotnet/oracle/play/controller.txt        a fixed script of pointer and key calls against recording deps
//   dotnet/oracle/play/minimap.txt           minimap geometry and base picture
//   dotnet/oracle/play/heightfield.txt       corner heights and the ground height
//   dotnet/oracle/play/picking.txt           the ground point under a ray
//   dotnet/oracle/play/convert.txt           fixed point and world units, facing
//   dotnet/oracle/play/pacer.txt             the game clock of the worker
//   dotnet/oracle/play/probe-gate.txt        when a placement probe may be answered
//   dotnet/oracle/play/replay.txt            replay files of the two sessions, changed and malformed copies, and their check
//
//   node tools/port/write-play-oracles.mjs           writes the files
//   node tools/port/write-play-oracles.mjs --check   fails when a file on disk differs from what the code gives now
//
// It reads the TypeScript sources directly, so it needs no build.
//
// Text rules, the same on both sides:
// - A file is a list of sections. A section starts with a line "## <name>"; the C# test makes one check per section.
// - A case line is "<input> => <output>". The C# test reads the input part from this file, runs the ported code
//   on it and writes the line again with its own output. Lines without " => " (definitions of snapshots and maps,
//   and the dumps of the session files) are written by the C# test from its own run, or copied when they define an input.
// - An integer is written in decimal. A real number x is written as the integer Math.floor(x * 1e6 + 0.5)
//   (micro-units), so that the text does not depend on how a language prints a double; NaN and the infinities as
//   NaN, Infinity, -Infinity. A real number in an input part is written by String(x) (the shortest text that
//   reads back as the same double).
// - A list is comma-separated; an empty list is "-". A boolean is true or false. An entity ref is id:serial.
// - A case that throws gives the output "throws" (the error texts may differ between the languages).
//
// The helpers of this format that do not depend on the game (R, list, bool, attempt, runs, bits, the base class
// Text and sampler) are in tools/port/run-oracles/lib/format.mjs, which the oracles of Rts.Run share.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createAiPlayer } from '../../src/ai/index.ts';
import { MATCH_START, MATCH_UNIT_TYPES, matchTypeIndex } from '../../src/data/match-data.ts';
import { MAP_SOURCE_FILES, parseMapFile, readMapSources } from '../../src/match/map-file.ts';
import { createController } from '../../src/play/controller.ts';
import { facingToRadians, toFixedPoint, toWorld } from '../../src/play/convert.ts';
import { createHeightfield } from '../../src/play/heightfield.ts';
import { createHitTester } from '../../src/play/hit-test.ts';
import {
  buildButtons,
  formatClock,
  isHeadquarters,
  labelOf,
  playerStats,
  powerButtons,
  powerMarkers,
  powerView,
  rankPanel,
  queueOf,
  selectionRings,
  shownBuildButtons,
  summarize,
  trainButtons,
  unitsTowardCap,
} from '../../src/play/hud-model.ts';
import { minimapBase, minimapToWorld, worldToMinimap } from '../../src/play/minimap-model.ts';
import { createPacer } from '../../src/play/pacer.ts';
import { pickGround } from '../../src/play/picking.ts';
import { createProbeGate } from '../../src/play/probe-gate.ts';
import { PATH_FIELDS, PLAY_MAX_TICKS } from '../../src/play/protocol.ts';
import { runReplay } from '../../src/play/replay.ts';
import { createSession } from '../../src/play/session.ts';
import { createSight } from '../../src/play/sight.ts';
import { takeSnapshot } from '../../src/play/snapshot.ts';
import { createMatchView } from '../../src/play/view.ts';
import { FP_ONE, STATE_ATTACKING, STATE_IDLE, STATE_MOVING, canPlaceStructure, hashWorld } from '../../src/sim/index.ts';
import { makeSnapshot } from '../../test/helpers/snapshots.ts';
import { R, Text as BaseText, attempt, bits, bool, list, runs, sampler } from './run-oracles/lib/format.mjs';

const root = fileURLToPath(new URL('../..', import.meta.url));
const check = process.argv.includes('--check');

const mapJson = JSON.parse(readFileSync(join(root, 'maps/spike-crossing/map.json'), 'utf8'));
const MAP = parseMapFile(mapJson);
const MAP_SOURCES = readMapSources(mapJson);
const MAP_SIZE = { width: MAP.map.width, height: MAP.map.height };

const HQ = matchTypeIndex('usa_headquarters');
const BARRACKS = matchTypeIndex('usa_training_ground');
const FACTORY = matchTypeIndex('usa_vehicle_plant');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');
const RIFLE = matchTypeIndex('usa_rifleman');
const ROCKET = matchTypeIndex('usa_missile_team');
const SCOUT = matchTypeIndex('usa_recon_car');
const TANK = matchTypeIndex('usa_strike_tank');

// The two sessions. The C# test uses the same numbers.
const SEED = 4;
const WATCH_MAX_TICKS = 54_000;
const SCRIPTED_TICKS = 3000;
const STORE_EVERY = 30; // a snapshot is kept every 30 ticks (and at the last tick) for the module sections
const SAMPLE_EVERY = 150; // the session files print a snapshot every 150 ticks and at the last tick

// ---------------------------------------------------------------- text

function refText(ref) {
  return ref === null || ref === undefined ? '~' : `${ref.id}:${ref.serial}`;
}

function refsText(refs) {
  return refs.length === 0 ? '-' : Array.from(refs, refText).join(',');
}

function speedText(speed) {
  return speed === 'max' ? 'max' : String(speed);
}

function readSpeed(text) {
  return text === 'max' ? 'max' : Number(text);
}

/** The text of a file, with the definitions of snapshots and maps that the play layer's cases use. */
class Text extends BaseText {
  constructor() {
    super();
    this.snapshots = new Map();
    this.maps = new Map();
  }

  section(name) {
    super.section(name);
    // Definitions hold for one section, so that every section can be checked alone.
    this.snapshots = new Map();
    this.maps = new Map();
  }

  // ---- definitions of inputs

  /** A hand-made snapshot (test/helpers/snapshots.ts), written in full so that the C# test can build the same one. */
  snapshot(name, spec) {
    const players = spec.credits?.length ?? 2;
    const zeros = () => new Array(players).fill(0);
    const entities = (spec.entities ?? []).map((entity) => ({
      serial: 1,
      state: STATE_IDLE,
      facing: 0,
      hp: 100,
      targetRow: -1,
      constructionLeft: 0,
      cargo: 0,
      queueTicksLeft: 0,
      queue: [],
      ...entity,
    }));
    const full = {
      tick: spec.tick ?? 0,
      over: spec.over ?? false,
      credits: spec.credits ?? zeros(),
      rejected: spec.rejected ?? zeros(),
      defeated: spec.defeated ?? zeros(),
      resourceAmount: spec.resourceAmount ?? [],
      entities,
      map: spec.map,
      vision: spec.vision,
      memory: spec.memory,
      points: spec.points,
    };
    // Built first: the line writes its vision and memory, the default vision included.
    const snapshot = makeSnapshot(full);
    const entityText = (e) =>
      [e.id, e.serial, e.typeIndex, e.owner, e.x, e.y, e.state, e.facing, e.hp, e.targetRow, e.constructionLeft, e.cargo, e.queueTicksLeft, e.queue.length === 0 ? '-' : e.queue.join('/')].join(',');
    this.line(
      `snapshot ${name} tick=${full.tick} over=${bool(full.over)} credits=${list(full.credits)} rejected=${list(full.rejected)}` +
        ` defeated=${list(full.defeated)} resources=${list(full.resourceAmount)} entities=${entities.length === 0 ? '-' : entities.map(entityText).join(';')}` +
        ` vision=${runs(snapshot.vision) || '-'} memory=${list(snapshot.memory)} points=${list(snapshot.points)}`,
    );
    this.snapshots.set(name, snapshot);
    return snapshot;
  }

  /** A MapRender, written in full. */
  map(name, map) {
    this.line(
      `map ${name} width=${map.width} height=${map.height} water=${String(map.waterLevel)} heights=${list(map.heights)} blend=${list(map.blend)} passable=${list(map.passable)}`,
    );
    this.maps.set(name, map);
    return map;
  }
}

// ---------------------------------------------------------------- shared formats

function snapshotLines(t, prefix, snapshot) {
  const s = snapshot;
  t.line(`${prefix} tick ${s.tick}`);
  t.line(`${prefix} over ${bool(s.over)}`);
  t.line(`${prefix} count ${s.count}`);
  t.line(`${prefix} id ${list(s.id)}`);
  t.line(`${prefix} serial ${list(s.serial)}`);
  t.line(`${prefix} typeIndex ${list(s.typeIndex)}`);
  t.line(`${prefix} owner ${list(s.owner)}`);
  t.line(`${prefix} state ${list(s.state)}`);
  t.line(`${prefix} x ${list(s.x)}`);
  t.line(`${prefix} y ${list(s.y)}`);
  t.line(`${prefix} facing ${list(s.facing)}`);
  t.line(`${prefix} hp ${list(s.hp)}`);
  t.line(`${prefix} targetRow ${list(s.targetRow)}`);
  t.line(`${prefix} constructionLeft ${list(s.constructionLeft)}`);
  t.line(`${prefix} cargo ${list(s.cargo)}`);
  t.line(`${prefix} queueLength ${list(s.queueLength)}`);
  t.line(`${prefix} queueTypes ${list(s.queueTypes)}`);
  t.line(`${prefix} queueTicksLeft ${list(s.queueTicksLeft)}`);
  t.line(`${prefix} credits ${list(s.credits)}`);
  t.line(`${prefix} rejected ${list(s.rejected)}`);
  t.line(`${prefix} defeated ${list(s.defeated)}`);
  t.line(`${prefix} resourceAmount ${list(s.resourceAmount)}`);
  t.line(`${prefix} unitCosts ${s.unitCosts === undefined ? '-' : list(s.unitCosts)}`);
  t.line(`${prefix} upgrades ${s.upgrades === undefined ? '-' : list(s.upgrades)}`);
  t.line(`${prefix} maxHp ${s.maxHp === undefined ? '-' : list(s.maxHp)}`);
  t.line(`${prefix} air ${s.air === undefined ? '-' : list(s.air)}`);
  t.line(`${prefix} freePads ${s.freePads === undefined ? '-' : list(s.freePads)}`);
  t.line(`${prefix} level ${s.level === undefined ? '-' : list(s.level)}`);
  t.line(`${prefix} rally ${s.rally === undefined ? '-' : list(s.rally)}`);
  t.line(`${prefix} path ${pathText(s)}`);
  t.line(`${prefix} points ${list(s.points)}`);
  t.line(`${prefix} superweapons ${s.superweapons === undefined ? '-' : list(s.superweapons)}`);
  t.line(`${prefix} strikes ${s.strikes === undefined ? '-' : list(s.strikes)}`);
  t.line(`${prefix} ranks ${s.ranks === undefined ? '-' : list(s.ranks)}`);
  t.line(`${prefix} powers ${s.powers === undefined ? '-' : list(s.powers)}`);
  t.line(`${prefix} boosts ${s.boosts === undefined ? '-' : list(s.boosts)}`);
  t.line(`${prefix} zones ${s.zones === undefined ? '-' : list(s.zones)}`);
}

/** The rows of Snapshot.path with orders: row=kind/x/y,... joined by ";"; "-" when none or left out. */
function pathText(s) {
  if (s.path === undefined) return '-';
  const rows = [];
  for (let row = 0; row < s.count; row++) {
    const at = row * PATH_FIELDS;
    const steps = [];
    for (let k = 0; k < s.path[at]; k++) steps.push(`${s.path[at + 1 + 3 * k]}/${s.path[at + 2 + 3 * k]}/${s.path[at + 3 + 3 * k]}`);
    if (steps.length > 0) rows.push(`${row}=${steps.join(',')}`);
  }
  return rows.length === 0 ? '-' : rows.join(';');
}

function resultText(result) {
  if (result === null) return 'null';
  const players = result.players.map((p) => `${p.credits}/${p.units}/${p.structures}/${bool(p.defeated)}`).join(';');
  return `seed=${result.seed} ticks=${result.ticks} winner=${result.winner === null ? 'null' : result.winner} reason=${result.reason} finalHash=${result.finalHash} players=${players}`;
}

function commandText(command) {
  const head = `tick=${command.tick} player=${command.player} seq=${command.seq} type=${command.type}`;
  if (command.type === 'build') return `${head} typeIndex=${command.typeIndex} tileX=${command.tileX} tileY=${command.tileY}`;
  if (command.type === 'train') return `${head} structure=${command.structure} typeIndex=${command.typeIndex}`;
  if (command.type === 'capture') return `${head} units=${list(command.units)} point=${command.point}`;
  if (command.type === 'rally') return `${head} structure=${command.structure} x=${command.x} y=${command.y}`;
  if (command.type === 'fire') return `${head} structure=${command.structure} x=${command.x} y=${command.y}`;
  if (command.type === 'attack') return `${head} units=${list(command.units)} target=${command.target}`;
  if (command.type === 'hold') return `${head} units=${list(command.units)}`;
  if (command.type === 'waypoint') return `${head} units=${list(command.units)} order=${command.order} x=${command.x} y=${command.y} target=${command.target}`;
  if (command.type === 'buyPower') return `${head} power=${command.power}`;
  if (command.type === 'cast') return `${head} power=${command.power} x=${command.x} y=${command.y} units=${list(command.units)}`;
  return `${head} units=${list(command.units)} x=${command.x} y=${command.y}`;
}

function replayLines(t, replay) {
  t.line(`replay format=${replay.format} seed=${replay.seed} mapName=${replay.mapName} humanPlayer=${replay.humanPlayer === null ? 'null' : replay.humanPlayer} endTick=${replay.endTick} finalHash=${replay.finalHash}`);
  t.line(`replay mapSources ${MAP_SOURCE_FILES.map((file) => `${file}=${replay.mapSources[file]}`).join(' ')} count=${Object.keys(replay.mapSources).length}`);
  t.line(`replay hashes ${list(replay.hashes)}`);
  t.line(`replay commands ${replay.commands.length}`);
  replay.commands.forEach((command, k) => t.line(`replay command ${k} ${commandText(command)}`));
  t.line(`replay result ${resultText(replay.result)}`);
}

/** The intent as one line of text; ~ is a missing ref. */
function intentText(intent) {
  switch (intent.type) {
    case 'move':
    case 'attackMove':
      return `${intent.type} units=${refsText(intent.units)} x=${intent.x} y=${intent.y}`;
    case 'stop':
      return `stop units=${refsText(intent.units)}`;
    case 'build':
      return `build typeIndex=${intent.typeIndex} tileX=${intent.tileX} tileY=${intent.tileY}`;
    case 'train':
      return `train structure=${refText(intent.structure)} typeIndex=${intent.typeIndex}`;
    case 'capture':
      return `capture units=${refsText(intent.units)} point=${intent.point}`;
    case 'rally':
      return `rally structure=${refText(intent.structure)} x=${intent.x} y=${intent.y}`;
    case 'attack':
      return `attack units=${refsText(intent.units)} target=${refText(intent.target)}`;
    case 'hold':
      return `hold units=${refsText(intent.units)}`;
    case 'guard':
    case 'patrol':
    case 'attackGround':
      return `${intent.type} units=${refsText(intent.units)} x=${intent.x} y=${intent.y}`;
    case 'waypoint':
      return `waypoint units=${refsText(intent.units)} order=${intent.order} x=${intent.x} y=${intent.y} target=${refText(intent.target)} point=${intent.point}`;
  }
  throw new Error(`unknown intent ${intent.type}`);
}

function hitText(hit) {
  if (hit.kind === 'entity') return `entity ${hit.row}`;
  if (hit.kind === 'ground') return `ground ${R(hit.x)} ${R(hit.z)}`;
  return 'none';
}

function seenText(seen) {
  return `${refText(seen.ref)}/${seen.typeIndex}/${seen.owner}/${seen.tileX}/${seen.tileY}/${seen.hp}/${seen.constructionLeft}/${bool(seen.current)}/${seen.row}`;
}

function structuresText(structures) {
  return structures.length === 0 ? '-' : structures.map(seenText).join(';');
}

function buttonsText(buttons) {
  if (buttons.length === 0) return '-';
  return buttons
    .map((b) => `${b.typeIndex}/${b.id}/${b.label}/${b.cost}/${b.seconds}/${b.hotkey}/${bool(b.enabled)}/${b.reason ?? 'null'}/${b.missing.length === 0 ? '-' : b.missing.join('+')}`)
    .join(';');
}

function queueText(queue) {
  const entries = queue.entries.length === 0 ? '-' : queue.entries.map((entry) => `${entry.typeIndex}:${entry.label}`).join(';');
  return `entries=${entries} progress=${R(queue.progress)} waiting=${bool(queue.waiting)}`;
}

function summaryText(summary) {
  const groups = summary.groups.length === 0 ? '-' : summary.groups.map((g) => `${g.typeIndex}:${g.label}:${g.count}:${g.hp}:${g.maxHp}`).join(';');
  let single = 'null';
  if (summary.single !== null) {
    const s = summary.single;
    const cargo = s.cargo === null ? 'null' : `${s.cargo.carried}:${s.cargo.capacity}`;
    single = `${s.hp}:${s.maxHp}:${s.level}:${s.levelName}:${cargo}:${s.construction === null ? 'null' : R(s.construction)}`;
  }
  return `title="${summary.title}" groups=${groups} single=${single}`;
}

function statsText(stats) {
  return `credits=${stats.credits} units=${stats.units} unitCap=${stats.unitCap} structures=${stats.structures} defeated=${bool(stats.defeated)}`;
}

function ringsText(rings) {
  return rings.length === 0 ? '-' : rings.map((ring) => `${R(ring.x)}:${R(ring.z)}:${R(ring.size)}:${bool(ring.square)}`).join(';');
}

// ---------------------------------------------------------------- sessions

function entitiesOf(world, player, typeIndex) {
  const found = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === player && world.typeIndex[i] === typeIndex) found.push(i);
  }
  return found;
}

function refsOf(session, indices) {
  return indices.map((id) => ({ id, serial: session.serial[id] }));
}

function sessionLines(t, session, snapshot) {
  snapshotLines(t, 's', snapshot);
  const { world } = session;
  t.line(`session tick=${world.tick} over=${bool(session.over)} hash=${hashWorld(world)} highWater=${world.highWater} capacity=${world.capacity}`);
  t.line(`session serial ${list(session.serial.subarray(0, world.highWater))}`);
  const replay = session.replay();
  const last = replay.hashes.length === 0 ? '-' : String(replay.hashes[replay.hashes.length - 1]);
  t.line(`session replay commands=${replay.commands.length} endTick=${replay.endTick} hashes=${replay.hashes.length} lastHash=${last} finalHash=${replay.finalHash} result=${resultText(replay.result)}`);
}

/** The first tile in row order around the headquarters where a barracks may stand now (test/play-replay.test.ts). */
function barracksSite(world, headquarters) {
  const centreX = world.x[headquarters] >> 10;
  const centreY = world.y[headquarters] >> 10;
  for (let tileY = centreY - 8; tileY <= centreY + 8; tileY++) {
    for (let tileX = centreX + 4; tileX <= centreX + 10; tileX++) {
      if (canPlaceStructure(world, 0, BARRACKS, tileX, tileY)) return { tileX, tileY };
    }
  }
  throw new Error('scripted human: no tile for a barracks');
}

/**
 * Player 0 as a script of intents (after test/play-replay.test.ts): at tick 0 a barracks, a harvester, and intents
 * that are dropped or refused; a rally point and three riflemen when the barracks is complete; then moves, an attack-move, a stop and
 * a stale order. Returns the intents of the current tick; the C# test reads them from the file.
 */
function scriptedHuman(session) {
  const { world } = session;
  let ordersGiven = 0;
  let riflemenTrained = false;
  let firstOrderTick = -1;
  let lostRifle = null;
  return () => {
    const intents = [];
    const [headquarters] = entitiesOf(world, 0, HQ);
    const [enemyHeadquarters] = entitiesOf(world, 1, HQ);
    if (world.tick === 0) {
      const harvesters = entitiesOf(world, 0, HARVESTER);
      const site = barracksSite(world, headquarters);
      intents.push({ type: 'build', typeIndex: BARRACKS, ...site });
      intents.push({ type: 'train', structure: refsOf(session, [headquarters])[0], typeIndex: HARVESTER });
      // Dropped: no unit left, a structure, a wrong serial, an enemy unit, a stale train.
      intents.push({ type: 'stop', units: [] });
      intents.push({ type: 'move', units: refsOf(session, [headquarters]), x: 5000, y: 5000 });
      intents.push({ type: 'move', units: [{ id: harvesters[0], serial: 2 }], x: 5000, y: 5000 });
      intents.push({ type: 'attackMove', units: refsOf(session, entitiesOf(world, 1, HARVESTER)), x: 5000, y: 5000 });
      intents.push({ type: 'train', structure: { id: headquarters, serial: 2 }, typeIndex: HARVESTER });
      // Refused by the checks of the session: they throw and schedule nothing.
      intents.push({ type: 'stop', units: [refsOf(session, [harvesters[0]])[0], refsOf(session, [harvesters[0]])[0]] });
      intents.push({ type: 'stop', units: [{ id: harvesters[0], serial: 0 }] });
      intents.push({ type: 'stop', units: [null] });
      intents.push({ type: 'move', units: refsOf(session, [harvesters[0]]), x: 128 * FP_ONE, y: 10 });
      intents.push({ type: 'attackMove', units: refsOf(session, [harvesters[0]]), x: 10, y: -1 });
      intents.push({ type: 'build', typeIndex: 8, tileX: 1, tileY: 1 });
      intents.push({ type: 'build', typeIndex: BARRACKS, tileX: 1, tileY: 128 });
      intents.push({ type: 'train', structure: null, typeIndex: HARVESTER });
      intents.push({ type: 'train', structure: { id: 8192, serial: 1 }, typeIndex: HARVESTER });
      intents.push({ type: 'capture', units: refsOf(session, [harvesters[0]]), point: 6 });
      return intents;
    }
    if (world.tick === 40) {
      // Scheduled, then refused by the simulation (rejected counts them): out of build range, an enemy structure.
      intents.push({ type: 'build', typeIndex: BARRACKS, tileX: 100, tileY: 100 });
      intents.push({ type: 'train', structure: refsOf(session, [enemyHeadquarters])[0], typeIndex: RIFLE });
      return intents;
    }
    const [barracks] = entitiesOf(world, 0, BARRACKS);
    if (!riflemenTrained && barracks !== undefined && world.constructionLeft[barracks] === 0) {
      // The riflemen walk to the rally point of the barracks; a stale ref drops a second rally.
      intents.push({ type: 'rally', structure: refsOf(session, [barracks])[0], x: 26 * FP_ONE + 300, y: 30 * FP_ONE + 700 });
      intents.push({ type: 'rally', structure: { id: barracks, serial: session.serial[barracks] + 1 }, x: 1, y: 1 });
      for (let k = 0; k < 3; k++) intents.push({ type: 'train', structure: refsOf(session, [barracks])[0], typeIndex: RIFLE });
      riflemenTrained = true;
    }
    const riflemen = entitiesOf(world, 0, RIFLE);
    if (ordersGiven === 0 && riflemen.length === 3) {
      intents.push({ type: 'move', units: refsOf(session, riflemen), x: 30 * FP_ONE, y: 34 * FP_ONE });
      intents.push({ type: 'move', units: refsOf(session, entitiesOf(world, 0, HARVESTER).slice(0, 1)), x: 22 * FP_ONE, y: 26 * FP_ONE });
      firstOrderTick = world.tick;
      // A ref with a serial that no entity has: the session drops it from the order.
      lostRifle = { id: riflemen[2], serial: session.serial[riflemen[2]] + 1 };
      ordersGiven = 1;
    } else if (ordersGiven === 1 && world.tick === firstOrderTick + 300) {
      intents.push({ type: 'attackMove', units: refsOf(session, riflemen), x: 64 * FP_ONE, y: 64 * FP_ONE });
      ordersGiven = 2;
    } else if (ordersGiven === 2 && world.tick === firstOrderTick + 420) {
      intents.push({ type: 'stop', units: refsOf(session, riflemen.slice(0, 1)) });
      intents.push({ type: 'move', units: [lostRifle, ...refsOf(session, riflemen.slice(1, 2))], x: 40 * FP_ONE + 333, y: 44 * FP_ONE + 777 });
      ordersGiven = 3;
    } else if (ordersGiven === 3 && world.tick === firstOrderTick + 600) {
      const harvesters = entitiesOf(world, 0, HARVESTER);
      intents.push({ type: 'attackMove', units: refsOf(session, harvesters.slice(1)), x: 20 * FP_ONE, y: 18 * FP_ONE });
      intents.push({ type: 'train', structure: refsOf(session, [headquarters])[0], typeIndex: HARVESTER });
      // The base pump of player 0 (point 0): the rifleman captures it, the harvester ignores the order.
      intents.push({ type: 'capture', units: refsOf(session, [...riflemen.slice(2), harvesters[0]]), point: 0 });
      ordersGiven = 4;
    } else if (ordersGiven === 4 && world.tick === firstOrderTick + 900) {
      // The unit orders: an attack with four queued orders behind it, and a hold.
      const enemy = refsOf(session, [enemyHeadquarters])[0];
      const [first, second] = refsOf(session, riflemen);
      intents.push({ type: 'attack', units: [first], target: enemy });
      intents.push({ type: 'waypoint', units: [first], order: 1, x: 30 * FP_ONE + 11, y: 40 * FP_ONE + 22, target: null, point: -1 });
      intents.push({ type: 'waypoint', units: [first], order: 2, x: 36 * FP_ONE, y: 40 * FP_ONE, target: null, point: -1 });
      intents.push({ type: 'waypoint', units: [first], order: 3, x: 0, y: 0, target: enemy, point: -1 });
      intents.push({ type: 'waypoint', units: [first], order: 4, x: 0, y: 0, target: null, point: 1 });
      intents.push({ type: 'hold', units: [second] });
      // Dropped: a stale target. Refused: an unknown waypoint order, a target on a move waypoint.
      intents.push({ type: 'attack', units: [first], target: { id: enemy.id, serial: enemy.serial + 1 } });
      intents.push({ type: 'waypoint', units: [first], order: 9, x: 0, y: 0, target: null, point: -1 });
      intents.push({ type: 'waypoint', units: [first], order: 1, x: 5, y: 5, target: enemy, point: -1 });
      ordersGiven = 5;
    } else if (ordersGiven === 5 && world.tick === firstOrderTick + 1200) {
      const [, second, third] = refsOf(session, riflemen);
      intents.push({ type: 'patrol', units: [second], x: 34 * FP_ONE + 512, y: 30 * FP_ONE });
      if (third !== undefined) intents.push({ type: 'guard', units: [third], x: 28 * FP_ONE, y: 31 * FP_ONE });
      ordersGiven = 6;
    } else if (ordersGiven === 6 && world.tick === firstOrderTick + 1500) {
      intents.push({ type: 'attackGround', units: refsOf(session, riflemen.slice(1, 2)), x: 33 * FP_ONE, y: 29 * FP_ONE });
      ordersGiven = 7;
    }
    return intents;
  };
}

function submitAll(t, session, intents) {
  for (const intent of intents) t.run(`intent ${session.world.tick} ${intentText(intent)}`, () => bool(session.submit(intent)));
}

/** Runs a session; writes its file; returns the kept snapshots and the replay (as JSON text). */
function runSession(kind) {
  const scripted = kind === 'scripted';
  const options = scripted
    ? { seed: SEED, map: MAP, mapSources: MAP_SOURCES, humanPlayer: 0, maxTicks: PLAY_MAX_TICKS }
    : { seed: SEED, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: WATCH_MAX_TICKS };
  const session = createSession(options, createAiPlayer);
  const t = new Text();
  t.section(`setup seed=${options.seed} humanPlayer=${options.humanPlayer === null ? 'null' : options.humanPlayer} maxTicks=${options.maxTicks}`);
  t.line(`session humanPlayer=${session.humanPlayer === null ? 'null' : session.humanPlayer} over=${bool(session.over)} serialLength=${session.serial.length}`);
  const stored = [];
  const human = scripted ? scriptedHuman(session) : null;
  for (;;) {
    const tick = session.world.tick;
    const last = scripted ? tick === SCRIPTED_TICKS : session.over;
    let snapshot = null;
    if (tick % STORE_EVERY === 0 || last) {
      snapshot = takeSnapshot(session);
      stored.push(snapshot);
    }
    if (tick % SAMPLE_EVERY === 0 || last) {
      t.section(`tick ${tick}`);
      sessionLines(t, session, snapshot);
    }
    if (last) break;
    if (human !== null) submitAll(t, session, human());
    session.step();
  }

  t.section('end');
  if (scripted) {
    // Commands that wait for the current tick: the replay leaves them out, and its final hash is the hash before them.
    const riflemen = entitiesOf(session.world, 0, RIFLE);
    submitAll(t, session, [
      { type: 'stop', units: refsOf(session, riflemen.slice(0, 1)) },
      { type: 'move', units: refsOf(session, entitiesOf(session.world, 0, HARVESTER).slice(0, 2)), x: 12345, y: 23456 },
    ]);
    t.line(`hash ${hashWorld(session.world)}`);
    t.run('result', () => resultText(session.result()));
  } else {
    t.run(`intent ${session.world.tick} stop units=-`, () => bool(session.submit({ type: 'stop', units: [] })));
    t.run('result', () => resultText(session.result()));
    t.run('step', () => {
      session.step();
      return 'ok';
    });
  }
  const replay = session.replay();
  replayLines(t, replay);
  return { text: t.toString(), stored, replay };
}

// ---------------------------------------------------------------- sight

function sightSample(t, prefix, sight, snapshot) {
  t.line(`${prefix} ${snapshot.tick} tiles ${runs(sight.tiles)}`);
  t.line(`${prefix} ${snapshot.tick} drawn ${bits(sight.drawn)}`);
  t.line(`${prefix} ${snapshot.tick} structures ${sight.structures.length}`);
  for (const seen of sight.structures) t.line(`${prefix} ${snapshot.tick} st ${seenText(seen)}`);
  const visible = [];
  for (let k = 0; k < 16; k++) visible.push(sight.isVisible(k * 8 + 3.25, 124.75 - k * 8) ? 1 : 0);
  visible.push(sight.isVisible(-0.5, 3) ? 1 : 0);
  visible.push(sight.isVisible(MAP_SIZE.width, 5) ? 1 : 0);
  t.line(`${prefix} ${snapshot.tick} visible ${bits(visible)}`);
}

function sessionSight(t, name, stored, viewer, every) {
  t.section(`${name} viewer ${viewer === null ? 'null' : viewer}`);
  const sight = createSight(MAP_SIZE, MATCH_UNIT_TYPES, viewer);
  const lastTick = stored[stored.length - 1].tick;
  for (const snapshot of stored) {
    sight.update(snapshot);
    if (snapshot.tick % every === 0 || snapshot.tick === lastTick) sightSample(t, 'v', sight, snapshot);
  }
}

function tileCentre(tile) {
  return tile * FP_ONE + (FP_ONE >> 1);
}

function footprintCentre(tile, footprint) {
  return tile * FP_ONE + footprint * (FP_ONE >> 1);
}

function fixed(world) {
  return Math.round(world * FP_ONE);
}

function unitAt(id, owner, tileX, tileY, typeIndex = RIFLE, extra = {}) {
  return { id, typeIndex, owner, x: tileCentre(tileX), y: tileCentre(tileY), ...extra };
}

function structureAt(id, owner, typeIndex, tileX, tileY, extra = {}) {
  const footprint = MATCH_UNIT_TYPES[typeIndex].structure.footprint;
  return { id, typeIndex, owner, x: footprintCentre(tileX, footprint), y: footprintCentre(tileY, footprint), ...extra };
}

function sightCaseText(sight) {
  return `drawn=${bits(sight.drawn)} structures=${structuresText(sight.structures)} tiles=${runs(sight.tiles)}`;
}

/** Small cases after test/play-sight.test.ts. Lines: sight, snapshot, update, visible. */
function sightCases(t) {
  const sights = new Map();
  const make = (name, width, height, viewer) =>
    t.run(`sight ${name} width=${width} height=${height} viewer=${viewer === null ? 'null' : viewer}`, () => {
      sights.set(name, createSight({ width, height }, MATCH_UNIT_TYPES, viewer));
      return 'ok';
    });
  const update = (name, snapshotName) =>
    t.run(`update ${name} ${snapshotName}`, () => {
      const sight = sights.get(name);
      sight.update(t.snapshots.get(snapshotName));
      return sightCaseText(sight);
    });
  const visible = (name, x, z) => t.run(`visible ${name} ${String(x)} ${String(z)}`, () => bool(sights.get(name).isVisible(x, z)));

  t.section('cases reveal');
  make('a', 40, 40, 0);
  t.snapshot('one', { entities: [unitAt(0, 0, 10, 10)] });
  update('a', 'one');
  for (const [x, z] of [[16.5, 10.5], [17.5, 10.5], [14.5, 14.5], [15.5, 14.5], [4.5, 10.5], [3.5, 10.5], [10, 10], [-0.01, 30], [30, 40], [Number.NaN, 1]]) visible('a', x, z);
  for (const constructionLeft of [0, 500]) {
    const name = `hq${constructionLeft}`;
    make(name, 40, 40, 0);
    t.snapshot(`s${name}`, { entities: [structureAt(0, 0, HQ, 4, 4, { constructionLeft })] });
    update(name, `s${name}`);
  }

  t.section('cases explored');
  make('a', 40, 40, 0);
  t.snapshot('t1', { tick: 1, entities: [unitAt(0, 0, 5, 5), unitAt(1, 1, 30, 30)] });
  t.snapshot('t2', { tick: 2, entities: [unitAt(0, 0, 25, 5), unitAt(1, 1, 30, 30)] });
  update('a', 't1');
  update('a', 't2');
  make('b', 40, 40, 0);
  t.snapshot('drawn', { entities: [unitAt(0, 0, 10, 10), unitAt(1, 1, 16, 10), unitAt(2, 1, 17, 10), unitAt(3, 0, 39, 39)] });
  update('b', 'drawn');
  make('c', 40, 40, 0);
  t.snapshot('footprints', { entities: [unitAt(0, 0, 10, 11), structureAt(1, 1, BARRACKS, 16, 10), structureAt(2, 1, BARRACKS, 17, 10)] });
  update('c', 'footprints');

  t.section('cases attackers');
  const attacker = (targetRow, state = STATE_ATTACKING) => ({ ...unitAt(5, 1, 20, 3, TANK), state, targetRow });
  const viewerBarracks = structureAt(1, 0, BARRACKS, 2, 2);
  make('a', 40, 40, 0);
  t.snapshot('attacked', { entities: [viewerBarracks, attacker(0)] });
  update('a', 'attacked');
  visible('a', 20.5, 3.5);
  const cases = [attacker(1), attacker(3), attacker(-1), attacker(0, STATE_IDLE), attacker(0, STATE_MOVING)];
  cases.forEach((enemy, k) => {
    make(`n${k}`, 40, 40, 0);
    t.snapshot(`n${k}`, { credits: [0, 0, 0], entities: [viewerBarracks, unitAt(3, 2, 30, 30), enemy, unitAt(6, 1, 25, 3)] });
    update(`n${k}`, `n${k}`);
  });
  make('b', 40, 40, 0);
  t.snapshot('b1', { tick: 1, entities: [viewerBarracks, attacker(0)] });
  t.snapshot('b2', { tick: 2, entities: [viewerBarracks, attacker(-1, STATE_IDLE)] });
  update('b', 'b1');
  update('b', 'b2');
  make('c', 40, 40, 0);
  t.snapshot('bad', { entities: [viewerBarracks, attacker(2)] });
  update('c', 'bad');

  t.section('cases memory');
  make('a', 40, 40, 0);
  const enemy = (hp, constructionLeft) => structureAt(7, 1, BARRACKS, 14, 10, { hp, constructionLeft });
  t.snapshot('m1', { tick: 1, entities: [unitAt(0, 0, 10, 11), enemy(400, 200)] });
  t.snapshot('m2', { tick: 2, entities: [unitAt(0, 0, 10, 11), enemy(500, 199)] });
  t.snapshot('m3', { tick: 3, entities: [unitAt(0, 0, 10, 30), enemy(600, 198)] });
  t.snapshot('m4', { tick: 4, entities: [unitAt(0, 0, 10, 30), enemy(900, 0)] });
  t.snapshot('m5', { tick: 5, entities: [unitAt(0, 0, 10, 11), enemy(950, 0)] });
  for (const name of ['m1', 'm2', 'm3', 'm4', 'm5']) update('a', name);
  make('b', 40, 40, 0);
  t.snapshot('d1', { tick: 1, entities: [unitAt(0, 0, 10, 11), structureAt(7, 1, BARRACKS, 14, 10)] });
  t.snapshot('d2', { tick: 2, entities: [unitAt(0, 0, 10, 30)] });
  t.snapshot('d3', { tick: 3, entities: [unitAt(0, 0, 10, 11)] });
  for (const name of ['d1', 'd2', 'd3', 'd2']) update('b', name);
  make('c', 40, 40, 0);
  t.snapshot('r1', { tick: 1, entities: [unitAt(0, 0, 10, 11), structureAt(3, 1, BARRACKS, 14, 10), structureAt(9, 1, BARRACKS, 12, 14)] });
  t.snapshot('r2', {
    tick: 2,
    entities: [unitAt(0, 0, 10, 30), structureAt(1, 0, BARRACKS, 30, 30), structureAt(3, 1, BARRACKS, 14, 10), unitAt(5, 0, 30, 20), { ...structureAt(9, 1, BARRACKS, 33, 21), serial: 2 }],
  });
  update('c', 'r1');
  update('c', 'r2');
  make('own', 40, 40, 0);
  t.snapshot('own', { entities: [structureAt(4, 0, HQ, 30, 30, { constructionLeft: 9, hp: 300 })] });
  update('own', 'own');

  t.section('cases spectator and errors');
  make('a', 40, 40, null);
  t.snapshot('all', { entities: [unitAt(0, 1, 39, 39), structureAt(1, 1, HQ, 30, 2), structureAt(2, 0, BARRACKS, 2, 30)] });
  update('a', 'all');
  visible('a', 39.9, 0);
  visible('a', 40, 0);
  make('many', 40, 40, 0);
  t.snapshot('many', { tick: 1, entities: Array.from({ length: 300 }, (_, i) => unitAt(i, 0, i % 40, Math.floor(i / 40))) });
  t.snapshot('few', { tick: 2, entities: Array.from({ length: 3 }, (_, i) => unitAt(i, 0, i % 40, 0)) });
  update('many', 'many');
  update('many', 'few');
  make('zero', 0, 4, 0);
  make('negative', 40, 40, -1);
  make('e', 40, 40, 0);
  t.snapshot('unknownType', { entities: [{ ...unitAt(0, 0, 1, 1), typeIndex: 99 }] });
  t.snapshot('outside', { entities: [unitAt(0, 0, 1, 1), { ...unitAt(1, 1, 1, 1), x: -5 }] });
  update('e', 'unknownType');
  update('e', 'outside');
  make('seven', 40, 40, 7);
  t.snapshot('two', { entities: [unitAt(0, 0, 1, 1)] });
  update('seven', 'two');
  make('third', 40, 40, 2);
  t.snapshot('three', { entities: [unitAt(0, 2, 1, 1)], credits: [0, 0, 0] });
  update('third', 'two');
  update('third', 'three');
  t.snapshot('offCentre', { entities: [unitAt(0, 0, 10, 10), { ...structureAt(1, 1, BARRACKS, 12, 10), x: tileCentre(13) + 100 }] });
  make('f', 40, 40, 0);
  update('f', 'offCentre');
}

// ---------------------------------------------------------------- hud model

const CAP = MATCH_START.maxUnitsPerPlayer;

function powerText(v) {
  return `shown=${bool(v.shown)} ${v.supply}/${v.demand} ${v.level} grace=${v.graceSeconds} speed=${v.speed} off=${v.switchedOff.length === 0 ? '-' : v.switchedOff.join('/')} minimap=${bool(v.minimap)}`;
}

function rankText(r) {
  return `${r.rank}/${r.topRank} merit=${r.merit} next=${r.nextMerit === null ? '-' : r.nextMerit} points=${r.points}`;
}

function powerButtonText(b) {
  return `${b.id}:${b.hotkey}:${b.rank}:${b.state}:${b.seconds}/${b.cooldownSeconds}:${b.aim}:${R(b.radius)}`;
}

function markerText(m) {
  return `${m.owner}/${m.power}/${m.kind}/${R(m.x)},${R(m.z)}/${R(m.radius)}/${m.seconds}/${m.age}/${m.length}`;
}

function hudSample(t, view, snapshot, players, alphas) {
  const T = snapshot.tick;
  t.line(`h ${T} clock ${formatClock(T)}`);
  for (const player of players) {
    const p = `h ${T} p${player}`;
    t.line(`${p} stats ${statsText(playerStats(snapshot, player, MATCH_UNIT_TYPES, CAP))}`);
    t.line(`${p} cap ${unitsTowardCap(snapshot, player, MATCH_UNIT_TYPES)}`);
    t.line(`${p} power ${powerText(powerView(snapshot, player))}`);
    t.line(`${p} rank ${rankText(rankPanel(snapshot, player))}`);
    t.line(`${p} powers ${powerButtons(snapshot, player).map(powerButtonText).join(' ') || '-'}`);
    t.line(`${p} build ${buttonsText(buildButtons(snapshot, player, MATCH_UNIT_TYPES))}`);
    const units = [];
    let firstUnit = -1;
    for (let row = 0; row < snapshot.count; row++) {
      if (snapshot.owner[row] !== player) continue;
      if (MATCH_UNIT_TYPES[snapshot.typeIndex[row]].structure === undefined) {
        units.push(row);
        if (firstUnit < 0) firstUnit = row;
        continue;
      }
      t.line(`${p} train ${row} ${buttonsText(trainButtons(snapshot, player, MATCH_UNIT_TYPES, CAP, row))}`);
      t.line(`${p} queue ${row} ${queueText(queueOf(snapshot, row, MATCH_UNIT_TYPES))}`);
      t.line(`${p} single ${row} ${summaryText(summarize(snapshot, [row], MATCH_UNIT_TYPES))}`);
    }
    t.line(`${p} units ${summaryText(summarize(snapshot, units, MATCH_UNIT_TYPES))}`);
    if (firstUnit >= 0) t.line(`${p} single ${firstUnit} ${summaryText(summarize(snapshot, [firstUnit], MATCH_UNIT_TYPES))}`);
  }
  t.line(`h ${T} markers ${powerMarkers(snapshot).map(markerText).join(' ') || '-'}`);
  // Rings: every entity of the first player, and a ref that is gone (its serial + 1).
  const selection = [];
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] === players[0]) selection.push({ id: snapshot.id[row], serial: snapshot.serial[row] });
  }
  if (snapshot.count > 0) selection.push({ id: snapshot.id[0], serial: snapshot.serial[0] + 1 });
  for (const alpha of alphas) t.line(`h ${T} rings ${String(alpha)} ${ringsText(selectionRings(view, selection, MATCH_UNIT_TYPES, alpha))}`);
}

function sessionHud(t, name, stored, players, every) {
  t.section(`${name} hud`);
  const view = createMatchView(1);
  const lastTick = stored[stored.length - 1].tick;
  for (const snapshot of stored) {
    view.push(snapshot, snapshot.tick * 33);
    if (snapshot.tick % every === 0 || snapshot.tick === lastTick) hudSample(t, view, snapshot, players, [0, 0.5, 1]);
  }
}

/** The match types, or a variant in which the tank also needs a barracks (test/play-hud-model.test.ts). */
function typesOf(name) {
  if (name === 'match') return MATCH_UNIT_TYPES;
  return MATCH_UNIT_TYPES.map((unitType, i) => (i === TANK ? { ...unitType, build: { ...unitType.build, requires: [BARRACKS] } } : unitType));
}

function hudCases(t) {
  const hudStructure = (id, owner, typeIndex, tileX, extra = {}) => structureAt(id, owner, typeIndex, tileX, 4, extra);
  const hudUnit = (id, owner, typeIndex, extra = {}) => ({ id, typeIndex, owner, x: fixed(10 + id), y: fixed(20), ...extra });
  const build = (snapshot, player, types = 'match') =>
    t.run(`build ${snapshot} ${player} types=${types}`, () => buttonsText(buildButtons(t.snapshots.get(snapshot), player, typesOf(types))));
  const train = (snapshot, player, cap, row, types = 'match') =>
    t.run(`train ${snapshot} ${player} cap=${cap} row=${row} types=${types}`, () => buttonsText(trainButtons(t.snapshots.get(snapshot), player, typesOf(types), cap, row)));

  t.section('cases labels and clock');
  for (let typeIndex = 0; typeIndex < MATCH_UNIT_TYPES.length; typeIndex++) t.run(`label ${typeIndex}`, () => labelOf(MATCH_UNIT_TYPES[typeIndex]));
  for (const tick of [0, 29, 30, 59, 1799, 1800, 30 * 125 + 29, 35999, 36000, 215999, 216000, -1]) t.run(`clock ${tick}`, () => formatClock(tick));

  t.section('cases build buttons');
  t.snapshot('rich', { credits: [10_000, 0] });
  build('rich', 0);
  t.snapshot('poor', { credits: [100, 0] });
  build('poor', 0);
  t.snapshot('withHq', { credits: [600, 0], entities: [hudStructure(0, 0, HQ, 2)] });
  build('withHq', 0);
  t.snapshot('mixed', { credits: [5000, 5000], entities: [hudStructure(0, 0, HQ, 2, { constructionLeft: 10 }), hudStructure(1, 1, HQ, 10), hudStructure(2, 1, BARRACKS, 20)] });
  build('mixed', 0);
  build('mixed', 1);
  build('mixed', 2);
  build('mixed', -1);

  t.section('cases shown build buttons');
  for (let typeIndex = 0; typeIndex < MATCH_UNIT_TYPES.length; typeIndex++) {
    t.run(`headquarters ${typeIndex}`, () => bool(isHeadquarters(MATCH_UNIT_TYPES[typeIndex], MATCH_UNIT_TYPES)));
  }
  t.snapshot('shown', { credits: [10_000, 0], entities: [hudStructure(0, 0, HQ, 2), hudStructure(1, 0, BARRACKS, 10), hudUnit(2, 0, RIFLE)] });
  for (const [kind, row] of [['none', -1], ['structure', 0], ['structure', 1], ['structure', -1], ['structure', 3], ['units', -1]]) {
    t.run(`shown shown 0 ${kind} ${row}`, () => buttonsText(shownBuildButtons(t.snapshots.get('shown'), 0, MATCH_UNIT_TYPES, kind, row)));
  }

  t.section('cases train buttons');
  t.snapshot('base', {
    credits: [5000, 5000],
    entities: [hudStructure(0, 0, BARRACKS, 2), hudStructure(1, 0, BARRACKS, 8, { constructionLeft: 5 }), hudStructure(2, 1, BARRACKS, 14), hudUnit(3, 0, RIFLE), hudStructure(4, 0, HQ, 20)],
  });
  for (let row = 0; row <= 5; row++) train('base', 0, CAP, row);
  const full = [RIFLE, RIFLE, RIFLE, RIFLE, RIFLE];
  const variants = [[150, [], CAP], [50, full, 5], [5000, full, 5], [5000, [RIFLE, RIFLE], 2], [5000, [RIFLE, RIFLE], 3]];
  variants.forEach(([credits, queue, cap], k) => {
    t.snapshot(`q${k}`, { credits: [credits, 0], entities: [hudStructure(0, 0, BARRACKS, 2, { queue })] });
    train(`q${k}`, 0, cap, 0);
  });
  t.snapshot('factory', { credits: [10, 0], entities: [hudStructure(0, 0, FACTORY, 2)] });
  train('factory', 0, CAP, 0, 'tank-needs-barracks');
  train('factory', 0, CAP, 0);
  t.snapshot('capCount', {
    credits: [5000, 5000],
    entities: [
      hudStructure(0, 0, BARRACKS, 2, { queue: [RIFLE] }),
      hudStructure(1, 0, HQ, 8, { queue: [HARVESTER, HARVESTER] }),
      hudUnit(2, 0, HARVESTER),
      hudUnit(3, 0, TANK),
      hudUnit(4, 1, RIFLE),
      hudStructure(5, 1, BARRACKS, 20, { queue: [RIFLE, RIFLE, RIFLE] }),
    ],
  });
  train('capCount', 0, 5, 0);
  train('capCount', 0, 6, 0);
  t.run('cap capCount 0', () => String(unitsTowardCap(t.snapshots.get('capCount'), 0, MATCH_UNIT_TYPES)));
  t.run('cap capCount 1', () => String(unitsTowardCap(t.snapshots.get('capCount'), 1, MATCH_UNIT_TYPES)));

  t.section('cases queue summary stats');
  t.snapshot('queues', {
    entities: [
      hudStructure(0, 0, BARRACKS, 2, { queue: [ROCKET, RIFLE], queueTicksLeft: 63 }),
      hudStructure(1, 0, BARRACKS, 8, { queue: [RIFLE], queueTicksLeft: 0 }),
      hudStructure(2, 0, BARRACKS, 14),
      hudStructure(3, 0, HQ, 20, { queue: [HARVESTER, HARVESTER, HARVESTER, HARVESTER, HARVESTER], queueTicksLeft: 299 }),
    ],
  });
  for (let row = 0; row <= 4; row++) t.run(`queue queues ${row}`, () => queueText(queueOf(t.snapshots.get('queues'), row, MATCH_UNIT_TYPES)));
  t.snapshot('selection', {
    entities: [
      hudStructure(0, 0, BARRACKS, 2, { hp: 500, constructionLeft: 90 }),
      hudUnit(1, 0, TANK, { hp: 700 }),
      hudUnit(2, 0, RIFLE, { hp: 80 }),
      hudUnit(3, 0, RIFLE, { hp: 60 }),
      hudUnit(4, 0, RIFLE, { hp: 50 }),
      hudUnit(5, 0, HARVESTER, { hp: 300, cargo: 120 }),
      hudStructure(6, 0, HQ, 20, { hp: 3000 }),
      hudUnit(7, 0, SCOUT, { hp: 1 }),
      hudUnit(8, 0, SCOUT, { hp: 2 }),
      hudUnit(9, 1, ROCKET, { hp: 3 }),
    ],
  });
  const summary = (rows) => t.run(`summary selection ${list(rows)}`, () => summaryText(summarize(t.snapshots.get('selection'), rows, MATCH_UNIT_TYPES)));
  for (const rows of [[2, 3, 4], [4, 1, 2, 3, 5], [1], [5], [0], [6], [], [7, 8], [9], [7], [2, 2], [3, 10]]) summary(rows);
  t.snapshot('stats', {
    credits: [1234, 99],
    defeated: [0, 1],
    entities: [hudStructure(0, 0, HQ, 2, { queue: [HARVESTER] }), hudStructure(1, 0, BARRACKS, 8, { constructionLeft: 3 }), hudUnit(2, 0, RIFLE), hudUnit(3, 1, RIFLE)],
  });
  for (const player of [0, 1, 2]) t.run(`stats stats ${player} cap=${CAP}`, () => statsText(playerStats(t.snapshots.get('stats'), player, MATCH_UNIT_TYPES, CAP)));

  t.section('cases rings');
  t.snapshot('r1', { tick: 1, entities: [hudUnit(0, 0, TANK, { x: fixed(4), y: fixed(6) })] });
  t.snapshot('r2', { tick: 2, entities: [hudUnit(0, 0, TANK, { x: fixed(6), y: fixed(8) }), hudStructure(1, 0, BARRACKS, 10), hudUnit(3, 0, RIFLE, { x: fixed(7.3), y: fixed(1.9) })] });
  const view = createMatchView(1);
  t.run('rings-empty 0:1 alpha=0.5', () => ringsText(selectionRings(view, [{ id: 0, serial: 1 }], MATCH_UNIT_TYPES, 0.5)));
  t.run('push r1 0', () => {
    view.push(t.snapshots.get('r1'), 0);
    return 'ok';
  });
  t.run('push r2 33', () => {
    view.push(t.snapshots.get('r2'), 33);
    return 'ok';
  });
  const selection = [{ id: 0, serial: 1 }, { id: 1, serial: 1 }, { id: 2, serial: 1 }, { id: 3, serial: 1 }, { id: 0, serial: 2 }];
  for (const alpha of [0, 0.25, 0.5, 0.7, 1]) t.run(`rings ${refsText(selection)} alpha=${String(alpha)}`, () => ringsText(selectionRings(view, selection, MATCH_UNIT_TYPES, alpha)));
}

// ---------------------------------------------------------------- view

function viewCases(t) {
  const views = new Map();
  const unit = (id, x, y, serial = 1) => ({ id, serial, typeIndex: RIFLE, owner: 0, x: fixed(x), y: fixed(y) });
  const make = (name, speed) =>
    t.run(`view ${name} speed=${speedText(speed)}`, () => {
      views.set(name, createMatchView(speed));
      return 'ok';
    });
  const push = (name, snapshot, nowMs) =>
    t.run(`push ${name} ${snapshot} ${String(nowMs)}`, () => {
      views.get(name).push(t.snapshots.get(snapshot), nowMs);
      return 'ok';
    });
  const alpha = (name, nowMs) => t.run(`alpha ${name} ${String(nowMs)}`, () => R(views.get(name).alpha(nowMs)));
  const speed = (name, value) =>
    t.run(`speed ${name} ${speedText(value)}`, () => {
      views.get(name).speed = value;
      return 'ok';
    });
  const state = (name) =>
    t.run(`state ${name}`, () => {
      const view = views.get(name);
      return `latest=${view.latest === null ? 'null' : view.latest.tick} previous=${view.previous === null ? 'null' : view.previous.tick} speed=${speedText(view.speed)}`;
    });
  const rowOf = (name, ref) => t.run(`rowOf ${name} ${refText(ref)}`, () => String(views.get(name).rowOf(ref)));
  const previousRow = (name, row) => t.run(`previousRow ${name} ${row}`, () => String(views.get(name).previousRow(row)));
  const position = (name, row, a) =>
    t.run(`position ${name} ${row} ${String(a)}`, () => {
      const out = { x: -1, z: -1 };
      const result = views.get(name).positionOf(row, a, out);
      return `${R(result.x)} ${R(result.z)} same=${bool(result === out)}`;
    });

  t.section('cases push and alpha');
  make('a', 1);
  state('a');
  alpha('a', 0);
  t.snapshot('t10', { tick: 10 });
  t.snapshot('t12', { tick: 12 });
  t.snapshot('t11', { tick: 11 });
  t.snapshot('t14', { tick: 14 });
  t.snapshot('t16', { tick: 16 });
  push('a', 't10', 0);
  alpha('a', 0);
  push('a', 't12', 1000);
  state('a');
  push('a', 't12', 60);
  push('a', 't11', 60);
  state('a');
  for (const now of [900, 1000, 1000 + 100 / 3, 1010.5, 1066.6, 1100]) alpha('a', now);
  speed('a', 2);
  push('a', 't14', 2000);
  alpha('a', 2000 + 50 / 3);
  speed('a', 4);
  push('a', 't16', 3000);
  alpha('a', 3000 + 25 / 3);
  speed('a', 4);
  alpha('a', 3000 + 25 / 3);
  speed('a', 8);
  alpha('a', 3001);
  speed('a', 3);
  speed('a', 0);
  state('a');
  make('bad', 3);
  make('m', 'max');
  t.snapshot('m1', { tick: 1 });
  t.snapshot('m40', { tick: 40 });
  push('m', 'm1', 0);
  push('m', 'm40', 10);
  alpha('m', 10);

  t.section('cases speed change');
  make('a', 'max');
  t.snapshot('s100', { tick: 100, entities: [unit(1, 1, 1)] });
  t.snapshot('s500', { tick: 500, entities: [unit(1, 41, 1)] });
  t.snapshot('s501', { tick: 501, entities: [unit(1, 41.5, 1)] });
  push('a', 's100', 1000);
  push('a', 's500', 1012);
  speed('a', 1);
  alpha('a', 1028);
  position('a', 0, 1);
  push('a', 's501', 1040);
  alpha('a', 1040);
  alpha('a', 1041);
  speed('a', 2);
  alpha('a', 1041);

  t.section('cases rows');
  make('a', 1);
  rowOf('a', { id: 3, serial: 1 });
  position('a', 0, 0.5);
  t.snapshot('three', { entities: [unit(2, 1, 1), unit(3, 2, 2, 4), unit(9, 3, 3)] });
  push('a', 'three', 0);
  for (const ref of [{ id: 2, serial: 1 }, { id: 3, serial: 4 }, { id: 9, serial: 1 }, { id: 3, serial: 3 }, { id: 4, serial: 1 }, { id: 0, serial: 1 }, { id: 10, serial: 1 }]) rowOf('a', ref);
  make('b', 1);
  t.snapshot('p1', { tick: 1, entities: [unit(1, 1, 1), unit(2, 2, 2), unit(5, 5, 5)] });
  t.snapshot('p2', { tick: 2, entities: [unit(2, 2, 2), unit(4, 4, 4), unit(5, 5, 5, 2)] });
  push('b', 'p1', 0);
  previousRow('b', 0);
  push('b', 'p2', 33);
  for (const row of [0, 1, 2, 3, -1]) previousRow('b', row);
  make('c', 1);
  t.snapshot('q1', { tick: 1, entities: [unit(1, 2, 4), unit(2, 0, 0)] });
  t.snapshot('q2', { tick: 2, entities: [unit(1, 4, 8), unit(2, 6, 6, 2), unit(3, 7, 9)] });
  push('c', 'q1', 0);
  push('c', 'q2', 33);
  for (const [row, a] of [[0, 0.25], [0, 1], [0, 0], [0, 0.123456789], [1, 0.5], [2, 0], [3, 0.5]]) position('c', row, a);
}

function sessionView(t, name, stored, every) {
  t.section(`${name} view`);
  const view = createMatchView(1);
  const lastTick = stored[stored.length - 1].tick;
  for (const snapshot of stored) {
    const T = snapshot.tick;
    const now = T * 33 + ((T / STORE_EVERY) % 5);
    view.push(snapshot, now);
    if (T === 1500) view.speed = 2;
    if (T === 2100) view.speed = 1;
    if (T % every !== 0 && T !== lastTick) continue;
    const alphas = [0, 7.25, 23, 500].map((dt) => view.alpha(now + dt));
    t.line(`p ${T} now=${now} speed=${speedText(view.speed)} alpha ${list(alphas, R)}`);
    const previous = [];
    const xs = [];
    const zs = [];
    const out = { x: 0, z: 0 };
    for (let row = 0; row < snapshot.count; row++) {
      previous.push(view.previousRow(row));
      view.positionOf(row, 0.3, out);
      xs.push(out.x);
      zs.push(out.z);
    }
    t.line(`p ${T} previousRow ${list(previous)}`);
    t.line(`p ${T} x ${list(xs, R)}`);
    t.line(`p ${T} z ${list(zs, R)}`);
    t.line(`p ${T} rowOf ${list(Array.from({ length: snapshot.count }, (_, row) => view.rowOf({ id: snapshot.id[row], serial: snapshot.serial[row] })))}`);
  }
}

// ---------------------------------------------------------------- hit test

/** Fake screen mappers, written the same way in the C# test. */
function mapperOf(name, size) {
  if (name === 'topdown' || name === 'topdown-hidden20') {
    const hidden = name === 'topdown-hidden20';
    return {
      groundAt(clientX, clientY) {
        const x = clientX / 10;
        const z = clientY / 10;
        return x >= 0 && z >= 0 && x <= size.width && z <= size.height ? { x, z } : null;
      },
      project(x, y, z) {
        return hidden && x > 20 ? null : { x: x * 10, y: z * 10 };
      },
      heightAt: () => 2,
    };
  }
  if (name === 'tilted') {
    return {
      groundAt(clientX, clientY) {
        const z = (clientY + 12) / 9;
        const x = (clientX + z * 2) / 12;
        return x >= 0 && z >= 0 && x <= size.width && z <= size.height ? { x, z } : null;
      },
      project(x, y, z) {
        return y > 6 ? null : { x: x * 12 - z * 2, y: z * 9 - y * 6 };
      },
      heightAt: (x, z) => 1 + x * 0.05 + z * 0.02,
    };
  }
  throw new Error(`unknown mapper ${name}`);
}

function hitCases(t) {
  const testers = new Map();
  const views = new Map();
  const sights = new Map();
  const unit = (id, owner, x, z, typeIndex = RIFLE) => ({ id, typeIndex, owner, x: fixed(x), y: fixed(z) });
  const headquarters = (id, owner, tileX, tileY) => ({ id, typeIndex: HQ, owner, x: footprintCentre(tileX, 4), y: footprintCentre(tileY, 4) });
  const setup = (name, mapper, viewer, snapshots) =>
    t.run(`hits ${name} mapper=${mapper} viewer=${viewer === null ? 'null' : viewer} snapshots=${list(snapshots)}`, () => {
      const size = { width: 40, height: 40 };
      const view = createMatchView(1);
      const sight = createSight(size, MATCH_UNIT_TYPES, viewer);
      snapshots.forEach((snapshot, i) => {
        view.push(t.snapshots.get(snapshot), i * 33);
        sight.update(t.snapshots.get(snapshot));
      });
      views.set(name, view);
      sights.set(name, sight);
      testers.set(name, createHitTester({ view, sight, mapper: mapperOf(mapper, size), unitTypes: MATCH_UNIT_TYPES, viewer }));
      return 'ok';
    });
  const hit = (name, x, y) => t.run(`hitAt ${name} ${String(x)} ${String(y)}`, () => hitText(testers.get(name).hitAt(x, y)));
  const box = (name, l, top, r, b) => t.run(`box ${name} ${String(l)} ${String(top)} ${String(r)} ${String(b)}`, () => list(testers.get(name).unitsInBox(l, top, r, b)));

  t.section('cases hit');
  t.snapshot('three', { entities: [unit(0, 0, 10, 10), unit(1, 0, 10.5, 10), unit(2, 0, 11.2, 10)] });
  setup('a', 'topdown', 0, ['three']);
  for (const [x, y] of [[108, 100], [101, 100], [116, 100], [100, 116], [100, 116.0001], [126, 100], [127.2, 100], [100, 117], [-50, 100], [400, 400], [400.0001, 5]]) hit('a', x, y);
  t.snapshot('hidden', { entities: [unit(0, 0, 10, 10), unit(1, 1, 30, 30), unit(2, 0, 25, 10)] });
  setup('b', 'topdown-hidden20', 0, ['hidden']);
  hit('b', 300, 300);
  hit('b', 250, 100);
  hit('b', 100, 100);
  t.snapshot('first', { tick: 1, entities: [unit(0, 0, 10, 10)] });
  t.snapshot('second', { tick: 2, entities: [unit(0, 0, 20, 10)] });
  setup('c', 'topdown', 0, ['first', 'second']);
  hit('c', 200, 100);
  hit('c', 150, 100);
  t.snapshot('hq', { entities: [unit(0, 0, 10, 10), headquarters(1, 1, 12, 8)] });
  setup('d', 'topdown', 0, ['hq']);
  for (const [x, y] of [[155, 119], [160, 100], [120, 80], [119.99, 80], [159.99, 119.99], [120, 120]]) hit('d', x, y);
  t.snapshot('under', { entities: [headquarters(0, 0, 10, 10), unit(1, 0, 12, 12)] });
  setup('e', 'topdown', 0, ['under']);
  hit('e', 121, 121);
  hit('e', 105, 105);
  t.snapshot('seen', { tick: 1, entities: [unit(0, 0, 10, 10), headquarters(1, 1, 12, 8)] });
  t.snapshot('away', { tick: 2, entities: [unit(0, 0, 10, 35), headquarters(1, 1, 12, 8)] });
  setup('f', 'topdown', 0, ['seen', 'away']);
  hit('f', 130, 100);
  setup('g', 'topdown', 0, []);
  hit('g', 100, 100);
  hit('g', -1, 100);
  box('g', 0, 0, 400, 400);

  t.section('cases box');
  t.snapshot('box', {
    entities: [headquarters(0, 0, 10, 10), unit(1, 0, 11, 11), unit(2, 1, 12, 12), unit(3, 0, 13, 13, TANK), unit(4, 0, 30, 30), unit(5, 0, 15, 15)],
  });
  setup('a', 'topdown', 0, ['box']);
  box('a', 100, 100, 150, 150);
  box('a', 150, 150, 100, 100);
  box('a', 100, 100, 129, 140);
  box('a', 110, 110, 110, 110);
  box('a', -1000, -1000, 1000, 1000);
  setup('b', 'tilted', 0, ['box']);
  box('b', -1000, -1000, 1000, 1000);
  box('b', 100, 50, 200, 120);
  for (const [x, y] of [[110, 87], [130, 105], [154, 125], [131, 106], [0, 0], [600, 300]]) hit('b', x, y);
  t.snapshot('one', { entities: [unit(0, 0, 10, 10)] });
  setup('c', 'topdown', null, ['one']);
  box('c', 0, 0, 400, 400);
  hit('c', 100, 100);
  t.snapshot('late1', { tick: 1, entities: [unit(0, 0, 10, 10)] });
  t.snapshot('late2', { tick: 2, entities: [unit(0, 0, 10, 10), unit(1, 0, 12, 12)] });
  setup('d', 'topdown', 0, ['late1']);
  t.run('pushView d late2 50', () => {
    views.get('d').push(t.snapshots.get('late2'), 50);
    return 'ok';
  });
  hit('d', 100, 100);
  box('d', 0, 0, 400, 400);
}

function sessionHits(t, name, stored, viewer, every) {
  t.section(`${name} hits viewer ${viewer}`);
  const view = createMatchView(1);
  const sight = createSight(MAP_SIZE, MATCH_UNIT_TYPES, viewer);
  const mappers = ['topdown', 'tilted'];
  const testers = mappers.map((mapper) => createHitTester({ view, sight, mapper: mapperOf(mapper, MAP_SIZE), unitTypes: MATCH_UNIT_TYPES, viewer }));
  const lastTick = stored[stored.length - 1].tick;
  for (const snapshot of stored) {
    view.push(snapshot, snapshot.tick * 33);
    sight.update(snapshot);
    if (snapshot.tick % every !== 0 && snapshot.tick !== lastTick) continue;
    mappers.forEach((mapperName, m) => {
      const mapper = mapperOf(mapperName, MAP_SIZE);
      const hits = [];
      for (let row = 0; row < snapshot.count; row++) {
        // The pixel of the entity's centre, 0.6 above the ground, moved by (3, -4).
        const x = toWorld(snapshot.x[row]);
        const z = toWorld(snapshot.y[row]);
        const pixel = mapper.project(x, mapper.heightAt(x, z) + 0.6, z) ?? { x: x * 10, y: z * 10 };
        hits.push(hitText(testers[m].hitAt(pixel.x + 3, pixel.y - 4)));
      }
      t.line(`k ${snapshot.tick} ${mapperName} hits ${hits.length === 0 ? '-' : hits.join(';')}`);
      for (const [l, top, r, b] of [[-300, -300, 1600, 1600], [1600, 1600, -300, -300], [100, 50, 400, 600], [0, 0, 260, 300]]) {
        t.line(`k ${snapshot.tick} ${mapperName} box ${l} ${top} ${r} ${b} ${list(testers[m].unitsInBox(l, top, r, b))}`);
      }
    });
  }
}

// ---------------------------------------------------------------- controller

function controllerCases(t) {
  const OWN_HQ = 0;
  const OWN_BARRACKS = 1;
  const RIFLE_A = 2;
  const RIFLE_B = 3;
  const OWN_TANK = 4;
  const ENEMY_RIFLE = 5;
  const ENEMY_HQ = 6;
  const BARRACKS_BUILDING = 7;
  const unit = (id, owner, typeIndex, x, z, extra = {}) => ({ id, typeIndex, owner, x: fixed(x), y: fixed(z), ...extra });
  const baseEntities = () => [
    structureAt(0, 0, HQ, 4, 4),
    structureAt(1, 0, BARRACKS, 10, 4),
    unit(2, 0, RIFLE, 5.5, 12.5),
    unit(3, 0, RIFLE, 7.5, 12.5),
    unit(4, 0, TANK, 9.5, 12.5),
    unit(5, 1, RIFLE, 20.5, 20.5),
    structureAt(6, 1, HQ, 40, 40),
    structureAt(7, 0, BARRACKS, 16, 4, { constructionLeft: 100 }),
  ];
  const entity = (row) => ({ kind: 'entity', row });
  const ground = (x, z) => ({ kind: 'ground', x, z });
  const NONE = { kind: 'none' };
  const hitInput = (hit) => (hit.kind === 'entity' ? `entity:${hit.row}` : hit.kind === 'ground' ? `ground:${String(hit.x)}:${String(hit.z)}` : 'none');
  const modeText = (mode) => {
    if (mode.kind !== 'place') return mode.kind;
    return `place:${mode.typeIndex}:${mode.footprint}:${mode.tile === null ? 'null' : `${mode.tile.x},${mode.tile.y}`}:${mode.refusal ?? 'null'}`;
  };
  const intentRecord = (intent) => {
    switch (intent.type) {
      case 'move':
      case 'attackMove':
        return `send ${intent.type} ${refsText(intent.units)} ${intent.x} ${intent.y}`;
      case 'stop':
        return `send stop ${refsText(intent.units)}`;
      case 'build':
        return `send build ${intent.typeIndex} ${intent.tileX} ${intent.tileY}`;
      case 'capture':
        return `send capture ${refsText(intent.units)} ${intent.point}`;
      case 'rally':
        return `send rally ${refText(intent.structure)} ${intent.x} ${intent.y}`;
      case 'attack':
        return `send attack ${refsText(intent.units)} ${refText(intent.target)}`;
      case 'hold':
        return `send hold ${refsText(intent.units)}`;
      case 'guard':
      case 'patrol':
      case 'attackGround':
        return `send ${intent.type} ${refsText(intent.units)} ${intent.x} ${intent.y}`;
      case 'waypoint':
        return `send waypoint ${refsText(intent.units)} ${intent.order} ${intent.x} ${intent.y} ${refText(intent.target)} ${intent.point}`;
      default:
        return `send train ${refText(intent.structure)} ${intent.typeIndex}`;
    }
  };

  // One harness per section: a controller of viewer 0 on a 64 x 64 map, a view of speed 1, a sight, recording deps.
  let h = null;
  const call = (input, action) => {
    h.records.length = 0;
    let status = 'ok';
    try {
      action();
    } catch (error) {
      if (!(error instanceof Error)) throw error;
      status = 'throws';
    }
    const c = h.controller;
    const records = h.records.length === 0 ? '-' : h.records.join('; ');
    t.line(`${input} => ${status} ${records} | sel=${refsText(c.selection)} kind=${c.selectionKind} mode=${modeText(c.mode)} rev=${c.revision}`);
  };
  const harness = (title, first = {}, maxUnitsPerPlayer = 80) => {
    t.section(title);
    const view = createMatchView(1);
    const map = { width: 64, height: 64 };
    const sight = createSight(map, MATCH_UNIT_TYPES, 0);
    const records = [];
    const controller = createController({
      viewer: 0,
      view,
      sight,
      unitTypes: MATCH_UNIT_TYPES,
      maxUnitsPerPlayer,
      map,
      send: (intent) => records.push(intentRecord(intent)),
      probe: (request, typeIndex, tileX, tileY) => records.push(`probe ${request} ${typeIndex} ${tileX} ${tileY}`),
      marker: (x, z, kind) => records.push(`marker ${R(x)} ${R(z)} ${kind}`),
      notify: (notice) => records.push(`notify ${notice}`),
    });
    h = { controller, view, sight, records, tick: 0 };
    t.line(`controller viewer=0 map=64x64 max=${maxUnitsPerPlayer}`);
    push(first);
  };
  const push = (change = {}, ticks = 1) => {
    h.tick += ticks;
    const name = `p${h.tick}`;
    const snapshot = t.snapshot(name, {
      tick: h.tick,
      entities: change.entities ?? baseEntities(),
      credits: change.credits ?? [5000, 5000],
      rejected: change.rejected ?? [0, 0],
      points: change.points,
    });
    call(`push ${name} ${h.tick * 33}`, () => {
      h.view.push(snapshot, h.tick * 33);
      h.sight.update(snapshot);
      h.controller.onSnapshot();
    });
  };
  const c = {
    leftClick: (hit, shift) => call(`leftClick ${hitInput(hit)} ${bool(shift)}`, () => h.controller.leftClick(hit, shift)),
    doubleClick: (hit, rows) => call(`doubleClick ${hitInput(hit)} ${list(rows)}`, () => h.controller.doubleClick(hit, rows)),
    boxSelect: (rows, shift) => call(`boxSelect ${list(rows)} ${bool(shift)}`, () => h.controller.boxSelect(rows, shift)),
    rightClick: (hit, shift = false, ctrl = false) =>
      call(`rightClick ${hitInput(hit)} ${bool(shift)} ${bool(ctrl)}`, () => h.controller.rightClick(hit, shift, ctrl)),
    pointerMove: (hit) => call(`pointerMove ${hitInput(hit)}`, () => h.controller.pointerMove(hit)),
    startAttackMove: () => call('startAttackMove', () => h.controller.startAttackMove()),
    stop: () => call('stop', () => h.controller.stop()),
    hold: () => call('hold', () => h.controller.hold()),
    startPatrol: () => call('startPatrol', () => h.controller.startPatrol()),
    startGuard: () => call('startGuard', () => h.controller.startGuard()),
    startForceFire: () => call('startForceFire', () => h.controller.startForceFire()),
    startPlacing: (typeIndex) => call(`startPlacing ${typeIndex}`, () => h.controller.startPlacing(typeIndex)),
    train: (typeIndex) => call(`train ${typeIndex}`, () => h.controller.train(typeIndex)),
    cancel: () => call('cancel', () => h.controller.cancel()),
    assignGroup: (group) => call(`assignGroup ${group}`, () => h.controller.assignGroup(group)),
    recallGroup: (group) => call(`recallGroup ${group}`, () => h.controller.recallGroup(group)),
    onProbe: (request, refusal) => call(`onProbe ${request} ${refusal ?? 'null'}`, () => h.controller.onProbe(request, refusal)),
    orderTo: (x, z) => call(`orderTo ${String(x)} ${String(z)}`, () => h.controller.orderTo(x, z)),
    capturePointAt: (hit) => call(`capturePointAt ${hitInput(hit)}`, () => h.records.push(`point ${h.controller.capturePointAt(hit)}`)),
  };
  const placing = () => {
    c.startPlacing(BARRACKS);
    c.pointerMove(ground(21.5, 21.5));
  };

  // After test/play-controller.test.ts, in its order.
  harness('selection click');
  c.leftClick(entity(RIFLE_A), false);
  c.leftClick(entity(RIFLE_B), false);
  c.leftClick(entity(RIFLE_B), false);
  c.leftClick(entity(RIFLE_A), true);
  c.leftClick(entity(OWN_TANK), true);
  c.leftClick(entity(RIFLE_A), true);
  c.leftClick(entity(OWN_TANK), true);
  c.leftClick(entity(RIFLE_A), false);
  c.leftClick(entity(OWN_BARRACKS), true);
  c.leftClick(entity(RIFLE_B), true);
  c.leftClick(entity(BARRACKS_BUILDING), false);
  for (const hit of [entity(ENEMY_RIFLE), entity(ENEMY_HQ), ground(30, 30), NONE]) {
    c.leftClick(entity(RIFLE_A), false);
    c.leftClick(hit, true);
    c.leftClick(hit, false);
    c.leftClick(hit, false);
  }
  c.leftClick(entity(8), false);
  c.leftClick(entity(-1), false);

  harness('selection box and double click', { entities: [...baseEntities(), unit(8, 0, RIFLE, 30, 30), unit(9, 1, RIFLE, 31, 31), unit(10, 0, RIFLE, 60, 60)] });
  c.boxSelect([OWN_HQ, RIFLE_A, ENEMY_RIFLE, OWN_TANK, RIFLE_A], false);
  c.boxSelect([RIFLE_B], false);
  c.boxSelect([ENEMY_RIFLE, OWN_BARRACKS], false);
  c.leftClick(entity(RIFLE_A), false);
  c.boxSelect([RIFLE_A, OWN_TANK], true);
  c.leftClick(entity(OWN_BARRACKS), false);
  c.boxSelect([ENEMY_RIFLE], true);
  c.boxSelect([RIFLE_B, ENEMY_RIFLE], true);
  c.boxSelect([], true);
  c.doubleClick(entity(RIFLE_A), [RIFLE_A, RIFLE_B, OWN_TANK, 8, 9]);
  for (const hit of [entity(ENEMY_RIFLE), entity(OWN_HQ), ground(1, 1), NONE]) c.doubleClick(hit, [OWN_TANK]);
  c.doubleClick(entity(RIFLE_B), []);
  c.doubleClick(entity(8), [RIFLE_A, OWN_TANK]);
  c.doubleClick(entity(10), [10, 8, 2, 2]);
  c.boxSelect([-1], false);
  c.doubleClick(entity(RIFLE_A), [99]);

  harness('groups');
  c.boxSelect([RIFLE_A, RIFLE_B], false);
  c.assignGroup(1);
  c.leftClick(entity(OWN_BARRACKS), false);
  c.assignGroup(9);
  c.leftClick(entity(OWN_TANK), false);
  c.recallGroup(1);
  c.recallGroup(9);
  push({ entities: baseEntities().filter((e) => e.id !== RIFLE_A) });
  c.recallGroup(1);
  c.leftClick(entity(1), false);
  c.assignGroup(2);
  c.recallGroup(3);
  for (const bad of [0, 10, -1]) {
    c.assignGroup(bad);
    c.recallGroup(bad);
  }

  harness('snapshots drop entities');
  c.boxSelect([RIFLE_A, RIFLE_B, OWN_TANK], false);
  push();
  push({ entities: baseEntities().filter((e) => e.id !== RIFLE_B).map((e) => (e.id === OWN_TANK ? { ...e, owner: 1 } : e)) });
  push({ entities: baseEntities().map((e) => (e.id === RIFLE_A ? { ...e, serial: 2 } : e)) });

  harness('orders');
  c.rightClick(ground(5, 5));
  c.stop();
  c.orderTo(5, 5);
  c.startAttackMove();
  c.leftClick(entity(OWN_BARRACKS), false);
  c.rightClick(ground(5, 5));
  c.rightClick(entity(ENEMY_RIFLE));
  c.rightClick(entity(RIFLE_A));
  c.rightClick(NONE);
  c.rightClick(ground(63.9999999, 0.0009765625));
  c.stop();
  c.orderTo(5, 5);
  c.startAttackMove();
  c.leftClick(entity(OWN_HQ), false);
  c.rightClick(ground(20.5, 7.25));
  c.leftClick(entity(BARRACKS_BUILDING), false);
  c.rightClick(ground(30, 30));
  c.boxSelect([RIFLE_A, RIFLE_B], false);
  c.rightClick(entity(ENEMY_RIFLE));
  c.rightClick(entity(OWN_TANK));
  c.rightClick(entity(ENEMY_HQ));
  c.rightClick(ground(12.25, 3.5));
  c.rightClick(NONE);
  c.leftClick(entity(OWN_TANK), false);
  c.orderTo(-3, 64.2);
  c.orderTo(1.00049, 2.9999);
  c.orderTo(63.9999999, 0.0009765625);
  c.orderTo(Number.NaN, 1);

  harness('queued and forced orders', { points: [0, 30, 30, -1, 0, 0, -1] });
  c.hold();
  c.startPatrol();
  c.boxSelect([RIFLE_A, RIFLE_B], false);
  c.rightClick(ground(12.25, 3.5), true);
  c.rightClick(entity(ENEMY_RIFLE), true);
  c.rightClick(entity(ENEMY_HQ), true, false);
  c.rightClick(ground(30.5, 30.5), true);
  c.rightClick(ground(30.5, 30.5), false);
  c.rightClick(ground(1, 2));
  c.rightClick(NONE, true);
  c.rightClick(entity(RIFLE_A), false, true);
  c.rightClick(entity(OWN_HQ), true, true);
  c.rightClick(ground(12.25, 3.5), false, true);
  c.rightClick(NONE, false, true);
  c.hold();
  c.startPatrol();
  c.leftClick(NONE, false);
  c.leftClick(ground(30, 30), false);
  c.startGuard();
  c.leftClick(entity(OWN_TANK), true);
  c.startForceFire();
  c.leftClick(entity(ENEMY_HQ), false);
  c.startForceFire();
  c.leftClick(ground(7, 7), false);
  c.startAttackMove();
  c.leftClick(ground(8, 8), true);
  c.leftClick(ground(9, 9), true);
  c.leftClick(ground(10, 10), false);
  c.startGuard();
  c.leftClick(entity(OWN_BARRACKS), false);
  c.startPatrol();
  c.rightClick(ground(1, 1));
  c.startForceFire();
  c.cancel();
  c.leftClick(entity(OWN_BARRACKS), false);
  c.rightClick(ground(5.5, 20.25), true, true);

  harness('attack-move mode');
  c.leftClick(entity(OWN_TANK), false);
  c.startAttackMove();
  c.startAttackMove();
  c.leftClick(NONE, false);
  c.leftClick(ground(30, 31), false);
  c.startAttackMove();
  c.leftClick(entity(RIFLE_A), false);
  c.startAttackMove();
  c.rightClick(entity(ENEMY_RIFLE));
  c.startAttackMove();
  c.cancel();
  c.startAttackMove();
  push({ entities: baseEntities().filter((e) => e.id !== OWN_TANK) });
  c.leftClick(ground(3, 3), false);
  c.boxSelect([RIFLE_A, OWN_TANK], false);
  c.stop();
  c.orderTo(8, 9);
  c.startAttackMove();
  c.orderTo(10, 11);
  c.startAttackMove();
  c.leftClick(entity(OWN_BARRACKS), false);

  harness('placing');
  c.leftClick(entity(OWN_TANK), false);
  c.startAttackMove();
  c.startPlacing(BARRACKS);
  c.cancel();
  c.startPlacing(RIFLE);
  c.startPlacing(99);
  c.startPlacing(-1);
  c.cancel();
  c.pointerMove(ground(10.2, 7.9));
  c.startPlacing(BARRACKS);
  c.cancel();
  c.pointerMove(NONE);
  c.startPlacing(BARRACKS);
  c.pointerMove(ground(21.5, 21.5));
  c.cancel();
  c.startPlacing(BARRACKS);
  c.cancel();
  c.startPlacing(BARRACKS);
  c.pointerMove(ground(21.5, 21.5));
  c.startAttackMove();
  c.cancel();
  c.startPlacing(FACTORY);
  c.cancel();
  c.startPlacing(BARRACKS);
  c.pointerMove(ground(10.2, 7.9));
  c.pointerMove(ground(10.4, 7.6));
  c.pointerMove(NONE);
  c.pointerMove(ground(0.3, 63.9));
  c.pointerMove(entity(ENEMY_RIFLE));
  c.pointerMove(ground(2.5, 2.5));
  c.pointerMove(ground(2.4999, 63.5));
  c.pointerMove(ground(63.99, 0));
  c.pointerMove(entity(99));

  harness('placing poor', { credits: [100, 5000] });
  c.startPlacing(BARRACKS);
  c.startPlacing(FACTORY);
  c.startPlacing(HQ);
  push({ credits: [600, 0] });
  c.startPlacing(BARRACKS);
  c.startPlacing(FACTORY);

  harness('probes');
  placing();
  c.onProbe(1, 'placement');
  c.pointerMove(ground(30.5, 30.5));
  c.onProbe(1, null);
  c.onProbe(2, null);
  c.onProbe(2, null);
  c.onProbe(2, 'credits');
  c.cancel();
  c.onProbe(2, 'credits');
  c.onProbe(2, 'nonsense');
  placing();
  c.onProbe(3, null);
  push({}, 6);
  c.onProbe(4, null);
  c.onProbe(4, 'credits');
  c.onProbe(4, 'requires');
  c.onProbe(4, 'defeated');
  c.onProbe(4, 'not-buildable');

  harness('build clicks');
  placing();
  c.onProbe(1, null);
  c.leftClick(ground(21.5, 21.5), true);
  c.onProbe(2, null);
  c.leftClick(ground(21.5, 21.5), false);
  c.leftClick(entity(OWN_TANK), false);
  c.startPlacing(BARRACKS);
  c.leftClick(ground(5, 5), false);
  placing();
  c.leftClick(ground(21.5, 21.5), false);
  c.onProbe(4, 'placement');
  c.leftClick(ground(21.5, 21.5), false);
  c.rightClick(ground(3, 3));
  placing();
  c.cancel();
  c.cancel();

  harness('probe refresh');
  placing();
  c.onProbe(1, null);
  push({}, 5);
  push({}, 1);
  push({}, 3);
  c.onProbe(1, 'credits');
  push({}, 6);
  c.cancel();
  push({}, 10);
  c.startPlacing(BARRACKS);
  push({}, 10);

  harness('train');
  c.leftClick(entity(OWN_BARRACKS), false);
  c.train(ROCKET);
  c.train(RIFLE);
  c.train(TANK);
  c.train(-1);
  c.train(8);
  c.leftClick(entity(RIFLE_A), false);
  c.train(RIFLE);
  c.leftClick(entity(BARRACKS_BUILDING), false);
  c.train(RIFLE);
  c.leftClick(entity(OWN_HQ), false);
  c.train(HARVESTER);
  push({ credits: [50, 0] });
  c.train(HARVESTER);
  c.leftClick(entity(OWN_BARRACKS), false);
  c.train(RIFLE);
  push({ entities: baseEntities().map((e) => (e.id === 1 ? { ...e, queue: [RIFLE, RIFLE, RIFLE, RIFLE, RIFLE] } : e)) });
  c.train(RIFLE);
  c.cancel();

  harness('train at the unit cap', {}, 4);
  c.leftClick(entity(OWN_BARRACKS), false);
  c.train(RIFLE);
  push({ entities: baseEntities().filter((e) => e.id !== RIFLE_A) });
  c.train(RIFLE);

  harness('rejected', { rejected: [2, 0] });
  push({ rejected: [2, 5] });
  push({ rejected: [3, 5] });
  push({ rejected: [3, 5] });
  push({ rejected: [1, 5] });
  push({ rejected: [9, 9] });

  // A long sequence of calls from the sampler, on snapshots that change between pushes.
  harness('sampled calls', { entities: [...baseEntities(), unit(8, 0, ROCKET, 30.25, 30.75), unit(9, 1, TANK, 31, 31), unit(10, 0, HARVESTER, 60, 60)] });
  const s = sampler(0x5eed0001);
  const refusals = [null, 'pending', ...['defeated', 'not-buildable', 'requires', 'credits', 'placement']];
  let lastRequest = 0;
  for (let k = 0; k < 250; k++) {
    const latest = h.view.latest;
    const count = latest.count;
    const randomHit = () => {
      const roll = s.below(10);
      if (roll < 5) return entity(s.below(count));
      if (roll < 9) return ground(s.real(-2, 66, 680), s.real(-2, 66, 680));
      return NONE;
    };
    const randomRows = () => Array.from({ length: s.below(5) }, () => s.below(count));
    const action = s.below(18);
    if (action === 0) c.leftClick(randomHit(), s.below(3) === 0);
    else if (action === 1) c.rightClick(randomHit());
    else if (action === 2) c.doubleClick(randomHit(), randomRows());
    else if (action === 3) c.boxSelect(randomRows(), s.below(2) === 0);
    else if (action === 4 || action === 5) c.pointerMove(randomHit());
    else if (action === 6) c.startAttackMove();
    else if (action === 7) c.stop();
    else if (action === 8) c.startPlacing(s.below(MATCH_UNIT_TYPES.length));
    else if (action === 9) c.train(s.below(MATCH_UNIT_TYPES.length));
    else if (action === 10) c.cancel();
    else if (action === 11) c.assignGroup(1 + s.below(9));
    else if (action === 12) c.recallGroup(1 + s.below(9));
    else if (action === 13) {
      for (const record of h.records) if (record.startsWith('probe ')) lastRequest = Number(record.split(' ')[1]);
      const refusal = s.pick(refusals);
      c.onProbe(Math.max(0, lastRequest - s.below(2)), refusal === 'pending' ? null : refusal);
    } else if (action === 14) c.orderTo(s.real(-1, 65, 660), s.real(-1, 65, 660));
    else if (action === 15) c.leftClick(entity(s.below(count)), false);
    else {
      // A new snapshot: some entities gone, one moved, credits and rejected changed.
      const all = [...baseEntities(), unit(8, 0, ROCKET, 30.25, 30.75), unit(9, 1, TANK, 31, 31), unit(10, 0, HARVESTER, 60, 60)];
      const kept = all.filter((e) => e.id === OWN_HQ || s.below(6) !== 0).map((e) => (e.id === 8 ? { ...e, x: fixed(s.real(0, 64, 64)) } : e));
      push({ entities: kept, credits: [s.pick([50, 600, 1300, 5000]), 5000], rejected: [s.below(3), 0] }, 1 + s.below(7));
    }
    for (const record of h.records) if (record.startsWith('probe ')) lastRequest = Number(record.split(' ')[1]);
  }

  // Capture points (slice 5): a neutral pump at (12, 12) and a pump of the viewer at (30, 12).
  harness('capture', { points: [0, 12, 12, -1, 0, 0, -1, 0, 30, 12, 0, 0, 0, -1] });
  c.capturePointAt(ground(12.9, 12.6));
  c.boxSelect([RIFLE_A, OWN_TANK], false);
  c.capturePointAt(ground(12.9, 12.6));
  c.capturePointAt(ground(14, 12.5));
  c.capturePointAt(ground(30.5, 12.5));
  c.capturePointAt(entity(ENEMY_RIFLE));
  c.rightClick(ground(12.9, 12.6));
  c.startAttackMove();
  c.capturePointAt(ground(12.5, 12.5));
  c.cancel();
  c.boxSelect([OWN_TANK], false);
  c.capturePointAt(ground(12.5, 12.5));
  c.rightClick(ground(12.5, 12.5));
}

// ---------------------------------------------------------------- small modules

/** A map for the ground tests (test/helpers/snapshots.ts mapRender): every tile passable, all grass. */
function mapRender(width, height, heights, waterLevel = 0) {
  const blend = new Uint8Array(width * height * 4);
  for (let tile = 0; tile < width * height; tile++) {
    blend[tile * 4] = 255;
    blend[tile * 4 + 3] = 255;
  }
  return { width, height, heights: Uint8Array.from(heights), blend, passable: new Uint8Array(width * height).fill(1), waterLevel };
}

function randomMap(s, width, height, waterLevel) {
  const tiles = width * height;
  const heights = Uint8Array.from({ length: tiles }, () => s.below(256));
  const blend = new Uint8Array(tiles * 4);
  for (let tile = 0; tile < tiles; tile++) {
    blend[tile * 4] = s.below(256);
    blend[tile * 4 + 1] = s.below(3) === 0 ? 0 : s.below(256);
    blend[tile * 4 + 2] = s.below(256);
    blend[tile * 4 + 3] = 255;
    if (blend[tile * 4] + blend[tile * 4 + 1] + blend[tile * 4 + 2] === 0) blend[tile * 4] = 1;
  }
  const passable = Uint8Array.from({ length: tiles }, () => (s.below(5) === 0 ? 0 : 1));
  return { width, height, heights, blend, passable, waterLevel };
}

function convertText() {
  const t = new Text();
  const s = sampler(0x5eed0002);
  t.section('toWorld');
  for (const value of [0, 1, -1, 512, 1024, 1536, -1536, 1023, 131071, 131072, 123456789, -123456789, 2147483647, 1536.5, 0.1, -0.75]) t.run(`toWorld ${String(value)}`, () => R(toWorld(value)));
  t.section('toFixedPoint');
  const cases = [[1.5, 64], [2.0009, 64], [-3, 64], [64, 64], [1000, 64], [0.0001, 64], [3.14159, 64], [63.99999, 64], [0.99999999, 1], [1, 1], [Number.NaN, 64], [Infinity, 4], [-Infinity, 4], [1, 0], [1, -3], [127.99999999999999, 128], [-0.0000001, 128], [0.0009765625, 128], [0.0009765624, 128]];
  for (const [world, tiles] of cases) t.run(`toFixedPoint ${String(world)} ${tiles}`, () => String(toFixedPoint(world, tiles)));
  for (let k = 0; k < 100; k++) {
    const world = s.real(-2, 130, 1_000_000);
    t.run(`toFixedPoint ${String(world)} 128`, () => String(toFixedPoint(world, 128)));
  }
  t.section('facingToRadians');
  for (let facing = 0; facing < 1024; facing += 37) t.run(`facing ${facing}`, () => R(facingToRadians(facing)));
  for (const facing of [256, 512, 768, 1023, 1024]) t.run(`facing ${facing}`, () => R(facingToRadians(facing)));
  return t.toString();
}

function heightfieldText() {
  const t = new Text();
  const s = sampler(0x5eed0003);
  const fields = new Map();
  const field = (name) =>
    t.run(`field ${name}`, () => {
      const ground = createHeightfield(t.maps.get(name));
      fields.set(name, ground);
      return `width=${ground.width} height=${ground.height} max=${R(ground.maxHeight)} water=${R(ground.waterHeight)} corners=${list(ground.corners, R)}`;
    });
  const heightAt = (name, x, z) => t.run(`heightAt ${name} ${String(x)} ${String(z)}`, () => R(fields.get(name).heightAt(x, z)));

  t.section('small maps');
  t.map('small', mapRender(2, 2, [10, 20, 30, 40], 25));
  field('small');
  for (const [x, z] of [[0, 0], [1, 1], [2, 2], [0.5, 0.5], [0.25, 0], [0, 0.75], [1.5, 0.5], [-5, -5], [9, 9], [0.5, -3], [1.9999999, 0.0000001], [Number.NaN, 0], [0, Infinity]]) heightAt('small', x, z);
  t.map('flat', mapRender(3, 3, new Array(9).fill(7)));
  field('flat');
  heightAt('flat', 1.3, 2.2);
  t.map('one', mapRender(1, 1, [255], 0.5));
  field('one');
  heightAt('one', 0.3, 0.9);
  t.map('row', mapRender(5, 1, [0, 255, 3, 99, 17], -2.75));
  field('row');
  for (let k = 0; k <= 10; k++) heightAt('row', k * 0.5, 0.5);

  t.section('larger maps');
  t.map('slope', mapRender(16, 16, Array.from({ length: 256 }, (_, tile) => 10 * (tile % 16))));
  field('slope');
  t.map('random', randomMap(s, 9, 7, 37.5));
  field('random');
  for (let k = 0; k < 120; k++) heightAt('random', s.real(-1, 10, 1100), s.real(-1, 8, 900));
  for (let k = 0; k < 40; k++) heightAt('slope', s.real(0, 16, 1600), s.real(0, 16, 1600));

  t.section('invalid maps');
  t.map('zero', mapRender(0, 2, []));
  field('zero');
  t.map('short', { ...mapRender(2, 2, [1, 2, 3, 4]), heights: Uint8Array.from([1, 2, 3]) });
  field('short');
  t.map('nanWater', mapRender(2, 2, [1, 2, 3, 4], Number.NaN));
  field('nanWater');
  t.map('infiniteWater', mapRender(2, 2, [1, 2, 3, 4], Infinity));
  field('infiniteWater');
  return t.toString();
}

function pickingText() {
  const t = new Text();
  const s = sampler(0x5eed0004);
  const fields = new Map();
  const field = (name, map) => {
    t.map(name, map);
    fields.set(name, createHeightfield(map));
  };
  const vector = (v) => v.map((value) => String(value)).join(',');
  const pick = (name, origin, direction) =>
    t.run(`pick ${name} ${vector(origin)} ${vector(direction)}`, () => {
      const point = pickGround(origin, direction, fields.get(name));
      return point === null ? 'null' : `${R(point.x)} ${R(point.z)}`;
    });

  t.section('rays');
  field('flat', mapRender(8, 8, new Array(64).fill(20)));
  field('slope', mapRender(16, 16, Array.from({ length: 256 }, (_, tile) => 10 * (tile % 16))));
  pick('flat', [3.3, 10, 2.7], [0.5, -1, 0.25]);
  pick('flat', [5, 3, 5], [0, -1, 0]);
  pick('slope', [1, 30, 8], [1, -1.5, 0.2]);
  pick('slope', [1, 30, 8], [10, -15, 2]);
  pick('flat', [-10, 50, -10], [1, -3, 1]);
  pick('flat', [-5, 10, 4], [0, -1, 0]);
  pick('flat', [20, 10, 4], [1, -1, 0]);
  pick('flat', [4, 10, 4], [10, -0.5, 0]);
  pick('flat', [4, 10, 4], [0.1, 1, 0]);
  pick('flat', [4, 2.5, 4], [0.1, 1, 0]);
  pick('flat', [4, 1, 4], [0, 1, 0]);
  pick('flat', [4, 10, 4], [0, 0, 0]);
  pick('flat', [4, Number.NaN, 4], [0, -1, 0]);
  pick('flat', [4, 10, 4], [0, -Infinity, 0]);
  pick('flat', [4, 10], [0, -1, 0]);
  pick('flat', [8, 2, 8], [-1, 0, -1]);
  pick('flat', [0, 2.0000000001, 0], [1, 0, 1]);

  t.section('sampled rays');
  // Definitions hold for one section: the slope is written again here.
  field('slope', mapRender(16, 16, Array.from({ length: 256 }, (_, tile) => 10 * (tile % 16))));
  field('random', randomMap(s, 12, 10, 0));
  for (let k = 0; k < 120; k++) {
    const name = k % 3 === 0 ? 'slope' : 'random';
    const size = name === 'slope' ? 16 : 12;
    const origin = [s.real(-4, size + 4, 400), s.real(2, 45, 430), s.real(-4, size + 4, 400)];
    const direction = [s.real(-2, 2, 400), s.real(-3, 0.5, 350), s.real(-2, 2, 400)];
    pick(name, origin, direction);
  }
  return t.toString();
}

function minimapText() {
  const t = new Text();
  const s = sampler(0x5eed0005);
  const layouts = new Map();
  const layout = (name, size, mapWidth, mapHeight) => {
    t.line(`layout ${name} size=${String(size)} mapWidth=${String(mapWidth)} mapHeight=${String(mapHeight)}`);
    layouts.set(name, { size, mapWidth, mapHeight });
  };
  const w2m = (name, x, z) => t.run(`w2m ${name} ${String(x)} ${String(z)}`, () => list(worldToMinimap(layouts.get(name), x, z), R));
  const m2w = (name, px, py) =>
    t.run(`m2w ${name} ${String(px)} ${String(py)}`, () => {
      const point = minimapToWorld(layouts.get(name), px, py);
      return `${R(point.x)} ${R(point.z)}`;
    });
  const base = (name) => t.run(`base ${name}`, () => list(minimapBase(t.maps.get(name))));

  t.section('geometry');
  layout('l1', 200, 128, 64);
  layout('l2', 173.5, 100, 37);
  layout('l3', 1, 1, 1);
  layout('zero', 0, 128, 64);
  layout('nan', 200, Number.NaN, 64);
  layout('negative', 200, 128, -1);
  for (const [x, z] of [[0, 0], [128, 64], [64, 16], [37.5, 21.25], [-3, 70], [127.999, 0.001]]) w2m('l1', x, z);
  for (const [px, py] of [[0, 200], [200, 0], [100, 150], [-10, 250], [300, -1], [58.59375, 133.59375], [Number.NaN, 1], [1, Infinity]]) m2w('l1', px, py);
  for (let k = 0; k < 30; k++) {
    const x = s.real(-5, 105, 1100);
    const z = s.real(-5, 42, 940);
    w2m('l2', x, z);
    m2w('l2', s.real(-10, 180, 1900), s.real(-10, 180, 1900));
  }
  w2m('l3', 0.5, 0.5);
  m2w('l3', 0.25, 0.75);
  w2m('zero', 1, 1);
  m2w('zero', 1, 1);
  w2m('nan', 1, 1);
  w2m('negative', 1, 1);

  t.section('base');
  const water = mapRender(2, 2, [5, 40, 40, 40], 10);
  water.passable[1] = 0;
  water.passable[0] = 0;
  t.map('water', water);
  base('water');
  const rocky = mapRender(3, 1, [20, 20, 200], 0);
  rocky.blend.set([0, 0, 255, 255], 4);
  t.map('rocky', rocky);
  base('rocky');
  t.map('random', randomMap(s, 7, 5, 40.5));
  base('random');
  t.map('random2', randomMap(s, 6, 9, 0));
  base('random2');
  const zero = mapRender(1, 1, [20], 0);
  zero.blend.set([0, 0, 0, 255]);
  t.map('zeroBlend', zero);
  base('zeroBlend');
  t.map('shortPassable', { ...mapRender(2, 2, [1, 1, 1, 1]), passable: new Uint8Array(3) });
  base('shortPassable');
  // Halves of the clamped store: weights chosen so that channels land on .5 (round half to even).
  const halves = mapRender(4, 1, [0, 0, 0, 0], 0);
  halves.blend.set([1, 1, 0, 255, 3, 1, 0, 255, 1, 0, 1, 255, 2, 1, 1, 255]);
  t.map('halves', halves);
  base('halves');
  return t.toString();
}

function pacerText() {
  const t = new Text();
  let pacer = null;
  const make = (speed, nowMs) =>
    t.run(`pacer ${speedText(speed)} ${String(nowMs)}`, () => {
      pacer = createPacer(speed, nowMs);
      return 'ok';
    });
  const wake = (nowMs) =>
    t.run(`wake ${String(nowMs)}`, () => {
      const plan = pacer.wake(nowMs);
      return plan.kind === 'ticks' ? `ticks ${plan.ticks}` : `budget ${R(plan.untilMs)}`;
    });
  const setSpeed = (speed) =>
    t.run(`setSpeed ${speedText(speed)}`, () => {
      pacer.setSpeed(speed);
      return 'ok';
    });
  const pause = (paused, nowMs) =>
    t.run(`pause ${bool(paused)} ${String(nowMs)}`, () => {
      pacer.setPaused(paused, nowMs);
      return 'ok';
    });
  const state = () => t.run('state', () => `speed=${speedText(pacer.speed)} paused=${bool(pacer.paused)} delay=${pacer.nextDelayMs()}`);

  t.section('speed 1');
  make(1, 1000);
  for (const now of [1000, 1033, 1034, 1066, 1067, 1100]) wake(now);
  state();
  t.section('every speed over many wakes');
  for (const speed of [1, 2, 4, 8]) {
    make(speed, 0);
    let total = 0;
    for (let now = 4; now <= 2000; now += 4) {
      const plan = pacer.wake(now);
      total += plan.ticks;
    }
    t.line(`total speed=${speed} ${total}`);
  }
  t.section('backlog');
  make(2, 0);
  wake(1000);
  wake(1016);
  wake(1017);
  make(1, 0);
  wake(134);
  wake(167);
  t.section('pause');
  make(1, 0);
  wake(100);
  pause(true, 100);
  state();
  wake(5000);
  pause(false, 5000);
  wake(5000);
  wake(5034);
  pause(false, 5040);
  wake(5067);
  make(1, 0);
  wake(30);
  pause(true, 40);
  wake(44);
  pause(false, 1000);
  wake(1000);
  t.section('speed change');
  make(1, 0);
  wake(30);
  setSpeed(4);
  state();
  wake(32);
  state();
  wake(41);
  setSpeed(4);
  wake(48);
  wake(50);
  t.section('max');
  make('max', 0);
  wake(500);
  state();
  pause(true, 510);
  wake(520);
  state();
  pause(false, 530);
  setSpeed(1);
  state();
  wake(540);
  wake(574);
  make(3, 0);
  make(1, 0);
  setSpeed(0);
  setSpeed(16);
  state();
  t.section('sampled');
  const s = sampler(0x5eed0006);
  make(1, 12.5);
  let now = 12.5;
  for (let k = 0; k < 500; k++) {
    now += s.below(4000) / 100;
    const action = s.below(12);
    if (action < 8) wake(now);
    else if (action === 8) setSpeed(s.pick([1, 2, 4, 8, 'max']));
    else if (action === 9) pause(s.below(2) === 0, now);
    else if (action === 10) state();
    else wake(now - s.below(300) / 7);
  }
  return t.toString();
}

function probeGateText() {
  const t = new Text();
  let gate = null;
  const intentOf = (type) => {
    if (type === 'build') return { type, typeIndex: BARRACKS, tileX: 1, tileY: 2 };
    if (type === 'train') return { type, structure: { id: 0, serial: 1 }, typeIndex: 2 };
    if (type === 'stop') return { type, units: [{ id: 1, serial: 1 }] };
    return { type, units: [{ id: 1, serial: 1 }], x: 0, y: 0 };
  };
  const probe = (request) => ({ kind: 'probe', request, typeIndex: BARRACKS, tileX: 1, tileY: 2 });
  const make = () =>
    t.run('gate', () => {
      gate = createProbeGate();
      return 'ok';
    });
  const scheduled = (type, tick) =>
    t.run(`scheduled ${type} ${tick}`, () => {
      gate.scheduled(intentOf(type), tick);
      return 'ok';
    });
  const ask = (request, tick) => t.run(`ask ${request} ${tick}`, () => list(gate.ask(probe(request), tick).map((p) => p.request)));
  const release = (tick) => t.run(`release ${tick}`, () => list(gate.release(tick).map((p) => p.request)));

  t.section('cases');
  make();
  ask(1, 0);
  scheduled('build', 3);
  ask(2, 4);
  scheduled('move', 4);
  scheduled('stop', 4);
  ask(3, 4);
  make();
  scheduled('train', 5);
  ask(1, 5);
  ask(2, 5);
  release(5);
  release(6);
  release(7);
  scheduled('build', 9);
  ask(3, 9);
  ask(4, 10);
  make();
  scheduled('build', 4);
  scheduled('build', 3);
  scheduled('move', 3);
  ask(1, -1);
  release(-2);
  scheduled('train', -1);
  release(4);
  release(5);
  t.section('sampled');
  const s = sampler(0x5eed0007);
  make();
  let tick = 0;
  let request = 0;
  for (let k = 0; k < 300; k++) {
    const action = s.below(6);
    if (action === 0) tick += s.below(3);
    if (action <= 1) scheduled(s.pick(['build', 'train', 'move', 'attackMove', 'stop']), tick);
    else if (action <= 3) ask(++request, tick);
    else if (action === 4) release(tick);
    else tick += 1;
  }
  return t.toString();
}

// ---------------------------------------------------------------- replay

function replayText(scriptedReplay, watchReplay) {
  const t = new Text();
  const base = JSON.parse(JSON.stringify(scriptedReplay));
  const check = (label, replay) => {
    const text = typeof replay === 'string' ? replay : JSON.stringify(replay);
    t.line(`json ${label} ${text}`);
    t.run(`check ${label}`, () => {
      const result = runReplay(JSON.parse(text), MAP, MAP_SOURCES, createAiPlayer);
      const mismatch = result.mismatch === null ? 'null' : `${result.mismatch.tick}:${result.mismatch.expected}:${result.mismatch.actual}`;
      return `ok=${bool(result.ok)} mismatch=${mismatch} finalHash=${result.finalHash} result=${resultText(result.result)}`;
    });
  };
  const damaged = (change) => {
    const copy = JSON.parse(JSON.stringify(base));
    change(copy);
    return copy;
  };
  const firstOf = (copy, type) => copy.commands.find((command) => command.type === type);

  t.section('scripted');
  check('same', base);
  check('moveTarget', damaged((copy) => (firstOf(copy, 'move').x += 6 * FP_ONE)));
  check('hash3', damaged((copy) => (copy.hashes[3] = (copy.hashes[3] + 1) >>> 0)));
  check('finalHash', damaged((copy) => (copy.finalHash = (copy.finalHash + 1) >>> 0)));
  check('seed', damaged((copy) => (copy.seed = 12)));
  check('endTick', damaged((copy) => (copy.endTick = copy.endTick + 1)));
  check('shorter', damaged((copy) => {
    copy.endTick = 1500;
    copy.hashes = copy.hashes.slice(0, 5);
    copy.commands = copy.commands.filter((command) => command.tick < 1500);
  }));
  check('notOver', damaged((copy) => {
    copy.result = { seed: 4, ticks: 3000, winner: 0, reason: 'elimination', finalHash: copy.finalHash, players: [
      { credits: 0, units: 0, structures: 1, defeated: false },
      { credits: 0, units: 0, structures: 0, defeated: true },
    ] };
  }));

  t.section('scripted malformed');
  const malformed = [
    ['mapName', (copy) => (copy.mapName = 'other-map')],
    ['mapSources', (copy) => (copy.mapSources['height.png'] = '0'.repeat(64))],
    ['humanPlayer1', (copy) => (copy.humanPlayer = 1)],
    ['humanPlayerNull', (copy) => (copy.humanPlayer = null)],
    ['removedCommand', (copy) => copy.commands.splice(1, 1)],
    ['missingKey', (copy) => delete copy.finalHash],
    ['unknownKey', (copy) => (copy.extra = 1)],
    ['format', (copy) => (copy.format = 2)],
    ['seedNegative', (copy) => (copy.seed = -1)],
    ['seedLarge', (copy) => (copy.seed = 2 ** 32)],
    ['mapSourcesExtra', (copy) => (copy.mapSources['extra.png'] = 'x')],
    ['humanPlayer2', (copy) => (copy.humanPlayer = 2)],
    ['endTickLarge', (copy) => (copy.endTick = PLAY_MAX_TICKS + 300)],
    ['hashesShort', (copy) => copy.hashes.pop()],
    ['hashText', (copy) => (copy.hashes[2] = 'abc')],
    ['hashLarge', (copy) => (copy.hashes[2] = 2 ** 32)],
    ['resultNumber', (copy) => (copy.result = 3)],
    ['commandsNull', (copy) => (copy.commands = null)],
    ['commandType', (copy) => (copy.commands[0].type = 'patrol')],
    ['commandExtraKey', (copy) => (copy.commands[0].units = [])],
    ['commandSeq', (copy) => (copy.commands[0].seq = 1)],
    ['commandTickDown', (copy) => (copy.commands[copy.commands.length - 1].tick = 1)],
    ['commandTickEnd', (copy) => (copy.commands[copy.commands.length - 1].tick = copy.endTick)],
    ['buildTile', (copy) => (firstOf(copy, 'build').tileX = 128)],
    ['trainStructure', (copy) => (firstOf(copy, 'train').structure = 8192)],
    ['moveUnitTwice', (copy) => {
      const move = firstOf(copy, 'move');
      move.units = [move.units[0], move.units[0]];
    }],
    ['unitOutside', (copy) => (firstOf(copy, 'attackMove').units[0] = 8192)],
    ['stopTarget', (copy) => (firstOf(copy, 'stop').x = 5)],
    ['resultReason', (copy) => (copy.result = { seed: 4, ticks: 3000, winner: null, reason: 'surrender', finalHash: 0, players: [] })],
    ['resultWinner', (copy) => (copy.result = { seed: 4, ticks: 3000, winner: 2, reason: 'draw', finalHash: 0, players: [
      { credits: 0, units: 0, structures: 0, defeated: true },
      { credits: 0, units: 0, structures: 0, defeated: true },
    ] })],
    ['resultDefeated', (copy) => (copy.result = { seed: 4, ticks: 3000, winner: null, reason: 'draw', finalHash: 0, players: [
      { credits: 0, units: 0, structures: 0, defeated: true },
      { credits: 0, units: 0, structures: 0, defeated: 1 },
    ] })],
    ['resultDraw', (copy) => (copy.result = { seed: 4, ticks: 3000, winner: null, reason: 'draw', finalHash: 0, players: [
      { credits: 0, units: 0, structures: 0, defeated: true },
      { credits: 0, units: 0, structures: 0, defeated: true },
    ] })],
  ];
  for (const [label, change] of malformed) check(label, damaged(change));
  check('null', 'null');
  check('array', '[]');

  t.section('watch');
  const watch = JSON.parse(JSON.stringify(watchReplay));
  check('same', watch);
  check('longer', { ...watch, endTick: watch.endTick + 300, hashes: [...watch.hashes, 0] });
  check('noResult', { ...watch, result: null });
  return t.toString();
}

// ---------------------------------------------------------------- files

function sha12(text) {
  return createHash('sha256').update(text).digest('hex').slice(0, 12);
}

const watch = runSession('watch');
const scripted = runSession('scripted');

function sightText() {
  const t = new Text();
  sessionSight(t, 'scripted', scripted.stored, 0, 150);
  sessionSight(t, 'scripted', scripted.stored, 1, 300);
  sessionSight(t, 'watch', watch.stored, null, 600);
  sessionSight(t, 'watch', watch.stored, 1, 600);
  sightCases(t);
  return t.toString();
}

function hudText() {
  const t = new Text();
  sessionHud(t, 'scripted', scripted.stored, [0, 1], 300);
  sessionHud(t, 'watch', watch.stored, [1, 0], 1200);
  hudCases(t);
  return t.toString();
}

function viewText() {
  const t = new Text();
  sessionView(t, 'scripted', scripted.stored, 300);
  viewCases(t);
  return t.toString();
}

function hitTestText() {
  const t = new Text();
  sessionHits(t, 'scripted', scripted.stored, 0, 600);
  sessionHits(t, 'watch', watch.stored, 1, 1200);
  hitCases(t);
  return t.toString();
}

function controllerText() {
  const t = new Text();
  controllerCases(t);
  return t.toString();
}

const files = [
  ['session-watch.txt', () => watch.text],
  ['session-scripted.txt', () => scripted.text],
  ['sight.txt', sightText],
  ['hud-model.txt', hudText],
  ['view.txt', viewText],
  ['hit-test.txt', hitTestText],
  ['controller.txt', controllerText],
  ['minimap.txt', minimapText],
  ['heightfield.txt', heightfieldText],
  ['picking.txt', pickingText],
  ['convert.txt', convertText],
  ['pacer.txt', pacerText],
  ['probe-gate.txt', probeGateText],
  ['replay.txt', () => replayText(scripted.replay, watch.replay)],
];

let failed = false;
for (const [name, make] of files) {
  const text = make();
  const relative = `dotnet/oracle/play/${name}`;
  const path = join(root, relative);
  if (check) {
    const same = existsSync(path) && readFileSync(path, 'utf8') === text;
    console.log(`${same ? 'same   ' : 'DIFFERS'} ${relative}`);
    if (!same) failed = true;
  } else {
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, text);
    console.log(`wrote ${relative}: ${text.length} bytes, ${text.split('\n').length - 1} lines, sha256 ${sha12(text)}`);
  }
}
process.exit(failed ? 1 : 0);
