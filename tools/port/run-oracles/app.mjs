// Oracle part file of the part "app" (docs/unity/unity-layer.md, section 7.7): writes dotnet/oracle/run/app.txt.
//
// src/web/play-page.ts cannot be imported in Node (DOM, Babylon.js), so this file calls the TypeScript functions
// that the page calls: createSession (as the worker, with createAiPlayer and maxTicks PLAY_MAX_TICKS),
// takeSnapshot, playerStats, firstStructureCentre, createSight. The C# test (RunAppTest) writes the same sections
// from MatchApp runs: the three "start" sections from MatchApp.State() after frame 0, and "end watch" after the
// watched match has ended.
//
// Line formats (the same on both sides):
//   viewer => <player or null>            sightViewer => <player or null>
//   tick => <int>                         over => <true|false>
//   players => <credits>/<units>/<structures>/<defeated>/<rejected> per player, joined by ";"
//   cameraTarget => <R(x)>,<R(z)>         (world units, the camera target after the start placement)
//   result => the text of Lines.Result in PlayTest.cs
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createAiPlayer } from '../../../src/ai/index.ts';
import { MATCH_START, MATCH_UNIT_TYPES } from '../../../src/data/match-data.ts';
import { parseMapFile, readMapSources } from '../../../src/match/map-file.ts';
import { playerStats } from '../../../src/play/hud-model.ts';
import { PLAY_MAX_TICKS } from '../../../src/play/protocol.ts';
import { createSession } from '../../../src/play/session.ts';
import { createSight } from '../../../src/play/sight.ts';
import { takeSnapshot } from '../../../src/play/snapshot.ts';
import { firstStructureCentre } from '../../../src/web/play/input-rules.ts';
import { R, Text, bool } from './lib/format.mjs';

export const name = 'app';

const SEED = 4;
const HUMAN_PLAYER = 0; // play-page.ts:49
/** Copy of camera.ts:13 (EDGE_MARGIN): the camera keeps its target this far inside the map. */
const EDGE_MARGIN = 4;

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

export function write() {
  const t = new Text();
  startSection(t, `start watch seed=${SEED} speed=max`, true, false);
  startSection(t, `start person seed=${SEED} speed=1 fog=on`, false, true);
  startSection(t, `start person seed=${SEED} speed=1 fog=off`, false, false);
  endWatchSection(t);
  return t.toString();
}
