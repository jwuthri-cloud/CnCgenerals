# China Spotter Drone, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/china-spotter-drone.md`. One of the eleven milestone-1 aircraft
(`docs/design/milestone-1.md`, sections 2.2 to 2.5, 3.5 and 4.1).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`, from an
  empty folder outside git with the reference pictures named in the brief (the faction's tank and air building), plus the
  script and previews of the China Strike Drone as the style reference of the same air arm.
- One run. Codex wrote `build.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its own
  folder), ran headless Blender 5.3.1, re-imported the GLB to check it and wrote `NOTES.md`. Copies are in `codex/`.
  The script was read before it was used. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Result |
|---|---|
| Size | 0.800 long x 0.800 wide x 0.202 high tiles (`lengthTiles` 0.8) |
| Triangles | 4,406 |
| File | 0.32 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Dark, Metal, Paint, Glass, TeamColor |
| Nodes | Prop1, Prop2, Prop3, Prop4, Props, Turret, Body, ChinaSpotterDrone |
| Front | glTF +Z, pivot on the ground below the centre of mass |

An unarmed hovering quadcopter with no canopy: a flat faceted body with a battery box on top, four arms in an X with flat two-blade propellers inside thin guard rings, a camera ball under the nose and four short landing legs; China sand-grey with angular olive and brown blotches. TeamColor 11.2 % of the top view (guard rings, battery lid).

Moving parts: `Props` (an empty) with `Prop1` to `Prop4` as children, each with its origin at its hub on its vertical spin axis; `Turret` is the camera ball, origin at its centre, the lens forward at rest.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `china-spotter-drone-codex` (`lengthTiles` 0.8, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
