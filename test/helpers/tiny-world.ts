// Hand-made worlds for rule tests. They depend only on the public API of src/sim.
import {
  FP_ONE,
  type MapData,
  type SimConfig,
  type UnitTypeDef,
} from '../../src/sim/index.ts';

const TILE = FP_ONE;
const HALF_TILE = FP_ONE >> 1;

export const ARMOR_INFANTRY = 0;
export const ARMOR_LIGHT = 1;
export const ARMOR_HEAVY = 2;
export const ARMOR_BUNKER = 3;

export const DAMAGE_BULLET = 0;
export const DAMAGE_ROCKET = 1;

// [damageType][armorClass] -> percent
export const TEST_ARMOR_TABLE: readonly (readonly number[])[] = [
  [100, 50, 150, 10],
  [200, 100, 25, 5],
];

const GUNNER_DAMAGE = 7;
export const GUNNER_COOLDOWN_TICKS = 3;
export const GUNNER_RANGE_TILES = 4;
export const GUNNER_SIGHT_TILES = 6;

function armedType(id: string, damageType: number): UnitTypeDef {
  return {
    id,
    armorClass: ARMOR_INFANTRY,
    maxHp: 1000,
    radius: TILE >> 2,
    speed: 64,
    sight: GUNNER_SIGHT_TILES * TILE,
    weapon: {
      damage: GUNNER_DAMAGE,
      damageType,
      targets: (1 << TEST_ARMOR_TABLE[0].length) - 1, // every armor class
      range: GUNNER_RANGE_TILES * TILE,
      cooldownTicks: GUNNER_COOLDOWN_TICKS,
    },
  };
}

function unarmedType(id: string, armorClass: number, maxHp: number, speed: number): UnitTypeDef {
  return { id, armorClass, maxHp, radius: TILE >> 2, speed, sight: GUNNER_SIGHT_TILES * TILE, weapon: null };
}

export const TYPE_GUNNER = 0;
export const TYPE_ROCKETEER = 1;
export const TYPE_TARGET_INFANTRY = 2;
export const TYPE_TARGET_LIGHT = 3;
export const TYPE_TARGET_HEAVY = 4;
export const TYPE_TARGET_BUNKER = 5;
export const TYPE_FRAGILE = 6;
export const TYPE_RUNNER = 7;

export const TEST_UNIT_TYPES: readonly UnitTypeDef[] = [
  armedType('test_gunner', DAMAGE_BULLET),
  armedType('test_rocketeer', DAMAGE_ROCKET),
  unarmedType('test_target_infantry', ARMOR_INFANTRY, 1000, 64),
  unarmedType('test_target_light', ARMOR_LIGHT, 1000, 64),
  unarmedType('test_target_heavy', ARMOR_HEAVY, 1000, 64),
  unarmedType('test_target_bunker', ARMOR_BUNKER, 1000, 64),
  unarmedType('test_fragile', ARMOR_INFANTRY, 1, 64),
  unarmedType('test_runner', ARMOR_INFANTRY, 100, 128),
];

/** Fixed-point coordinate of the centre of a tile column or row. */
export function tileCenter(tile: number): number {
  return tile * TILE + HALF_TILE;
}

export function tileOf(fixedPoint: number): number {
  return Math.floor(fixedPoint / TILE);
}

export function openMap(width: number, height: number): MapData {
  return { width, height, passable: new Uint8Array(width * height).fill(1) };
}

export function blockTile(map: MapData, tileX: number, tileY: number): void {
  map.passable[tileY * map.width + tileX] = 0;
}

export function isPassableTile(map: MapData, tileX: number, tileY: number): boolean {
  if (tileX < 0 || tileY < 0 || tileX >= map.width || tileY >= map.height) return false;
  return map.passable[tileY * map.width + tileX] === 1;
}

/** A vertical wall at column `wallX` with an open gap at rows [gapFrom, gapTo]. */
export function wallWithGap(map: MapData, wallX: number, gapFrom: number, gapTo: number): void {
  for (let y = 0; y < map.height; y++) {
    if (y < gapFrom || y > gapTo) blockTile(map, wallX, y);
  }
}

export function testConfig(map: MapData, playerTeams: readonly number[] = [0, 1]): SimConfig {
  return {
    seed: 12345,
    map,
    unitTypes: TEST_UNIT_TYPES,
    armorTable: TEST_ARMOR_TABLE,
    playerTeams,
  };
}
