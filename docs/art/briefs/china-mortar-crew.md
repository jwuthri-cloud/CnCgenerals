# Brief: China infantry: Mortar Crew

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

One of the three infantry soldiers of the China army in an original real-time strategy game set in a near-future
war (about 2041). Armies fight as regular national forces. The Mortar Crew is one soldier with a light mortar: cheap indirect fire against infantry.

## Start from your army's rifle soldier

This folder holds `rifle_build_soldier.py` and `rifle_preview.png`: the script and picture of the China Rifle Trooper,
already in the game. Your soldier is from the same army, so start from that script: keep the body, the uniform
pattern and colours, the face, the rig, the material set and the export, and change the kit and the weapon as
described below. Write your own `build_soldier.py` (do not edit `rifle_build_soldier.py`).

The China army has three infantry soldiers: the Rifle Trooper, the Rocket Trooper (a rocket tube with a square sight on the shoulder) and the Mortar Crew (yours). They must be told apart from each other at
40 pixels by the WEAPON silhouette first, then by the headgear and kit.

## Your soldier: China Mortar Crew

- Silhouette: the same slim body and round low helmet as the Rifle Trooper. The weapon is a short light mortar:
  a tube (about 0.65 tiles) with a ROUND base plate (about 0.22 tiles across) at its bottom end and a carry
  strap, carried on the right shoulder (base plate behind, tube pointing forward and up). A small bag with three
  mortar bombs on the left hip. No rifle in the hands.
- Colour: the Rifle Trooper's grey-green two-tone digital uniform; mortar tube dark green-grey (about #4A5246),
  base plate dark (#2E2F2C), bombs olive with a sand band.
- Army colour (`TeamColor`): the same areas as on the Rifle Trooper.
- Size: 1.30 tiles from boot soles to the top of the headgear, the same as every soldier of every army.

## Look: grounded modern military realism

Not a toy, not a cartoon, not sci-fi. A real, used, present-day soldier, but the exact design is your own.
The attached picture is the game as it looks now: khaki desert ground, hard noon sun, low saturation. The soldier
must sit in that world without looking bright or plastic. All colours muted, matte (roughness 0.7–0.9).
Dust on the boots and lower legs, worn knees and elbows, faded fabric on the shoulders. No rust, no blood.
The face is simple and neutral (no identifiable person): skin a muted medium tone, eyes may be hidden by gear.

## The four armies' soldiers must be easy to tell apart

The player sees each soldier from a camera about 50° down, only 30 to 60 pixels tall on screen, often with the
army colour on. So the four basic soldiers must differ FIRST by silhouette (headgear shape, body bulk, weapon
shape), THEN by uniform colour. You build one of them; here are all four, so you know what yours must NOT look like:

| Army | Silhouette | Colour |
|---|---|---|
| USA | lean, athletic; high-cut helmet with goggles on top; slim plate carrier; short compact carbine | sand / coyote |
| China | the slimmest kit, smallest pack; round low helmet; short BULLPUP rifle (magazine behind the grip) | grey-green two-tone digital |
| Soviet | the most ARMOURED (same height, close in width): big rounded helmet with a face visor, thick armour vest with shoulder and groin plates, big pack; LONG rifle | olive drab |
| Iraq | the leanest, no armour plates, no backpack; a DARK BERET (dark top of the head); a large scarf draped wide over both shoulders; light chest rig; light rifle | warm mid brown with sand and dark-brown blotches (darker and warmer than the USA tan) |

Exaggerate your army's key features a little (about 10–20 % bigger than real) so they still read at 40 pixels:
the headgear, the bulk and the weapon length are what the player sees.

All soldiers of all armies are now the SAME HEIGHT (1.30 tiles) and close in bulk: the body without the weapon is at most 0.50 tiles wide. The Soviet soldier still reads as the most armoured, but no longer bigger.

## Hard rules

1. Original design. Nothing copied from Command & Conquer (any game of the series or its mods), Red Alert,
   StarCraft, Warhammer or any other game, film, kit or brand. No text, no numbers, no insignia, no flags, no
   emblems, no patches with symbols, no slogans.
2. Units: 1 Blender unit = 1 game tile. The soldier stands upright in the first frame of `idle`. Height from the
   sole of the boots to the top of the headgear: given in "Size" above. Feet on the ground (lowest point at
   height 0), root origin on the ground between the feet.
3. Axes as glTF expects: the soldier FACES glTF +Z (chest and weapon point to +Z). In Blender (Z up) that
   is the -Y axis, with the default "+Y up" export option.
4. Triangles: 3,000 to 6,000 in total after export (body, gear and weapon together).
5. Skeleton and animation. The game plays three looping clips on one Animation component:
   - Hierarchy: a root empty `Soldier`; under it one armature `Rig` (a simple humanoid: hips, spine, chest,
     neck, head, upper/lower arm and hand on each side, upper/lower leg and foot on each side; 16–22 bones).
     The body may be one skinned mesh (each part weighted fully to one bone is fine) or separate rigid parts
     parented to bones. The weapon follows the hands (parent it to the right-hand bone or weight it to it).
   - Exactly three actions, all on `Rig`, named exactly `idle`, `walk` and `fire`. Each loops seamlessly (its
     last frame equals its first frame). 24 fps.
     - `idle`: 48 frames (2.0 s). Standing, mortar carried on the right shoulder, slow breathing. Its FIRST
       frame is the pose the game measures.
     - `walk`: 24 frames (1.0 s). One full stride cycle IN PLACE (no root motion), mortar on the shoulder.
     - `fire`: 12 frames (0.5 s). A KNEELING loop: the soldier kneels on the right knee, the base plate on the
       ground just in front (+Z side), the tube about 60° up pointing forward. The left hand lifts a bomb and drops
       it into the muzzle, the tube and shoulders jolt, the hand comes back. First and last frame are the same
       kneeling pose. (The mortar may be parented to a bone that keeps it planted during `fire`.)
   - No other actions, no shape keys, no constraints left in the export (bake them if you use any). The clips
     animate bones only, never the root `Soldier` object.
6. Materials: at most 5, named `Uniform`, `Gear`, `Skin`, `Dark` (weapon, boots, goggles, gloves), and
   exactly `TeamColor`. `TeamColor` gets a light grey base colour (#9A9A9A) with the same wear as the rest: the
   game replaces it with the player's army colour. Put it on the area named in "Army colour" above. It must
   read from above at 40 pixels: about 12–18 % of the visible area seen from 50° above, no more.
7. Textures: bake ONE 1024×1024 base colour texture for the whole model with one UV layout (Smart UV Project is
   fine) that shows the uniform pattern, seams, pockets, wear and dust. A roughness map is optional. Export colour
   images as JPEG (`export_image_format='JPEG'`). The whole GLB must stay under 2 MB. If baking fails, fall back to
   flat PBR colours (or vertex colours) and say so.
8. Export one binary glTF: `soldier.glb` in this folder. Y up, apply modifiers (not the armature), skins on,
   `export_animation_mode='ACTIONS'`, sampled animation, all three actions, no cameras, no lights.

## Deliverables in this folder

- `build_soldier.py`: the full, rerunnable Blender script (builds the scene from empty and exports).
- `soldier.glb`: the model.
- `preview.png`: one render made by the same script, 50° above, front three-quarter, under a hard warm sun on a
  sandy ground, idle pose; next to it the same soldier at a small size (about 60 pixels tall) so you see what the
  player sees.
- `NOTES.md`: triangle count, size, file size, object, bone and material names, the three clips with their
  frame counts, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box in the first frame of `idle`, the object names with their parents, the material names and the
animation names with their frame ranges, and fix what does not match this brief. Look at your preview at the
small size: if the soldier does not read as YOUR army at a glance (see the table), or reads as a toy (too clean,
too saturated, too round), fix it.
