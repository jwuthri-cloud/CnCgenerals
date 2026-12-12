# China Spotter Drone

The exported file `spotter-drone.glb` contains one unarmed, static game model. These measurements come from the GLB index buffers and the re-imported meshes in Blender 5.3.1.

## Geometry

- **4,406 triangles**, matching the GLB indices and the imported scene.
- **0.800 × 0.800 × 0.202 tiles** in Blender XYZ. One unit is one tile. Use `lengthTiles = 0.8`.
- The Blender bounds run from (-0.4000, -0.4000, 0) to (0.4000, 0.4000, 0.2020). The four feet touch Z = 0. The antennas are the highest points.
- **324,764 bytes** (0.325 MB).

| Node | Type | Parent | Triangles | Blender origin XYZ | glTF origin XYZ |
|---|---|---|---:|---|---|
| `ChinaSpotterDrone` | empty | — | 0 | (0, 0, 0) | (0, 0, 0) |
| `Body` | mesh | ChinaSpotterDrone | 3,522 | (0, 0, 0) | (0, 0, 0) |
| `Props` | empty | Body | 0 | (0, 0, 0) | (0, 0, 0) |
| `Prop1` | mesh | Props | 132 | (-0.2440, -0.2440, 0.1340) | (-0.2440, 0.1340, 0.2440) |
| `Prop2` | mesh | Props | 132 | (0.2440, -0.2440, 0.1340) | (0.2440, 0.1340, 0.2440) |
| `Prop3` | mesh | Props | 132 | (-0.2440, 0.2440, 0.1340) | (-0.2440, 0.1340, -0.2440) |
| `Prop4` | mesh | Props | 132 | (0.2440, 0.2440, 0.1340) | (0.2440, 0.1340, -0.2440) |
| `Turret` | mesh | Body | 356 | (0, -0.1700, 0.0490) | (0, 0.0490, 0.1700) |

All origins are in tiles. Each parent is at the ground centre, so the local and world origins agree. All nodes have zero rotation and unit scale. The front points along Blender −Y and glTF +Z. In the overhead preview the nose points up.

`Body` includes the four fixed motor cases and guards, the arms, gear, battery and aerials. `Prop1` through `Prop4` are front left, front right, back left and back right as seen looking forward. The blade angles are in the mesh geometry. Each pair turns about its own hub on Blender Z or glTF Y. `Turret` swivels about the vertical axis through the camera ball, with the lens facing forward at rest.

## Surface

- The five materials are `Dark`, `Glass`, `Metal`, `Paint`, `TeamColor`.
- **TeamColor covers 11.16%** of the overhead silhouette. A depth pass counts only the closest surface at each occupied pixel, including all moving parts and excluding the ground, shadows and empty space. The four rings and battery lid carry this material.
- The olive and brown spray masks cover **39.46%** of the visible overhead `Paint` surface, weighted by the soft edges.
- All meshes share one UV layout and a single embedded 1024 × 1024 base-colour JPEG at quality 88. The image has `bufferView` 4 and no `uri`. The bake includes surface seams, hatch edges, wear, dust, grime and soot. Roughness and metalness use constants per material.

## Rebuild and verification

Run these commands from this folder. The first builds the model, bakes the atlas, exports, re-imports and renders both previews. The second independently re-imports and checks the saved file in a fresh Blender process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- --verify
```

The previews use orthographic cameras at 50° and 90° above the desert surface. The ground and lighting are created only after importing the exported asset. The GLB has no cameras, lights or animations.

## Limitations

The forward-facing lens sits below the nose and is hidden from directly above. The guard rims are thin enough to become subpixel in small overhead views. The optional roughness map is omitted. The base-colour bake succeeded and no required deliverable was skipped.
