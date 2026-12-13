// Match runner (docs/spike/match-spec.md, section 8): two computer players on a baked map,
// stepped until one side is eliminated or the tick limit is reached. The runner has no clock
// and no randomness of its own; the computer players come from the factory the caller passes,
// so this folder never imports src/ai.

import { hashWorld, isMatchOver, step, updateVision, winnerTeam, type World } from '../sim/index.ts';
import { FACTION_IDS, MATCH_FACTIONS, type FactionData } from '../data/match-data.ts';
import type { MatchMap } from './map-file.ts';
import { defaultFactions, playerFactionIndices, setupMatchWorld } from './setup.ts';

/**
 * resourcePercent: the setting "Resources per deposit" (setup.ts); absent = 100, the map's own amounts.
 * factions: the faction id of each player ('usa', 'china', 'soviet', 'iraq'); absent = every player 'usa'.
 * superweapons: the match option of milestone-1 section 3.6; absent = on.
 */
export type MatchOptions = {
  seed: number;
  map: MatchMap;
  maxTicks: number;
  resourcePercent?: number;
  factions?: readonly string[];
  superweapons?: boolean;
};
export type AiPlayer = { readonly player: number; think(world: World): void };
/** A start of the map: the top-left tile of a player's start structure. Public map data. */
export type StartTile = { readonly tileX: number; readonly tileY: number };
/** faction: the player's faction, whose data holds the computer player's build order and army mix. */
export type AiOptions = { player: number; seed: number; starts: readonly StartTile[]; faction: FactionData };
export type AiFactory = (options: AiOptions) => AiPlayer;
export type MatchResult = {
  seed: number;
  ticks: number; // world.tick at the end
  winner: number | null; // player index
  reason: 'elimination' | 'time-limit' | 'draw';
  finalHash: number;
  players: { credits: number; units: number; structures: number; defeated: boolean }[];
};
/**
 * `step()` throws once the match is over, so a caller can never advance a finished world by
 * mistake. `result()` throws while the match is still running.
 */
export type Match = { readonly world: World; step(): void; readonly over: boolean; result(): MatchResult };

const UINT32_MAX = 0xffff_ffff;

/** Fractional part of the golden ratio in 32 bits; spreads small player indices over all bits. */
const PLAYER_SPREAD = 0x9e37_79b9;

/**
 * Seed of the computer player of `player`:
 *   aiSeed = fmix32(matchSeed XOR imul(player + 1, 0x9E3779B9))
 * where fmix32 is the 32-bit finalizer of MurmurHash3. The XOR inputs of two players differ
 * (player + 1 times an odd constant is a bijection mod 2^32), and fmix32 is a bijection, so
 * the two players of one match always get different seeds.
 */
export function aiSeed(matchSeed: number, player: number): number {
  let h = (matchSeed ^ Math.imul(player + 1, PLAYER_SPREAD)) >>> 0;
  h ^= h >>> 16;
  h = Math.imul(h, 0x85eb_ca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2_ae35);
  h ^= h >>> 16;
  return h >>> 0;
}

/**
 * The factions of the parity matches (the oracle files, bench/engine-match-hashes.mjs): player 0
 * FACTION_IDS[seed mod 4], player 1 FACTION_IDS[floor(seed / 4) mod 4], so seeds 1 to 16 cover all
 * 16 pairings. Seed 4, the match the Unity round watches, is USA against China.
 */
export function oraclePairing(seed: number): string[] {
  return [FACTION_IDS[seed % 4], FACTION_IDS[Math.floor(seed / 4) % 4]];
}

export function createMatch(options: MatchOptions, createAi: AiFactory): Match {
  const { seed, map, maxTicks, resourcePercent } = options;
  const factions = options.factions ?? defaultFactions(map.players.length);
  requireInteger(seed, 0, UINT32_MAX, 'seed');
  requireInteger(maxTicks, 1, Number.MAX_SAFE_INTEGER, 'maxTicks');
  const world = setupMatchWorld(seed, map, resourcePercent, factions, options.superweapons ?? true);
  const factionOf = playerFactionIndices(factions, map.players.length);
  // Vision of tick 0, so that the first thinks see what the start structures see.
  updateVision(world);
  const starts = Object.freeze(map.players.map(({ tileX, tileY }) => Object.freeze({ tileX, tileY })));
  const players = map.players.map((_, player) =>
    createCheckedAi(createAi, { player, seed: aiSeed(seed, player), starts, faction: MATCH_FACTIONS[factionOf[player]] }),
  );
  let over = false;

  return {
    world,
    get over() {
      return over;
    },
    step() {
      if (over) throw new Error(`match is over at tick ${world.tick}; step() may not be called again`);
      for (const ai of players) ai.think(world);
      step(world);
      over = isMatchOver(world) || world.tick >= maxTicks;
    },
    result() {
      if (!over) throw new Error(`match is still running at tick ${world.tick}; result() needs a finished match`);
      return matchResult(world, seed);
    },
  };
}

export function runMatch(options: MatchOptions, createAi: AiFactory): MatchResult {
  const match = createMatch(options, createAi);
  while (!match.over) match.step();
  return match.result();
}

function createCheckedAi(createAi: AiFactory, options: AiOptions): AiPlayer {
  const { player } = options;
  const ai = createAi(options);
  if (ai.player !== player) {
    throw new Error(`AI factory returned a player for index ${ai.player}, expected ${player}`);
  }
  return ai;
}

/** An elimination at the last allowed tick counts as an elimination, not as a time limit. */
function matchResult(world: World, seed: number): MatchResult {
  let winner: number | null = null;
  let reason: MatchResult['reason'] = 'time-limit';
  if (isMatchOver(world)) {
    const team = winnerTeam(world);
    reason = team === -1 ? 'draw' : 'elimination';
    winner = team === -1 ? null : undefeatedPlayerOfTeam(world, team);
  }
  return {
    seed,
    ticks: world.tick,
    winner,
    reason,
    finalHash: hashWorld(world),
    players: world.config.playerTeams.map((_, player) => playerSummary(world, player)),
  };
}

function undefeatedPlayerOfTeam(world: World, team: number): number {
  const player = world.config.playerTeams.findIndex((t, p) => t === team && world.defeated[p] === 0);
  if (player === -1) throw new Error(`team ${team} won but has no undefeated player`);
  return player;
}

function playerSummary(world: World, player: number): MatchResult['players'][number] {
  let units = 0;
  let structures = 0;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.owner[i] !== player) continue;
    if (world.config.unitTypes[world.typeIndex[i]].structure === undefined) units += 1;
    else structures += 1;
  }
  return { credits: world.credits[player], units, structures, defeated: world.defeated[player] === 1 };
}

function requireInteger(value: number, min: number, max: number, label: string): void {
  if (!Number.isInteger(value) || value < min || value > max) {
    throw new Error(`match option ${label} must be an integer from ${min} to ${max}, got ${value}`);
  }
}
