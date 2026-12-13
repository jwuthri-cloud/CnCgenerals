# Slice 4 and 5 models: no placeholder boxes left

Date: 2026-12-12. Milestone-1 slices 4 (power and defences) and 5 (capture points) drew 9 things as plain boxes. Each
now has a Codex model (OpenAI Codex, GPT-6.3 Astra, driving Blender 5.3.1).

## What was reused and what was made

| Thing | Model id | Source | Triangles | Turret node |
|---|---|---|---|---|
| USA Fuel Cell Array | `usa-fuel-cell-array-codex` | reused (`docs/art/codex-usa-fuel-cell-array`) | 11,966 | — |
| USA Missile Battery | `usa-missile-battery-codex` | reused (`docs/art/codex-usa-missile-battery`) | 11,576 | `Turret` |
| China Grid Station | `china-grid-station-codex` | reused (`docs/art/codex-china-grid-station`) | 15,940 | — |
| China Cannon Tower | `china-cannon-tower-codex` | reused (`docs/art/codex-china-cannon-tower`) | 11,754 | `Turret` |
| Soviet Gun Emplacement | `soviet-gun-emplacement-codex` | reused (`docs/art/codex-soviet-gun-emplacement`) | 11,926 | `Turret` |
| Iraq Gun Post | `iraq-gun-post-codex` | reused (`docs/art/codex-iraq-gun-post`) | 11,883 | `Turret` |
| Iraq Generator Truck | `iraq-generator-truck-codex` | **new**: brief `docs/art/briefs/iraq-generator-truck.md` | 14,260 | — (no weapon) |
| Pump Station (point) | `pump-station-codex` | **new**: brief `docs/art/briefs/pump-station.md` | 8,828 | — |
| Radar Mast (point) | `radar-mast-codex` | **new**: brief `docs/art/briefs/radar-mast.md` | 8,428 (antenna `Radar` 2,408) | — |

The six slice-4 structures were made earlier, are in the ledger and in `models.json`, but no type was mapped to them.
This pass maps them in `units.json` and gives the Missile Battery and the Cannon Tower `"turret": "Turret"` (the Gun
Emplacement and the Gun Post had it already).

## How the three new ones were made

- Briefs: the Generator Truck brief is new, in the style of the Iraq vehicle briefs (sand paint, 6x6, front along glTF
  +Z, `Hull` and `Wheels`, `TeamColor` on the generator roof). The point briefs got the "write the script only, run
  nothing" header, the desert palette and a 4,000-12,000 triangle budget; the Radar Mast's antenna is its own `Radar`
  node.
- Codex CLI (inside the ChatGPT app), `-m gpt-6.3-astra`, reasoning effort xhigh, `-s workspace-write`, one empty
  folder outside git per model, three runs at the same time, one run each.
- Every script (`docs/art/codex-<id>/codex/build_*.py`) was read before it ran: `bpy`, `mathutils` and the Python
  standard library only; no subprocess, no network; it writes only in its own folder (the two point scripts use a
  temporary folder inside it). All three passed their own GLB check on the first run; no change by hand.

## In the game

- `units.json`: the 6 structures and `iraq_generator_truck`. No match type is a box now (`ModelTests.BOX_TYPE_IDS`
  and `ManifestTests.PLACEHOLDER_TYPE_IDS` are empty).
- Defences: the turret slot of slice 4 (`EntityViews.PlaceStructure`, fed from the structure's facing) now has a
  node to turn. The round's `defence.png` is the first defence that turned toward a target.
- Points: `ModelPipeline.BuildAll` also builds `Resources/Rts/Points/<id>` for `PointViews.MODEL_IDS`; the owner
  colour goes on `TeamColor` through the prefab's `UnitVisual`. The Radar Mast's `Radar` turns slowly (view only).

## Pictures

- `row/`: the nine in a row at game size (`tools/art/render_views.py`), right to left in the order of the table.
- Codex's own renders: `docs/art/codex-<id>/codex/preview.png`.
- In the game (the round of 2026-12-13, `unity/Report/`): `model-row.png` (every match type, no box),
  `defence.png` (a China Cannon Tower with its turret turned toward infantry under fire), `point-owned.png` (a Pump
  Station owned by Blue, its tank band and roof edge in the owner's colour).

## Weak points

- The gun under each defence's `Turret` does not elevate.
- The Generator Truck's spare tyre is in `Wheels`; nothing spins wheels on units, so it does not matter today.
