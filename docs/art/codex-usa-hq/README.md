# USA Headquarters, made by Codex

The style pilot for the USA buildings: an expeditionary command base with prefab modules, gravel-filled barrier
walls, a radar dome and antenna masts. It is one of four Headquarters that set the look for the 36 buildings
that will replace every building model. OpenAI Codex (GPT-6.2 Astra) made it with Blender 5.3.1 running headless.
The prompt is `docs/art/briefs/usa-hq.md`.

**It is not drawn in the game yet.** It is in the ledger and in `models.json`, but no structure in `units.json`
uses it. The hookup in Unity comes after the pilot is approved.

## Run

- One Codex run, `codex exec` of the Codex CLI 0.176 that ships with the ChatGPT app, reasoning effort xhigh.
  The sandbox was `workspace-write` in an empty folder (`results/codex/usa-hq/run1/`, not in git). Codex got two
  reference pictures: an in-game close-up of the current look and the USA tank's front three-quarter view. The
  Cargo Hauler run went at the same time.

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-ground.png -i ref-tank.png - < docs/art/briefs/usa-hq.md
  ```

- 17 minutes (1,015 s). 3.09 M input tokens (3.05 M of them cached) and 37.1 k output tokens.
- The script (`codex/build_hq.py`) imports only `bpy`, `bmesh`, `mathutils`, `numpy` and the standard library.
  It has one `subprocess` call, which starts Blender again on the same script to check the export (`--audit`).
  It rewrites its own GLB to remove duplicate texture entries. It writes only in its own folder. It uses no
  network and no absolute paths.

## Result

| Check (the game's reader, `tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 19,678 in total: 15,338 for the finished building, 2,186 for `Scaffold`, 2,154 for `Rubble` |
| Size, tiles (x, y, z) | 4.000 × 2.922 × 4.000. The masts give the height; the dome is at about 2.1 |
| Front | glTF +Z: the vehicle exit (a roll-up door in the vehicle bay) |
| Nodes | `HQ` > `Base`, `Radar`, `Dish`, `Door`, `Conveyor`, `Masts`, `Scaffold`, `Rubble` |
| Pivots (glTF) | Radar (−0.496, 1.741, −0.864) on its bearing; Dish (1.426, 0.986, −0.436); Door top roller (−0.640, 0.745, 1.279); Conveyor drive pulley (1.079, 0.182, 1.042) |
| Materials | `Paint`, `Olive`, `Dark`, `Metal`, `Glass`, `TeamColor`, on one shared UV atlas |
| Textures | 2048² base colour (JPEG), 1024² roughness/metal (JPEG), 1024² normal map (PNG) |
| File | 3.9 MB |

`TeamColor` covers 8.7 % of the top area: the roof panels, the command window shade and the covered link.
`models.json` sets `lengthTiles` to 4.0 and `yawDegrees` to 0, so the footprint fills its 4 × 4 square and
the front faces the same way as the tanks.

`Scaffold` (1.52 high) and `Rubble` (0.57 high) sit on the same footprint as the building. The GLB has no
visibility flags, so a viewer that draws every node draws them on top of the building. The game must hide them
by name when the model is hooked up.

## Design

- Prefab modules, some two high, with ribbed walls, AC units, roof railings and small windows.
- A white geodesic radar dome on the back-left module.
- Two guyed masts: a lattice mast with dishes and a tubular mast with a Yagi antenna. There is also a
  satellite dish on the right module.
- Camouflage netting over the vehicle bay.
- Gravel-filled barrier walls along the left and back edges.
- At the front right, a drop-off hopper with a conveyor that runs up into a module.
- Tan and coyote paint with olive accents, dusty, no text or emblems.

## Pictures

- `views/`: front three-quarter, side, top and 50° views of the finished building, rendered with
  `HIDE=Scaffold,Rubble` and `tools/art/render_views.py`.
- `side-by-side/`: the HQ (4 tiles) next to the USA tank (2.3 tiles), for scale.
- `codex/preview.png` (finished) and `codex/preview-states.png` (Scaffold on the left, Rubble on the right): Codex's
  own renders.
- `codex/`: Codex's script, notes and final message.

## Weak points

- The radar dome is clean white, the brightest thing in the picture. A dustier off-white would sit better in
  the game light.
- The roof `TeamColor` panels are large, flat, light grey rectangles. They will read well once tinted, but
  they make the untinted renders look washed out.
