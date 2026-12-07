// Team colours of the match, sRGB 0..1 per owner (play-spec section 4): player 0 blue, player 1 red. The same
// values as the unit parts (src/render/units/instancing.ts), which keep theirs private.
import { Color3 } from '@babylonjs/core/Maths/math.color.js';

const TEAM_COLOR_HEX = ['#2f6fe4', '#d8433a'] as const;

export const TEAM_COLORS: readonly Color3[] = TEAM_COLOR_HEX.map((hex) => Color3.FromHexString(hex));

export function teamColor(owner: number): Color3 {
  const color = TEAM_COLORS[owner];
  if (color === undefined) throw new Error(`no team colour for owner ${owner}`);
  return color;
}
