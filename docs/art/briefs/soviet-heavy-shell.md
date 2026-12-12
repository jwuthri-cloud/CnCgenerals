You write ONE Blender 5.3.1 Python script that builds ONE small original 3D game model and exports it. **Do not run
Blender or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_heavy_shell.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network,
and it writes only in its own folder (the folder of the script: `os.path.dirname(os.path.abspath(__file__))`).

## Context

An original real-time strategy game set in a present-day desert war. The camera looks down at about 50° from far
above; this projectile is seen for a fraction of a second in flight, a few dozen pixels long, with a smoke trail. It
must read by its silhouette and two or three flat colours. Grounded modern military: not a toy, not sci-fi.

## What it is

The heavy shell of the Soviet army's siege cannon: a very large artillery projectile. A **long ogive nose** ending in
a small fuze cap, a **cylindrical body** (the whole shell about 4.5 times as long as wide), a **raised copper driving
band** near the rear and a slightly tapered **boat tail** with a flat base. Colours: a dark olive-grey body (`Paint`,
about #4E5245), a dark steel fuze and base (`Dark`), and a dull copper band (`Copper`, about #8A5A3C).

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real weapon. No text, numbers,
   insignia, flags or emblems.
2. Units: 1 Blender unit = 1 game tile. Length along its flight axis: 0.6 (the game scales it anyway).
3. Axes as glTF expects: the NOSE points along glTF +Z (in Blender that is the -Y axis, with the default "+Y up"
   export). Origin at the centre of the body's length on its axis.
4. Triangles: 600 to 2,000 after export. Smooth shading where round.
5. One root empty named `HeavyShell` as the parent of everything; the body parts may be one object `Body`.
6. Materials: at most 3, flat PBR colours, no textures, matte to satin (roughness 0.5-0.8): named `Paint`,
   `Dark`, `Copper`.
7. Export one binary glTF `heavy-shell.glb` in this folder: Y up, apply modifiers, materials included, no cameras, lights or
   animation.

## Deliverables

- `build_heavy_shell.py` (builds the scene from empty, exports the GLB, then renders `preview.png`: the model from the side and
  from 50° above, 1024 × 512, on a sandy background under a warm sun, using Eevee or Workbench).
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names.
