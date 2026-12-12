# Paris street props (Kit 3), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. The 14 street props of Kit 3 of [paris-kit-plan.md](../briefs/paris-kit-plan.md), for the Paris map
([map-paris.md](../../design/map-paris.md)): trees, street furniture, wrecked cars, barricades and rubble.

## How it was made

- Four briefs, one per group, each with the plan's rules 1–9 written out:
  [paris-trees.md](../briefs/paris-trees.md), [paris-furniture.md](../briefs/paris-furniture.md),
  [paris-cars.md](../briefs/paris-cars.md), [paris-defences.md](../briefs/paris-defences.md).
- Four parallel Codex runs (the CLI inside the ChatGPT app, `gpt-6.3-astra`, reasoning `xhigh`), each from an empty
  folder outside git, with the command of rule 9. Each run took 20–30 minutes and finished on its own with its own
  re-import checks passing. No re-run and no hand fix was needed.
- `codex/<group>/` holds Codex's script (`build_<group>.py`), its report (`NOTES.md`) and its preview. Each script
  uses only `bpy`, `mathutils` and the standard library, writes only in its own folder (temporary JPEGs it deletes),
  and starts Blender again on itself to audit the exported GLBs. Rebuild: `blender -b --factory-startup --python
  build_<group>.py` from the script's folder.
- `views/<group>/` are `tools/art/render_views.py` renders (front three-quarter, side, top, 50° game view).
- `lineup.png` is all 14 props on a 1-tile checker around the China line tank (`china-tank-codex`, scaled to
  2.3 tiles), at true game scale; made with `lineup.py` (in this folder).

## Checks (`node tools/art/inspect-glb.mjs`, glTF axes: x × height × z)

Every GLB: one root `Paris_<Model>`, lowest point 0 (except the stair pit), one 1024² JPEG in a `bufferView` and no
`uri`, at most 4 materials, no cameras, lights or animation.

| Model | Triangles (budget) | Size x × h × z (brief) | Materials | File |
|---|---|---|---|---|
| `plane-tree` | 1,458 (1,500) | 1.400 × 1.800 × 1.400 (1.4 crown, 1.8 high) | 3 | 464 kB |
| `plane-tree-bare` | 981 (1,000) | 1.177 × 1.494 × 1.096 (≤ 1.2, 1.4–1.6) | 3 | 352 kB |
| `plane-tree-fallen` | 1,184 (1,200) | 2.000 × 0.551 × 0.888 (2.0 long) | 3 | 377 kB |
| `street-lamp` | 398 (400) | 0.210 × 1.000 × 0.174 (1.0 high) | 3 | 128 kB |
| `bench` | 276 (300) | 0.600 × 0.166 × 0.200 (0.6 × 0.2) | 2 | 191 kB |
| `kiosk` | 790 (800) | 0.500 × 0.805 × 0.500 (0.5 × 0.5 × 0.8) | 4 | 165 kB |
| `bollards` | 296 (300) | 1.000 × 0.140 × 0.070 (1 × ≤ 0.2) | 2 | 133 kB |
| `metro-railing` | 710 (800) | 1.000 × 0.429 × 0.500 (1.0 × 0.5; pit to −0.3) | 3 | 210 kB |
| `car-wreck-a` | 943 (1,200) | 0.598 × 0.430 × 1.300 | 1 | 218 kB |
| `car-wreck-b` | 937 (1,200) | 0.622 × 0.402 × 1.450 | 1 | 210 kB |
| `car-wreck-c` | 1,017 (1,200) | 0.630 × 0.587 × 1.450 | 1 | 253 kB |
| `barricade` | 1,196 (1,200) | 2.000 × 0.387 × 0.600 (2.0 × 0.6) | 4 | 280 kB |
| `sandbags` | 576 (600) | 1.000 × 0.222 × 0.400 (1.0 × 0.4) | 1 | 193 kB |
| `rubble-pile` | 796 (800) | 1.000 × 0.405 × 1.000 (1 × 1 × 0.4) | 4 | 287 kB |

All 14 are within budget and size. Fronts face +Z (cars: the bonnet; bench: the seat; sandbags: the bulge; metro
railing: the open stair end). The reader drops sampler settings (a warning, not an error).

## Verdict

Usable as delivered. Next to the tank the scale reads right: cars a little over half the tank's length, trees taller
than the tank, the barricade as long as a tank, bollards and bench small. No text, plates, badges, posters, people
or animals anywhere; the cars are generic boxes-and-wedges, the railing is a plain square-post design.

What misses the brief or needs care:

- `metro-railing`: the stair pit goes down to −0.3. The game's ground is a heightfield, so the pit is hidden unless
  the placer lowers or cuts the terrain under it; on flat ground only the railing and the slab show (see the
  line-up). The railing is thin (0.12) and may vanish at game zoom.
- Trees: the leaves are a little brighter and more saturated than #5E6B45 and read as low-poly clumps.
- `barricade`, `rubble-pile`, `kiosk`: the limestone and the zinc roof are clean and pale; little soot.
- Cars and sandbags use one material each, so they cannot be tinted per part (not needed for props).

## For the parent session

`manifest.json` holds the 14 entries to merge: `unityModels` for `unity/Assets/Rts/Models/models.json` (id, file,
`yawDegrees` 0, no `lengthTiles`: props are drawn at their own size, 1 unit = 1 tile) and `ledger` for
`public/assets/ledger.json` (licence `own`, sha256 of the GLB). Props are not units, so nothing goes into
`public/assets/models.json` or `units.json`.
