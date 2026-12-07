// Match rules: start credits, resource nodes and the harvester cycle (match-spec sections 4.3,
// 4.6, 4.7, 4.10 and 4.11). Hand-made worlds; no dependency on src/data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  createWorld,
  hashWorld,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  type MapData,
  type ResourceNode,
  type SimConfig,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

const TILE = FP_ONE;
const HALF = FP_ONE >> 1;

const T_DEPOT = 0; // 2 x 2 drop-off
const T_YARD = 1; // 3 x 3, not a drop-off
const T_HARVESTER = 2; // capacity 100, gather 5 ticks, speed 128

// Private harvester states (src/sim/constants.ts).
const SEEK_WAIT = 2;
const TO_NODE = 3;
const GATHER = 4;
const RETURN_WAIT = 5;
const TO_DOCK = 6;
const COMMANDED = 7;

const UNIT_TYPES: readonly UnitTypeDef[] = [
  {
    id: 'depot',
    armorClass: 1,
    maxHp: 1000,
    radius: TILE,
    speed: 0,
    sight: 0,
    weapon: null,
    structure: { footprint: 2, dropOff: true, produces: [T_HARVESTER] },
    build: { cost: 300, ticks: 40, requires: [] },
  },
  {
    id: 'yard',
    armorClass: 1,
    maxHp: 500,
    radius: 3 * HALF,
    speed: 0,
    sight: 0,
    weapon: null,
    structure: { footprint: 3, dropOff: false, produces: [] },
  },
  {
    id: 'harvester',
    armorClass: 0,
    maxHp: 100,
    radius: TILE >> 2,
    speed: 128,
    sight: 0,
    weapon: null,
    harvester: { capacity: 100, gatherTicks: 5 },
    build: { cost: 50, ticks: 3, requires: [] },
  },
];

function openMap(width: number, height: number): MapData {
  return { width, height, passable: new Uint8Array(width * height).fill(1) };
}

function makeConfig(resources: ResourceNode[], extra: Partial<SimConfig> = {}): SimConfig {
  return {
    seed: 3,
    map: openMap(16, 8),
    unitTypes: UNIT_TYPES,
    armorTable: [[100, 50]],
    playerTeams: [0, 1],
    resources,
    ...extra,
  };
}

function centre(tile: number): number {
  return tile * TILE + HALF;
}

function harvestState(world: World, unit: number): number {
  return toState(world).harvestState[unit];
}

/** Steps until `done` holds after a step; returns the tick that step ran at. Fails after `limit` steps. */
function stepUntil(world: World, done: () => boolean, limit = 1000): number {
  for (let k = 0; k < limit; k++) {
    const tick = world.tick;
    step(world);
    if (done()) return tick;
  }
  throw new Error(`condition not reached within ${limit} ticks`);
}

/**
 * Depot at tiles (2..3, 2..3) with its centre at (3, 3) tiles; one node of `amount` at tile
 * (9, 3); one harvester of player 0 at the centre of tile (4, 3).
 */
function oneTripWorld(amount: number, extra: Partial<SimConfig> = {}): { world: World; harvester: number } {
  const world = createWorld(makeConfig([{ tileX: 9, tileY: 3, amount }], extra));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(4), centre(3));
  return { world, harvester };
}

// ------------------------------------------------------------ credits and nodes

test('every player starts with startCredits; absent means 0', () => {
  const funded = createWorld(makeConfig([], { startCredits: 2500 }));
  assert.deepEqual(Array.from(funded.credits), [2500, 2500]);
  const unfunded = createWorld(makeConfig([]));
  assert.deepEqual(Array.from(unfunded.credits), [0, 0]);
  assert.deepEqual(Array.from(unfunded.rejected), [0, 0]);
  assert.deepEqual(Array.from(unfunded.defeated), [0, 0]);
});

test('resource nodes are exposed as public arrays', () => {
  const world = createWorld(makeConfig([
    { tileX: 9, tileY: 3, amount: 250 },
    { tileX: 1, tileY: 6, amount: 7 },
  ]));
  assert.equal(world.resourceCount, 2);
  assert.deepEqual(Array.from(world.resourceTileX), [9, 1]);
  assert.deepEqual(Array.from(world.resourceTileY), [3, 6]);
  assert.deepEqual(Array.from(world.resourceAmount), [250, 7]);
});

test('a resource node blocks nothing: units walk across its tile', () => {
  const world = createWorld(makeConfig([{ tileX: 6, tileY: 3, amount: 10 }]));
  const harvester = spawnUnit(world, T_HARVESTER, 1, centre(6), centre(3));
  assert.equal(world.x[harvester], centre(6));
});

// ------------------------------------------------------------ the harvester cycle

test('one harvester trip: exact ticks of each state and exact credits', () => {
  const { world, harvester } = oneTripWorld(250);
  step(world);
  assert.equal(harvestState(world, harvester), TO_NODE, 'seeks at tick 0 and moves to the node');
  // 128 per tick from x = 4,608; the move ends at tick 32, within one tile of the node centre (9,728).
  const gatherStart = stepUntil(world, () => harvestState(world, harvester) === GATHER);
  assert.equal(gatherStart, 33);
  assert.equal(world.x[harvester], 8704);
  const filled = stepUntil(world, () => world.cargo[harvester] > 0);
  assert.equal(filled, 38, 'gathers for 5 ticks');
  assert.equal(world.cargo[harvester], 100);
  assert.deepEqual(Array.from(world.resourceAmount), [150]);
  assert.equal(harvestState(world, harvester), TO_DOCK);
  const state = toState(world);
  assert.deepEqual([state.goalX[harvester], state.goalY[harvester]], [centre(4), centre(3)], 'dock tile (4, 3) is nearest');
  assert.equal(state.harvestDock[harvester], 0);
  const unloaded = stepUntil(world, () => world.credits[0] > 0);
  // Dock tile (4, 3), centre 4,608: the move ends at tick 62 at x = 5,632; unload at tick 63.
  assert.equal(unloaded, 63);
  assert.equal(world.credits[0], 100);
  assert.equal(world.cargo[harvester], 0);
  assert.equal(harvestState(world, harvester), TO_NODE, 'seeks the node again at once');
  assert.equal(world.credits[1], 0);
});

test('a node runs empty: the last trip takes what is left and the harvester waits', () => {
  const { world, harvester } = oneTripWorld(250);
  stepUntil(world, () => world.credits[0] === 250, 2000);
  assert.deepEqual(Array.from(world.resourceAmount), [0]);
  assert.equal(world.cargo[harvester], 0);
  assert.equal(harvestState(world, harvester), SEEK_WAIT);
  // It tries again only on ticks where (index + tick) % 30 == 0.
  toState(world).resourceAmount[0] = 40;
  const retried = stepUntil(world, () => harvestState(world, harvester) !== SEEK_WAIT);
  assert.equal((harvester + retried) % 30, 0);
  assert.equal(harvestState(world, harvester), TO_NODE);
  stepUntil(world, () => world.credits[0] === 290, 2000);
});

test('a partial node: the harvester takes min(capacity - cargo, amount)', () => {
  const { world, harvester } = oneTripWorld(30);
  stepUntil(world, () => world.cargo[harvester] > 0);
  assert.equal(world.cargo[harvester], 30);
  assert.deepEqual(Array.from(world.resourceAmount), [0]);
  stepUntil(world, () => world.credits[0] > 0);
  assert.equal(world.credits[0], 30);
});

test('a node that is empty when the harvester arrives sends it to the next nearest node', () => {
  const world = createWorld(makeConfig([
    { tileX: 9, tileY: 3, amount: 500 },
    { tileX: 12, tileY: 6, amount: 500 },
  ]));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(4), centre(3));
  step(world);
  assert.equal(toState(world).harvestNode[harvester], 0);
  for (let t = 0; t < 10; t++) step(world);
  world.resourceAmount[0] = 0; // emptied by someone else while the harvester walks
  const switched = stepUntil(world, () => {
    assert.notEqual(harvestState(world, harvester), GATHER, 'no gather at an empty node');
    return toState(world).harvestNode[harvester] === 1;
  });
  // The move to node 0 ends at tick 32 (see the one-trip test); the switch happens in the next harvester step.
  assert.equal(switched, 33);
  assert.equal(harvestState(world, harvester), TO_NODE);
  stepUntil(world, () => world.credits[0] > 0, 2000);
  assert.equal(world.credits[0], 100);
  assert.deepEqual(Array.from(world.resourceAmount), [0, 400]);
});

test('the nearest node wins; equal distances go to the lower node index', () => {
  const world = createWorld(makeConfig([
    { tileX: 12, tileY: 3, amount: 10 },
    { tileX: 6, tileY: 1, amount: 10 },
    { tileX: 6, tileY: 5, amount: 10 },
  ]));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(6), centre(3));
  step(world);
  assert.equal(toState(world).harvestNode[harvester], 1);
});

test('a lost drop-off: the cargo is kept, the harvester waits, and unloads at a new complete drop-off', () => {
  const { world, harvester } = oneTripWorld(250, { startCredits: 1000 });
  spawnStructure(world, T_YARD, 0, 10, 4); // keeps player 0 from defeat
  stepUntil(world, () => harvestState(world, harvester) === TO_DOCK);
  world.hp[0] = 0; // the depot dies while the harvester carries 100
  step(world);
  assert.equal(world.alive[0], 0);
  stepUntil(world, () => harvestState(world, harvester) === RETURN_WAIT);
  assert.equal(world.cargo[harvester], 100);
  assert.equal(world.credits[0], 1000);
  issueCommand(world, { tick: world.tick, player: 0, seq: 0, type: 'build', typeIndex: T_DEPOT, tileX: 12, tileY: 1 });
  step(world);
  const depot = 0; // the freed index is reused
  assert.equal(world.constructionLeft[depot], 39);
  assert.equal(world.credits[0], 700);
  // A drop-off under construction is no drop-off: the harvester keeps waiting through retries.
  for (let t = 0; t < 38; t++) step(world);
  assert.equal(world.constructionLeft[depot], 1);
  assert.equal(harvestState(world, harvester), RETURN_WAIT);
  stepUntil(world, () => world.credits[0] > 700, 500);
  assert.equal(world.credits[0], 800);
  assert.equal(world.cargo[harvester], 0);
});

test('the dock tile is the free ring tile nearest to the harvester', () => {
  const world = createWorld(makeConfig([{ tileX: 3, tileY: 7, amount: 500 }]));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(1), centre(7));
  stepUntil(world, () => harvestState(world, harvester) === TO_DOCK);
  const state = toState(world);
  // It gathered at x = 2,560, one tile short of the node centre 3,584 (the order arrived there).
  // From (2,560, 7,680) the ring tile (2, 4) is straight up; (1, 4) and (3, 4) are farther.
  assert.equal(world.x[harvester], 2560, 'its first step toward the dock is straight up');
  assert.deepEqual([state.goalX[harvester], state.goalY[harvester]], [centre(2), centre(4)]);
});

test('a build that covers the dock tile sends the harvester to a new dock tile in the same tick', () => {
  // Tick order (section 4.9): the build in step 1 blocks the dock tile, step 3 clears the
  // order whose goal is now blocked, and step 4 sees the ended order at once: no unload (too
  // far), Seek with a full cargo, Return to the nearest free ring tile of the depot.
  const { world, harvester } = oneTripWorld(250, { startCredits: 1000 });
  stepUntil(world, () => harvestState(world, harvester) === TO_DOCK);
  const state = toState(world);
  assert.deepEqual([state.goalX[harvester], state.goalY[harvester]], [centre(4), centre(3)]);
  const x = world.x[harvester];
  assert.ok(x >= 8 * TILE, 'the harvester is still near the node, far from the new depot');
  issueCommand(world, { tick: world.tick, player: 0, seq: 0, type: 'build', typeIndex: T_DEPOT, tileX: 4, tileY: 2 });
  step(world);
  assert.equal(world.constructionLeft[2], 39, 'the new depot covers tiles (4..5, 2..3)');
  assert.equal(harvestState(world, harvester), TO_DOCK);
  assert.equal(state.harvestDock[harvester], 0, 'a depot under construction is no drop-off');
  // Free ring tiles of the old depot nearest to the harvester at y = 3,584: (4, 1) and (4, 4)
  // are 1 tile off its row; (4, 4) has the smaller vertical offset (1,024 vs 2,048).
  assert.deepEqual([state.goalX[harvester], state.goalY[harvester]], [centre(4), centre(4)]);
  assert.equal(world.cargo[harvester], 100);
  assert.equal(world.credits[0], 700);
});

test('Return picks the nearest own complete drop-off; equal distances go to the lower index', () => {
  const world = createWorld(makeConfig([]));
  spawnStructure(world, T_DEPOT, 0, 2, 2); // index 0, centre (3, 3) tiles
  spawnStructure(world, T_DEPOT, 0, 10, 2); // index 1, centre (11, 3) tiles
  const nearSecond = spawnUnit(world, T_HARVESTER, 0, centre(8), centre(5));
  const between = spawnUnit(world, T_HARVESTER, 0, 7 * TILE, centre(6)); // 4 tiles from both centres on x
  world.cargo[nearSecond] = 100;
  world.cargo[between] = 100;
  step(world);
  const state = toState(world);
  assert.equal(harvestState(world, nearSecond), TO_DOCK);
  assert.equal(state.harvestDock[nearSecond], 1, 'the nearer depot, although its index is higher');
  assert.equal(state.harvestDock[between], 0, 'a tie goes to the lower index');
});

test('Return never picks a drop-off of another player, even a nearer one', () => {
  const world = createWorld(makeConfig([]));
  spawnStructure(world, T_DEPOT, 0, 2, 2); // own, centre (3, 3) tiles
  spawnStructure(world, T_DEPOT, 1, 10, 2); // enemy, centre (11, 3) tiles
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(9), centre(5));
  world.cargo[harvester] = 100;
  step(world);
  assert.equal(toState(world).harvestDock[harvester], 0);
  stepUntil(world, () => world.cargo[harvester] === 0);
  assert.deepEqual(Array.from(world.credits), [100, 0]);
});

test('To node: a move that ends more than 1.5 tiles from the node goes back to Seek, not to Gather', () => {
  // The node at (12, 5) is walled in: the flow field has no path, so the move ends where the
  // harvester stands, far from the node, and the harvester seeks the same node again.
  const map = openMap(16, 8);
  for (let ty = 4; ty <= 6; ty++) {
    for (let tx = 11; tx <= 13; tx++) {
      if (tx !== 12 || ty !== 5) map.passable[ty * 16 + tx] = 0;
    }
  }
  const world = createWorld(makeConfig([{ tileX: 12, tileY: 5, amount: 500 }], { map }));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(4), centre(3));
  for (let t = 0; t < 100; t++) {
    step(world);
    assert.notEqual(harvestState(world, harvester), GATHER, `tick ${world.tick - 1}`);
  }
  assert.equal(harvestState(world, harvester), TO_NODE);
  assert.deepEqual(Array.from(world.resourceAmount), [500]);
  assert.equal(world.cargo[harvester], 0);
});

test('Gather takes capacity - cargo when the harvester already carries some cargo', () => {
  const { world, harvester } = oneTripWorld(250);
  world.cargo[harvester] = 40;
  stepUntil(world, () => harvestState(world, harvester) === TO_DOCK);
  assert.equal(world.cargo[harvester], 100);
  assert.deepEqual(Array.from(world.resourceAmount), [190]);
});

test('Gather from a node emptied meanwhile: cargo 0 goes to Seek, not to Return', () => {
  const { world, harvester } = oneTripWorld(250);
  const gatherStart = stepUntil(world, () => harvestState(world, harvester) === GATHER);
  world.resourceAmount[0] = 0;
  const left = stepUntil(world, () => harvestState(world, harvester) !== GATHER);
  assert.equal(left, gatherStart + 5, 'the timer of 5 ticks runs out');
  assert.equal(world.cargo[harvester], 0);
  assert.equal(harvestState(world, harvester), SEEK_WAIT, 'no node is left');
});

test('Return wait retries only when (index + tick) % 30 == 0', () => {
  const world = createWorld(makeConfig([{ tileX: 9, tileY: 3, amount: 500 }]));
  spawnStructure(world, T_YARD, 0, 10, 5); // keeps player 0 from defeat; not a drop-off
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(4), centre(3));
  world.cargo[harvester] = 100;
  step(world);
  assert.equal(harvestState(world, harvester), RETURN_WAIT);
  assert.equal(world.tick, 1);
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const retried = stepUntil(world, () => harvestState(world, harvester) !== RETURN_WAIT);
  assert.equal(retried, 29, `(${harvester} + 29) % 30 == 0; a depot was ready from tick 1`);
  assert.equal(harvestState(world, harvester), TO_DOCK);
});

test('a harvester with no free dock tile waits with its cargo', () => {
  const map = openMap(16, 8);
  for (let ty = 1; ty <= 4; ty++) {
    for (let tx = 1; tx <= 4; tx++) {
      if (tx === 1 || tx === 4 || ty === 1 || ty === 4) map.passable[ty * 16 + tx] = 0;
    }
  }
  const world = createWorld(makeConfig([{ tileX: 9, tileY: 3, amount: 500 }], { map }));
  spawnStructure(world, T_DEPOT, 0, 2, 2);
  const harvester = spawnUnit(world, T_HARVESTER, 0, centre(8), centre(6));
  world.cargo[harvester] = 100;
  step(world);
  assert.equal(harvestState(world, harvester), RETURN_WAIT, 'a full harvester returns; every ring tile is blocked');
  assert.equal(world.cargo[harvester], 100);
  assert.equal(toState(world).order[harvester], 0);
});

test('a trained harvester appears idle and starts its cycle in the same tick', () => {
  const world = createWorld(makeConfig([{ tileX: 9, tileY: 3, amount: 500 }], { startCredits: 100 }));
  const depot = spawnStructure(world, T_DEPOT, 0, 2, 2);
  issueCommand(world, { tick: 0, player: 0, seq: 0, type: 'train', structure: depot, typeIndex: T_HARVESTER });
  step(world);
  step(world);
  assert.equal(world.highWater, 1);
  step(world);
  const harvester = 1;
  assert.equal(world.typeIndex[harvester], T_HARVESTER);
  assert.equal(world.credits[0], 50);
  assert.equal(harvestState(world, harvester), TO_NODE);
});

test('a move command replaces the cycle; when it ends the harvester seeks again', () => {
  const { world, harvester } = oneTripWorld(250);
  stepUntil(world, () => harvestState(world, harvester) === GATHER);
  issueCommand(world, { tick: world.tick, player: 0, seq: 0, type: 'move', units: [harvester], x: centre(6), y: centre(6) });
  step(world);
  assert.equal(harvestState(world, harvester), COMMANDED);
  assert.equal(world.cargo[harvester], 0, 'the interrupted gather took nothing');
  stepUntil(world, () => toState(world).order[harvester] === 0);
  const dx = world.x[harvester] - centre(6);
  const dy = world.y[harvester] - centre(6);
  assert.ok(dx * dx + dy * dy <= TILE * TILE, 'the commanded move ended at its goal');
  assert.equal(harvestState(world, harvester), COMMANDED);
  step(world);
  assert.equal(harvestState(world, harvester), TO_NODE, 'seeks in the next harvester step');
});

test('a stop command ends the automatic order; the harvester seeks again in the same tick', () => {
  const { world, harvester } = oneTripWorld(250);
  for (let t = 0; t < 5; t++) step(world);
  issueCommand(world, { tick: world.tick, player: 0, seq: 0, type: 'stop', units: [harvester], x: 0, y: 0 });
  step(world);
  assert.equal(harvestState(world, harvester), TO_NODE);
  assert.equal(toState(world).harvestNode[harvester], 0);
});

// ------------------------------------------------------------ hash and determinism

test('the hash covers credits, cargo, node amounts and harvester state', () => {
  const { world, harvester } = oneTripWorld(250);
  stepUntil(world, () => harvestState(world, harvester) === GATHER);
  const state = toState(world);
  const original = hashWorld(world);
  const fields: [string, Int32Array | Uint8Array][] = [
    ['credits', state.credits],
    ['rejected', state.rejected],
    ['defeated', state.defeated],
    ['resourceAmount', state.resourceAmount],
  ];
  for (const [name, values] of fields) {
    values[0] ^= 1;
    assert.notEqual(hashWorld(world), original, name);
    values[0] ^= 1;
  }
  const perEntity: [string, Int32Array | Uint8Array][] = [
    ['cargo', state.cargo],
    ['harvestState', state.harvestState],
    ['harvestTimer', state.harvestTimer],
    ['harvestNode', state.harvestNode],
    ['harvestDock', state.harvestDock],
  ];
  for (const [name, values] of perEntity) {
    values[harvester] ^= 1;
    assert.notEqual(hashWorld(world), original, name);
    values[harvester] ^= 1;
  }
  assert.equal(hashWorld(world), original);
});

test('the same match world gives the same hash sequence', () => {
  const run = (): number[] => {
    const world = createWorld(makeConfig([{ tileX: 9, tileY: 3, amount: 450 }, { tileX: 12, tileY: 6, amount: 300 }]));
    spawnStructure(world, T_DEPOT, 0, 2, 2);
    spawnStructure(world, T_DEPOT, 1, 12, 1);
    spawnUnit(world, T_HARVESTER, 0, centre(4), centre(3));
    spawnUnit(world, T_HARVESTER, 0, centre(4), centre(4));
    spawnUnit(world, T_HARVESTER, 1, centre(11), centre(2));
    const hashes: number[] = [];
    for (let t = 0; t < 600; t++) {
      step(world);
      hashes.push(hashWorld(world));
    }
    hashes.push(world.credits[0], world.credits[1]);
    return hashes;
  };
  const first = run();
  assert.deepEqual(run(), first);
  assert.ok(first[600] > 0 && first[601] > 0, 'both players earned credits');
});

// ------------------------------------------------------------ validation (section 4.11)

test('createWorld rejects invalid resources and start credits', () => {
  const blockedMap = openMap(16, 8);
  blockedMap.passable[3 * 16 + 5] = 0;
  const many = Array.from({ length: 4097 }, (_, k) => ({ tileX: k % 16, tileY: Math.floor(k / 16) % 8, amount: 1 }));
  const cases: [string, SimConfig, RegExp][] = [
    ['node outside the map', makeConfig([{ tileX: 16, tileY: 0, amount: 1 }]), /tileX/],
    ['node at a negative row', makeConfig([{ tileX: 0, tileY: -1, amount: 1 }]), /tileY/],
    ['node on an impassable tile', makeConfig([{ tileX: 5, tileY: 3, amount: 1 }], { map: blockedMap }), /impassable/],
    ['amount 0', makeConfig([{ tileX: 1, tileY: 1, amount: 0 }]), /amount/],
    ['amount above 1,000,000,000', makeConfig([{ tileX: 1, tileY: 1, amount: 1000000001 }]), /amount/],
    ['two nodes on one tile', makeConfig([{ tileX: 1, tileY: 1, amount: 1 }, { tileX: 1, tileY: 1, amount: 2 }]), /shares/],
    ['4,097 nodes', makeConfig(many), /at most 4096/],
    ['startCredits -1', makeConfig([], { startCredits: -1 }), /startCredits/],
    ['startCredits above 1,000,000,000', makeConfig([], { startCredits: 1000000001 }), /startCredits/],
    ['startCredits not an integer', makeConfig([], { startCredits: 2.5 }), /startCredits/],
  ];
  for (const [reason, config, message] of cases) {
    assert.throws(() => createWorld(config), message, reason);
  }
  assert.doesNotThrow(() => createWorld(makeConfig([{ tileX: 1, tileY: 1, amount: 1000000000 }], { startCredits: 1000000000 })));
  const distinct = Array.from({ length: 4096 }, (_, k) => ({ tileX: k % 64, tileY: Math.floor(k / 64), amount: 1 }));
  assert.doesNotThrow(() => createWorld(makeConfig(distinct, { map: openMap(64, 64) })), '4,096 nodes are allowed');
});

test('the world keeps its own copy of the resources', () => {
  const resources = [{ tileX: 9, tileY: 3, amount: 250 }];
  const world = createWorld(makeConfig(resources));
  resources[0].amount = 1;
  assert.deepEqual(Array.from(world.resourceAmount), [250]);
  assert.equal(world.config.resources?.[0].amount, 250);
});
