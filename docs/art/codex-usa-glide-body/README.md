# USA glide body, made by Codex (GPT-6.3 Astra) in Blender

A superweapon projectile for the visual-only preview (`docs/art/superweapons/`). Brief: `docs/art/briefs/usa-glide-body.md`.

- Codex CLI (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort high, `-s workspace-write`, from
  an empty folder outside git. One run. The brief told Codex to write the script only and run nothing.
- The script (`codex/build_glide_body.py`) was read before it was run: `bpy`, `mathutils` and the Python
  standard library only, no subprocess, no network, it writes only in its own folder. It was then run with headless Blender
  5.3.1; its own check of the exported GLB passed.
- Result: 1,500 triangles, `glide-body.glb`, nodes GlideBody, Body, materials Paint, Dark, Scorch (flat colours, no texture). Nose along glTF +Z.
- `models.json`: `usa-glide-body-codex`, `lengthTiles` 1.2. Ledger licence `own`. Only `SuperweaponPreview` uses it.
- `codex/preview.png` is the script's render; `codex/NOTES.md` is Codex's report.
