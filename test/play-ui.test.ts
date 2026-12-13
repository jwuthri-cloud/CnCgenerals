// Pure rules of the match page DOM parts (docs/spike/play-spec.md, section 12): keys, click
// against drag, double click, edge pan, the command grid, the selection panel, the end screen
// and the minimap fog. Hand-made data only.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { UnitTypeDef } from '../src/sim/index.ts';
import type { Snapshot } from '../src/play/protocol.ts';
import { VISION_EXPLORED, VISION_UNSEEN, VISION_VISIBLE } from '../src/play/types.ts';
import type { ButtonState, Mode, SelectionSummary } from '../src/play/types.ts';
import {
  boxBetween,
  combinePan,
  edgePan,
  firstStructureCentre,
  isClick,
  isDoubleClick,
  keyCommand,
  panDirection,
  wheelPixels,
} from '../src/web/play/input-rules.ts';
import type { KeyInput, PanDirection } from '../src/web/play/input-rules.ts';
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
} from '../src/web/play/hud-text.ts';
import { writeFogPixels } from '../src/web/play/fog-pixels.ts';

function key(fields: Partial<KeyInput>): KeyInput {
  return { key: '', code: '', ctrlKey: false, metaKey: false, altKey: false, repeat: false, ...fields };
}

const IDLE: Mode = { kind: 'idle' };

function buttonState(fields: Partial<ButtonState> & Pick<ButtonState, 'typeIndex' | 'id' | 'label'>): ButtonState {
  return { cost: 100, seconds: 5, hotkey: 'Z', enabled: true, reason: null, missing: [], ...fields };
}

const UNIT = { id: 'unit', armorClass: 0, maxHp: 100, radius: 512, speed: 64, sight: 4096, weapon: null } satisfies UnitTypeDef;
const DEPOT: UnitTypeDef = {
  id: 'depot', armorClass: 0, maxHp: 1000, radius: 1536, speed: 0, sight: 4096, weapon: null,
  structure: { footprint: 3, dropOff: false, produces: [] },
};

/** A snapshot with one row per entry of `rows`; fields the tests do not read are zero. */
function snapshotOf(rows: { id: number; typeIndex: number; owner: number; x: number; y: number }[]): Snapshot {
  const count = rows.length;
  return {
    tick: 0,
    over: false,
    count,
    id: Uint16Array.from(rows, (row) => row.id),
    serial: new Uint32Array(count).fill(1),
    typeIndex: Uint8Array.from(rows, (row) => row.typeIndex),
    owner: Uint8Array.from(rows, (row) => row.owner),
    state: new Uint8Array(count),
    x: Int32Array.from(rows, (row) => row.x),
    y: Int32Array.from(rows, (row) => row.y),
    facing: new Uint16Array(count),
    hp: new Int32Array(count),
    targetRow: new Int32Array(count).fill(-1),
    constructionLeft: new Int32Array(count),
    cargo: new Int32Array(count),
    queueLength: new Uint8Array(count),
    queueTypes: new Uint8Array(count * 5),
    queueTicksLeft: new Int32Array(count),
    credits: new Int32Array(2),
    rejected: new Int32Array(2),
    defeated: new Uint8Array(2),
    resourceAmount: new Int32Array(0),
    vision: new Uint8Array(0), // no sight of a viewer reads it here
    memory: new Int32Array(0),
    power: new Int32Array(14),
    points: new Int32Array(0),
  };
}

// ---- click, drag and double click ----

test('a press and release within 4 pixels is a click, farther is a drag', () => {
  assert.equal(isClick(100, 100, 100, 100), true);
  assert.equal(isClick(100, 100, 104, 100), true);
  assert.equal(isClick(100, 100, 100, 96), true);
  assert.equal(isClick(100, 100, 103, 102), true);
  assert.equal(isClick(100, 100, 105, 100), false);
  assert.equal(isClick(100, 100, 103, 103), false);
});

test('two clicks within 300 ms and 6 pixels are a double click', () => {
  const first = { timeMs: 1000, x: 50, y: 50 };
  assert.equal(isDoubleClick(null, first), false);
  assert.equal(isDoubleClick(first, { timeMs: 1300, x: 50, y: 50 }), true);
  assert.equal(isDoubleClick(first, { timeMs: 1301, x: 50, y: 50 }), false);
  assert.equal(isDoubleClick(first, { timeMs: 1100, x: 56, y: 50 }), true);
  assert.equal(isDoubleClick(first, { timeMs: 1100, x: 55, y: 55 }), false);
  assert.equal(isDoubleClick(first, { timeMs: 900, x: 50, y: 50 }), false, 'an earlier time is no double click');
});

test('the drag box spans both corners whatever the drag direction', () => {
  assert.deepEqual(boxBetween(30, 40, 10, 90), { left: 10, top: 40, right: 30, bottom: 90 });
  assert.deepEqual(boxBetween(10, 90, 30, 40), { left: 10, top: 40, right: 30, bottom: 90 });
});

// ---- keys ----

test('letter keys give the one-shot commands of the contract', () => {
  assert.deepEqual(keyCommand(key({ key: 'a', code: 'KeyA' }), true), { kind: 'hotkey', letter: 'A' });
  assert.deepEqual(keyCommand(key({ key: 's', code: 'KeyS' }), true), { kind: 'hotkey', letter: 'S' });
  // The product slots of the 5 x 3 command card of Rts.Run: Z to N, then M and the top row Q to Y.
  for (const letter of ['z', 'x', 'c', 'v', 'b', 'n', 'm', 'q', 'w', 'e', 'r', 't', 'y']) {
    assert.deepEqual(keyCommand(key({ key: letter }), true), { kind: 'hotkey', letter: letter.toUpperCase() });
  }
  assert.deepEqual(keyCommand(key({ key: 'Escape', code: 'Escape' }), true), { kind: 'cancel' });
  assert.deepEqual(keyCommand(key({ key: 'h', code: 'KeyH' }), true), { kind: 'centre-base' });
  assert.deepEqual(keyCommand(key({ key: ' ', code: 'Space' }), true), { kind: 'centre-base' });
  assert.deepEqual(keyCommand(key({ key: 'p', code: 'KeyP' }), true), { kind: 'pause' });
  assert.deepEqual(keyCommand(key({ key: 'f', code: 'KeyF' }), true), { kind: 'full-screen' });
  assert.equal(keyCommand(key({ key: 'u', code: 'KeyU' }), true), null);
});

test('shift does not change a letter command', () => {
  assert.deepEqual(keyCommand(key({ key: 'A', code: 'KeyA' }), true), { kind: 'hotkey', letter: 'A' });
});

test('digits recall a group; Ctrl or Cmd with a digit stores one', () => {
  assert.deepEqual(keyCommand(key({ key: '3', code: 'Digit3' }), true), { kind: 'recall-group', group: 3 });
  assert.deepEqual(keyCommand(key({ key: '9', code: 'Digit9', ctrlKey: true }), true), { kind: 'assign-group', group: 9 });
  assert.deepEqual(keyCommand(key({ key: '1', code: 'Digit1', metaKey: true }), true), { kind: 'assign-group', group: 1 });
  assert.equal(keyCommand(key({ key: '0', code: 'Digit0' }), true), null, 'there is no group 0');
  assert.equal(keyCommand(key({ key: '2', code: 'Digit2', altKey: true }), true), null);
});

test('Ctrl, Cmd or Alt turn every other key off', () => {
  for (const modifier of [{ ctrlKey: true }, { metaKey: true }, { altKey: true }]) {
    assert.equal(keyCommand(key({ key: 'a', code: 'KeyA', ...modifier }), true), null);
    assert.equal(keyCommand(key({ key: 'p', code: 'KeyP', ...modifier }), true), null);
    assert.equal(keyCommand(key({ key: 'Escape', code: 'Escape', ...modifier }), true), null);
  }
});

test('auto-repeat never repeats a one-shot command', () => {
  assert.equal(keyCommand(key({ key: 'z', repeat: true }), true), null);
  assert.equal(keyCommand(key({ key: 'p', code: 'KeyP', repeat: true }), true), null);
  assert.equal(keyCommand(key({ key: '4', code: 'Digit4', repeat: true }), true), null);
});

test('in watch mode only pause and full screen remain', () => {
  assert.deepEqual(keyCommand(key({ key: 'p', code: 'KeyP' }), false), { kind: 'pause' });
  assert.deepEqual(keyCommand(key({ key: 'f', code: 'KeyF' }), false), { kind: 'full-screen' });
  for (const input of [key({ key: 'a' }), key({ key: 'z' }), key({ key: 'Escape' }), key({ key: 'h' }), key({ key: '1', code: 'Digit1' }), key({ key: '1', code: 'Digit1', ctrlKey: true })]) {
    assert.equal(keyCommand(input, false), null, input.key);
  }
});

test('arrow keys pan; other keys do not', () => {
  assert.equal(panDirection('ArrowLeft'), 'left');
  assert.equal(panDirection('ArrowRight'), 'right');
  assert.equal(panDirection('ArrowUp'), 'up');
  assert.equal(panDirection('ArrowDown'), 'down');
  assert.equal(panDirection('KeyW'), null);
});

// ---- pan and wheel ----

test('edge pan works within 12 pixels of each screen edge; the top edge pans away from the viewer', () => {
  assert.deepEqual(edgePan(500, 400, 1000, 800), { across: 0, ahead: 0 });
  assert.deepEqual(edgePan(11, 400, 1000, 800), { across: -1, ahead: 0 });
  assert.deepEqual(edgePan(12, 400, 1000, 800), { across: 0, ahead: 0 });
  assert.deepEqual(edgePan(988, 400, 1000, 800), { across: 1, ahead: 0 });
  assert.deepEqual(edgePan(987, 400, 1000, 800), { across: 0, ahead: 0 });
  assert.deepEqual(edgePan(500, 0, 1000, 800), { across: 0, ahead: 1 });
  assert.deepEqual(edgePan(500, 799, 1000, 800), { across: 0, ahead: -1 });
  assert.deepEqual(edgePan(0, 0, 1000, 800), { across: -1, ahead: 1 });
});

test('held keys and the edge pan add up and stay in [-1, 1]', () => {
  const held = (...directions: PanDirection[]): Set<PanDirection> => new Set(directions);
  assert.deepEqual(combinePan(held(), { across: 0, ahead: 0 }), { across: 0, ahead: 0 });
  assert.deepEqual(combinePan(held('right', 'up'), { across: 0, ahead: 0 }), { across: 1, ahead: 1 });
  assert.deepEqual(combinePan(held('left', 'right'), { across: 0, ahead: 0 }), { across: 0, ahead: 0 });
  assert.deepEqual(combinePan(held('right'), { across: 1, ahead: -1 }), { across: 1, ahead: -1 });
  assert.deepEqual(combinePan(held('left', 'down'), { across: 1, ahead: 1 }), { across: 0, ahead: 0 });
});

test('wheel deltas become pixels; an unknown mode throws', () => {
  assert.equal(wheelPixels(53, 0), 53);
  assert.equal(wheelPixels(-3, 1), -48);
  assert.equal(wheelPixels(1, 2), 800);
  assert.throws(() => wheelPixels(1, 7), /unknown wheel delta mode 7/);
});

// ---- centre on the base ----

test('H centres on the structure of the player with the lowest entity index', () => {
  const types = [UNIT, DEPOT];
  const snapshot = snapshotOf([
    { id: 2, typeIndex: 0, owner: 0, x: 1024, y: 1024 },
    { id: 5, typeIndex: 1, owner: 1, x: 40 * 1024, y: 40 * 1024 },
    { id: 7, typeIndex: 1, owner: 0, x: 10 * 1024 + 512, y: 20 * 1024 },
    { id: 9, typeIndex: 1, owner: 0, x: 30 * 1024, y: 30 * 1024 },
  ]);
  assert.deepEqual(firstStructureCentre(snapshot, 0, types), { x: 10.5, z: 20 });
  assert.deepEqual(firstStructureCentre(snapshot, 1, types), { x: 40, z: 40 });
  const noBase = snapshotOf([{ id: 2, typeIndex: 0, owner: 0, x: 1024, y: 1024 }]);
  assert.equal(firstStructureCentre(noBase, 0, types), null);
  const badType = snapshotOf([{ id: 2, typeIndex: 4, owner: 0, x: 1024, y: 1024 }]);
  assert.throws(() => firstStructureCentre(badType, 0, types), /unknown type index 4/);
});

// ---- command grid ----

const BARRACKS = buttonState({ typeIndex: 1, id: 'barracks', label: 'Barracks', cost: 500, seconds: 15 });
const FACTORY = buttonState({ typeIndex: 2, id: 'factory', label: 'Factory', cost: 1200, seconds: 25, hotkey: 'X', enabled: false, reason: 'requires', missing: ['Barracks'] });
const RIFLEMAN = buttonState({ typeIndex: 4, id: 'infantry_rifle', label: 'Rifleman', cost: 100, seconds: 5 });
const ROCKET = buttonState({ typeIndex: 5, id: 'infantry_rocket', label: 'Rocket soldier', cost: 200, seconds: 7, hotkey: 'X', enabled: false, reason: 'credits' });

test('units get their orders (A, S, D, G, L, K) before the build buttons; an order is active in its mode', () => {
  const entries = commandEntries('units', IDLE, [], [BARRACKS, FACTORY]);
  assert.deepEqual(entries.map((entry) => [entry.action, entry.label, entry.hotkey, entry.enabled, entry.active]), [
    ['attack-move', 'Attack move', 'A', true, false],
    ['stop', 'Stop', 'S', true, false],
    ['hold', 'Hold position', 'D', true, false],
    ['guard', 'Guard', 'G', true, false],
    ['patrol', 'Patrol', 'L', true, false],
    ['force-fire', 'Force fire', 'K', true, false],
    ['build', 'Barracks', 'Z', true, false],
    ['build', 'Factory', 'X', false, false],
  ]);
  assert.equal(entries[1].title, 'Stop [S]: Drop every order; the units still fight enemies that come in sight');
  assert.equal(entries[2].title, 'Hold position [D]: Stay put: fire at enemies in range, never move to chase');
  const inMode = commandEntries('units', { kind: 'attackMove' }, [], [BARRACKS]);
  assert.deepEqual(inMode.map((entry) => entry.active), [true, false, false, false, false, false, false]);
  const patrolling = commandEntries('units', { kind: 'patrol' }, [], []);
  assert.deepEqual(patrolling.map((entry) => entry.active), [false, false, false, false, true, false]);
});

test('with units selected the build button being placed is active and the unit orders are not', () => {
  const placing: Mode = { kind: 'place', typeIndex: 1, footprint: 3, tile: null, refusal: 'pending' };
  const entries = commandEntries('units', placing, [], [BARRACKS, FACTORY]);
  assert.deepEqual(entries.map((entry) => [entry.key, entry.active]), [
    ['attack-move', false],
    ['stop', false],
    ['hold', false],
    ['guard', false],
    ['patrol', false],
    ['force-fire', false],
    ['build:barracks', true],
    ['build:factory', false],
  ]);
});

test('train buttons without a selected structure throw', () => {
  assert.throws(() => commandEntries('units', IDLE, [RIFLEMAN], [BARRACKS]), /train buttons need a selected structure, the selection is "units"/);
  assert.throws(() => commandEntries('none', IDLE, [RIFLEMAN], []), /selection is "none"/);
});

test('with nothing selected the grid holds the build buttons with hotkeys by position', () => {
  const entries = commandEntries('none', IDLE, [], [BARRACKS, FACTORY]);
  assert.deepEqual(entries.map((entry) => [entry.key, entry.action, entry.typeId, entry.hotkey, entry.enabled]), [
    ['build:barracks', 'build', 'barracks', 'Z', true],
    ['build:factory', 'build', 'factory', 'X', false],
  ]);
  assert.equal(entries[0].detail, '500 · 15 s');
  assert.equal(entries[0].reason, null);
  assert.equal(entries[1].reason, 'Needs Barracks');
  assert.match(entries[1].title, /Build Factory \[X\]/);
  assert.match(entries[1].title, /1200 credits, 25 s/);
  assert.match(entries[1].title, /Needs Barracks/);
});

test('train buttons come before build buttons and the hotkeys follow the shown order', () => {
  const entries = commandEntries('structure', IDLE, [RIFLEMAN, ROCKET], [BARRACKS, FACTORY]);
  assert.deepEqual(entries.map((entry) => [entry.key, entry.hotkey]), [
    ['train:infantry_rifle', 'Z'],
    ['train:infantry_rocket', 'X'],
    ['build:barracks', 'C'],
    ['build:factory', 'V'],
  ]);
  assert.equal(new Set(entries.map((entry) => entry.hotkey)).size, entries.length, 'no letter means two buttons');
  assert.equal(entries[1].reason, 'Not enough credits');
});

test('buttons past the thirteenth have no hotkey', () => {
  const many = Array.from({ length: 14 }, (_, i) => buttonState({ typeIndex: i, id: `type${i}`, label: `Type ${i}` }));
  const entries = commandEntries('none', IDLE, [], many);
  assert.deepEqual(entries.map((entry) => entry.hotkey), ['Z', 'X', 'C', 'V', 'B', 'N', 'M', 'Q', 'W', 'E', 'R', 'T', 'Y', null]);
  assert.doesNotMatch(entries[13].title, /\[/);
});

test('the build button of the structure being placed is active', () => {
  const placing: Mode = { kind: 'place', typeIndex: 2, footprint: 3, tile: null, refusal: 'pending' };
  const entries = commandEntries('structure', placing, [RIFLEMAN], [BARRACKS, FACTORY]);
  assert.deepEqual(entries.map((entry) => entry.active), [false, false, true]);
});

test('every disabled reason has words; a reason that cannot be shown throws', () => {
  assert.equal(reasonText(BARRACKS), null);
  assert.equal(reasonText({ ...BARRACKS, enabled: false, reason: 'queue-full' }), 'Queue is full');
  assert.equal(reasonText({ ...BARRACKS, enabled: false, reason: 'unit-cap' }), 'Unit limit reached');
  assert.equal(reasonText({ ...BARRACKS, enabled: false, reason: 'requires', missing: ['Barracks', 'Factory'] }), 'Needs Barracks, Factory');
  assert.throws(() => reasonText({ ...BARRACKS, enabled: false, reason: 'requires', missing: [] }), /no missing structure/);
  assert.throws(() => reasonText({ ...BARRACKS, enabled: false, reason: null }), /disabled without a reason/);
});

// ---- selection panel ----

test('several entities: one line per type with summed hit points', () => {
  const summary: SelectionSummary = {
    title: '5 units',
    groups: [
      { typeIndex: 4, label: 'Rifleman', count: 3, hp: 240, maxHp: 300 },
      { typeIndex: 7, label: 'Tank', count: 2, hp: 1000, maxHp: 1000 },
    ],
    single: null,
  };
  const content = panelContent(summary, null);
  assert.equal(content.title, '5 units');
  assert.deepEqual(content.lines.map((line) => [line.key, line.label, line.value, line.bar, line.barKind]), [
    ['group:4', '3 × Rifleman', '240 / 300', 0.8, 'health'],
    ['group:7', '2 × Tank', '1000 / 1000', 1, 'health'],
  ]);
});

test('one harvester: hit points and cargo', () => {
  const summary: SelectionSummary = {
    title: 'Harvester',
    groups: [{ typeIndex: 3, label: 'Harvester', count: 1, hp: 150, maxHp: 300 }],
    single: { hp: 150, maxHp: 300, level: 0, levelName: '', cargo: { carried: 125, capacity: 250 }, construction: null },
  };
  assert.deepEqual(panelContent(summary, null).lines.map((line) => [line.label, line.value, line.bar]), [
    ['Health', '150 / 300', 0.5],
    ['Cargo', '125 / 250', 0.5],
  ]);
});

test('a structure under construction shows its progress', () => {
  const summary: SelectionSummary = {
    title: 'Barracks',
    groups: [{ typeIndex: 1, label: 'Barracks', count: 1, hp: 300, maxHp: 1200 }],
    single: { hp: 300, maxHp: 1200, cargo: null, construction: 0.456 },
  };
  const lines = panelContent(summary, null).lines;
  assert.deepEqual(lines[1], { key: 'construction', label: 'Construction', value: '45%', bar: 0.456, barKind: 'progress' });
});

test('a production structure shows its queue: progress on the first entry, waiting for space', () => {
  const summary: SelectionSummary = {
    title: 'Barracks',
    groups: [{ typeIndex: 1, label: 'Barracks', count: 1, hp: 1200, maxHp: 1200 }],
    single: { hp: 1200, maxHp: 1200, cargo: null, construction: null },
  };
  const queue = { entries: [{ typeIndex: 4, label: 'Rifleman' }, { typeIndex: 5, label: 'Rocket soldier' }], progress: 0.25, waiting: false };
  assert.deepEqual(panelContent(summary, queue).lines.slice(1).map((line) => [line.key, line.label, line.value, line.bar]), [
    ['queue:0', '1. Rifleman', '25%', 0.25],
    ['queue:1', '2. Rocket soldier', 'queued', null],
  ]);
  const waiting = panelContent(summary, { ...queue, progress: 1, waiting: true }).lines[1];
  assert.equal(waiting.value, 'waiting for space');
  const empty = panelContent(summary, { entries: [], progress: 0, waiting: false }).lines[1];
  assert.deepEqual([empty.label, empty.value, empty.bar], ['Queue', 'empty', null]);
});

test('percentages round down, so 100% means done', () => {
  assert.equal(percentText(0), '0%');
  assert.equal(percentText(0.999), '99%');
  assert.equal(percentText(1), '100%');
});

// ---- end screen, messages, players ----

test('the end screen result is seen from the viewer, or names the winner in watch mode', () => {
  assert.equal(endResultKey({ winner: 0, reason: 'elimination' }, 0), 'victory');
  assert.equal(endResultKey({ winner: 1, reason: 'elimination' }, 0), 'defeat');
  assert.equal(endResultKey({ winner: null, reason: 'draw' }, 0), 'draw');
  assert.equal(endResultKey({ winner: null, reason: 'time-limit' }, 0), 'time-limit');
  assert.equal(endResultKey({ winner: 1, reason: 'elimination' }, null), 'winner-1');
  assert.equal(endResultKey({ winner: 0, reason: 'elimination' }, null), 'winner-0');
  assert.equal(endResultKey({ winner: null, reason: 'time-limit' }, null), 'time-limit');
  assert.throws(() => endResultKey({ winner: null, reason: 'elimination' }, 0), /needs a winner/);
});

test('end titles and messages are plain English', () => {
  assert.equal(endTitle('victory'), 'Victory');
  assert.equal(endTitle('defeat'), 'Defeat');
  assert.equal(endTitle('draw'), 'Draw');
  assert.equal(endTitle('time-limit'), 'Time is up: no winner');
  assert.equal(endTitle('winner-0'), 'Blue wins');
  assert.equal(endTitle('winner-1'), 'Red wins');
  assert.equal(noticeText('rejected'), 'Order rejected');
  assert.equal(noticeText('cannot-place'), 'Cannot build here');
});

test('players have names and colours; an unknown player throws', () => {
  assert.equal(playerName(0), 'Blue');
  assert.equal(teamColor(0), '#2f6fe4');
  assert.equal(teamColor(1), '#d8433a');
  assert.notEqual(rememberedColor(1), teamColor(1));
  assert.throws(() => playerName(2), /players 0 to 1, got 2/);
  assert.throws(() => teamColor(-1), /got -1/);
});

// ---- minimap fog ----

test('fog pixels: unseen black, explored half dark, in view clear, +z up', () => {
  // 2 x 2 map; tile (0, 0) is bottom left on the picture.
  const tiles = Uint8Array.from([VISION_UNSEEN, VISION_EXPLORED, VISION_VISIBLE, VISION_UNSEEN]);
  const out = new Uint8ClampedArray(16).fill(7);
  writeFogPixels(tiles, 2, 2, out);
  const alpha = [out[3], out[7], out[11], out[15]];
  // Picture row 0 = tileY 1, picture row 1 = tileY 0.
  assert.deepEqual(alpha, [0, 255, 255, 128]);
  for (let i = 0; i < 16; i += 4) assert.deepEqual([out[i], out[i + 1], out[i + 2]], [0, 0, 0]);
});

test('fog pixels reject wrong sizes and unknown vision values', () => {
  assert.throws(() => writeFogPixels(new Uint8Array(3), 2, 2, new Uint8ClampedArray(16)), /3 tiles for a 2 x 2 map/);
  assert.throws(() => writeFogPixels(new Uint8Array(4), 2, 2, new Uint8ClampedArray(12)), /needs 16/);
  assert.throws(() => writeFogPixels(Uint8Array.from([0, 0, 9, 0]), 2, 2, new Uint8ClampedArray(16)), /unknown vision value 9/);
});
