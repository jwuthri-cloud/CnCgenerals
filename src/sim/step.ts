// One simulation tick, in the order of match contract section 4.9 (power before construction,
// milestone-1 section 3.1; aircraft clips, bombs and rearming after combat, section 3.5; repairs
// after the deaths; capture points after the repairs, section 3.7; income buildings after the
// capture points, section 3.10; superweapons after combat, section 3.6;
// rank powers after the superweapons, section 3.4; last: vision).
import { advanceAir } from './air.ts';
import { advanceCapture } from './capture.ts';
import { runCommands } from './commands.ts';
import { resolveCombat } from './combat.ts';
import { removeDead } from './deaths.ts';
import { applyDefeat } from './defeat.ts';
import { applyGroundChange } from './ground.ts';
import { advanceHarvesters } from './harvesters.ts';
import { moveUnits } from './movement.ts';
import { updatePower } from './power.ts';
import { payIncome } from './income.ts';
import { advanceStructures } from './production.ts';
import { applyRepairs } from './repair.ts';
import { advancePowers } from './powers.ts';
import { advanceSuperweapons } from './superweapons.ts';
import { rebuildGrid } from './spatial.ts';
import { acquireTargets } from './targeting.ts';
import type { World } from './types.ts';
import { updateVision } from './vision.ts';
import { toState } from './world.ts';

export function step(world: World): void {
  const state = toState(world);
  const { alive, typeIndex, owner, x, y } = state;
  runCommands(state);
  updatePower(state);
  advanceStructures(state);
  applyGroundChange(state);
  advanceHarvesters(state);
  rebuildGrid(state.grid, alive, typeIndex, owner, x, y, state.highWater);
  rebuildGrid(state.acquisitionGrid, alive, typeIndex, owner, x, y, state.highWater);
  acquireTargets(state);
  resolveCombat(state);
  advanceAir(state);
  advanceSuperweapons(state);
  advancePowers(state);
  moveUnits(state);
  removeDead(state);
  applyRepairs(state);
  advanceCapture(state);
  payIncome(state);
  applyDefeat(state);
  state.tick += 1;
  updateVision(state);
}
