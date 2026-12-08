// The text form of a world's state, for comparing the TypeScript simulation with the C# port
// (docs/unity/port-conventions.md, section 9). The C# test writes the same lines
// (dotnet/Rts.Port.Tests/WorldDump.cs): keep the two files in step.
import { NO_FIELD, QUEUE_LIMIT } from '../../src/sim/constants.ts';
import { hashWorld } from '../../src/sim/hash.ts';
import { toState } from '../../src/sim/world.ts';

/** One line per fact; every live entity on one line. Covers everything that hashWorld covers, plus the flow slot. */
export function dumpWorld(world) {
  const state = toState(world);
  const lines = [];
  lines.push(`tick ${state.tick}`);
  lines.push(`random ${state.random >>> 0}`);
  lines.push(`highWater ${state.highWater}`);
  lines.push(`freeCount ${state.freeCount}`);
  lines.push(`free ${Array.from(state.freeStack.subarray(0, state.freeCount)).join(',')}`);
  lines.push(`pending ${state.pending.length}`);
  for (const command of state.pending) {
    const head = `p tick=${command.tick} player=${command.player} seq=${command.seq} type=${command.type}`;
    if (command.type === 'build') {
      lines.push(`${head} typeIndex=${command.typeIndex} tileX=${command.tileX} tileY=${command.tileY}`);
    } else if (command.type === 'train') {
      lines.push(`${head} structure=${command.structure} typeIndex=${command.typeIndex}`);
    } else {
      lines.push(`${head} x=${command.x} y=${command.y} units=${command.units.join(',')}`);
    }
  }
  const perPlayer = (array) => Array.from(array.subarray(0, state.playerCount)).join(',');
  lines.push(
    `players credits=${perPlayer(state.credits)} defeated=${perPlayer(state.defeated)} ownedStructure=${perPlayer(state.ownedStructure)}` +
      ` rejected=${perPlayer(state.rejected)} liveStructures=${perPlayer(state.liveStructures)}`,
  );
  lines.push(`resources ${Array.from(state.resourceAmount.subarray(0, state.resourceCount)).join(',')}`);
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1) continue;
    const slot = state.fieldSlot[i];
    const queue = [];
    for (let k = 0; k < state.queueLength[i]; k++) queue.push(state.queueType[i * QUEUE_LIMIT + k]);
    lines.push(
      `e ${i} type=${state.typeIndex[i]} owner=${state.owner[i]} x=${state.x[i]} y=${state.y[i]} facing=${state.facing[i]}` +
        ` hp=${state.hp[i]} state=${state.state[i]} order=${state.order[i]} goalX=${state.goalX[i]} goalY=${state.goalY[i]}` +
        ` arrive=${state.arriveRadius[i]} slot=${slot} fieldGoal=${slot === NO_FIELD ? NO_FIELD : state.flow.goalTiles[slot]}` +
        ` target=${state.target[i]} cooldown=${state.cooldown[i]} chaseBest=${state.chaseBest[i]} chaseStall=${state.chaseStall[i]}` +
        ` ignored=${state.ignoredTarget[i]} construction=${state.constructionLeft[i]} cargo=${state.cargo[i]}` +
        ` hstate=${state.harvestState[i]} htimer=${state.harvestTimer[i]} hnode=${state.harvestNode[i]} hdock=${state.harvestDock[i]}` +
        ` qlen=${state.queueLength[i]} qtimer=${state.queueTimer[i]} queue=${queue.join(',')}`,
    );
  }
  lines.push(`hash ${hashWorld(world)}`);
  return lines.join('\n') + '\n';
}
