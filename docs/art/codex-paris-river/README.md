# Paris river kit (Kit 2: quays and bridges), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. Seven models for the Paris map, from the shared plan
[paris-kit-plan.md](../briefs/paris-kit-plan.md) (rules 1–9, Kit 2 table) and one brief per model:
[quay-wall](../briefs/paris-quay-wall.md), [quay-wall-steps](../briefs/paris-quay-wall-steps.md),
[quay-corner](../briefs/paris-quay-corner.md), [bridge-arches-long](../briefs/paris-bridge-arches-long.md),
[bridge-arches-short](../briefs/paris-bridge-arches-short.md), [bridge-grand](../briefs/paris-bridge-grand.md),
[bridge-foot](../briefs/paris-bridge-foot.md).

## How it was made

- The seven briefs share one **quay section** (coping and cordon on the water edge, wall face 0.06 behind it down to
  −5.60, a 0.26 parapet with its top at +0.30, courses every 0.35, a pattern that repeats every 1.00), so the quay
  pieces and the bridge abutments meet without a step. Bridges put their abutment faces on the line between the end
  land tiles and the first water tile of the map's deck rectangles (`maps/paris/layout.json` `bridges`): 1 land tile
  at each end for the 18- and 7-long decks, 2 for the 9-long footbridge.
- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, seven runs in parallel,
  each in its own empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C <run folder> --skip-git-repo-check --json - < docs/art/briefs/paris-<model>.md
  ```

- Every run finished on its own with its own re-import checks passing. The scripts use `bpy`, `bmesh`, `mathutils`
  and the standard library (plus `struct`/`zlib`/`json` for the GLB checks); the only `subprocess` call starts
  Blender again on the same script to verify the export; they write and delete only in their own folder.
- `codex/<model>/` holds Codex's script (`build_<model>.py`), its `NOTES.md` and its own `preview.png`. Rebuild:
  `blender -b --factory-startup --python build_<model>.py` from the script's folder.
- **One hand fix:** `quay-corner` came out darker and more ochre than the rest of the kit (mean of the brighter half
  of its texture RGB 116/102/76 against 181/171/149 for `quay-wall`). Its base-colour JPEG was multiplied by
  (1.50, 1.62, 1.88) with [glbtex.py](glbtex.py) (`python3 glbtex.py tint IN.glb OUT.glb r g b`; `stats` prints the
  numbers). Geometry untouched. Rerunning `codex/quay-corner/build_quay_corner.py` gives the untinted file.

## Checks (`node tools/art/inspect-glb.mjs`, the game's reader)

Footprints are glTF x × z; heights glTF y. Every file has one 1024² JPEG in a `bufferView`, no `uri`; the reader's
only warning is "sampler wrap and filter settings dropped". Nodes: root `Paris_<Model>` with children
`Paris_<Model>_Stone` and `Paris_<Model>_Iron`. Pivot at the street / deck-top centre (height 0) for all seven.

| Model | Triangles | Footprint | Height range | Materials | Image | GLB |
|---|---|---|---|---|---|---|
| `quay-wall` (≤ 600, 1 × 1) | 418 | 1.000 × 1.000 | −5.6 … +0.30 | Iron, Stone, Paving | 1 JPEG, no uri | 217 kB |
| `quay-wall-steps` (≤ 1,200, 2 × 1) | 1,120 | 2.000 × 1.000 | −5.6 … +0.30 | Iron, Stone, Paving | 1 JPEG, no uri | 252 kB |
| `quay-corner` (≤ 700, 1 × 1) | 616 | 1.000 × 1.000 | −5.6 … +0.30 | Iron, Stone, Paving | 1 JPEG, no uri | 229 kB |
| `bridge-arches-long` (≤ 8,000, 6 × 18) | 7,380 | 6.000 × 18.000 | −6.0 … +1.45 (lamps) | Iron, Stone, Paving | 1 JPEG, no uri | 706 kB |
| `bridge-arches-short` (≤ 5,000, 6 × 7) | 4,092 | 6.000 × 7.000 | −6.0 … +1.07 (lamp) | Iron, Stone, Paving | 1 JPEG, no uri | 468 kB |
| `bridge-grand` (≤ 10,000, 8 × 18) | 9,936 | 8.000 × 18.000 | −6.0 … +3.60 (finials) | Iron, Dark, Gilt, Stone, Paving | 1 JPEG, no uri | 857 kB |
| `bridge-foot` (≤ 3,000, 6 × 9) | 2,484 | 6.000 × 9.000 | −5.6 … +0.75 (lamps) | Iron, Paving, Stone | 1 JPEG, no uri | 333 kB |

All seven are inside their triangle budgets and footprints (exact to 0.001), at most 5 materials, no text, emblems
or statues.

## Pictures

- `views/<model>/`: front three-quarter, side, top and the 50° game view (`tools/art/render_views.py`; that tool sets
  each model's lowest point on its sand ground, so the quays and bridges stand on their −5.6/−6 feet there).
- [quay-row.png](quay-row.png): the kit together, from [quay_row.py](quay_row.py) — a row of `quay-wall` pieces with
  one `quay-wall-steps`, meeting the land end of a `bridge-arches-short`, more `quay-wall` and a `quay-corner` that
  turns the bank, over a flat water plane at −5.25 and a street plane at 0.
- `codex/<model>/preview.png`: Codex's own renders.

## Verdict

Usable as a kit. The quay row tiles without visible seams (courses, coping, cordon and stains line up across the
tile lines), the stair piece drops into the row with matching ends, and the short bridge's abutment continues the
quay face. The bridges read clearly from above: a narrow five-arch stone bridge, a short two-arch bridge with
half-round refuges over its pier, a grand steel arch with open ring-and-post spandrels, gilt finials on four stone
pylons and candelabrum lamps, and a plain girder footbridge with flagstone deck and steel railings. Light war damage
on each (shell scars, soot, a missing coping run, a bent railing, one finial gone, one lamp broken); roads clear.

What misses the brief or is weak:

- `quay-corner` needed the colour fix above; the seven textures are made separately, so tone still varies a little
  between pieces (the bridges are a touch greyer than the quays).
- The stone overall reads cleaner and lighter than the plan's soot grey; the wet band at the waterline is thin.
- `bridge-arches-long`: the arches are round-headed with tall piers rather than the shallow segmental arches asked
  for; the cutwaters and pier pedestals are there.
- `bridge-arches-short`: the refuges bulge out past the parapet line on both faces of it (partly over the pavement
  strip), not only outward.
- `bridge-grand`: the steel arch is higher than "very flat" (springing about −4.4 as briefed, so a rise of about 3.8
  over 16).
- Not checked in Unity: lighting, the water shader against the wall feet, and how the placer turns `quay-wall` and
  `bridge-foot`.

## In the game

Not added to the shared manifests. [manifest.json](manifest.json) holds the entries to merge: `unityModels` for
`unity/Assets/Rts/Models/models.json` (no `lengthTiles`: kit pieces are built at 1 unit = 1 tile and must be drawn
at scale 1) and `ledger` for `public/assets/ledger.json` (licence `own`, sha256 of the delivered GLBs). GLBs are in
`public/assets/models/paris-<model>-codex/` and `unity/Assets/Rts/Models/paris-<model>-codex/` (no `.meta` files).
