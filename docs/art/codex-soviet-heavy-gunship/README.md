# Soviet Heavy Gunship, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. From the brief `docs/art/briefs/soviet-heavy-gunship.md`. One of the eleven milestone-1 aircraft
(`docs/design/milestone-1.md`, sections 2.2 to 2.5, 3.5 and 4.1).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`, from an
  empty folder outside git with the reference pictures named in the brief (the faction's tank and air building), plus the
  script and previews of the Soviet Assault Helicopter as the style reference of the same air arm.
- One run. Codex wrote `build.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its own
  folder), ran headless Blender 5.3.1, re-imported the GLB to check it and wrote `NOTES.md`. Copies are in `codex/`.
  The script was read before it was used. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Result |
|---|---|
| Size | 2.400 long x 1.906 wide x 0.750 high tiles (`lengthTiles` 2.4) |
| Triangles | 9,766 |
| File | 1.46 MB, one baked JPEG base colour in a `bufferView` |
| Materials | Metal, Paint, Dark, Glass, TeamColor |
| Nodes | Rotor, TailRotor, Gun, Turret, Body, SovietHeavyGunship |
| Front | glTF +Z, pivot on the ground below the centre of mass |

A massive, wide armoured gun helicopter, a flying tank: a side-by-side armoured cockpit with small thick panes, two armoured engine pods with box dust filters and exhaust deflectors, a six-blade broad-blade rotor, a large chin turret with a twin-barrel autocannon, ammunition sponsons on both sides, twin tail fins, a four-blade tail rotor on the right and heavy fixed wheels; faded dark olive with bolted plates. TeamColor 10.5 % of the top view (sponson tops, dust-filter lids, twin fins).

Moving parts: `Rotor` (origin on the mast axis at the hub), `TailRotor` (origin at its hub, sideways axis), `Turret` (chin turret, vertical axis) with `Gun` (elevation axis) as its child.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view, rendered with `tools/art/render_views.py`.
- `codex/preview.jpg` and `codex/preview-top.jpg`: Codex's renders.
- Line-ups: `docs/art/codex-aircraft/`.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-heavy-gunship-codex` (`lengthTiles` 2.4, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. Not in `units.json`: aircraft come with design slice 8. The game
does not spin the rotors or propellers, hide the landing gear in flight or draw the engine glow yet.
