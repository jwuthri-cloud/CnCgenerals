import { createWorld, FP_ONE, issueCommand, spawnUnit } from '../sim/index.ts';
import type { World } from '../sim/index.ts';
import { TILE } from '../data/index.ts';
import type { Scenario } from './build.ts';

export { buildScenario } from './build.ts';
export type { Scenario, ScenarioOptions, ScenarioSpawn } from './build.ts';

export function startScenario(scenario: Scenario): World {
  if (TILE !== FP_ONE) {
    throw new Error(`data tile size ${TILE} does not match the simulation's FP_ONE ${FP_ONE}`);
  }
  const world = createWorld(scenario.config);
  scenario.spawns.forEach((spawn, expectedIndex) => {
    const index = spawnUnit(world, spawn.typeIndex, spawn.owner, spawn.x, spawn.y);
    // Commands refer to units by entity index, computed before the world existed.
    if (index !== expectedIndex) {
      throw new Error(`spawn ${expectedIndex} got entity index ${index}; scenario commands assume index ${expectedIndex}`);
    }
  });
  for (const command of scenario.commands) issueCommand(world, command);
  return world;
}
