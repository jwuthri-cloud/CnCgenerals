# Spike: simulation core specification

Status: contract for the spike (2026-12-07). Scope: enough simulation to measure tick cost and determinism with two armies that attack-move into each other. It is not the full game.

## 1. Goals and gates

| Gate | Pass |
|---|---|
| Tick cost in Node | p95 of 10 ms or less at 500 units; 20 ms or less at 1,000 units; first tick 200 ms or less |
| Determinism | The same seed and commands give the same hash sequence on every run and every JavaScript engine |
| Purity | The simulation folder passes `tools/check-sim-purity.mjs` |

## 2. Hard rules for `src/sim/**`

1. **Integers only.** Every stored value and every intermediate result is an integer. No floating-point literals, no `Float32Array` or `Float64Array`, no `/` without an integer conversion in the same expression.
2. **Allowed `Math` members only:** `Math.imul`, `Math.abs`, `Math.min`, `Math.max`, `Math.floor`, `Math.trunc`, `Math.sign`, `Math.clz32`. Every other member is banned, including `sin`, `cos`, `atan2`, `sqrt`, `pow`, `hypot`, `random` and `round`.
3. **No clocks and no environment:** no `Date`, `performance`, timers, `console`, DOM, Node APIs or dynamic `import()`.
4. **No imports from outside `src/sim/`.** Data is passed in through `SimConfig`.
5. **Deterministic order.** Iterate entities by ascending index. Never iterate a `Map`, `Set` or object whose insertion order depends on anything but the simulation itself. Sort with a comparator that is a total order (tie-break by entity index).
6. **No allocation in the per-tick path** after warm-up, except when a new flow field is built.
7. **Erasable TypeScript only:** no `enum`, no `namespace`, no parameter properties, no decorators. Relative imports end in `.ts`. The code must run with `node file.ts` (Node 26 type stripping) and compile with TypeScript 6 in strict mode.
8. Keep products below 2^53. Use `Math.imul` only where 32-bit wrap-around is wanted (hash, random numbers).

## 3. Units of measure

| Quantity | Unit |
|---|---|
| Time | ticks; 30 ticks per second (`TICKS_PER_SECOND = 30`) |
| Map | tiles; `width` x `height` |
| Position, range, radius | fixed point: 1 tile = 1024 (`FP_ONE = 1024`, `FP_SHIFT = 10`) |
| Speed | fixed-point units per tick |
| Angle | 0 to 1023 for a full circle; 0 points to +x, 256 points to +y |
| Percent | integer percent (100 = unchanged) |

## 4. Public API (`src/sim/index.ts`)

```ts
export const TICKS_PER_SECOND = 30;
export const FP_SHIFT = 10;
export const FP_ONE = 1024;

export type MapData = {
  width: number;            // tiles
  height: number;           // tiles
  passable: Uint8Array;     // length width*height, row-major, 1 = ground units may enter
};

export type WeaponDef = {
  damage: number;           // hit points per shot before armor
  damageType: number;       // row index into armorTable
  range: number;            // fixed point
  cooldownTicks: number;    // ticks between shots, at least 1
};

export type UnitTypeDef = {
  id: string;               // unique name, for tools only
  armorClass: number;       // column index into armorTable
  maxHp: number;
  radius: number;           // fixed point, body radius for separation
  speed: number;            // fixed point per tick
  sight: number;            // fixed point, also the acquire range
  weapon: WeaponDef | null;
};

export type SimConfig = {
  seed: number;                                  // unsigned 32-bit
  map: MapData;
  unitTypes: readonly UnitTypeDef[];
  armorTable: readonly (readonly number[])[];    // [damageType][armorClass] -> percent
  playerTeams: readonly number[];                // team id per player; same team = allies
  maxEntities?: number;                          // default 8192
};

export type CommandType = 'move' | 'attackMove' | 'stop';

export type Command = {
  tick: number;             // tick at which the command runs; must be >= world.tick
  player: number;
  seq: number;              // per-player sequence number, for a total order
  type: CommandType;
  units: readonly number[]; // entity indices; dead or foreign units are ignored
  x: number;                // fixed point goal (ignored for 'stop')
  y: number;
};

export type World = {
  readonly config: SimConfig;
  tick: number;
  readonly capacity: number;
  highWater: number;        // indices >= highWater were never used
  // structure of arrays, index = entity index
  readonly alive: Uint8Array;
  readonly typeIndex: Uint16Array;
  readonly owner: Uint8Array;
  readonly x: Int32Array;
  readonly y: Int32Array;
  readonly facing: Uint16Array;
  readonly hp: Int32Array;
  readonly state: Uint8Array;   // one of the STATE_* constants
  // further fields are private to the simulation
};

export const STATE_IDLE = 0;
export const STATE_MOVING = 1;
export const STATE_ATTACKING = 2;

export function createWorld(config: SimConfig): World;
export function spawnUnit(world: World, typeIndex: number, owner: number, x: number, y: number): number; // entity index
export function issueCommand(world: World, command: Command): void;
export function step(world: World): void;                 // advance exactly one tick
export function hashWorld(world: World): number;          // unsigned 32-bit
export function countAlive(world: World, owner: number): number;
```

`createWorld` and `issueCommand` validate their input and throw an `Error` with a clear message on invalid data (bad sizes, unknown indices, command in the past). They do not repair input.

## 5. One tick, in this order

1. **Commands.** Run the commands scheduled for this tick, ordered by `(player, seq)`. `move` and `attackMove` give each listed live unit of that player the order and the goal, and attach a flow field for the goal tile. `stop` clears the order.
2. **Spatial index.** Rebuild a uniform grid of buckets over all live entities with a counting sort, so that each bucket lists entities by ascending index.
3. **Target acquisition.** A unit with a weapon looks for a target when it has none, or when its target is dead or out of sight. Stagger the search: unit `i` searches on ticks where `(i + tick) % 8 == 0`. Target = the nearest live enemy inside `sight`; ties go to the lower index. Units on `move` orders do not acquire. Idle units and `attackMove` units do.
4. **Combat.** A unit with a live target inside weapon range stops, turns to face it, and fires when its cooldown is 0. Damage = `damage * armorTable[damageType][armorClass of target] / 100`, truncated, at least 1. Hits are instant. Hit points are reduced at once; removal waits for step 6. A unit whose target is in sight but out of range moves toward it.
5. **Movement.** A unit with an order and no target in range follows its flow field: it takes the direction of its current tile, moves `speed` per tick, and never enters an impassable tile (slide along the blocked axis; stay if both are blocked). Separation pushes overlapping units apart using the spatial index, with a per-tick cap. A unit arrives when it is within one tile of the goal, or within a radius that grows with the number of units sharing the order, so that a group settles around the goal. On arrival the order is cleared.
6. **Deaths.** Remove entities with `hp <= 0`: clear `alive`, push the index on the free stack. Spawning reuses the most recently freed index.
7. `tick += 1`.

## 6. Flow fields

- One field per goal tile. All units of one command share it.
- Build: breadth-first from the goal over passable tiles with integer step costs (10 straight, 14 diagonal; no corner cutting past an impassable tile), using a bucket queue. Store one direction (0 to 7, or 255 for "no path") per tile.
- Cache up to 64 fields, keyed by goal tile; evict the least recently used. Building happens in the command step of the tick. This is the expected cost spike of a "first tick".
- If the goal tile is impassable, use the nearest passable tile (search by rings; ties by lowest tile index on the near half of the map and by highest on the far half: the half-turn rules of [match-spec.md](match-spec.md), section 11, which also set the tile of a position on a tile boundary, the tie between flow directions and the push of two units on one point).

## 7. Randomness and hashing

- One random stream in the world state: a 32-bit generator built on `Math.imul` (for example xorshift or PCG), seeded from `config.seed`. The spike uses it only where the rules above say "random" (currently nowhere in the tick; keep it in the state and the hash).
- `hashWorld`: FNV-1a (32-bit, `Math.imul`) over `tick`, the random state, and for each live entity in ascending index: index, `typeIndex`, `owner`, `x`, `y`, `facing`, `hp`, `state`, order, goal, target and cooldown. Return an unsigned value (`>>> 0`).

## 8. Files and owners

| Path | Content |
|---|---|
| `src/sim/**` | The simulation. Entry point `src/sim/index.ts` |
| `src/data/**` | Unit types and the armor table for the spike, with strict validation (unknown keys are errors) |
| `src/scenario/**` | Seeded map generator and the two-army scenario builder |
| `test/**` | `node:test` suites |
| `bench/**` | Tick benchmark |
| `tools/**` | Build (type stripping to `dist/`), static server, purity check |
| `src/web/**`, `public/**` | Browser pages for the hash test and the worker timing test |

## 9. Scenario API (`src/scenario/index.ts`)

```ts
import type { SimConfig, World, Command } from '../sim/index.ts';

export type ScenarioOptions = {
  seed: number;
  unitsPerSide: number;     // 250 gives 500 units in total
  mapSize?: number;         // tiles per side, default 256
};

export type Scenario = {
  config: SimConfig;
  spawns: readonly { typeIndex: number; owner: number; x: number; y: number }[];
  commands: readonly Command[];   // attack-move orders that send each army at the other
};

export function buildScenario(options: ScenarioOptions): Scenario;
export function startScenario(scenario: Scenario): World;   // createWorld + spawnUnit + issueCommand
```

- The map generator uses its own integer generator seeded from `seed`. It produces obstacles that force paths to bend: for example a band of impassable tiles across the middle with three gaps, plus scattered blocks. Both start areas must be connected.
- Armies start in opposite corners in blocks, with a fixed mix of the four unit types of `src/data`.
- Commands: at tick 0, each army gets `attackMove` orders to the enemy start area, split in at least 3 groups with different goals, so that several flow fields are built.

## 10. Data (`src/data/index.ts`)

Four generic unit types and four armor classes, original names, values chosen for a readable counter table (not copied from any game):

| Type | Armor class | Role |
|---|---|---|
| `infantry_rifle` | infantry | cheap, good against infantry |
| `infantry_rocket` | infantry | slow fire, good against vehicles |
| `vehicle_scout` | light | fast, light gun |
| `vehicle_tank` | heavy | slow, strong against vehicles, weak against infantry |

Damage types: `bullet`, `rocket`, `shell`. The armor table uses blunt percent values such as 25, 50, 100, 150.

## 11. Benchmark output (`bench/sim-tick-bench.ts`)

`node bench/sim-tick-bench.ts --units 500 --ticks 3000 --seed 1` prints one JSON line:

```json
{"units":500,"ticks":3000,"seed":1,"firstTickMs":0,"p50Ms":0,"p95Ms":0,"p99Ms":0,"maxMs":0,"meanMs":0,"aliveEnd":[0,0],"finalHash":0,"node":"v26.13.0"}
```

Timing uses `performance.now()` around each `step` call, outside the simulation code. "First tick" is the tick that runs the first commands.
