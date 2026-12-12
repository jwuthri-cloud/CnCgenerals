# China Headquarters, made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, the China Headquarters, from the brief `docs/art/briefs/china-hq.md`. It is one of the
four Headquarters that pilot the style of the new building set. China's tell is scale and industry: wide repeating
roofs and cranes.

## How it was made

- Codex CLI 0.176.0-alpha.10, the copy inside the ChatGPT app, on `gpt-6.2-astra`, reasoning effort `xhigh`,
  from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json - < docs/art/briefs/china-hq.md
  ```

- One run of 15 minutes, finished on its own with its own checks passing. No hand fix was needed.
- Codex wrote `codex/build_hq.py` (only `bpy`, `mathutils` and the Python standard library; the only `subprocess`
  call starts Blender again on the same script to check the export; it writes and deletes only in its own folder).
  `codex/NOTES.md` is its report, with the pivots of every moving part. `codex/preview.png` is its own render of the
  finished building, and `codex/preview-states.png` shows the `Scaffold` (left) and `Rubble` (right) states.
- Rebuild: `blender -b --factory-startup --python build_hq.py`, run from the folder of the script.

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 12,000–20,000 | 19,875 (Scaffold 2,444 and Rubble 2,460 included) |
| Footprint | exactly 4 × 4 | 4.000 × 4.000 (glTF x −2…2, z −2…2) |
| Height | 1.5–2.5 | 2.388 (the crane); Rubble at most 0.339 |
| Front | glTF +Z, like the tanks | the vehicle door faces +Z |
| Pivot | ground centre | bottom at y 0, centred |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | ChinaHQ; Hall, Hall_Power, Hall_Receiving, Hall_Roof, Hall_Runways; Door; Crane with child Hoist; Conveyor; Fan_1–3; Scaffold; Rubble |
| Materials | ≤ 7, one `TeamColor` | Dark, Steel, TeamColor, Paint, Concrete, Roof, Glass; TeamColor 9 % of the top view (front roof sheets, crane bridge web plates) |
| Textures | one 2048 JPEG, in a `bufferView`, no `uri` | one 2048² JPEG atlas (994 kB), no `uri`; no roughness map |
| File | under 4 MB | 2.39 MB |

The reader drops the sampler settings (a warning, not an error). `Scaffold` and `Rubble` are exported visible: the
game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, at 4 tiles. `Scaffold` and `Rubble` are left out
  (`tools/art/render_views.py` now drops nodes with those names).
- `side-by-side/`: the HQ (4 tiles) next to the China line tank (`china-tank-codex`, 2.2 tiles) for scale.
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders.

## Verdict

It reads as a big military machine hall: three identical north-light roof bays with glazed strips, a double-girder
gantry crane on runways over the roofs with a trolley and hook, a roll-up vehicle door in the front with a personnel
door and steps, an ore receiver on the right side with crystals in it and a covered conveyor up into the hall, a
transformer yard and a tall rusty exhaust stack at the back, roof ventilators, ladders, crates and drums. The walls
are grey-green corrugated steel over a sand-grey concrete base. No emblem, flag or text. It fits the tank's family.

Weak points: in the neutral review light the roofs look pale and fairly clean, and the dust on the walls is light. The
`TeamColor` parts are plain grey until the game tints them. The roof bays run front to back, so the repetition is
clearest from the front or the back.

## In the game

Added as `china-hq-codex` in `unity/Assets/Rts/Models/models.json` (no `lengthTiles`, so a structure that uses it is
scaled to its footprint; `yawDegrees` 0; `teamMaterials` ["TeamColor"]) and in `public/assets/ledger.json` (licence
`own`). It is not mapped in `units.json`: the Unity hookup comes after the pilot is approved. The hookup must hide
`Scaffold` and `Rubble` by default.
