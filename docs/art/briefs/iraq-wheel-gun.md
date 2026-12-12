# Brief: Wheel Gun (Iraq)

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_wheel_gun.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

The Wheel Gun of the Iraqi army in an original real-time strategy game set in a present-day desert war: an eight-wheeled assault gun: a big gun, fast, light armour. The player sees
it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as **a long eight-wheeled armoured vehicle with a tank-sized turret and a long gun**.

It belongs to the same army as the Iraq Cavalry Tank and Air Defence Truck (one sand colour, bolted-on kit, canvas stowage), and stands next to that tank in the game, so it must match it in style.

## Shape

- A long 8x8 armoured hull: a sloped faceted nose, flat sides with bolted-on add-on panels, four evenly spaced axles of large tyres in wheel arches, the driver's hatch at the front left.
- A **tank-like turret** (the `Turret` node) a little behind the middle: angular, with a bustle and a stowage basket at the back; a **long gun** (the `Gun` node, a child of `Turret`) with a fume extractor about a third along and a plain muzzle, reaching well past the nose; a commander's sight and a roof machine gun.
- Smoke dischargers, jerry cans in a rack on the rear, canvas bags in the bustle basket, a tow cable, headlight guards, an antenna.

## Look (grounded modern military realism, NOT a toy, NOT a cartoon, NOT sci-fi)

- Paint: desert sand (about #B8A27A to #C4AE86), matte (roughness 0.75-0.85), slightly paler on top. One colour, no camouflage pattern. Tyres and running gear dark grey (#2B2C2A), dusty. Canvas olive and khaki. Soft dark edge wear, dust toward the bottom. Iraq is a regular national army: a well-kept, professional vehicle, not an improvised one. Absolutely no flags, emblems, slogans or writing of any kind, in any script.
- Glass dark and dull. Small metal parts dark worn steel, not chrome.
- If you can, bake one simple texture (one UV layout, Smart UV Project, 1024 × 1024 base colour, JPEG) with a dust
  gradient toward the bottom and soft dark edge wear. Wrap the bake so that any failure falls back to flat colours and
  the export still happens. No text, numbers, emblems, flags, stars or insignia of any real or fictional army.

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real vehicle.
2. Units: 1 Blender unit = 1 game tile. Overall length 2.3 (including any barrel or launcher overhang, pointing
   forward), width about 0.9, overall height about 0.7 and never above 0.8. (A soldier is 0.7 tall.)
3. Axes as glTF expects: the FRONT points along glTF +Z (Blender -Y, with the default "+Y up" export).
   Root pivot at the ground centre of the footprint; the bottom of the tyres at height 0.
4. Triangles: 8,000 to 18,000 after export.
5. Named parts (object names in the GLB): `IraqWheelGun` (root empty, parent of everything); `Hull` (hull and everything fixed); `Wheels` (all tyres, one object); `Turret` (turret, origin on its vertical turning axis at the turret ring); `Gun` (the gun, a child of Turret, origin at the trunnion). Every part not
   said to be a child of another is a child of the root.
6. Materials: at most 6: `Paint`, `Dark`, `Metal`, `Canvas`, `Glass` and one named exactly `TeamColor` (a mid-grey base colour, the game tints it) on a
   few large visible panels: the turret roof and sides and the upper hull side panels, about 12-18 % of the visible top area.
7. Export one binary glTF `wheel-gun.glb` in this folder: Y up, apply modifiers, materials and packed images included
   (`export_image_format='JPEG'`, `export_keep_originals=False`), no cameras, lights or animation; under 3 MB.

## Deliverables in this folder

- `build_wheel_gun.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's JSON chunk with the
  standard library (node names, material names, triangle count, bounding box) and raises if it does not match this
  brief (use a tolerance of 0.01 tiles for sizes), then renders `preview.png` (1024 × 512: front three-quarter from
  50° above, and the side) with Eevee on a sandy ground under a warm sun.
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names and pivots.
