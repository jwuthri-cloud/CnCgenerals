# Iraq Scout Helicopter, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/iraq-scout-helicopter.md`. One of the eleven milestone-1 aircraft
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
| Size | 1.600 long x 1.400 wide x 0.480 high tiles (`lengthTiles` 1.6) |
| Triangles | 7,964 |
| File | 1.03 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Dark, Metal, Paint, TeamColor, Glass |
| Nodes | Rotor, TailRotor, Gun, Turret, Body, IraqScoutHelicopter |
| Front | glTF +Z, pivot on the ground below the centre of mass |

The lightest helicopter of the game: a small angular two-seat cabin behind a framed windscreen of flat panes, one turbine on top, a four-blade slim-blade rotor, a chin turret with twin light machine guns, a slim tailboom with a T-tail and an open two-blade tail rotor on the left, and skids; pale sand with soft light-brown bands. TeamColor 10.0 % of the top view (tailplane halves, fin band, engine covers).

Moving parts: `Rotor` (origin on the mast axis at the hub), `TailRotor` (origin at its hub, sideways axis), `Turret` (chin turret, vertical axis) with `Gun` (elevation axis) as its child.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `iraq-scout-helicopter-codex` (`lengthTiles` 1.6, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
