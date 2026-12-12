[Tank model](tank.glb) · [50° preview](preview.png) · [Blender build script](build_tank.py) · [Verification notes](NOTES.md)

A fresh Blender 5.3.1 import confirmed **19,852 triangles**, a **1.85 MB** file, and an overall length of **3.000 tiles**. The tracks sit at ground zero, and the turret and gun retain separate aiming pivots.

All six materials share one baked **2048 × 2048 JPEG** atlas. `TeamColor` covers **15.9%** of the visible top area. The GLB carries neutral grey panels, and the preview shows their Iraqi sand tint. Roughness is set per material.
