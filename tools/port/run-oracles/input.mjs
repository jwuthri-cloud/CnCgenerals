// Cases of the part "input" (docs/unity/unity-layer.md, section 7.7): src/web/play/input-rules.ts against
// unity/Assets/Rts/Run/InputRulesModule.cs. The C# twin is dotnet/Rts.Port.Tests/RunInputTest.cs.
//
// Line formats (both sides follow this list). Reals in inputs are String(x); reals in outputs are R(x).
//   ## isClick               isClick <startX> <startY> <endX> <endY> => true|false
//   ## isDoubleClick         isDoubleClick <previous> <current> => true|false; a sample is <timeMs>,<x>,<y>; no previous is ~
//   ## boxBetween            boxBetween <startX> <startY> <endX> <endY> => R(left),R(top),R(right),R(bottom)
//   ## keyOfCode             keyOfCode <code> => <key as a JSON string>
//   ## keyCommand            keyCommand key=<JSON string> code=<code, - when empty> ctrl=<b> meta=<b> alt=<b> repeat=<b> commands=<b> => <command>
//                            <command> is null, hotkey:<letter>, recall-group:<n>, assign-group:<n>, cancel, centre-base, pause, full-screen
//   ## panDirection          panDirection <code, - when empty> => left|right|up|down|null
//   ## edgePan               edgePan <x> <y> <width> <height> => R(across),R(ahead)
//   ## combinePan            combinePan held=<directions joined by +, - when none> edge=<across>,<ahead> => R(across),R(ahead)
//   ## wheelPixels           wheelPixels <deltaY> <deltaMode> => R(pixels) | throws
//   ## firstStructureCentre  snapshot lines of lib/play-lines.mjs (match type indices), then
//                            firstStructureCentre <snapshot name> player=<p> => R(x),R(z) | null | throws
//
// A key text never holds a quote, a backslash or a control character, so the C# test reads the JSON string without
// escapes. keyOfCode is not in input-rules.ts: it is the rule of MatchInput.KeyOfCode, written here once more, so that
// the keys of the section keyCommand are the keys that MatchInput gives the rules.
import { R, Text, bool, sampler } from './lib/format.mjs';
import { snapshotLine } from './lib/play-lines.mjs';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../../../src/data/match-data.ts';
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
} from '../../../src/web/play/input-rules.ts';

export const name = 'input';

const FP_ONE = 1024;

/** The KeyboardEvent.code names of the input reader's table (Rts.Game.InputReader), in its order. */
const CODES = [
  ...Array.from({ length: 26 }, (_, i) => `Key${String.fromCharCode(65 + i)}`),
  ...Array.from({ length: 10 }, (_, i) => `Digit${i}`),
  'Space', 'Enter', 'Tab', 'Escape', 'Backspace',
  'Backquote', 'Quote', 'Semicolon', 'Comma', 'Period', 'Slash', 'Backslash',
  'BracketLeft', 'BracketRight', 'Minus', 'Equal',
  'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown',
  'ShiftLeft', 'ShiftRight', 'ControlLeft', 'ControlRight', 'AltLeft', 'AltRight',
  'MetaLeft', 'MetaRight', 'ContextMenu',
  'PageUp', 'PageDown', 'Home', 'End', 'Insert', 'Delete',
  'CapsLock', 'NumLock', 'ScrollLock', 'PrintScreen', 'Pause',
  ...Array.from({ length: 10 }, (_, i) => `Numpad${i}`),
  'NumpadEnter', 'NumpadDivide', 'NumpadMultiply', 'NumpadEqual',
  'NumpadAdd', 'NumpadSubtract', 'NumpadDecimal',
  ...Array.from({ length: 12 }, (_, i) => `F${i + 1}`),
];

/** MatchInput.KeyOfCode: KeyboardEvent.key on a US layout, from the code. */
function keyOfCode(code) {
  if (code.length === 4 && code.startsWith('Key') && code[3] >= 'A' && code[3] <= 'Z') return code[3].toLowerCase();
  if (code.length === 6 && code.startsWith('Digit') && code[5] >= '0' && code[5] <= '9') return code[5];
  if (code === 'Space') return ' ';
  return code;
}

/** A key as a JSON string; the C# test reads it without escapes. */
function keyText(key) {
  if (/["\\\u0000-\u001f]/.test(key)) throw new Error(`input oracle: the key ${JSON.stringify(key)} needs an escape`);
  return JSON.stringify(key);
}

function codeText(code) {
  if (code === '-' || code.includes(' ')) throw new Error(`input oracle: the code "${code}" cannot be written`);
  return code === '' ? '-' : code;
}

function commandText(command) {
  if (command === null) return 'null';
  if (command.kind === 'hotkey') return `hotkey:${command.letter}`;
  if (command.kind === 'recall-group' || command.kind === 'assign-group') return `${command.kind}:${command.group}`;
  return command.kind;
}

function sampleText(sample) {
  return sample === null ? '~' : `${String(sample.timeMs)},${String(sample.x)},${String(sample.y)}`;
}

function panText(pan) {
  return `${R(pan.across)},${R(pan.ahead)}`;
}

function clickCases(t, s) {
  t.section('isClick');
  const run = (sx, sy, ex, ey) => t.run(`isClick ${String(sx)} ${String(sy)} ${String(ex)} ${String(ey)}`, () => bool(isClick(sx, sy, ex, ey)));
  // test/play-ui.test.ts:84-89
  run(100, 100, 100, 100);
  run(100, 100, 104, 100);
  run(100, 100, 100, 96);
  run(100, 100, 103, 102);
  run(100, 100, 105, 100);
  run(100, 100, 103, 103);
  run(0, 0, 2.83, 2.83);
  run(0, 0, -4, 0);
  run(0, 0, 0, 4.0000001);
  for (let k = 0; k < 40; k++) {
    const sx = s.real(0, 1920, 7680);
    const sy = s.real(0, 1080, 4320);
    run(sx, sy, sx + s.real(-6, 6, 48), sy + s.real(-6, 6, 48));
  }
}

function doubleClickCases(t) {
  t.section('isDoubleClick');
  const run = (previous, current) => t.run(`isDoubleClick ${sampleText(previous)} ${sampleText(current)}`, () => bool(isDoubleClick(previous, current)));
  // test/play-ui.test.ts:93-99
  const first = { timeMs: 1000, x: 50, y: 50 };
  run(null, first);
  run(first, { timeMs: 1300, x: 50, y: 50 });
  run(first, { timeMs: 1301, x: 50, y: 50 });
  run(first, { timeMs: 1100, x: 56, y: 50 });
  run(first, { timeMs: 1100, x: 55, y: 55 });
  run(first, { timeMs: 900, x: 50, y: 50 });
  run(first, { timeMs: 1000, x: 50, y: 50 });
  run(first, { timeMs: 999.5, x: 50, y: 50 });
  run(first, { timeMs: 1100, x: 53.6, y: 54.8 });
  run({ timeMs: 0, x: 0, y: 0 }, { timeMs: 300, x: 3.6, y: 4.8 });
  run({ timeMs: 0, x: 0, y: 0 }, { timeMs: 300, x: -6, y: 0 });
  run({ timeMs: 0, x: 0, y: 0 }, { timeMs: 300.25, x: 0, y: 0 });
  // Just beyond the space slop of 6 on each axis: a slop of 6.5 would call these double clicks.
  run(first, { timeMs: 1100, x: 56.000001, y: 50 });
  run(first, { timeMs: 1100, x: 50, y: 43.999999 });
}

function boxCases(t) {
  t.section('boxBetween');
  const run = (sx, sy, ex, ey) =>
    t.run(`boxBetween ${String(sx)} ${String(sy)} ${String(ex)} ${String(ey)}`, () => {
      const box = boxBetween(sx, sy, ex, ey);
      return `${R(box.left)},${R(box.top)},${R(box.right)},${R(box.bottom)}`;
    });
  // test/play-ui.test.ts:103-104
  run(30, 40, 10, 90);
  run(10, 90, 30, 40);
  run(30, 40, 10.25, 90);
  run(7, 7, 7, 7);
  run(-20, 5, -3.5, -40);
  run(1900.5, -2, -12, 1100);
}

function keyOfCodeCases(t) {
  t.section('keyOfCode');
  for (const code of [...CODES, 'Key', 'KeyAB', 'Keya', 'Digit', 'Digit10', 'Numpad5']) {
    t.run(`keyOfCode ${codeText(code)}`, () => keyText(keyOfCode(code)));
  }
}

function keyCommandCases(t) {
  t.section('keyCommand');
  const run = (fields, commands) => {
    const input = { key: '', code: '', ctrlKey: false, metaKey: false, altKey: false, repeat: false, ...fields };
    t.run(
      `keyCommand key=${keyText(input.key)} code=${codeText(input.code)} ctrl=${bool(input.ctrlKey)} meta=${bool(input.metaKey)}` +
        ` alt=${bool(input.altKey)} repeat=${bool(input.repeat)} commands=${bool(commands)}`,
      () => commandText(keyCommand(input, commands)),
    );
  };
  // test/play-ui.test.ts:109-155
  run({ key: 'a', code: 'KeyA' }, true);
  run({ key: 's', code: 'KeyS' }, true);
  for (const letter of ['z', 'x', 'c', 'v', 'b', 'n']) run({ key: letter }, true);
  run({ key: 'Escape', code: 'Escape' }, true);
  run({ key: 'h', code: 'KeyH' }, true);
  run({ key: ' ', code: 'Space' }, true);
  run({ key: 'p', code: 'KeyP' }, true);
  run({ key: 'f', code: 'KeyF' }, true);
  run({ key: 'q', code: 'KeyQ' }, true);
  run({ key: 'A', code: 'KeyA' }, true);
  run({ key: '3', code: 'Digit3' }, true);
  run({ key: '9', code: 'Digit9', ctrlKey: true }, true);
  run({ key: '1', code: 'Digit1', metaKey: true }, true);
  run({ key: '0', code: 'Digit0' }, true);
  run({ key: '2', code: 'Digit2', altKey: true }, true);
  for (const modifier of [{ ctrlKey: true }, { metaKey: true }, { altKey: true }]) {
    run({ key: 'a', code: 'KeyA', ...modifier }, true);
    run({ key: 'p', code: 'KeyP', ...modifier }, true);
    run({ key: 'Escape', code: 'Escape', ...modifier }, true);
  }
  run({ key: 'z', repeat: true }, true);
  run({ key: 'p', code: 'KeyP', repeat: true }, true);
  run({ key: '4', code: 'Digit4', repeat: true }, true);
  run({ key: 'p', code: 'KeyP' }, false);
  run({ key: 'f', code: 'KeyF' }, false);
  for (const fields of [{ key: 'a' }, { key: 'z' }, { key: 'Escape' }, { key: 'h' }, { key: '1', code: 'Digit1' }, { key: '1', code: 'Digit1', ctrlKey: true }]) {
    run(fields, false);
  }
  // Every code of the reader's table with the key that MatchInput derives from it.
  for (const commands of [true, false]) {
    for (const code of CODES) {
      const key = keyOfCode(code);
      run({ key, code }, commands);
      run({ key, code, ctrlKey: true }, commands);
      run({ key, code, metaKey: true }, commands);
      run({ key, code, altKey: true }, commands);
      run({ key, code, repeat: true }, commands);
      if (key.length === 1 && key.toUpperCase() !== key) run({ key: key.toUpperCase(), code }, commands);
    }
  }
}

function panDirectionCases(t) {
  t.section('panDirection');
  for (const code of ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'KeyW', 'Arrowleft', 'Left', '']) {
    t.run(`panDirection ${codeText(code)}`, () => String(panDirection(code)));
  }
}

function edgePanCases(t) {
  t.section('edgePan');
  const run = (x, y, width, height) => t.run(`edgePan ${String(x)} ${String(y)} ${String(width)} ${String(height)}`, () => panText(edgePan(x, y, width, height)));
  // test/play-ui.test.ts:168-175
  run(500, 400, 1000, 800);
  run(11, 400, 1000, 800);
  run(12, 400, 1000, 800);
  run(988, 400, 1000, 800);
  run(987, 400, 1000, 800);
  run(500, 0, 1000, 800);
  run(500, 799, 1000, 800);
  run(0, 0, 1000, 800);
  run(11.5, 1068, 1920, 1080);
  for (const x of [11.999, 12, 1907.999, 1908]) run(x, 540, 1920, 1080);
  for (const y of [11.999, 12, 1067.999, 1068]) run(960, y, 1920, 1080);
  run(-30, 2000, 1920, 1080);
  run(1919.5, 1079.5, 1920, 1080);
  // A screen narrower than two edge bands: the left and top tests come first.
  run(10, 10, 20, 20);
  run(15, 15, 20, 20);
}

function combinePanCases(t) {
  t.section('combinePan');
  const run = (directions, edge) =>
    t.run(`combinePan held=${directions.length === 0 ? '-' : directions.join('+')} edge=${String(edge.across)},${String(edge.ahead)}`, () =>
      panText(combinePan(new Set(directions), edge)),
    );
  // test/play-ui.test.ts:180-184
  run([], { across: 0, ahead: 0 });
  run(['right', 'up'], { across: 0, ahead: 0 });
  run(['left', 'right'], { across: 0, ahead: 0 });
  run(['right'], { across: 1, ahead: -1 });
  run(['left', 'down'], { across: 1, ahead: 1 });
  const all = ['left', 'right', 'up', 'down'];
  for (const edge of [{ across: 0, ahead: 0 }, { across: 1, ahead: -1 }, { across: -1, ahead: 1 }]) {
    for (let mask = 0; mask < 16; mask++) run(all.filter((_, i) => (mask & (1 << i)) !== 0), edge);
  }
}

function wheelCases(t) {
  t.section('wheelPixels');
  const run = (deltaY, deltaMode) => t.run(`wheelPixels ${String(deltaY)} ${String(deltaMode)}`, () => R(wheelPixels(deltaY, deltaMode)));
  // test/play-ui.test.ts:188-191
  run(53, 0);
  run(-3, 1);
  run(1, 2);
  run(1, 7);
  run(0.5, 0);
  run(-120, 0);
  run(2, 2);
  run(-0.25, 1);
  run(1, -1);
  run(1, 3);
}

function centreCases(t) {
  t.section('firstStructureCentre');
  const HQ = matchTypeIndex('usa_headquarters');
  const BARRACKS = matchTypeIndex('usa_training_ground');
  const RIFLE = matchTypeIndex('usa_rifleman');
  const snapshots = {};
  const define = (snapshotName, entities) => {
    snapshots[snapshotName] = snapshotLine(t, snapshotName, { entities });
  };
  const run = (snapshotName, player) =>
    t.run(`firstStructureCentre ${snapshotName} player=${player}`, () => {
      const centre = firstStructureCentre(snapshots[snapshotName], player, MATCH_UNIT_TYPES);
      return centre === null ? 'null' : `${R(centre.x)},${R(centre.z)}`;
    });
  // test/play-ui.test.ts:196-210, with the match types.
  define('base', [
    { id: 2, typeIndex: RIFLE, owner: 0, x: FP_ONE, y: FP_ONE },
    { id: 5, typeIndex: BARRACKS, owner: 1, x: 40 * FP_ONE, y: 40 * FP_ONE },
    { id: 7, typeIndex: BARRACKS, owner: 0, x: 10 * FP_ONE + 512, y: 20 * FP_ONE },
    { id: 9, typeIndex: HQ, owner: 0, x: 30 * FP_ONE, y: 30 * FP_ONE },
  ]);
  run('base', 0);
  run('base', 1);
  run('base', 2);
  define('nobase', [{ id: 2, typeIndex: RIFLE, owner: 0, x: FP_ONE, y: FP_ONE }]);
  run('nobase', 0);
  run('nobase', 1);
  define('badtype', [{ id: 2, typeIndex: MATCH_UNIT_TYPES.length, owner: 0, x: FP_ONE, y: FP_ONE }]);
  run('badtype', 0);
  run('badtype', 1);
  define('badother', [
    { id: 1, typeIndex: 200, owner: 1, x: FP_ONE, y: FP_ONE },
    { id: 3, typeIndex: HQ, owner: 0, x: 12 * FP_ONE + 3, y: 7 * FP_ONE + 1000 },
  ]);
  run('badother', 0);
  run('badother', 1);
  define('empty', []);
  run('empty', 0);
}

export function write() {
  const t = new Text();
  const s = sampler(0x1a9c0de5);
  clickCases(t, s);
  doubleClickCases(t);
  boxCases(t);
  keyOfCodeCases(t);
  keyCommandCases(t);
  panDirectionCases(t);
  edgePanCases(t);
  combinePanCases(t);
  wheelCases(t);
  centreCases(t);
  return t.toString();
}
