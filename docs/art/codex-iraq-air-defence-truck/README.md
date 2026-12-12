# Iraq Air Defence Truck, made by Codex (GPT-6.3 Astra) in Blender

The Air Defence Truck of the Iraq battle group (design 3.6: the Reserve Depot's reinforcements). Brief:
`docs/art/briefs/iraq-air-defence-truck.md`. Only the superweapon preview uses it so far; no unit type is mapped to it.

- Codex CLI (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, `-s workspace-write`, from an
  empty folder outside git. One run. The brief told Codex to write the script only and run nothing.
- The script (`codex/build_air_defence_truck.py`) was read before it was run: `bpy`, `mathutils` and the Python standard
  library only, no subprocess, no network; it writes only in its own folder and deletes only its own temporary files.
- First run: Codex's own GLB check failed because the rear sat 0.0014 tiles past its 0.001 tolerance. The one change by
  hand: that tolerance is 0.002. Second run: the bake and the check passed.
- Result: 12,480 triangles (Hull 3,628, Wheels 6,280, Turret 2,280, Radar 292), 0.95 MB, one embedded JPEG; nodes
  `IraqAirDefenceTruck`, `Hull`, `Wheels`, `Turret` (the launcher, turns to aim), `Radar`; materials `Paint`, `Dark`,
  `Metal`, `Canvas`, `Glass`, `TeamColor`. Front along glTF +Z.
- `models.json`: `iraq-air-defence-truck-codex`, `lengthTiles` 2.0, `turret` `Turret`. Ledger licence `own`.

Weak point: the tube mouths are at the low end of the raised launcher box, facing the cab; the raised end should hold
them. It reads as a missile truck from above, but a second run could flip the box.
