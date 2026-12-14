// Vision in the simulation, and a computer player that obeys it (milestone-1 section 3.8).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiBrain } from '../src/ai/index.ts';
import { MATCH_ARMOR_TABLE, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createMatch, type AiFactory } from '../src/match/match.ts';
import { KNOWN_STALLS } from './helpers/pairings.ts';
import {
  FP_ONE,
  VISION_LINGER_TICKS,
  VISION_REMEMBERED,
  VISION_SEEN,
  VISION_UNSEEN,
  createWorld,
  entitySerials,
  issueCommand,
  rememberedStructures,
  seesEntity,
  spawnStructure,
  spawnUnit,
  step,
  updateVision,
  visionAt,
  writeVision,
  type AnyCommand,
  type World,
} from '../src/sim/index.ts';

const HQ = matchTypeIndex('usa_headquarters'); // 4 x 4, sight 8 tiles + radius 2 tiles
const BARRACKS = matchTypeIndex('usa_training_ground'); // 3 x 3
const RIFLE = matchTypeIndex('usa_rifleman'); // sight 6 tiles
const SIDE = 40;
const HALF_TILE = FP_ONE >> 1;

/** An open 40 x 40 map with the match types; `teams` per player. */
function openWorld(teams: readonly number[] = [0, 1]): World {
  return createWorld({
    seed: 1,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: teams,
  });
}

function rifleAt(world: World, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(world, RIFLE, owner, tileX * FP_ONE + HALF_TILE, tileY * FP_ONE + HALF_TILE);
}

function vision(world: World, player: number, tileX: number, tileY: number): number {
  return visionAt(world, player, tileY * SIDE + tileX);
}

test('a unit sees the tiles whose centre is within its sight; nothing is seen before', () => {
  const world = openWorld();
  rifleAt(world, 0, 10, 10);
  assert.equal(vision(world, 0, 10, 10), VISION_UNSEEN, 'no vision before the first update');
  updateVision(world);
  assert.equal(vision(world, 0, 17, 10), VISION_SEEN, 'distance 7');
  assert.equal(vision(world, 0, 18, 10), VISION_UNSEEN, 'distance 8');
  assert.equal(vision(world, 0, 14, 15), VISION_SEEN, '4, 5: 41 <= 49');
  assert.equal(vision(world, 0, 15, 15), VISION_UNSEEN, '5, 5: 50 > 49');
  assert.equal(vision(world, 1, 10, 10), VISION_UNSEEN, 'another player sees nothing');
});

test('a complete structure sees sight + radius from its centre; one under construction sees nothing', () => {
  const world = openWorld();
  spawnStructure(world, HQ, 0, 4, 4); // centre (6, 6), reach 10 tiles
  updateVision(world);
  assert.equal(vision(world, 0, 15, 5), VISION_SEEN, '9.5, 0.5: 90.5 <= 100');
  assert.equal(vision(world, 0, 16, 5), VISION_UNSEEN);
  assert.equal(vision(world, 0, 12, 13), VISION_SEEN, '6.5, 7.5: 98.5 <= 100');
  assert.equal(vision(world, 0, 13, 13), VISION_UNSEEN, '7.5, 7.5: 112.5 > 100');

  const building = openWorld();
  const site = spawnStructure(building, HQ, 0, 4, 4);
  building.constructionLeft[site] = 100; // as placed by a build command
  updateVision(building);
  assert.equal(vision(building, 0, 6, 6), VISION_UNSEEN);
});

test(`a tile stays seen for ${VISION_LINGER_TICKS} ticks after its viewer leaves, then it is remembered`, () => {
  const world = openWorld();
  const rifle = rifleAt(world, 0, 5, 5);
  step(world);
  assert.equal(vision(world, 0, 5, 5), VISION_SEEN);
  world.hp[rifle] = 0; // the viewer leaves: it dies in the next step
  step(world);
  const leftAt = world.tick - 1;
  while (world.tick < leftAt + VISION_LINGER_TICKS) {
    step(world);
    assert.equal(vision(world, 0, 5, 5), VISION_SEEN, `tick ${world.tick}`);
  }
  step(world);
  assert.equal(vision(world, 0, 5, 5), VISION_REMEMBERED);
  assert.equal(vision(world, 0, 30, 30), VISION_UNSEEN);
  const all = new Uint8Array(2 * SIDE * SIDE);
  writeVision(world, all);
  assert.equal(all[5 * SIDE + 5], VISION_REMEMBERED);
  assert.equal(all[SIDE * SIDE + 5 * SIDE + 5], VISION_UNSEEN, 'player 1 never saw it');
});

test('an enemy structure is remembered as last seen until its tile is seen again; units are never remembered', () => {
  const world = openWorld();
  const scout = rifleAt(world, 0, 10, 11);
  const barracks = spawnStructure(world, BARRACKS, 1, 14, 10);
  // A harvester without resources stays where it is, and the rifle cannot reach it (range 5, sight 6).
  const enemyUnit = spawnUnit(world, matchTypeIndex('usa_cargo_hauler'), 1, 10 * FP_ONE + HALF_TILE, 17 * FP_ONE + HALF_TILE);
  updateVision(world);
  assert.equal(seesEntity(world, 0, barracks), true);
  assert.equal(seesEntity(world, 0, enemyUnit), true);
  assert.deepEqual(rememberedStructures(world, 0), [
    {
      entity: barracks,
      serial: entitySerials(world)[barracks],
      typeIndex: BARRACKS,
      owner: 1,
      x: 15 * FP_ONE + HALF_TILE,
      y: 11 * FP_ONE + HALF_TILE,
      hp: world.hp[barracks],
      constructionLeft: 0,
    },
  ]);
  assert.deepEqual(rememberedStructures(world, 1), [], 'player 1 has no enemy structure');

  // The scout dies; the barracks loses hit points unseen.
  world.hp[scout] = 0;
  for (let k = 0; k <= VISION_LINGER_TICKS + 1; k++) step(world);
  const lastSeenHp = world.hp[barracks]; // the scout shot it while it lived
  world.hp[barracks] -= 100;
  step(world);
  assert.equal(seesEntity(world, 0, barracks), false);
  assert.equal(seesEntity(world, 0, enemyUnit), false, 'a unit out of sight is not seen');
  const [memory] = rememberedStructures(world, 0);
  assert.equal(memory.hp, lastSeenHp, 'the memory keeps the last known hit points');

  // The barracks dies unseen: still remembered. Seen again: forgotten.
  world.hp[barracks] = 0;
  step(world);
  assert.equal(world.alive[barracks], 0);
  assert.equal(rememberedStructures(world, 0).length, 1);
  rifleAt(world, 0, 13, 9);
  step(world);
  assert.deepEqual(rememberedStructures(world, 0), []);
});

test('allies see each other; their structures are never remembered', () => {
  const world = openWorld([0, 0]);
  rifleAt(world, 0, 10, 10);
  const allied = spawnStructure(world, BARRACKS, 1, 14, 10);
  updateVision(world);
  assert.equal(seesEntity(world, 0, allied), true);
  assert.deepEqual(rememberedStructures(world, 0), []);
});

test('entity serials count the uses of an index', () => {
  const world = openWorld();
  const rifle = rifleAt(world, 0, 10, 10);
  assert.equal(entitySerials(world)[rifle], 1);
  world.hp[rifle] = 0;
  step(world);
  assert.equal(rifleAt(world, 0, 20, 20), rifle, 'the freed index is reused');
  assert.equal(entitySerials(world)[rifle], 2);
});

test('queries check their arguments', () => {
  const world = openWorld();
  assert.throws(() => visionAt(world, 2, 0), /visionAt player/);
  assert.throws(() => visionAt(world, 0, SIDE * SIDE), /visionAt tile/);
  assert.throws(() => seesEntity(world, 0, 0), /not alive/);
  assert.throws(() => rememberedStructures(world, -1), /rememberedStructures player/);
  assert.throws(() => writeVision(world, new Uint8Array(3)), /writeVision/);
});

// ---- The computer player reads enemies only through its own vision (rule 1) ----

type StartPoint = { x: number; y: number };

/** Centres of the start headquarters: public map data, like the map itself. */
function startPoints(map: ReturnType<typeof readMap>): StartPoint[] {
  const half = (MATCH_UNIT_TYPES[HQ].structure!.footprint * FP_ONE) >> 1;
  return map.players.map(({ tileX, tileY }) => ({ x: tileX * FP_ONE + half, y: tileY * FP_ONE + half }));
}

/**
 * Null when the move or attack-move of `player` names no enemy entity that the player neither
 * sees nor remembers; else what it names. A target names an entity when it is the entity's
 * exact position: that is how the computer player aims at a structure or a threat.
 */
function unknownTarget(world: World, player: number, starts: readonly StartPoint[], command: AnyCommand): string | null {
  if (command.type === 'fire') return unknownFireTarget(world, player, command);
  if (command.type !== 'move' && command.type !== 'attackMove') return null;
  if (starts.some((start) => start.x === command.x && start.y === command.y)) return null; // public map data
  if (rememberedStructures(world, player).some((memory) => memory.x === command.x && memory.y === command.y)) return null;
  const teams = world.config.playerTeams;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || teams[world.owner[i]] === teams[player]) continue;
    if (world.x[i] !== command.x || world.y[i] !== command.y) continue;
    const structure = world.config.unitTypes[world.typeIndex[i]].structure !== undefined;
    if (structure || !seesEntity(world, player, i)) {
      return `tick ${world.tick}: player ${player} sends units to ${structure ? 'structure' : 'unit'} ${i}, which it does not ${structure ? 'remember' : 'see'}`;
    }
  }
  return null;
}

/**
 * A superweapon (milestone-1 section 3.6) aims at an own structure (the Reserve Depot), the
 * position of a structure the player remembers, or a unit it sees now; else the fault.
 */
function unknownFireTarget(world: World, player: number, command: { x: number; y: number }): string | null {
  if (rememberedStructures(world, player).some((memory) => memory.x === command.x && memory.y === command.y)) return null;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.x[i] !== command.x || world.y[i] !== command.y) continue;
    if (world.owner[i] === player || seesEntity(world, player, i)) return null;
  }
  return `tick ${world.tick}: player ${player} fires at (${command.x}, ${command.y}), which it neither sees nor remembers`;
}

/** Computer players whose every command is checked by unknownTarget before it is issued. */
function checkedPlayers(faults: string[], targets: { count: number }, starts: readonly StartPoint[]): AiFactory {
  return (options) => {
    const brain = createAiBrain(options);
    return {
      player: options.player,
      think: (world) =>
        brain.think(world, (w, command) => {
          if (command.type === 'move' || command.type === 'attackMove') targets.count += 1;
          const fault = unknownTarget(w, options.player, starts, command);
          if (fault !== null) faults.push(fault);
          issueCommand(w, command);
        }),
    };
  };
}

const MAPS_DIR = join(import.meta.dirname, '..', 'maps');
const readMap = (name: string) => parseMapFile(JSON.parse(readFileSync(join(MAPS_DIR, name, 'map.json'), 'utf8')));
// 90 minutes of game time (30 before the slice 11 balance pass made matches longer).
const MAX_TICKS = 162_000;

// The default run checks 10 spike-crossing and 2 Paris seeds, to keep the suite fast. RTS_FULL_AI_SEEDS=1 runs the
// full check of milestone-1 slice 1: 50 and 5 seeds (about 50 s):
//   RTS_FULL_AI_SEEDS=1 node --test test/vision.test.ts
const FULL = process.env.RTS_FULL_AI_SEEDS === '1';
for (const [mapName, seeds] of [
  ['spike-crossing', FULL ? 50 : 10],
  ['paris', FULL ? 5 : 2],
] as const) {
  test(`${mapName}, seeds 1 to ${seeds}: no command names an unseen target, and every match ends by elimination`, () => {
    const map = readMap(mapName);
    for (let seed = 1; seed <= seeds; seed++) {
      const faults: string[] = [];
      const targets = { count: 0 };
      const match = createMatch({ seed, map, maxTicks: MAX_TICKS }, checkedPlayers(faults, targets, startPoints(map)));
      while (!match.over) match.step();
      assert.deepEqual(faults.slice(0, 3), [], `seed ${seed}`);
      assert.ok(targets.count > 0, `seed ${seed}: no move or attack-move to check`);
      // A match without factions named is usa against usa; the known stalls of test/helpers/pairings.ts may run out.
      if (mapName === 'spike-crossing' && KNOWN_STALLS.has(`usa usa ${seed}`)) continue;
      assert.equal(match.result().reason, 'elimination', `seed ${seed} ended by ${match.result().reason} at tick ${match.world.tick}`);
    }
  });
}
