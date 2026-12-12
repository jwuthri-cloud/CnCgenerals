# Expeditionary headquarters

Fresh import in Blender 5.3.1 measured **19,678 triangles**, including 2,186 for Scaffold and 2,154 for Rubble. The completed headquarters uses 15,338 triangles.

The binary GLB is **3,886,276 bytes** (3.886 MB). The imported Blender-space bounds run from (-2.000, -2.000, 0.000) to (2.000, 2.000, 2.922), giving dimensions of (4.000, 4.000, 2.922) tiles. The front faces Blender −Y and glTF +Z. One unit equals one tile.

## Object hierarchy and materials

| Object | Parent | Triangles | Assigned materials |
| --- | --- | ---: | --- |
| HQ | Scene | 0 | Root empty at the ground centre |
| Base | HQ | 12,736 | Dark, Glass, Metal, Olive, Paint, TeamColor |
| Radar | HQ | 606 | Paint |
| Dish | HQ | 332 | Dark, Metal, Paint |
| Door | HQ | 152 | Dark, Metal |
| Conveyor | HQ | 204 | Dark |
| Masts | HQ | 1,308 | Dark, Metal, Paint |
| Scaffold | HQ | 2,186 | Metal, Olive, Paint |
| Rubble | HQ | 2,154 | Dark, Metal, Paint, TeamColor |

## Moving-part pivots

| Part | Blender XYZ | glTF XYZ | Placement |
| --- | --- | --- | --- |
| Radar | (-0.496, 0.864, 1.741) | (-0.496, 1.741, -0.864) | Azimuth bearing at the base of the geodesic shell |
| Dish | (1.426, 0.436, 0.986) | (1.426, 0.986, -0.436) | Vertical slew bearing below the reflector fork |
| Door | (-0.640, -1.279, 0.745) | (-0.640, 0.745, 1.279) | Top roller, aligned with the local X axis |
| Conveyor | (1.079, -1.042, 0.182) | (1.079, 0.182, 1.042) | Centre of the lower drive pulley at the hopper |

## Surfaces and state selection

All eight meshes share one UV set, with a distinct padded island for every polygon. The embedded set contains a 2048 × 2048 JPEG albedo atlas, a 1024 × 1024 roughness/metallic atlas (green/blue channels), and a 1024 × 1024 PNG tangent-space normal atlas. The script bakes weathering in object-space coordinates before packing the images. TeamColor uses a neutral grey tint on roof cassettes, the command window shade and the covered link. A top-down ray sample measured 8.7% TeamColor coverage of the completed footprint.

Scaffold reaches 1.520 tiles. Rubble reaches 0.573 tiles. For normal play, show Base, Radar, Dish, Door, Conveyor and Masts. For construction or destruction, show only Scaffold or Rubble under HQ. Both alternatives are exported at their working positions, so a viewer that draws every node will superimpose them. The left and right panels of preview-states.png show construction and destruction respectively.

The preview stage, sun and cameras are render-only. The delivered asset contains no animation.

Rebuild with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hq.py`. Use the same command with `-- --audit` appended to repeat just the import checks.
