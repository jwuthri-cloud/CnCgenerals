# Iraq harvester (Ore Runner), made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, from the brief `docs/art/briefs/iraq-harvester.md`, made the same way as the Iraq tank
(`docs/art/codex-iraq-tank/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10 (the copy inside the ChatGPT app), model `gpt-6.2-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-tank.png \
    - < docs/art/briefs/iraq-harvester.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-tank.png` is `docs/art/codex-iraq-tank/views/front34.png`,
  so the truck matches the tank's paint.
- Codex wrote `build_harvester.py` (only `bpy`, `bmesh`, `mathutils` and the Python standard library; it writes only
  in its own folder; its one `subprocess` call starts Blender again on the same script to check the export), ran
  Blender 5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 18 minutes |
| Tokens | 3.11 M input (3.07 M of them cached), 41.4 k output (13.5 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 10,000–16,000 | 15,659 |
| Size (glTF x, y, z) | ~0.95 × ~0.85 × 2.1 | 0.948 × 0.977 (0.844 to the cab roof; the rest is the whip antenna) × 2.100 |
| Front | glTF +Z | +Z |
| Pivot | ground centre | centred, y from 0 |
| Nodes | OreRunner, Body, Wheels, Bin, Bin/Load, Scoop | OreRunner, Body, Wheel_FL/FR/RL/RR, Wheel_Spare, Bin, Bin/Load, Scoop |
| Materials | ≤ 6, one `TeamColor` | Paint, TeamColor, Dark, Metal, Glass, Ore |
| Textures | one set, JPEG | one 2048² JPEG base-colour atlas; no roughness map (per-material values) |
| File | under 3 MB | 2.11 MB |

`Bin` has its origin on the tipping hinge at the back; `Load` is its child and can be hidden (an empty bin shows
scraped steel). `Scoop` is the loader crane, origin on its slewing axis. Each wheel has its origin on its axle.
`TeamColor` is on the cab roof and the outer bin panels, about 12 % of the visible surface (Codex's measure).

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view (2.1 tiles long).
- `side-by-side/`: from the right, the Ore Runner (2.1 tiles), the China Ore Loader (1.8), the Soviet Ore Carrier
  (2.6) and the Iraq tank (2.2), at their `models.json` sizes.
- `codex/preview.png`: Codex's own render.

## Verdict

It reads as its own harvester: a long, light 4×4 army truck with a sloped bonnet, a grille guard, a folded loader
crane behind the cab and an open tipping bin. Next to the China Ore Loader (short, six wheels, front scoop, camo)
and the Soviet Ore Carrier (huge, olive, tracked, dozer blade) it cannot be mistaken, and it shares the sand paint of
the Iraq tank. No markings, no text, no improvised armour. The weathering is moderate: dust shows on the wheels and
lower body, but the top surfaces are still fairly clean. The folded crane is small and does not stand out from
above.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-harvester-codex` (`lengthTiles` 2.1,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. No unit uses it yet (not in `units.json`), so
the model pipeline builds no prefab for it and `ModelTests` has no row for it.

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`): all 7 steps pass (tests 23 of 25 passed, 2 skipped,
0 failed; playtests 3 of 3), oracle row `1 | elimination | 6314 | 2581276989` on both sides. `node tools/check-assets.mjs`:
OK. The game draws no Iraq unit, so there is no in-game picture yet.
