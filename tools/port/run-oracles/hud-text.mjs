// Oracle of the part "hud-text" (docs/unity/unity-layer.md, section 7.7): the cases of src/web/play/hud-text.ts and
// src/web/play/fog-pixels.ts. The C# twin is dotnet/Rts.Port.Tests/RunHudTextTest.cs; change both sides together.
//
// Line formats (input => output), one section per function group:
//   players:     "player <n> => <playerName>|<teamColor>|<rememberedColor>"
//   notices:     "notice <notice> => <text>"
//   percent:     "percent <String(x)> => <text>"
//   reasons:     "reason <button> => <text or null>"
//   entries:     "entries <kind>|<mode>|<train buttons>|<build buttons> => <entries>"
//   panel:       "panel <title>|<groups>|<single>|<queue> => title=<title> lines=<lines>"
//   end:         "end <winner|null> <reason> <viewer|null> => <key>|<title>" and "title <key> => <title>"
//   fog pixels:  "fog width=<w> height=<h> tiles=<list> out=<bytes> => <list of the bytes>"
// Parts of a field:
//   button:      typeIndex/id/label/cost/seconds/hotkey/enabled/reason/missing; reason "null"; missing "a+b" or "-"
//   buttons:     buttons joined by ";", "-" when empty
//   mode:        "idle", "attackMove", "patrol", "guard", "forceFire" or "place:<typeIndex>"
//   entry:       key|action|typeId|label|detail|hotkey|enabled|reason|title|active, "null" for null; joined by ";", "-" when empty
//   groups:      typeIndex:label:count:hp:maxHp joined by ";", "-" when empty
//   single:      "null" or hp:maxHp:cargo:construction; cargo "null" or carried+capacity; construction "null" or String(x)
//   queue:       "null" or entries/String(progress)/waiting; entries typeIndex:label joined by ";", "-" when empty
//   line:        key|label|value|bar|barKind; bar R(x) or "null"; barKind or "null"; lines joined by ";", "-" when empty
// No text of these cases holds "|", ";", "/", ":" or "+" inside a field.
import { R, Text, bool, list } from './lib/format.mjs';
import {
  commandEntries,
  endResultKey,
  endTitle,
  noticeText,
  panelContent,
  percentText,
  playerName,
  reasonText,
  rememberedColor,
  teamColor,
} from '../../../src/web/play/hud-text.ts';
import { writeFogPixels } from '../../../src/web/play/fog-pixels.ts';

export const name = 'hud-text';

const nullable = (value) => (value === null ? 'null' : String(value));

function button(typeIndex, id, label, cost, seconds, hotkey, enabled, reason, missing = []) {
  return { typeIndex, id, label, cost, seconds, hotkey, enabled, reason, missing };
}

function buttonText(b) {
  const missing = b.missing.length === 0 ? '-' : b.missing.join('+');
  return [b.typeIndex, b.id, b.label, b.cost, b.seconds, b.hotkey, bool(b.enabled), nullable(b.reason), missing].join('/');
}

function buttonsText(buttons) {
  return buttons.length === 0 ? '-' : buttons.map(buttonText).join(';');
}

function modeOf(text) {
  if (text === 'idle') return { kind: 'idle' };
  if (text === 'attackMove' || text === 'patrol' || text === 'guard' || text === 'forceFire') return { kind: text };
  const typeIndex = Number(text.slice('place:'.length));
  return { kind: 'place', typeIndex, footprint: 2, tile: null, refusal: null };
}

function entryText(e) {
  return [e.key, e.action, nullable(e.typeId), e.label, nullable(e.detail), nullable(e.hotkey), bool(e.enabled), nullable(e.reason), e.title, bool(e.active)].join('|');
}

function entriesText(entries) {
  return entries.length === 0 ? '-' : entries.map(entryText).join(';');
}

function lineText(l) {
  return [l.key, l.label, l.value, l.bar === null ? 'null' : R(l.bar), nullable(l.barKind)].join('|');
}

function panelText(content) {
  const lines = content.lines.length === 0 ? '-' : content.lines.map(lineText).join(';');
  return `title=${content.title} lines=${lines}`;
}

function groupsText(groups) {
  return groups.length === 0 ? '-' : groups.map((g) => [g.typeIndex, g.label, g.count, g.hp, g.maxHp].join(':')).join(';');
}

function singleText(single) {
  if (single === null) return 'null';
  const cargo = single.cargo === null ? 'null' : `${single.cargo.carried}+${single.cargo.capacity}`;
  return [single.hp, single.maxHp, single.level ?? 0, single.levelName ?? '', cargo, nullable(single.construction)].join(':');
}

function queueText(queue) {
  if (queue === null) return 'null';
  const entries = queue.entries.length === 0 ? '-' : queue.entries.map((e) => `${e.typeIndex}:${e.label}`).join(';');
  return [entries, String(queue.progress), bool(queue.waiting)].join('/');
}

// The build buttons of the start snapshot (dotnet/oracle/play/hud-model.txt, tick 0, player 0) and two train
// buttons of a barracks.
const HQ = button(0, 'headquarters', 'Headquarters', 3000, 60, 'Z', false, 'credits');
const BARRACKS = button(1, 'barracks', 'Barracks', 500, 15, 'X', true, null);
const FACTORY = button(2, 'factory', 'Factory', 1200, 25, 'C', false, 'requires', ['Barracks']);
const START_BUILD = [HQ, BARRACKS, FACTORY];
const RIFLEMAN = button(4, 'infantry_rifle', 'Rifleman', 100, 5, 'Z', true, null);
const ROCKET = button(5, 'infantry_rocket', 'Rocket soldier', 300, 8, 'X', false, 'unit-cap');
const BARRACKS_TRAIN = [RIFLEMAN, ROCKET];

export function write() {
  const t = new Text();

  t.section('players');
  for (const player of [0, 1, 2, -1]) {
    t.run(`player ${player}`, () => `${playerName(player)}|${teamColor(player)}|${rememberedColor(player)}`);
  }

  t.section('notices');
  for (const notice of ['rejected', 'cannot-place']) t.run(`notice ${notice}`, () => noticeText(notice));

  t.section('percent');
  for (const x of [0, 0.005, 0.5, 0.999, 1, 1.2, -0.1, 0.123456, 0.29, 0.57, 1e-7, Number.NaN, Infinity, -Infinity]) {
    t.run(`percent ${String(x)}`, () => percentText(x));
  }

  t.section('reasons');
  const reasonCases = [
    BARRACKS,
    HQ,
    FACTORY,
    button(2, 'factory', 'Factory', 1200, 25, 'C', false, 'requires', ['Barracks', 'Rocket soldier']),
    button(2, 'factory', 'Factory', 1200, 25, 'C', false, 'requires', []),
    button(4, 'infantry_rifle', 'Rifleman', 100, 5, 'Z', false, 'queue-full'),
    ROCKET,
    button(4, 'infantry_rifle', 'Rifleman', 100, 5, 'Z', false, null),
    button(4, 'infantry_rifle', 'Rifleman', 100, 5, 'Z', true, 'credits'),
  ];
  for (const b of reasonCases) t.run(`reason ${buttonText(b)}`, () => nullable(reasonText(b)));

  t.section('entries');
  const entryCase = (kind, mode, train, build) => {
    t.run(`entries ${kind}|${mode}|${buttonsText(train)}|${buttonsText(build)}`, () => entriesText(commandEntries(kind, modeOf(mode), train, build)));
  };
  const MODES = ['idle', 'attackMove', 'place:1', 'place:2'];
  for (const kind of ['none', 'units', 'structure']) {
    for (const mode of MODES) entryCase(kind, mode, [], START_BUILD);
  }
  for (const mode of MODES) entryCase('structure', mode, BARRACKS_TRAIN, START_BUILD);
  entryCase('units', 'idle', BARRACKS_TRAIN, START_BUILD);
  entryCase('none', 'idle', [RIFLEMAN], START_BUILD);
  entryCase('units', 'attackMove', [], [BARRACKS, FACTORY]);
  entryCase('units', 'patrol', [], [BARRACKS]);
  entryCase('units', 'guard', [], []);
  entryCase('units', 'forceFire', [], []);
  entryCase('none', 'idle', [], []);
  entryCase('units', 'idle', [], []);
  const moreBuild = [
    ...START_BUILD,
    button(3, 'harvester', 'Harvester', 1000, 20, 'V', true, null),
    button(6, 'vehicle_scout', 'Scout car', 600, 10, 'B', false, 'requires', ['Factory']),
  ];
  entryCase('structure', 'place:3', BARRACKS_TRAIN, moreBuild);
  entryCase('none', 'idle', [], [...START_BUILD, button(7, 'vehicle_tank', 'Tank', 900, 20, 'V', false, null)]);
  // The place mode names the type of a train button: only build buttons become active.
  entryCase('structure', 'place:4', BARRACKS_TRAIN, START_BUILD);

  t.section('panel');
  const panelCase = (summary, queue) => {
    const input = `panel ${summary.title}|${groupsText(summary.groups)}|${singleText(summary.single)}|${queueText(queue)}`;
    t.run(input, () => panelText(panelContent(summary, queue)));
  };
  const rifles = { typeIndex: 4, label: 'Rifleman', count: 2, hp: 150, maxHp: 200 };
  const tank = { typeIndex: 7, label: 'Tank', count: 1, hp: 420, maxHp: 400 };
  panelCase({ title: '3 units', groups: [rifles, tank], single: null }, null);
  panelCase({ title: '2 Riflemen', groups: [{ ...rifles, hp: -5 }], single: null }, null);
  panelCase({ title: 'Nothing', groups: [], single: null }, null);
  panelCase({ title: 'Tank', groups: [tank], single: { hp: 300, maxHp: 400, cargo: null, construction: null } }, null);
  panelCase({ title: 'Tank', groups: [tank], single: { hp: 300, maxHp: 460, level: 1, levelName: 'Seasoned', cargo: null, construction: null } }, null);
  panelCase({ title: 'Tank', groups: [tank], single: { hp: 580, maxHp: 580, level: 3, levelName: 'Ace', cargo: null, construction: null } }, null);
  panelCase({ title: 'Harvester', groups: [], single: { hp: 500, maxHp: 500, cargo: { carried: 120, capacity: 300 }, construction: null } }, null);
  panelCase({ title: 'Harvester', groups: [], single: { hp: 500, maxHp: 500, cargo: { carried: 0, capacity: 0 }, construction: null } }, null);
  panelCase({ title: 'Barracks', groups: [], single: { hp: 400, maxHp: 1000, cargo: null, construction: 0.666667 } }, null);
  panelCase({ title: 'Barracks', groups: [], single: { hp: 1000, maxHp: 1000, cargo: null, construction: null } }, { entries: [], progress: 0, waiting: false });
  const threeQueued = {
    entries: [{ typeIndex: 4, label: 'Rifleman' }, { typeIndex: 5, label: 'Rocket soldier' }, { typeIndex: 4, label: 'Rifleman' }],
    progress: 0.3,
    waiting: false,
  };
  panelCase({ title: 'Barracks', groups: [], single: { hp: 1000, maxHp: 1000, cargo: null, construction: null } }, threeQueued);
  panelCase({ title: 'Factory', groups: [], single: { hp: 900, maxHp: 1200, cargo: null, construction: null } }, {
    entries: [{ typeIndex: 7, label: 'Tank' }],
    progress: 1,
    waiting: true,
  });
  panelCase({ title: '2 units', groups: [{ typeIndex: 4, label: 'Rifleman', count: 2, hp: 0, maxHp: 0 }], single: null }, null);
  panelCase({ title: 'Tank', groups: [], single: { hp: 10, maxHp: 0, cargo: null, construction: null } }, null);

  t.section('end');
  const endCases = [
    [0, 'elimination', 0],
    [1, 'elimination', 0],
    [null, 'draw', 0],
    [null, 'time-limit', null],
    [1, 'elimination', null],
    [0, 'time-limit', null],
    [null, 'elimination', 0],
    [2, 'elimination', null],
  ];
  for (const [winner, reason, viewer] of endCases) {
    t.run(`end ${nullable(winner)} ${reason} ${nullable(viewer)}`, () => {
      const key = endResultKey({ winner, reason }, viewer);
      return `${key}|${endTitle(key)}`;
    });
  }
  for (const key of ['victory', 'defeat', 'draw', 'time-limit', 'winner-0', 'winner-1', 'winner-2']) {
    t.run(`title ${key}`, () => endTitle(key));
  }

  t.section('fog pixels');
  const fogCase = (width, height, tiles, outLength) => {
    t.run(`fog width=${width} height=${height} tiles=${list(tiles)} out=${outLength}`, () => {
      const out = new Uint8ClampedArray(outLength);
      writeFogPixels(Uint8Array.from(tiles), width, height, out);
      return list(out);
    });
  };
  fogCase(1, 1, [0], 4);
  fogCase(2, 2, [0, 1, 2, 0], 16);
  fogCase(3, 2, [2, 2, 1, 0, 1, 2], 24);
  fogCase(2, 3, [0, 0, 1, 1, 2, 2], 24);
  fogCase(2, 2, [0, 1, 2], 16);
  fogCase(2, 2, [0, 1, 2, 0], 12);
  fogCase(2, 2, [0, 1, 3, 0], 16);

  return t.toString();
}
