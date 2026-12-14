// Match setup (docs/spike/match-spec.md, section 8): the world from a baked map and the
// match data, one complete start structure per player and its start harvesters.

import { FP_ONE, FP_SHIFT, createWorld, isFarPoint, spawnStructure, spawnUnit, type ResourceNode, type World } from '../sim/index.ts';
import { DEFAULT_FACTION, MATCH_ARMOR_TABLE, MATCH_DATA, MATCH_FACTIONS, MATCH_POWERS, MATCH_START, MATCH_UNIT_TYPES, MATCH_UPGRADES, factionIndex } from '../data/match-data.ts';
import { MAP_MAX_RESOURCE_AMOUNT, type MatchMap } from './map-file.ts';

export const MATCH_PLAYER_COUNT = 2;

/**
 * Match setting "Resources per deposit": every node of the map holds amount * percent / 100 credits
 * (rounded down, at least 1, at most MAP_MAX_RESOURCE_AMOUNT), so near and middle nodes keep their ratio.
 * 100 is the map's own amounts: the world is the same as without the setting.
 */
export const RESOURCE_PERCENT_MIN = 10;
export const RESOURCE_PERCENT_MAX = 400;
export const RESOURCE_PERCENT_DEFAULT = 100;

/** The exit-tile rule (section 4.5) searches rings 1 to 3 around the footprint. */
const EXIT_RING_LIMIT = 3;
const HALF_TILE = FP_ONE >> 1;

/** Every player of a match plays the default faction unless the match names one per player. */
export function defaultFactions(players = MATCH_PLAYER_COUNT): string[] {
  return new Array<string>(players).fill(DEFAULT_FACTION);
}

/** The faction indices of faction ids, one per player; throws on a wrong count or an unknown id. */
export function playerFactionIndices(factions: readonly string[], players: number): number[] {
  if (!Array.isArray(factions) || factions.length !== players) {
    throw new Error(`match setup: expected one faction per player (${players}), got ${String(factions)}`);
  }
  return factions.map(factionIndex);
}

/**
 * Creates the world of a match: player p plays on team p with faction factions[p], gets a
 * complete start structure of its faction at its start tile and MATCH_START.harvesterCount
 * harvesters of its faction next to it. `superweapons` is the match option of section 3.6.
 */
export function setupMatchWorld(
  seed: number,
  matchMap: MatchMap,
  resourcePercent = RESOURCE_PERCENT_DEFAULT,
  factions: readonly string[] = defaultFactions(),
  superweapons = true,
): World {
  if (matchMap.players.length !== MATCH_PLAYER_COUNT) {
    throw new Error(
      `match setup: map "${matchMap.name}" has ${matchMap.players.length} players; a match needs exactly ${MATCH_PLAYER_COUNT}`,
    );
  }
  const playerFactions = playerFactionIndices(factions, matchMap.players.length);
  const world = createWorld({
    seed,
    map: matchMap.map,
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: matchMap.players.map((_, player) => player),
    resources: scaleResources(matchMap.resources, resourcePercent),
    startCredits: MATCH_START.credits,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions,
    capturePoints: matchMap.points,
    upgrades: MATCH_UPGRADES,
    oilSeeps: matchMap.seeps,
    // Match option `superweapons` (section 3.6): off = no superweapon can be built.
    superweapons,
    // Player rank and rank powers (section 3.4).
    powers: MATCH_POWERS,
    rankMerit: MATCH_DATA.rankMerit,
  });
  // Every start structure is placed before any harvester, so no harvester can stand on
  // the footprint of a structure that is placed later.
  const structures = matchMap.players.map((start, player) =>
    spawnStructure(world, MATCH_FACTIONS[playerFactions[player]].startStructure, player, start.tileX, start.tileY),
  );
  const blocked = blockedTiles(world);
  structures.forEach((structure, player) => {
    for (let n = 0; n < MATCH_START.harvesterCount; n++) {
      const tile = setupExitTile(world, blocked, structure);
      blocked[tile] = 1;
      const { width } = world.config.map;
      const harvester = MATCH_FACTIONS[playerFactions[player]].startHarvester;
      spawnUnit(world, harvester, player, tileCentre(tile % width), tileCentre(Math.floor(tile / width)));
    }
  });
  return world;
}

/** The nodes with the amounts of the setting; throws when percent is not an integer in [MIN, MAX]. */
export function scaleResources(resources: readonly ResourceNode[], percent: number): ResourceNode[] {
  if (!Number.isInteger(percent) || percent < RESOURCE_PERCENT_MIN || percent > RESOURCE_PERCENT_MAX) {
    throw new Error(
      `match setup: resources per deposit must be an integer percent from ${RESOURCE_PERCENT_MIN} to ${RESOURCE_PERCENT_MAX}, got ${percent}`,
    );
  }
  // amount <= 1e9 and percent <= 400 keep the product below 2^53: exact in a double.
  return resources.map((node) => ({
    tileX: node.tileX,
    tileY: node.tileY,
    amount: Math.min(MAP_MAX_RESOURCE_AMOUNT, Math.max(1, Math.floor((node.amount * percent) / 100))),
  }));
}

function tileCentre(tile: number): number {
  return (tile << FP_SHIFT) + HALF_TILE;
}

/** 1 where the map tile is impassable or a live structure covers it (section 4.1). */
function blockedTiles(world: World): Uint8Array {
  const { width, passable } = world.config.map;
  const blocked = new Uint8Array(passable.length);
  for (let tile = 0; tile < passable.length; tile++) blocked[tile] = passable[tile] === 1 ? 0 : 1;
  for (let i = 0; i < world.highWater; i++) {
    const side = footprintSide(world, i);
    if (world.alive[i] !== 1 || side === 0) continue;
    const left = footprintLeft(world.x[i], side);
    const top = footprintLeft(world.y[i], side);
    for (let ty = top; ty < top + side; ty++) {
      for (let tx = left; tx < left + side; tx++) blocked[ty * width + tx] = 1;
    }
  }
  return blocked;
}

/** Footprint side in tiles, or 0 when entity i is not a structure. */
function footprintSide(world: World, i: number): number {
  return world.config.unitTypes[world.typeIndex[i]].structure?.footprint ?? 0;
}

/** Inverse of the position rule of section 3: position = tile * 1024 + footprint * 512. */
function footprintLeft(position: number, side: number): number {
  return (position - side * HALF_TILE) >> FP_SHIFT;
}

/**
 * The exit-tile rule of section 4.5 with `blocked` as the blocked tiles: of the free tiles at
 * Chebyshev distance 1 from the footprint, the one whose centre is nearest to the centre point
 * of the map, ties to the lower tile index when the structure's centre is on the near half of
 * the map and to the higher one on the far half (isFarPoint); then rings 2 and 3. The setup
 * marks each chosen tile as blocked, so applying the rule twice gives two different tiles.
 */
function setupExitTile(world: World, blocked: Uint8Array, structure: number): number {
  const { width, height } = world.config.map;
  const side = footprintSide(world, structure);
  const left = footprintLeft(world.x[structure], side);
  const top = footprintLeft(world.y[structure], side);
  const centreX = (width << FP_SHIFT) >> 1;
  const centreY = (height << FP_SHIFT) >> 1;
  const farHalf = isFarPoint(world.x[structure], world.y[structure], width, height);
  for (let ring = 1; ring <= EXIT_RING_LIMIT; ring++) {
    let best = -1;
    let bestDistSq = 0;
    for (let ty = top - ring; ty <= top + side - 1 + ring; ty++) {
      for (let tx = left - ring; tx <= left + side - 1 + ring; tx++) {
        const onRing = ty === top - ring || ty === top + side - 1 + ring || tx === left - ring || tx === left + side - 1 + ring;
        if (!onRing || tx < 0 || ty < 0 || tx >= width || ty >= height) continue;
        const tile = ty * width + tx;
        if (blocked[tile] === 1) continue;
        const dx = tileCentre(tx) - centreX;
        const dy = tileCentre(ty) - centreY;
        const distSq = dx * dx + dy * dy;
        if (best === -1 || distSq < bestDistSq || (distSq === bestDistSq && (farHalf ? tile > best : tile < best))) {
          best = tile;
          bestDistSq = distSq;
        }
      }
    }
    if (best !== -1) return best;
  }
  throw new Error(
    `match setup: no free tile within ${EXIT_RING_LIMIT} tiles of the start structure at tile (${left}, ${top})`,
  );
}
