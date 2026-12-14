// Side balance (match-spec section 10): on the point-symmetric map, a match with the two starts
// swapped must be the exact half turn of the normal match at every tick. Then no start corner
// can be favoured: whatever happens to one corner in one match happens to the other corner in
// the swapped match. A rule that breaks this (a tie that prefers the lower tile index, a
// position on a tile boundary that always goes to the same side) gave the bottom-right start
// 69% of the wins before the half-turn rules.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiPlayer } from '../src/ai/index.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { FACTION_IDS } from '../src/data/match-data.ts';
import { createMatch } from '../src/match/match.ts';
import { FP_ONE, type World } from '../src/sim/index.ts';

const SEEDS = [1, 2, 3, 4, 5, 6];
// 90 minutes of game time (30 before the slice 11 balance pass made matches longer).
const MAX_TICKS = 162_000;
const HALF_TURN_OF_ANGLE = 512;
const ANGLE_MASK = 1023;

const rawMap: unknown = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));

function swappedStarts(raw: unknown): unknown {
  const copy = structuredClone(raw) as { players: unknown[] };
  copy.players.reverse();
  return copy;
}

/** The first way in which `turned` is not the half turn of `normal`, or null when it is. */
function firstDifference(normal: World, turned: World): string | null {
  const lengthX = normal.config.map.width * FP_ONE;
  const lengthY = normal.config.map.height * FP_ONE;
  if (normal.highWater !== turned.highWater) return `entity count ${normal.highWater} against ${turned.highWater}`;
  for (let player = 0; player < normal.credits.length; player++) {
    if (normal.credits[player] !== turned.credits[player]) {
      return `credits of player ${player}: ${normal.credits[player]} against ${turned.credits[player]}`;
    }
  }
  for (let i = 0; i < normal.highWater; i++) {
    if (normal.alive[i] !== turned.alive[i]) return `entity ${i}: alive ${normal.alive[i]} against ${turned.alive[i]}`;
    if (normal.alive[i] !== 1) continue;
    const pairs: [string, number, number][] = [
      ['type', normal.typeIndex[i], turned.typeIndex[i]],
      ['owner', normal.owner[i], turned.owner[i]],
      ['x', normal.x[i], lengthX - turned.x[i]],
      ['y', normal.y[i], lengthY - turned.y[i]],
      ['hit points', normal.hp[i], turned.hp[i]],
      ['state', normal.state[i], turned.state[i]],
      ['cargo', normal.cargo[i], turned.cargo[i]],
      ['construction', normal.constructionLeft[i], turned.constructionLeft[i]],
    ];
    for (const [field, expected, actual] of pairs) {
      if (expected !== actual) return `entity ${i}, ${field}: ${expected} against half-turned ${actual}`;
    }
    // New units and structures all start with facing 0, which no rule reads before movement sets it.
    const moved = normal.state[i] !== 0;
    if (moved && normal.facing[i] !== ((turned.facing[i] + HALF_TURN_OF_ANGLE) & ANGLE_MASK)) {
      return `entity ${i}, facing: ${normal.facing[i]} against half-turned ${(turned.facing[i] + HALF_TURN_OF_ANGLE) & ANGLE_MASK}`;
    }
  }
  return null;
}

for (const seed of SEEDS) {
  test(`seed ${seed}: the match with swapped starts is the half turn of the normal match at every tick`, () => {
    // A mirror match (milestone-1 section 5): both players play the same faction, a different one per seed.
    const factions = [FACTION_IDS[seed % 4], FACTION_IDS[seed % 4]];
    const normal = createMatch({ seed, map: parseMapFile(rawMap), maxTicks: MAX_TICKS, factions }, createAiPlayer);
    const turned = createMatch({ seed, map: parseMapFile(swappedStarts(rawMap)), maxTicks: MAX_TICKS, factions }, createAiPlayer);
    assert.equal(firstDifference(normal.world, turned.world), null, 'at setup');
    while (!normal.over && !turned.over) {
      normal.step();
      turned.step();
      const difference = firstDifference(normal.world, turned.world);
      if (difference !== null) assert.fail(`after tick ${normal.world.tick - 1}: ${difference}`);
    }
    assert.equal(normal.over, turned.over, 'both matches end on the same tick');
    const a = normal.result();
    const b = turned.result();
    assert.equal(a.reason, 'elimination');
    assert.equal(b.reason, a.reason);
    assert.equal(b.winner, a.winner, 'the same player index wins: it sits in the other corner');
    assert.equal(b.ticks, a.ticks);
  });
}
