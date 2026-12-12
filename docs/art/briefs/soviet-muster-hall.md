# Brief: Soviet Muster Hall

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The infantry building of the Soviet army in an original real-time strategy game set in 2041, in a timeline where the
Soviet Union never broke up. New infantry squads are trained here and walk out of its front door. It is a
production building: lower and smaller than the Soviet Headquarters (picture 2), but clearly the same army.

Soviet architecture in this game is **steel and concrete bunkers**: heavy concrete, thick slab roofs, sloped
(battered) walls, earth berms and sandbags piled against the walls, heavy blast doors, olive-painted steel. The
faction's tell is a **low, wide outline with a generator chimney on every building**: the Soviet side has no power
grid, so each building has its own small generator block with its own banded steel chimney and a soot-blackened
top. The player sees the base from far above (a camera at 50 degrees down) on a sun-baked desert map at noon.

## Look (grounded modern military realism, NOT a toy, NOT sci-fi)

Picture 1 is the game as it looks now: khaki desert ground, hard noon sun, low saturation. Picture 2 is the
Soviet Headquarters and picture 3 the Soviet tank, both already made and approved for this game: this building
belongs to the same family (same concrete, same olive steel, same weathering, same level of detail). Put it next
to the HQ and it must read as the same army.

- Concrete: weathered grey-beige cast concrete (about #8A8577 to #9C9686), board-form lines, darker water stains
  running down from edges and vents, cracks and chipped corners, khaki dust heavier toward the ground.
- Steel: faded olive-drab (about #4A5038 to #565C44) on doors, hatches, the chimney, railings and armour plates,
  sun-bleached on top. Rust streaks from bolts and hinges. Soft, dark edge wear, never white speckle.
- Earth banks: packed khaki earth berms and sandbags against the lower walls, the same tone as the desert ground.
- Roughness about 0.75-0.9 for concrete and paint. No gloss.
- No text, no numbers, no emblems, no stars, no flags, no insignia of any real or fictional army.

## Shape

- A long, half-buried concrete barracks: a low hall sunk into the ground, with earth berms piled high against its
  long walls so that the berms reach close to the roof, and a thick, overhanging concrete slab roof. The hall runs
  front to back or side to side, whichever fills the 3 x 3 square best with the parade ground.
- Sandbagged firing slits along the walls: narrow dark slits in the concrete with sandbag courses below them.
- **Entry at the FRONT**: a short concrete ramp going down between two retaining walls to a heavy steel blast door
  (the infantry exit), about 0.5-0.7 wide, set in a deep concrete portal.
- A small parade ground: a flat, worn concrete or packed-earth yard beside or in front of the hall, with a low
  kerb, a few concrete posts or a bare flagless mast base (no flag), and some sandbags.
- Roof: vent hoods, a hatch, a short periscope or a lamp, a low railing on part of the edge.
- **Generator and chimney** (the faction tell): a small concrete generator block with louvred steel vents and a
  round or square steel chimney with steel bands and a soot-blackened top; it must read clearly from 50 degrees above.
  Put an empty named `Smoke` exactly at the top centre of the chimney opening (a later smoke effect starts there).
- Small details at this scale: ventilation grilles, lamps in cages, ladders, pipes, cable runs, a few sandbag
  piles or concrete blocks. Details must stay readable at game size, not noise.

## Hard rules

1. Original design. Nothing copied from any game, film, kit or brand (nothing from C&C, Red Alert, StarCraft or
   Warhammer). Not a replica of a real building. No logos, letters, numbers, insignia, flags, emblems or markings.
2. Units: 1 Blender unit = 1 game tile. The footprint is EXACTLY 3 x 3: the horizontal bounding box of the
   finished building is 3.0 x 3.0 (or touches 3.0 on one side and is at most 3.0 on the other), centred on the
   origin. The hall and berms are 0.9 to 1.5 high; the chimney is the tallest point, at most 2.0.
3. Axes as glTF expects: the FRONT faces glTF +Z. In Blender (Z up) that is the -Y axis before export with the
   default "+Y up" export option. Pivot (origin of the root) at the ground centre of the square, flat base, the
   lowest point at height 0. The blast door and the entry ramp are on the FRONT.
4. Triangles: 8,000 to 16,000 in total after export, counting every node below (also `Scaffold` and `Rubble`).
5. Named parts (object names in the GLB):
   - `SovietMusterHall` - the root empty, parent of everything.
   - `Building` - the building with all fixed parts, a child of the root.
   - `Door` - the blast door leaf (or `Door` with two leaves as children), a separate child of `Building`, origin
     on its hinge or slide line, closed.
   - `Smoke` - an empty at the top centre of the chimney opening, a child of `Building`.
   - `Scaffold` - a child of the root: the under-construction look (concrete formwork, steel scaffolding, a
     half-cast shell of this building). It replaces the building while it is being built.
   - `Rubble` - a child of the root: the destroyed look (broken slabs, bent rebar, a toppled chimney, scorched
     ground). It replaces the building when it is destroyed.
   Moving parts are separate objects with their origin on their pivot axis, in their rest pose. `Scaffold` and
   `Rubble` sit on the same footprint, at the same origin, and stay INSIDE the box of the finished building, so
   they do not change the bounding box. The game hides them for now; they are exported like the other nodes.
6. Materials: at most 6. One is named exactly `TeamColor`: steel panels that take the army colour (the game tints
   it): for example the blast door frame plates, armour panels along the roof edge and the bands on the chimney. About 8-12 % of the visible top area. Mid-grey base colour with the same weathering as the
   rest. No flags, no emblems on it. The others are named `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` (or a subset).
7. Textures: one texture set only. Bake a 2048x2048 base-colour texture with the concrete board lines, stains,
   cracks, soft dark wear, rust and dust, with one UV layout for the whole model (Smart UV Project is fine). A
   roughness map is welcome at 1024x1024. Export images as JPEG (`export_image_format='JPEG'`, quality about 85)
   so that the GLB stays UNDER 5 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `muster-hall.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, include empties, no cameras, no lights, no animation).

## Deliverables in this folder

- `build.py` - the full, rerunnable Blender script (builds the scene from empty and exports).
- `muster-hall.glb` - the model.
- `preview.png` - one render from 50 degrees above, front three-quarter, of the finished building (Scaffold and
  Rubble hidden), made by the same script.
- `preview-states.png` - the same view with the three states side by side: finished, `Scaffold` only, `Rubble` only.
- `NOTES.md` - triangle count (total and per node), size, file size, the names of objects, parents and
  materials, the origins of the moving parts and of `Smoke`, the `TeamColor` share, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (all nodes, and the finished building alone), the object names and parents, the origins of the
moving parts and `Smoke`, the material names and the file size, and fix what does not match this brief.
