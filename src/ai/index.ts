// Public entry of the scripted computer player (docs/spike/match-spec.md, section 7).
import { issueCommand } from '../sim/index.ts';
import type { World } from '../sim/index.ts';
import { createAiBrain } from './brain.ts';
import type { FactionPlan, StartTiles } from './brain.ts';

export { THINK_INTERVAL, createAiBrain } from './brain.ts';
export type { AiBrain, AiProfile, Doctrine, FactionPlan, IssueCommand, StartTiles } from './brain.ts';

export type AiPlayer = { readonly player: number; think(world: World): void };

/** A computer player that issues its commands to the world with issueCommand. */
export function createAiPlayer(options: { player: number; seed: number; starts: StartTiles; faction: FactionPlan }): AiPlayer {
  const brain = createAiBrain(options);
  return { player: brain.player, think: (world) => brain.think(world, issueCommand) };
}
