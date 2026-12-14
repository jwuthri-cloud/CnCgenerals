// The computer player and power (milestone-1 section 3.8, rules 4 and 8), in whole AI-vs-AI matches,
// and a match whose log shows a raid on power (slice 4).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiBrain } from '../src/ai/index.ts';
import type { AiPlayer } from '../src/ai/index.ts';
import { FACTION_IDS, MATCH_TYPE_NAMES, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createMatch, type AiOptions, type Match } from '../src/match/match.ts';
import { POWER_NORMAL, issueCommand, powerStatus, step, type AnyCommand, type World } from '../src/sim/index.ts';

const MAP = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
const MAX_TICKS = 54_000;
const power = (t: number) => MATCH_UNIT_TYPES[t].power ?? 0;
const isStructure = (t: number) => MATCH_UNIT_TYPES[t].structure !== undefined;

/** A match of computer players whose commands go through `check` before the world gets them. */
function checkedMatch(seed: number, factions: string[], check: (world: World, command: AnyCommand) => void): Match {
  const createAi = (options: AiOptions): AiPlayer => {
    const brain = createAiBrain(options);
    return {
      player: brain.player,
      think: (world) =>
        brain.think(world, (w, command) => {
          check(w, command);
          issueCommand(w, command);
        }),
    };
  };
  return createMatch({ seed, map: MAP, maxTicks: MAX_TICKS, factions }, createAi);
}

/** Supply of the player's complete structures, and demand of all its live structures. */
function structurePower(world: World, player: number): { supply: number; demand: number } {
  let supply = 0;
  let demand = 0;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.owner[i] !== player || !isStructure(world.typeIndex[i])) continue;
    const p = power(world.typeIndex[i]);
    if (p < 0) demand -= p;
    else if (world.constructionLeft[i] === 0) supply += p;
  }
  return { supply, demand };
}

for (const faction of ['usa', 'china']) {
  test(`rule 4 (${faction}): a consumer is placed only while complete supply covers all demand with it`, () => {
    let consumers = 0;
    for (const seed of [1, 2]) {
      const match = checkedMatch(seed, [faction, 'soviet'], (world, command) => {
        if (command.type !== 'build' || power(command.typeIndex) >= 0) return;
        const { supply, demand } = structurePower(world, command.player);
        assert.ok(supply >= demand - power(command.typeIndex), `tick ${world.tick}: ${MATCH_UNIT_TYPES[command.typeIndex].id} at ${supply} supply, ${demand} demand`);
        consumers += 1;
      });
      while (!match.over) match.step();
    }
    assert.ok(consumers >= 6, `${consumers} consumers placed`);
  });
}

test('rule 4 (iraq): Generator Trucks are trained and stay parked where they appear', () => {
  const truck = matchTypeIndex('iraq_generator_truck');
  const match = checkedMatch(1, ['iraq', 'usa'], (world, command) => {
    if (command.type === 'train') return;
    if (command.type === 'build' || command.type === 'rally' || command.type === 'cancel' || command.type === 'fire' || command.type === 'buyPower') return;
    for (const u of command.units) assert.notEqual(world.typeIndex[u], truck, `tick ${world.tick}: a truck got a ${command.type} order`);
  });
  let most = 0;
  let parked = 0;
  while (!match.over && match.world.tick < 9000) {
    match.step();
    let count = 0;
    for (let i = 0; i < match.world.highWater; i++) if (match.world.alive[i] === 1 && match.world.typeIndex[i] === truck) count += 1;
    most = Math.max(most, count);
    if (count > 0 && powerStatus(match.world, 0).supply >= 20 + 45 * count) parked += 1;
  }
  assert.ok(most >= 2, `at most ${most} trucks`);
  assert.ok(parked > 1000, `all trucks parked on ${parked} ticks`);
});

test('rule 8: a computer player rebuilds a power structure it lost', () => {
  const cell = matchTypeIndex('usa_fuel_cell_array');
  const match = checkedMatch(1, ['usa', 'soviet'], () => {});
  while (match.world.tick < 3000) match.step();
  const world = match.world;
  const lost: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === 0 && world.typeIndex[i] === cell) {
      world.hp[i] = 0; // removed by the next death step
      lost.push(i);
    }
  }
  assert.ok(lost.length > 0, 'the player had a Fuel Cell Array');
  step(world);
  let rebuilt = false;
  while (!rebuilt && world.tick < 4200) {
    match.step();
    for (let i = 0; i < world.highWater; i++) if (world.alive[i] === 1 && world.owner[i] === 0 && world.typeIndex[i] === cell) rebuilt = true;
  }
  assert.ok(rebuilt, 'a new Fuel Cell Array by tick 4200');
});

test('an AI-vs-AI match where a raid on power shows in the log', (t) => {
  const found = RAID_CANDIDATES.map(([seed, a, b]) => ({ seed, factions: [a, b], ...raidLog(seed, [a, b]) })).find((r) => r.raid);
  assert.ok(found !== undefined, 'no candidate match shows a raid on power');
  t.diagnostic(`seed ${found.seed}, ${found.factions.join(' against ')}:`);
  for (const line of found.lines) t.diagnostic(line);
});

/** A level change this soon after a lost power source counts as the raid's effect. */
const RAID_WINDOW = 30 * 30;

/** Matches to search for a raid, in pairing order. */
const RAID_CANDIDATES: [number, string, string][] = FACTION_IDS.flatMap((a) => FACTION_IDS.filter((b) => b !== 'soviet').map((b): [number, string, string] => [1, a, b]));

/**
 * The power log of a match: power sources that are lost, and each change of a player's effective
 * level, with the time. A raid on power: a player loses a power source to its enemy while it is still
 * in the match, and its level leaves normal within RAID_WINDOW ticks.
 */
function raidLog(seed: number, factions: string[]): { lines: string[]; raid: boolean } {
  const match = checkedMatch(seed, factions, () => {});
  const world = match.world;
  const lines: string[] = [];
  const sources = new Map<number, number>(); // entity -> owner, for live complete power sources
  const level = [POWER_NORMAL, POWER_NORMAL];
  const lostAt = [-1, -1];
  let raid = false;
  const time = () => `${Math.floor(world.tick / 30)} s`;
  while (!match.over) {
    match.step();
    for (const [i, owner] of sources) {
      if (world.alive[i] === 1 && world.owner[i] === owner) continue;
      sources.delete(i);
      if (world.defeated[owner] === 1) continue;
      lostAt[owner] = world.tick;
      lines.push(`${time()} player ${owner} (${factions[owner]}) loses a power source (entity ${i})`);
    }
    for (let i = 0; i < world.highWater; i++) {
      if (world.alive[i] !== 1 || power(world.typeIndex[i]) <= 0 || world.constructionLeft[i] !== 0 || sources.has(i)) continue;
      sources.set(i, world.owner[i]);
      lines.push(`${time()} player ${world.owner[i]} (${factions[world.owner[i]]}): ${MATCH_TYPE_NAMES[world.typeIndex[i]]} ready (entity ${i})`);
    }
    for (const p of [0, 1]) {
      const status = powerStatus(world, p);
      if (status.effective === level[p]) continue;
      level[p] = status.effective;
      lines.push(`${time()} player ${p} (${factions[p]}): power ${status.supply}/${status.demand}, ${['normal', 'short', 'blackout'][status.effective]}`);
      if (status.effective !== POWER_NORMAL && lostAt[p] >= 0 && world.tick - lostAt[p] <= RAID_WINDOW && world.defeated[p] === 0) raid = true;
    }
  }
  return { lines, raid };
}
