# Brief: Fighting Track (Soviet)

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_fighting_track.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

The Fighting Track of the Soviet army in an original real-time strategy game set in a present-day desert war: a tracked infantry carrier with a turret autocannon; it will carry six soldiers later. The player sees
it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as **a tracked armoured troop carrier with a small autocannon turret and rear doors**.

It belongs to the same army as the Soviet Breakthrough Tank (faded dark olive, reactive armour blocks, rust streaks), and stands next to that tank in the game, so it must match it in style.

## Shape

- A long, boxy tracked hull, taller at the back (troop compartment): a steep sloped glacis, six road wheels a side, a drive sprocket at the front, tracks with visible links, side skirts with reactive armour blocks.
- A **small turret** (the `Turret` node) a little forward of the middle: a low cone-shaped or faceted turret with a **long, thin autocannon** (the `Gun` node, a child of `Turret`) and a coaxial machine gun, a sight box, smoke dischargers.
- Two rear doors and roof hatches over the troop compartment (with periscopes), firing ports on the sides, stowage boxes, an unditching log, an antenna.

## Look (grounded modern military realism, NOT a toy, NOT a cartoon, NOT sci-fi)

- Paint: faded dark olive-drab / steel-green (about #4A5038 to #565C44), sun-bleached to a greyer tone on top, matte (roughness 0.7-0.85). Rust streaks from bolts and hinges, khaki dust heavier toward the bottom, soft dark edge wear (never a white speckle). Metal parts dark gunmetal, tracks dark grey caked with khaki dust.
- Glass dark and dull. Small metal parts dark worn steel, not chrome.
- If you can, bake one simple texture (one UV layout, Smart UV Project, 1024 × 1024 base colour, JPEG) with a dust
  gradient toward the bottom and soft dark edge wear. Wrap the bake so that any failure falls back to flat colours and
  the export still happens. No text, numbers, emblems, flags, stars or insignia of any real or fictional army.

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real vehicle.
2. Units: 1 Blender unit = 1 game tile. Overall length 2.4 (including any barrel or launcher overhang, pointing
   forward), width about 1.05, overall height about 0.8 and never above 0.9. (A soldier is 0.7 tall.)
3. Axes as glTF expects: the FRONT points along glTF +Z (Blender -Y, with the default "+Y up" export).
   Root pivot at the ground centre of the footprint; the bottom of the tracks at height 0.
4. Triangles: 8,000 to 18,000 after export.
5. Named parts (object names in the GLB): `SovietFightingTrack` (root empty, parent of everything); `Hull` (hull and everything fixed); `Tracks` (tracks and road wheels, one object); `Turret` (turret, origin on its vertical turning axis at the turret ring); `Gun` (the cannon, a child of Turret, origin at the trunnion). Every part not
   said to be a child of another is a child of the root.
6. Materials: at most 6: `Paint`, `Dark`, `Metal`, `Canvas`, `Glass` and one named exactly `TeamColor` (a mid-grey base colour, the game tints it) on a
   few large visible panels: the turret, the roof hatches and the upper hull side panels, about 12-18 % of the visible top area.
7. Export one binary glTF `fighting-track.glb` in this folder: Y up, apply modifiers, materials and packed images included
   (`export_image_format='JPEG'`, `export_keep_originals=False`), no cameras, lights or animation; under 3 MB.

## Deliverables in this folder

- `build_fighting_track.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's JSON chunk with the
  standard library (node names, material names, triangle count, bounding box) and raises if it does not match this
  brief (use a tolerance of 0.01 tiles for sizes), then renders `preview.png` (1024 × 512: front three-quarter from
  50° above, and the side) with Eevee on a sandy ground under a warm sun.
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names and pivots.
