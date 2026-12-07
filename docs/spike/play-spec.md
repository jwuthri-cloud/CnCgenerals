# Match page contract: a person plays the match in the browser

Status: contract for the build of 2026-12-07. It closes the last open row of the spike: "HTML command bar and minimap on the real match" ([spike-log.md](spike-log.md)). The rules of the match are in [match-spec.md](match-spec.md); the render parts that exist are in [render-spec.md](render-spec.md). The shared types are already written in `src/play/protocol.ts` and `src/play/types.ts`. Do not change them.

## 1. Goal and gate

The page `/play.html` runs a real match of the simulation in a Web Worker and draws it with Babylon.js. A person plays player 0 against the scripted computer player. With `watch=1`, two computer players play and the person only looks.

The step passes when all of these hold (section 15 has the exact checks):

1. A watch match in the browser gives the same hashes, the same winner and the same end tick as the same match in Node.
2. A match with human commands (at least one `build`, one `train` and one `move`) runs again in Node from its replay file and gives the same hashes.
3. The command bar and the minimap show the data of the match, not mock data, and a person can select units, give orders, place a structure and train a unit with the mouse.
4. The frame time stays at or below 16.7 ms (p95) during a match.
5. The existing tests, the golden hash fixture, the match gate and the benchmark pages do not change their results.

## 2. Scope

In scope: one map (`spike-crossing`), two players, the eight types of `src/data/match-data.ts`, the five commands of the simulation (`move`, `attackMove`, `stop`, `build`, `train`), fog of war for the person, a replay file.

Not in scope (section 16): real 3D models, sound, rally points, cancel, sell, repair, an attack order on one target, patrol, saved games, multiplayer, the three factions.

The game is original. Do not copy names, art, layouts or text of an existing game.

## 3. Layers, folders and owners

| Layer | Folder | May import | Owner |
|---|---|---|---|
| Simulation additions | `src/sim/inspect.ts`, small changes in `src/sim/production.ts`, `src/sim/index.ts`, `src/match/map-file.ts` | as `src/sim` today | core |
| Session, snapshot, replay | `src/play/session.ts`, `src/play/snapshot.ts`, `src/play/replay.ts` | `src/sim/index.ts`, `src/match`, `src/data`, `src/play/protocol.ts` | core |
| Worker | `src/web/play-worker.ts` | the above, `src/ai/index.ts` | core |
| Replay check tool | `bench/play-report.ts` | built code in `dist/` | core |
| Page logic (no DOM, no Babylon.js) | `src/play/convert.ts`, `view.ts`, `sight.ts`, `heightfield.ts`, `picking.ts`, `hit-test.ts`, `controller.ts`, `hud-model.ts`, `minimap-model.ts` | `src/sim/index.ts` (types and constants), `src/play/protocol.ts`, `src/play/types.ts` | logic |
| Render parts | `src/render/match/**`, the harvester in `src/render/units/vehicles.ts`, kind tables in existing render files, `tools/build.mjs` | `src/play` (logic), `src/render`, `@babylonjs/core` | render |
| DOM parts | `src/web/play/**`, `public/play.html`, `public/play.css` | `src/play`, `src/data/match-data.ts`, `src/sim/index.ts` (types and constants), `src/match/match.ts` (types) | ui |
| Page entry | `src/web/play-page.ts`, `src/web/play-options.ts`, type-check configs, `public/index.html` | everything above | integrator |

Rules for every layer:

- TypeScript, erasable syntax only, strict; relative imports end in `.ts`. No new npm package.
- The simulation is the only authority. Nothing outside the worker changes the world. The page sends intents and draws snapshots.
- `src/play/session.ts`, `snapshot.ts` and `replay.ts` use no clock, no randomness and no floating-point value.
- No silent fallback: invalid input throws an `Error` with a clear message. The page shows it in `#status` as `ERROR: <message>`.
- The existing benchmark pages (`/render.html`, `/gate.html`, `/asset-sheet.html`) must draw and measure exactly what they did before. Changes to files they use are additive only.

## 4. Conventions

- World units: 1 unit = 1 tile. World x = simulation x / 1024, world z = simulation y / 1024, y is up. Tile (tileX, tileY) covers world x in [tileX, tileX + 1) and z in [tileY, tileY + 1).
- Angles: simulation `facing` is 0 to 1023; radians = `facing * 2 * PI / 1024`; 0 points to +x and a quarter turn to +z. This is the convention of `UnitFeed`.
- Terrain height: world height of a tile = `heights[tile] * HEIGHT_SCALE` (0.1). The water surface is at `(waterLevel - 0.5) * HEIGHT_SCALE`.
- The default camera sits on the -z side and looks toward +z, so +x is right and +z is "up" on the screen and on the minimap. Player 0 starts at the bottom left.
- Colours: player 0 is blue (`#2f6fe4`), player 1 is red (`#d8433a`), as in `src/render/units/instancing.ts`.
- An entity is named by an `EntityRef` (`id` = entity index, `serial`). The simulation reuses the index of a dead entity, so an index alone is not an identity.
- Labels of the types (in `src/play/hud-model.ts`): `headquarters` "Headquarters", `barracks` "Barracks", `factory` "Factory", `harvester` "Harvester", `infantry_rifle` "Rifleman", `infantry_rocket` "Rocket soldier", `vehicle_scout` "Scout car", `vehicle_tank` "Tank".

## 5. Simulation additions (`src/sim/inspect.ts`, exported from `src/sim/index.ts`)

Read-only functions. They change no state and no rule, so every existing hash stays the same.

```ts
export function buildRefusal(world: World, player: number, typeIndex: number, tileX: number, tileY: number): BuildRefusal | null;
export function trainRefusal(world: World, player: number, structure: number, typeIndex: number): TrainRefusal | null;
export function entityTarget(world: World, entity: number): number;                              // entity index, or -1
export function productionQueueEntry(world: World, structure: number, slot: number): number;     // type index
export function productionTicksLeft(world: World, structure: number): number;                    // of the first entry; 0 when the queue is empty or the entry waits
```

- `buildRefusal` and `trainRefusal` return the first failed check of match-spec sections 4.4 and 4.5, in that order, or null when the command would pass now. `executeBuild` and `executeTrain` must use the same check code, so that the answer and the command cannot differ.
- Arguments are validated like the arguments of `issueCommand` (integers, in range); a bad argument throws. `productionQueueEntry` throws for a slot at or past the queue length.
- `BuildRefusal` and `TrainRefusal` are already in `src/sim/types.ts`, and `src/sim/index.ts` already exports them and `QUEUE_LIMIT` (5).
- `src/match/map-file.ts` gets `readMapSources(json: unknown): Record<string, string>`: the validated `sources` block of a map file.

## 6. Session and replay (`src/play/session.ts`, `src/play/replay.ts`)

```ts
export type SessionOptions = {
  seed: number;
  map: MatchMap;
  mapSources: Readonly<Record<string, string>>;
  humanPlayer: number | null;
  maxTicks: number;
};
export type Session = {
  readonly world: World;
  readonly humanPlayer: number | null;
  readonly over: boolean;
  /** Per entity index (length world.capacity): how many entities have used the index. 0 = never used. */
  readonly serial: Uint32Array;
  /** Schedules the intent as a command for the tick of the next step. false = nothing was scheduled. */
  submit(intent: PlayerIntent): boolean;
  step(): void;
  /** Throws while the match runs. */
  result(): MatchResult;
  replay(): ReplayFile;
};
export function createSession(options: SessionOptions, createAi: AiFactory): Session;

export type ReplayCheck = {
  ok: boolean;
  /** The first hash that differs; tick = endTick for the final hash. */
  mismatch: { tick: number; expected: number; actual: number } | null;
  finalHash: number;
  result: MatchResult | null;
};
export function runReplay(replay: unknown, map: MatchMap, mapSources: Readonly<Record<string, string>>, createAi: AiFactory): ReplayCheck;
```

Session rules:

- The world comes from `setupMatchWorld(seed, map)`. Every player except `humanPlayer` gets a computer player from `createAi({ player, seed: aiSeed(seed, player) })`, in ascending player order. `AiFactory`, `aiSeed` and `MatchResult` come from `src/match/match.ts`; the session never imports `src/ai`.
- `createSession` throws when `humanPlayer` is not null and not a player index, when the match data has more than 255 types, or when the world capacity is above 65,535 (the snapshot stores type indices in 8 bits and entity indices in 16 bits).
- `step()`: throws when the match is over. Each computer player thinks, in ascending player order; then `step(world)`; then the serials are updated; then, when `world.tick` is a multiple of `HASH_INTERVAL_TICKS`, `hashWorld(world)` joins the hash list; then `over = isMatchOver(world) || world.tick >= maxTicks`. With `humanPlayer` null this is the call sequence of `createMatch`, so the match is the same.
- Serials: `serial[i]` grows by 1 each time index `i` goes from not alive to alive (at setup or in a step). The first entity of an index has serial 1. An index freed in one tick is reused in a later tick at the earliest, so a check after every step sees every change.
- `submit(intent)`: throws when there is no human player, when the match is over, or when the intent is malformed (wrong type, a number that is not an integer or is out of range, an entity index outside the world, a duplicate unit). It then drops every unit ref that is stale: wrong serial, not alive, not owned by the human player, or a structure. A `move`, `attackMove` or `stop` with no unit left schedules nothing and returns false. A `train` whose structure ref is stale schedules nothing and returns false. Everything else is scheduled with `issueCommand`: `tick = world.tick`, `player = humanPlayer`, `seq` = number of commands this session has scheduled before. The simulation applies its own checks when the command runs and counts a failed `build` or `train` in `rejected`.
- `replay()` can be called at any time. `commands` holds copies of the scheduled commands. `mapName` is `map.name`.
- A later version with several human players needs an input delay (a command is scheduled some ticks ahead). Single-player needs none.

Replay rules:

- `runReplay` treats the replay as untrusted data: it validates every field (format, types, ranges, `commands[k].seq === k`, `commands[k].player === humanPlayer`, ticks not decreasing and below `endTick`, hash count = `floor(endTick / HASH_INTERVAL_TICKS)`) and throws on a bad file. It throws when `mapName` or `mapSources` differ from the map it was given.
- It creates a session with the replay's seed and human player and `maxTicks = PLAY_MAX_TICKS`. Before each step it issues, with `issueCommand` and in list order, the commands whose tick equals `world.tick`. It steps until `world.tick === endTick`; if the match ends earlier, that is a mismatch.
- It compares every interval hash and the final hash. `result` is the match result when the match is over at `endTick`, else null; it must equal the replay's `result`.

## 7. Snapshot and worker (`src/play/snapshot.ts`, `src/web/play-worker.ts`)

```ts
export function takeSnapshot(session: Session): Snapshot;
/** The buffers of a snapshot, for the transfer list of postMessage. */
export function snapshotBuffers(snapshot: Snapshot): ArrayBuffer[];
```

- `takeSnapshot` writes one row per live entity, in ascending entity index, with new typed arrays of exactly `count` entries (`queueTypes`: `count * QUEUE_LIMIT`). `targetRow` is the row of `entityTarget`, or -1. Queue fields come from the inspect functions; rows that are not structures have queue length 0.
- The worker handles `PlayRequest` messages and sends `PlayEvent` messages (types in `src/play/protocol.ts`).
- `start`: parse the map with `parseMapFile` and `readMapSources`, create the session with `maxTicks = PLAY_MAX_TICKS` and `createAiPlayer`, send the snapshot of tick 0, then run. A second `start` is an error.
- Clock: the worker keeps the number of ticks that are due: `floor(unpaused time since the last speed change * 30 * speed / 1000)`. A timer wakes it every 4 ms. On each wake it runs the due ticks, at most `4 * speed` of them; a larger backlog is dropped (the clock starts again from now). After the last tick of a wake it sends one snapshot. With speed `'max'` a wake runs ticks for about 12 ms, sends one snapshot and yields with a timer of 0 ms, so that messages are handled.
- `pause`: no ticks while paused. `speed`: applies from the next wake.
- `intent`: `session.submit`. `probe`: answer `buildRefusal(world, humanPlayer, typeIndex, tileX, tileY)` with the same request number. `saveReplay`: answer with a `replay` event.
- At the end of the match the worker sends the last snapshot (`over: true`), then `ended`, then `replay`, and stops its timer. Later `intent` messages are ignored; `saveReplay` still answers.
- Any exception stops the loop and sends `error` with the message.
- Snapshots are sent with their buffers in the transfer list.

## 8. View, sight and ground (page logic, no DOM)

```ts
// src/play/convert.ts
export function toWorld(fixed: number): number;                       // fixed / 1024
export function toFixedPoint(world: number, tiles: number): number;   // floor(world * 1024), clamped to [0, tiles * 1024 - 1]
export function facingToRadians(facing: number): number;
// src/play/view.ts
export function createMatchView(speed: Speed): MatchView;
// src/play/sight.ts
export function createSight(map: { width: number; height: number }, unitTypes: readonly UnitTypeDef[], viewer: number | null): Sight;
// src/play/heightfield.ts
export function createHeightfield(map: MapRender): Heightfield;
// src/play/picking.ts
export function pickGround(origin: readonly [number, number, number], direction: readonly [number, number, number], ground: Heightfield): GroundPoint | null;
// src/play/hit-test.ts
export function createHitTester(deps: { view: MatchView; sight: Sight; mapper: ScreenMapper; unitTypes: readonly UnitTypeDef[]; viewer: number | null }): HitTester;
```

View:

- `push` moves `latest` to `previous`. Snapshots must arrive with growing ticks; a tick that does not grow throws.
- `alpha(nowMs)`: 1 when there is no previous snapshot or the speed is `'max'`. Otherwise `(nowMs - arrival of latest) / interval`, clamped to [0, 1], with `interval = (latest.tick - previous.tick) * 1000 / (30 * speed)` milliseconds.
- `rowOf` and `previousRow` match entities by index and serial. `positionOf` uses the latest position when the entity has no previous row.

Sight (rules for a viewer that is a player):

- A tile is in view when its centre is within the sight of a live entity of the viewer: distance from the entity's centre at most `sight` for a unit and `sight + radius` for a structure (complete or not). Compare squared distances in world units.
- `tiles`: `VISION_VISIBLE` for a tile in view; a tile that was in view before stays `VISION_EXPLORED`; else `VISION_UNSEEN`.
- `drawn[row]`: 1 for every entity of the viewer; for another player's unit when the tile under its centre is in view; for another player's structure when at least one tile of its footprint is in view.
- `structures`: every structure of the viewer (`current: true`); every other structure that is drawn now (`current: true`, with its real values); and every other structure that was drawn before and is not drawn now, with the values of the last update in which it was drawn (`current: false`, `row: -1`). A remembered structure leaves the list when one of its footprint tiles is in view and the structure is not there any more. The list is ordered by entity index.
- With viewer null: every tile is `VISION_VISIBLE`, every entity is drawn, every structure is `current`.
- `isVisible(x, z)`: the tile under the point is `VISION_VISIBLE`; false outside the map.

Ground:

- `corners`: the height of a tile corner is the mean of the heights of the tiles that touch it (1, 2 or 4 tiles), times `HEIGHT_SCALE`. `heightAt` interpolates the four corners of the tile bilinearly.
- `pickGround`: the first point where the ray goes below the ground, inside the map. March along the ray in steps of at most 0.25 world units from where it enters the box of the map (0 to width, 0 to `maxHeight`, 0 to height), then halve the last step 8 times. Null when the ray never goes below the ground inside the map. The direction need not be normalised; a zero direction throws.

Hit test:

- Units first: among the drawn units, the one whose projected point (its drawn position, 0.6 above the ground) is nearest to the pixel and at most 16 pixels away. Positions use the latest snapshot.
- Else the ground point from `mapper.groundAt`; if it lies inside the footprint of a drawn structure of the latest snapshot (`sight.structures` with `current: true`), the hit is that structure's row.
- Else the ground point; else `none`.
- `unitsInBox`: the viewer's own units (not structures) whose projected point is inside the box, by ascending row. With viewer null the list is empty.

## 9. Controller (`src/play/controller.ts`)

```ts
export function createController(deps: ControllerDeps): Controller;
```

The controller holds the selection, the mode and the nine groups of the human player. It never reads the DOM. Every change of the selection or the mode adds 1 to `revision`.

Selection:

- The selection holds live entities of the viewer: one or more units, or exactly one structure.
- `leftClick` in idle mode. Hit on an own unit: without shift it becomes the selection; with shift it is added to a unit selection or removed when it is already in it (a structure selection is replaced). Hit on an own structure: it becomes the selection. Any other hit: without shift the selection is cleared; with shift nothing changes.
- `boxSelect(rows, shift)`: rows that are not own units are ignored. Without shift the rows become the selection (no row: the selection is cleared). With shift they are added to a unit selection (a structure selection is replaced when at least one row remains).
- `doubleClick(hit, onScreen)`: a hit on an own unit selects every own unit of the same type among `onScreen`. Other hits do nothing.
- `assignGroup(n)` (1 to 9) stores a copy of the selection. `recallGroup(n)` selects the stored entities that still live; a group with no live entity changes nothing. A group number outside 1 to 9 throws.
- `onSnapshot()` removes from the selection and from the groups every entity that `view.rowOf` no longer finds or that the viewer does not own.

Orders (only with a unit selection; otherwise these calls do nothing):

- `rightClick` in idle mode. Hit on a drawn entity of another player: `attackMove` to that entity's position, marker `attack`. Hit on an own entity: `move` to its position. Hit on the ground: `move` to the point. Marker `move` for both.
- `startAttackMove()` sets the mode `attackMove`. Then `leftClick` with a ground or entity hit sends `attackMove` to that point (marker `attack`) and returns to idle. `rightClick` or `cancel` returns to idle with no order.
- `stop()` sends `stop` for the selection.
- `orderTo(x, z)`: `attackMove` when the mode is `attackMove` (then back to idle), else `move`.
- Positions become fixed point with `toFixedPoint` (floor, clamped to the map).

Placing a structure:

- `startPlacing(typeIndex)` works from any mode when the type's build button is enabled (section 10); else it does nothing. The mode becomes `place` with `refusal: 'pending'` and `tile: null`, or the tile under the last pointer position when that was on the ground.
- `pointerMove(hit)` in place mode with a ground or entity hit at world point (x, z): top-left tile = `round(x - footprint / 2)`, `round(z - footprint / 2)`, each clamped to [0, map side - footprint]. When the tile changes: `refusal = 'pending'` and `deps.probe(request, typeIndex, tileX, tileY)` with a new request number.
- `onProbe(request, refusal)`: an answer for an older request number is ignored. `onSnapshot()` sends the probe again when the latest tick is at least 6 ticks after the tick of the last probe, because credits and units change.
- `leftClick` in place mode: with `refusal === null` it sends `build`; without shift the mode returns to idle; with shift it stays and the tile is probed again. With any other refusal it sends nothing and calls `notify('cannot-place')`.
- `rightClick` or `cancel` returns to idle.

Training:

- `train(typeIndex)`: the selection must be one own complete structure, and the train button of that type must be enabled (section 10). Then it sends `train` with the structure's ref. Otherwise it does nothing.

Other:

- `cancel()`: a mode other than idle returns to idle; in idle mode the selection is cleared.
- `onSnapshot()` calls `notify('rejected')` when `rejected[viewer]` is larger than in the snapshot before.

## 10. HUD model (`src/play/hud-model.ts`, `src/play/minimap-model.ts`)

Pure functions from a snapshot to what the DOM shows.

```ts
export const TYPE_LABELS: Readonly<Record<string, string>>;
export function buildButtons(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[]): ButtonState[];
export function trainButtons(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[], maxUnitsPerPlayer: number, structureRow: number): ButtonState[];
export function queueOf(snapshot: Snapshot, structureRow: number, unitTypes: readonly UnitTypeDef[]): QueueView;
export function summarize(snapshot: Snapshot, rows: readonly number[], unitTypes: readonly UnitTypeDef[]): SelectionSummary;
export function playerStats(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[], maxUnitsPerPlayer: number): PlayerStats;
export function formatClock(tick: number): string;          // game time as "m:ss"
export function selectionRings(view: MatchView, selection: readonly EntityRef[], unitTypes: readonly UnitTypeDef[], alpha: number): RingItem[];

export type MinimapLayout = { size: number; mapWidth: number; mapHeight: number };   // size: side of the square in pixels
export function worldToMinimap(layout: MinimapLayout, x: number, z: number): [number, number];
export function minimapToWorld(layout: MinimapLayout, px: number, py: number): GroundPoint;   // clamped to the map
export function minimapBase(map: MapRender): Uint8ClampedArray;   // RGBA per tile, row 0 = the top row of the picture
```

- `buildButtons`: one button for each structure type with a build block, by ascending type index. Disabled with `requires` when the player does not own a complete structure of every required type (`missing` lists them); else with `credits` when the credits are below the cost. These are checks 3 and 4 of match-spec 4.4.
- `trainButtons`: one button for each type the structure produces. Disabled in this order: `requires`, `credits`, `queue-full` (5 entries), `unit-cap` (live units plus all queue entries of the player are at the cap). These are checks 4 to 7 of match-spec 4.5. For a row that is not a complete structure of the player the list is empty.
- Hotkeys by position in the list: Z, X, C, V, B, N.
- `seconds = ceil(build.ticks / 30)`.
- `queueOf`: `progress = 1 - ticksLeft / build.ticks` of the first entry; `waiting` when the queue is not empty and `ticksLeft` is 0.
- `selectionRings`: a ring per selected unit at its interpolated position, diameter = `2.6 * radius` in world units; a square per selected structure, side = footprint.
- Minimap: +x to the right, +z up. `minimapBase`: water tiles (height below `waterLevel`) blue, other impassable tiles dark grey, passable tiles a mix of grass, dirt and rock colours by the blend weights, a little lighter with height.
- The model repeats simple checks of the simulation for display only. A test compares its verdicts with `buildRefusal` and `trainRefusal` on real match states (section 14).

## 11. Render parts (`src/render/match/**`)

```ts
// map-loader.ts
export async function loadMap(folderUrl: string): Promise<{ mapJson: unknown; render: MapRender }>;
// map-terrain.ts: ground mesh, colours from the blend weights, water surface, fog darkening
export function createMapTerrain(ctx: Omit<RenderContext, 'heightAt'>, map: MapRender, ground: Heightfield): Terrain;
// feed.ts: the units of the match as a UnitFeed for the existing unit parts
export type MatchFeed = UnitFeed & { /** Snapshot row of each feed entry. */ readonly row: Int32Array };
export function createMatchFeed(view: MatchView, sight: Sight, unitTypes: readonly UnitTypeDef[], capacity: number): MatchFeed;
// fog-texture.ts
export function createFogTexture(ctx: RenderContext, sight: Sight, map: { width: number; height: number }): { readonly texture: BaseTexture; update(dtMs: number): void; dispose(): void };
// structures.ts, resources.ts, rings.ts, ghost.ts, markers.ts
export function createStructures(ctx: RenderContext, unitTypes: readonly UnitTypeDef[]): { update(list: readonly SeenStructure[]): void; dispose(): void };
export function createResourceNodes(ctx: RenderContext, nodes: readonly ResourceNode[]): { update(amounts: Int32Array, sight: Sight): void; dispose(): void };
export function createRings(ctx: RenderContext): { update(items: readonly RingItem[]): void; dispose(): void };
export function createGhost(ctx: RenderContext): { update(ghost: GhostState | null): void; dispose(): void };
export function createMarkers(ctx: RenderContext): { add(x: number, z: number, kind: MarkerKind): void; update(dtMs: number): void; dispose(): void };
// screen-mapper.ts, camera.ts
export function createScreenMapper(ctx: RenderContext, ground: Heightfield): ScreenMapper;
export function createMatchCamera(ctx: RenderContext, map: { width: number; height: number }, mapper: ScreenMapper): CameraControl;
```

- `loadMap('/maps/<name>/')` fetches `map.json`, `entities.json`, `height.png` and `blend.png`. It checks the SHA-256 of the three source files against `map.json` `sources` (with `crypto.subtle`) and throws on a difference ("run tools/bake-map.mjs"). It decodes the two pictures with the browser (no colour conversion, no premultiplied alpha), checks that their size equals the map size, and takes the red channel of `height.png` as the height. `passable` comes from `parseMapFile`. The pure part (from pixel arrays and parsed JSON to `MapRender`, with all checks) is a separate function with tests.
- `tools/build.mjs` copies `maps/**` to `dist/maps/` and adds those files to the source hash.
- Terrain: one mesh with a vertex per tile corner (heights from `ground.corners`), normals from the heights, colours baked once into a texture from the blend weights (rock on steep or impassable ground), a flat water surface at `ground.waterHeight`. It receives shadows. Fog: `setFogTexture(texture)` multiplies the ground colour by `mix(0.2, 1.0, value)`, where the red channel of the texture is 0 for an unseen tile, 0.5 for an explored tile and 1 for a tile in view; the texture covers the map with u = x / width and v = z / height. The water gets the same darkening.
- Fog texture: one texel per tile from `sight.tiles` (0, 128, 255), bilinear filter, uploaded at most 10 times per second.
- Feed: every drawn entity that is not a structure. `kind` by type id: `infantry_rifle` 0, `infantry_rocket` 1, `vehicle_scout` 2, `vehicle_tank` 3, `harvester` 4 (new constant `KIND_VEHICLE_HARVESTER`, `KIND_COUNT` becomes 5); a unit type with no kind throws when the feed is created. `hp` = `max(1, round(255 * hp / maxHp))`. Previous positions come from `view.previousRow`. `aim` points from the unit to its target when it has one, else it equals `facing`. `update(nowMs)` rebuilds the feed from the view and returns `view.alpha(nowMs)`. More entities than `capacity` throws.
- The harvester is a new vehicle model built in code in `src/render/units/vehicles.ts`. The tables indexed by kind in the existing files (health bars, selection, fog, HUD of the benchmark) get an entry for it. The benchmark draws no harvester, so its pictures and numbers do not change.
- Structures: models built in code from boxes for `headquarters` (4 x 4 tiles), `barracks` and `factory` (3 x 3), with team-coloured and neutral parts, on a dark base slab that hides uneven ground. They cast and receive shadows. A structure under construction is drawn with a height that grows from 15% to 100% with its progress. A remembered structure (`current: false`) is drawn darker. Each damaged or unfinished structure gets a health bar (and a progress bar while under construction). A structure type with no model throws at creation. Since 2026-12-07 a structure type can be drawn by a real model instead (asset-spec section 11.5): `createStructures(ctx, unitTypes, map, models)`; a remembered structure of a model is darkened by the fog mask on its materials, not by a shade per copy.
- Resource nodes: a small pile of crystals per node on an explored tile; smaller as the amount falls; gone at 0.
- Rings: green rings and square outlines just above the ground. Ghost: the footprint as a flat square, green for `ok`, red for `blocked`, grey for `pending`. Markers: a ring that shrinks and fades in 0.6 s, green for `move`, red for `attack`.
- Screen mapper: `groundAt` builds the ray of the pixel from the camera and calls `pickGround`; `project` uses the camera matrices and the canvas rectangle.
- Camera: the `ArcRotateCamera` of the context with a fixed direction (no rotation). Pan speed scales with the zoom. Radius 18 to 95, start 45. One wheel tick is 100 pixels of wheel movement and one wheel event counts as at most one tick; seven ticks go from 45 to 18. The target stays at least 4 tiles inside the map and follows the ground height. `update` applies the pan input and the zoom.
- Real models come later through the asset manifest (`public/assets/models.json`). Keep the choice of a model per type id in one table per part, so that a later step can replace the built-in shapes. Done on 2026-12-07: with `models=1` (the default of the play page) every unit and structure type is drawn by a real model; one table for all three parts, `UNIT_MODEL_IDS` in `src/render/match/unit-models.ts`, names the model of each type (asset-spec sections 10 to 12); `models=0` draws the built-in shapes.

## 12. DOM parts (`src/web/play/**`, `public/play.html`, `public/play.css`)

```ts
// src/web/play/hud.ts
export type HudDeps = {
  viewer: number | null;
  view: MatchView; sight: Sight; controller: Controller | null;    // controller is null in watch mode
  camera: CameraControl; map: MapRender; nodes: readonly ResourceNode[];
  unitTypes: readonly UnitTypeDef[]; maxUnitsPerPlayer: number;
  speeds: readonly Speed[];
  setSpeed(speed: Speed): void; setPaused(paused: boolean): void;
  frameRate(): number;
};
export type PlayHud = { update(nowMs: number): void; notify(notice: Notice): void; showEnd(result: MatchResult): void; dispose(): void };
export function createPlayHud(root: HTMLElement, deps: HudDeps): PlayHud;
// src/web/play/input.ts
export type InputDeps = { overlay: HTMLElement; controller: Controller | null; hitTester: HitTester; camera: CameraControl; view: MatchView; togglePause(): void };   // controller is null in watch mode
export function createInput(deps: InputDeps): { update(): void; dispose(): void };
```

Page layout: a full-window canvas `#play-canvas`; over it `#overlay`, which takes the pointer for the game; inside it the HUD panels, which take their own clicks; `#status` as on the other pages.

Top bar: credits of the viewer (`data-stat="credits"`), units as "n / cap" (`data-stat="units"`), game clock (`data-stat="clock"`), speed buttons (`data-speed="1"`, ...), a pause button, frames per second. In watch mode it shows credits, units and structures of both players in their colours.

Command bar (bottom right):

- Selection panel: title and lines from `summarize`; for one entity its hit points, cargo or construction progress; for a production structure its queue (up to 5 entries, a progress bar on the first, "waiting for space" when `waiting`).
- Command grid, in this order: with units selected, "Attack move" (A) and "Stop" (S); with a complete production structure selected, its train buttons; then always the build buttons. The hotkeys Z X C V B N go to the train and build buttons by their position among them. A build button pressed with units selected starts placement and keeps the selection.
- Every build or train button is a `<button>` with `data-action="build"` or `"train"` and `data-type="<type id>"`. It shows the label, the cost, the time and the hotkey, is `disabled` when not enabled, and shows the reason (for `requires`: the missing structures) as its title and as small text. The button of the structure being placed is marked active.
- The bar is rebuilt only when the controller's `revision` or the latest tick changed, and at most 10 times per second.

Minimap (bottom left, canvas `#minimap`, 120 to 200 CSS pixels by window size; the canvas draws at its size on the page times the device pixel ratio, at most 2): base picture from `minimapBase`, drawn once; then at most 10 times per second: fog (unseen black, explored half dark), resource nodes with credits left, structures from `sight.structures` as squares in team colour (remembered ones darker), drawn units as dots, the view of the camera as a four-point outline from `camera.viewCorners()`. Left press or drag moves the camera to that point. Right click calls `controller.orderTo`.

Messages: `notify('rejected')` shows "Order rejected", `notify('cannot-place')` shows "Cannot build here", each for 2 seconds.

End screen (`#end-screen`, `data-result="victory" | "defeat" | "draw" | "time-limit" | "winner-0" | "winner-1"`): the result, the game time, units and structures left per player, and a "Play again" button that loads the page again.

Input (`createInput`), all on `#overlay` and `window`:

- Left button on the overlay itself (not on a HUD panel): a press and release within 4 pixels is a click (`controller.leftClick(hitTester.hitAt(...), shift)`); two clicks within 300 ms and 6 pixels are a double click (`controller.doubleClick` with `hitTester.unitsInBox` of the whole window); a longer drag draws a box, and on release calls `controller.boxSelect(hitTester.unitsInBox(...), shift)`. In `place` or `attackMove` mode a press is always a click.
- Right button: `controller.rightClick`. The context menu of the browser is suppressed on the overlay.
- Pointer move: `controller.pointerMove(hit)` only in place mode.
- Keys: A attack-move, S stop, Escape cancel, Z X C V B N the build and train buttons in the order shown, 1 to 9 recall a group, Ctrl or Cmd with 1 to 9 assign a group, arrow keys pan, H or Space centres the camera on the viewer's first structure (lowest entity index), P pauses, F toggles full screen. Keys are ignored while Ctrl, Cmd or Alt is held, except for the groups.
- Wheel: `camera.zoom`. In full screen the camera also pans while the pointer is within 12 pixels of a screen edge.
- In watch mode the controller is null: `createInput` wires only the camera (arrow keys, wheel, edge pan), P and F; the HUD shows no command grid and the minimap takes no right click.

Style: the dark panels of the benchmark HUD (`src/render/hud.ts`) are the model. Do not change that file.

## 13. Page entry (`src/web/play-page.ts`, `src/web/play-options.ts`) and tools

Query parameters, parsed strictly (an unknown, repeated or malformed parameter is an error):

| Name | Values | Default |
|---|---|---|
| `seed` | 0 to 4,294,967,295 | 1 |
| `watch` | 0, 1 | 0 |
| `speed` | 1, 2, 4, 8, max; 8 and max only with `watch=1` | 1 |
| `fog` | 0, 1; not allowed with `watch=1` | 1 |
| `map` | a map name | `spike-crossing` |
| `shadows`, `bloom` | 0, 1 | 1 |
| `maxDpr` | 0.25 to 8 | 2 |

- The human player is player 0. With `fog=0` the sight has viewer null (everything is drawn), and the controller and the hit tester still work for player 0.
- Start: read the options; `loadMap`; create the render context (`createRenderContext` with `bench: false`, 8 particle systems), the heightfield and the terrain; start the worker and wait for the snapshot of tick 0; create the view, the sight, the feed (capacity 192), the unit parts of the benchmark (`createVehicles`, `createInfantry`, `createHealthBars`, `createBattleParticles`), the match parts, the controller, the HUD and the input; put the camera on the viewer's headquarters (watch mode: the map centre, radius 95); then run.
- On every snapshot: `view.push`, `sight.update`, `controller.onSnapshot`. On `ended`: status `DONE`, the end screen, and when the `replay` event arrives one report `play-replay` with `{ mode: 'watch' | 'play', seed, userAgent, replay }` through `postReport`. A failed upload shows in the status and does not hide the end screen. On `error`: status `ERROR`.
- Each frame: `alpha`, camera, feed, unit parts, structures, resource nodes, fog texture, rings from `selectionRings`, ghost from the controller's mode, markers, HUD, then render. The frame time of the last 600 frames is kept for the debug state.
- `#status`: `LOADING`, then `RUNNING`, then `DONE: <reason>, winner <player or none>` or `ERROR: <message>`.
- Debug and automation hook: `window.__play = { state(), controller, send(intent), saveReplay(), reportReplay(), renderNow() }`. `state()` returns plain data: status, tick, over, result, viewer, credits and counts per player, the selection, the mode, the camera target, frame time (p50, p95, max, samples, and whether the page was hidden during them) and the last report file. `saveReplay()` returns a promise of the replay taken now. `reportReplay()` posts the replay taken now as a `play-replay` report and returns a promise of the file name, so that a match can be checked before it ends. `renderNow()` draws one frame at once, for screenshots when the browser slows animation frames. `controller` is null in watch mode.
- Type-check: `src/play` joins `tsconfig.sim.json`; `src/web/play-page.ts` joins `tsconfig.render.json` and is excluded from `tsconfig.sim.json`.

`bench/play-report.ts` (`node bench/play-report.ts`): for every `results/play-replay-*.json` whose `sourceHash` is the one of `dist/build-info.json`, it loads the map from `maps/<mapName>/map.json`, runs `runReplay` with the built code in `dist/`, and for watch mode also compares the result with `runMatch`. It prints one Markdown table row per report (file, mode, seed, commands by type, end tick, result, verdict), lists reports of other builds as "other build", and exits with code 1 when a compared report differs.

## 14. Tests (`node --test`)

- Inspect: `buildRefusal` and `trainRefusal` give each refusal in its order and agree with what the command then does (`rejected` grows or not); queue and target readers.
- Session: without a human it equals `runMatch` (3 seeds: result and hash list); serials grow on reuse; every rule of `submit`, with one test per reason to throw and per reason to drop.
- Replay: a match with scripted human intents (build, train, move, attack-move, stop) runs again from its replay with equal hashes; a changed command, hash, seed or map gives a mismatch or a throw; one test per malformed field.
- Snapshot: every field against the world; rows in ascending index; target rows; queues.
- View, sight, heightfield, picking, hit test, controller, HUD model, minimap model: each rule of sections 8 to 10 has a test with hand-made snapshots (helper `test/helpers/snapshots.ts`).
- Consistency (integrator): on states of real matches, `buildButtons` and `trainButtons` enable a button exactly when `buildRefusal` (without the placement check) or `trainRefusal` returns null.
- Feed and map loader: the pure parts (kinds, hit points, aim, previous positions; picture sizes, hashes, wrong files).
- The existing tests stay unchanged and pass; `test/fixtures/golden-hashes-seed1.json` is not written again.

## 15. Acceptance checks (run by the session owner after the build)

1. `node --test "test/**/*.test.ts"` passes; both type-checks pass; the purity checks of `src/sim` and `src/ai` pass.
2. `bench/engine-hashes.mjs` and `bench/engine-match-hashes.mjs` give the same files as before the build; `node bench/match-gate.ts` gives the same results.
3. `/play.html?watch=1&seed=1&speed=max` reaches `DONE`; `node bench/play-report.ts` reports that the browser match equals the Node match.
4. A match with human input reaches a replay with at least one `build`, one `train` and one `move`; `node bench/play-report.ts` reports equal hashes; the structure, the unit and the move show in the world.
5. The credits in the top bar equal the snapshot; a build button is disabled with the right reason when credits are short; the queue shows progress.
6. A click on the minimap moves the camera target to that point within 1 tile; unit dots lie where `worldToMinimap` puts them.
7. Frame time p95 at or below 16.7 ms in a watch match at speed 1 after tick 3,000, with the page on screen.
8. No error in the console. `/render.html?bench=1` still reaches `DONE`.

## 16. Not in this step

Real 3D models (the download of the shortlisted models waits for the developer's approval; the asset pipeline is ready), sound, rally points, cancel and refund, sell, repair, an attack order on one target, patrol, guard, formations, alerts ("base under attack"), camera rotation, saved games, replay playback in the page, a harder computer player, the three factions as data, multiplayer.

The computer player reads the whole world; it has no fog of war.

## 17. Amendments after implementation (2026-12-07)

The build and the first play tests found gaps and errors in this contract. These decisions are now part of it; where a line here differs from a section above, this line wins.

| Section | Decision |
|---|---|
| 5 | `buildRefusal` can return null while the build still fails because the world has no free entity index. A match cannot reach that state (80 units per player, capacity 8,192). `readMapSources` validates the whole map file. |
| 6 session | The session wraps `createMatch` and puts a player that never acts in the human's slot, so the call sequence is the one of `createMatch` by construction. |
| 6 `submit` | A ref with serial 0 is malformed. Extra keys of an intent are ignored. A `train` whose structure ref is current but is not an own complete structure is scheduled; the simulation rejects it and counts it. |
| 6 `replay()` | **Error in section 6.** A command scheduled for the current tick has not run yet, so the replay leaves it out; the next replay holds it. `finalHash` is the hash of the world at `endTick` without those waiting commands (the session saves it before the first command of a tick), because `hashWorld` also covers the commands that wait. |
| 6 replay file | A `stop` stores x = 0 and y = 0. A unit command holds at least one unit. Every object of a replay must have exactly its known keys. |
| 6 `runReplay` | A match that ends before `endTick` gives the mismatch `{ tick: the end tick, expected: finalHash, actual: the hash then }`. A result that differs while all hashes are equal gives `ok: false` with `mismatch: null`. |
| 7 clock | A speed change applies at the start of the next wake and restarts the clock there. While paused at speed `'max'` the timer waits 4 ms. The rules are in `src/play/pacer.ts`. |
| 7 probe | **Error in section 7.** A probe that arrives while a human `build` or `train` waits for the current tick is answered after the next step (`src/play/probe-gate.ts`). An answer at once would not see the structure that is about to appear, and the ghost would turn green on the tile just used. |
| 8 view | After a speed change `alpha` is 1 until the next snapshot arrives. The formula of section 8 would draw units far in the past after a change from `'max'`. |
| 8 sight | `update` throws when the viewer is not a player of the snapshot. "The tile under its centre" is `floor(position / 1024)`. **New rule: attackers are revealed.** A unit of another player whose target is an entity of the viewer, and whose state is attacking, is drawn although its tile is not in view. Its tile does not become visible or explored. Without this rule a tank (range 8 tiles) destroys a barracks (sight 6 tiles) while the fog hides it. |
| 8 hit test | `unitsInBox` takes the corners in any order. |
| 9 placing | The controller forgets the pointer position when place mode ends. In place mode the page gives the controller the ground point under the pointer every frame, as a ground hit, because the camera can move the ground under a still pointer; the controller probes only when the tile changes. A repeated probe keeps the old refusal until the new answer arrives. |
| 9 other | The mode `attackMove` returns to idle when the selection loses its units. `doubleClick` always includes the unit that was hit. `onProbe` with an unchanged refusal does not change `revision`. |
| 10 | `playerStats.units` counts live units; the unit cap also counts queue entries (`unitsTowardCap`). `buildButtons` does not repeat the check "defeated". A list of more than six buttons throws. |
| 10, 12 command grid | **Changed after the play test** (the text of section 12 now has the new rule). Before, the grid showed only the two unit commands while units were selected, so a player had to press Escape before building. A letter can mean two things: X builds a barracks with nothing or units selected and trains a rocket soldier with a barracks selected. |
| 11 terrain | **Error in section 11.** Two triangles per tile cannot follow a bilinear `heightAt`. The mesh has a centre vertex per tile at the bilinear mean and four triangles; it equals `heightAt` at corners, edges and centres and differs by at most a sixteenth of the tile's twist elsewhere. |
| 11 other | The map loader also computes the passable rule again from the decoded heights, which catches a picture decoder that changed the values. A resource node counts as explored once its centre was in view, and shows the amount of the last time it was in view. The ghost, the rings and the square outlines are drawn after the scene with a cleared depth buffer, so water and models do not hide them (they also show through hills). The structure buffers grow when a type has more than 64 structures. With a viewer of null no fog texture exists. |
| 11 camera | One wheel tick is 100 pixels and changes the radius by 12.3% in or 14% out; one wheel event counts as at most one tick. The cap keeps one step per wheel notch when a browser or a driver sends 300 pixels in one event; its cost is that notches merged into one event under load count once. |
| 11, 13 surround | Around the map the match page clears to a colour that shows as `#0b0f14` after tone mapping (linear clear value 0.0097, 0.015, 0.0231), not to the sky of the benchmark. |
| 11 instance colours | A thin-instance mesh that is prepared while it has no instance gets a shader without the instance colour, and Babylon.js does not prepare it again when instances appear. `setInstanceCount` (`src/render/units/instancing.ts`) marks the attribute defines dirty when a mesh gets its first instance. Before this fix every unit and structure that appeared after tick 0 had no team colour. |
| 12 | `HudDeps` has `paused(): boolean`; `InputDeps` has `groundAt` and `refreshCommands`; `PlayHud` has `refreshCommands()`. A hotkey first refreshes the command grid, so it presses the buttons of the current state. The HUD needs `view.latest` when it is created. In watch mode each stat also carries `data-player`. |
| 12 layout | The layout adapts to the window. Below 736 pixels of width the command bar is as wide as the button grid (304 pixels) and the selection panel sits above the buttons, at most `clamp(64px, 18vh, 160px)` tall; below 470 pixels the command bar sits above the minimap. Selection lines that do not fit scroll, and the wheel over them scrolls them instead of zooming. `#status` and the messages sit below the top bar. Measured share of the window left for the game, worst case (a structure selected, a full queue, the placement hint): 64.4% at 480 x 800, 64.9% at 800 x 500, 81.9% at 1400 x 860. |
| 13 | The page pauses the worker right after `start` and resumes it when the frame loop begins, so no game time passes while shaders compile. A human match offers the speeds 1, 2 and 4; a watch match offers all. A failed replay upload sets the status to `ERROR`; the end screen stays. After a failure the page keeps the first error, pauses the worker and uploads nothing. `state()` also gives type and position per selected entity, `rejected` per player, the camera radius and the CPU time per frame. |
| 13 tool | `bench/play-report.ts` compares a watch report with `runMatch` only when the replay has a result. A report that is not valid JSON gets a row with the error and counts as differing. |

Known defects, open:

1. **Orders on their way are not counted by the buttons.** While the game is paused, or within one tick, the page can send more `train` or `build` orders than fit; the simulation rejects the extra ones and the page shows "Order rejected". A fix needs a new snapshot field (the number of human commands scheduled so far).
2. **The computer player beats a new player in about 3 minutes.** It has no difficulty setting and reads the whole world.
3. The ground mesh follows `heightAt` to within a sixteenth of the tile's twist, not exactly.
4. Rings, outlines and the ghost show through hills in front of them.
5. Group keys with Ctrl or Cmd can be taken by the browser; full screen, edge pan and those keys were not tested with real keys.
6. The unit and structure shapes are placeholders built in code. The ground shows light streaks on slopes, which come from the rock weights of `blend.png`.
7. A unit that chases a target (state moving) outside the viewer's sight stays hidden until it fires; so does a unit whose shot kills in the tick it appears.
8. `#status` keeps the text `RUNNING` while the game is paused.
9. Below 470 pixels of width the game view falls to about 52% (375 x 667); that size was not a target.
