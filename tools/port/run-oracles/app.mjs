// Oracle part file of the part "app" (docs/unity/unity-layer.md, section 7.7): writes dotnet/oracle/run/app.txt.
//
// src/web/play-page.ts cannot be imported in Node (DOM, Babylon.js), so this file calls the TypeScript functions
// that the page calls: createSession (as the worker, with createAiPlayer and maxTicks PLAY_MAX_TICKS),
// takeSnapshot, playerStats, firstStructureCentre, createSight, createMatchView, createController, buildRefusal. The C#
// test (RunAppTest) writes the same sections from MatchApp runs: the three "start" sections from MatchApp.State() after
// frame 0, "end watch" after the watched match has ended, and "controller" from a person's match in the start hold.
//
// Line formats (the same on both sides):
//   viewer => <player or null>            sightViewer => <player or null>
//   tick => <int>                         over => <true|false>
//   players => <credits>/<units>/<structures>/<defeated>/<rejected> per player, joined by ";"
//   cameraTarget => <R(x)>,<R(z)>         (world units, the camera target after the start placement)
//   result => the text of Lines.Result in PlayTest.cs
//   selection => <id>/<serial>/<type id>/<R(x)>/<R(z)> per selected entity, joined by ";"; "-" when empty
//   selectionKind => <kind>               intentsSent => <int>
//   mode ... => <kind>, or for a place mode: place type=<type index> tile=<x>,<y or null> refusal=<refusal or null>
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createAiPlayer } from '../../../src/ai/index.ts';
import { MATCH_START, MATCH_UNIT_TYPES } from '../../../src/data/match-data.ts';
import { parseMapFile, readMapSources } from '../../../src/match/map-file.ts';
import { playerStats } from '../../../src/play/hud-model.ts';
import { PLAY_MAX_TICKS } from '../../../src/play/protocol.ts';
import { createSession } from '../../../src/play/session.ts';
import { createController } from '../../../src/play/controller.ts';
import { toWorld } from '../../../src/play/convert.ts';
import { createSight } from '../../../src/play/sight.ts';
import { takeSnapshot } from '../../../src/play/snapshot.ts';
import { createMatchView } from '../../../src/play/view.ts';
import { buildRefusal } from '../../../src/sim/index.ts';
import { firstStructureCentre } from '../../../src/web/play/input-rules.ts';
import { R, Text, bool } from './lib/format.mjs';

export const name = 'app';

const SEED = 4;
const HUMAN_PLAYER = 0; // play-page.ts:49
/** Copy of camera.ts:13 (EDGE_MARGIN): the camera keeps its target this far inside the map. */
const EDGE_MARGIN = 4;
/**
 * The ground point of the placement probe: a barracks (footprint 3) there has its top-left tile at (17, 20), which
 * passes at tick 0. The tile (20, 17), with x and y swapped, holds a harvester and is refused ("placement").
 */
const PLACE_X = 18.5;
const PLACE_Z = 21.5;
const PLACE_TYPE = 'usa_training_ground';

const mapJson = JSON.parse(readFileSync(fileURLToPath(new URL('../../../maps/spike-crossing/map.json', import.meta.url)), 'utf8'));
const MAP = parseMapFile(mapJson);
const MAP_SOURCES = readMapSources(mapJson);
const MAP_SIZE = { width: MAP.map.width, height: MAP.map.height };

function startSession(humanPlayer) {
  return createSession({ seed: SEED, map: MAP, mapSources: MAP_SOURCES, humanPlayer, maxTicks: PLAY_MAX_TICKS }, createAiPlayer);
}

function playerText(value) {
  return value === null ? 'null' : String(value);
}

function playersText(snapshot) {
  const players = [];
  for (let player = 0; player < snapshot.credits.length; player++) {
    const stats = playerStats(snapshot, player, MATCH_UNIT_TYPES, MATCH_START.maxUnitsPerPlayer);
    players.push(`${stats.credits}/${stats.units}/${stats.structures}/${bool(stats.defeated)}/${snapshot.rejected[player]}`);
  }
  return players.join(';');
}

/** The text of Lines.Result (PlayTest.cs) and resultText (write-play-oracles.mjs). */
function resultText(result) {
  const players = result.players.map((p) => `${p.credits}/${p.units}/${p.structures}/${bool(p.defeated)}`).join(';');
  return `seed=${result.seed} ticks=${result.ticks} winner=${playerText(result.winner)} reason=${result.reason} finalHash=${result.finalHash} players=${players}`;
}

/** Copy of camera.ts:41-43 (moveTarget): the target that lookAt keeps. */
function cameraTarget(x, z) {
  const tx = Math.min(MAP_SIZE.width - EDGE_MARGIN, Math.max(EDGE_MARGIN, x));
  const tz = Math.min(MAP_SIZE.height - EDGE_MARGIN, Math.max(EDGE_MARGIN, z));
  return `${R(tx)},${R(tz)}`;
}

/** Copy of play-page.ts:480-489 (placeCamera), for the target only. */
function placeCamera(snapshot, viewer) {
  if (viewer === null) return cameraTarget(MAP_SIZE.width / 2, MAP_SIZE.height / 2);
  const base = firstStructureCentre(snapshot, viewer, MATCH_UNIT_TYPES);
  if (base === null) throw new Error(`match page: player ${viewer} has no structure at tick ${snapshot.tick}`);
  return cameraTarget(base.x, base.z);
}

/** A start section: the state after the tick-0 snapshot (play-page.ts:240, 252, 447-471). */
function startSection(t, header, watch, fog) {
  const viewer = watch ? null : HUMAN_PLAYER;
  const session = startSession(viewer);
  const snapshot = takeSnapshot(session);
  const sight = createSight(MAP_SIZE, MATCH_UNIT_TYPES, fog ? viewer : null);
  t.section(header);
  t.run('viewer', () => playerText(viewer));
  t.run('sightViewer', () => playerText(sight.viewer));
  t.run('tick', () => String(snapshot.tick));
  t.run('over', () => bool(snapshot.over));
  t.run('players', () => playersText(snapshot));
  t.run('cameraTarget', () => placeCamera(snapshot, viewer));
}

/** The watched match to its end, as the worker steps it (play-worker.ts:93-113). */
function endWatchSection(t) {
  const session = startSession(null);
  while (!session.over) session.step();
  const snapshot = takeSnapshot(session);
  t.section(`end watch seed=${SEED} speed=max`);
  t.run('result', () => resultText(session.result()));
  t.run('tick', () => String(snapshot.tick));
  t.run('over', () => bool(snapshot.over));
  t.run('players', () => playersText(snapshot));
}

function selectionText(controller, view) {
  const snapshot = view.latest;
  const items = controller.selection.map((ref) => {
    const row = view.rowOf(ref);
    if (row < 0) throw new Error(`app oracle: selected entity ${ref.id}/${ref.serial} is not in the latest snapshot`);
    return `${ref.id}/${ref.serial}/${MATCH_UNIT_TYPES[snapshot.typeIndex[row]].id}/${R(toWorld(snapshot.x[row]))}/${R(toWorld(snapshot.y[row]))}`;
  });
  return items.length === 0 ? '-' : items.join(';');
}

function modeText(mode) {
  if (mode.kind !== 'place') return mode.kind;
  const tile = mode.tile === null ? 'null' : `${mode.tile.x},${mode.tile.y}`;
  return `place type=${mode.typeIndex} tile=${tile} refusal=${mode.refusal ?? 'null'}`;
}

/**
 * A person's match (fog on) in the start hold at tick 0, with the controller as play-page.ts:347-360 makes it: a box
 * around every row selects the person's units, the stop command sends one intent, a barracks placed at
 * (PLACE_X, PLACE_Z) asks one probe, and a click before the answer is refused. The worker answers the probe with
 * buildRefusal (play-worker.ts:79-86).
 */
function controllerSection(t) {
  const session = startSession(HUMAN_PLAYER);
  const snapshot = takeSnapshot(session);
  const view = createMatchView(1);
  view.push(snapshot, 0);
  const sight = createSight(MAP_SIZE, MATCH_UNIT_TYPES, HUMAN_PLAYER);
  sight.update(snapshot);
  let intentsSent = 0;
  const probes = [];
  const controller = createController({
    viewer: HUMAN_PLAYER,
    view,
    sight,
    unitTypes: MATCH_UNIT_TYPES,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
    map: MAP_SIZE,
    send: () => {
      intentsSent++;
    },
    probe: (request, typeIndex, tileX, tileY) => {
      probes.push({ request, typeIndex, tileX, tileY });
    },
    marker: () => {},
    notify: () => {},
  });
  const placeType = MATCH_UNIT_TYPES.findIndex((type) => type.id === PLACE_TYPE);
  t.section(`controller person seed=${SEED} speed=1 fog=on`);
  controller.boxSelect(Array.from({ length: snapshot.count }, (_, row) => row), false);
  t.run('selection', () => selectionText(controller, view));
  t.run('selectionKind', () => controller.selectionKind);
  controller.stop();
  t.run('intentsSent', () => String(intentsSent));
  controller.pointerMove({ kind: 'ground', x: PLACE_X, z: PLACE_Z });
  controller.startPlacing(placeType);
  t.run('mode asked', () => modeText(controller.mode));
  // A click before the answer only notifies "cannot-place" (controller.ts:172-176).
  controller.leftClick({ kind: 'ground', x: PLACE_X, z: PLACE_Z }, false);
  for (const probe of probes) {
    controller.onProbe(probe.request, buildRefusal(session.world, HUMAN_PLAYER, probe.typeIndex, probe.tileX, probe.tileY));
  }
  t.run('mode answered', () => modeText(controller.mode));
}

export function write() {
  const t = new Text();
  startSection(t, `start watch seed=${SEED} speed=max`, true, false);
  startSection(t, `start person seed=${SEED} speed=1 fog=on`, false, true);
  startSection(t, `start person seed=${SEED} speed=1 fog=off`, false, false);
  endWatchSection(t);
  controllerSection(t);
  return t.toString();
}
