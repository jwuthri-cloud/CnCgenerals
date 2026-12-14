// Match runner (docs/spike/match-spec.md, section 8) with scripted players written here.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, test } from 'node:test';
import { MATCH_START, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile, type MatchMap } from '../src/match/map-file.ts';
import { aiSeed, createMatch, runMatch, type AiFactory, type AiPlayer } from '../src/match/match.ts';
import {
  FP_ONE,
  STATE_IDLE,
  canPlaceStructure,
  hashWorld,
  issueCommand,
  productionQueueLength,
  type AnyCommand,
  type World,
} from '../src/sim/index.ts';

const TILE = FP_ONE;
const HALF_TILE = FP_ONE >> 1;
const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const BARRACKS = matchTypeIndex('usa_training_ground');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');
const HARVESTER_CAPACITY = 300;
const HEADQUARTERS_HP = 15000; // 3000 before the slice 11 balance pass (structures have 5 times their HP)
const SIDE = 40;

/**
 * A 40 x 40 open map with point symmetry: headquarters at tiles (4,4) and (32,32), one node
 * of 12,000 credits a few tiles from each.
 */
function smallMap(players: { tileX: number; tileY: number }[] = [{ tileX: 4, tileY: 4 }, { tileX: 32, tileY: 32 }]): MatchMap {
  return {
    name: 'test-small',
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    players,
    resources: [
      { tileX: 10, tileY: 6, amount: 12_000 },
      { tileX: 29, tileY: 33, amount: 12_000 },
    ],
    points: [],
    seeps: [],
  };
}

function spikeCrossing(): MatchMap {
  const path = join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json');
  return parseMapFile(JSON.parse(readFileSync(path, 'utf8')));
}

/** A command without the fields the scripted player fills in itself. */
type CommandBody = AnyCommand extends infer C ? (C extends AnyCommand ? Omit<C, 'tick' | 'player' | 'seq'> : never) : never;

const passive: AiFactory = ({ player }) => ({ player, think() {} });

type EntitySummary = { index: number; typeIndex: number; x: number; y: number; hp: number; constructionLeft: number };

function entitiesOf(world: World, player: number): EntitySummary[] {
  const list: EntitySummary[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.owner[i] !== player) continue;
    list.push({
      index: i,
      typeIndex: world.typeIndex[i],
      x: world.x[i],
      y: world.y[i],
      hp: world.hp[i],
      constructionLeft: world.constructionLeft[i],
    });
  }
  return list;
}

function tileCentre(tile: number): number {
  return tile * TILE + HALF_TILE;
}

function isStructureType(world: World, typeIndex: number): boolean {
  return world.config.unitTypes[typeIndex].structure !== undefined;
}

/**
 * Builds one barracks near its headquarters, trains the last unit type each complete
 * structure can make without a further structure (skipping harvesters), and sends every idle combat unit to the first
 * live enemy structure with attack-move. It thinks every 15 ticks.
 */
function createAttacker(player: number): AiPlayer {
  let seq = 0;
  const issue = (world: World, command: CommandBody) => issueCommand(world, { ...command, tick: world.tick, player, seq: seq++ });

  return {
    player,
    think(world) {
      if (world.tick % 15 !== 0) return;
      const own = entitiesOf(world, player);
      const headquarters = own.find((e) => e.typeIndex === HEADQUARTERS);
      if (headquarters !== undefined && !own.some((e) => e.typeIndex === BARRACKS)) {
        const tile = placementNear(world, headquarters);
        issue(world, { type: 'build', typeIndex: BARRACKS, tileX: tile.tileX, tileY: tile.tileY });
      }
      for (const structure of own) {
        const structureDef = world.config.unitTypes[structure.typeIndex].structure;
        if (structureDef === undefined || structure.constructionLeft > 0) continue;
        // Units that need a tech building (section 2.5) are skipped: this attacker builds none.
        const combat = structureDef.produces.filter((t) => t !== HARVESTER && world.config.unitTypes[t].build?.requires.length === 0);
        if (combat.length === 0 || productionQueueLength(world, structure.index) >= 2) continue;
        const typeIndex = combat[combat.length - 1];
        if (world.credits[player] < costOf(world, typeIndex)) continue;
        issue(world, { type: 'train', structure: structure.index, typeIndex });
      }
      const target = firstEnemyStructure(world, player);
      const idle = own
        .filter((e) => !isStructureType(world, e.typeIndex) && e.typeIndex !== HARVESTER && world.state[e.index] === STATE_IDLE)
        .map((e) => e.index);
      if (target !== undefined && idle.length > 0) {
        issue(world, { type: 'attackMove', units: idle, x: target.x, y: target.y });
      }
    },
  };
}

function costOf(world: World, typeIndex: number): number {
  const build = world.config.unitTypes[typeIndex].build;
  if (build === undefined) throw new Error(`test attacker: type ${typeIndex} has no build block`);
  return build.cost;
}

const attackerVsPassive: AiFactory = (options) => (options.player === 0 ? createAttacker(options.player) : passive(options));

/** First tile, in rings 5 to 12 around the headquarters, where a barracks may be placed. */
function placementNear(world: World, headquarters: EntitySummary): { tileX: number; tileY: number } {
  const centreX = Math.floor(headquarters.x / TILE);
  const centreY = Math.floor(headquarters.y / TILE);
  for (let ring = 5; ring <= 12; ring++) {
    for (let dy = -ring; dy <= ring; dy++) {
      for (let dx = -ring; dx <= ring; dx++) {
        if (Math.max(Math.abs(dx), Math.abs(dy)) !== ring) continue;
        if (canPlaceStructure(world, world.owner[headquarters.index], BARRACKS, centreX + dx, centreY + dy)) {
          return { tileX: centreX + dx, tileY: centreY + dy };
        }
      }
    }
  }
  throw new Error('test attacker: no place for a barracks');
}

function firstEnemyStructure(world: World, player: number): EntitySummary | undefined {
  for (let p = 0; p < world.config.playerTeams.length; p++) {
    if (p === player) continue;
    const found = entitiesOf(world, p).find((e) => isStructureType(world, e.typeIndex));
    if (found !== undefined) return found;
  }
  return undefined;
}

/** Hash after every 300th tick, and the result. */
function hashTrace(seed: number, createAi: AiFactory, maxTicks: number): { hashes: number[]; result: unknown } {
  const match = createMatch({ seed, map: smallMap(), maxTicks }, createAi);
  const hashes: number[] = [];
  while (!match.over) {
    match.step();
    if (match.world.tick % 300 === 0) hashes.push(hashWorld(match.world));
  }
  return { hashes, result: match.result() };
}

describe('match setup', () => {
  test('each player gets one complete headquarters at its start tile, 2 harvesters on exit tiles and the start credits', () => {
    const { world } = createMatch({ seed: 1, map: smallMap(), maxTicks: 10 }, passive);
    assert.deepEqual([...world.config.playerTeams], [0, 1]);
    assert.equal(world.tick, 0);
    // Footprint 4 at tile (4,4): centre 4 * 1024 + 4 * 512. Exit tiles nearest to the map
    // centre point (20, 20): the corner (8,8), then (8,7) and (7,8) tie and (8,7) has the
    // lower tile index. Player 1's headquarters is on the far half of the map, so its tie goes
    // to the higher index: (31,31), then (31,32) before (32,31), the half turn of player 0's tiles.
    const expected = [
      { hq: 6144, harvesters: [[8, 8], [8, 7]] },
      { hq: 34_816, harvesters: [[31, 31], [31, 32]] },
    ];
    expected.forEach(({ hq, harvesters }, player) => {
      const own = entitiesOf(world, player);
      assert.equal(own.length, 3);
      const [structure, ...units] = own;
      assert.deepEqual(structure, { index: structure.index, typeIndex: HEADQUARTERS, x: hq, y: hq, hp: HEADQUARTERS_HP, constructionLeft: 0 });
      assert.deepEqual(
        units.map((u) => [u.typeIndex, u.x, u.y]),
        harvesters.map(([tx, ty]) => [HARVESTER, tileCentre(tx), tileCentre(ty)]),
      );
      assert.equal(world.credits[player], MATCH_START.credits);
      assert.equal(world.credits[player], 3000);
      assert.equal(world.defeated[player], 0);
    });
  });

  test('on spike-crossing each headquarters sits at its start tile with 2 harvesters next to it', () => {
    const map = spikeCrossing();
    const { world } = createMatch({ seed: 1, map, maxTicks: 10 }, passive);
    map.players.forEach((start, player) => {
      const own = entitiesOf(world, player);
      const structures = own.filter((e) => isStructureType(world, e.typeIndex));
      const harvesters = own.filter((e) => e.typeIndex === HARVESTER);
      assert.equal(own.length, 3);
      assert.equal(structures.length, 1);
      assert.equal(structures[0].typeIndex, HEADQUARTERS);
      assert.equal(structures[0].x, start.tileX * TILE + 4 * HALF_TILE);
      assert.equal(structures[0].y, start.tileY * TILE + 4 * HALF_TILE);
      assert.equal(structures[0].constructionLeft, 0);
      assert.equal(harvesters.length, 2);
      assert.notDeepEqual([harvesters[0].x, harvesters[0].y], [harvesters[1].x, harvesters[1].y]);
      for (const h of harvesters) {
        const tx = Math.floor(h.x / TILE);
        const ty = Math.floor(h.y / TILE);
        const ringDistance = Math.max(start.tileX - tx, tx - (start.tileX + 3), start.tileY - ty, ty - (start.tileY + 3));
        assert.equal(ringDistance, 1, `harvester at tile (${tx}, ${ty}) is not next to the footprint`);
      }
      assert.equal(world.credits[player], MATCH_START.credits);
    });
  });

  test('the first start harvester stands on the exit tile the simulation uses for a trained unit', () => {
    // Setup applies the exit-tile rule of section 4.5 with its own code; a harvester trained
    // at the same headquarters must appear on the same tile, so the two copies cannot drift.
    const match = createMatch({ seed: 1, map: spikeCrossing(), maxTicks: 1000 }, passive);
    const { world } = match;
    const firstHarvesterTile = [0, 1].map((player) => {
      const first = entitiesOf(world, player).find((e) => e.typeIndex === HARVESTER);
      assert.ok(first !== undefined);
      return [Math.floor(first.x / TILE), Math.floor(first.y / TILE)];
    });
    const setupCount = world.highWater;
    for (const player of [0, 1]) {
      const headquarters = entitiesOf(world, player).find((e) => e.typeIndex === HEADQUARTERS);
      assert.ok(headquarters !== undefined);
      issueCommand(world, { tick: 0, player, seq: 0, type: 'train', structure: headquarters.index, typeIndex: HARVESTER });
    }
    while (world.highWater === setupCount) match.step();
    for (const player of [0, 1]) {
      const trained = entitiesOf(world, player).filter((e) => e.index >= setupCount);
      assert.equal(trained.length, 1);
      // One tick of movement (speed 72) from the tile centre stays inside the exit tile.
      assert.deepEqual([Math.floor(trained[0].x / TILE), Math.floor(trained[0].y / TILE)], firstHarvesterTile[player]);
    }
  });

  test('each computer player gets the documented seed mix, different per player', () => {
    const seen: { player: number; seed: number }[] = [];
    const map = smallMap();
    createMatch({ seed: 7, map, maxTicks: 10 }, (options) => {
      seen.push({ player: options.player, seed: options.seed });
      // Every player gets the start tiles of the map: public map data (milestone-1 section 3.8, rule 2).
      assert.deepEqual(options.starts, map.players);
      return { player: options.player, think() {} };
    });
    assert.deepEqual(seen, [
      { player: 0, seed: aiSeed(7, 0) },
      { player: 1, seed: aiSeed(7, 1) },
    ]);
    assert.notEqual(seen[0].seed, seen[1].seed);
    for (const { seed } of seen) assert.ok(Number.isInteger(seed) && seed >= 0 && seed <= 0xffff_ffff);
    assert.notEqual(aiSeed(7, 0), aiSeed(8, 0));
  });

  test('invalid options and maps throw', () => {
    assert.throws(() => createMatch({ seed: -1, map: smallMap(), maxTicks: 10 }, passive), /seed/);
    assert.throws(() => createMatch({ seed: 1.5, map: smallMap(), maxTicks: 10 }, passive), /seed/);
    assert.throws(() => createMatch({ seed: 1, map: smallMap(), maxTicks: 0 }, passive), /maxTicks/);
    const threePlayers = smallMap([{ tileX: 4, tileY: 4 }, { tileX: 32, tileY: 32 }, { tileX: 4, tileY: 32 }]);
    assert.throws(() => createMatch({ seed: 1, map: threePlayers, maxTicks: 10 }, passive), /exactly 2/);
    assert.throws(
      () => createMatch({ seed: 1, map: smallMap(), maxTicks: 10 }, () => ({ player: 0, think() {} })),
      /expected 1/,
    );
  });
});

describe('match runner', () => {
  test('harvesters bring credits without any command', () => {
    const match = createMatch({ seed: 1, map: smallMap(), maxTicks: 900 }, passive);
    while (!match.over) match.step();
    for (const player of [0, 1]) {
      const income = match.world.credits[player] - MATCH_START.credits;
      assert.ok(income > 0, `player ${player} earned nothing`);
      assert.equal(income % HARVESTER_CAPACITY, 0);
    }
    // The map and the start are point symmetric, so both players earn the same.
    assert.equal(match.world.credits[0], match.world.credits[1]);
  });

  test('two passive players end at maxTicks with reason time-limit and no winner', () => {
    const result = runMatch({ seed: 3, map: smallMap(), maxTicks: 600 }, passive);
    assert.equal(result.reason, 'time-limit');
    assert.equal(result.winner, null);
    assert.equal(result.ticks, 600);
    assert.equal(result.seed, 3);
    assert.equal(result.players.length, 2);
    for (const summary of result.players) {
      assert.equal(summary.defeated, false);
      assert.equal(summary.structures, 1);
      assert.equal(summary.units, 2);
    }
  });

  test('an attacking player eliminates a passive one and wins', () => {
    const result = runMatch({ seed: 1, map: smallMap(), maxTicks: 20_000 }, attackerVsPassive);
    assert.equal(result.reason, 'elimination');
    assert.equal(result.winner, 0);
    assert.ok(result.ticks < 20_000);
    assert.equal(result.players[1].defeated, true);
    assert.equal(result.players[1].structures, 0);
    assert.equal(result.players[1].units, 0);
    assert.equal(result.players[0].defeated, false);
    assert.ok(result.players[0].structures >= 2, 'the attacker has its headquarters and a barracks');
  });

  test('step() after the end throws and leaves the world unchanged; result() before the end throws', () => {
    const match = createMatch({ seed: 1, map: smallMap(), maxTicks: 30 }, passive);
    assert.equal(match.over, false);
    assert.throws(() => match.result(), /still running/);
    while (!match.over) match.step();
    const hash = hashWorld(match.world);
    assert.throws(() => match.step(), /match is over at tick 30/);
    assert.equal(match.world.tick, 30);
    assert.equal(hashWorld(match.world), hash);
    assert.deepEqual(match.result(), match.result());
  });

  test('the same seed gives the same hash every 300 ticks and the same result', () => {
    const first = hashTrace(5, attackerVsPassive, 20_000);
    const second = hashTrace(5, attackerVsPassive, 20_000);
    assert.ok(first.hashes.length >= 3, 'the match lasts at least 900 ticks');
    assert.deepEqual(second.hashes, first.hashes);
    assert.deepEqual(second.result, first.result);
  });

  test('different seeds give different hashes', () => {
    const one = hashTrace(1, passive, 300);
    const two = hashTrace(2, passive, 300);
    assert.notEqual(one.hashes[0], two.hashes[0]);
  });
});
