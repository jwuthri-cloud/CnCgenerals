// The scripted computer player (docs/spike/match-spec.md, section 7). The tests set up the
// match world themselves, so they do not depend on the match runner.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { THINK_INTERVAL, createAiBrain, createAiPlayer } from '../src/ai/index.ts';
import type { AiBrain } from '../src/ai/index.ts';
import { NO_SITE, findSite } from '../src/ai/placement.ts';
import { findRoles } from '../src/ai/roles.ts';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_START, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import {
  FP_ONE,
  FP_SHIFT,
  createWorld,
  hashWorld,
  isMatchOver,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  updateVision,
} from '../src/sim/index.ts';
import type { AnyCommand, World } from '../src/sim/index.ts';

const MAP = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const BARRACKS = matchTypeIndex('usa_training_ground');
const FACTORY = matchTypeIndex('usa_vehicle_plant');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');
const HALF_TILE = FP_ONE >> 1;
/** The start tiles, public map data that every computer player gets. */
const STARTS = MAP.players;
/** Both computer players play the USA, as a match without factions named. */
const USA = MATCH_FACTIONS[0];

/**
 * Two players on different teams, each with a complete headquarters at its start tile and
 * the start harvesters on the free tiles next to it that are nearest to the map centre.
 */
function matchWorld(): World {
  const world = createWorld({
    seed: 1,
    map: MAP.map,
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: [0, 1],
    resources: MAP.resources,
    startCredits: MATCH_START.credits,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
  });
  MAP.players.forEach((start, player) => {
    spawnStructure(world, USA.startStructure, player, start.tileX, start.tileY);
    for (const tile of ringTilesNearCentre(start.tileX, start.tileY, 4).slice(0, MATCH_START.harvesterCount)) {
      spawnUnit(world, USA.startHarvester, player, tile.x * FP_ONE + HALF_TILE, tile.y * FP_ONE + HALF_TILE);
    }
  });
  return world;
}

function ringTilesNearCentre(left: number, top: number, side: number): { x: number; y: number }[] {
  const { width, height, passable } = MAP.map;
  const tiles: { x: number; y: number; d: number }[] = [];
  for (let y = top - 1; y <= top + side; y++) {
    for (let x = left - 1; x <= left + side; x++) {
      const onRing = x === left - 1 || x === left + side || y === top - 1 || y === top + side;
      if (!onRing || passable[y * width + x] !== 1) continue;
      const dx = 2 * x + 1 - width;
      const dy = 2 * y + 1 - height;
      tiles.push({ x, y, d: dx * dx + dy * dy });
    }
  }
  return tiles.sort((a, b) => a.d - b.d || a.y * width + a.x - (b.y * width + b.x));
}

type Recorder = { readonly commands: string[]; issue(world: World, command: AnyCommand): void };

/** Records every command, checks that it only names the player's own entities, then issues it. */
function recorder(player: number): Recorder {
  const commands: string[] = [];
  return {
    commands,
    issue(world, command) {
      assertOwnCommand(world, player, command);
      commands.push(JSON.stringify(command));
      issueCommand(world, command);
    },
  };
}

function assertOwnCommand(world: World, player: number, command: AnyCommand): void {
  assert.equal(command.player, player, 'command for another player');
  assert.equal(command.tick, world.tick, 'command not for the current tick');
  if (command.type === 'train') {
    assert.equal(world.alive[command.structure], 1, `train at dead entity ${command.structure}`);
    assert.equal(world.owner[command.structure], player, `train at foreign structure ${command.structure}`);
    return;
  }
  if (command.type === 'build' || command.type === 'rally' || command.type === 'cancel' || command.type === 'buyPower') return;
  // Casts are checked by test/powers-ai.test.ts (known targets only); a cast names no units or own ones.
  if (command.type === 'cast') {
    for (const unit of command.units) assert.equal(world.owner[unit], player, `cast on foreign entity ${unit}`);
    return;
  }
  if (command.type === 'fire') {
    assert.equal(world.owner[command.structure], player, `fire from foreign structure ${command.structure}`);
    return;
  }
  assert.ok(command.units.length > 0, 'unit command without units');
  for (const unit of command.units) {
    assert.equal(world.alive[unit], 1, `command for dead entity ${unit}`);
    assert.equal(world.owner[unit], player, `command for foreign entity ${unit}`);
    assert.equal(MATCH_UNIT_TYPES[world.typeIndex[unit]].structure, undefined, `unit command for structure ${unit}`);
  }
}

type Run = { world: World; brains: AiBrain[]; recorders: Recorder[] };

/** Brains for `seeds` (one per player, null = a passive player) on a fresh match world. */
function startRun(seeds: readonly (number | null)[]): Run {
  const world = matchWorld();
  const brains: AiBrain[] = [];
  const recorders: Recorder[] = [];
  seeds.forEach((seed, player) => {
    if (seed === null) return;
    brains.push(createAiBrain({ player, seed, starts: STARTS, faction: USA }));
    recorders.push(recorder(player));
  });
  return { world, brains, recorders };
}

function advance(run: Run, untilTick: number): void {
  while (run.world.tick < untilTick && !isMatchOver(run.world)) {
    run.brains.forEach((brain, k) => brain.think(run.world, (world, command) => run.recorders[k].issue(world, command)));
    step(run.world);
  }
}

test('roles come from the definitions: headquarters, harvester, build order barracks, factory, tech building, then the air building', () => {
  const roles = findRoles(MATCH_UNIT_TYPES, USA);
  assert.equal(roles.headquartersType, HEADQUARTERS);
  assert.equal(roles.harvesterType, HARVESTER);
  const airBuilding = matchTypeIndex('usa_flight_line');
  assert.deepEqual(roles.buildOrder, [BARRACKS, FACTORY, matchTypeIndex('usa_research_lab'), airBuilding]);
  const producer = (t: number) => [BARRACKS, FACTORY, airBuilding].find((s) => MATCH_UNIT_TYPES[s].structure?.produces.includes(t) === true)!;
  assert.deepEqual(
    [...roles.category],
    MATCH_UNIT_TYPES.map((_, t) => (USA.armyWeight[t] === 0 ? -1 : roles.buildOrder.indexOf(producer(t)))),
  );
});

test('same seed and same world: same command stream and same world hash after 3,000 ticks', () => {
  const runs = [startRun([11, 12]), startRun([11, 12])];
  for (const run of runs) advance(run, 3000);
  assert.equal(runs[0].world.tick, 3000);
  assert.ok(runs[0].recorders[0].commands.length > 20, 'the players issued too few commands to compare');
  for (let player = 0; player < 2; player++) {
    assert.deepEqual(runs[1].recorders[player].commands, runs[0].recorders[player].commands);
  }
  assert.equal(hashWorld(runs[1].world), hashWorld(runs[0].world));
});

test('a different seed gives a different doctrine or timing', () => {
  const profiles = [1, 2, 3, 4, 5, 6].map((seed) => createAiBrain({ player: 0, seed, starts: STARTS, faction: USA }).profile);
  assert.notDeepEqual(profiles[0], profiles[1]);
  assert.ok(new Set(profiles.map((p) => p.doctrine)).size >= 2, 'six seeds give one doctrine only');
  assert.ok(new Set(profiles.map((p) => p.firstAttackSize)).size >= 2, 'six seeds give one attack size only');
  for (const p of profiles) {
    assert.ok(p.harvesterTarget >= 4 && p.harvesterTarget <= 6, `harvester target ${p.harvesterTarget}`);
    assert.ok(p.firstAttackSize >= 8 && p.firstAttackSize <= 14, `first attack size ${p.firstAttackSize}`);
  }
  const runs = [startRun([1, null]), startRun([2, null])];
  for (const run of runs) advance(run, 3000);
  assert.notDeepEqual(runs[0].recorders[0].commands, runs[1].recorders[0].commands);
});

/** Puts `count` rifles of player 1 next to its headquarters: an enemy army that never moves. */
function addEnemyGuards(world: World, count: number): void {
  const rifle = matchTypeIndex('usa_rifleman');
  const { tileX, tileY } = MAP.players[1];
  for (let k = 0; k < count; k++) {
    spawnUnit(world, rifle, 1, (tileX - 8 + (k % 5)) * FP_ONE + HALF_TILE, (tileY - 8 + Math.floor(k / 5)) * FP_ONE + HALF_TILE);
  }
}

type Progress = { barracks: number; factory: number; harvesters: number; attackTick: number; attackUnits: number };

/**
 * Runs player 0 against a passive player 1 until its first attack-move to the enemy
 * headquarters or `limit`, and records when the build order and the economy were complete.
 */
function runToFirstAttack(run: Run, limit: number): Progress {
  const brain = run.brains[0];
  const enemyHeadquarters = { x: (MAP.players[1].tileX + 2) << FP_SHIFT, y: (MAP.players[1].tileY + 2) << FP_SHIFT };
  const progress: Progress = { barracks: -1, factory: -1, harvesters: -1, attackTick: -1, attackUnits: 0 };
  const record = run.recorders[0];
  run.recorders[0] = {
    commands: record.commands,
    issue(world, command) {
      const atHeadquarters = command.type === 'attackMove' && command.x === enemyHeadquarters.x && command.y === enemyHeadquarters.y;
      // An attack on a start without a known structure goes out in small groups, all in one think.
      if (atHeadquarters && (progress.attackTick < 0 || progress.attackTick === world.tick)) {
        progress.attackTick = world.tick;
        progress.attackUnits += command.units.length;
      }
      record.issue(world, command);
    },
  };
  while (run.world.tick < limit && progress.attackTick < 0) {
    advance(run, run.world.tick + 1);
    const counts = ownCounts(run.world, 0);
    if (progress.barracks < 0 && counts.completeBarracks > 0) progress.barracks = run.world.tick;
    if (progress.factory < 0 && counts.completeFactories > 0) progress.factory = run.world.tick;
    if (progress.harvesters < 0 && counts.harvesters >= brain.profile.harvesterTarget) progress.harvesters = run.world.tick;
  }
  return progress;
}

// Limits from measured runs of player 0 against a passive player 1 (headquarters, 2
// harvesters and 10 rifles that never move). Measured for seeds 1, 2, 3: barracks complete
// at ticks 450, 450, 450; factory at 1200, 1350, 1350; harvester target reached at 600, 1200,
// 1200; first attack (at the attack size) at 2595, 2775, 2250 (2445, 2700, 2235 before the
// computer player obeyed the fog: it no longer sees the guards, so it scouts first). With the air
// building in the build order (slice 8) and the superweapons (slice 10): factory at 1200, 1440,
// 1440; harvester target at 720, 1440, 1440; first attack at 3600, 3195, 2685. The limits leave a
// margin of about a third.
const BARRACKS_LIMIT = 600;
const FACTORY_LIMIT = 1800;
const HARVESTER_LIMIT = 1800;
const ATTACK_LIMIT = 4800;

for (const seed of [1, 2, 3]) {
  test(`seed ${seed}: builds a barracks and a factory, keeps its harvesters, trains units and attacks by tick ${ATTACK_LIMIT}`, () => {
    const run = startRun([seed, null]);
    addEnemyGuards(run.world, 10);
    const { profile } = run.brains[0];
    const progress = runToFirstAttack(run, ATTACK_LIMIT);
    assert.ok(progress.barracks > 0 && progress.barracks <= BARRACKS_LIMIT, `barracks at ${progress.barracks}`);
    assert.ok(progress.factory > 0 && progress.factory <= FACTORY_LIMIT, `factory at ${progress.factory}`);
    assert.ok(progress.harvesters > 0 && progress.harvesters <= HARVESTER_LIMIT, `harvesters at ${progress.harvesters}`);
    assert.ok(progress.attackTick > 0, `no attack by tick ${ATTACK_LIMIT}`);
    assert.ok(progress.attackUnits >= profile.firstAttackSize, `attack with ${progress.attackUnits} units`);
    const counts = ownCounts(run.world, 0);
    assert.equal(counts.harvesters, profile.harvesterTarget, 'the harvesters are kept at the target');
    assert.equal(run.world.rejected[0], 0, 'no command failed its checks');
  });
}

/**
 * A rifle of player 0 next to the enemy headquarters at tick 0: the player has seen an enemy
 * structure and no enemy army, as after a scout's visit. The superiority rule needs that.
 */
function addScoutReport(world: World): void {
  const { tileX, tileY } = MAP.players[1];
  spawnUnit(world, matchTypeIndex('usa_rifleman'), 0, (tileX - 3) * FP_ONE + HALF_TILE, (tileY - 3) * FP_ONE + HALF_TILE);
  updateVision(world);
}

// Measured for seeds 1, 2, 3: the first attack against a scouted enemy without combat units
// comes at ticks 1035, 1335, 1275, with 4 units (the superiority rule), before the attack size.
const SUPERIORITY_ATTACK_LIMIT = 2100;

test(`an enemy without combat units is attacked with at least 4 units by tick ${SUPERIORITY_ATTACK_LIMIT}`, () => {
  for (const seed of [1, 2, 3]) {
    const run = startRun([seed, null]);
    addScoutReport(run.world);
    const progress = runToFirstAttack(run, SUPERIORITY_ATTACK_LIMIT);
    assert.ok(progress.attackTick > 0, `seed ${seed}: no attack by tick ${SUPERIORITY_ATTACK_LIMIT}`);
    assert.ok(progress.attackUnits >= 4, `seed ${seed}: attack with ${progress.attackUnits} units`);
    assert.ok(progress.attackUnits < run.brains[0].profile.firstAttackSize, `seed ${seed}: attack waited for the attack size`);
  }
});

function ownCounts(world: World, player: number) {
  const counts = { completeBarracks: 0, completeFactories: 0, harvesters: 0, army: 0 };
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.owner[i] !== player) continue;
    const type = world.typeIndex[i];
    const complete = world.constructionLeft[i] === 0;
    if (type === BARRACKS && complete) counts.completeBarracks += 1;
    else if (type === FACTORY && complete) counts.completeFactories += 1;
    else if (type === HARVESTER) counts.harvesters += 1;
    else if (MATCH_UNIT_TYPES[type].weapon !== null) counts.army += 1;
  }
  return counts;
}

test('two players: only own entities in commands, no rejected command, and the match ends by elimination', () => {
  const run = startRun([21, 22]);
  advance(run, 54000);
  assert.ok(isMatchOver(run.world), `no winner at tick ${run.world.tick}`);
  assert.equal(run.world.defeated[0] + run.world.defeated[1], 1, 'exactly one player is defeated');
  assert.deepEqual([...run.world.rejected], [0, 0]);
});

test('structures keep a free ring of one tile and stay clear of resource nodes', () => {
  const run = startRun([5, null]);
  advance(run, 6000);
  const { world } = run;
  const { width, passable } = MAP.map;
  const footprints: { left: number; top: number; side: number }[] = [];
  for (let i = 0; i < world.highWater; i++) {
    const def = MATCH_UNIT_TYPES[world.typeIndex[i]];
    if (world.alive[i] !== 1 || world.owner[i] !== 0 || def.structure === undefined) continue;
    const side = def.structure.footprint;
    footprints.push({ left: (world.x[i] >> FP_SHIFT) - (side >> 1), top: (world.y[i] >> FP_SHIFT) - (side >> 1), side });
  }
  assert.ok(footprints.length >= 3, `only ${footprints.length} structures`);
  const built = footprints.slice(1); // the first is the headquarters of the setup
  for (const f of built) {
    for (let y = f.top - 1; y <= f.top + f.side; y++) {
      for (let x = f.left - 1; x <= f.left + f.side; x++) {
        const inFootprint = x >= f.left && x < f.left + f.side && y >= f.top && y < f.top + f.side;
        if (inFootprint) continue;
        assert.equal(passable[y * width + x], 1, `ring tile (${x}, ${y}) is impassable`);
        for (const other of footprints) {
          const covered = x >= other.left && x < other.left + other.side && y >= other.top && y < other.top + other.side;
          assert.ok(!covered, `ring tile (${x}, ${y}) is covered by another structure`);
        }
      }
    }
    for (const node of MAP.resources) {
      const near = node.tileX >= f.left - 3 && node.tileX < f.left + f.side + 3 && node.tileY >= f.top - 3 && node.tileY < f.top + f.side + 3;
      assert.ok(!near, `node (${node.tileX}, ${node.tileY}) within 3 tiles of a structure`);
    }
  }
});

test('point-symmetric starts give point-symmetric first sites for every structure of the build order', () => {
  const world = matchWorld();
  const roles = findRoles(MATCH_UNIT_TYPES, USA);
  const { width, height } = MAP.map;
  const blocked = new Uint8Array(width * height);
  const headquarters = [0, 1].map((player) => {
    for (let i = 0; i < world.highWater; i++) {
      if (world.alive[i] === 1 && world.owner[i] === player && world.typeIndex[i] === HEADQUARTERS) return i;
    }
    throw new Error(`player ${player} has no headquarters`);
  });
  for (const typeIndex of [BARRACKS, FACTORY]) {
    const side = roles.footprint[typeIndex];
    const [near, far] = [0, 1].map((player) => findSite(world, player, roles, typeIndex, headquarters[player], blocked));
    assert.notEqual(near, NO_SITE);
    const mirrored = (height - side - Math.floor(far / width)) * width + (width - side - (far % width));
    assert.equal(near, mirrored, `type ${typeIndex}: site (${near % width}, ${Math.floor(near / width)}) vs mirror of (${far % width}, ${Math.floor(far / width)})`);
  }
});

test('thinks every THINK_INTERVAL ticks, the first time at tick = player index', () => {
  const run = startRun([7, 8]);
  const thinkTicks: number[][] = [[], []];
  for (let tick = 0; tick < 200; tick++) {
    run.brains.forEach((brain, player) =>
      brain.think(run.world, (world, command) => {
        if (!thinkTicks[player].includes(world.tick)) thinkTicks[player].push(world.tick);
        run.recorders[player].issue(world, command);
      }),
    );
    step(run.world);
  }
  assert.equal(thinkTicks[0][0], 0);
  assert.equal(thinkTicks[1][0], 1);
  thinkTicks.forEach((ticks, player) => {
    for (const tick of ticks) assert.equal((tick - player) % THINK_INTERVAL, 0, `player ${player} acted at tick ${tick}`);
  });
});

test('createAiPlayer issues its commands to the world', () => {
  const world = matchWorld();
  const player = createAiPlayer({ player: 1, seed: 3, starts: STARTS, faction: USA });
  const { harvesterTarget } = createAiBrain({ player: 1, seed: 3, starts: STARTS, faction: USA }).profile;
  assert.equal(player.player, 1);
  for (let tick = 0; tick < 3; tick++) {
    player.think(world);
    step(world);
  }
  let barracks = 0;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === 1 && world.typeIndex[i] === BARRACKS) barracks += 1;
  }
  assert.equal(barracks, 1);
  // The first think (tick 1) places the barracks, then queues harvesters up to the target, as far as the credits go.
  const barracksCost = MATCH_UNIT_TYPES[BARRACKS].build!.cost;
  const harvesterCost = MATCH_UNIT_TYPES[HARVESTER].build!.cost;
  const affordable = Math.floor((MATCH_START.credits - barracksCost) / harvesterCost);
  const harvestersQueued = Math.min(harvesterTarget - MATCH_START.harvesterCount, affordable);
  const spent = barracksCost + harvestersQueued * harvesterCost;
  assert.equal(world.credits[1], MATCH_START.credits - spent);
  assert.equal(world.rejected[1], 0);
});

test('invalid use throws a clear error', () => {
  assert.throws(() => createAiPlayer({ player: -1, seed: 1, starts: STARTS, faction: USA }), /player must be a non-negative integer/);
  assert.throws(() => createAiPlayer({ player: 0, seed: 1.5, starts: STARTS, faction: USA }), /seed must be an unsigned 32-bit integer/);
  assert.throws(() => createAiPlayer({ player: 0, seed: 2 ** 32, starts: STARTS, faction: USA }), /seed must be an unsigned 32-bit integer/);
  assert.throws(() => createAiPlayer({ player: 2, seed: 1, starts: STARTS, faction: USA }).think(matchWorld()), /player 2 is not in a world of 2 players/);
  const player = createAiPlayer({ player: 0, seed: 1, starts: STARTS, faction: USA });
  const world = matchWorld();
  player.think(world);
  assert.throws(() => player.think(world), /think called twice at tick 0/);
  assert.throws(() => player.think(matchWorld()), /think called with a different world/);
});

// Slice 11 balance pass: an army that finds the enemy start empty searches on, through waypoints on rings around the
// start, nearest first, until it sees the last enemy building. Before, it waited at the start for good (a match of
// iraq against china, seed 6, ran for 2 hours with Iraq's last Infantry Camp at tile 6, 6, out of sight of its start).
test('an army that finds the enemy start empty searches on and destroys a building hidden out of sight of the start', () => {
  const world = createWorld({
    seed: 1,
    map: MAP.map,
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: [0, 1],
    resources: MAP.resources,
    startCredits: 0,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
  });
  const start = STARTS[0];
  const enemy = STARTS[1];
  spawnStructure(world, USA.startStructure, 0, start.tileX, start.tileY);
  // Player 1's only building: 3 x 3 tiles about 13 tiles from the centre of its start, beyond a tank's sight of 9.
  const hidden = spawnStructure(world, BARRACKS, 1, enemy.tileX + 10, enemy.tileY + 10);
  // Six tanks already at the enemy start; with no credits the army stops growing and attacks after ARMY_STALL_TICKS.
  for (let k = 0; k < 6; k++) {
    spawnUnit(world, matchTypeIndex('usa_strike_tank'), 0, (enemy.tileX + (k % 3)) * FP_ONE + HALF_TILE, (enemy.tileY - 2 - Math.floor(k / 3)) * FP_ONE + HALF_TILE);
  }
  updateVision(world);
  const run: Run = { world, brains: [createAiBrain({ player: 0, seed: 1, starts: STARTS, faction: USA })], recorders: [recorder(0)] };
  advance(run, 18_000);
  assert.equal(world.alive[hidden], 0, `the hidden building stands at tick ${world.tick}`);
  assert.ok(isMatchOver(world) && world.defeated[1] === 1, 'player 1 is defeated');
});
