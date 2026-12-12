# Iraq Pursuit Jet, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/iraq-pursuit-jet.md`. One of the eleven milestone-1 aircraft
(`docs/design/milestone-1.md`, sections 2.2 to 2.5, 3.5 and 4.1).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`, from an
  empty folder outside git with the reference pictures named in the brief (the faction's tank and air building), plus the
  script and previews of the Iraq Ground Attack Jet as the style reference of the same air arm.
- One run. Codex wrote `build.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its own
  folder), ran headless Blender 5.3.1, re-imported the GLB to check it and wrote `NOTES.md`. Copies are in `codex/`.
  The script was read before it was used. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Result |
|---|---|
| Size | 1.800 long x 1.050 wide x 0.480 high tiles (`lengthTiles` 1.8) |
| Triangles | 8,672 |
| File | 1.00 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Paint, Dark, Metal, TeamColor, Glass |
| Nodes | Exhaust, Gear, Body, IraqPursuitJet |
| Front | glTF +Z, pivot on the ground below the centre of mass |

A slender single-seat single-engine fighter: a long pointed nose with a pitot, a bubble canopy, a clipped delta wing with root extensions, one tall fin and no tailplanes, half-round side intakes with shock cones, four air-to-air missiles (wing tips and under the wings), gear down as a separate node; pale sand with soft light-brown bands. TeamColor 9.4 % of the top view (outer delta panels, fin, spine band).

`Gear` holds all the landing gear so the game can hide it in flight. Empty `Exhaust` at the nozzle exit for a later engine glow.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `iraq-pursuit-jet-codex` (`lengthTiles` 1.8, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
