# Wheel Gun

An original eight-wheeled assault gun for the Iraqi faction of a desert strategy game. The long, low hull has four pairs of treaded tyres, individual arch plates, a folded nose and a left-front driver's hatch. A broad turret carries the projecting main gun, an observation head, a roof machine gun and a rear basket of strapped canvas packs. The rear hull carries four cans in a rack. The vehicle has no markings.

## Scale and orientation

One Blender unit equals one game tile. The design measures **2.30 long × 0.90 wide × 0.70 high**. The front points along Blender −Y and glTF +Z. The root sits on the ground halfway between the first and last axles. The hull and rear rack span Blender Y from −0.880 to +0.880. The muzzle extends to −1.420. The tread flats rest at Z = 0.

## Hierarchy and triangle budget

The pivot columns use Blender coordinates in tiles. The triangle estimates come from the scripted faces, counting each polygon with n corners as n − 2 triangles. Blender has not been run for this review.

| Object | Parent | Pivot in world space | Pivot relative to parent | Expected triangles |
| --- | --- | --- | --- | ---: |
| IraqWheelGun | None | (0, 0, 0) | (0, 0, 0) | 0 |
| Hull | IraqWheelGun | (0, 0, 0) | (0, 0, 0) | 3,682 |
| Wheels | IraqWheelGun | (0, 0, 0) | (0, 0, 0) | 7,808 |
| Turret | IraqWheelGun | (0, 0.108, 0.424) | (0, 0.108, 0.424) | 3,244 |
| Gun | Turret | (0, −0.233, 0.510) | (0, −0.341, 0.086) | 916 |
| **Total** | | | | **15,650** |

The turret ring turns around glTF Y. The gun pivots around its local X axis at the trunnion. In glTF the turret translation is (0, 0.424, −0.108) and the gun translation relative to it is (0, 0.086, 0.341). All eight wheels share a single mesh and pivot.

## Finishes

| Material | Base sRGB | Use |
| --- | --- | --- |
| Paint | #BEA77F | Matte sand armour, rims, guards and fittings |
| Dark | #2B2C2A | Rubber, running gear and recesses |
| Metal | #494844 | Dark steel rails, cable and exposed hardware |
| Canvas | #777457 | Olive and khaki stowage and rear cans |
| Glass | #27383D | Dull glazing, lamps and sight windows |
| TeamColor | #808080 | Untextured turret roof, turret sides and upper hull side panels |

The tint panels occupy roughly 15% of the top view by design. Smart UV Project lays out the four meshes together. A CPU bake shades the upper surfaces slightly lighter, fades dust up from the ground and darkens hard edges. Five materials share one embedded 1024 × 1024 JPEG. TeamColor remains neutral for game tinting. If the texture path fails, the script prints the error and retries with the six flat colours.

## Build and checks

After review, run this command from the script folder.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_wheel_gun.py

The script writes wheel-gun.glb beside itself. It reads the GLB back, checks the hierarchy, pivots, materials, triangle counts, embedded image when present, and file size below 3 MB. It checks the position data against the accessor bounds and tests the overall bounds within 0.01 tile.

After validation, Eevee renders preview.png at 1024 × 512. The left view looks down 50° from the front quarter and the right view shows the side in orthographic projection. Both renders use the same PNG path before the script combines them. The sand, camera and lighting appear only in the preview.
