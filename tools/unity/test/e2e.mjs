// The end-to-end test of the test round (tools/unity/run.mjs) with a stand-in for the Unity editor
// (tools/unity/test/fake-editor.mjs). It proves nothing about Unity. It shows that the round runs from start to
// end: it starts the editor once per step, reads what the editor wrote, writes the report, and pushes it.
//
// Usage:
//   node tools/unity/test/e2e.mjs [--keep] [--only <scenario,...>]
//
// The test works in a temporary folder and never touches this checkout or its remote:
// 1. It clones the current commit (git clone --local) and copies in the working copies of the tool and its test,
//    so that the test runs the code as it is now. It commits them in the clone when they differ.
// 2. For each scenario of the stand-in it makes a fresh clone and runs "node tools/unity/run.mjs --unity <editor>"
//    there, then checks the exit code and the report.
// 3. For the push it makes a bare repository as "origin" of a clone, and runs "node tools/unity/run.mjs --push"
//    only when origin is that bare repository.
// 4. For the signal it starts a round whose editor hangs, sends the round a SIGHUP as a closed terminal window
//    does, and checks that no editor is left.
// 5. For the work tree it runs rounds in clones with files that differ from the commit, with files and commits that
//    change while the round runs, and in places where git gives no answer, and checks what the report says of each.
// It prints one line per check and exits with 1 when a check fails. It removes the temporary folder at the end,
// unless --keep is given. It runs on macOS and Linux: the editor program is a shell script that starts the stand-in.

import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { classifyPath, editorExecutable } from '../run.mjs';

const SOURCE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
/** The files of the working tree that the test runs: the tool, its PNG reader, the stand-in and this test. */
const TOOL_FILES = ['tools/unity/run.mjs', 'tools/lib/png.mjs', 'tools/unity/test/fake-editor.mjs', 'tools/unity/test/e2e.mjs'];
const EDITOR_VERSION = '6000.3.0f1';
const ALL_STEPS = ['open', 'setup', 'tests', 'models', 'shot', 'match', 'playtests'];
const REPORT_BRANCH = 'unity-report';
const MATCH_SCENE = 'Assets/Rts/Generated/Scenes/Match.unity';
const IDENTITY = [['user.name', 'test'], ['user.email', 'test@example.invalid']];

let failures = 0;

function check(scope, name, ok, detail = '') {
  if (ok) console.log(`pass  ${scope}: ${name}`);
  else {
    failures++;
    console.log(`FAIL  ${scope}: ${name}${detail === '' ? '' : ` (${detail})`}`);
  }
  return ok;
}

function git(cwd, args, { allowFail = false } = {}) {
  const result = spawnSync('git', args, { cwd, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (result.error) throw new Error(`git ${args[0]} did not start: ${result.error.message}`);
  if (result.status !== 0 && !allowFail) throw new Error(`git ${args.join(' ')} failed in ${cwd}:\n${result.stderr.trim()}`);
  return result.stdout.trim();
}

/** A clone with the neutral identity of the test. */
function cloneInto(from, to, extra = []) {
  git(path.dirname(to), ['clone', '--quiet', '--local', ...extra, from, to]);
  if (!extra.includes('--bare')) for (const [key, value] of IDENTITY) git(to, ['config', key, value]);
  return to;
}

/** The first clone: the current commit, with the working copies of the tool committed on top when they differ. */
function makeSeed(temp) {
  const seed = cloneInto(SOURCE, path.join(temp, 'seed'));
  for (const file of TOOL_FILES) {
    fs.mkdirSync(path.dirname(path.join(seed, file)), { recursive: true });
    fs.copyFileSync(path.join(SOURCE, file), path.join(seed, file));
  }
  git(seed, ['add', '--', ...TOOL_FILES]);
  const changed = git(seed, ['diff', '--cached', '--name-only']);
  if (changed !== '') {
    git(seed, ['commit', '--quiet', '-m', 'End-to-end test: the working copies of the tool and its test']);
    console.log(`note  the clone runs the working copies of: ${changed.split('\n').join(', ')}`);
  }
  return seed;
}

/**
 * The editor programs: shell scripts that start the stand-in. `hub` is a Hub version folder with the editor at its
 * place, so the version shows in the path. `plain` is a program whose path names no version.
 */
function makeEditors(temp, seed) {
  const fake = path.join(seed, 'tools', 'unity', 'test', 'fake-editor.mjs');
  const script = `#!/bin/sh\nexec ${JSON.stringify(process.execPath)} ${JSON.stringify(fake)} "$@"\n`;
  const hub = path.join(temp, 'editors', EDITOR_VERSION);
  const plain = path.join(temp, 'editor-without-version', 'Unity');
  for (const program of [editorExecutable(hub, process.platform), plain]) {
    fs.mkdirSync(path.dirname(program), { recursive: true });
    fs.writeFileSync(program, script, { mode: 0o755 });
  }
  return { hub, plain };
}

function runTool(clone, args, env = {}) {
  const result = spawnSync(process.execPath, ['tools/unity/run.mjs', ...args], {
    cwd: clone,
    encoding: 'utf8',
    env: { ...process.env, ...env },
    timeout: 10 * 60_000,
  });
  if (result.error) throw new Error(`run.mjs did not start: ${result.error.message}`);
  return { code: result.status, out: `${result.stdout}${result.stderr}` };
}

/** The private texts of this machine, read at run time: the home folder, the user name, the host name. */
function privateTexts(extraFolders) {
  const folders = [os.homedir(), ...extraFolders];
  for (const folder of [...folders]) {
    try {
      folders.push(fs.realpathSync(folder));
    } catch {
      // A folder that does not exist cannot be in the report.
    }
  }
  const names = [os.userInfo().username, process.env.USER, process.env.LOGNAME].filter((name) => typeof name === 'string' && name !== '');
  const host = os.hostname();
  const hosts = [host, host.split('.')[0]].filter((name) => name !== '' && name.toLowerCase() !== 'localhost');
  const word = (text) => new RegExp(`(?<![A-Za-z0-9])${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![A-Za-z0-9])`, 'i');
  return [
    ...[...new Set(folders)].map((folder) => ({ label: 'a private folder', test: (text) => text.includes(folder) || text.includes(JSON.stringify(folder).slice(1, -1)) })),
    ...[...new Set(names)].map((name) => ({ label: 'the user name', test: (text) => word(name).test(text.replace(/<(?:repo|home|user|host)>|&lt;(?:repo|home|user|host)&gt;/g, ' ')) })),
    ...[...new Set(hosts)].map((name) => ({ label: 'the host name', test: (text) => word(name).test(text) })),
  ];
}

function readReport(clone) {
  const folder = path.join(clone, 'unity', 'Report');
  const jsonFile = path.join(folder, 'report.json');
  const mdFile = path.join(folder, 'report.md');
  if (!fs.existsSync(jsonFile) || !fs.existsSync(mdFile)) return null;
  return { json: JSON.parse(fs.readFileSync(jsonFile, 'utf8')), jsonText: fs.readFileSync(jsonFile, 'utf8'), md: fs.readFileSync(mdFile, 'utf8') };
}

/** The checks that every round shares: the exit code, the step results, the editor, the pictures, no private text. */
function checkRound(scope, clone, run, expected) {
  check(scope, `exit code ${expected.exitCode}`, run.code === expected.exitCode, `got ${run.code}; output:\n${run.out}`);
  const report = readReport(clone);
  if (!check(scope, 'report.md and report.json written', report !== null)) return null;
  const { json, md } = report;
  check(scope, `result ${expected.result}`, json.result === expected.result, json.result);
  for (const [step, status] of Object.entries(expected.steps)) {
    const row = json.steps.find((item) => item.name === step);
    check(scope, `step ${step}: ${status}`, row !== undefined && row.status === status, row === undefined ? 'missing' : `${row.status}: ${row.summary}`);
    if (row !== undefined) check(scope, `report.md row of ${step}`, md.includes(`| ${step} | ${status} |`));
  }
  check(scope, `editor version ${EDITOR_VERSION}`, json.editorVersion === EDITOR_VERSION && md.includes(`- Editor: ${EDITOR_VERSION}`), json.editorVersion);
  for (const picture of json.pictures) {
    const good = picture.width === 1920 && picture.height === 1080 && picture.colours > 1000;
    check(scope, `picture ${picture.file}: 1920 x 1080, more than 1,000 colours`, good, JSON.stringify(picture));
    check(scope, `picture ${picture.file} listed in report.md`, md.includes(`\`${picture.file}\`: ${picture.width} x ${picture.height} pixels, ${picture.colours} colours`));
  }
  if (expected.pictures !== undefined) {
    const files = json.pictures.map((picture) => picture.file);
    check(scope, `pictures ${expected.pictures.join(', ') || 'none'}`, JSON.stringify(files) === JSON.stringify(expected.pictures), files.join(', '));
  }
  const commit = expected.commit === undefined ? git(clone, ['rev-parse', '--short', 'HEAD']) : expected.commit;
  check(scope, `the commit of the report: ${commit === '' ? 'not known' : 'the commit of the clone'}`, json.commit === commit && md.includes(`- Commit: ${commit === '' ? 'unknown' : commit}\n`), json.commit);
  if (expected.workTree === undefined) {
    // A round in a new clone: the stand-in leaves only new files that Unity makes, and those do not count.
    check(scope, 'work tree: nothing differs from the commit, at the start and while the round ran', JSON.stringify(json.workTree) === CLEAN_TREE, JSON.stringify(json.workTree));
    check(scope, 'report.md says that the work tree is the same as the commit', md.includes('- Work tree at the start of the round: the same as the commit (a new file of a kind that Unity writes is not counted).\n'
      + '- While the round ran: no change of the commit or of a file that the round reads.\n') && !md.includes('## Files that the round reads'));
    check(scope, 'the round prints no line about the work tree', !/differ from the commit|changed while the round ran|gave no answer/.test(run.out));
  }
  const leaks = privateTexts([clone, SOURCE]).filter((rule) => rule.test(report.jsonText) || rule.test(md)).map((rule) => rule.label);
  check(scope, 'no private text in the report', leaks.length === 0, [...new Set(leaks)].join(', '));
  return json;
}

const stepRow = (json, name) => json.steps.find((step) => step.name === name);

// ---------------------------------------------------------------------------------------------------------------
// The scenarios of the round
// ---------------------------------------------------------------------------------------------------------------

const PASS_PICTURES = ['model-row.png', 'play/watch-start.png', 'play/watch-end.png', 'play/scripted-tick-000000.png',
  'play/scripted-tick-000300.png', 'play/scripted-tick-000900.png', 'play/scripted-end.png', 'play/projection.png'];
const allPass = Object.fromEntries(ALL_STEPS.map((step) => [step, 'pass']));

const SCENARIOS = [
  {
    name: 'pass',
    expected: { exitCode: 0, result: 'pass', steps: allPass, pictures: PASS_PICTURES },
    checks(scope, json, md) {
      check(scope, 'edit-mode tests counted, none failed', json.tests.total > 0 && json.tests.failed === 0 && json.tests.passed > 0, JSON.stringify(json.tests));
      check(scope, 'play-mode tests: 3 passed', json.playTests.passed === 3 && json.playTests.failed === 0, JSON.stringify(json.playTests));
      check(scope, 'models: 8 rows, all ok, none a box', json.models.length === 8 && json.models.every((row) => row.ok && !row.box), JSON.stringify(json.models));
      check(scope, 'match assets: 9 materials, the match scene first', json.matchAssets.materials.length === 9 && json.matchAssets.firstBuildScene === MATCH_SCENE);
      check(scope, 'watched match: Unity and the oracle agree', json.match.watch.ok === true && json.match.watch.result.finalHash === json.match.watch.expected.finalHash);
      // The oracle row of seed 4. Milestone-1 slice 2 changed it on purpose (the 5 x 5 damage table and target flags;
      // it was 0 | elimination | 7183 | 1764136411), slice 3 (1 | elimination | 7501 | 2388238927), slice 4 (power),
      // slice 5 (0 | elimination | 12830 | 318444209), slice 6 (1 | elimination | 10168 | 1454028605), slice 7
      // (1 | elimination | 8987 | 1934906261), slice 10
      // (1 | elimination | 10900 | 1107208871) and slice 8 (aircraft): docs/unity/round-log.md.
      // Slice 9 (player rank and rank powers) changed it again; it was 0 | elimination | 39395 | 1746421247.
      check(scope, 'report.md: the oracle row', /\| Oracle \| 1 \| elimination \| 18467 \| 1939320688 \|/.test(md));
      check(scope, 'scripted match: 3 pictures in its table', (md.match(/\| \d+ \| \d+ \| `play\/scripted-tick-/g) ?? []).length === 3);
      check(scope, 'no compiler error', json.compilerErrors.length === 0);
    },
  },
  {
    name: 'compile-error',
    // The editor path names no version: the report must take it from the editor log.
    editor: 'plain',
    expected: {
      exitCode: 1, result: 'fail', pictures: [],
      steps: { open: 'fail', ...Object.fromEntries(ALL_STEPS.slice(1).map((step) => [step, 'skipped'])) },
    },
    checks(scope, json, md) {
      const errors = json.compilerErrors;
      check(scope, 'two compiler errors with file, line and code', errors.length === 2
        && errors[0].file === 'Assets/Rts/Game/UnitVisual.cs' && errors[0].line === 42 && errors[0].column === 17 && errors[0].code === 'CS0103'
        && errors[1].file === 'Assets/Rts/Editor/Shots.cs' && errors[1].code === 'CS0246', JSON.stringify(errors));
      check(scope, 'report.md names the first error', md.includes('`Assets/Rts/Game/UnitVisual.cs` line 42, column 17: CS0103'));
      check(scope, 'log lines of open hold the compiler error', stepRow(json, 'open').errorLines.some((line) => line.includes('error CS0103')));
    },
  },
  {
    name: 'edit-test-fails',
    expected: { exitCode: 1, result: 'fail', steps: { ...allPass, tests: 'fail' }, pictures: PASS_PICTURES },
    checks(scope, json, md) {
      const failure = json.tests.failures[0];
      check(scope, 'one failed edit-mode test with its full name', json.tests.failed === 1 && json.tests.failures.length === 1
        && failure.name === 'Rts.Tests.ManifestTests.RealListsNameFilesThatExist', JSON.stringify(json.tests.failures));
      check(scope, 'its message, as Assert.Fail wrote it', failure !== undefined && failure.message.startsWith('expected every model file to exist; faults:\nmodel '), failure?.message);
      check(scope, 'report.md names the test and gives its message on one line', md.includes('`Rts.Tests.ManifestTests.RealListsNameFilesThatExist`: `expected every model file to exist; faults: model '));
      check(scope, 'step summary: 1 of N failed', /^1 of \d+ test\(s\) failed/.test(stepRow(json, 'tests').summary), stepRow(json, 'tests').summary);
    },
  },
  {
    name: 'model-box',
    expected: { exitCode: 1, result: 'fail', steps: { ...allPass, models: 'fail' }, pictures: PASS_PICTURES },
    checks(scope, json, md) {
      const box = json.models.find((row) => !row.ok);
      check(scope, 'one model failed and is a box', json.models.filter((row) => !row.ok).length === 1 && box.box === true
        && box.error.startsWith('model "'), JSON.stringify(box));
      const summary = stepRow(json, 'models').summary;
      check(scope, 'the step summary names the type and the step error', summary.includes(`${box?.typeId}: model "`) && summary.includes('models failed'), summary);
      const side = box?.sizeX?.toFixed(3);
      check(scope, 'report.md row of the box: 12 triangles, a cube of the size of its type', box?.sizeY === box?.sizeX && box?.sizeZ === box?.sizeX
        && md.includes(`| ${box?.typeId} | ${box?.modelId} | fail | 12 | ${side}, ${side}, ${side} |`), JSON.stringify(box));
    },
  },
  {
    name: 'play-test-fails',
    expected: {
      exitCode: 1, result: 'fail', steps: { ...allPass, playtests: 'fail' },
      pictures: PASS_PICTURES.filter((file) => file !== 'play/scripted-tick-000900.png'),
    },
    checks(scope, json, md) {
      const failure = json.playTests.failures[0];
      check(scope, 'the scripted test failed in the result file', json.playTests.failed === 1
        && failure.name === 'Rts.Tests.Play.PlayMatchTests.ScriptedMatchOfAPersonPlays' && failure.message.startsWith('scripted: step build-button'), JSON.stringify(json.playTests));
      check(scope, 'its states file: not ok, with the fault', json.match.scripted.ok === false && json.match.scripted.fault.startsWith('step build-button'));
      check(scope, 'the step summary gives the fault', stepRow(json, 'playtests').summary.includes('scripted: step build-button'));
      check(scope, 'report.md: result and fault of the scripted match', md.includes('### Scripted match\n\nResult: fail. Fault: step build-button'));
      check(scope, 'the other play-mode tests passed', json.match.watch.ok === true && json.match.projection.ok === true);
    },
  },
  {
    name: 'play-test-stopped',
    expected: {
      exitCode: 1, result: 'fail', steps: { ...allPass, playtests: 'fail' },
      pictures: PASS_PICTURES.filter((file) => file !== 'play/watch-end.png'),
    },
    checks(scope, json, md) {
      const failure = json.playTests.failures[0];
      check(scope, 'the watched test failed at its time limit', json.playTests.failed === 1
        && failure.name === 'Rts.Tests.Play.PlayMatchTests.WatchedMatchEndsAsTheOracleSays' && failure.message.includes('Timeout'), JSON.stringify(json.playTests));
      check(scope, 'its states file: stopped by the framework', json.match.watch.ok === false && json.match.watch.fault.startsWith('the test framework stopped the test'));
      check(scope, 'report.md: the watched match without a result', md.includes('### Watched match\n\nResult: fail.') && md.includes('| Unity | ? | ? | ? | ? |'));
    },
  },
  {
    name: 'hang',
    args: ['--steps', 'open,setup,tests', '--timeout', '0.05'],
    expected: {
      exitCode: 1, result: 'fail', pictures: [],
      steps: { open: 'pass', setup: 'fail', tests: 'pass', models: 'not run', shot: 'not run', match: 'not run', playtests: 'not run' },
    },
    checks(scope, json, md, clone, pids) {
      const setup = stepRow(json, 'setup');
      check(scope, 'setup stopped at the time limit', setup.timedOut === true && setup.summary.startsWith('stopped at the time limit'), JSON.stringify(setup));
      check(scope, 'setup ran about 3 s, not its default 20 min', setup.seconds !== null && setup.seconds < 30, String(setup.seconds));
      check(scope, 'the last lines of the log of setup show where it waited', setup.lastLines.at(-1)?.includes('waiting for the package manager'), JSON.stringify(setup.lastLines));
      check(scope, 'report.md gives the last lines of setup', md.includes('### setup\n\nError lines:') && md.includes('Last lines of the log:'));
      const alive = pids.filter((pid) => {
        try {
          process.kill(pid, 0);
          return true;
        } catch {
          return false;
        }
      });
      check(scope, `no editor process is left (${pids.length} started)`, pids.length === 3 && alive.length === 0, `alive: ${alive.join(', ')}`);
    },
  },
  {
    name: 'exit-no-file',
    expected: { exitCode: 1, result: 'fail', steps: { ...allPass, match: 'fail', playtests: 'fail' }, pictures: ['model-row.png'] },
    checks(scope, json, md) {
      const match = stepRow(json, 'match');
      check(scope, 'match: no step file, exit code 1', match.summary.includes('no step file') && match.summary.includes('exit code 1') && match.exitCode === 1, match.summary);
      check(scope, 'the last lines of the log of match hold the crash', match.lastLines.includes('Received signal SIGSEGV') && match.lastLines.at(-1) === 'Crash!!!', JSON.stringify(match.lastLines));
      check(scope, 'the play-mode tests fail without the match assets', json.playTests.failed === 3, JSON.stringify(json.playTests));
      const fault = json.match.watch.fault;
      check(scope, 'the states file keeps the whole exception, with the project folder replaced', fault.includes('MatchBoot could not start the match')
        && fault.includes('in <repo>/unity/Assets/Rts/Game/MatchResources.cs:') && fault.includes('\n'), fault);
      check(scope, 'the step summary gives the first line of each fault', /(?:^|; )watch: the test threw [^;]*MatchBoot could not start the match/.test(stepRow(json, 'playtests').summary)
        && !stepRow(json, 'playtests').summary.includes('\n') && !stepRow(json, 'playtests').summary.includes('MatchResources.cs:'), stepRow(json, 'playtests').summary);
      check(scope, 'the failure messages of the result file have the project folder replaced', json.playTests.failures.every((item) => item.message.includes('<repo>/unity/Assets/Rts/')), JSON.stringify(json.playTests.failures));
    },
  },
  {
    name: 'private',
    expected: { exitCode: 1, result: 'fail', steps: { ...allPass, setup: 'fail' }, pictures: PASS_PICTURES },
    checks(scope, json, md) {
      const setup = stepRow(json, 'setup');
      check(scope, 'the step error names <home>', setup.summary.includes('Sharing violation on path <home>/Library/Unity'), setup.summary);
      check(scope, 'the error lines name <user> and <host>', setup.errorLines.some((line) => line.includes('licensing client of <user> on <host>')), JSON.stringify(setup.errorLines));
      check(scope, 'report.md writes the tokens as text', md.includes('&lt;home&gt;/Library/Unity') || md.includes('<home>/Library/Unity'));
      const lines = setup.errorLines.join('\n');
      check(scope, 'an e-mail address, a machine id and an IP address are replaced', lines.includes('no entitlement for <email> (Machine Id: <id>)')
        && lines.includes('[IP] <ip> [Port] 55504'), lines);
      check(scope, 'none of the three is in report.md or report.json', !/example\.org|QxXa8b3kLmN0pQ9z|192\.168\.1\.23/.test(`${md}${JSON.stringify(json)}`));
    },
  },
];

function runScenario(temp, seed, editors, scenario, index) {
  // A neutral folder name: the name of a scenario (compile-error) would put the word "error" into every path.
  const clone = cloneInto(seed, path.join(temp, `round-${index + 1}`));
  const editor = editors[scenario.editor ?? 'hub'];
  const pidFile = path.join(temp, `pids-${scenario.name}.txt`);
  const run = runTool(clone, ['--unity', editor, ...(scenario.args ?? [])], {
    FAKE_EDITOR_SCENARIO: scenario.name, FAKE_EDITOR_VERSION: EDITOR_VERSION, FAKE_EDITOR_PID_FILE: pidFile,
  });
  const scope = scenario.name;
  const json = checkRound(scope, clone, run, scenario.expected);
  if (json === null) return;
  const pids = fs.existsSync(pidFile) ? fs.readFileSync(pidFile, 'utf8').split('\n').filter((line) => line !== '').map(Number) : [];
  scenario.checks(scope, json, readReport(clone).md, clone, pids);
}

// ---------------------------------------------------------------------------------------------------------------
// The work tree
// ---------------------------------------------------------------------------------------------------------------

const WORK_TREE_SECTION = '## Files that the round reads and that are not as in the commit';
const OTHERS_NOTE = '(the round does not read them, and the report does not name them).';
const CLEAN_TREE = '{"notCommitted":{"count":0,"paths":[],"others":0},"duringRound":{"commit":false,"count":0,"paths":[],"others":0}}';
const NOTICE_OF_A_CHANGE = 'The commit or a file that the round reads changed while the round ran: its steps may have run different files. The report says so.';

/** The report must say which files a round ran: what differed from the commit at its start, and what moved while it ran. */
function testWorkTree(temp, seed, editors) {
  const scope = 'work-tree';
  const clone = cloneInto(seed, path.join(temp, 'work-tree'));
  const env = { FAKE_EDITOR_SCENARIO: 'pass', FAKE_EDITOR_VERSION: EDITOR_VERSION };
  const tracked = git(clone, ['ls-files', '--', 'unity/Assets/Rts/Game']).split('\n').filter((name) => name.endsWith('.cs')).sort();
  if (!check(scope, 'the clone has three C# files of the display driver to change', tracked.length >= 3, String(tracked.length))) return;
  const [first, second, third] = tracked;
  const newFile = 'unity/Assets/Rts/Game/NewFolderOfTheTest/NotCommittedYet.cs';
  const manifest = 'unity/Packages/manifest.json';
  const tool = 'tools/unity/run.mjs';
  const oracle = 'dotnet/oracle/engine-hashes.jsonl';
  const outside = ['scratch-plan-of-the-test.txt', 'unity-notes-of-the-test.txt', 'docs/handoff.md', 'dotnet/oracle/play/controller.txt'];
  const expectedPass = { exitCode: 0, result: 'pass', steps: allPass, pictures: PASS_PICTURES, workTree: 'checked here' };
  const still = '{"commit":false,"count":0,"paths":[],"others":0}';
  const list = (files) => files.map((name) => `- \`${name}\`\n`).join('');
  const roundIn = (folder, name, extra, expected = expectedPass) => {
    const run = runTool(folder, ['--unity', editors.hub], { ...env, ...extra });
    const json = checkRound(`${scope}, ${name}`, folder, run, expected);
    return json === null ? null : { run, json, md: readReport(folder).md, scope: `${scope}, ${name}` };
  };
  const round = (name, extra = {}) => roundIn(clone, name, extra);

  // Round 1: exactly one file of the Unity project differs from the commit, and it is the first line of the status.
  const head = git(clone, ['rev-parse', '--short', 'HEAD']);
  fs.appendFileSync(path.join(clone, first), '// A line that is not committed.\n');
  const one = round('one changed file');
  if (one === null) return;
  check(one.scope, 'the file is counted and named, and nothing else', JSON.stringify(one.json.workTree.notCommitted) === JSON.stringify({ count: 1, paths: [first], others: 0 })
    && JSON.stringify(one.json.workTree.duringRound) === still, JSON.stringify(one.json.workTree));
  check(one.scope, 'report.md: the line of the start', one.md.includes('- Work tree at the start of the round: **1 path(s) that the round reads differ from the commit**. The round ran files that are not in the commit.\n'
    + '- While the round ran: no change of the commit or of a file that the round reads.\n'));
  check(one.scope, 'report.md: the section names the file and nothing else', one.md.includes(`${WORK_TREE_SECTION}\n\nAt the start of the round:\n\n${list([first])}\n## Steps`) && !one.md.includes('other path(s)'));
  check(one.scope, 'the round says it at its end', one.run.out.includes(`The round ran 1 path(s) that differ from the commit ${head}. The report lists them.\n`)
    && !one.run.out.includes('changed while the round ran') && !one.run.out.includes('gave no answer'), one.run.out);

  // Round 2: more kinds. The round reads: a new file in a new folder, a file that is gone, the tool itself, the package
  // list and an oracle file of the tests. It does not read four other paths: one has a name that starts with "unity",
  // and one is an oracle file that no test of the round reads.
  fs.mkdirSync(path.dirname(path.join(clone, newFile)), { recursive: true });
  fs.writeFileSync(path.join(clone, newFile), '// A file that is not committed.\n');
  fs.rmSync(path.join(clone, third));
  fs.appendFileSync(path.join(clone, tool), '// A line that is not committed.\n');
  fs.appendFileSync(path.join(clone, manifest), '\n');
  fs.appendFileSync(path.join(clone, oracle), '\n');
  fs.writeFileSync(path.join(clone, outside[0]), 'A file outside the Unity project.\n');
  fs.writeFileSync(path.join(clone, outside[1]), 'A file outside the Unity project.\n');
  fs.appendFileSync(path.join(clone, outside[2]), '\nA line that is not committed.\n');
  fs.appendFileSync(path.join(clone, outside[3]), '\n');
  const readPaths = [first, third, newFile, tool, manifest, oracle].sort();
  const atStart = JSON.stringify({ count: 6, paths: readPaths, others: 4 });
  const many = round('several kinds of paths');
  if (many === null) return;
  check(many.scope, '6 paths that the round reads by name, 4 others as a count', JSON.stringify(many.json.workTree.notCommitted) === atStart, JSON.stringify(many.json.workTree.notCommitted));
  check(many.scope, 'the new files that the editor made are not counted', !JSON.stringify(many.json.workTree).includes('.meta') && fs.existsSync(path.join(clone, `${newFile}.meta`))
    && fs.existsSync(path.join(clone, 'unity', 'Packages', 'packages-lock.json')));
  check(many.scope, 'nothing moved while the round ran', JSON.stringify(many.json.workTree.duringRound) === still, JSON.stringify(many.json.workTree.duringRound));
  check(many.scope, 'report.md: the line of the start', many.md.includes(`- Work tree at the start of the round: **6 path(s) that the round reads differ from the commit**. The round ran files that are not in the commit. 4 other path(s) not committed ${OTHERS_NOTE}\n`));
  check(many.scope, 'report.md: the section names the six paths', many.md.includes(`${WORK_TREE_SECTION}\n\nAt the start of the round:\n\n${list(readPaths)}\n## Steps`));
  check(many.scope, 'the report names no path that the round does not read', !/scratch-plan|unity-notes|handoff|controller\.txt/.test(`${many.md}${JSON.stringify(many.json)}`));
  check(many.scope, 'the round says it at its end', many.run.out.includes(`The round ran 6 path(s) that differ from the commit ${head}. The report lists them.\n`), many.run.out);

  // Round 3: a file that was as in the commit changes while the round runs.
  const meanwhile = round('a file changes while the round runs', { FAKE_EDITOR_MEANWHILE: `edit:${path.join(clone, second)}` });
  if (meanwhile === null) return;
  check(meanwhile.scope, 'the start is as in the round before', JSON.stringify(meanwhile.json.workTree.notCommitted) === atStart, JSON.stringify(meanwhile.json.workTree.notCommitted));
  check(meanwhile.scope, 'the file is named', JSON.stringify(meanwhile.json.workTree.duringRound) === JSON.stringify({ commit: false, count: 1, paths: [second], others: 0 }), JSON.stringify(meanwhile.json.workTree.duringRound));
  check(meanwhile.scope, 'report.md says so and names the file', meanwhile.md.includes('- While the round ran: **1 path(s) that the round reads changed**. The steps of the round may have run different files.\n')
    && meanwhile.md.includes(`Changed while the round ran:\n\n${list([second])}\n## Steps`));
  check(meanwhile.scope, 'the round says it at its end', meanwhile.run.out.includes(`${NOTICE_OF_A_CHANGE}\n`), meanwhile.run.out);

  // Round 4: a file that differed at the start changes again, in the last step of the round, and keeps its size and
  // its time. Only its content tells.
  const again = round('a changed file changes again, in the last step', { FAKE_EDITOR_MEANWHILE: `same-size:${path.join(clone, first)}`, FAKE_EDITOR_MEANWHILE_STEP: 'playtests' });
  if (again === null) return;
  check(again.scope, 'seven paths at the start', again.json.workTree.notCommitted.count === 7 && again.json.workTree.notCommitted.paths.includes(second), JSON.stringify(again.json.workTree.notCommitted));
  check(again.scope, 'the file is named', JSON.stringify(again.json.workTree.duringRound) === JSON.stringify({ commit: false, count: 1, paths: [first], others: 0 }), JSON.stringify(again.json.workTree.duringRound));

  // Round 5: paths that the round does not read change while it runs: a document, and the tool, which Node has loaded.
  const beside = round('a file that the round does not read changes', { FAKE_EDITOR_MEANWHILE: `edit:${path.join(clone, outside[2])}` });
  if (beside === null) return;
  check(beside.scope, 'it is counted, not named', JSON.stringify(beside.json.workTree.duringRound) === JSON.stringify({ commit: false, count: 0, paths: [], others: 1 }), JSON.stringify(beside.json.workTree.duringRound));
  check(beside.scope, 'report.md: no change of what the round reads', beside.md.includes(`- While the round ran: no change of the commit or of a file that the round reads. 1 other path(s) changed ${OTHERS_NOTE}\n`)
    && !beside.md.includes('Changed while the round ran'));
  check(beside.scope, 'the round prints no line about a change', !beside.run.out.includes('changed while the round ran'), beside.run.out);
  const loaded = round('the tool changes while the round runs', { FAKE_EDITOR_MEANWHILE: `edit:${path.join(clone, tool)}` });
  if (loaded === null) return;
  check(loaded.scope, 'the tool was loaded before the start: no change', JSON.stringify(loaded.json.workTree.duringRound) === still && loaded.json.workTree.notCommitted.paths.includes(tool), JSON.stringify(loaded.json.workTree));

  // Round 7: an oracle file that the tests read changes while the round runs.
  const read = round('an oracle file changes while the round runs', { FAKE_EDITOR_MEANWHILE: `edit:${path.join(clone, oracle)}`, FAKE_EDITOR_MEANWHILE_STEP: 'tests' });
  if (read === null) return;
  check(read.scope, 'the file is named', JSON.stringify(read.json.workTree.duringRound) === JSON.stringify({ commit: false, count: 1, paths: [oracle], others: 0 }), JSON.stringify(read.json.workTree.duringRound));

  // Round 8: a commit is made while the round runs. The report keeps the commit of the start.
  const headBefore = git(clone, ['rev-parse', '--short', 'HEAD']);
  const run8 = runTool(clone, ['--unity', editors.hub], { ...env, FAKE_EDITOR_MEANWHILE: 'commit' });
  const headAfter = git(clone, ['rev-parse', '--short', 'HEAD']);
  const report8 = readReport(clone);
  const scope8 = `${scope}, a commit while the round runs`;
  if (!check(scope8, 'exit code 0 and a report', run8.code === 0 && report8 !== null, run8.out)) return;
  check(scope8, 'the stand-in made a commit', headAfter !== headBefore, `${headBefore} ${headAfter}`);
  check(scope8, 'the report names the commit of the start', report8.json.commit === headBefore && report8.md.includes(`- Commit: ${headBefore}\n`), report8.json.commit);
  check(scope8, 'the report says that the commit changed, and nothing else moved', JSON.stringify(report8.json.workTree.duringRound) === JSON.stringify({ commit: true, count: 0, paths: [], others: 0 })
    && report8.md.includes('- While the round ran: **the commit changed**. The steps of the round may have run different files.\n'), JSON.stringify(report8.json.workTree.duringRound));
  check(scope8, 'the round says it at its end', run8.out.includes(`${NOTICE_OF_A_CHANGE}\n`), run8.out);

  // Round 9: everything is committed. What the rounds left are new files of the editor, and they do not count.
  git(clone, ['add', '--', first, second, third, newFile, tool, manifest, oracle, ...outside]);
  git(clone, ['-c', 'commit.gpgSign=false', 'commit', '--quiet', '-m', 'End-to-end test: the changes of the work tree test']);
  const last = runTool(clone, ['--unity', editors.hub], env);
  const scope9 = `${scope}, all committed`;
  if (checkRound(scope9, clone, last, { exitCode: 0, result: 'pass', steps: allPass, pictures: PASS_PICTURES }) === null) return;
  const left = git(clone, ['status', '--porcelain', '--untracked-files=all']).split('\n').filter((line) => line !== '').map((line) => line.slice(3));
  check(scope9, 'the work tree still holds many files that are not committed, and each is a file that the editor made', left.length > 20
    && left.every((name) => classifyPath(name) !== 'other'), left.filter((name) => classifyPath(name) === 'other').join(', '));

  // A new clone: the start is the same as the commit, and a file changes while the round runs.
  const fresh = cloneInto(seed, path.join(temp, 'work-tree-fresh'));
  const clean = roundIn(fresh, 'a clean start', { FAKE_EDITOR_MEANWHILE: `edit:${path.join(fresh, first)}` });
  if (clean === null) return;
  check(clean.scope, 'nothing at the start, one file while the round ran', JSON.stringify(clean.json.workTree) === JSON.stringify({ notCommitted: { count: 0, paths: [], others: 0 }, duringRound: { commit: false, count: 1, paths: [first], others: 0 } }), JSON.stringify(clean.json.workTree));
  check(clean.scope, 'report.md has the section with the one list', clean.md.includes(`${WORK_TREE_SECTION}\n\nChanged while the round ran:\n\n${list([first])}\n## Steps`) && !clean.md.includes('At the start of the round:\n\n'));
  check(clean.scope, 'the round prints only the line about the change', clean.run.out.includes(`${NOTICE_OF_A_CHANGE}\n`) && !clean.run.out.includes('differ from the commit'), clean.run.out);

  // The shell names another repository (GIT_DIR): the tool still reads its own.
  const outer = path.join(temp, 'work-tree-outer');
  fs.mkdirSync(outer);
  git(outer, ['init', '--quiet', '.']);
  for (const [key, value] of IDENTITY) git(outer, ['config', key, value]);
  git(outer, ['-c', 'commit.gpgSign=false', 'commit', '--quiet', '--allow-empty', '-m', 'End-to-end test: a commit of the other repository']);
  const other = cloneInto(seed, path.join(temp, 'work-tree-other-repository'));
  const named = roundIn(other, 'the shell names another repository', { GIT_DIR: path.join(outer, '.git'), GIT_WORK_TREE: outer },
    { exitCode: 0, result: 'pass', steps: allPass, pictures: PASS_PICTURES });
  if (named === null) return;
  check(named.scope, 'the other repository has another commit', git(outer, ['rev-parse', '--short', 'HEAD']) !== named.json.commit);

  // No answer from git at all: a program named git that fails stands first in the search path.
  const noGit = path.join(temp, 'a-git-that-fails');
  fs.mkdirSync(noGit);
  fs.writeFileSync(path.join(noGit, 'git'), '#!/bin/sh\nexit 128\n', { mode: 0o755 });
  const silentClone = cloneInto(seed, path.join(temp, 'work-tree-no-git'));
  const silent = roundIn(silentClone, 'git gives no answer', { PATH: `${noGit}${path.delimiter}${process.env.PATH}` }, { ...expectedPass, commit: '' });
  if (silent === null) return;
  check(silent.scope, 'the work tree is not known', silent.json.workTree === null && silent.md.includes('- Work tree at the start of the round: not known (git gave no answer). The report cannot say which files the round ran.\n- Editor:'), JSON.stringify(silent.json.workTree));
  check(silent.scope, 'the round says it at its end', silent.run.out.includes('git gave no answer about the work tree: the report cannot say which files the round ran.\n'), silent.run.out);

  // A branch without a commit: git answers, but there is no commit to compare with.
  const unbornClone = cloneInto(seed, path.join(temp, 'work-tree-no-commit'));
  git(unbornClone, ['checkout', '--quiet', '--orphan', 'a-branch-without-a-commit']);
  const unborn = roundIn(unbornClone, 'no commit yet', {}, { ...expectedPass, commit: '' });
  if (unborn === null) return;
  check(unborn.scope, 'the work tree is not known', unborn.json.workTree === null && unborn.run.out.includes('git gave no answer about the work tree'), JSON.stringify(unborn.json.workTree));

  // git answers at the start and not at the end: the clone loses its commit while the round runs.
  const lostClone = cloneInto(seed, path.join(temp, 'work-tree-lost-commit'));
  const headOfLost = git(lostClone, ['rev-parse', '--short', 'HEAD']);
  const lost = roundIn(lostClone, 'no answer at the end', { FAKE_EDITOR_MEANWHILE: 'orphan' }, { ...expectedPass, commit: headOfLost });
  if (lost === null) return;
  check(lost.scope, 'the start is known and the end is not', JSON.stringify(lost.json.workTree) === '{"notCommitted":{"count":0,"paths":[],"others":0},"duringRound":null}', JSON.stringify(lost.json.workTree));
  check(lost.scope, 'report.md and the round say so', lost.md.includes('- While the round ran: not known (git gave no answer at the end).\n')
    && lost.run.out.includes('git gave no answer at the end of the round: the report cannot say what changed while the round ran.\n'), lost.run.out);

  // The tool in a folder of another repository, without a repository of its own: git would answer for the other one.
  const inner = cloneInto(seed, path.join(outer, 'inner'));
  fs.rmSync(path.join(inner, '.git'), { recursive: true, force: true });
  const inside = roundIn(inner, 'inside another repository', {}, { ...expectedPass, commit: '' });
  if (inside === null) return;
  check(inside.scope, 'git answers in that folder, for the other repository', git(inner, ['rev-parse', '--short', 'HEAD']) !== '' && git(inner, ['rev-parse', '--show-prefix']) === 'inner/');
  check(inside.scope, 'the work tree is not known', inside.json.workTree === null && inside.run.out.includes('git gave no answer about the work tree'), JSON.stringify(inside.json.workTree));
}

// ---------------------------------------------------------------------------------------------------------------
// The push
// ---------------------------------------------------------------------------------------------------------------

/** Refuses to go on unless origin of the clone is the bare repository of this test. */
function assertOriginIsBare(clone, bare) {
  const origin = git(clone, ['remote', 'get-url', 'origin']);
  console.log(`note  origin of the push clone: ${origin}`);
  if (fs.realpathSync(path.resolve(clone, origin)) !== fs.realpathSync(bare)) {
    throw new Error(`origin of ${clone} is ${origin}, not the bare repository ${bare} of the test. No push was run.`);
  }
}

function runPush(clone, bare, env = {}) {
  assertOriginIsBare(clone, bare);
  return runTool(clone, ['--push'], env);
}

/** The author and the committer of a commit, as "name <address>|name <address>". */
function identityOf(repository, commit) {
  return git(repository, ['log', '-1', '--format=%an <%ae>|%cn <%ce>', commit]);
}

function bareRefs(bare) {
  return git(bare, ['for-each-ref', '--format=%(refname) %(objectname)']);
}

/** The files that the push must commit to the current branch, from what the stand-in left in the work tree. */
function expectedCommitFiles(clone) {
  const files = [];
  const walk = (folder, relative) => {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
      const rel = `${relative}/${entry.name}`;
      if (rel === 'unity/Assets/Rts/Generated' || rel === 'unity/Assets/Rts/Generated.meta') continue;
      if (entry.isDirectory()) walk(path.join(folder, entry.name), rel);
      else if (entry.name.endsWith('.meta')) files.push(rel);
    }
  };
  walk(path.join(clone, 'unity', 'Assets'), 'unity/Assets');
  files.push('unity/Assets/UniversalRenderPipelineGlobalSettings.asset', 'unity/Assets/DefaultVolumeProfile.asset');
  for (const name of fs.readdirSync(path.join(clone, 'unity', 'ProjectSettings'))) {
    if (name !== 'EditorBuildSettings.asset') files.push(`unity/ProjectSettings/${name}`);
  }
  files.push('unity/Packages/packages-lock.json');
  return files.sort();
}

function testPush(temp, seed, editors) {
  const editor = editors.hub;
  const scope = 'push';
  const bare = cloneInto(seed, path.join(temp, 'origin.git'), ['--bare']);
  const clone = cloneInto(bare, path.join(temp, 'push'));
  const branch = git(clone, ['symbolic-ref', '--short', 'HEAD']);
  const env = { FAKE_EDITOR_SCENARIO: 'pass', FAKE_EDITOR_VERSION: EDITOR_VERSION };
  const round = runTool(clone, ['--unity', editor], env);
  if (!check(scope, 'the round before the push passes', round.code === 0, round.out)) return;
  const branchBefore = git(bare, ['rev-parse', `refs/heads/${branch}`]);
  check(scope, `origin has no branch ${REPORT_BRANCH} before the first push`, git(bare, ['rev-parse', '--verify', '--quiet', `refs/heads/${REPORT_BRANCH}`], { allowFail: true }) === '');

  // No address set in the clone: nothing goes out, because the commits are public. An identity of the machine
  // (git's settings for every repository) or of the shell does not count.
  const machineConfig = path.join(temp, 'machine.gitconfig');
  // The settings of the machine also ask for a signature on every commit, with a signing program that fails, and
  // for a push of the tags: the commits of --push must be made without a signature, and no tag may go out.
  fs.writeFileSync(machineConfig, [
    '[user]', '\tname = Machine Person', '\temail = machine@example.invalid',
    '[commit]', '\tgpgsign = true', '[gpg]', '\tprogram = false', '[push]', '\tfollowTags = true', '',
  ].join('\n'));
  git(clone, ['config', '--unset', 'user.email']);
  const machineIdentity = spawnSync('git', ['config', '--get', 'user.email'], { cwd: clone, encoding: 'utf8', env: { ...process.env, GIT_CONFIG_GLOBAL: machineConfig } }).stdout.trim();
  check(scope, 'no address in the clone: git itself would take the one of the machine', machineIdentity === 'machine@example.invalid', machineIdentity);
  let push = runPush(clone, bare, {
    GIT_CONFIG_GLOBAL: machineConfig, GIT_AUTHOR_EMAIL: 'shell@example.invalid', GIT_COMMITTER_EMAIL: 'shell@example.invalid', EMAIL: 'shell@example.invalid',
  });
  check(scope, 'no address in the clone: the push ends with 2 and says how to set it', push.code === 2 && push.out.includes('git config user.email') && push.out.includes('Nothing was committed or pushed'), push.out);
  check(scope, `no address in the clone: origin has no branch ${REPORT_BRANCH}`, git(bare, ['rev-parse', '--verify', '--quiet', `refs/heads/${REPORT_BRANCH}`], { allowFail: true }) === '');
  check(scope, `no address in the clone: ${branch} on origin is unchanged`, git(bare, ['rev-parse', `refs/heads/${branch}`]) === branchBefore);

  // The placeholders of the documents, set as they are: they must not become the identity of public commits.
  git(clone, ['config', 'user.name', '<name>']);
  git(clone, ['config', 'user.email', '<address>']);
  push = runPush(clone, bare);
  check(scope, 'placeholders as the identity: the push ends with 2 and names both', push.code === 2 && push.out.includes('user.name is "<name>"') && push.out.includes('user.email is "<address>"') && push.out.includes('Nothing was committed or pushed'), push.out);
  check(scope, `placeholders as the identity: origin has no branch ${REPORT_BRANCH}`, git(bare, ['rev-parse', '--verify', '--quiet', `refs/heads/${REPORT_BRANCH}`], { allowFail: true }) === '');
  check(scope, `placeholders as the identity: ${branch} on origin is unchanged`, git(bare, ['rev-parse', `refs/heads/${branch}`]) === branchBefore);

  // The two lines of the message that take the identity from the last commit, run by a shell as the message has them.
  const lastCommitLines = push.out.split('\n').map((line) => line.trim()).filter((line) => line.startsWith('git config user.') && line.includes('$(git log'));
  check(scope, 'the message has two lines that take the identity from the last commit', lastCommitLines.length === 2, push.out);
  for (const line of lastCommitLines) spawnSync('/bin/sh', ['-c', line], { cwd: clone, encoding: 'utf8' });
  const fromLastCommit = `${git(clone, ['config', '--local', '--get', 'user.name'])} <${git(clone, ['config', '--local', '--get', 'user.email'])}>`;
  check(scope, 'those two lines set the name and the address of the last commit', fromLastCommit === git(clone, ['log', '-1', '--format=%an <%ae>']), fromLastCommit);
  for (const [key, value] of IDENTITY) git(clone, ['config', key, value]);

  // The same two lines in a repository whose last commit has an author who is not its committer, with a name that
  // holds spaces, quotes and commands: the lines must take the author, keep the name whole, and run nothing of it.
  const hostile = path.join(temp, 'hostile-author');
  fs.mkdirSync(hostile);
  git(hostile, ['init', '--quiet']);
  const hostileName = 'Sam "Q" $(touch ran-by-the-name) `touch ran-too` Doe';
  const hostileCommit = spawnSync('git', ['-c', 'commit.gpgSign=false', 'commit', '--quiet', '--allow-empty', '-m', 'x'], {
    cwd: hostile,
    encoding: 'utf8',
    env: { ...process.env, GIT_AUTHOR_NAME: hostileName, GIT_AUTHOR_EMAIL: 'author@example.invalid', GIT_COMMITTER_NAME: 'Other Person', GIT_COMMITTER_EMAIL: 'committer@example.invalid' },
  });
  for (const line of lastCommitLines) spawnSync('/bin/sh', ['-c', line], { cwd: hostile, encoding: 'utf8' });
  const hostileIdentity = `${git(hostile, ['config', '--local', '--get', 'user.name'], { allowFail: true })} <${git(hostile, ['config', '--local', '--get', 'user.email'], { allowFail: true })}>`;
  check(scope, 'those two lines take the author and not the committer, and keep a name with spaces and quotes whole', hostileCommit.status === 0 && hostileIdentity === `${hostileName} <author@example.invalid>`, `${hostileCommit.stderr}${hostileIdentity}`);
  const madeByTheName = fs.readdirSync(hostile).filter((name) => name !== '.git');
  check(scope, 'those two lines run no command that the name of the author holds', madeByTheName.length === 0, madeByTheName.join(', '));

  // A file that the round may not commit: the report still goes out, and the current branch gets no commit.
  // The shell names another person: the commits must still carry the identity of the clone. This push makes the
  // first commit of the report branch.
  const shell = {
    GIT_CONFIG_GLOBAL: machineConfig,
    GIT_AUTHOR_NAME: 'Shell Person', GIT_AUTHOR_EMAIL: 'shell@example.invalid', GIT_COMMITTER_NAME: 'Shell Person', GIT_COMMITTER_EMAIL: 'shell@example.invalid',
  };
  // The shell of the pushes below also names another repository, as a shell does that works on one: the push must
  // still mean the clone, and it must leave that repository alone.
  const elsewhere = path.join(temp, 'another-repository');
  fs.mkdirSync(elsewhere);
  git(elsewhere, ['init', '--quiet', '.']);
  for (const [key, value] of IDENTITY) git(elsewhere, ['config', key, value]);
  git(elsewhere, ['-c', 'commit.gpgSign=false', 'commit', '--quiet', '--allow-empty', '-m', 'End-to-end test: a commit of another repository']);
  const refsOf = (repository) => git(repository, ['for-each-ref', '--format=%(refname) %(objectname)']);
  const elsewhereBefore = refsOf(elsewhere);
  const shellElsewhere = { ...shell, GIT_DIR: path.join(elsewhere, '.git'), GIT_WORK_TREE: elsewhere, GIT_INDEX_FILE: path.join(elsewhere, '.git', 'index') };
  const signedCommit = spawnSync('git', ['commit', '--allow-empty', '-m', 'x'], { cwd: clone, encoding: 'utf8', env: { ...process.env, ...shell } });
  check(scope, 'the settings of the machine make a plain git commit fail at the signature', signedCommit.status !== 0 && git(clone, ['rev-parse', 'HEAD']) === branchBefore, signedCommit.stderr);
  const cloneIdentity = `${IDENTITY[0][1]} <${IDENTITY[1][1]}>`;
  const stray = path.join(clone, 'unity', 'Assets', 'Notes.txt');
  const outside = path.join(clone, 'plan of the week.txt');
  // A file of the Unity project whose name holds the user name: the public message must not carry the name.
  const userName = os.userInfo().username;
  const named = path.join(clone, 'unity', 'Assets', `scene of ${userName}.txt`);
  fs.writeFileSync(stray, 'a note\n');
  fs.writeFileSync(outside, 'a file that is not of the Unity project\n');
  fs.writeFileSync(named, 'a file with a name in its name\n');
  push = runPush(clone, bare, shellElsewhere);
  check(scope, 'a stray file: the push ends with 2 and names it', push.code === 2 && push.out.includes('unity/Assets/Notes.txt'), push.out);
  check(scope, 'a stray file outside unity/: the push names it on this machine', push.out.includes('plan of the week.txt'), push.out);
  check(scope, `a stray file: ${branch} on origin is unchanged`, git(bare, ['rev-parse', `refs/heads/${branch}`]) === branchBefore);
  const strayMessage = git(bare, ['log', '-1', '--format=%B', REPORT_BRANCH], { allowFail: true });
  check(scope, 'a stray file: the report is on origin, and its commit message names the file', strayMessage.includes('were not committed') && strayMessage.includes('unity/Assets/Notes.txt'), strayMessage);
  check(scope, 'a stray file outside unity/: the public commit message counts it and does not name it', strayMessage.includes('and 1 changed path(s) outside unity/') && !strayMessage.includes('plan of the week'), strayMessage);
  check(scope, 'a stray file with the user name in its name: the public commit message replaces the name', strayMessage.includes('unity/Assets/scene of <user>.txt')
    && !new RegExp(`(?<![A-Za-z0-9])${userName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![A-Za-z0-9])`, 'i').test(strayMessage.replaceAll('<user>', ' ')), strayMessage);
  check(scope, `a stray file: the first commit of ${REPORT_BRANCH} carries the identity of the clone, not of the shell`, identityOf(bare, REPORT_BRANCH) === `${cloneIdentity}|${cloneIdentity}`, identityOf(bare, REPORT_BRANCH));
  check(scope, `a stray file: the commit of ${REPORT_BRANCH} gives its time in UTC`, git(bare, ['log', '-1', '--format=%ad|%cd', '--date=format:%z', REPORT_BRANCH]) === '+0000|+0000');
  check(scope, 'a stray file: no commit was made in the clone', git(clone, ['rev-parse', 'HEAD']) === branchBefore);
  fs.rmSync(stray);
  fs.rmSync(outside);
  fs.rmSync(named);
  const reportAfterStray = git(bare, ['rev-parse', REPORT_BRANCH]);

  // An organisation id in the project settings: the current branch gets no commit; the report is already there.
  const settingsFile = path.join(clone, 'unity', 'ProjectSettings', 'ProjectSettings.asset');
  const settings = fs.readFileSync(settingsFile, 'utf8');
  fs.writeFileSync(settingsFile, settings.replace(/^ {2}organizationId:.*$/m, '  organizationId: org-0123456789'));
  push = runPush(clone, bare);
  check(scope, 'an organisation id: the push ends with 2 and names it', push.code === 2 && push.out.includes('organizationId is set'), push.out);
  check(scope, `an organisation id: ${branch} on origin is unchanged`, git(bare, ['rev-parse', `refs/heads/${branch}`]) === branchBefore);
  check(scope, 'an organisation id: the same report is not pushed twice', git(bare, ['rev-parse', REPORT_BRANCH]) === reportAfterStray && push.out.includes('nothing pushed there'), push.out);
  fs.writeFileSync(settingsFile, settings);

  // The editor may write the package manifest again: it is committed with the lock file.
  const manifestFile = path.join(clone, 'unity', 'Packages', 'manifest.json');
  fs.writeFileSync(manifestFile, `${JSON.stringify(JSON.parse(fs.readFileSync(manifestFile, 'utf8')), null, 4)}\n`);

  // Someone else pushed to the branch in the meantime: the push must rebase on it.
  const other = cloneInto(bare, path.join(temp, 'other'));
  fs.writeFileSync(path.join(other, 'docs', 'e2e-note.md'), 'A commit from another machine.\n');
  git(other, ['add', 'docs/e2e-note.md']);
  git(other, ['commit', '--quiet', '-m', 'A commit from another machine']);
  git(other, ['push', '--quiet', 'origin', branch]);
  const otherCommit = git(other, ['rev-parse', 'HEAD']);

  // The push.
  const expectedCommit = [...expectedCommitFiles(clone), 'unity/Packages/manifest.json'].sort();
  const report = readReport(clone).json;
  // A tag with a message on a commit that origin has: the settings of the machine would send it with the branch.
  git(clone, ['tag', '-a', 'e2e-local-tag', '-m', 'a local tag']);
  const tagsBefore = git(bare, ['tag', '--list']);
  push = runPush(clone, bare, shellElsewhere);
  check(scope, 'the push exits with 0', push.code === 0, push.out);
  check(scope, 'the shell names another repository: the push left that repository as it was', refsOf(elsewhere) === elsewhereBefore && git(elsewhere, ['status', '--porcelain']) === '', refsOf(elsewhere));
  check(scope, 'the push sends no tag', git(bare, ['tag', '--list']) === tagsBefore, git(bare, ['tag', '--list']));
  check(scope, `${branch}: the commit has no signature`, !git(bare, ['cat-file', 'commit', `refs/heads/${branch}`]).includes('gpgsig'));
  check(scope, 'the push says which name and address its commits carry', push.out.includes(`The commits of --push carry: ${cloneIdentity}`), push.out);
  check(scope, `${REPORT_BRANCH}: author and committer are the identity of the clone, not of the shell`, identityOf(bare, REPORT_BRANCH) === `${cloneIdentity}|${cloneIdentity}`, identityOf(bare, REPORT_BRANCH));
  check(scope, `${branch}: author and committer are the identity of the clone, also after the rebase`, identityOf(bare, `refs/heads/${branch}`) === `${cloneIdentity}|${cloneIdentity}`, identityOf(bare, `refs/heads/${branch}`));
  const reportTree = git(bare, ['ls-tree', '-r', '--name-only', REPORT_BRANCH], { allowFail: true }).split('\n').filter(Boolean).sort();
  const expectedReport = ['unity/Report/report.json', 'unity/Report/report.md', ...report.pictures.map((picture) => `unity/Report/${picture.file}`)].sort();
  check(scope, `${REPORT_BRANCH} holds the report and its ${report.pictures.length} pictures, nothing else`, JSON.stringify(reportTree) === JSON.stringify(expectedReport), reportTree.join(', '));
  const pushedJson = git(bare, ['show', `${REPORT_BRANCH}:unity/Report/report.json`]);
  check(scope, `${REPORT_BRANCH}: report.json is the one of the round`, pushedJson === fs.readFileSync(path.join(clone, 'unity', 'Report', 'report.json'), 'utf8').trim());
  const committed = git(clone, ['show', '--name-only', '--format=', 'HEAD']).split('\n').filter(Boolean).sort();
  check(scope, `${branch}: the commit holds the .meta files, project settings, package manifest, lock file and pipeline settings (${expectedCommit.length} files)`,
    JSON.stringify(committed) === JSON.stringify(expectedCommit), `missing: ${expectedCommit.filter((f) => !committed.includes(f)).join(', ')}; extra: ${committed.filter((f) => !expectedCommit.includes(f)).join(', ')}`);
  check(scope, `${branch}: the build list is not committed`, !committed.includes('unity/ProjectSettings/EditorBuildSettings.asset'));
  check(scope, `${branch}: origin has the commit`, git(bare, ['rev-parse', `refs/heads/${branch}`]) === git(clone, ['rev-parse', 'HEAD']));
  check(scope, `${branch}: the commit sits on the commit from the other machine`, git(clone, ['rev-parse', 'HEAD^']) === otherCommit);
  check(scope, `the checkout stayed on ${branch}`, git(clone, ['symbolic-ref', '--short', 'HEAD']) === branch);
  const status = git(clone, ['status', '--porcelain', '--untracked-files=all']);
  check(scope, 'the work tree keeps only the build list', status === '?? unity/ProjectSettings/EditorBuildSettings.asset', status);

  // A second push with nothing new.
  const afterFirst = bareRefs(bare);
  push = runPush(clone, bare);
  check(scope, 'a second push with nothing new exits with 0', push.code === 0, push.out);
  check(scope, 'a second push says there is nothing to send', push.out.includes('nothing pushed there') && push.out.includes('nothing to commit'), push.out);
  check(scope, 'a second push leaves origin unchanged', bareRefs(bare) === afterFirst);

  // A new round and its push: the report branch grows by one commit.
  const firstReport = git(bare, ['rev-parse', REPORT_BRANCH]);
  const second = runTool(clone, ['--unity', editor, '--steps', 'open'], env);
  check(scope, 'a second round (open only) passes', second.code === 0, second.out);
  push = runPush(clone, bare);
  check(scope, 'the push of the second round exits with 0', push.code === 0, push.out);
  check(scope, `${REPORT_BRANCH}: the new commit follows the first`, git(bare, ['rev-parse', `${REPORT_BRANCH}^`], { allowFail: true }) === firstReport);
  const secondTree = git(bare, ['ls-tree', '-r', '--name-only', REPORT_BRANCH]).split('\n').filter(Boolean).sort();
  check(scope, `${REPORT_BRANCH}: the second report has no picture`, JSON.stringify(secondTree) === JSON.stringify(['unity/Report/report.json', 'unity/Report/report.md']), secondTree.join(', '));

  // A branch that origin does not have, with a commit of its own: the push must not send that commit.
  git(clone, ['switch', '--quiet', '-c', 'local-only']);
  fs.writeFileSync(path.join(clone, 'docs', 'e2e-local.md'), 'A commit that was never pushed.\n');
  git(clone, ['add', 'docs/e2e-local.md']);
  git(clone, ['commit', '--quiet', '-m', 'A local commit']);
  fs.appendFileSync(path.join(clone, 'unity', 'ProjectSettings', 'ProjectSettings.asset'), '# changed again\n');
  const refsBefore = bareRefs(bare);
  push = runPush(clone, bare);
  check(scope, 'a branch that is not on origin: the push ends with 2 and says so', push.code === 2 && push.out.includes('is not on origin and has 1 commit(s) that origin does not have'), push.out);
  check(scope, 'a branch that is not on origin: origin is unchanged', bareRefs(bare) === refsBefore, bareRefs(bare));
}

// ---------------------------------------------------------------------------------------------------------------
// The signal
// ---------------------------------------------------------------------------------------------------------------

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Polls `read` until it returns a value that is not undefined, or gives undefined after `limitMs`. */
async function waitFor(read, limitMs) {
  const end = Date.now() + limitMs;
  for (;;) {
    const value = read();
    if (value !== undefined || Date.now() > end) return value;
    await sleep(100);
  }
}

function isAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

/** The process ids whose command line holds `text` (pgrep -f). */
function processesWith(text) {
  const result = spawnSync('pgrep', ['-f', text], { encoding: 'utf8' });
  return result.status === 0 ? result.stdout.split('\n').filter((line) => line !== '').map(Number) : [];
}

/**
 * A round whose second step hangs gets a SIGHUP, as from a closed terminal window. The editor leads its own
 * process group, so it must be stopped by the round. On macOS the round also holds the system awake while it runs.
 */
async function testSignal(temp, seed, editors) {
  const scope = 'signal';
  const clone = cloneInto(seed, path.join(temp, 'round-signal'));
  const pidFile = path.join(temp, 'pids-signal.txt');
  const round = spawn(process.execPath, ['tools/unity/run.mjs', '--unity', editors.hub, '--steps', 'open,setup'], {
    cwd: clone,
    stdio: 'ignore',
    env: { ...process.env, FAKE_EDITOR_SCENARIO: 'hang', FAKE_EDITOR_VERSION: EDITOR_VERSION, FAKE_EDITOR_PID_FILE: pidFile },
  });
  const ended = new Promise((resolve) => round.on('exit', (code, signal) => resolve({ code, signal })));
  const readPids = () => (fs.existsSync(pidFile) ? fs.readFileSync(pidFile, 'utf8').split('\n').filter((line) => line !== '').map(Number) : []);
  // The second process is the editor of the step setup, which never ends.
  const editorPid = await waitFor(() => readPids()[1], 60_000);
  if (!check(scope, 'the editor of the hanging step started', editorPid !== undefined && isAlive(editorPid), `pids: ${readPids().join(', ')}`)) {
    round.kill('SIGKILL');
    for (const pid of readPids()) if (isAlive(pid)) process.kill(pid, 'SIGKILL');
    return;
  }
  // The end of the line is part of the pattern: the process id of another round can start with the same digits.
  const awake = `caffeinate -i -w ${round.pid}$`;
  if (process.platform === 'darwin') {
    check(scope, 'macOS: the round holds the system awake while it runs', (await waitFor(() => (processesWith(awake).length > 0 ? true : undefined), 5_000)) === true);
  }
  round.kill('SIGHUP');
  const end = await Promise.race([ended, sleep(30_000).then(() => null)]);
  if (end === null) round.kill('SIGKILL');
  check(scope, 'SIGHUP ends the round with the exit code 129', end !== null && end.code === 129, JSON.stringify(end));
  const editorGone = await waitFor(() => (isAlive(editorPid) ? undefined : true), 10_000);
  check(scope, 'no editor process is left', editorGone === true);
  if (editorGone !== true) process.kill(editorPid, 'SIGKILL');
  if (process.platform === 'darwin') {
    check(scope, 'macOS: the hold ends with the round', (await waitFor(() => (processesWith(awake).length === 0 ? true : undefined), 10_000)) === true);
  }
}

// ---------------------------------------------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------------------------------------------

async function main() {
  const { values } = parseArgs({ options: { keep: { type: 'boolean' }, only: { type: 'string' } }, strict: true });
  if (process.platform === 'win32') throw new Error('The end-to-end test needs macOS or Linux: the editor program is a shell script.');
  if (git(SOURCE, ['rev-parse', '--is-inside-work-tree'], { allowFail: true }) !== 'true') throw new Error(`${SOURCE} is not a git work tree.`);
  const names = [...SCENARIOS.map((scenario) => scenario.name), 'work-tree', 'push', 'signal'];
  const only = values.only === undefined ? names : values.only.split(',').map((name) => name.trim());
  const unknown = only.filter((name) => !names.includes(name));
  if (unknown.length > 0) throw new Error(`--only takes some of ${names.join(', ')}; got ${unknown.join(', ')}`);

  const temp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'unity-e2e-')));
  try {
    const seed = makeSeed(temp);
    const editors = makeEditors(temp, seed);
    for (const [index, scenario] of SCENARIOS.entries()) if (only.includes(scenario.name)) runScenario(temp, seed, editors, scenario, index);
    if (only.includes('work-tree')) testWorkTree(temp, seed, editors);
    if (only.includes('push')) testPush(temp, seed, editors);
    if (only.includes('signal')) await testSignal(temp, seed, editors);
  } finally {
    if (values.keep) console.log(`note  the temporary folder stays: ${temp}`);
    else fs.rmSync(temp, { recursive: true, force: true });
  }
  console.log(failures === 0 ? 'e2e: pass' : `e2e: FAIL (${failures} check(s))`);
  return failures === 0 ? 0 : 1;
}

try {
  process.exitCode = await main();
} catch (error) {
  console.error(`error: ${error.message}`);
  process.exitCode = 1;
}
