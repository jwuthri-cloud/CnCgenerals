// The probe gate of the match worker (play-spec section 7, "probe"): a probe that arrives while a
// human command waits for the current tick is answered after the next step, so that the answer
// sees the command's effect. The end-to-end test wires a real session, the controller and the gate
// the way src/web/play-worker.ts and the page do.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { MATCH_START, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile, readMapSources } from '../src/match/map-file.ts';
import type { AiFactory } from '../src/match/match.ts';
import { createController } from '../src/play/controller.ts';
import { createProbeGate, type ProbeRequest } from '../src/play/probe-gate.ts';
import type { PlayerIntent } from '../src/play/protocol.ts';
import { createSession } from '../src/play/session.ts';
import { createSight } from '../src/play/sight.ts';
import { takeSnapshot } from '../src/play/snapshot.ts';
import type { Notice } from '../src/play/types.ts';
import { createMatchView } from '../src/play/view.ts';
import { buildRefusal, canPlaceStructure } from '../src/sim/index.ts';

const BARRACKS = matchTypeIndex('usa_training_ground');
const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const HUMAN = 0;

const BUILD: PlayerIntent = { type: 'build', typeIndex: BARRACKS, tileX: 1, tileY: 2 };

function probe(request: number): ProbeRequest {
  return { kind: 'probe', request, typeIndex: BARRACKS, tileX: 1, tileY: 2 };
}

test('without a waiting command a probe is answered at once', () => {
  const gate = createProbeGate();
  assert.deepEqual(gate.ask(probe(1), 0), [probe(1)]);
  gate.scheduled(BUILD, 3);
  assert.deepEqual(gate.ask(probe(2), 4), [probe(2)], 'the build of tick 3 has run');
  gate.scheduled({ type: 'move', units: [{ id: 1, serial: 1 }], x: 0, y: 0 }, 4);
  gate.scheduled({ type: 'stop', units: [{ id: 1, serial: 1 }] }, 4);
  assert.deepEqual(gate.ask(probe(3), 4), [probe(3)], 'a unit order changes nothing a probe checks');
});

test('a probe at the tick of a waiting build or train is held until the world is past that tick', () => {
  const gate = createProbeGate();
  gate.scheduled({ type: 'train', structure: { id: 0, serial: 1 }, typeIndex: 2 }, 5);
  assert.deepEqual(gate.ask(probe(1), 5), []);
  assert.deepEqual(gate.ask(probe(2), 5), []);
  assert.deepEqual(gate.release(5), [], 'no step yet');
  assert.deepEqual(gate.release(6), [probe(1), probe(2)], 'in arrival order');
  assert.deepEqual(gate.release(7), [], 'each probe once');
  gate.scheduled(BUILD, 9);
  gate.ask(probe(3), 9);
  assert.deepEqual(gate.ask(probe(4), 10), [probe(3), probe(4)], 'a later probe never overtakes a held one');
});

test('invalid ticks throw', () => {
  const gate = createProbeGate();
  gate.scheduled(BUILD, 4);
  assert.throws(() => gate.scheduled(BUILD, 3), /before the last scheduled tick 4/);
  assert.throws(() => gate.ask(probe(1), -1), /non-negative integer/);
  assert.throws(() => gate.release(1.5), /non-negative integer/);
});

test('shift-click placement: the re-probe sees the new structure, so a second click on the same tile sends nothing', () => {
  const mapJson: unknown = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
  const map = parseMapFile(mapJson);
  const passive: AiFactory = ({ player }) => ({ player, think() {} });
  const session = createSession({ seed: 1, map, mapSources: readMapSources(mapJson), humanPlayer: HUMAN, maxTicks: 54_000 }, passive);
  const { world } = session;
  const gate = createProbeGate();
  const view = createMatchView(1);
  const sight = createSight(map.map, MATCH_UNIT_TYPES, HUMAN);
  const sent: PlayerIntent[] = [];
  const notices: Notice[] = [];

  // The worker's side: intents are submitted, probes go through the gate.
  const answer = (requests: readonly ProbeRequest[]): void => {
    for (const request of requests) {
      controller.onProbe(request.request, buildRefusal(world, HUMAN, request.typeIndex, request.tileX, request.tileY));
    }
  };
  const controller = createController({
    viewer: HUMAN,
    view,
    sight,
    unitTypes: MATCH_UNIT_TYPES,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
    map: map.map,
    send(intent) {
      sent.push(intent);
      if (session.submit(intent)) gate.scheduled(intent, world.tick);
    },
    probe: (request, typeIndex, tileX, tileY) => answer(gate.ask({ kind: 'probe', request, typeIndex, tileX, tileY }, world.tick)),
    marker() {},
    notify: (notice) => notices.push(notice),
  });
  const step = (): void => {
    session.step();
    const snapshot = takeSnapshot(session);
    view.push(snapshot, snapshot.tick * 33);
    sight.update(snapshot);
    controller.onSnapshot();
    answer(gate.release(world.tick));
  };
  step();

  let headquarters = -1;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === HUMAN && world.typeIndex[i] === HEADQUARTERS) headquarters = i;
  }
  const centreX = world.x[headquarters] >> 10;
  const centreY = world.y[headquarters] >> 10;
  let site: { x: number; y: number } | null = null;
  for (let tileY = centreY - 8; tileY <= centreY + 8 && site === null; tileY++) {
    for (let tileX = centreX + 4; tileX <= centreX + 10 && site === null; tileX++) {
      if (canPlaceStructure(world, HUMAN, BARRACKS, tileX, tileY)) site = { x: tileX, y: tileY };
    }
  }
  if (site === null) throw new Error('no free site for a barracks near the headquarters');

  controller.startPlacing(BARRACKS);
  controller.pointerMove({ kind: 'ground', x: site.x + 1.5, z: site.y + 1.5 });
  assert.deepEqual(controller.mode, { kind: 'place', typeIndex: BARRACKS, footprint: 3, tile: site, refusal: null });

  controller.leftClick({ kind: 'ground', x: site.x + 1.5, z: site.y + 1.5 }, true);
  assert.equal(sent.length, 1);
  assert.equal((controller.mode as { refusal: unknown }).refusal, 'pending', 'the re-probe waits for the build to run');
  controller.leftClick({ kind: 'ground', x: site.x + 1.5, z: site.y + 1.5 }, true);
  assert.equal(sent.length, 1, 'no second build while the answer is pending');
  assert.deepEqual(notices, ['cannot-place']);

  step();
  assert.equal((controller.mode as { refusal: unknown }).refusal, 'placement', 'the tile now holds the new barracks');
  step();
  assert.equal(world.rejected[HUMAN], 0);
  assert.deepEqual(notices, ['cannot-place'], 'no rejected order');
});
