# Iraq Staff College

A deployable command and signals camp for a 3 × 3 tile site. The GLB is 2,206,756 bytes. A fresh Blender 5.3.1 import and a check of the binary both gave **15,919 triangles**.

## Geometry and use

| Node | Parent | Triangles | Use |
| --- | --- | ---: | --- |
| IraqStaffCollege | None | 0 | Ground-centred root |
| Base | IraqStaffCollege | 7,443 | Finished camp, fixed equipment and mast |
| Net | IraqStaffCollege | 1,680 | Camouflage screens, poles and recognition cloth |
| Dish | IraqStaffCollege | 586 | Rotate about local glTF Y at the trailer bearing |
| DropOff | IraqStaffCollege | 0 | Unloading target |
| Scaffold | IraqStaffCollege | 3,161 | Under construction |
| Rubble | IraqStaffCollege | 3,049 | Destroyed |

Use Base, Net and Dish together for the completed camp (9,709 triangles). Hide those three meshes when displaying either alternate mesh. The previews show the completed camp and the two alternate states, with construction on the left.

One Blender unit equals one tile. The front faces glTF +Z and Blender −Y. The root is at (0, 0, 0). In glTF coordinates DropOff is at (0.873, 0, 0.888), and the dish bearing is at (−0.805, 0.378, 0.919).

| Selection | Width × depth × height in tiles |
| --- | --- |
| All nodes | 3 × 3 × 2.378 |
| Completed camp | 3 × 3 × 2.378 |
| Scaffold | 3 × 3 × 1.014 |
| Rubble | 3 × 3 × 0.37473 |

Both the complete file and the finished camp span (−1.5, −1.5, 0) through (1.5, 1.5, 2.378) in Blender. All geometry stays on or above the ground.

## Materials and textures

Canvas, Ground, Paint, Dark and TeamColor share a 2048 × 2048 quality-88 JPEG atlas. The script bakes it procedurally and reuses UV islands across matching parts and states. Net uses a 512 × 512 RGBA PNG with alpha masking. Both images are embedded using buffer views without URIs. The grey TeamColor tent panels and plain cloth project onto approximately 10.0% of the site before occlusion. Sampling the imported meshes from directly above gives 8.6% visible coverage, including net cutouts.

The GLB contains no cameras, lights or animations. The preview rig and surrounding desert are render-only. No texture fallback was needed. The game controls state visibility, faction tint and dish rotation. Those behaviours have not been tested in the game engine.

## Rebuild and verify

Run both commands from this directory in order. The second starts a new process and updates this report.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_staff_college.py
/opt/homebrew/bin/blender -b --factory-startup --python build_staff_college.py -- --check
```
