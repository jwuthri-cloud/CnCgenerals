# Slice 3 vehicles, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. The ten ground units of milestone-1 slice 3 that the game drew as a plain box
(`UnitVisual.placeholder`) now have their own models. Each was made the same way as the Iraq Air Defence Truck
(`docs/art/codex-iraq-air-defence-truck/README.md`).

## How they were made

- One brief per unit, `docs/art/briefs/<id>.md`, from design `docs/design/milestone-1.md` sections 2.2–2.6. Each brief
  takes the paint and style of its faction's tank brief and asks for the model at game size (1 Blender unit = 1 tile).
- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh,
  `-s workspace-write`, one empty folder outside git per unit, the ten runs at the same time. One run each. The brief
  told Codex to write the script only and run nothing.
- Every script (`docs/art/codex-<id>/codex/build_*.py`) was read before it was run: `bpy`, `bmesh`, `mathutils` and the
  Python standard library only; no subprocess, no network; it writes only in its own folder, and deletes only its own
  temporary files there. Blender 5.3.1 headless ran them.
- Nine scripts passed their own GLB check the first time. The Salvo Track's tracks dip 0.002 tiles below the ground and
  its check allowed 0.00001: the one change by hand is that tolerance, now 0.003.
- Cost: 0.26–0.37 M input tokens (almost all cached) and 33–39 k output tokens per run; about 20 minutes for all ten.

## Result (the game's reader, `node tools/art/inspect-glb.mjs`)

| Unit | Model id | Triangles | Size W × H × L (tiles) | Nodes besides Hull and Wheels/Tracks |
|---|---|---|---|---|
| USA Repair Truck | `usa-repair-truck-codex` | 12,010 | 0.85 × 0.80 × 2.0 | Crane |
| USA Missile Car | `usa-missile-car-codex` | 13,148 | 0.80 × 0.65 × 2.0 | Turret |
| USA Guided Howitzer | `usa-guided-howitzer-codex` | 14,344 | 1.10 × 0.85 × 2.6 | Turret, Turret/Gun |
| China Drone Launcher | `china-drone-launcher-codex` | 11,186 | 0.90 × 0.95 × 2.2 | Turret |
| China AA Missile Carrier | `china-aa-missile-carrier-codex` | 12,192 | 0.85 × 0.85 × 2.0 | Turret |
| Soviet Salvo Track | `soviet-salvo-track-codex` | 16,246 | 1.10 × 0.96 × 2.7 | Turret |
| Soviet AA Gun Track | `soviet-aa-gun-track-codex` | 15,288 | 1.10 × 0.95 × 2.5 | Turret, Turret/Guns |
| Soviet Fighting Track | `soviet-fighting-track-codex` | 15,076 | 1.05 × 0.83 × 2.4 | Turret, Turret/Gun |
| Iraq Fast Attack Car | `iraq-fast-attack-car-codex` | 8,250 | 0.65 × 0.55 × 1.3 | Turret (the gun ring) |
| Iraq Wheel Gun | `iraq-wheel-gun-codex` | 15,650 | 0.90 × 0.70 × 2.3 | Turret, Turret/Gun |

All: one root empty, front along glTF +Z, pivot at the ground centre, materials `Paint`, `Dark`, `Metal`, `Canvas`,
`Glass`, `TeamColor` (mid-grey), one embedded JPEG base-colour atlas, 0.86–1.33 MB. `models.json` gives each its brief
length as `lengthTiles` (so it is drawn at the size it was built), `yawDegrees` 0, `turret` `Turret` (not the Repair
Truck: it has no weapon) and `teamMaterials` `["TeamColor"]`. The tallest is 0.96 tiles; infantry are 0.7, so none
comes near twice their height. Ledger licence `own`. No text, numbers, flags or emblems on any of them (the Iraqi ones
included).

## Pictures

Each faction's new vehicles in a row with its tank, at game length (`tools/art/render_views.py`): `usa/`, `china/`,
`soviet/`, `iraq/` (front three-quarter, side, top, 50° game view). Codex's own renders: `docs/art/codex-<id>/codex/preview.png`.

## Weak points

- The game turns only `Turret`; the gun nodes (`Gun`, `Guns`) do not elevate.
- The Repair Truck's crane does not turn (no `turret` in `models.json`).
