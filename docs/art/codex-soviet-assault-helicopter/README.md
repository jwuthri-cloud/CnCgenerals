# Soviet Assault Helicopter, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/soviet-assault-helicopter.md`. One of the eleven milestone-1 aircraft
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
| Size | 2.200 long x 1.873 wide x 0.650 high tiles (`lengthTiles` 2.2) |
| Triangles | 9,740 |
| File | 1.39 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Metal, Paint, Dark, Glass, TeamColor |
| Nodes | Rotor, TailRotor, Gun, Turret, Body, SovietAssaultHelicopter |
| Front | glTF +Z, pivot on the ground below the centre of mass |

A broad, boxy armoured helicopter with a side-by-side cockpit behind flat armoured panes, two top engines under box dust filters, a five-blade broad-blade rotor, broad stub wings with two rocket pods each, a chin machine gun, a three-blade tail rotor on the right and fixed tricycle wheels; faded dark olive with bolted plates and rust streaks. TeamColor 11.7 % of the top view (stub wing tops, dust-filter lids, fin band).

Moving parts: `Rotor` (origin on the mast axis at the hub), `TailRotor` (origin at its hub, sideways axis), `Turret` (chin turret, vertical axis) with `Gun` (elevation axis) as its child.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-assault-helicopter-codex` (`lengthTiles` 2.2, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
