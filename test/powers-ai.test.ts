// The computer player's rank powers (milestone-1 section 3.4, slice 9): it buys and casts them, and
// an aimed power only ever goes to a point it knows (seen now, or on a remembered enemy structure).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { MATCH_POWERS, MATCH_UNIT_TYPES } from '../src/data/match-data.ts';
import { FP_SHIFT, POWER_AIM_KNOWN, VISION_SEEN, issueCommand, rememberedStructures, visionAt, type World } from '../src/sim/index.ts';
import { createAiBrain } from '../src/ai/brain.ts';
import { createMatch } from '../src/match/match.ts';
import { parseMapFile } from '../src/match/map-file.ts';

const map = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));

/** The player knows the point, read only from its vision: the tile is seen now, or it lies on a remembered enemy structure. */
function knows(world: World, player: number, x: number, y: number): boolean {
  // The AI aims at tile centres (its grid) or unit and structure positions; none of the tested points is on a tile boundary.
  const tileX = x >> FP_SHIFT;
  const tileY = y >> FP_SHIFT;
  if (visionAt(world, player, tileY * world.config.map.width + tileX) === VISION_SEEN) return true;
  return rememberedStructures(world, player).some((m) => {
    const type = MATCH_UNIT_TYPES[m.typeIndex];
    const left = (m.x - type.radius) >> FP_SHIFT;
    const top = (m.y - type.radius) >> FP_SHIFT;
    const side = type.structure!.footprint;
    return tileX >= left && tileX < left + side && tileY >= top && tileY < top + side;
  });
}

// Every faction once on each side; 30 minutes is long enough for rank 4 in most matches.
const PAIRINGS = [
  ['usa', 'china'],
  ['soviet', 'iraq'],
  ['china', 'soviet'],
  ['iraq', 'usa'],
];

test('the computer player buys and casts powers, and aims only at points it knows', () => {
  const casts = new Map<string, number>();
  let aimed = 0;
  for (const factions of PAIRINGS) {
    const create = (options: Parameters<typeof createAiBrain>[0]) => {
      const brain = createAiBrain(options);
      return {
        player: brain.player,
        think: (world: World) =>
          brain.think(world, (w, command) => {
            if (command.type === 'cast') {
              const def = MATCH_POWERS[command.power];
              casts.set(def.id, (casts.get(def.id) ?? 0) + 1);
              if (def.aim === POWER_AIM_KNOWN) {
                aimed += 1;
                assert.ok(knows(w, command.player, command.x, command.y), `${def.id} at tick ${w.tick} aims through fog`);
              }
            }
            issueCommand(w, command);
          }),
      };
    };
    const match = createMatch({ seed: 2, map, maxTicks: 30 * 60 * 30, factions }, create);
    while (!match.over) match.step();
  }
  assert.ok(aimed >= 5, `${aimed} aimed casts: too few to test the rule`);
  assert.ok(casts.size >= 8, `powers cast: ${[...casts.keys()].join(', ')}`);
});
