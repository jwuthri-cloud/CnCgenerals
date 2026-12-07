// Army colours of the three factions (docs/spike/asset-spec.md, sections 6 and 7). Defined once here.
// sRGB values, given unconverted: StandardMaterial works in gamma space (see src/render/units/instancing.ts).
// Three hues far apart (blue, gold, red) that also differ in lightness, so the armies stay apart in shadow too.
import { Color3 } from '@babylonjs/core/Maths/math.color.js';

export type Army = 'USA' | 'China' | 'Soviet';

export type ArmyColor = { readonly army: Army; readonly color: Color3 };

export const ARMY_COLORS: readonly ArmyColor[] = [
  { army: 'USA', color: Color3.FromHexString('#2f6fe4') },
  { army: 'China', color: Color3.FromHexString('#e2b12c') },
  { army: 'Soviet', color: Color3.FromHexString('#c9382f') },
];
