# Resource deposits (Ore Deposit, Salvage Dump), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. They replace the small cyan crystal piles of the resource nodes. Rules do not change: the nodes keep
their places and amounts (`maps/*/map.json`, `resources`), and the gather rules are the same. Visual only.

- **Ore Deposit** (desert maps, such as spike-crossing): an open-cast outcrop of broken sandstone shelves with drill
  holes and blast scars, heaps of dark rust-red iron ore, tyre tracks, a rusted conveyor stub, drums and boards.
  Brief: `docs/art/briefs/ore-deposit.md`.
- **Salvage Dump** (the Paris city map): a heap of limestone blocks, concrete, rusty girders, sheet metal, crates and
  pallets on a cleared square of broken paving, with a rusty skip and pushed-aside barriers. Brief:
  `docs/art/briefs/salvage-dump.md`.

Each model has four stage groups at the same origin: `Full`, `TwoThirds`, `OneThird`, `Empty`. The game shows one.

## How they were made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, one run each,
  both at the same time, each from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-harvester.png \
    - < docs/art/briefs/ore-deposit.md
  ```

  `ref-game.png` is a Unity screenshot of the map (spike-crossing for the ore, Paris for the dump);
  `ref-harvester.png` is `docs/art/codex-iraq-harvester/views/rts50.png`, for the scale of a truck.
- Codex wrote the Blender scripts (`codex/build_ore_deposit.py`, `codex/build_salvage_dump.py`: only `bpy`,
  `mathutils` and the Python standard library; they write only in their own folder; the one `subprocess` call starts
  Blender again on the same script to check the export). Both paint their texture atlas in software, so no bake
  engine is needed. Codex's notes are in `codex/*-NOTES.md`.

| | Ore Deposit | Salvage Dump |
|---|---|---|
| Wall time | 18 minutes | 17 minutes |
| Tokens | 3.72 M input (3.63 M cached), 30.3 k output | 2.81 M input (2.74 M cached), 29.7 k output |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Ore Deposit | Salvage Dump |
|---|---|---|---|
| Triangles per stage | 4,000–12,000 | 11,762 / 9,214 / 7,504 / 8,722 | 11,695 / 9,357 / 6,317 / 4,258 |
| Total | 16,000–48,000 | 37,202 | 31,627 |
| Footprint | inside 3.0 × 3.0 | 2.92 × 2.97 | 2.93 × 2.91 |
| Height | about 0.7–0.9 | 0.87 | 0.76 |
| Nodes | root + 4 stage groups | `OreDeposit` / `Full`… | `SalvageDump` / `Full`… |
| Materials | ≤ 6, no emission | Rock, Ground, Salvage, Ore | Debris, Scrap, Paving |
| Texture | one 2048² JPEG, packed | yes | yes |
| File | under 5 MB | 4.53 MB | 4.72 MB |

## In the game (Unity)

- `DepositAssets` (editor) makes `Generated/Resources/Rts/Deposits/<id>.prefab` from each model folder; the match
  step of the round calls it.
- `ResourceViews` puts one copy per node at the tile centre with the node's turn, at its true size (one unit is one
  tile), and shows one stage: `Full` above 2/3 of the node's starting amount, `TwoThirds` above 1/3, `OneThird` above
  0, and `Empty` once the node is seen spent. The amount is the remembered one of `MatchFeed` (what the player last
  saw), so a node in the fog keeps its last look. `MatchFeed` got a new view-only flag, `FeedResources.spent`
  (explored and remembered at 0), so the scraped pit stays on the map instead of vanishing. No simulation code
  changed.
- The variant: `MatchBoot` passes `cityLayout != null`, so a city map (Paris) gets the Salvage Dump and every other map
  the Ore Deposit. Nothing in `CityView` changed.
- Without the prefab (a project that has not rebuilt), the old crystal piles show, with a warning.
- Harvesters: `LookModels.Cargo` puts one dull, rust-brown ore material on every renderer under a node named `Load`
  (all four Codex trucks have one), so the bins carry ore instead of cyan crystals. The truck files are unchanged.
- Dust: `FxView.Dig` puffs dust and dark rock chips between a harvester and a deposit when the truck stands still
  within 1.8 tiles of a deposit that shows. The feed has no "gathering" state, so this is a guess of the view: an
  idle truck parked next to a deposit also kicks up dust.
- HUD: the credits glyph is an ore nugget (`HudSkins.OreGlyph`) instead of a cut crystal.
- The browser build still draws its crystals (`src/render/match/resources.ts`); it was not changed.

## Pictures

- `views/ore-deposit-stages.jpg`, `views/salvage-dump-stages.jpg`: the four stages, left to right Full, TwoThirds,
  OneThird, Empty, with a 2.1 × 0.95 × 0.85 box for the truck scale (Codex's own Blender renders).
- `views/match-*.jpg`: Unity, a watched match (seed 4, speed 8), from `Rts.Editor.DepositShots.Shoot` (batch:
  `-executeMethod Rts.Editor.DepositShots.Shoot -depositMap <map>`, one map per editor start, after a round):
  - `match-spike-crossing-dig.jpg`, `match-paris-dig.jpg`: the first harvester that digs at a deposit (Full stage,
    dust and chips, brown ore in the bins); `-dig-wide` the same from higher up.
  - `match-*-third.jpg`: the most worked deposit when it drops to a third (OneThird stage).
  - `match-*-spent.jpg`: the same deposit once it is spent (Empty stage, the scraped pit or swept square).
- The Paris pictures were taken after unity was merged in (the Paris city look and kits are in).

## Weak points

- Several trucks queue on one deposit and hide most of it at the close zoom, above all the low OneThird and Empty
  stages. The deposits are 3 × 3 tiles; a larger model would overlap the trucks' stop ring (1.5 tiles).
- The trucks drive into the ore heap a little: the sim stops them within 1.5 tiles of the centre, from any side.
- The ore load in the bins is one flat material on the trucks' old crystal-chunk shapes: it reads as dark ore from the
  game camera, not up close.
- The dust is a guess (a harvester standing still near a deposit), not a real "gathering" state.
- Only the Unity build shows the new look; the browser build keeps its crystals, and its pile size still divides by
  the map's amounts, not the amounts of "Resources per deposit".
- Two matches in one edit-mode editor process break the look of the second (Unity does not destroy objects outside
  play mode, so look caches leak): this is why `DepositShots` takes one map per start. The game itself is not affected.
