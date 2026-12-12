# Brief: Salvo Track (Soviet)

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_salvo_track.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

The Salvo Track of the Soviet army in an original real-time strategy game set in a present-day desert war: rocket artillery: it fires salvos of heavy rockets; the longest range, splash, a minimum range; it needs others to spot. The player sees
it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as **a tracked heavy rocket launcher with a big rectangular pack of many rocket tubes**.

It belongs to the same army as the Soviet Breakthrough Tank (faded dark olive, reactive armour blocks, rust streaks), and stands next to that tank in the game, so it must match it in style.

## Shape

- A long, heavy tracked chassis: an armoured cab at the front (flat windscreen hatches with armoured shutters), seven road wheels a side, a drive sprocket at the front, tracks with visible links, side skirts over the top of the running gear.
- Over the rear two thirds: a **launcher** (the `Turret` node) on a turntable: a big rectangular pack of **many round rocket tubes** (about 4 rows of 6), raised about 20 degrees toward the front; dark open tube mouths at the front end, a reinforcing frame around the pack.
- Hydraulic rams under the pack, rear stabiliser spades (raised), reactive armour blocks on the cab front, fuel drums, an unditching log, an antenna.

## Look (grounded modern military realism, NOT a toy, NOT a cartoon, NOT sci-fi)

- Paint: faded dark olive-drab / steel-green (about #4A5038 to #565C44), sun-bleached to a greyer tone on top, matte (roughness 0.7-0.85). Rust streaks from bolts and hinges, khaki dust heavier toward the bottom, soft dark edge wear (never a white speckle). Metal parts dark gunmetal, tracks dark grey caked with khaki dust.
- Glass dark and dull. Small metal parts dark worn steel, not chrome.
- If you can, bake one simple texture (one UV layout, Smart UV Project, 1024 × 1024 base colour, JPEG) with a dust
  gradient toward the bottom and soft dark edge wear. Wrap the bake so that any failure falls back to flat colours and
  the export still happens. No text, numbers, emblems, flags, stars or insignia of any real or fictional army.

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real vehicle.
2. Units: 1 Blender unit = 1 game tile. Overall length 2.7 (including any barrel or launcher overhang, pointing
   forward), width about 1.1, overall height about 0.95 and never above 1.05. (A soldier is 0.7 tall.)
3. Axes as glTF expects: the FRONT points along glTF +Z (Blender -Y, with the default "+Y up" export).
   Root pivot at the ground centre of the footprint; the bottom of the tracks at height 0.
4. Triangles: 8,000 to 18,000 after export.
5. Named parts (object names in the GLB): `SovietSalvoTrack` (root empty, parent of everything); `Hull` (chassis and cab, everything fixed); `Tracks` (tracks and road wheels, one object); `Turret` (turntable and rocket pack, origin on its vertical turning axis at the turntable top). Every part not
   said to be a child of another is a child of the root.
6. Materials: at most 6: `Paint`, `Dark`, `Metal`, `Canvas`, `Glass` and one named exactly `TeamColor` (a mid-grey base colour, the game tints it) on a
   few large visible panels: the cab roof and the sides of the rocket pack, about 12-18 % of the visible top area.
7. Export one binary glTF `salvo-track.glb` in this folder: Y up, apply modifiers, materials and packed images included
   (`export_image_format='JPEG'`, `export_keep_originals=False`), no cameras, lights or animation; under 3 MB.

## Deliverables in this folder

- `build_salvo_track.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's JSON chunk with the
  standard library (node names, material names, triangle count, bounding box) and raises if it does not match this
  brief (use a tolerance of 0.01 tiles for sizes), then renders `preview.png` (1024 × 512: front three-quarter from
  50° above, and the side) with Eevee on a sandy ground under a warm sun.
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names and pivots.
