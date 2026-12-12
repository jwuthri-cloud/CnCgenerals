# Soviet heavy shell, made by Codex (GPT-6.3 Astra) in Blender

A superweapon projectile for the visual-only preview (`docs/art/superweapons/`). Brief: `docs/art/briefs/soviet-heavy-shell.md`.

- Codex CLI (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort high, `-s workspace-write`, from
  an empty folder outside git. One run. The brief told Codex to write the script only and run nothing.
- The script (`codex/build_heavy_shell.py`) was read before it was run: `bpy`, `mathutils` and the Python
  standard library only, no subprocess, no network, it writes only in its own folder. It was then run with headless Blender
  5.3.1; its own check of the exported GLB passed.
- Result: 1,856 triangles, `heavy-shell.glb`, nodes HeavyShell, Body, materials Paint, Dark, Copper (flat colours, no texture). Nose along glTF +Z.
- `models.json`: `soviet-heavy-shell-codex`, `lengthTiles` 0.6. Ledger licence `own`. Only `SuperweaponPreview` uses it.
- `codex/preview.png` is the script's render; `codex/NOTES.md` is Codex's report.
