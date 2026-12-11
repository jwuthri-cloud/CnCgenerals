# China line tank, made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, the China main battle tank ("Line Tank"), from the brief `docs/art/briefs/china-tank.md`.
It is made the same way as the USA harvester pilot (`docs/art/pilot-codex-harvester/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10, the copy inside the ChatGPT app, on `gpt-6.2-astra`, reasoning effort `xhigh`.
  The command is the same as the pilot's, without reference pictures, from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json - < docs/art/briefs/china-tank.md
  ```

- Codex wrote `build_tank.py` (1,059 lines, only `bpy`, `mathutils` and the Python standard library; the only
  `subprocess` call starts Blender again on the same script to check the export). It ran Blender 8 times in
  about 9 minutes. Then the subscription usage limit stopped it during its last review, before it wrote
  `NOTES.md`.
- Two problems remained at the stop. They were fixed by hand, without a second Codex run:
  1. The script exported with `export_keep_originals=True`. Blender then gives the packed image both a `uri` and a
     `bufferView`, and the game's reader refuses the file. The fix is one flag: `export_keep_originals=False`.
     `codex/build_tank.py` is the script with this fix.
  2. The script's own size check fails on its own strict tolerance for the hull bounds. The game reader's numbers
     below match the brief, so the check was left as it is.
- `codex/preview.png` is Codex's own render (hard noon sun, desert ground).

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 10,000–20,000 | 19,586 (Hull 4,034, Tracks 9,360, Turret 4,744, Gun 1,448) |
| Size (glTF x, y, z) | 1.25 × ~0.75 × 2.3 hull + 0.9 gun | 1.250 × 0.994 × 3.200 (the roof machine gun is the top) |
| Front | glTF +Z | +Z (bounds z −1.15…2.05: hull ±1.15, gun to 2.05) |
| Pivot | ground centre of the hull | x ±0.625, bottom of the tracks at y −0.001 |
| Nodes | LineTank, Hull, Tracks, Turret (separate), Gun | LineTank/Hull, LineTank/Tracks, LineTank/Turret, Turret/Gun |
| Turret pivot | on the ring axis | glTF (0, 0.465, 0.205), no rotation |
| Materials | ≤ 5, one `TeamColor` | Paint, Dark, Metal, Glass, TeamColor |
| Textures | one set, JPEG | one 2048² JPEG base-colour atlas (772 kB); no roughness map |
| File | under 4 MB | 1.82 MB |

The reader drops the sampler settings (a warning, not an error).

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, at 2.2 tiles long.
- `side-by-side/`: the line tank (2.2 tiles) next to the current tank model of the game, `abrams-gsr19891`
  (2.3 tiles, turned by its `yawDegrees` of −90). `tools/art/render_views.py` now takes an optional yaw per model
  (`MODEL.glb:LENGTH:YAW`) for this.
- `codex/preview.png`: Codex's own render.

## Verdict

It reads as a grounded modern tank: a low hull, an angular welded turret with a wedge front, a long gun with a
fume extractor and a thermal sleeve, a bustle with a rail, sectioned side skirts, a roof machine gun, two smoke
discharger banks, hatches and periscopes, and exhaust grilles on the engine deck. It is clearly lower and narrower
than the Abrams. The camouflage is pale sand-grey with olive and brown blotches, and the edge wear is dark and soft
(no white speckle). It has no emblem or text.

Weak points: under a neutral light the base looks almost white and quite clean; the dust toward the bottom is light.
The `TeamColor` skirt panels are plain grey and look flat until the game tints them. A second Codex round (after the
usage limit resets) could darken the base a little and strengthen the dust and grime.

## In the game

Added as `china-tank-codex` in `unity/Assets/Rts/Models/models.json` (`lengthTiles` 2.2, `yawDegrees` 0,
`turret` "Turret", `teamMaterials` ["TeamColor"]) and in `public/assets/ledger.json` (licence `own`).
It is not mapped in `units.json`: the game has one tank type, `vehicle_tank`, with no faction, and it stays on the
Abrams. Map it when the game has a China tank unit.
