// The map and snapshot lines of the play layer's oracle, for the part files of Rts.Run.
// The text is the same as that of Text.map and Text.snapshot in tools/port/write-play-oracles.mjs.
// The C# test reads these lines with Lines.ParseMap and Lines.ParseSnapshot of dotnet/Rts.Port.Tests/PlayTest.cs.
// Change the three places together.
//
// The helpers do not keep the definitions. The caller keeps the returned value if a later case needs it.
import { STATE_IDLE } from '../../../../src/sim/index.ts';
import { makeSnapshot } from '../../../../test/helpers/snapshots.ts';
import { bool, list, runs } from './format.mjs';

/**
 * Writes the line "snapshot <name> tick= over= credits= rejected= defeated= resources= entities= vision= memory=" to `t`
 * (a Text of format.mjs) and returns the snapshot that makeSnapshot of test/helpers/snapshots.ts builds from `spec`.
 * The line holds every field in full, so that the C# test builds the same snapshot.
 */
export function snapshotLine(t, name, spec) {
  const players = spec.credits?.length ?? 2;
  const zeros = () => new Array(players).fill(0);
  const entities = (spec.entities ?? []).map((entity) => ({
    serial: 1,
    state: STATE_IDLE,
    facing: 0,
    hp: 100,
    targetRow: -1,
    constructionLeft: 0,
    cargo: 0,
    queueTicksLeft: 0,
    queue: [],
    ...entity,
  }));
  const full = {
    tick: spec.tick ?? 0,
    over: spec.over ?? false,
    credits: spec.credits ?? zeros(),
    rejected: spec.rejected ?? zeros(),
    defeated: spec.defeated ?? zeros(),
    resourceAmount: spec.resourceAmount ?? [],
    entities,
    map: spec.map,
    vision: spec.vision,
    memory: spec.memory,
  };
  // Built first: the line writes its vision and memory, the default vision included.
  const snapshot = makeSnapshot(full);
  const entityText = (e) =>
    [e.id, e.serial, e.typeIndex, e.owner, e.x, e.y, e.state, e.facing, e.hp, e.targetRow, e.constructionLeft, e.cargo, e.queueTicksLeft, e.queue.length === 0 ? '-' : e.queue.join('/')].join(',');
  t.line(
    `snapshot ${name} tick=${full.tick} over=${bool(full.over)} credits=${list(full.credits)} rejected=${list(full.rejected)}` +
      ` defeated=${list(full.defeated)} resources=${list(full.resourceAmount)} entities=${entities.length === 0 ? '-' : entities.map(entityText).join(';')}` +
      ` vision=${runs(snapshot.vision) || '-'} memory=${list(snapshot.memory)}`,
  );
  return snapshot;
}

/** Writes the line "map <name> width= height= water= heights= blend= passable=" of a MapRender to `t` and returns `map`. */
export function mapLine(t, name, map) {
  t.line(
    `map ${name} width=${map.width} height=${map.height} water=${String(map.waterLevel)} heights=${list(map.heights)} blend=${list(map.blend)} passable=${list(map.passable)}`,
  );
  return map;
}
