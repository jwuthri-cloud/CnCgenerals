# Brief: Drone Launcher (China)

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_drone_launcher.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

The Drone Launcher of the China army in an original real-time strategy game set in a present-day desert war: a truck that launches strike drones (small winged loitering munitions) from canisters; long-range splash fire; it needs others to spot. The player sees
it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as **an eight-wheeled military truck carrying a raised box of drone launch canisters**.

It belongs to the same army as the China Line Tank (pale sand-grey with a dark olive and brown angular camouflage), and stands next to that tank in the game, so it must match it in style.

## Shape

- An 8x8 heavy military truck: a wide flat-fronted armoured cab ahead of the front axles, four axles of large tyres (two front pairs and two rear pairs), mudguards, side steps, toolboxes between the axles.
- On the bed: a **launcher** on a turntable (the `Turret` node): a large rectangular box of **six launch canisters** (2 rows of 3), each a wide flat rectangular tube (wider than tall, because the drones inside have folded wings), raised about 30 degrees toward the front; the canister mouths at the raised (front) end, with dark caps.
- A small sensor mast with a datalink dish behind the cab, a generator box, stabiliser legs folded at the bed corners, a rolled tarp.

## Look (grounded modern military realism, NOT a toy, NOT a cartoon, NOT sci-fi)

- Paint: pale sand-grey base (about #A8A08C), matte (roughness 0.75-0.85), with a disruptive pattern of large angular blotches in dark olive (#4E5138) and dark brown (#5A4632) over about 35-45 % of the body, soft edges. Running gear and rubber dark charcoal (#2A2B2A). Soft dark edge wear, never a white speckle; dust toward the bottom.
- Glass dark and dull. Small metal parts dark worn steel, not chrome.
- If you can, bake one simple texture (one UV layout, Smart UV Project, 1024 × 1024 base colour, JPEG) with a dust
  gradient toward the bottom and soft dark edge wear. Wrap the bake so that any failure falls back to flat colours and
  the export still happens. No text, numbers, emblems, flags, stars or insignia of any real or fictional army.

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real vehicle.
2. Units: 1 Blender unit = 1 game tile. Overall length 2.2 (including any barrel or launcher overhang, pointing
   forward), width about 0.9, overall height about 0.95 and never above 1.05. (A soldier is 0.7 tall.)
3. Axes as glTF expects: the FRONT points along glTF +Z (Blender -Y, with the default "+Y up" export).
   Root pivot at the ground centre of the footprint; the bottom of the tyres at height 0.
4. Triangles: 6,000 to 14,000 after export.
5. Named parts (object names in the GLB): `ChinaDroneLauncher` (root empty, parent of everything); `Hull` (cab, bed, everything fixed); `Wheels` (all tyres, one object); `Turret` (turntable and canister box, origin on its vertical turning axis at the turntable top). Every part not
   said to be a child of another is a child of the root.
6. Materials: at most 6: `Paint`, `Dark`, `Metal`, `Canvas`, `Glass` and one named exactly `TeamColor` (a mid-grey base colour, the game tints it) on a
   few large visible panels: the cab roof and doors and the canister box sides, about 12-18 % of the visible top area.
7. Export one binary glTF `drone-launcher.glb` in this folder: Y up, apply modifiers, materials and packed images included
   (`export_image_format='JPEG'`, `export_keep_originals=False`), no cameras, lights or animation; under 3 MB.

## Deliverables in this folder

- `build_drone_launcher.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's JSON chunk with the
  standard library (node names, material names, triangle count, bounding box) and raises if it does not match this
  brief (use a tolerance of 0.01 tiles for sizes), then renders `preview.png` (1024 × 512: front three-quarter from
  50° above, and the side) with Eevee on a sandy ground under a warm sun.
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names and pivots.
