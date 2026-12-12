// Match rules: blocked tiles, placement, flow fields after structures appear or die, range to
// the edge of a structure, construction progress, spawnStructure, type validation (match-spec
// sections 3, 4.1, 4.2, 4.4 and 4.11). Hand-made worlds; no dependency on src/data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  STATE_IDLE,
  canPlaceStructure,
  createWorld,
  hashWorld,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  type AnyCommand,
  type MapData,
  type SimConfig,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

const TILE = FP_ONE;
const HALF = FP_ONE >> 1;
const ARMOR_UNIT = 0;
const ARMOR_STRUCTURE = 1;

const T_DEPOT = 0; // 2 x 2, drop-off, no requirement
const T_YARD = 1; // 3 x 3, requires a depot
const T_TOWER = 2; // 1 x 1, armed, requires a yard
const T_SOLDIER = 3;
const T_RUNNER = 4; // unarmed, no build block

const SOLDIER_RANGE = 3 * TILE;
const SOLDIER_SIGHT = 6 * TILE;
const DEPOT_RADIUS = TILE;

function types(): UnitTypeDef[] {
  return [
    {
      id: 'depot',
      armorClass: ARMOR_STRUCTURE,
      maxHp: 1000,
      radius: DEPOT_RADIUS,
      speed: 0,
      sight: 0,
      weapon: null,
      structure: { footprint: 2, dropOff: true, produces: [T_SOLDIER] },
      build: { cost: 300, ticks: 10, requires: [] },
    },
    {
      id: 'yard',
      armorClass: ARMOR_STRUCTURE,
      maxHp: 500,
      radius: 3 * HALF,
      speed: 0,
      sight: 0,
      weapon: null,
      structure: { footprint: 3, dropOff: false, produces: [] },
      build: { cost: 200, ticks: 4, requires: [T_DEPOT] },
    },
    {
      id: 'tower',
      armorClass: ARMOR_STRUCTURE,
      maxHp: 400,
      radius: HALF,
      speed: 0,
      sight: 6 * TILE,
      weapon: { damage: 10, damageType: 0, targets: 3, range: 4 * TILE, cooldownTicks: 5 },
      structure: { footprint: 1, dropOff: false, produces: [] },
      build: { cost: 100, ticks: 3, requires: [T_YARD] },
    },
    {
      id: 'soldier',
      armorClass: ARMOR_UNIT,
      maxHp: 100,
      radius: TILE >> 2,
      speed: 64,
      sight: SOLDIER_SIGHT,
      weapon: { damage: 10, damageType: 0, targets: 3, range: SOLDIER_RANGE, cooldownTicks: 4 },
      build: { cost: 40, ticks: 2, requires: [] },
    },
    { id: 'runner', armorClass: ARMOR_UNIT, maxHp: 100, radius: TILE >> 2, speed: 128, sight: 0, weapon: null },
  ];
}

function openMap(width: number, height: number): MapData {
  return { width, height, passable: new Uint8Array(width * height).fill(1) };
}

function makeConfig(map: MapData, extra: Partial<SimConfig> = {}): SimConfig {
  return { seed: 7, map, unitTypes: types(), armorTable: [[100, 50]], playerTeams: [0, 1], ...extra };
}

function centre(tile: number): number {
  return tile * TILE + HALF;
}

function tileIndex(world: World, tileX: number, tileY: number): number {
  return tileY * world.config.map.width + tileX;
}

function command(world: World, fields: Record<string, unknown>): void {
  issueCommand(world, { tick: world.tick, ...fields } as AnyCommand);
}

function flowDirection(world: World, unit: number, tileX: number, tileY: number): number {
  const state = toState(world);
  return state.flow.directions[state.fieldSlot[unit]][tileIndex(world, tileX, tileY)];
}

function onFootprint(world: World, unit: number, tileX: number, tileY: number, side: number): boolean {
  const tx = world.x[unit] >> 10;
  const ty = world.y[unit] >> 10;
  return tx >= tileX && tx < tileX + side && ty >= tileY && ty < tileY + side;
}

// ------------------------------------------------------------ spawnStructure

test('spawnStructure places a complete structure at the centre of its footprint', () => {
  const world = createWorld(makeConfig(openMap(16, 16)));
  const depot = spawnStructure(world, T_DEPOT, 0, 2, 3);
  assert.equal(world.x[depot], 2 * TILE + 2 * HALF);
  assert.equal(world.y[depot], 3 * TILE + 2 * HALF);
  assert.equal(world.hp[depot], 1000);
  assert.equal(world.constructionLeft[depot], 0);
  assert.equal(world.owner[depot], 0);
  const yard = spawnStructure(world, T_YARD, 1, 8, 8);
  assert.equal(world.x[yard], 8 * TILE + 3 * HALF);
  assert.equal(world.y[yard], 8 * TILE + 3 * HALF);
});

test('spawnStructure throws for a type that is not a structure and for a footprint that is not free', () => {
  const map = openMap(16, 16);
  map.passable[5 * 16 + 12] = 0;
  const world = createWorld(makeConfig(map, { resources: [{ tileX: 9, tileY: 9, amount: 10 }] }));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  spawnUnit(world, T_RUNNER, 1, centre(6), centre(6));
  assert.throws(() => spawnStructure(world, T_SOLDIER, 0, 8, 2), /is not a structure/);
  assert.throws(() => spawnStructure(world, T_DEPOT, 0, 3, 3), /not free/, 'overlaps the first depot');
  assert.throws(() => spawnStructure(world, T_DEPOT, 0, 15, 4), /not free/, 'leaves the map on the right');
  assert.throws(() => spawnStructure(world, T_DEPOT, 0, -1, 4), /not free/, 'leaves the map on the left');
  assert.throws(() => spawnStructure(world, T_DEPOT, 0, 11, 4), /not free/, 'covers an impassable tile');
  assert.throws(() => spawnStructure(world, T_DEPOT, 0, 5, 5), /not free/, 'a unit centre is on it');
  assert.throws(() => spawnStructure(world, T_DEPOT, 0, 8, 8), /not free/, 'a resource node is on it');
  assert.throws(() => spawnStructure(world, T_DEPOT, 2, 8, 2), /owner/);
  // Build range and prerequisites do not apply to setup spawns.
  assert.doesNotThrow(() => spawnStructure(world, T_TOWER, 1, 14, 14));
});

test('spawnUnit throws for a structure type and on a tile covered by a structure', () => {
  const world = createWorld(makeConfig(openMap(16, 16)));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  assert.throws(() => spawnUnit(world, T_DEPOT, 0, centre(8), centre(8)), /is a structure/);
  for (const [tx, ty] of [[2, 2], [3, 2], [2, 3], [3, 3]]) {
    assert.throws(() => spawnUnit(world, T_RUNNER, 0, centre(tx), centre(ty)), /blocked/);
  }
  assert.doesNotThrow(() => spawnUnit(world, T_RUNNER, 0, centre(4), centre(3)));
  assert.doesNotThrow(() => spawnUnit(world, T_RUNNER, 0, centre(1), centre(1)));
});

// ------------------------------------------------------------ canPlaceStructure

test('canPlaceStructure checks map bounds, blocked tiles, unit centres and resource nodes', () => {
  const map = openMap(20, 20);
  map.passable[10 * 20 + 6] = 0;
  const world = createWorld(makeConfig(map, { resources: [{ tileX: 12, tileY: 12, amount: 5 }] }));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 5, 5), true);
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 3, 3), false, 'overlaps a structure');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 4, 2), true, 'touches a structure without overlap');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 5, 9), false, 'covers the impassable tile (6, 10)');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 11, 11), false, 'covers the node at (12, 12)');
  // Section 4.4 reads "no resource node is on a footprint tile" without an amount condition.
  world.resourceAmount[0] = 0;
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 11, 11), false, 'an empty node still blocks placement');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 19, 5), false, 'leaves the map');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, -1, 5), false, 'leaves the map');
  const runner = spawnUnit(world, T_RUNNER, 1, centre(8), centre(5));
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 7, 4), false, 'an enemy unit centre is on (8, 5)');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 9, 4), true);
  // A body that overlaps the footprint with its centre outside does not block placement.
  world.x[runner] = 9 * TILE - 1;
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 9, 4), true);
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 7, 4), false);
});

test('canPlaceStructure: the footprint centre must be within 14 tiles of a complete own structure', () => {
  const world = createWorld(makeConfig(openMap(40, 8)));
  spawnStructure(world, T_DEPOT, 0, 2, 2); // centre (3, 3) in tiles
  spawnStructure(world, T_DEPOT, 1, 30, 2);
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 16, 2), true, 'centre exactly 14 tiles away');
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 17, 2), false, 'centre 15 tiles away');
  assert.equal(canPlaceStructure(world, 1, T_DEPOT, 16, 2), true, 'player 1 measures from its own depot');
  assert.equal(canPlaceStructure(world, 1, T_DEPOT, 15, 2), false, 'player 1: 15 tiles');
  assert.throws(() => canPlaceStructure(world, 0, T_RUNNER, 5, 5), /is not a structure/);
  assert.throws(() => canPlaceStructure(world, 2, T_DEPOT, 5, 5), /player/);
  assert.throws(() => canPlaceStructure(world, 0, T_DEPOT, 1.5, 5), /tileX/);
});

test('canPlaceStructure: a structure under construction gives no build range', () => {
  const world = createWorld(makeConfig(openMap(40, 8), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  command(world, { player: 0, seq: 0, type: 'build', typeIndex: T_DEPOT, tileX: 14, tileY: 2 });
  step(world);
  const building = 1;
  assert.equal(world.constructionLeft[building], 9);
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 26, 2), false, '12 tiles from the building, 23 from the depot');
  for (let t = 0; t < 9; t++) step(world);
  assert.equal(world.constructionLeft[building], 0);
  assert.equal(canPlaceStructure(world, 0, T_DEPOT, 26, 2), true);
});

// ------------------------------------------------------------ blocked tiles and flow fields

test('a structure that appears blocks its tiles: flow fields are rebuilt and units go around it', () => {
  const world = createWorld(makeConfig(openMap(12, 6), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 0, 4);
  const runner = spawnUnit(world, T_RUNNER, 0, centre(1), centre(2));
  command(world, { player: 0, seq: 0, type: 'move', units: [runner], x: centre(10), y: centre(2) });
  step(world);
  assert.equal(flowDirection(world, runner, 4, 2), 0, 'straight along +x before the yard');
  command(world, { player: 0, seq: 1, type: 'build', typeIndex: T_YARD, tileX: 5, tileY: 1 });
  step(world);
  assert.equal(world.credits[0], 800);
  const direction = flowDirection(world, runner, 4, 2);
  assert.equal(direction, 2, 'turns to +y: the yard covers (5..7, 1..3); ties go to the lower direction');
  let arrived = false;
  for (let t = 0; t < 300 && !arrived; t++) {
    step(world);
    assert.equal(onFootprint(world, runner, 5, 1, 3), false, `tick ${world.tick}: never on the yard`);
    arrived = toState(world).order[runner] === 0;
  }
  assert.equal(arrived, true);
  const dx = world.x[runner] - centre(10);
  const dy = world.y[runner] - centre(2);
  assert.ok(dx * dx + dy * dy <= TILE * TILE, 'arrives within one tile of the goal');
});

test('an order whose goal tile becomes blocked is cleared in the same tick', () => {
  const world = createWorld(makeConfig(openMap(12, 6), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 0, 4);
  const runner = spawnUnit(world, T_RUNNER, 0, centre(1), centre(2));
  const other = spawnUnit(world, T_RUNNER, 0, centre(1), centre(0));
  command(world, { player: 0, seq: 0, type: 'move', units: [runner], x: centre(6), y: centre(2) });
  command(world, { player: 0, seq: 1, type: 'move', units: [other], x: centre(10), y: centre(0) });
  step(world);
  command(world, { player: 0, seq: 2, type: 'build', typeIndex: T_YARD, tileX: 5, tileY: 1 });
  const xBefore = world.x[runner];
  step(world);
  assert.equal(toState(world).order[runner], 0, 'goal (6, 2) is under the yard');
  assert.equal(world.state[runner], STATE_IDLE);
  assert.equal(world.x[runner], xBefore, 'the cleared order does not move the unit');
  assert.notEqual(toState(world).order[other], 0, 'an order whose goal stays free is kept');
});

test('an order whose goal tile becomes blocked on the edge of a footprint is cleared in the same tick', () => {
  // The goal (5, 2) is on the left edge of the yard, so other tiles still have a path to its
  // neighbours: only the rule of section 4.1 (not "no path" in movement) clears the order.
  const world = createWorld(makeConfig(openMap(12, 6), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 0, 4);
  const runner = spawnUnit(world, T_RUNNER, 0, centre(1), centre(2));
  command(world, { player: 0, seq: 0, type: 'move', units: [runner], x: centre(5), y: centre(2) });
  step(world);
  command(world, { player: 0, seq: 1, type: 'build', typeIndex: T_YARD, tileX: 5, tileY: 1 });
  const xBefore = world.x[runner];
  step(world);
  assert.equal(toState(world).order[runner], 0, 'goal (5, 2) is under the yard');
  assert.equal(world.state[runner], STATE_IDLE);
  assert.equal(world.x[runner], xBefore, 'the cleared order does not move the unit');
});

test('a structure that dies frees its tiles and the flow fields in use are rebuilt', () => {
  const world = createWorld(makeConfig(openMap(12, 6)));
  spawnStructure(world, T_DEPOT, 0, 0, 4);
  const yard = spawnStructure(world, T_YARD, 0, 5, 1);
  const runner = spawnUnit(world, T_RUNNER, 0, centre(1), centre(2));
  command(world, { player: 0, seq: 0, type: 'move', units: [runner], x: centre(10), y: centre(2) });
  step(world);
  assert.equal(flowDirection(world, runner, 4, 2), 2);
  world.hp[yard] = 0;
  step(world);
  assert.equal(world.alive[yard], 0);
  assert.equal(flowDirection(world, runner, 4, 2), 0, 'straight again');
  assert.doesNotThrow(() => spawnUnit(world, T_RUNNER, 1, centre(6), centre(2)), 'the tile is free again');
});

test('a write to config.map.passable from outside cannot change the tiles a dead structure frees', () => {
  const run = (tamper: boolean): number[] => {
    const world = createWorld(makeConfig(openMap(12, 6)));
    spawnStructure(world, T_DEPOT, 0, 0, 4);
    const yard = spawnStructure(world, T_YARD, 0, 5, 1);
    const runner = spawnUnit(world, T_RUNNER, 0, centre(1), centre(2));
    command(world, { player: 0, seq: 0, type: 'move', units: [runner], x: centre(10), y: centre(2) });
    step(world);
    // Object.freeze leaves the bytes of a typed array writable.
    if (tamper) world.config.map.passable[tileIndex(world, 5, 2)] = 0;
    world.hp[yard] = 0;
    const hashes: number[] = [];
    for (let t = 0; t < 60; t++) {
      step(world);
      hashes.push(hashWorld(world));
    }
    assert.doesNotThrow(() => spawnUnit(world, T_RUNNER, 1, centre(5), centre(2)), 'tile (5, 2) is free again');
    return hashes;
  };
  assert.deepEqual(run(true), run(false));
});

test('a structure never moves and is never pushed; unit commands ignore it', () => {
  const world = createWorld(makeConfig(openMap(12, 8)));
  const depot = spawnStructure(world, T_DEPOT, 0, 2, 2);
  // The runner's body overlaps the depot's body; its centre is on tile (4, 3), outside the footprint.
  const runner = spawnUnit(world, T_RUNNER, 0, 4 * TILE + 1, 3 * TILE);
  command(world, { player: 0, seq: 0, type: 'move', units: [depot], x: centre(9), y: centre(6) });
  for (let t = 0; t < 10; t++) step(world);
  assert.deepEqual([world.x[depot], world.y[depot]], [3 * TILE, 3 * TILE]);
  assert.deepEqual([world.x[runner], world.y[runner]], [4 * TILE + 1, 3 * TILE], 'no separation push either way');
  assert.equal(toState(world).order[depot], 0);
});

// ------------------------------------------------------------ range and sight to the edge

/** A world with an enemy depot at tiles (2..3, 2..3), centre (3, 3) in tiles, and one soldier. */
function soldierAndDepot(soldierX: number): { world: World; depot: number; soldier: number } {
  const world = createWorld(makeConfig(openMap(16, 8)));
  const depot = spawnStructure(world, T_DEPOT, 0, 2, 2);
  const soldier = spawnUnit(world, T_SOLDIER, 1, soldierX, 3 * TILE);
  return { world, depot, soldier };
}

test('range to a structure is measured to its edge: in range at range + radius', () => {
  const { world, depot, soldier } = soldierAndDepot(3 * TILE + SOLDIER_RANGE + DEPOT_RADIUS);
  // The soldier (index 1) searches on ticks where (1 + tick) % 8 == 0: tick 7.
  for (let t = 0; t < 7; t++) step(world);
  assert.equal(world.hp[depot], 1000);
  step(world);
  assert.equal(toState(world).target[soldier], depot);
  assert.equal(world.hp[depot], 995, '10 damage at 50 percent');
  assert.equal(world.x[soldier], 3 * TILE + SOLDIER_RANGE + DEPOT_RADIUS, 'fires without moving');
});

test('one unit beyond range + radius the soldier moves closer before it fires', () => {
  const start = 3 * TILE + SOLDIER_RANGE + DEPOT_RADIUS + 1;
  const { world, depot, soldier } = soldierAndDepot(start);
  for (let t = 0; t < 8; t++) step(world);
  assert.equal(toState(world).target[soldier], depot);
  assert.equal(world.hp[depot], 1000);
  assert.equal(world.x[soldier], start - 64);
  step(world);
  assert.equal(world.hp[depot], 995);
});

test('sight to a structure is measured to its edge', () => {
  const inSight = soldierAndDepot(3 * TILE + SOLDIER_SIGHT + DEPOT_RADIUS);
  for (let t = 0; t < 8; t++) step(inSight.world);
  assert.equal(toState(inSight.world).target[inSight.soldier], inSight.depot);
  const outOfSight = soldierAndDepot(3 * TILE + SOLDIER_SIGHT + DEPOT_RADIUS + 1);
  for (let t = 0; t < 16; t++) step(outOfSight.world);
  assert.equal(toState(outOfSight.world).target[outOfSight.soldier], -1);
  assert.equal(outOfSight.world.x[outOfSight.soldier], 3 * TILE + SOLDIER_SIGHT + DEPOT_RADIUS + 1);
});

test('the nearest target is chosen by centre distance, not edge distance', () => {
  const world = createWorld(makeConfig(openMap(16, 8)));
  spawnStructure(world, T_DEPOT, 0, 2, 2); // centre 2,500 from the soldier, edge 1,476
  const soldier = spawnUnit(world, T_SOLDIER, 1, 3 * TILE + 2500, 3 * TILE);
  const runner = spawnUnit(world, T_RUNNER, 0, 3 * TILE + 4500, 3 * TILE); // centre 2,000 from the soldier
  for (let t = 0; t < 8; t++) step(world); // the soldier (index 1) searches at tick 7
  assert.equal(toState(world).target[soldier], runner);
});

// ------------------------------------------------------------ construction

/** Player 0 owns a complete depot at (2, 2) and 1,000 credits; at tick 0 it orders a yard at (6, 2). */
function buildYard(): { world: World; yard: number } {
  const world = createWorld(makeConfig(openMap(16, 8), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  command(world, { player: 0, seq: 0, type: 'build', typeIndex: T_YARD, tileX: 6, tileY: 2 });
  return { world, yard: 1 };
}

test('construction: hit points grow from max(1, maxHp / 10) to maxHp exactly on completion', () => {
  const { world, yard } = buildYard();
  const history: [number, number][] = [];
  for (let t = 0; t < 5; t++) {
    step(world);
    history.push([world.constructionLeft[yard], world.hp[yard]]);
  }
  // maxHp 500, ticks 4: start 50, total gain after t ticks floor(450 t / 4).
  assert.deepEqual(history, [
    [3, 162],
    [2, 275],
    [1, 387],
    [0, 500],
    [0, 500],
  ]);
  assert.equal(world.credits[0], 800);
  assert.equal(world.x[yard], 6 * TILE + 3 * HALF);
});

test('construction: damage taken during construction stays', () => {
  const { world, yard } = buildYard();
  step(world);
  world.hp[yard] -= 30;
  for (let t = 0; t < 3; t++) step(world);
  assert.equal(world.constructionLeft[yard], 0);
  assert.equal(world.hp[yard], 470);
});

test('construction: start hit points are at least 1 and the gain is exact for every tick', () => {
  const unitTypes = types();
  unitTypes[T_YARD] = { ...unitTypes[T_YARD], maxHp: 7, build: { cost: 0, ticks: 3, requires: [T_DEPOT] } };
  const world = createWorld({ ...makeConfig(openMap(16, 8)), unitTypes });
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  command(world, { player: 0, seq: 0, type: 'build', typeIndex: T_YARD, tileX: 6, tileY: 2 });
  const hp: number[] = [];
  for (let t = 0; t < 3; t++) {
    step(world);
    hp.push(world.hp[1]);
  }
  // start 1, gain floor(6 t / 3): 2, 4, 6.
  assert.deepEqual(hp, [3, 5, 7]);
});

test('a structure under construction blocks its tiles and does not fire', () => {
  const world = createWorld(makeConfig(openMap(16, 8), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 0, 0);
  spawnStructure(world, T_YARD, 0, 0, 3);
  const runner = spawnUnit(world, T_RUNNER, 1, centre(9), centre(2));
  command(world, { player: 0, seq: 0, type: 'build', typeIndex: T_TOWER, tileX: 7, tileY: 2 });
  step(world);
  const tower = 3;
  assert.equal(world.constructionLeft[tower], 2);
  assert.throws(() => spawnUnit(world, T_RUNNER, 1, centre(7), centre(2)), /blocked/);
  step(world);
  step(world);
  assert.equal(world.constructionLeft[tower], 0);
  assert.equal(world.hp[runner], 100, 'no shot while under construction');
  assert.equal(toState(world).target[tower], -1);
  step(world);
  step(world);
  assert.equal(world.hp[runner], 100);
  step(world); // tick 5: (3 + 5) % 8 == 0, the tower acquires and fires
  assert.equal(toState(world).target[tower], runner);
  assert.equal(world.hp[runner], 90);
});

test('an enemy unit acquires and damages a structure under construction', () => {
  const world = createWorld(makeConfig(openMap(32, 8), { startCredits: 1000 }));
  spawnStructure(world, T_DEPOT, 0, 0, 0); // index 0, far out of the soldier's sight
  // In range of the new depot's edge: its centre is (13, 3) tiles, radius 1 tile.
  const soldier = spawnUnit(world, T_SOLDIER, 1, 13 * TILE + SOLDIER_RANGE + DEPOT_RADIUS, 3 * TILE);
  command(world, { player: 0, seq: 0, type: 'build', typeIndex: T_DEPOT, tileX: 12, tileY: 2 });
  const building = 2;
  // The soldier (index 1) searches on ticks where (1 + tick) % 8 == 0: tick 7.
  for (let t = 0; t < 7; t++) step(world);
  // maxHp 1,000, 10 ticks: start 100, gain floor(900 t / 10) after t ticks; t = 7 gives 730.
  assert.deepEqual([world.constructionLeft[building], world.hp[building]], [3, 730]);
  step(world);
  assert.equal(toState(world).target[soldier], building);
  assert.equal(world.constructionLeft[building], 2, 'still under construction when hit');
  assert.equal(world.hp[building], 100 + 720 - 5, '10 damage at 50 percent');
});

// ------------------------------------------------------------ validation (section 4.11)

function withType(index: number, change: Partial<UnitTypeDef>): SimConfig {
  const unitTypes = types();
  unitTypes[index] = { ...unitTypes[index], ...change };
  return { ...makeConfig(openMap(16, 16)), unitTypes };
}

test('createWorld accepts the structure test types', () => {
  assert.doesNotThrow(() => createWorld(makeConfig(openMap(16, 16))));
});

test('createWorld rejects invalid structure, harvester and build definitions', () => {
  const harvester = { capacity: 10, gatherTicks: 5 };
  const cases: [string, SimConfig, RegExp][] = [
    ['footprint 0', withType(T_TOWER, { structure: { footprint: 0, dropOff: false, produces: [] } }), /footprint/],
    ['footprint 9', withType(T_TOWER, { radius: 9 * HALF, structure: { footprint: 9, dropOff: false, produces: [] } }), /footprint/],
    ['footprint not an integer', withType(T_TOWER, { structure: { footprint: 1.5, dropOff: false, produces: [] } }), /footprint/],
    ['structure speed 1', withType(T_DEPOT, { speed: 1 }), /speed/],
    ['structure radius not footprint * 512', withType(T_DEPOT, { radius: 1000 }), /radius/],
    ['unit speed 0', withType(T_RUNNER, { speed: 0 }), /speed/],
    ['dropOff not a boolean', withType(T_DEPOT, { structure: { footprint: 2, dropOff: 1 as unknown as boolean, produces: [] } }), /dropOff/],
    ['harvester with a weapon', withType(T_SOLDIER, { harvester }), /no weapon/],
    ['harvester that is a structure', withType(T_DEPOT, { harvester }), /not a structure/],
    ['capacity 0', withType(T_RUNNER, { harvester: { capacity: 0, gatherTicks: 5 } }), /capacity/],
    ['gatherTicks 0', withType(T_RUNNER, { harvester: { capacity: 10, gatherTicks: 0 } }), /gatherTicks/],
    ['produces a structure', withType(T_DEPOT, { structure: { footprint: 2, dropOff: true, produces: [T_YARD] } }), /is a structure/],
    ['produces a type without build', withType(T_DEPOT, { structure: { footprint: 2, dropOff: true, produces: [T_RUNNER] } }), /no build block/],
    ['produces an unknown index', withType(T_DEPOT, { structure: { footprint: 2, dropOff: true, produces: [9] } }), /produces\[0\]/],
    ['produces a type twice', withType(T_DEPOT, { structure: { footprint: 2, dropOff: true, produces: [T_SOLDIER, T_SOLDIER] } }), /twice/],
    ['requires a unit type', withType(T_YARD, { build: { cost: 1, ticks: 1, requires: [T_SOLDIER] } }), /is not a structure/],
    ['requires an unknown index', withType(T_YARD, { build: { cost: 1, ticks: 1, requires: [-1] } }), /requires\[0\]/],
    ['cost -1', withType(T_YARD, { build: { cost: -1, ticks: 1, requires: [] } }), /cost/],
    ['cost 1,000,001', withType(T_YARD, { build: { cost: 1000001, ticks: 1, requires: [] } }), /cost/],
    ['ticks 0', withType(T_YARD, { build: { cost: 1, ticks: 0, requires: [] } }), /ticks/],
    ['ticks 100,001', withType(T_YARD, { build: { cost: 1, ticks: 100001, requires: [] } }), /ticks/],
    ['requires not an array', withType(T_YARD, { build: { cost: 1, ticks: 1, requires: 0 as unknown as number[] } }), /requires/],
  ];
  for (const [reason, config, message] of cases) {
    assert.throws(() => createWorld(config), message, reason);
  }
  assert.doesNotThrow(() => createWorld(withType(T_YARD, { build: { cost: 1000000, ticks: 100000, requires: [] } })));
  assert.doesNotThrow(() => createWorld(withType(T_TOWER, { radius: 8 * HALF, structure: { footprint: 8, dropOff: false, produces: [] } })));
});
