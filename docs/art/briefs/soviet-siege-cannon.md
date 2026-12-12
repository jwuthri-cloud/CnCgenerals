# Brief: Soviet Siege Cannon

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The superweapon of the Soviet army in an original real-time strategy game set in 2041, in a timeline where the
Soviet Union never broke up. It is one giant artillery gun that fires three huge shells at a far target. It is the
most striking silhouette of all the Soviet buildings: the player must recognise it at a glance from across the map.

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

- A deep concrete pit (round or octagonal, with a thick raised concrete rim and earth berms around it) that fills
  most of the 4 x 4 square.
- **The gun**: one giant, long artillery barrel on a heavy steel turntable in the pit, with a massive breech block,
  recoil cylinders, a counterweight at the rear, and armour plates around the cradle. At rest, the barrel points to
  the FRONT and up at about 35 degrees, and the whole gun stays inside the 4 x 4 footprint and the height limit.
- An ammunition hoist: a steel frame or rail beside the breech with a shell cradle that lifts shells from the pit.
- A magazine bunker: a low, earth-covered concrete bunker at the rear or a rear corner with a blast door, rail or
  track from it to the hoist, and one or two huge shells on a cart.
- The generator block with its banded chimney at a rear corner (the faction tell).
- **Generator and chimney** (the faction tell): a small concrete generator block with louvred steel vents and a
  round or square steel chimney with steel bands and a soot-blackened top; it must read clearly from 50 degrees above.
  Put an empty named `Smoke` exactly at the top centre of the chimney opening (a later smoke effect starts there).
- Small details at this scale: ventilation grilles, lamps in cages, ladders, pipes, cable runs, a few sandbag
  piles or concrete blocks. Details must stay readable at game size, not noise.

## Hard rules

1. Original design. Nothing copied from any game, film, kit or brand (nothing from C&C, Red Alert, StarCraft or
   Warhammer). Not a replica of a real building. No logos, letters, numbers, insignia, flags, emblems or markings.
2. Units: 1 Blender unit = 1 game tile. The footprint is EXACTLY 4 x 4: the horizontal bounding box of the
   finished building is 4.0 x 4.0 (or touches 4.0 on one side and is at most 4.0 on the other), centred on the
   origin. Up to 3.0 high in total (the barrel tip at rest); the pit rim and bunkers are 0.4 to 1.0 high.
3. Axes as glTF expects: the FRONT faces glTF +Z. In Blender (Z up) that is the -Y axis before export with the
   default "+Y up" export option. Pivot (origin of the root) at the ground centre of the square, flat base, the
   lowest point at height 0. The barrel points to the FRONT at rest.
4. Triangles: 12,000 to 20,000 in total after export, counting every node below (also `Scaffold` and `Rubble`).
5. Named parts (object names in the GLB):
   - `SovietSiegeCannon` - the root empty, parent of everything.
   - `Building` - the building with all fixed parts, a child of the root.
   - `Turret` - the turntable with the cradle, armour and everything that yaws with the gun, a separate child of
     `Building`, origin on the vertical turning axis at turntable height.
   - `Gun` - the barrel with its breech and recoil parts, a child of `Turret`, origin on the horizontal trunnion
     (pitch) axis; the rest pose is the 35-degree elevation.
   - `Hoist` - the hoist's moving shell cradle, a separate child of `Building` (or of `Turret` if the hoist turns
     with the gun), origin at the bottom of its travel.
   - `Smoke` - an empty at the top centre of the chimney opening, a child of `Building`.
   - `Scaffold` - a child of the root: the under-construction look (concrete formwork, steel scaffolding, a
     half-cast shell of this building). It replaces the building while it is being built.
   - `Rubble` - a child of the root: the destroyed look (broken slabs, bent rebar, a toppled chimney, scorched
     ground). It replaces the building when it is destroyed.
   Moving parts are separate objects with their origin on their pivot axis, in their rest pose. `Scaffold` and
   `Rubble` sit on the same footprint, at the same origin, and stay INSIDE the box of the finished building, so
   they do not change the bounding box. The game hides them for now; they are exported like the other nodes.
6. Materials: at most 6. One is named exactly `TeamColor`: steel panels that take the army colour (the game tints
   it): for example the armour plates on the gun cradle, bands on the barrel near the breech and the bands on the chimney. About 8-12 % of the visible top area. Mid-grey base colour with the same weathering as the
   rest. No flags, no emblems on it. The others are named `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` (or a subset).
7. Textures: one texture set only. Bake a 2048x2048 base-colour texture with the concrete board lines, stains,
   cracks, soft dark wear, rust and dust, with one UV layout for the whole model (Smart UV Project is fine). A
   roughness map is welcome at 1024x1024. Export images as JPEG (`export_image_format='JPEG'`, quality about 85)
   so that the GLB stays UNDER 5 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `siege-cannon.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, include empties, no cameras, no lights, no animation).

## Deliverables in this folder

- `build.py` - the full, rerunnable Blender script (builds the scene from empty and exports).
- `siege-cannon.glb` - the model.
- `preview.png` - one render from 50 degrees above, front three-quarter, of the finished building (Scaffold and
  Rubble hidden), made by the same script.
- `preview-states.png` - the same view with the three states side by side: finished, `Scaffold` only, `Rubble` only.
- `NOTES.md` - triangle count (total and per node), size, file size, the names of objects, parents and
  materials, the origins of the moving parts and of `Smoke`, the `TeamColor` share, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (all nodes, and the finished building alone), the object names and parents, the origins of the
moving parts and `Smoke`, the material names and the file size, and fix what does not match this brief.
