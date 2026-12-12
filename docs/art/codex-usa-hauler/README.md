# USA Cargo Hauler, made by Codex

The USA harvester in the grounded military style of the USA tank (`docs/art/codex-usa-tank`), made by OpenAI
Codex (GPT-6.2 Astra) driving Blender 5.3.1 headless. It replaces the orange pilot harvester
(`art/codex-usa-harvester`, not merged), which did not match the style. The prompt is
`docs/art/briefs/usa-cargo-hauler.md`.

## Run

- One Codex run, `codex exec` of the Codex CLI 0.176 that ships with the ChatGPT app, reasoning effort xhigh,
  sandbox `workspace-write` in an empty folder (`results/codex/usa-hauler/run1/`, not in git). Two reference
  pictures: an in-game close-up of the current look and the USA tank's front three-quarter view.

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-ground.png -i ref-tank.png - < docs/art/briefs/usa-cargo-hauler.md
  ```

- 18 minutes (1,064 s), 2.92 M input tokens (2.88 M cached), 40.6 k output tokens.
- The script (`codex/build_hauler.py`) imports only `bpy`, `bmesh`, `mathutils`, `numpy` and the standard
  library. Its one `subprocess` call starts Blender again on the same script to check the export. It writes only
  in its own folder. No network, no absolute paths.

## Result

| Check (the game's reader, `tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 15,805 (brief: about 15,000) |
| Size, tiles (x, y, z) | 1.302 × 1.226 × 3.000 (mirrors give the width, 1.20 over the tyres; the whip antenna gives the height) |
| Front | glTF +Z |
| Nodes | `Harvester` > `Body`, `Wheels`, `Bin` > `Load`, `Scoop` (the loader crane) |
| Bin hinge | glTF (0, 0.524, −1.321): at the back, the bin tips backward |
| Materials | `Paint`, `Olive`, `Dark`, `Metal`, `Ore`, `TeamColor` on one shared UV atlas |
| Textures | 2048² base colour, 1024² roughness/metal, 2048² normal map, all JPEG |
| File | 2.2 MB (the orange pilot was 8.6 MB) |

In Unity (`lengthTiles` 2.2, as the pilot): 2.200 × 0.899 × 0.955 tiles. `TeamColor` takes the army colour on
the cab roof hatch and three inserts on the container rim (8.6 % of the top area).

## Design

An armoured 8×8 truck: flat-fronted armoured cab, four axles, a folded knuckle-boom loader crane with a grab
behind the cab, an olive open-top ore container that tips backward, a heap of muted grey-green ore. Tan and
olive like the tank, plain paint (no camouflage), no orange, no hazard stripes, no text. It reads apart from the
other harvesters: eight wheels and a crane (the China Ore Loader has six wheels and a front scoop), wheels
(the Soviet Ore Carrier is tracked with a blade), a heavy armoured cab (the Iraq Ore Runner is light).

## Pictures

- `views/`: front three-quarter, side, top, 50° (Blender, `tools/art/render_views.py`), 2.2 tiles long.
- `side-by-side/`: the orange pilot (left in the front view, behind) and the new hauler, both 2.2 tiles long.
- `in-game/closeup.jpg`: the round's close-up (seed 4, 1:09): four haulers and the tank by the HQ, army colour on the cab roofs.
- `codex/`: Codex's script, notes, final message and its own preview.

## Weak points

- The ore is a little bright and blue next to the tan; it shows the load well from far above.
- Crane joints, tailgate and pistons are one mesh each: only the bin tip and the crane slew can be animated.
