# USA main battle tank, made by Codex

The second model made by OpenAI Codex (GPT-6.2 Astra) driving Blender 5.3.1 headless, after the harvester pilot
(branch `art/codex-usa-harvester`). The prompt is `docs/art/briefs/usa-tank.md`.

## Run

- One Codex run, `codex exec` of the Codex CLI 0.176 that ships with the ChatGPT app (the npm CLI 0.161 does not
  know `gpt-6.2-astra`), reasoning effort xhigh, sandbox `workspace-write` in an empty folder
  (`results/codex/usa-tank/run1/`, not in git). One reference picture: an in-game close-up of the current look.

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-ground.png - < docs/art/briefs/usa-tank.md
  ```

- 15 minutes (899 s). Codex built, baked, exported, re-imported and checked the model, and wrote its notes. Then the
  run stopped on the ChatGPT usage limit ("try again at 5:46 PM"), so the log has no token count and a second
  run was not possible on the same day. The delivered files are complete: the script's own check pass ran last.
- The script (`codex/build_tank.py`) imports only `bpy`, `numpy` and the standard library. Its one `subprocess`
  call starts Blender again on the same script to check the export. No network, no absolute paths.

## Result

| Check (the game's reader, `tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 19,804 (brief: 10–20k) |
| Size, tiles (x, y, z) | 1.165 × 1.055 × 3.000 (antennas give the height; the turret roof is at 0.73) |
| Front | glTF +Z, gun forward |
| Nodes | `Tank` > `Hull`, `Tracks`, `Turret` > `Gun`, `MachineGun` |
| Turret pivot | glTF (0, 0.438, −0.105): on the turret ring, behind the middle |
| Materials | `Paint`, `Olive`, `Dark`, `Metal`, `Glass`, `TeamColor` (#9A9A9A) on one shared UV atlas |
| Textures | 2048² base colour (JPEG), 1024² roughness/metal (JPEG), 1024² normal map (PNG) |
| File | 2.8 MB (the harvester was 8.6 MB) |

In Unity (`lengthTiles` 2.3): 2.300 × 0.808 × 0.894 tiles, turret pivot (−0.348, 0.336, 0.000) tiles from the
middle with the front along +x. The `TeamColor` material takes the army colour (stowage-box lids on the bustle and
strips on the fenders).

## Pictures

- `views/`: front three-quarter, side, top, 50° (Blender, `tools/art/render_views.py`).
- `side-by-side/`: the new tank (right) and the current Abrams (`abrams-gsr19891`, left), both 2.3 tiles long.
- `in-game/`: the same frame of the watched match (seed 4, 0:58) with each tank, from a temporary camera hook in
  the play test (not committed): `closeup-*.jpg` at the closest zoom, `wide-*.jpg` at radius 34,
  `closeup-crop-*.png` cut around the tank.
- `codex/`: Codex's script, notes and its own preview.

## Verdict

At least as good as the Abrams in the game, so `vehicle_tank` now uses it. It reads as a modern Western tank:
long gun, flat faceted turret, skirts, seven road wheels, roof machine gun, smoke launchers and periscopes. The
tan and olive palette matches the desert look, and the army colour shows on the lids at a glance. The Abrams
has blotchy camouflage and turns grey and dark in the game light.

Weak points:
- It is a little too clean and bright. The edge wear is light, and the dust at the bottom is faint at game
  distance.
- The grey `TeamColor` strips on the fenders look like plain bars up close.

A second run with "more dust and grime, darker lower hull" would fix the first point. It needs the usage limit to
reset.
