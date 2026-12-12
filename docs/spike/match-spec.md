# Spike: match contract (day 5)

Status: contract for spike day 5 (2026-12-07). It extends [sim-spec.md](sim-spec.md); every rule of that contract stays in force. Scope: a complete match between two scripted computer players, without graphics, on a map made from files.

## 1. Goal and gate

| Gate | Pass |
|---|---|
| Full match | 20 of 20 seeds (1 to 20) end with a winner by elimination within 54,000 ticks (30 minutes of game time) |
| Determinism | The same seed gives the same hash sequence and the same result on every run |
| Regression | A world without the new features gives exactly the same hashes as before (`test/golden-hashes.test.ts` passes with its fixture unchanged) |
| Tick cost | `node bench/sim-tick-bench.ts --units 500 --ticks 3000 --seed 1` stays at a p95 of 1 ms or less |

Not in scope: rendering and input, fog of war for the computer players (they read the whole world), factions (both players use one set of types), builder units, power, upgrades, air units, repair, selling, walls.

All names, numbers and rules are original. Do not copy unit names, values or code from any existing game.

## 2. Layers and owners

| Path | Content | Rules |
|---|---|---|
| `src/sim/**` | The match rules: structures, blocked tiles, economy, production, defeat | sim-spec section 2 (integers, purity, determinism) |
| `src/data/**` | Type definitions of the match (`match-data.ts`) and their validation | no clocks, no randomness |
| `src/match/**` | Map file loader, match setup, match runner | deterministic, integers only in anything that reaches the simulation |
| `src/ai/**` | The scripted computer player | integers only, own seeded random generator, passes the purity checker |
| `tools/lib/png.mjs`, `tools/make-map.mjs`, `tools/bake-map.mjs`, `maps/<name>/` | Map pipeline | Node built-ins only |
| `bench/match.ts`, `bench/match-gate.ts` | Command-line runners | Node built-ins only |

## 3. Public API of the simulation

The types `StructureDef`, `HarvesterDef`, `BuildDef`, `ResourceNode`, `BuildCommand`, `TrainCommand`, `AnyCommand`, the optional fields `structure`, `harvester`, `build` of `UnitTypeDef` and the optional fields `resources`, `startCredits`, `maxUnitsPerPlayer` of `SimConfig` are already in `src/sim/types.ts`. Do not change them. Add the rest:

```ts
// World gets these public read-only fields.
export type World = {
  // ... existing fields
  readonly credits: Int32Array;          // per player
  readonly defeated: Uint8Array;         // per player; 1 = defeated (section 4.8)
  readonly rejected: Int32Array;         // per player; build and train commands that failed their checks
  readonly constructionLeft: Int32Array; // per entity; ticks until a structure is complete, 0 = complete or not a structure
  readonly cargo: Int32Array;            // per entity; credits a harvester carries
  readonly resourceCount: number;
  readonly resourceTileX: Int32Array;    // per resource node
  readonly resourceTileY: Int32Array;
  readonly resourceAmount: Int32Array;   // credits left; 0 = empty
};

export function issueCommand(world: World, command: AnyCommand): void;   // now takes every command kind
export function spawnStructure(world: World, typeIndex: number, owner: number, tileX: number, tileY: number): number;
export function canPlaceStructure(world: World, player: number, typeIndex: number, tileX: number, tileY: number): boolean;
export function productionQueueLength(world: World, structure: number): number;
export function isMatchOver(world: World): boolean;
export function winnerTeam(world: World): number;   // team id, or -1 when there is no single winner
```

- `spawnUnit` keeps its meaning for units and throws for a structure type. It uses the blocked tiles of section 4.1.
- `spawnStructure` creates a complete structure at no cost (for match setup). It throws when the type is not a structure or the footprint is not free (rule of `canPlaceStructure` without the build-range and prerequisite parts).
- `(tileX, tileY)` is always the top-left tile of the footprint. A structure's position is the centre of its footprint: `x = tileX * 1024 + footprint * 512`, the same for `y`.

## 4. Rules

### 4.1 Blocked tiles

A tile is blocked when the map tile is impassable or a live structure covers it. Movement, the spawn check, goal-tile resolution and flow fields all use the blocked tiles instead of `map.passable`.

When the set of blocked tiles changes (a structure is placed or dies), in the same tick step and before any unit moves:

1. every flow field that an order uses is rebuilt;
2. an order whose goal tile is now blocked is cleared (the unit becomes idle).

### 4.2 Structures

- A structure never moves, is never pushed and takes no part in separation. Units are kept out by the blocked tiles.
- `radius` of a structure type must equal `footprint * 512`, `speed` must be 0.
- Units and structures of other teams are targets like any enemy. For a target that is a structure, range and sight are measured to its edge: in range when `d^2 <= (range + targetRadius)^2`, in sight when `d^2 <= (sight + targetRadius)^2`, with `d` the distance between centres. For every other target the rules do not change. The nearest target is chosen by centre distance; ties go to the lower index.
- A structure with a weapon acquires and fires like a unit that stands still. A structure under construction does not fire.

### 4.3 Credits

Every player starts with `startCredits`. Credits never go below 0.

### 4.4 The `build` command

When the command runs, it is checked in this order. The first failed check drops the command and adds 1 to `rejected[player]`.

1. The player is not defeated.
2. `typeIndex` is a structure type with a `build` block.
3. The player owns a complete structure of every type in `build.requires`.
4. `credits[player] >= build.cost`.
5. `canPlaceStructure(world, player, typeIndex, tileX, tileY)`.

`canPlaceStructure` is true when all hold:

- the footprint is inside the map;
- no footprint tile is blocked;
- no live unit has its centre on a footprint tile, and no resource node is on a footprint tile;
- the centre of the footprint is at most `BUILD_RANGE = 14` tiles from the centre of a complete structure of that player (compare squared distances).

On success the cost is paid and the structure appears at once with `constructionLeft = build.ticks` and `hp = max(1, maxHp / 10)` (truncated). Each tick `constructionLeft` falls by 1 and the structure gains hit points so that, without damage, it reaches `maxHp` exactly on completion: after `t` construction ticks the total gain is `floor((maxHp - startHp) * t / ticks)`. Damage taken stays. A structure under construction blocks its tiles, can be attacked, counts as a structure for defeat, and does nothing else: it produces nothing, is no drop-off and satisfies no prerequisite.

### 4.5 The `train` command and production

Checks in this order (failure: drop the command, `rejected[player] += 1`):

1. The player is not defeated.
2. `structure` is a live, complete structure of that player.
3. `typeIndex` is listed in the structure's `produces` and has a `build` block.
4. The player owns a complete structure of every type in `build.requires`.
5. `credits[player] >= build.cost`.
6. The structure's queue has fewer than `QUEUE_LIMIT = 5` entries.
7. With `maxUnitsPerPlayer` set: the player's live units plus the entries in all its queues are fewer than the cap.

On success the cost is paid and the entry joins the queue. The first entry of a queue counts down `build.ticks`. At 0 the unit appears on the exit tile, idle, and the next entry starts.

Exit tile: of the tiles at Chebyshev distance 1 from the footprint that are not blocked, the one nearest to the centre of the map (squared distance between tile centres); ties go to the lower tile index (`tileY * width + tileX`). If that ring has no free tile, use distance 2, then 3. If there is still none, the entry waits and tries again on the next tick.

When a structure dies its queue is lost without refund.

### 4.6 Resource nodes

A node is a tile with an amount of credits. It is not an entity, blocks nothing and cannot be attacked. Two nodes never share a tile. A node with amount 0 stays in the arrays and is ignored.

### 4.7 Harvesters

A harvester (a type with a `harvester` block) has no weapon and runs this cycle by itself. "Nearest" compares squared distances; ties go to the lower index.

| State | Rule |
|---|---|
| Seek | If the cargo is full, go to Return. Else pick the nearest node with amount above 0, measured from the harvester to the node's tile centre, and move to that tile centre (arrival radius 1 tile): state To node. With no such node, wait and try again when `(entity index + tick) % 30 == 0`. |
| To node | When the move order has ended: if the harvester is within 1.5 tiles of the node's tile centre and the node is not empty, start Gather with a timer of `gatherTicks`; otherwise go to Seek. |
| Gather | Stand still. When the timer reaches 0, take `min(capacity - cargo, amount)` from the node. Then go to Return if the cargo is above 0, else to Seek. |
| Return | Pick the nearest complete drop-off structure of the owner (centre distance). Move to the dock tile: of the tiles at Chebyshev distance 1 from its footprint that are not blocked, the one nearest to the harvester. When the move order has ended: if the harvester is within `structure radius + 1.5 tiles` of the structure's centre and the structure is still a complete drop-off, add the cargo to the owner's credits and set the cargo to 0; in both cases go to Seek. With no drop-off or no free dock tile, wait and try again when `(entity index + tick) % 30 == 0`. |

A unit command (`move`, `attackMove`, `stop`) for a harvester replaces its automatic order. When that order has ended, the harvester goes back to Seek.

### 4.8 Defeat and the end of the match

At the end of every tick, after deaths: a player that has owned at least one structure and now has no live structure (complete or under construction) is defeated. Its remaining units are removed in the same step, its queued commands are ignored from then on.

- `isMatchOver(world)`: at least one player is defeated and at most one team still has an undefeated player.
- `winnerTeam(world)`: the team id when exactly one team has an undefeated player and the match is over; otherwise -1 (also when the last teams fall in the same tick).

A player that never owned a structure is never defeated. So worlds without structures behave as before.

### 4.9 One tick, in this order

1. Commands of this tick, ordered by (player, seq).
2. Construction and production, by ascending entity index (new units appear here).
3. Flow fields and orders, if the blocked tiles changed in steps 1 or 2 (section 4.1).
4. Harvesters, by ascending entity index.
5. Spatial grids.
6. Target acquisition.
7. Combat.
8. Movement.
9. Deaths. If a structure died, the blocked tiles change: apply section 4.1 now.
10. Defeat.
11. `tick += 1`.
12. Vision (milestone-1 section 3.8, `src/sim/vision.ts`): each player's tiles seen now get the new tick, then each player's remembered enemy structures are refreshed. Not hashed: no rule reads it.

### 4.10 Hash and regression

`hashWorld` covers all new state that can change future ticks: credits, defeat flags and the "has owned a structure" flags, rejected counters, node amounts, and per entity the construction time left, cargo, harvester state with its timer and its node or drop-off, and the production queue with its timer.

Regression rule: for a world that uses none of the new features (no structure type, no harvester type, no resources, `startCredits` absent or 0), `hashWorld` and every tick must give exactly the values they gave before this contract. Mix the new state after the existing state, and only for a world that uses a new feature. `test/golden-hashes.test.ts` must pass with its fixture unchanged.

### 4.11 Validation in `createWorld`

Invalid input throws; nothing is repaired. Add: `footprint` 1 to 8; a structure has `speed` 0 and `radius = footprint * 512`, any other type has `speed` of 1 or more; a harvester has no weapon and is not a structure; `capacity` and `gatherTicks` at least 1; `produces` holds valid indices of non-structure types that have a `build` block; `requires` holds valid indices of structure types; `cost` 0 to 1,000,000; `ticks` 1 to 100,000; nodes are inside the map, on passable tiles, with amount 1 to 1,000,000,000, at most 4,096 nodes, no two on one tile; `startCredits` 0 to 1,000,000,000; `maxUnitsPerPlayer` at least 1.

## 5. Match data (`src/data/match-data.ts`)

One set of types for both players. The four combat units keep their values from `src/data/index.ts` and get a `build` block. Structures use the armor class `structure` and have no weapon.

| id | Kind | Cost | Ticks | Requires | Other values |
|---|---|---|---|---|---|
| `headquarters` | structure, 4 x 4 | 3,000 | 1,800 | none | drop-off; trains `harvester`; 3,000 hit points |
| `barracks` | structure, 3 x 3 | 500 | 450 | `headquarters` | trains `infantry_rifle`, `infantry_rocket`; 1,200 hit points |
| `factory` | structure, 3 x 3 | 1,200 | 750 | `barracks` | trains `vehicle_scout`, `vehicle_tank`; 1,800 hit points |
| `harvester` | unit | 500 | 300 | none | capacity 250, gather 90 ticks, speed 72, 300 hit points, armor `light`, radius 512, sight 5 tiles, no weapon |
| `infantry_rifle` | unit | 100 | 150 | none | |
| `infantry_rocket` | unit | 200 | 210 | none | |
| `vehicle_scout` | unit | 400 | 300 | none | |
| `vehicle_tank` | unit | 800 | 450 | none | |

Match constants: `startCredits` 2,500; `maxUnitsPerPlayer` 80; each player starts with one complete `headquarters` and 2 harvesters.

The file exports the validated data in the shape the simulation takes (`unitTypes`, `armorTable`) plus the match constants, and a lookup of a type index by id. Validation is strict, as in `src/data/index.ts`: unknown keys, missing keys, wrong types and values out of range are errors. The raw data names other types by id (`produces`, `requires`); validation turns ids into indices.

These numbers are placeholders for the spike. Tune them only if the gate needs it, and report every change.

## 6. Map files

A map lives in `maps/<name>/`:

| File | Content |
|---|---|
| `height.png` | 8-bit grayscale, `size` x `size` pixels, one pixel per tile |
| `blend.png` | 8-bit RGBA, same size: red = grass, green = dirt, blue = rock weight (alpha 255). Used by the renderer only |
| `entities.json` | `{ "name", "waterLevel", "maxSlope", "players": [{ "tileX", "tileY" }], "resources": [{ "tileX", "tileY", "amount" }] }`; a player's tile is the top-left tile of its headquarters |
| `map.json` | Baked from the three files above; the only file the simulation reads |

Passable rule of the bake: a tile is impassable when its height is below `waterLevel`, or when the largest absolute height difference to one of its 4 neighbours is above `maxSlope`.

`map.json`: `{ "format": 1, "name", "width", "height", "passable": "<base64 of width * height bytes, row-major, 1 = passable>", "players": [...], "resources": [...], "sources": { "height.png": "<sha256>", "blend.png": "<sha256>", "entities.json": "<sha256>" } }`.

Tools (plain JavaScript, Node built-ins only):

- `tools/lib/png.mjs`: `encodePng({ width, height, channels, data })` and `decodePng(bytes)` for 8-bit grayscale, RGB and RGBA without interlace, with `node:zlib`. Decoding checks the signature and every CRC and throws on any feature it does not support.
- `tools/make-map.mjs --name <name> --seed <n> --size <n>`: writes the three source files from a seeded integer generator. The map has point symmetry (a half turn maps it onto itself), so both sides are equal. It has hills, and water or ridges that leave at least two routes between the bases. Per player: 2 nodes about 8 to 10 tiles from the headquarters (12,000 credits each) and 1 node about 25 tiles away (12,000); in the middle 2 nodes of 20,000. The same arguments give byte-identical files.
- `tools/bake-map.mjs --name <name>`: reads the three files, writes `map.json`. It fails when: sizes differ; a headquarters footprint with a ring of 2 tiles around it is not fully passable; a start cannot reach another start; a node is not on a passable tile or cannot be reached from every start.

`src/match/map-file.ts`: `parseMapFile(json: unknown): MatchMap` with strict validation, where `MatchMap = { name: string; map: MapData; players: { tileX: number; tileY: number }[]; resources: ResourceNode[] }`. It decodes base64 with `atob` and has no Node import, so it also runs in a browser.

The spike's map is `maps/spike-crossing/` with `--seed 1 --size 128`. The four files are checked in.

## 7. Computer player (`src/ai/index.ts`)

```ts
export type AiPlayer = { readonly player: number; think(world: World): void };
export function createAiPlayer(options: { player: number; seed: number }): AiPlayer;
```

Rules for the code:

- Deterministic. Integers only. Its own seeded generator; no `Math.random`, no clocks.
- It reads only the public fields and functions of the simulation and the world's `config`. It finds the roles of types from the definitions (`structure`, `harvester`, `build`, `produces`), not from ids.
- It acts only through `issueCommand`, with `tick = world.tick` and its own rising `seq`.
- `node tools/check-sim-purity.mjs src/ai` passes. The checker gets an option that allows the import of `../sim/index.ts` for this folder.

Behaviour. It thinks every 15 ticks; the first think of player `p` is at tick `p`.

1. **Economy.** Keep a target number of harvesters alive or queued (4 plus a seeded 0 to 2).
2. **Build order.** Barracks, then factory. If the headquarters is lost and credits allow, build a new one.
3. **Army.** While a production structure has fewer than 2 queued entries and credits allow, train a combat unit. The choice follows seeded weights fixed at creation (more infantry, more vehicles, or mixed). Keep back the cost of the next structure in the build order.
4. **Staging.** New combat units attack-move to a point between the base and the centre of the map.
5. **Attack.** When the number of combat units reaches the attack size (seeded 8 to 14), all combat units attack-move to the nearest enemy structure, measured from the mean position of the army. During an attack, every think sends idle combat units to the nearest enemy structure again, so the army hunts until no enemy structure is left. The attack ends when the army falls below a third of its size at launch; the next attack size is 4 larger (at most 40).
6. **Defence.** When an enemy combat unit is within 12 tiles of an own structure and no attack runs, all combat units attack-move to it.
7. **Placement.** Try tiles in a fixed square spiral around the headquarters, up to 12 tiles out. Take the first where `canPlaceStructure` holds, the ring of 1 tile around the footprint has no blocked tile, and no resource node is within 3 tiles of the footprint. The free ring keeps the base open for units.

No rule may give a win without elimination. If a seed does not end, change the behaviour or its numbers, not the definition of winning.

## 8. Match runner (`src/match/match.ts`)

```ts
export type MatchOptions = { seed: number; map: MatchMap; maxTicks: number };
export type AiPlayer = { readonly player: number; think(world: World): void };
export type AiFactory = (options: { player: number; seed: number }) => AiPlayer;
export type MatchResult = {
  seed: number;
  ticks: number;                 // world.tick at the end
  winner: number | null;         // player index
  reason: 'elimination' | 'time-limit' | 'draw';
  finalHash: number;
  players: { credits: number; units: number; structures: number; defeated: boolean }[];
};
export type Match = { readonly world: World; step(): void; readonly over: boolean; result(): MatchResult };
export function createMatch(options: MatchOptions, createAi: AiFactory): Match;
export function runMatch(options: MatchOptions, createAi: AiFactory): MatchResult;
```

`src/match/**` does not import `src/ai/**`, and `src/ai/**` imports only `../sim/index.ts`: the caller passes the factory. The command-line runners pass `createAiPlayer`; tests pass scripted players. Both folders declare the same `AiPlayer` shape; TypeScript's structural typing makes them fit.

- Setup: two players on different teams; the world from `MatchMap` and the match data; per player a complete headquarters at its start tile and 2 harvesters on free tiles next to it (the exit-tile rule of section 4.5, applied twice).
- Each computer player gets a seed derived from the match seed and its player index by an integer mix, so the two differ.
- `step()`: every computer player thinks, in ascending player order, then the simulation steps once.
- The match ends when `isMatchOver` is true (`reason: 'elimination'`, or `'draw'` when `winnerTeam` is -1) or at `maxTicks` (`'time-limit'`, no winner).

Command line:

- `node bench/match.ts --seed 1 [--max-ticks 54000] [--map spike-crossing]` prints one JSON line: the `MatchResult` plus `wallMs`.
- `node bench/match-gate.ts [--seeds 20] [--max-ticks 54000] [--map spike-crossing]` runs seeds 1 to N, prints a Markdown table (seed, winner, reason, ticks, minutes of game time, final hash, wall time), writes one JSON line per seed to `results/match-gate-seeds1-<N>.jsonl`, and exits with code 1 unless every seed ended by elimination.

## 9. Tests

| File | Covers |
|---|---|
| `test/structures.test.ts` | blocked tiles, placement rule, flow fields after a structure appears or dies, range to the edge of a structure, construction progress, `spawnStructure` |
| `test/economy.test.ts` | harvester cycle with exact credit amounts, empty node, lost drop-off, start credits |
| `test/production.test.ts` | every check of `build` and `train` with `rejected`, queue order and limit, exit tile rule, unit cap, queue lost with the structure |
| `test/defeat.test.ts` | defeat, removal of units, `isMatchOver`, `winnerTeam`, the draw case, a world without structures |
| `test/match-data.test.ts`, `test/png.test.ts`, `test/map-pipeline.test.ts` | data validation; PNG round trip and error cases; make and bake are deterministic, the baked map loads |
| `test/ai.test.ts` | the computer player is deterministic, builds its base, trains units and launches an attack |
| `test/match.test.ts` | setup, a short match with scripted players, same seed gives the same hash sequence, different seeds differ |

Tests assert exact values where this contract defines them. Existing tests stay; change one only where a rule of this contract changes its expected value, and say so in the report.

## 10. Amendments after implementation (2026-12-07)

The implementation found gaps and one error in this contract. These decisions are now part of it; where a line here differs from a section above, this line wins.

| Section | Decision |
|---|---|
| 3 | Unit commands ignore structures. `issueCommand` throws for an index outside its range; a valid index of the wrong kind is rejected when the command runs. |
| 4.2 | An armed structure gives up a target that stays out of range for `CHASE_PATIENCE_TICKS`, like a unit, so it can pick another. |
| 4.3 | Credits are capped at 2^31 - 1. |
| 4.4, 4.5 timing | The tick of the command is the first construction or production tick. A structure with `ticks` N is complete at the end of tick T + N - 1; the first unit of a queue appears in tick T + N - 1. |
| 4.4, 4.5 full world | With no free entity index, a `build` is rejected and counts in `rejected`; a finished queue entry waits, as with a blocked exit tile. |
| 4.4 against 4.6 | An empty node still blocks placement. |
| 4.5 exit tile | The distance runs from the tile centre to the exact centre point of the map (`width * 512`, `height * 512`). |
| 4.7 Return | **Error in the table above.** The harvester unloads when `|dx|` and `|dy|` to the structure's centre are each at most `radius + 1.5 tiles` (a square). The round check cannot be met from a corner dock tile. |
| 4.7 | A Return that fails with a part load goes to Seek, so the harvester gathers again. |
| 4.8 | `build` and `train` of a defeated player count in `rejected`; its unit commands are dropped without a count. |
| 4.10 | The match state also joins the hash when a `build` or `train` command is scheduled. |
| 6 | The map tools take `--maps-dir <dir>` and import `src/data/match-data.ts` and `src/match/map-file.ts`. The raw match data lists `structure`, `harvester` and `build` on every type, with `null` when absent. The headquarters top-left tiles are (16,16) and (108,108). |
| 7 placement | The spiral is mirrored per player, so that point-symmetric starts get point-symmetric bases. Extra rule: no structure within 2 tiles of the straight lane from an own drop-off to a node within 28 tiles. |
| 7 attack | Extra launch conditions: the army did not grow for 1,800 ticks; or it has at least 4 units and 3 times the enemy's combat units. During an attack with no damage to an enemy structure for 1,800 ticks, the army switches to the next-nearest structure. Survivors return to the staging point. |
| 7 other | A lost barracks or factory is rebuilt too. The staging point is 30% of the way from the first structure to the map centre. A harvester that moves but stays within a quarter tile for 20 thinks gets a move 2 tiles to its right. |
| 8 | `step()` after the end throws; `result()` before the end throws. Setup marks the first harvester's tile as taken before it applies the exit rule again. An elimination on the last allowed tick counts as elimination. `MatchResult.players[].units` counts live non-structure entities. |

Known defects, open:

1. **Start-corner bias: fixed on 2026-12-07 by the half-turn rules of section 11.** Before: the bottom-right start won 275 of 400 matches (68.8%; seeds 1 to 200, normal and swapped starts). After: 200 of 400, exactly, because a match with swapped starts is now the half turn of the normal match at every tick.
2. **Harvesters that meet exactly head-on push each other back for good.** The computer player works around it (lane rule, nudge); the movement rule itself is unchanged.
3. **No rule for a match where both players have no units, no credits and no resources left.** Not seen in 400 matches.
4. The match setup and the computer player copy the simulation's exit-tile and blocked-tile logic. Sharing it needs a public helper in section 3.

## 11. Half-turn symmetry (2026-12-07)

Why: on a point-symmetric map a rule that always prefers the lower tile index, or always puts a point on a tile boundary on the same side, treats the two starts differently. The largest effect came from two rules together: a headquarters of 4 x 4 tiles has its centre on a tile boundary, and an attack-move to that centre resolved to the back of one headquarters and to the front of the other.

**Rule.** A half turn maps the point `(x, y)` to `(width * 1024 - x, height * 1024 - y)`, tile index `t` to `width * height - 1 - t` and direction `d` to `(d + 4) mod 8`. Every rule of the simulation, of the match setup and of the computer player must commute with it: the half turn of a situation gives the half turn of the result. Only the exact centre point of the map is exempt.

Near half and far half:

- A tile `t` is on the far half when `2 * t >= width * height`.
- A point is on the far half when `2 * y > height * 1024`, or `2 * y = height * 1024` and `2 * x > width * 1024`.

| Where | Rule |
|---|---|
| Tile of a position (goal of `move` and `attackMove`, flow lookup, the slide test of movement, units on a footprint) | Inside a tile: `p >> 10`. A position exactly on a tile boundary belongs to the tile on the side of the nearer map edge: `p >> 10` when `2 * p < side * 1024`, `(p - 1) >> 10` when `2 * p > side * 1024`. On the centre line of the axis the other coordinate decides: far half gives `(p >> 10) - 1`, else `p >> 10`. |
| Movement | A unit may move to a point only when `0 < x < width * 1024` and `0 < y < height * 1024`. |
| "Ties go to the lower tile index" (sections 4.5, 4.7, 8 and the impassable goal of sim-spec section 6) | Lower tile index when the reference is on the near half, higher when it is on the far half. The reference is: the structure's centre for the exit tile, the setup's harvester tiles and the dock tile; the requested goal tile for an impassable goal; the harvester's position for the nearest node, where a tie compares the tile index of the nodes, not their place in the list. |
| Flow field | Equal-cost directions: the first in the order 0, 1, ..., 7 when the goal tile is on the near half, the first in the order 4, 5, 6, 7, 0, 1, 2, 3 when it is on the far half. |
| Separation | Two units on the same point: the push direction `(5 * low + 3 * high) mod 8` gets `+ 4` when the point is on the far half. |
| Computer player | The mean position of the army on each axis is `centre + trunc((sum - n * centre) / n)`. The target of the harvester nudge is clamped to `[1, side * 1024 - 1]`. |
| Ties by entity index or player index | Unchanged. With swapped starts a unit and its twin have the same index, so these ties cannot favour a corner. |

`isFarPoint` joins the public API of the simulation (the match setup needs it).

Tests: `test/symmetry.test.ts` (the helpers, the impassable goal on every tile of a point-symmetric map, flow fields with ties) and `test/side-symmetry.test.ts` (for seeds 1 to 6, the match with swapped starts equals the half turn of the normal match at every tick: positions, hit points, states, cargo, construction, credits; about 2 seconds). The second test fails on the old rules at setup.

These rules changed the hashes of old worlds (the tile of a boundary position and the slide test), so `test/fixtures/golden-hashes-seed1.json` was written again on purpose.

Limits:

- The rules cover a half turn only: two players on a point-symmetric map. A map for four players with quarter-turn symmetry, or a mirror-symmetric map, needs tie rules that are stated relative to the unit or the command point (for example "the free tile nearest to the exact point of the command"), not relative to a half of the map. One agent built such a rule for the impassable goal; it also removed the bias in the measurement (192 of 400) and reads more naturally for a player. It was not adopted here because the index rule is simpler and gives exact symmetry.
- Rules that break ties by entity index are not symmetric between the two players inside one match (a mirror match with two identical computer players breaks in 3 of 20 seeds at the same-point push). The swapped-start measurement shows no effect of the player index (198 of 400).
- Other maps, odd map sides and the exact map centre point were not measured.

