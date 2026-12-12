# Brief: Soviet Motor Rifleman, revision 2: same size as the other armies

This folder holds `build_soldier.py`, the Blender 5.3.1 script you wrote for the Soviet Motor Rifleman of an original
real-time strategy game, and its `NOTES.md`. Run it with
`/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py`.
Work only in this folder. No network, no downloads. The script uses only `bpy`, `bmesh`, `mathutils` and the
Python standard library.

The attached `lineup.png` shows the four armies' basic soldiers at the game camera (50° down), all scaled to the same
height: USA, China, Soviet (yours, third), Iraq. Top row: army colour off; bottom row: red army colour.

The developer's review: the Soviet soldier looks much BIGGER than the others. All soldiers of all armies must now be
the SAME SIZE. Change your script so that:

1. Height: 1.30 tiles from boot soles to the top of the helmet in the first frame of `idle` (was 1.36).
2. Width: the body without the rifle at most 0.50 tiles wide (was about 0.60). Make the shoulder armour plates much
   smaller and closer to the arms (they now stick far out), slim the armour vest a little, and make the backpack
   smaller (it should not show beyond the shoulders from the front).
3. It must still read as the most ARMOURED soldier (helmet with visor, armour vest, shoulder plates, long rifle),
   just not the biggest. The shoulder plates and the helmet band stay `TeamColor` and must still be visible from
   above: about 12–18 % of the visible area.
4. Keep everything else: the rig, the three clips (`idle` 48, `walk` 24, `fire` 12 frames at 24 fps, seamless
   loops), the material names, the 1024 JPEG atlas, 3,000–6,000 triangles, GLB under 2 MB, front glTF +Z.

Re-export `soldier.glb`, re-render `preview.png`, update `NOTES.md` (add a "Revision 2" section), and check the result
in a fresh Blender import (triangles, bounding box in the first frame of `idle`, names, clips) before you finish.
