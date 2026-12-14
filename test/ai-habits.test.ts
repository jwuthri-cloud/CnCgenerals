// The computer player's habits (milestone-1 section 3.8, rules 10 to 13): regroup before attacking, defend the base,
// rebuild, and a later, stronger first attack. Each test fails with the computer player of the slice 11 balance pass.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiBrain } from '../src/ai/index.ts';
import type { AiBrain } from '../src/ai/index.ts';
import { AI_HABITS } from '../src/ai/habits.ts';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_START, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createMatch } from '../src/match/match.ts';
import {
  FP_ONE,
  canPlaceStructure,
  createWorld,
  entitySerials,
  isMatchOver,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  updateVision,
} from '../src/sim/index.ts';
import type { AnyCommand, Command, World } from '../src/sim/index.ts';

const MAP = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
const STARTS = MAP.players;
const USA = MATCH_FACTIONS[0];
const HALF_TILE = FP_ONE >> 1;
const TANK = matchTypeIndex('usa_strike_tank');
const RIFLE = matchTypeIndex('usa_rifleman');
const BARRACKS = matchTypeIndex('usa_training_ground');
const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');

/** A USA world of two players, each with a headquarters at its start and `credits`. */
function habitWorld(credits: number): World {
  const world = createWorld({
    seed: 1,
    map: MAP.map,
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: [0, 1],
    resources: MAP.resources,
    startCredits: credits,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
  });
  for (let player = 0; player < 2; player++) spawnStructure(world, USA.startStructure, player, STARTS[player].tileX, STARTS[player].tileY);
  return world;
}

/** Places a complete structure of `type` for `player` on the first free site within 12 tiles of its start, row by row. */
function placeNearStart(world: World, player: number, type: number): number {
  const { tileX, tileY } = STARTS[player];
  for (let dy = -12; dy <= 12; dy++) {
    for (let dx = -12; dx <= 12; dx++) {
      if (canPlaceStructure(world, player, type, tileX + dx, tileY + dy)) return spawnStructure(world, type, player, tileX + dx, tileY + dy);
    }
  }
  throw new Error('no free site near the start');
}

/** `count` units of `type` for `player` on a row starting at tile (x, y). */
function unitsAt(world: World, player: number, type: number, count: number, x: number, y: number): number[] {
  return Array.from({ length: count }, (_, k) => spawnUnit(world, type, player, (x + (k % 4)) * FP_ONE + HALF_TILE, (y + Math.floor(k / 4)) * FP_ONE + HALF_TILE));
}

/** True when the point is within 50 tiles of player 1's start (the map's diagonal is 130 tiles): a target in its base. */
function onEnemyHalf(x: number, y: number): boolean {
  return (x - STARTS[1].tileX * FP_ONE) ** 2 + (y - STARTS[1].tileY * FP_ONE) ** 2 <= (50 * FP_ONE) ** 2;
}

type Run = { world: World; brain: AiBrain; commands: AnyCommand[] };

function run(world: World): Run {
  updateVision(world);
  return { world, brain: createAiBrain({ player: 0, seed: 1, starts: STARTS, faction: USA }), commands: [] };
}

function advance(r: Run, untilTick: number, each?: () => void): void {
  while (r.world.tick < untilTick && !isMatchOver(r.world)) {
    r.brain.think(r.world, (world, command) => {
      r.commands.push(command);
      issueCommand(world, command);
    });
    step(r.world);
    each?.();
  }
}

function minedOut(world: World): boolean {
  for (let n = 0; n < world.resourceCount; n++) if (world.resourceAmount[n] > 0) return false;
  return true;
}

const isAttackMove = (c: AnyCommand): c is Command => c.type === 'attackMove';

/** An AI-against-AI match; every command of player 0 also goes to `watch` before the world gets it. */
function watchedMatch(seed: number, factions: string[], watch: (world: World, command: AnyCommand) => void) {
  return createMatch({ seed, map: MAP, maxTicks: 54_000, factions }, (options) => {
    const brain = createAiBrain(options);
    return {
      player: brain.player,
      think: (world) =>
        brain.think(world, (w, command) => {
          if (command.player === 0) watch(w, command);
          issueCommand(w, command);
        }),
    };
  });
}

// Rule 10: regroup before attacking.
test('rule 10: a stalled army smaller than regroupSize stays home, and units go to the enemy only in groups', () => {
  // Three tanks, no credits: the army never grows, and before the habit it attacked after ARMY_STALL_TICKS.
  const small = run(habitWorld(0));
  unitsAt(small.world, 0, TANK, AI_HABITS.regroupSize - 3, STARTS[0].tileX + 6, STARTS[0].tileY + 6);
  advance(small, AI_HABITS.firstAttackTick + 6000);
  const sent = small.commands.filter((c) => isAttackMove(c) && onEnemyHalf(c.x, c.y));
  assert.equal(sent.length, 0, `the small army attacked at tick ${sent[0]?.tick}`);

  // A whole match (the one that stalled before the habit): per think, the units sent to the enemy base for the
  // first time go there in a group of at least regroupSize; before the habit, new units joined an attack one by one. Once the
  // map is mined out the army may attack with fewer (it cannot grow), so that part is not counted.
  // Seed 1 (seed 6 until slice 9: with the rank powers its iraq-first match ends after one wave of 54 units).
  for (const [seed, factions] of [[1, ['usa', 'iraq']], [1, ['iraq', 'usa']]] as const) {
    // By entity index and serial: an index is reused once its unit dies.
    const sentBefore = new Set<string>();
    const fresh = new Map<number, number>();
    const match = watchedMatch(seed, [...factions], (world, c) => {
      if (!isAttackMove(c) || !onEnemyHalf(c.x, c.y) || minedOut(world)) return;
      let any = false;
      for (const u of c.units) {
        const key = `${u}:${entitySerials(world)[u]}`;
        if (sentBefore.has(key)) continue;
        sentBefore.add(key);
        any = true;
      }
      // A command with a unit sent for the first time counts with all its units (veterans of an earlier attack too).
      if (any) fresh.set(c.tick, (fresh.get(c.tick) ?? 0) + c.units.length);
    });
    while (!match.over && match.world.tick < 54_000) match.step();
    assert.ok(fresh.size > 1, `${factions.join(' against ')}: ${fresh.size} groups sent`);
    for (const [tick, count] of fresh) assert.ok(count >= AI_HABITS.regroupSize, `${factions.join(' against ')}, tick ${tick}: a group of ${count} with new units sent to the enemy`);
  }
});

// Rule 11: defend the base during an attack.
test('rule 11: during an attack, a raid on the harvesters is answered, and the raiders die', () => {
  const answers: AnyCommand[] = [];
  const match = watchedMatch(1, ['usa', 'soviet'], (_world, c) => {
    if (isAttackMove(c)) answers.push(c);
  });
  const world = match.world;
  // The raid comes once at least regroupSize combat units of player 0 are more than 45 tiles from its start.
  const away = (): number => {
    let n = 0;
    for (let i = 0; i < world.highWater; i++) {
      const def = MATCH_UNIT_TYPES[world.typeIndex[i]];
      if (world.alive[i] !== 1 || world.owner[i] !== 0 || def.structure !== undefined || def.harvester !== undefined || def.weapon === null) continue;
      if ((world.x[i] - STARTS[0].tileX * FP_ONE) ** 2 + (world.y[i] - STARTS[0].tileY * FP_ONE) ** 2 > (45 * FP_ONE) ** 2) n += 1;
    }
    return n;
  };
  while (!match.over && away() < AI_HABITS.regroupSize) match.step();
  assert.ok(!match.over, 'player 0 attacked');
  // Two enemy rifles next to a harvester of player 0, while its army marches on the enemy.
  let harvester = -1;
  for (let i = 0; i < world.highWater && harvester < 0; i++) if (world.alive[i] === 1 && world.owner[i] === 0 && world.typeIndex[i] === HARVESTER) harvester = i;
  const hx = world.x[harvester];
  const hy = world.y[harvester];
  const raiders = unitsAt(world, 1, RIFLE, 2, Math.floor(hx / FP_ONE) + 2, Math.floor(hy / FP_ONE) + 1);
  const raidTick = world.tick;
  answers.length = 0;
  const serials = raiders.map((r) => entitySerials(world)[r]);
  while (world.tick < raidTick + 1800 && !match.over) match.step();
  const near = (c: AnyCommand) => isAttackMove(c) && (c.x - hx) ** 2 + (c.y - hy) ** 2 <= (8 * FP_ONE) ** 2;
  assert.ok(answers.some(near), 'no unit was sent to the raid');
  raiders.forEach((raider, k) => {
    const alive = world.alive[raider] === 1 && entitySerials(world)[raider] === serials[k];
    assert.ok(!alive, `raider ${raider} is alive at tick ${world.tick}`);
  });
});

// Rule 12: rebuild.
test('rule 12: a lost headquarters is rebuilt before the army spends its credits', () => {
  const match = createMatch({ seed: 1, map: MAP, maxTicks: 54_000, factions: ['usa', 'soviet'] }, (options) => {
    const brain = createAiBrain(options);
    return { player: brain.player, think: (world) => brain.think(world, issueCommand) };
  });
  const world = match.world;
  while (world.tick < 6000) match.step();
  const headquarters = (complete: boolean): number[] => {
    const found: number[] = [];
    for (let i = 0; i < world.highWater; i++) {
      if (world.alive[i] === 1 && world.owner[i] === 0 && world.typeIndex[i] === HEADQUARTERS && (!complete || world.constructionLeft[i] === 0)) found.push(i);
    }
    return found;
  };
  for (const i of headquarters(false)) world.hp[i] = 0; // removed by the next death step
  // Without its drop-off the player's harvesters bring nothing: the credits it holds, and a trickle, are all it gets.
  world.credits[0] = 1500;
  match.step();
  assert.equal(headquarters(false).length, 0, 'the headquarters is gone');
  while (world.tick < 12_000 && headquarters(true).length === 0 && !match.over) {
    if (world.tick % 30 === 0) world.credits[0] += 25;
    match.step();
  }
  assert.equal(headquarters(true).length, 1, `no headquarters again by tick ${world.tick}`);
});

// Rule 13: a later, stronger first attack.
test('rule 13: even against a scouted enemy without an army, the first attack waits for firstAttackTick and the attack size', () => {
  const r = run(habitWorld(MATCH_START.credits));
  // A rifle next to the enemy headquarters at tick 0: the player has seen an enemy structure and no enemy army.
  unitsAt(r.world, 0, RIFLE, 1, STARTS[1].tileX - 3, STARTS[1].tileY - 3);
  const enemy = { x: (STARTS[1].tileX + 2) * FP_ONE, y: (STARTS[1].tileY + 2) * FP_ONE };
  let first: Command | undefined;
  while (first === undefined && r.world.tick < AI_HABITS.firstAttackTick + 9000) {
    advance(r, r.world.tick + 1);
    first = r.commands.filter(isAttackMove).find((c) => c.x === enemy.x && c.y === enemy.y && c.units.length > 1);
  }
  assert.ok(first !== undefined, 'no first attack');
  assert.ok(first.tick >= AI_HABITS.firstAttackTick, `first attack at tick ${first.tick}`);
  const at = first;
  const units = r.commands.filter(isAttackMove).filter((c) => c.tick === at.tick && c.x === at.x && c.y === at.y).reduce((n, c) => n + c.units.length, 0);
  assert.ok(units >= r.brain.profile.firstAttackSize, `the first attack has ${units} units, the size is ${r.brain.profile.firstAttackSize}`);
});
