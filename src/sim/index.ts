// Public API of the simulation core (sim-spec section 4, match-spec section 3).
export {
  AIR_DOCKED,
  AIR_FLYING,
  AIR_NONE,
  AIR_RETURNING,
  FP_ONE,
  FP_SHIFT,
  NEUTRAL,
  NO_POINT,
  POINT_PUMP,
  POINT_RADAR,
  POWER_BLACKOUT,
  POWER_NORMAL,
  POWER_SHORT,
  QUEUE_LIMIT,
  STATE_ATTACKING,
  STATE_IDLE,
  STATE_MOVING,
  TICKS_PER_SECOND,
  VISION_LINGER_TICKS,
  VISION_REMEMBERED,
  VISION_SEEN,
  VISION_UNSEEN,
} from './constants.ts';
export type {
  AirDef,
  AnyCommand,
  BuildCommand,
  BuildDef,
  BuildRefusal,
  CaptureCommand,
  CapturePoint,
  Command,
  CommandType,
  FactionDef,
  HarvesterDef,
  MapData,
  RepairDef,
  ResourceNode,
  SimConfig,
  StructureDef,
  StructureMemory,
  TrainCommand,
  TrainRefusal,
  UnitTypeDef,
  UpgradeDef,
  UpgradeStat,
  IncomeDef,
  WeaponDef,
  World,
} from './types.ts';
export { createWorld, countAlive, spawnUnit } from './world.ts';
export { issueCommand } from './commands.ts';
export { step } from './step.ts';
export { hashWorld } from './hash.ts';
export { canPlaceStructure, spawnStructure } from './structures.ts';
export { productionQueueLength } from './production.ts';
export { buildRefusal, entityTarget, productionQueueEntry, productionTicksLeft, trainRefusal, unitCost } from './inspect.ts';
export { isMatchOver, winnerTeam } from './defeat.ts';
export { isFarPoint } from './symmetry.ts';
export { powerLevel, powerStatus, superweaponCountdownRuns } from './power.ts';
export type { PowerStatus } from './power.ts';
export { pointStatus } from './capture.ts';
export { RESEARCH_DONE, RESEARCH_NONE, RESEARCH_QUEUED, entityMaxHp, researchState } from './upgrades.ts';
export type { PointStatus } from './capture.ts';
export { entitySerials, rememberedStructures, seesEntity, updateVision, visionAt, writeVision } from './vision.ts';
export { freePads } from './air.ts';
