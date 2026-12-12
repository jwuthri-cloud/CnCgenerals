# China Drone Bomber, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/china-drone-bomber.md`. One of the eleven milestone-1 aircraft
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
| Size | 1.450 long x 2.000 wide x 0.450 high tiles (`lengthTiles` 2.0) |
| Triangles | 8,412 |
| File | 0.70 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Paint, Dark, Metal, TeamColor, Glass |
| Nodes | Exhaust, Exhaust2, Gear, Body, ChinaDroneBomber |
| Front | glTF +Z, pivot on the ground below the centre of mass |

The largest China drone, unmanned with no canopy: a broad deep body with a closed belly bomb bay and a sensor ball under the blunt nose, a long straight tapered wing wider than the aircraft is long, two turbofan pods on top of the inner wing, twin tail booms joined by a tailplane with a fin on each boom, gear down as a separate node; China sand-grey with angular olive and brown blotches. TeamColor 10.2 % of the top view (outer wing panels, tailplane).

`Gear` holds all the landing gear so the game can hide it in flight. Empties `Exhaust` and `Exhaust2` at the two engine nozzle exits for a later engine glow.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `china-drone-bomber-codex` (`lengthTiles` 2.0, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
