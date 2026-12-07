// Chooses the geometry of a manifest model by its kind. Plain data only, no engine imports, so that tests run it.
import { flattenSkinned, flattenStatic } from '../../assets/gltf/index.ts';
import type { FlatPart, GltfAsset } from '../../assets/gltf/index.ts';
import type { ManifestModel } from './manifest.ts';

/**
 * Infantry with a skin: the skinned geometry in its bind pose. Everything else: the static geometry, with the turret
 * as a part of its own. Whatever is not shown gets an entry in `warnings`. An animated model (section 12.5) is
 * prepared by prepareSkin instead.
 */
export function flattenForKind(asset: GltfAsset, entry: ManifestModel, warnings: string[]): FlatPart[] {
  const separate = entry.parts.turret === null ? [] : [entry.parts.turret];
  if (entry.kind !== 'infantry' || asset.skins.length === 0) {
    const skinned = meshNodeNames(asset, (skin) => skin >= 0);
    if (skinned.length > 0) {
      if (meshNodeNames(asset, (skin) => skin < 0).length === 0) {
        throw new Error(`${entry.id}: every mesh is skinned, and skinned meshes are shown only for kind "infantry", not "${entry.kind}"`);
      }
      warnings.push(`skinned meshes are shown only for kind "infantry"; not shown: ${skinned.join(', ')}`);
    }
    return flattenStatic(asset, separate);
  }
  checkSkinnedModel(asset, entry, warnings);
  return [{ name: 'body', pivot: [0, 0, 0], primitives: flattenSkinned(asset) }];
}

/** Infantry with a skin shows its skinned meshes alone: it has no turret part, and its static meshes get a warning. */
export function checkSkinnedModel(asset: GltfAsset, entry: ManifestModel, warnings: string[]): void {
  if (entry.parts.turret !== null) throw new Error(`${entry.id}: a skinned infantry model has no turret part`);
  const staticMeshNodes = meshNodeNames(asset, (skin) => skin < 0);
  if (staticMeshNodes.length > 0) {
    warnings.push(`static meshes of a skinned model are not shown yet: ${staticMeshNodes.join(', ')}`);
  }
}

/** Names of the nodes that carry a mesh and whose skin index passes `test`; an unnamed node shows its index. */
function meshNodeNames(asset: GltfAsset, test: (skin: number) => boolean): string[] {
  return asset.nodes.flatMap((node, index) => (node.mesh >= 0 && test(node.skin) ? [node.name === '' ? `node ${index}` : node.name] : []));
}
