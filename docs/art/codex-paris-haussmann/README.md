# Paris Haussmann kit (Kit 1), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. The eight Haussmann building modules of Kit 1 in [paris-kit-plan.md](../briefs/paris-kit-plan.md),
for the Paris map ([map-paris.md](../../design/map-paris.md)). The city placer puts these modules on whole tiles of
the `b` blocks: facades along the street edges, corners on the block corners, and roof-fill on the inside.

## How it was made

- There is one brief per model: `docs/art/briefs/paris-<model>.md`. Each brief repeats one **shared module spec**
  so that the modules tile. The spec gives these values:
  - Facade wall at depth 0.08. The cornice and the balconies project to the front edge of the footprint.
  - Floor lines at 0.45, 0.80, 1.13, 1.44 and 1.72. The eaves are at exactly 1.90.
  - Continuous balconies with slab tops at 0.80 and 1.44.
  - One mansard section: 1.90 at d 0.08, 2.36 at d 0.20, 2.50 at d 0.38, then flat zinc at 2.50 to the back.
  - Bays every 0.50, with one dormer per bay. One chimney stack per tile, top at 2.80.
  - The corners use the lower of the two fronts' sections, min(M(d_front), M(d_side)). That way their outer edges
    match a facade on each street.
  - The roof-fill has a flat 2.40 band on all four edges.
- Codex CLI, the copy inside the ChatGPT app, on `gpt-6.3-astra`, reasoning effort `xhigh`. The eight runs went in
  parallel, each in its own empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C <run folder> --skip-git-repo-check --json - < docs/art/briefs/paris-<model>.md
  ```

- Each model took one run of 10 to 25 minutes, and each run finished with its own checks passing. No re-run and no
  hand fix were needed.
- `codex/<model>/` holds Codex's script `build_<model>.py`, its report `NOTES.md` and its own `preview.png`. The
  scripts use only `bpy`, `bmesh`, `mathutils` and the standard library. They write only into their own folder.
  Their one `subprocess` call starts Blender again on the same script to check the export. Some scripts rewrite the
  GLB JSON after the export so that the image has no `uri`.
- To rebuild a model, run `blender -b --factory-startup --python build_<model>.py` from the script's folder.

## Checks (the game's reader, `node tools/art/inspect-glb.mjs`)

Every model:
- One 1024² JPEG in a `bufferView`, no `uri`.
- 0 animations.
- The root empty is at the origin, at street level. The fronts face glTF +Z (the corners also face +X).
- The only reader warning is "sampler wrap and filter settings dropped".

| Model | Root | Footprint (x × z), brief | Result | Height | Triangles (budget) | Materials | File |
|---|---|---|---|---|---|---|---|
| `facade-2-shops` | `Paris_Facade2Shops` (Walls, Roof, Ironwork, Shops, Debris) | 2 × 2 | 2.000 × 2.000 | 2.80 | 2,844 (3,000) | Stone, Dark, Iron, Zinc, Trim | 410 kB |
| `facade-2-doors` | `Paris_Facade2Doors` (Walls, Roof, Ironwork, Door) | 2 × 2 | 2.000 × 2.000 | 2.80 | 2,875 (3,000) | Trim, Iron, Zinc, Dark, Stone | 415 kB |
| `facade-2-damaged` | `Paris_Facade2Damaged` (Walls, Roof, Ironwork, Debris) | 2 × 2 | 2.000 × 2.000 | 2.80 | 2,924 (3,000) | Stone, Zinc, Trim, Iron, Dark | 388 kB |
| `facade-2-ruin` | `Paris_Facade2Ruin` (Walls, Debris) | 2 × 2 | 2.000 × 2.000 | 0.99 (0.6–1.0) | 2,994 (3,000) | Stone, Zinc, Iron, Dark, Trim | 504 kB |
| `facade-1` | `Paris_Facade1` (Walls, Roof, Ironwork) | 1 × 2 | 1.000 × 2.000 | 2.80 | 1,546 (1,600) | Iron, Stone, Zinc, Dark, Trim | 311 kB |
| `corner` | `Paris_Corner` (Walls, Roof, Ironwork, Shops, Dome) | 2 × 2 | 2.000 × 2.000 | 2.80 | 3,434 (3,500) | Zinc, Iron, Stone, Dark, Trim | 451 kB |
| `corner-damaged` | `Paris_CornerDamaged` (Walls, Roof, Ironwork, Debris) | 2 × 2 | 2.000 × 2.000 | 2.80 | 3,415 (3,500) | Stone, Trim, Zinc, Iron, Dark | 389 kB |
| `roof-fill` | `Paris_RoofFill` (Roofs, Chimneys, Debris) | 2 × 2 | 2.000 × 2.000 | 2.79 | 1,491 (1,500) | Zinc, Stone, Dark, Iron | 303 kB |

The bounds are exact (±0.000). The heights are the chimney pots. The tops of the mansards are at 2.50.

## Pictures

- `views/<model>/`: front three-quarter, side, top and the 50° game view, made with `tools/art/render_views.py`.
- **`street-row.png`** (50° game view) and `street-row-front.png`, made with `street_row.py` in this folder:
  - The front row, left to right: `corner` (turned −90°), `facade-2-shops`, `facade-2-doors`, `facade-2-damaged`,
    `facade-1`, `facade-2-ruin`, `corner-damaged`.
  - On the side streets: a `facade-2-doors` turned to face −x and a `facade-2-shops` turned to face +x.
  - Behind the row: five `roof-fill` pieces. The last one overlaps by one tile, because the gap is 9 wide.
  - To render it: `blender -b --factory-startup --python street_row.py -- public/assets/models <out dir>`.
- `codex/<model>/preview.png`: Codex's own renders.

## Verdict

The kit tiles. In the street row these features run unbroken across all the modules, the two corners included, and
the row reads as one Paris street wall:
- the cornice at 1.90,
- the two balcony lines,
- the mansard break, the dormer rhythm and the flat zinc tops.

The corner mansards wrap the 45° chamfer with mitred hips and meet the side-street facades. The damaged facade and
the damaged corner keep the intact section at their party walls. The ruin stands 0.99 high, and you see the
neighbour's plain party wall above it, as planned. The roof-fill reads as back roofs with a light court, a skylight
and chimneys.

Each module has:
- cream rusticated limestone,
- iron balconies with the ironwork pattern painted into the texture,
- zinc mansards with dormers,
- blank signboards,
- soot plumes, shell holes, boarded windows and scorched zinc.

There is no text, emblem, flag or person.

Weak points:
- The stone reads light and fairly clean in the review light, cleaner than the plan's soot-grey. The soot is
  concentrated around the damage and at the ground. The Paris look profile in Unity (overcast, lower exposure) may
  be enough; if not, the kit needs a darker grime pass on the texture.
- The `corner` café awning has red-and-cream stripes, more saturated than the rest of the kit.
- The rubble of `facade-2-ruin` spills out through the ground-floor openings, not as a broad slope over the whole
  front edge.
- The intact modules show the same windows in the same places, so a long row of one module repeats visibly. The
  placer should mix the modules.

## In the game

`manifest.json` holds the entries to merge:
- `unityModels`: entries for `unity/Assets/Rts/Models/models.json` (`yawDegrees` 0, no `lengthTiles`: the modules
  are modelled at 1 unit = 1 tile and placed unscaled).
- `ledger`: entries for `public/assets/ledger.json` (licence `own`, sha256 of each GLB).

The shared manifests are not edited here. The GLBs are in `public/assets/models/paris-<model>-codex/` and
`unity/Assets/Rts/Models/paris-<model>-codex/`. The two copies are identical.
