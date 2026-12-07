import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  STATE_ATTACKING,
  STATE_IDLE,
  STATE_MOVING,
  countAlive,
  createWorld,
  hashWorld,
  issueCommand,
  spawnUnit,
  step,
  type Command,
  type SimConfig,
  type World,
} from '../src/sim/index.ts';
import {
  GUNNER_COOLDOWN_TICKS,
  TEST_ARMOR_TABLE,
  TYPE_FRAGILE,
  TYPE_GUNNER,
  TYPE_ROCKETEER,
  TYPE_RUNNER,
  TYPE_TARGET_BUNKER,
  TYPE_TARGET_HEAVY,
  TYPE_TARGET_INFANTRY,
  TYPE_TARGET_LIGHT,
  blockTile,
  isPassableTile,
  openMap,
  testConfig,
  tileCenter,
  tileOf,
  wallWithGap,
} from './helpers/tiny-world.ts';
import { toState } from '../src/sim/world.ts';

const ANGLE_PLUS_Y = 256;

function spawnAtTile(world: World, typeIndex: number, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(world, typeIndex, owner, tileCenter(tileX), tileCenter(tileY));
}

function command(world: World, fields: Omit<Command, 'tick'> & { tick?: number }): void {
  issueCommand(world, { tick: world.tick, ...fields });
}

function moveToTile(world: World, player: number, seq: number, units: readonly number[], tileX: number, tileY: number): void {
  command(world, { player, seq, type: 'move', units, x: tileCenter(tileX), y: tileCenter(tileY) });
}

/** Steps `ticks` times and returns the hit points of `unit` after each step. */
function hpAfterEachStep(world: World, unit: number, ticks: number): number[] {
  const history: number[] = [];
  for (let i = 0; i < ticks; i++) {
    step(world);
    history.push(world.hp[unit]);
  }
  return history;
}

function liveIndices(world: World): number[] {
  const indices: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1) indices.push(i);
  }
  return indices;
}

function assertNoLiveUnitOnBlockedTile(world: World): void {
  const map = world.config.map;
  for (const i of liveIndices(world)) {
    const tileX = tileOf(world.x[i]);
    const tileY = tileOf(world.y[i]);
    assert.ok(
      isPassableTile(map, tileX, tileY),
      `tick ${world.tick}: unit ${i} is on tile (${tileX}, ${tileY}), which is impassable or outside the map`,
    );
  }
}

// ---------------------------------------------------------------- combat

const DAMAGE_CASES = [
  // attacker, target, expected damage per hit = max(1, trunc(7 * percent / 100))
  { name: 'bullet vs infantry 100%', attacker: TYPE_GUNNER, target: TYPE_TARGET_INFANTRY, expected: 7 },
  { name: 'bullet vs light 50% truncates 3.5', attacker: TYPE_GUNNER, target: TYPE_TARGET_LIGHT, expected: 3 },
  { name: 'bullet vs heavy 150% truncates 10.5', attacker: TYPE_GUNNER, target: TYPE_TARGET_HEAVY, expected: 10 },
  { name: 'bullet vs bunker 10% gives the minimum 1', attacker: TYPE_GUNNER, target: TYPE_TARGET_BUNKER, expected: 1 },
  { name: 'rocket vs infantry 200%', attacker: TYPE_ROCKETEER, target: TYPE_TARGET_INFANTRY, expected: 14 },
  { name: 'rocket vs light 100%', attacker: TYPE_ROCKETEER, target: TYPE_TARGET_LIGHT, expected: 7 },
  { name: 'rocket vs heavy 25% truncates 1.75', attacker: TYPE_ROCKETEER, target: TYPE_TARGET_HEAVY, expected: 1 },
  { name: 'rocket vs bunker 5% gives the minimum 1', attacker: TYPE_ROCKETEER, target: TYPE_TARGET_BUNKER, expected: 1 },
] as const;

for (const damageCase of DAMAGE_CASES) {
  test(`damage uses the armor table: ${damageCase.name}`, () => {
    const world = createWorld(testConfig(openMap(16, 16)));
    const attacker = spawnAtTile(world, damageCase.attacker, 0, 4, 4);
    const target = spawnAtTile(world, damageCase.target, 1, 4, 6);
    const startHp = world.hp[target];

    const history = hpAfterEachStep(world, target, 30);

    const hitTicks: number[] = [];
    let previousHp = startHp;
    history.forEach((hp, tick) => {
      if (hp !== previousHp) {
        assert.equal(previousHp - hp, damageCase.expected, `damage of the hit at tick ${tick}`);
        hitTicks.push(tick);
      }
      previousHp = hp;
    });
    assert.ok(hitTicks.length >= 5, `expected at least 5 hits in 30 ticks, got ${hitTicks.length}`);
    for (let i = 1; i < hitTicks.length; i++) {
      assert.equal(hitTicks[i] - hitTicks[i - 1], GUNNER_COOLDOWN_TICKS, 'ticks between two shots');
    }
    assert.equal(world.state[attacker], STATE_ATTACKING);
    assert.equal(world.facing[attacker], ANGLE_PLUS_Y, 'attacker faces its target at +y');
    assert.equal(world.x[attacker], tileCenter(4), 'attacker in range does not move');
    assert.equal(world.y[attacker], tileCenter(4), 'attacker in range does not move');
  });
}

test('a unit with no weapon never fires', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  const a = spawnAtTile(world, TYPE_TARGET_INFANTRY, 0, 4, 4);
  const b = spawnAtTile(world, TYPE_TARGET_LIGHT, 1, 5, 4);
  for (let i = 0; i < 48; i++) {
    step(world);
    assert.notEqual(world.state[a], STATE_ATTACKING);
    assert.notEqual(world.state[b], STATE_ATTACKING);
  }
  assert.equal(world.hp[a], 1000);
  assert.equal(world.hp[b], 1000);
});

test('allies on the same team do not attack each other', () => {
  const layout = (playerTeams: readonly number[]): { world: World; gunner: number; ally: number; own: number } => {
    const world = createWorld(testConfig(openMap(16, 16), playerTeams));
    const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 4);
    const ally = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 4, 6);
    const own = spawnAtTile(world, TYPE_TARGET_INFANTRY, 0, 6, 4);
    return { world, gunner, ally, own };
  };

  const allied = layout([0, 0]);
  for (let i = 0; i < 48; i++) {
    step(allied.world);
    assert.notEqual(allied.world.state[allied.gunner], STATE_ATTACKING);
  }
  assert.equal(allied.world.hp[allied.ally], 1000, 'unit of an allied player is not hit');
  assert.equal(allied.world.hp[allied.own], 1000, 'unit of the same player is not hit');

  // Control: the same layout with player 1 on another team is a fight.
  const enemies = layout([0, 1]);
  hpAfterEachStep(enemies.world, enemies.ally, 48);
  assert.ok(enemies.world.hp[enemies.ally] < 1000, 'unit of an enemy team is hit');
  assert.equal(enemies.world.hp[enemies.own], 1000);
});

// ---------------------------------------------------------------- acquisition

test('the nearest enemy inside sight is chosen', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 8, 8);
  const far = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 11, 8); // 3 tiles
  const near = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 8, 10); // 2 tiles
  hpAfterEachStep(world, near, 24);
  assert.ok(world.hp[near] < 1000, 'nearest enemy is hit');
  assert.equal(world.hp[far], 1000, 'farther enemy is not hit');
  assert.equal(world.state[gunner], STATE_ATTACKING);
});

for (const lowerIndexSide of ['left', 'right'] as const) {
  test(`ties in distance go to the lower index (lower index on the ${lowerIndexSide})`, () => {
    const world = createWorld(testConfig(openMap(16, 16)));
    spawnAtTile(world, TYPE_GUNNER, 0, 8, 8);
    const [firstTile, secondTile] = lowerIndexSide === 'left' ? [6, 10] : [10, 6];
    const lower = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, firstTile, 8);
    const higher = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, secondTile, 8);
    assert.ok(lower < higher);
    hpAfterEachStep(world, lower, 24);
    assert.ok(world.hp[lower] < 1000, 'enemy with the lower index is hit');
    assert.equal(world.hp[higher], 1000, 'enemy with the higher index is not hit');
  });
}

test('an enemy outside sight is not acquired', () => {
  const world = createWorld(testConfig(openMap(24, 16)));
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 8);
  const enemy = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 12, 8); // 8 tiles, sight is 6
  hpAfterEachStep(world, enemy, 48);
  assert.equal(world.hp[enemy], 1000);
  assert.equal(world.state[gunner], STATE_IDLE);
});

test('a unit on a move order does not acquire targets; on attackMove it does', () => {
  const run = (type: 'move' | 'attackMove'): { world: World; gunner: number; enemy: number } => {
    const world = createWorld(testConfig(openMap(64, 16)));
    const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 8);
    const enemy = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 4, 10);
    command(world, { player: 0, seq: 0, type, units: [gunner], x: tileCenter(60), y: tileCenter(8) });
    return { world, gunner, enemy };
  };

  const moving = run('move');
  for (let i = 0; i < 24; i++) {
    step(moving.world);
    assert.equal(moving.world.state[moving.gunner], STATE_MOVING, `tick ${moving.world.tick}`);
  }
  assert.equal(moving.world.hp[moving.enemy], 1000, 'enemy in range is ignored on a move order');
  // 24 ticks at speed 64 is 1.5 tiles: the enemy stayed inside weapon range the whole time.
  assert.ok(moving.world.x[moving.gunner] > tileCenter(4), 'gunner kept moving');

  const attackMoving = run('attackMove');
  hpAfterEachStep(attackMoving.world, attackMoving.enemy, 24);
  assert.ok(attackMoving.world.hp[attackMoving.enemy] < 1000, 'enemy in range is attacked on attackMove');
  assert.equal(attackMoving.world.state[attackMoving.gunner], STATE_ATTACKING);
});

// ---------------------------------------------------------------- deaths

test('a dead unit is removed and the most recently freed index is reused', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  spawnAtTile(world, TYPE_GUNNER, 0, 4, 4);
  const near = spawnAtTile(world, TYPE_FRAGILE, 1, 4, 6); // 2 tiles: dies first
  const far = spawnAtTile(world, TYPE_FRAGILE, 1, 7, 4); // 3 tiles: dies second
  const highWaterBefore = world.highWater;
  assert.equal(highWaterBefore, 3);

  const deathTick = new Map<number, number>();
  for (let i = 0; i < 100 && countAlive(world, 1) > 0; i++) {
    step(world);
    for (const unit of [near, far]) {
      if (world.hp[unit] <= 0 || world.alive[unit] === 0) {
        assert.equal(world.alive[unit], 0, `unit ${unit} with hp ${world.hp[unit]} must be removed in the same tick`);
        if (!deathTick.has(unit)) deathTick.set(unit, world.tick);
      }
    }
  }
  assert.equal(countAlive(world, 1), 0, 'both fragile units died within 100 ticks');
  assert.equal(countAlive(world, 0), 1);
  assert.ok(deathTick.get(near)! < deathTick.get(far)!, 'the nearer unit died first');

  assert.equal(spawnAtTile(world, TYPE_RUNNER, 0, 10, 10), far, 'last freed index is reused first');
  assert.equal(spawnAtTile(world, TYPE_RUNNER, 0, 11, 10), near, 'then the one freed before it');
  assert.equal(world.highWater, highWaterBefore, 'reuse does not raise highWater');
  assert.equal(spawnAtTile(world, TYPE_RUNNER, 0, 12, 10), highWaterBefore, 'then a fresh index');
  assert.equal(world.highWater, highWaterBefore + 1);
  assert.equal(world.alive[far], 1);
  assert.equal(world.hp[far], 100, 'reused index gets the hit points of the new type');
  assert.equal(world.typeIndex[far], TYPE_RUNNER);
});

// ---------------------------------------------------------------- commands

test('a command in the past throws; a command for the current tick does not', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  const unit = spawnAtTile(world, TYPE_RUNNER, 0, 2, 2);
  step(world);
  step(world);
  assert.equal(world.tick, 2);
  assert.throws(
    () => issueCommand(world, { tick: 1, player: 0, seq: 0, type: 'move', units: [unit], x: 0, y: 0 }),
    Error,
  );
  assert.doesNotThrow(() =>
    issueCommand(world, { tick: 2, player: 0, seq: 1, type: 'move', units: [unit], x: tileCenter(8), y: tileCenter(8) }),
  );
});

test('issueCommand rejects an unknown player, an unknown command type and a unit index out of capacity', () => {
  const world = createWorld({ ...testConfig(openMap(16, 16)), maxEntities: 16 });
  const unit = spawnAtTile(world, TYPE_RUNNER, 0, 2, 2);
  const valid: Command = { tick: 0, player: 0, seq: 0, type: 'move', units: [unit], x: tileCenter(8), y: tileCenter(8) };
  assert.throws(() => issueCommand(world, { ...valid, player: 2 }), Error);
  assert.throws(() => issueCommand(world, { ...valid, type: 'teleport' as Command['type'] }), Error);
  assert.throws(() => issueCommand(world, { ...valid, units: [16] }), Error);
  assert.doesNotThrow(() => issueCommand(world, valid));
});

test('stop clears the order and the unit stays where it is', () => {
  const world = createWorld(testConfig(openMap(32, 16)));
  const unit = spawnAtTile(world, TYPE_RUNNER, 0, 2, 8);
  moveToTile(world, 0, 0, [unit], 28, 8);
  for (let i = 0; i < 5; i++) step(world);
  assert.equal(world.state[unit], STATE_MOVING);
  assert.ok(world.x[unit] > tileCenter(2), 'unit moved before the stop');

  command(world, { player: 0, seq: 1, type: 'stop', units: [unit], x: 0, y: 0 });
  step(world);
  assert.equal(world.state[unit], STATE_IDLE);
  const stoppedX = world.x[unit];
  const stoppedY = world.y[unit];
  for (let i = 0; i < 30; i++) {
    step(world);
    assert.equal(world.state[unit], STATE_IDLE);
  }
  assert.equal(world.x[unit], stoppedX);
  assert.equal(world.y[unit], stoppedY);
});

test('commands ignore units of another player', () => {
  const world = createWorld(testConfig(openMap(32, 16)));
  const foreign = spawnAtTile(world, TYPE_RUNNER, 1, 2, 8);
  moveToTile(world, 0, 0, [foreign], 28, 8);
  for (let i = 0; i < 10; i++) step(world);
  assert.equal(world.state[foreign], STATE_IDLE);
  assert.equal(world.x[foreign], tileCenter(2));
});

// ---------------------------------------------------------------- movement

test('a unit never enters an impassable tile', () => {
  const map = openMap(32, 24);
  wallWithGap(map, 16, 10, 12);
  for (const [x, y] of [[8, 5], [9, 5], [10, 5], [10, 6], [20, 15], [21, 15], [22, 16], [12, 9], [12, 13], [24, 12]]) {
    blockTile(map, x, y);
  }
  const world = createWorld(testConfig(map));
  const units: number[] = [];
  for (let y = 8; y <= 11; y++) {
    for (let x = 3; x <= 5; x++) units.push(spawnAtTile(world, TYPE_RUNNER, 0, x, y));
  }
  const start = units.map((u) => [world.x[u], world.y[u]]);
  moveToTile(world, 0, 0, units, 27, 12);

  for (let i = 0; i < 600; i++) {
    step(world);
    assertNoLiveUnitOnBlockedTile(world);
  }
  units.forEach((u, k) => {
    assert.ok(tileOf(world.x[u]) > 16, `unit ${u} crossed the wall through the gap (tile x ${tileOf(world.x[u])})`);
    assert.notDeepEqual([world.x[u], world.y[u]], start[k]);
  });
});

test('a unit reaches a goal behind a wall with a gap', () => {
  const map = openMap(16, 16);
  wallWithGap(map, 8, 2, 3);
  const world = createWorld(testConfig(map));
  const unit = spawnAtTile(world, TYPE_RUNNER, 0, 3, 12);
  const goalX = tileCenter(12);
  const goalY = tileCenter(12);
  issueCommand(world, { tick: 0, player: 0, seq: 0, type: 'move', units: [unit], x: goalX, y: goalY });

  let ticks = 0;
  do {
    step(world);
    assertNoLiveUnitOnBlockedTile(world);
    ticks++;
  } while (world.state[unit] !== STATE_IDLE && ticks < 1000);

  assert.equal(world.state[unit], STATE_IDLE, 'unit arrived and its order was cleared');
  const dx = Math.abs(world.x[unit] - goalX);
  const dy = Math.abs(world.y[unit] - goalY);
  assert.ok(Math.max(dx, dy) <= FP_ONE, `unit is within one tile of the goal (dx ${dx}, dy ${dy})`);
  // Straight-line cost is about 9 tiles; the detour through the gap is about 21 tiles at 1/8 tile per tick.
  assert.ok(ticks >= 9 * 8, `arrival after ${ticks} ticks is faster than the unit's speed allows`);
});

// ---------------------------------------------------------------- hashing

function buildSmallBattle(): World {
  const map = openMap(24, 24);
  wallWithGap(map, 12, 6, 9);
  const world = createWorld(testConfig(map));
  const blue = [
    spawnAtTile(world, TYPE_GUNNER, 0, 3, 3),
    spawnAtTile(world, TYPE_ROCKETEER, 0, 4, 3),
    spawnAtTile(world, TYPE_RUNNER, 0, 3, 4),
  ];
  const red = [
    spawnAtTile(world, TYPE_GUNNER, 1, 20, 20),
    spawnAtTile(world, TYPE_TARGET_HEAVY, 1, 19, 20),
  ];
  issueCommand(world, { tick: 0, player: 0, seq: 0, type: 'attackMove', units: blue, x: tileCenter(20), y: tileCenter(20) });
  issueCommand(world, { tick: 0, player: 1, seq: 0, type: 'attackMove', units: red, x: tileCenter(3), y: tileCenter(3) });
  return world;
}

test('hashWorld is equal for two worlds built the same way, at every tick', () => {
  const a = buildSmallBattle();
  const b = buildSmallBattle();
  for (let i = 0; i <= 120; i++) {
    const hash = hashWorld(a);
    assert.ok(Number.isInteger(hash) && hash >= 0 && hash <= 0xffffffff, `hash ${hash} is unsigned 32-bit`);
    assert.equal(hash, hashWorld(b), `tick ${a.tick}`);
    step(a);
    step(b);
  }
});

test('hashWorld changes when a unit moves', () => {
  const still = buildSmallBattle();
  const moved = buildSmallBattle();
  const runner = 2;
  assert.equal(moved.typeIndex[runner], TYPE_RUNNER);
  issueCommand(moved, { tick: 0, player: 0, seq: 1, type: 'move', units: [runner], x: tileCenter(3), y: tileCenter(20) });
  for (let i = 0; i < 10; i++) {
    step(still);
    step(moved);
  }
  assert.notDeepEqual([moved.x[runner], moved.y[runner]], [still.x[runner], still.y[runner]]);
  assert.notEqual(hashWorld(moved), hashWorld(still));
});

test('hashWorld covers every per-entity field, public and private', () => {
  const world = buildSmallBattle();
  for (let i = 0; i < 40; i++) step(world); // orders, targets and cooldowns are set
  const state = toState(world);
  const fields: Record<string, Uint8Array | Uint16Array | Int32Array> = {
    typeIndex: world.typeIndex,
    owner: world.owner,
    x: world.x,
    y: world.y,
    facing: world.facing,
    hp: world.hp,
    state: world.state,
    order: state.order,
    goalX: state.goalX,
    goalY: state.goalY,
    arriveRadius: state.arriveRadius,
    target: state.target,
    cooldown: state.cooldown,
    chaseBest: state.chaseBest,
    chaseStall: state.chaseStall,
    ignoredTarget: state.ignoredTarget,
  };
  const original = hashWorld(world);
  for (const [name, values] of Object.entries(fields)) {
    for (const unit of [0, 3]) {
      values[unit] ^= 1;
      assert.notEqual(hashWorld(world), original, `${name} of unit ${unit}`);
      values[unit] ^= 1;
      assert.equal(hashWorld(world), original);
    }
  }
  state.tick += 1;
  assert.notEqual(hashWorld(world), original, 'tick');
  state.tick -= 1;
  state.random ^= 1;
  assert.notEqual(hashWorld(world), original, 'random state');
  state.random ^= 1;
  assert.equal(hashWorld(world), original);
});

test('the order of the units listed in a command does not change the hash', () => {
  const build = (units: readonly number[]): World => {
    const world = createWorld(testConfig(openMap(16, 16)));
    for (let k = 0; k < 4; k++) spawnAtTile(world, TYPE_RUNNER, 0, 2 + k, 2);
    moveToTile(world, 0, 0, units, 12, 12);
    return world;
  };
  const ascending = build([0, 1, 2, 3]);
  const shuffled = build([2, 0, 3, 1]);
  assert.equal(hashWorld(shuffled), hashWorld(ascending), 'pending commands hash the same');
  for (let i = 0; i < 30; i++) {
    step(ascending);
    step(shuffled);
    assert.equal(hashWorld(shuffled), hashWorld(ascending), `tick ${ascending.tick}`);
  }
});

// ---------------------------------------------------------------- validation

test('createWorld accepts the valid test config', () => {
  assert.doesNotThrow(() => createWorld(testConfig(openMap(16, 16))));
});

test('createWorld rejects invalid configs', () => {
  const base = (): SimConfig => testConfig(openMap(16, 16));
  const withType = (index: number, patch: object): SimConfig => {
    const config = base();
    const unitTypes = config.unitTypes.map((t, i) => (i === index ? { ...t, ...patch } : t));
    return { ...config, unitTypes };
  };
  const withWeapon = (patch: object): SimConfig => {
    const gunner = base().unitTypes[TYPE_GUNNER];
    return withType(TYPE_GUNNER, { weapon: { ...gunner.weapon, ...patch } });
  };

  // Each case breaks one field; the error message must name that field.
  const invalid: { reason: string; field: RegExp; config: SimConfig }[] = [
    { reason: 'passable length is not width*height', field: /passable/, config: { ...base(), map: { width: 16, height: 16, passable: new Uint8Array(255).fill(1) } } },
    { reason: 'width is 0', field: /width/, config: { ...base(), map: { width: 0, height: 16, passable: new Uint8Array(0) } } },
    { reason: 'width is not an integer', field: /width/, config: { ...base(), map: { width: 2.5, height: 4, passable: new Uint8Array(10).fill(1) } } },
    { reason: 'seed is negative', field: /seed/, config: { ...base(), seed: -1 } },
    { reason: 'seed is not an integer', field: /seed/, config: { ...base(), seed: 1.5 } },
    { reason: 'seed is above 32 bits', field: /seed/, config: { ...base(), seed: 2 ** 32 } },
    { reason: 'no unit types', field: /unitTypes/, config: { ...base(), unitTypes: [] } },
    { reason: 'armorClass is outside the armor table', field: /armorClass/, config: withType(TYPE_TARGET_LIGHT, { armorClass: 4 }) },
    { reason: 'damageType is outside the armor table', field: /damageType/, config: withWeapon({ damageType: 2 }) },
    { reason: 'cooldownTicks is 0', field: /cooldownTicks/, config: withWeapon({ cooldownTicks: 0 }) },
    { reason: 'armor table row has the wrong length', field: /armorTable/, config: { ...base(), armorTable: [[100, 50, 150, 10], [200, 100, 25]] } },
    { reason: 'no players', field: /playerTeams/, config: { ...base(), playerTeams: [] } },
    { reason: 'maxEntities is 0', field: /maxEntities/, config: { ...base(), maxEntities: 0 } },
    { reason: 'the first armor table row is null', field: /armorTable\[0\]/, config: { ...base(), armorTable: [null as unknown as number[]] } },
    { reason: 'the first armor table row is empty', field: /armorTable\[0\]/, config: { ...base(), armorTable: [[]] } },
  ];
  for (const { reason, field, config } of invalid) {
    assert.throws(() => createWorld(config), (error: unknown) => error instanceof Error && field.test(error.message), reason);
  }
});

test('createWorld keeps its own copy of the config: later changes to the caller objects have no effect', () => {
  const build = (): { config: SimConfig; armorTable: number[][]; world: World } => {
    const armorTable = TEST_ARMOR_TABLE.map((row) => row.slice());
    const config: SimConfig = { ...testConfig(openMap(16, 16)), armorTable };
    const world = createWorld(config);
    spawnAtTile(world, TYPE_GUNNER, 0, 4, 4);
    spawnAtTile(world, TYPE_TARGET_HEAVY, 1, 4, 6);
    return { config, armorTable, world };
  };
  const reference = build();
  const mutated = build();
  mutated.armorTable[0][2] = Number.NaN;
  mutated.config.map.passable.fill(0);
  for (let i = 0; i < 40; i++) {
    step(reference.world);
    step(mutated.world);
    assert.equal(hashWorld(mutated.world), hashWorld(reference.world), `tick ${reference.world.tick}`);
  }
  assert.ok(mutated.world.hp[1] < 1000 && mutated.world.hp[1] > 0, 'hits use the armor table given at creation');
  assert.ok(Object.isFrozen(mutated.world.config), 'world.config is frozen');
  assert.ok(Object.isFrozen(mutated.world.config.armorTable[0]), 'armor table rows are frozen');
  assert.notEqual(mutated.world.config.map.passable, mutated.config.map.passable, 'the world has its own passable array');
});

// ---------------------------------------------------------------- tick rules

test('acquisition is staggered: unit i searches on ticks where (i + tick) % 8 == 0', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  const first = spawnAtTile(world, TYPE_GUNNER, 0, 2, 4); // index 0
  const second = spawnAtTile(world, TYPE_GUNNER, 0, 12, 4); // index 1
  const firstTarget = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 2, 6);
  const secondTarget = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 12, 6);
  assert.deepEqual([first, second], [0, 1]);

  const firstHitTick = new Map<number, number>();
  while (world.tick < 16) {
    const tick = world.tick;
    step(world);
    for (const target of [firstTarget, secondTarget]) {
      if (world.hp[target] < 1000 && !firstHitTick.has(target)) firstHitTick.set(target, tick);
    }
  }
  assert.equal(firstHitTick.get(firstTarget), 0, 'index 0 searches and fires at tick 0');
  assert.equal(firstHitTick.get(secondTarget), 7, 'index 1 searches and fires at tick 7');
});

/** A 16 x 16 map whose diagonal tiles (k, k) are blocked: the halves touch only at corners. */
function diagonalWallMap(): ReturnType<typeof openMap> {
  const map = openMap(16, 16);
  for (let k = 0; k < 16; k++) blockTile(map, k, k);
  return map;
}

test('flow fields do not cut corners: a goal past a wall of corner-touching tiles is unreachable', () => {
  const world = createWorld(testConfig(diagonalWallMap()));
  const unit = spawnAtTile(world, TYPE_RUNNER, 0, 10, 3);
  moveToTile(world, 0, 0, [unit], 3, 10);
  step(world);
  assert.equal(world.state[unit], STATE_IDLE, 'no path: the order is dropped at once');
  assert.deepEqual([world.x[unit], world.y[unit]], [tileCenter(10), tileCenter(3)]);
});

test('movement does not cut corners: a chase toward a corner gap never crosses it', () => {
  const world = createWorld(testConfig(diagonalWallMap()));
  // Next to the corner point shared by the blocked tiles (4, 4) and (5, 5), on the x > y side.
  const gunner = spawnUnit(world, TYPE_GUNNER, 0, 5 * FP_ONE + 10, 5 * FP_ONE - 10);
  const enemy = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 1, 8); // straight across the corner, in sight
  for (let i = 0; i < 300; i++) {
    step(world);
    assert.ok(tileOf(world.x[gunner]) > tileOf(world.y[gunner]), `tick ${world.tick}: gunner stays on its side`);
  }
  assert.equal(world.hp[enemy], 1000, 'the enemy is out of range from that side');
});

const SLIDE_CASES = [
  // The gunner touches the wall and chases an enemy behind it; only sliding along the wall moves it.
  { name: 'row wall, larger x step', wall: 'row', gunner: [tileCenter(3), 8 * FP_ONE - 1], enemy: [8, 10] },
  { name: 'row wall, larger y step', wall: 'row', gunner: [tileCenter(5), 8 * FP_ONE - 1], enemy: [7, 12] },
  { name: 'column wall, larger x step', wall: 'column', gunner: [8 * FP_ONE - 1, tileCenter(5)], enemy: [12, 7] },
  { name: 'column wall, larger y step', wall: 'column', gunner: [8 * FP_ONE - 1, tileCenter(3)], enemy: [10, 8] },
] as const;

for (const slide of SLIDE_CASES) {
  test(`a move blocked on one axis slides along the wall (${slide.name})`, () => {
    const map = openMap(16, 16);
    for (let k = 0; k < 16; k++) {
      if (slide.wall === 'row') blockTile(map, k, 8);
      else blockTile(map, 8, k);
    }
    const world = createWorld(testConfig(map));
    const gunner = spawnUnit(world, TYPE_GUNNER, 0, slide.gunner[0], slide.gunner[1]);
    spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, slide.enemy[0], slide.enemy[1]);
    const along = slide.wall === 'row' ? world.x : world.y;
    const across = slide.wall === 'row' ? world.y : world.x;
    const start = along[gunner];
    for (let i = 0; i < 16; i++) {
      step(world);
      assert.equal(across[gunner] >> 10, 7, `tick ${world.tick}: the gunner stays in front of the wall`);
    }
    assert.ok(along[gunner] - start >= FP_ONE >> 2, `the gunner slid ${along[gunner] - start} along the wall`);
  });
}

test('a move to an impassable tile goes to the nearest passable tile, ties to the lowest index on the near half and the highest on the far half', () => {
  // On a 16 x 16 map tile (7, 7) is on the near half and (8, 8), its half turn, on the far half.
  for (const { centre, expected } of [
    { centre: 7, expected: 5 },
    { centre: 8, expected: 10 },
  ]) {
    const map = openMap(16, 16);
    for (let y = centre - 1; y <= centre + 1; y++) {
      for (let x = centre - 1; x <= centre + 1; x++) blockTile(map, x, y);
    }
    const world = createWorld(testConfig(map));
    const unit = spawnAtTile(world, TYPE_RUNNER, 0, 2, 13);
    moveToTile(world, 0, 0, [unit], centre, centre);
    while (world.tick < 1000 && (world.tick === 0 || world.state[unit] !== STATE_IDLE)) step(world);
    assert.equal(world.state[unit], STATE_IDLE, 'the unit arrived');
    // Ring 1 is blocked; the ring-2 tile with the lowest index is (centre - 2, centre - 2), the highest (centre + 2, centre + 2).
    const distance = Math.hypot(world.x[unit] - tileCenter(expected), world.y[unit] - tileCenter(expected));
    assert.ok(distance <= FP_ONE, `the unit is ${distance} from the centre of tile (${expected}, ${expected})`);
  }
});

test('a large group settles around its goal: every unit arrives, some farther than one tile', () => {
  const world = createWorld(testConfig(openMap(32, 32)));
  const units: number[] = [];
  for (let y = 2; y < 7; y++) {
    for (let x = 2; x < 12; x++) units.push(spawnAtTile(world, TYPE_RUNNER, 0, x, y));
  }
  const goal = tileCenter(20);
  issueCommand(world, { tick: 0, player: 0, seq: 0, type: 'move', units, x: goal, y: goal });
  while (world.tick < 3000 && (world.tick === 0 || units.some((u) => world.state[u] !== STATE_IDLE))) step(world);
  assert.ok(units.every((u) => world.state[u] === STATE_IDLE), `all ${units.length} units arrived by tick ${world.tick}`);
  const farthest = Math.max(...units.map((u) => Math.hypot(world.x[u] - goal, world.y[u] - goal)));
  assert.ok(farthest > FP_ONE, `the farthest unit is ${farthest} from the goal: the arrival radius grows with the group`);
  assert.ok(farthest < 4 * FP_ONE, `the farthest unit is ${farthest} from the goal: the group settled around it`);
});

test('separation pushes units on the same point apart, in opposite directions', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  const a = spawnAtTile(world, TYPE_RUNNER, 0, 8, 8);
  const b = spawnAtTile(world, TYPE_RUNNER, 0, 8, 8);
  for (let i = 0; i < 60; i++) step(world);
  const minDistance = 2 * (FP_ONE >> 2); // two radii of a quarter tile
  const distance = Math.hypot(world.x[a] - world.x[b], world.y[a] - world.y[b]);
  assert.ok(distance >= (minDistance * 3) >> 2, `the units are ${distance} apart`);
  assert.equal(world.x[a] + world.x[b], 2 * tileCenter(8), 'the pushes are opposite');
  assert.equal(world.y[a] + world.y[b], 2 * tileCenter(8), 'the pushes are opposite');
});
