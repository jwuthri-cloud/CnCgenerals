# USA Attack Helicopter, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/usa-attack-helicopter.md`. One of the eleven milestone-1 aircraft
(`docs/design/milestone-1.md`, sections 2.2 to 2.5, 3.5 and 4.1).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`, from an
  empty folder outside git with the reference pictures named in the brief (the faction's tank and air building).
- One run. Codex wrote `build.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its own
  folder), ran headless Blender 5.3.1, re-imported the GLB to check it and wrote `NOTES.md`. Copies are in `codex/`.
  The script was read before it was used. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Result |
|---|---|
| Size | 2.000 long x 1.674 wide x 0.601 high tiles (`lengthTiles` 2.0) |
| Triangles | 9,106 |
| File | 1.41 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Metal, Dark, Paint, Glass, TeamColor |
| Nodes | Rotor, TailRotor, Gun, Turret, Body, UsaAttackHelicopter |
| Front | glTF +Z, pivot on the ground below the centre of mass |

A narrow faceted tandem two-seat helicopter with a five-blade rotor, buried engines under faceted cowlings, anhedral stub wings with one rocket pod each, a three-barrel chin cannon, a canted fin with a four-blade tail rotor on the right, and skids. TeamColor 9.0 % of the top view (stub wings, cowling doors, fin).

Moving parts: `Rotor` (origin on the mast axis at the hub), `TailRotor` (origin at its hub, sideways axis), `Turret` (chin turret, vertical axis) with `Gun` (elevation axis) as its child.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `usa-attack-helicopter-codex` (`lengthTiles` 2.0, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
