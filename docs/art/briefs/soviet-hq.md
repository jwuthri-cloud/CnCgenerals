# Brief: Soviet Headquarters (command bunker)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The headquarters of the Soviet army in an original real-time strategy game set in 2041, in a timeline where the
Soviet Union never broke up. It is the first building of a Soviet base: the command post, the place where the
Ore Carrier unloads its ore, and the exit for new vehicles. The player sees it from far above (a camera at 50°
down) on a sun-baked desert map at noon.

Soviet architecture in this game is **steel and concrete bunkers**: thick sloped concrete, earth banks piled
against the walls, heavy blast doors, olive-painted steel. The faction's tell is a **low, wide outline with a
generator chimney on every building**: the Soviet side has no power grid, so each building has its own generator.
The HQ is the biggest of them: a concrete command bunker with a big exhaust stack, a heavy blast-door vehicle
exit and a reinforced unloading bay for the Ore Carrier.

## Look (grounded modern military realism, NOT a toy, NOT sci-fi)

Picture 1 is the game as it looks now: khaki desert ground, hard noon sun, low saturation. Picture 2 is the
Soviet tank and picture 3 the Soviet Ore Carrier, both already made for this game: the HQ belongs to the same
family (same olive steel, same weathering, same level of detail).

- Concrete: weathered grey-beige cast concrete (about #8A8577 to #9C9686), board-form lines, darker water stains
  running down from edges and vents, cracks and chipped corners, khaki dust heavier toward the ground.
- Steel: faded olive-drab (about #4A5038 to #565C44) on doors, hatches, the stack, railings and armour plates,
  sun-bleached on top. Rust streaks from bolts and hinges. Soft, dark edge wear, never white speckle.
- Earth banks: packed khaki earth and sandbags against the lower walls, the same tone as the desert ground.
- Roughness about 0.75–0.9 for concrete and paint. No gloss.
- No text, no numbers, no emblems, no stars, no flags, no insignia of any real or fictional army.

## Shape

- Low and wide: a squat, heavy bunker that fills its 4 × 4 square, with sloped (battered) concrete walls and a
  thick roof slab. The main mass is about 1.0–1.4 tall; the exhaust stack is the tallest point.
- **Exhaust stack**: one big generator chimney, round or square, banded with steel rings, on a generator block at
  the rear or a rear corner, with a soot-blackened top. It must read clearly from 50° above.
- **Vehicle exit** on the FRONT: a wide, heavy steel blast door (sliding or hinged) set in a deep concrete
  portal, with a short concrete apron/ramp in front of it. Wide enough for the tank (about 1.4 wide).
- **Unloading bay** on one side (left or right): a reinforced concrete bay where the Ore Carrier backs in and
  tips its load, with a steel grate or hopper in the floor, bump-stop blocks and heavy steel edge angles. The bay
  can be partly sunk into the earth bank. About 1.5 wide.
- Roof: a raised command block or cupola with armoured observation slits, an antenna mast or a small radar,
  vents, hatches, a railing at the roof edge, some steel boxes and cable runs.
- Small details: ventilation grilles, lamps in cages, ladders, pipes from the generator to the stack, a few
  concrete anti-tank blocks or sandbag piles near the corners.

## Hard rules

1. Original design. Nothing copied from any game, film, kit or brand (nothing from C&C, Red Alert, StarCraft or
   Warhammer). Not a replica of a real building. No logos, letters or markings.
2. Units: 1 Blender unit = 1 game tile. The whole model fits EXACTLY in a 4 × 4 square: the horizontal bounding
   box is 4.0 × 4.0 (or touches 4.0 on its longer side and is at most 4.0 on the other), centred on the origin.
   Height 1.5 to 2.5 including the stack.
3. Axes as glTF expects: the FRONT (the vehicle exit) faces glTF +Z. In Blender (Z up) that is the -Y axis before
   export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre of the square,
   the lowest point at height 0.
4. Triangles: 12,000 to 20,000 in total after export, counting every node below (also `Scaffold` and `Rubble`).
5. Named parts (object names in the GLB):
   - `SovietHQ` — the root empty, parent of everything.
   - `Building` — the bunker with all fixed parts.
   - `Door` — the blast door leaf (or leaves, as `Door` plus `DoorL`/`DoorR`), a separate child of `Building`,
     origin on its hinge or slide line, closed.
   - `Fan` — the generator exhaust fan or rotating stack cap, a separate child, origin on its spin axis.
   - `Radar` — the roof antenna or small radar that turns, a separate child, origin on its vertical axis.
   - `Scaffold` — a child of the root: the under-construction look (concrete formwork, steel scaffolding, a
     half-cast shell of the bunker). It replaces the building while it is being built.
   - `Rubble` — a child of the root: the destroyed look (broken slabs, bent rebar, a toppled stack, scorched
     ground). It replaces the building when it is destroyed.
   `Scaffold` and `Rubble` sit on the same footprint, at the same origin, and stay INSIDE the 4 × 4 × 2.5 box of
   the building, so they do not change the bounding box. The game hides them for now; they are exported like the
   other nodes.
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: steel panels that take the army
   colour (the game tints it): for example the blast door's frame plates, armour panels on the command block, and
   bands on the stack (about 10–15 % of the visible top area). Mid-grey base colour with the same weathering as
   the rest. No flags, no emblems on it. The other materials are named `Concrete`, `Steel`, `Dark`, `Earth`,
   `Glass` (or a subset).
7. Textures: one texture set only. Bake a 2048×2048 base-colour texture with the concrete board lines, stains,
   cracks, soft dark wear, rust and dust, with one UV layout for the whole model (Smart UV Project is fine). A
   roughness map is welcome at 1024×1024. Export images as JPEG (`export_image_format='JPEG'`, quality about 85)
   so that the GLB stays UNDER 4 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `hq.glb` in this folder (Y up, apply modifiers, include materials and packed images,
   no cameras, no lights, no animation).

## Deliverables in this folder

- `build_hq.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `hq.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, of the finished building (Scaffold and Rubble
  hidden), made by the same script.
- `preview_scaffold.png` and `preview_rubble.png` — the same view with only `Scaffold`, then only `Rubble`.
- `NOTES.md` — triangle count (total and per node), size, file size, the names of objects, parents and
  materials, the `TeamColor` share, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (all nodes, and the building alone), the object names and parents, the origins of the moving parts,
the material names and the file size, and fix what does not match this brief.
