# Paris landmarks (Kit 4), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. The five set pieces of the Paris map ([map-paris.md](../../design/map-paris.md), section 7), from
the plan [paris-kit-plan.md](../briefs/paris-kit-plan.md) and one brief each: `docs/art/briefs/paris-<model>.md`.

## How they were made

- The Art session "Paris landmarks" wrote the briefs and ran Codex once per landmark, each in its own empty folder
  outside git, with the command of rule 9 of the plan (`-m gpt-6.3-astra`, reasoning effort `xhigh`). It checked each
  GLB with `tools/art/inspect-glb.mjs`. That session then lost access to the repository folder, so the parent session
  copied the files in, wrote this README and the manifest, and committed them. No file was changed by hand.
- `codex/<model>/`: Codex's Blender script, its `NOTES.md` and its own previews (`preview.png` at 50°, `preview-top.png`).
- Rebuild one: `blender -b --factory-startup --python build_<model>.py`, run from the folder of the script.

## Checks (`node tools/art/inspect-glb.mjs`)

| Model | Footprint (x × z) | Height | Triangles (budget) | File |
|---|---|---|---|---|
| `paris-eiffel-tower-codex` | 5.00 × 5.00 | 13.48 | 20,905 (25,000) | 2.0 MB |
| `paris-arc-de-triomphe-codex` | 5.00 × 5.00 | 3.60 | 13,018 (15,000) | 1.8 MB |
| `paris-invalides-dome-codex` | 5.00 × 5.00 | 7.00 | 18,086 (20,000) | 2.0 MB |
| `paris-notre-dame-codex` | 6.00 × 9.00, west front to +Z | 6.00 | 21,977 (25,000) | 2.4 MB |
| `paris-concorde-obelisk-codex` | 5.00 × 5.00 | 6.00 | 7,539 (8,000) | 1.2 MB |

Each has one 2048² JPEG base colour in a `bufferView` (no `uri`) and at most 5 materials. Warnings: the reader drops
the sampler settings (all five) and the `KHR_materials_specular` extension (the Eiffel Tower); neither is an error.

## Pictures

`previews.png`: Codex's 50° previews side by side (Eiffel Tower, Arc, dome, Notre-Dame, obelisk). In-engine pictures
are made with `Rts.Editor.MapGreybox.ParisMatch` (see map-paris.md, section 11).

## Verdict

All five read at a glance: the Eiffel Tower's lattice and arches, the Arc's great arch with simplified reliefs, the
gilt ribbed dome with a shell hole over its square base, Notre-Dame's two towers, nave, flying buttresses and the
spire, and the obelisk between two dry fountains. Damage is light and fitting (chipped stone, soot, a scorched roof).
No text, no inscription, no lighting.

Differs from the plan: the Arc's body is about 3.3 × 1.6 so that it keeps the real proportions; a paved terrace fills
the rest of its 5 × 5 footprint. The views of `tools/art/render_views.py` and the line-up next to the HQ were not made.
