// The test round of the Unity build (docs/unity/unity-layer.md, sections 6 and 7.7).
//
// Usage:
//   node tools/unity/run.mjs [--unity <path>] [--steps open,setup,tests,models,shot,match,playtests] [--timeout <minutes>]
//   node tools/unity/run.mjs --push
//   node tools/unity/run.mjs --self-test
//   node tools/unity/run.mjs --help
//
// Each step is its own batch-mode start of the editor, with its own log file under unity/Report/logs/ and a time
// limit. The round writes unity/Report/report.md and unity/Report/report.json. The raw logs stay on the machine:
// only short excerpts (the error lines) go into the report, after the private texts are replaced.
//
// The facts about the editor come from Unity's documentation for 6000.3:
// - Command-line options (-batchmode, -quit, -projectPath, -logFile, -executeMethod), exit code 1 on an exception,
//   the editor path on each system (the round never passes -nographics):
//   https://docs.unity.com/en-us/engine/6000.3/manual/unity-editor/command-line-arguments/editor
// - Test options (-runTests, -testPlatform EditMode or PlayMode, -testResults; -quit is not supported while tests
//   run; the result file is NUnit XML; there is no common definition for exit codes):
//   https://docs.unity.com/en-us/engine/6000.3/manual/programming-environment/test-framework-introduction/reference-command-line
// - Tests on the command line run with -batchmode:
//   https://docs.unity.com/en-us/engine/6000.3/manual/programming-environment/test-framework-introduction/running-tests/run-tests-from-command-line
// - The default folders of the Unity Hub: https://docs.unity.com/en-us/hub/settings
// - In batch mode the editor quits when the project has compiler errors:
//   https://docs.unity.com/en-us/engine/6000.3/manual/programming-environment/script-compilation/safe-mode
// - The attributes of the result file (test-run: total, passed, failed, inconclusive, skipped; test-case: fullname,
//   result; message): Unity's own reader of the file, TestResultXmlParser.cs of
//   https://github.com/Unity-Technologies/UnityTestRunnerResultsReporter
// - The compiler message form "[file(line,column):] error CSxxxx: message":
//   https://learn.microsoft.com/en-us/dotnet/api/microsoft.csharp.compilererror.tostring
// Only standard Node modules and the project's own PNG reader are used.

import { spawn, spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { decodePng, encodePng } from '../lib/png.mjs';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const PROJECT = path.join(REPO, 'unity');
const REPORT_DIR = path.join(PROJECT, 'Report');
const LOG_DIR = path.join(REPORT_DIR, 'logs');
const STEP_DIR = path.join(REPORT_DIR, 'steps');
const UNITS_JSON = path.join(PROJECT, 'Assets', 'Rts', 'Models', 'units.json');
const TEST_RESULTS = path.join(LOG_DIR, 'tests-results.xml');
const PLAY_TEST_RESULTS = path.join(LOG_DIR, 'playtests-results.xml');
/** The play-mode tests write their states files and pictures here (Report/play/ of the Unity project). */
const PLAY_DIR = path.join(REPORT_DIR, 'play');

const REPORT_BRANCH = 'unity-report';
const STEP_NAMES = ['open', 'setup', 'tests', 'models', 'shot', 'match', 'playtests'];
const DEFAULT_TIMEOUT_MINUTES = { open: 60, setup: 20, tests: 30, models: 30, shot: 20, match: 20, playtests: 60 };
/** The editor methods of section 5 of the contract, and the names their step files may have. */
const METHODS = {
  setup: { method: 'Rts.Editor.BatchEntry.Setup', files: ['setup'] },
  models: { method: 'Rts.Editor.BatchEntry.Models', files: ['models'] },
  shot: { method: 'Rts.Editor.BatchEntry.ModelRowShot', files: ['modelrowshot', 'shot'] },
  match: { method: 'Rts.Editor.BatchEntry.Match', files: ['match'] },
};
/** The steps that run a test platform of the Test Framework, and the result file of each. */
const TEST_STEPS = {
  tests: { platform: 'EditMode', results: TEST_RESULTS },
  playtests: { platform: 'PlayMode', results: PLAY_TEST_RESULTS },
};
/** The play-mode tests, in the order of the report. Each writes Report/play/<test>.json. */
const PLAY_TESTS = ['watch', 'scripted', 'projection', 'paris'];
/** The match scene, which the step match must put first in the build list (MatchResources.MATCH_SCENE). */
const MATCH_SCENE = 'Assets/Rts/Generated/Scenes/Match.unity';
const SHOT_WIDTH = 1920;
const SHOT_HEIGHT = 1080;
const MIN_COLOURS = 1000;
/** After a step has written its result, the editor gets this long to quit by itself before it is stopped. */
const GRACE_AFTER_DONE_MS = 120_000;
/** After a polite stop, the editor gets this long before it is killed. */
const GRACE_AFTER_TERM_MS = 30_000;
const POLL_MS = 5_000;
const MTIME_MARGIN_MS = 2_000;
const MAX_ERROR_LINES = 20;
const MAX_LINE_LENGTH = 300;
/** The Markdown report names at most this many paths in one list. */
const MAX_LISTED_PATHS = 50;
/** report.json names at most this many paths in one list; the count next to the list gives the full number. */
const MAX_JSON_PATHS = 500;
/** A file up to this size is compared by its content, a larger one by its size and its time. */
const MAX_HASHED_BYTES = 64 * 1024 * 1024;
/** This tool and its PNG reader. Node has loaded both before a round starts: a later change of them changes nothing. */
const ROUND_TOOL_FILES = new Set(['tools/unity/run.mjs', 'tools/lib/png.mjs']);
/**
 * The files outside unity/ that a round reads: the tool, and the files that the tests of the round read
 * (OracleTests.cs and PlayMatchTests.cs: the two oracle files and the source of the map). A self-test case reads the
 * C# code and fails when it asks for another file outside unity/ in one of the forms that it uses now.
 */
const ROUND_READ_FILES = new Set([
  ...ROUND_TOOL_FILES, 'dotnet/oracle/engine-hashes.jsonl', 'dotnet/oracle/engine-match-hashes.jsonl', 'maps/spike-crossing/map.json',
]);
/** The codes of `git status` for a path that the commit does not hold: not tracked, or added and not committed. */
const NEW_FILE_CODES = new Set(['??', 'A ', 'AM', 'AD', ' A']);
/**
 * The variables that tell git where a repository is (of the list of `git rev-parse --local-env-vars`). The tool
 * takes them out for its own git commands: it always means the repository that holds it, also when the shell that
 * started it works on another one.
 */
const GIT_LOCATION_VARIABLES = ['GIT_DIR', 'GIT_WORK_TREE', 'GIT_IMPLICIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY',
  'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_PREFIX', 'GIT_GRAFT_FILE', 'GIT_SHALLOW_FILE', 'GIT_NO_REPLACE_OBJECTS', 'GIT_REPLACE_REF_BASE'];
const TOKENS = ['repo', 'home', 'user', 'host', 'email', 'ip', 'id'];

const HELP = `The test round of the Unity build (docs/unity/unity-layer.md, sections 6 and 7.7).

  node tools/unity/run.mjs                  runs every step and writes unity/Report/report.md and report.json
  node tools/unity/run.mjs --push           commits the report to the branch ${REPORT_BRANCH} and pushes it, then
                                            commits the .meta files, unity/ProjectSettings/ (not the build list
                                            EditorBuildSettings.asset), unity/Packages/manifest.json and
                                            packages-lock.json and the two settings files of the render pipeline
                                            to the current branch and pushes it
                                            (its commits are public: set git config user.name and user.email
                                            in this clone first)
  node tools/unity/run.mjs --self-test      checks the parts that need no Unity

Options of a round:
  --unity <path>        the editor program (else UNITY_EDITOR, else the newest 6000.3 editor of the Unity Hub)
  --steps <list>        some of ${STEP_NAMES.join(',')} (default: all)
  --timeout <minutes>   the time limit of each step (default: ${STEP_NAMES.map((s) => `${s} ${DEFAULT_TIMEOUT_MINUTES[s]}`).join(', ')})
  --help                this text

Close the project in the editor first: batch mode cannot open a project that an editor has open.`;

// ---------------------------------------------------------------------------------------------------------------
// Pure parts (exported for the self-test)
// ---------------------------------------------------------------------------------------------------------------

/** Parses an editor version such as "6000.3.2f1". Returns null for any other text. */
export function parseUnityVersion(text) {
  const match = /^(\d+)\.(\d+)\.(\d+)([a-z])(\d+)(?![0-9])/.exec(text);
  if (match === null) return null;
  return {
    text: match[0],
    major: Number(match[1]),
    minor: Number(match[2]),
    patch: Number(match[3]),
    kind: match[4],
    build: Number(match[5]),
  };
}

/** Of the folder names of the Hub, the newest final release (letter f) of major.minor, or null. */
export function pickNewestEditor(names, major = 6000, minor = 3) {
  let best = null;
  for (const name of names) {
    const version = parseUnityVersion(name);
    if (version === null || version.major !== major || version.minor !== minor || version.kind !== 'f') continue;
    if (best === null || version.patch > best.version.patch
      || (version.patch === best.version.patch && version.build > best.version.build)) {
      best = { name, version };
    }
  }
  return best === null ? null : best.name;
}

/** The editor program inside a version folder of the Hub (the paths of the command-line page of the manual). */
export function editorExecutable(versionDir, platform) {
  if (platform === 'darwin') return path.join(versionDir, 'Unity.app', 'Contents', 'MacOS', 'Unity');
  if (platform === 'win32') return path.join(versionDir, 'Editor', 'Unity.exe');
  return path.join(versionDir, 'Editor', 'Unity');
}

/**
 * The folders of the Hub for editors on each system. The first is the default of the Hub settings reference
 * ("Installs location"). On Linux the command-line page of the manual names a second folder, /opt/Unity/Hub/Editor.
 */
export function hubEditorFolders(platform, env, home) {
  if (platform === 'darwin') return ['/Applications/Unity/Hub/Editor'];
  if (platform === 'win32') {
    const programFiles = env.ProgramFiles ?? 'C:\\Program Files';
    return [path.win32.join(programFiles, 'Unity', 'Hub', 'Editor')];
  }
  return [path.posix.join(home, 'Unity', 'Hub', 'Editor'), '/opt/Unity/Hub/Editor'];
}

const COMPILER_ERROR = /^\s*(.+?)\s*\((\d+),(\d+)(?:,\d+,\d+)?\)\s*:\s*(?:fatal\s+)?error\s+(CS\d+)\s*:\s*(.*?)\s*$/;
const COMPILER_ERROR_NO_FILE = /^\s*(?:fatal\s+)?error\s+(CS\d+)\s*:\s*(.*?)\s*$/;

/**
 * The C# compiler errors in a log text, each once, in the order of their first line.
 * A line has the form "file(line,column): error CSxxxx: message" (the form of the C# compiler).
 */
export function findCompilerErrors(logText) {
  const errors = [];
  const seen = new Set();
  for (const line of logText.split(/\r?\n/)) {
    let error = null;
    const match = COMPILER_ERROR.exec(line);
    if (match !== null) {
      error = {
        file: match[1].replaceAll('\\', '/'),
        line: Number(match[2]),
        column: Number(match[3]),
        code: match[4],
        message: match[5],
      };
    } else {
      const bare = COMPILER_ERROR_NO_FILE.exec(line);
      if (bare !== null) error = { file: '', line: 0, column: 0, code: bare[1], message: bare[2] };
    }
    if (error === null) continue;
    const key = `${error.file}|${error.line}|${error.column}|${error.code}|${error.message}`;
    if (seen.has(key)) continue;
    seen.add(key);
    errors.push(error);
  }
  return errors;
}

const ERROR_WORDS = /\berror\b|exception|\bfailed\b|\bfatal\b|\baborting\b|could not be found|not found/i;

/**
 * The last lines of a log that name an error, each once. The lines are whole: buildReport cuts them after the
 * scrubber, because a private text that is cut in two is found by no rule.
 */
export function errorExcerpt(logText, limit = MAX_ERROR_LINES) {
  const lines = [];
  const seen = new Set();
  for (const raw of logText.split(/\r?\n/)) {
    const line = raw.trim();
    if (line === '' || !ERROR_WORDS.test(line) || seen.has(line)) continue;
    seen.add(line);
    lines.push(line);
  }
  return lines.slice(-limit);
}

/** The last lines of a log that are not empty, whole as in errorExcerpt. A crash or a hang often names no error. */
export function logTail(logText, limit = MAX_ERROR_LINES) {
  return logText.split(/\r?\n/).map((line) => line.trim()).filter((line) => line !== '').slice(-limit);
}

/** A log line of the report at its short length. Call it only on a line that the scrubber has cleaned. */
function cutLine(line) {
  return line.length > MAX_LINE_LENGTH ? `${line.slice(0, MAX_LINE_LENGTH)} ...` : line;
}

/** The editor version in the header of an editor log ("... Version is '6000.3.2f1 (0a1b2c3d4e5f) ...'"), or ''. */
export function editorVersionInLog(logText) {
  const match = /Version is '([^' ]+)/.exec(logText);
  if (match === null) return '';
  return parseUnityVersion(match[1])?.text ?? '';
}

function decodeEntities(text) {
  const named = { lt: '<', gt: '>', amp: '&', quot: '"', apos: "'" };
  return text.replace(/&(#x[0-9a-fA-F]+|#[0-9]+|lt|gt|amp|quot|apos);/g, (all, entity) => {
    if (entity.startsWith('#x')) return String.fromCodePoint(parseInt(entity.slice(2), 16));
    if (entity.startsWith('#')) return String.fromCodePoint(parseInt(entity.slice(1), 10));
    return named[entity];
  });
}

/** The text content of an XML element body: CDATA sections as they are, other text with entities decoded. */
function xmlText(raw) {
  let out = '';
  let index = 0;
  while (index < raw.length) {
    const start = raw.indexOf('<![CDATA[', index);
    if (start < 0) {
      out += decodeEntities(raw.slice(index));
      break;
    }
    out += decodeEntities(raw.slice(index, start));
    const end = raw.indexOf(']]>', start + 9);
    if (end < 0) throw new Error('test results: a CDATA section is not closed');
    out += raw.slice(start + 9, end);
    index = end + 3;
  }
  return out;
}

/** Reads the attributes of a start tag from `index` (just after the tag name) to its end. */
function readAttributes(xml, index) {
  const attributes = {};
  const pattern = /\s*([A-Za-z_:][\w:.-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/y;
  let position = index;
  for (;;) {
    pattern.lastIndex = position;
    const match = pattern.exec(xml);
    if (match === null) break;
    attributes[match[1]] = decodeEntities(match[2] ?? match[3]);
    position = pattern.lastIndex;
  }
  while (position < xml.length && /\s/.test(xml[position])) position++;
  if (xml.startsWith('/>', position)) return { attributes, end: position + 2, selfClosing: true };
  if (xml[position] === '>') return { attributes, end: position + 1, selfClosing: false };
  throw new Error(`test results: a start tag is not well formed near character ${index}`);
}

/** Every element `tag` of an XML text that does not nest in itself, with its attributes and (on request) body. */
function findElements(xml, tag, withBody) {
  const elements = [];
  const open = `<${tag}`;
  let from = 0;
  for (;;) {
    const start = xml.indexOf(open, from);
    if (start < 0) break;
    const next = xml[start + open.length];
    if (next !== undefined && !/[\s/>]/.test(next)) {
      from = start + open.length;
      continue;
    }
    const { attributes, end, selfClosing } = readAttributes(xml, start + open.length);
    let body = '';
    let after = end;
    if (!selfClosing && withBody) {
      const close = xml.indexOf(`</${tag}>`, end);
      if (close < 0) throw new Error(`test results: <${tag}> is not closed`);
      body = xml.slice(end, close);
      after = close + tag.length + 3;
    }
    elements.push({ attributes, body });
    from = after;
  }
  return elements;
}

function countAttribute(attributes, name) {
  const value = attributes[name];
  if (value === undefined) return 0;
  const number = Number(value);
  if (!Number.isInteger(number) || number < 0) throw new Error(`test results: ${name}="${value}" is not a count`);
  return number;
}

/**
 * Reads a test result file (NUnit XML, as the Test Framework writes it): the counts of <test-run> and every
 * <test-case> whose result is Failed, with the text of its <failure><message>.
 */
export function parseTestResults(xml) {
  const run = findElements(xml, 'test-run', false)[0];
  if (run === undefined) throw new Error('test results: no <test-run> element');
  const failures = [];
  for (const testCase of findElements(xml, 'test-case', true)) {
    const result = testCase.attributes.result ?? '';
    if (!result.startsWith('Failed')) continue;
    const message = findElements(testCase.body, 'message', true)[0];
    failures.push({
      name: testCase.attributes.fullname ?? testCase.attributes.name ?? '(no name)',
      message: message === undefined ? '' : xmlText(message.body).trim(),
    });
  }
  return {
    result: run.attributes.result ?? '',
    total: countAttribute(run.attributes, 'total'),
    passed: countAttribute(run.attributes, 'passed'),
    failed: countAttribute(run.attributes, 'failed'),
    skipped: countAttribute(run.attributes, 'skipped'),
    inconclusive: countAttribute(run.attributes, 'inconclusive'),
    failures,
  };
}

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** One part of an IPv4 address: 0 to 255. */
const OCTET = '(?:25[0-5]|2[0-4]\\d|1\\d\\d|[1-9]?\\d)';
/**
 * Texts that are private on any machine. The scrubber replaces them and never stops a report for them: a log line
 * with an address in it is still worth reading. These rules are guesses at what an editor log can hold; the reader
 * of a report must still read its log lines.
 * - An e-mail address becomes <email>. Its last part must be letters, so a package id such as
 *   com.unity.inputsystem@1.20.1 stays. A file name with a size suffix (button@2x.png) stays.
 * - An IPv4 address becomes <ip>, also at the end of a sentence. A number with more than four parts, a number
 *   after a letter ("v1.2.3.4") and a number after the word "version" ("Version=4.0.0.0") stay.
 * - A value of 8 or more characters after "Id" or "ID" and a ":" or "=" becomes <id>: "Machine Id: ...",
 *   machineId=..., "machineId": "...". The licensing lines of an editor log hold such values. A short value
 *   (a process id) stays, and so does a value after a name that ends in "ID" in capitals (fileID).
 * - A value of 8 or more letters, digits and hyphens after "serial", "serial number" or serialNumber and a ":" or
 *   "=" becomes <id>.
 */
const PATTERN_RULES = [
  { pattern: /[A-Za-z0-9._%+-]+@(?!\d+x\.)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9-])/g, replacement: '<email>' },
  { pattern: new RegExp(`(?<![\\w.])(?<!version[ =:])(?:${OCTET}\\.){3}${OCTET}(?!\\w|\\.\\d)`, 'gi'), replacement: '<ip>' },
  {
    pattern: /(?:(?<=[a-z])Id|\b(?:Id|ID))("?\s*[:=]\s*)"?[^\s"',;)\]<]{8,}"?/g,
    replacement: (match, separator) => `${match.slice(0, 2)}${separator}<id>`,
  },
  { pattern: /\b(serial(?:Number)?\b(?:\s+number)?[^:=\n]{0,30}[:=]\s*)"?[A-Za-z0-9-]{8,}"?/gi, replacement: '$1<id>' },
];
/** A computer name or a full name shorter than this is not replaced: it would be a common word. */
const MIN_SOFT_NAME_LENGTH = 4;

/**
 * Makes the scrubber of private texts: the repository folder becomes <repo>, the home folder <home>, the user
 * name <user> and the host name <host>. Folders match in any letter case and with either slash; a name matches
 * only where no letter or digit touches it. `computers` (other names of the machine) and `fullNames` (the name of
 * the person) are replaced the same way, as <host> and <user>, but findLeaks does not look for them: such a name
 * can be a common phrase, and it must not stop a report. The texts of PATTERN_RULES are replaced first.
 */
export function makeScrubber({ repos = [], homes = [], users = [], hosts = [], computers = [], fullNames = [] }) {
  const pathRules = [];
  const addPath = (folder, token, label) => {
    if (typeof folder !== 'string') return;
    const trimmed = folder.replace(/[\\/]+$/, '');
    if (trimmed.length < 2) return; // the root folder cannot be replaced
    const forms = new Set([trimmed, trimmed.replaceAll('\\', '/'), trimmed.replaceAll('/', '\\')]);
    for (const form of [...forms]) forms.add(form.replaceAll('\\', '\\\\')); // as JSON writes it
    for (const form of forms) pathRules.push({ token, label, source: escapeRegExp(form), length: form.length });
  };
  for (const repo of repos) addPath(repo, 'repo', 'the repository folder');
  for (const home of homes) addPath(home, 'home', 'the home folder');
  pathRules.sort((a, b) => b.length - a.length);

  const nameRules = [];
  const addName = (name, token, label, soft = false) => {
    if (typeof name !== 'string' || name.trim() === '') return;
    if (soft && name.trim().length < MIN_SOFT_NAME_LENGTH) return;
    nameRules.push({ token, label, soft, source: `(?<![A-Za-z0-9])${escapeRegExp(name.trim())}(?![A-Za-z0-9])`, length: name.length });
  };
  for (const user of users) addName(user, 'user', 'the user name');
  for (const host of hosts) {
    if (typeof host !== 'string' || host.toLowerCase() === 'localhost') continue;
    addName(host, 'host', 'the host name');
    const short = host.split('.')[0];
    if (short !== host && short.toLowerCase() !== 'localhost') addName(short, 'host', 'the host name');
  }
  for (const computer of computers) addName(computer, 'host', 'the computer name', true);
  for (const fullName of fullNames) addName(fullName, 'user', 'the full name', true);
  // The longest name first: a computer name often holds the user name ("Sam's laptop").
  nameRules.sort((a, b) => b.length - a.length);
  const rules = [...pathRules, ...nameRules];

  const scrub = (text) => {
    let out = text;
    // The patterns first: an address that holds the user name becomes <email> as a whole, not <user> and a rest.
    for (const rule of PATTERN_RULES) out = out.replace(rule.pattern, rule.replacement);
    for (const rule of rules) out = out.replace(new RegExp(rule.source, 'gi'), `<${rule.token}>`);
    return out;
  };
  const scrubValue = (value) => {
    if (typeof value === 'string') return scrub(value);
    if (Array.isArray(value)) return value.map(scrubValue);
    if (value !== null && typeof value === 'object') {
      const out = {};
      for (const [key, item] of Object.entries(value)) out[key] = scrubValue(item);
      return out;
    }
    return value;
  };
  const tokenPattern = new RegExp(`<(?:${TOKENS.join('|')})>|&lt;(?:${TOKENS.join('|')})&gt;`, 'g');
  /** The labels of the private texts that are still in `text` (an empty list when none is). */
  const findLeaks = (text) => {
    const cleaned = text.replace(tokenPattern, ' ');
    const labels = new Set();
    for (const rule of rules) if (!rule.soft && new RegExp(rule.source, 'i').test(cleaned)) labels.add(rule.label);
    return [...labels];
  };
  return { scrub, scrubValue, findLeaks };
}

/** Number of different RGB colours of a decoded image (alpha is left out; grey counts each level once). */
export function countColours(image) {
  const seen = new Uint8Array(1 << 21); // one bit per 24-bit colour
  let count = 0;
  const { data, channels } = image;
  for (let i = 0; i < data.length; i += channels) {
    const colour = channels >= 3 ? (data[i] << 16) | (data[i + 1] << 8) | data[i + 2] : data[i] * 0x010101;
    const byte = colour >>> 3;
    const bit = 1 << (colour & 7);
    if ((seen[byte] & bit) === 0) {
      seen[byte] |= bit;
      count++;
    }
  }
  return count;
}

/** Whether a file name in Report/steps/ is the step file of `step` ("Setup.json", "model-row-shot.json", ...). */
export function isStepFileOf(step, fileName) {
  if (!fileName.toLowerCase().endsWith('.json')) return false;
  const base = fileName.slice(0, -5).toLowerCase().replace(/[^a-z0-9]/g, '');
  return METHODS[step] !== undefined && METHODS[step].files.includes(base);
}

/** The model rows in the details of the models step: the first array whose items carry a typeId. */
export function extractModelRows(details) {
  const queue = [details];
  while (queue.length > 0) {
    const value = queue.shift();
    if (Array.isArray(value)) {
      if (value.length > 0 && value.every((item) => item !== null && typeof item === 'object' && 'typeId' in item)) {
        return value;
      }
      queue.push(...value);
    } else if (value !== null && typeof value === 'object') {
      queue.push(...Object.values(value));
    }
  }
  return null;
}

/**
 * Checks the rows of the models step against the types of units.json. A type that units.json names must have a real
 * model. A type of the match data that units.json does not name is drawn as a plain box: its row passes.
 */
export function checkModels(rows, unitTypes) {
  const problems = [];
  const table = [];
  if (rows === null) {
    problems.push('the step file has no model rows');
  } else {
    for (const row of rows) {
      const typeId = String(row.typeId);
      const box = row.placeholder === true;
      // Without units.json every type counts as named, so a box fails.
      const named = unitTypes === null || unitTypes.includes(typeId);
      const entry = {
        typeId,
        modelId: row.modelId === undefined || row.modelId === null ? '' : String(row.modelId),
        ok: row.ok === true && !(box && named),
        box,
        triangles: Number.isFinite(row.triangles) ? row.triangles : null,
        sizeX: Number.isFinite(row.sizeX) ? row.sizeX : null,
        sizeY: Number.isFinite(row.sizeY) ? row.sizeY : null,
        sizeZ: Number.isFinite(row.sizeZ) ? row.sizeZ : null,
        error: typeof row.error === 'string' ? row.error : '',
      };
      if (box && entry.error === '') entry.error = named ? 'placeholder' : 'box (no model)';
      if (!entry.ok) problems.push(`${entry.typeId}: ${entry.error || 'not ok'}`);
      table.push(entry);
    }
  }
  if (unitTypes === null) {
    problems.push('units.json could not be read');
  } else if (rows !== null) {
    const built = new Set(table.map((row) => row.typeId));
    for (const type of unitTypes) if (!built.has(type)) problems.push(`${type}: no row in the step file`);
  }
  return { table, problems };
}

/** Fails a picture that is not 1920 x 1080 or has no more than 1,000 colours. Returns the problems. */
function checkPicture(picture) {
  if (picture.error) return [`${picture.file}: ${picture.error}`];
  const problems = [];
  if (picture.width !== SHOT_WIDTH || picture.height !== SHOT_HEIGHT) {
    problems.push(`${picture.file} has ${picture.width} x ${picture.height} pixels, not ${SHOT_WIDTH} x ${SHOT_HEIGHT}`);
  }
  if (picture.colours <= MIN_COLOURS) problems.push(`${picture.file} has ${picture.colours} colours, not more than ${MIN_COLOURS}`);
  return problems;
}

/** What the step file of the step match says about the assets (the details of BatchEntry.Match). */
function matchAssetsOf(details) {
  const text = (value) => (typeof value === 'string' ? value : '');
  const count = (value) => (Number.isInteger(value) ? value : null);
  const materials = Array.isArray(details.materials) ? details.materials : [];
  return {
    scene: text(details.scene),
    firstBuildScene: text(details.firstBuildScene),
    materials: materials.filter((item) => item !== null && typeof item === 'object').map((item) => ({
      name: text(item.name),
      shader: text(item.shader),
      path: text(item.path),
      renderQueue: count(item.renderQueue),
    })),
    matchTypes: count(details.matchTypes),
    prefabs: count(details.prefabs),
    modelsRebuilt: details.modelsRebuilt === true,
  };
}

/**
 * Checks the states files and pictures of the play-mode tests. `states` holds { file, json } or { file, error } per
 * file of Report/play/ written by the step; `pictures` holds the measured pictures of Report/play/ written by the step,
 * each { file, width, height, colours } or { file, error }, with `file` relative to Report/.
 */
function checkPlayStates(states, pictures, fail, notes) {
  const match = Object.fromEntries(PLAY_TESTS.map((test) => [test, null]));
  if (states.length === 0) fail('no states file in Report/play/');
  for (const state of states) {
    if (state.error !== undefined) {
      fail(`${state.file}: not valid JSON (${state.error})`);
      continue;
    }
    const json = state.json;
    if (json === null || typeof json !== 'object' || Array.isArray(json) || typeof json.test !== 'string') {
      fail(`${state.file}: no test name`);
      continue;
    }
    if (!Object.hasOwn(match, json.test)) {
      fail(`${state.file}: the test "${json.test}" is not one of ${PLAY_TESTS.join(', ')}`);
      continue;
    }
    if (match[json.test] !== null) {
      fail(`${state.file}: a second states file of the test ${json.test}`);
      continue;
    }
    match[json.test] = json;
    // A failed test already fails the step through the result file; the note gives the first line of its fault.
    // A fault can hold a whole exception with its stack; the match section of the report gives all of it.
    if (json.ok !== true) notes.push(`${json.test}: ${typeof json.fault === 'string' && json.fault.trim() !== '' ? json.fault.trim().split(/\r?\n/)[0] : 'not ok'}`);
  }

  const measured = new Map(pictures.map((picture) => [picture.file, picture]));
  const listed = [];
  const seen = new Set();
  for (const test of PLAY_TESTS) {
    const state = match[test];
    if (state === null) {
      if (states.length > 0) notes.push(`no states file of the test ${test}`);
      continue;
    }
    if (state.pictures === undefined) continue;
    if (!Array.isArray(state.pictures)) {
      fail(`${test}: "pictures" is not a list`);
      continue;
    }
    for (const item of state.pictures) {
      if (typeof item !== 'string' || !item.toLowerCase().endsWith('.png')) {
        fail(`${test}: the picture ${JSON.stringify(item)} is not the name of a PNG file`);
        continue;
      }
      const file = path.posix.normalize(item.replaceAll('\\', '/'));
      if (file === '..' || file.startsWith('../') || path.posix.isAbsolute(file) || /^[A-Za-z]:/.test(file)) {
        fail(`${test}: the picture ${item} is outside unity/Report/`);
        continue;
      }
      if (seen.has(file)) continue;
      seen.add(file);
      const picture = measured.get(file) ?? { file, error: 'not among the pictures that this step wrote to Report/play/' };
      listed.push(picture);
      for (const problem of checkPicture(picture)) fail(problem);
    }
  }
  if (listed.length > 0 && listed.every((picture) => checkPicture(picture).length === 0)) {
    notes.push(`${listed.length} picture(s) of ${SHOT_WIDTH} x ${SHOT_HEIGHT}`);
  }
  return { match, pictures: listed };
}

/**
 * Decides the result of one step from what the round collected. `input` holds: exitCode, signal, timedOut,
 * spawnError, logText, and per step stepJson / stepJsonError (setup, models, shot, match), testXml (tests,
 * playtests), unitTypes (models), picture (shot: { file, width, height, colours } or { file, error } or null),
 * states and pictures (playtests: see checkPlayStates).
 */
export function evaluateStep(name, input) {
  const notes = [];
  let ok = true;
  const fail = (note) => {
    ok = false;
    notes.push(note);
  };
  const compilerErrors = findCompilerErrors(input.logText ?? '');
  const out = { name, compilerErrors };
  if (input.spawnError) fail(`the editor did not start: ${input.spawnError}`);
  if (input.timedOut) fail('stopped at the time limit');
  if (compilerErrors.length > 0) fail(`${compilerErrors.length} compiler error(s)`);
  // A step that wrote its result but did not quit is stopped by the round; its exit code then means nothing.
  const exitCounts = !input.spawnError && !input.timedOut && !input.stoppedAfterDone;
  if (input.stoppedAfterDone) notes.push('the editor did not quit after the step and was stopped');

  if (name === 'open') {
    if (exitCounts && input.exitCode !== 0) fail(`exit code ${input.exitCode ?? input.signal}`);
  } else if (TEST_STEPS[name] !== undefined) {
    // The exit code is kept in the report but not used: the documentation gives it no common meaning.
    if (typeof input.testXml !== 'string') {
      fail('no result file');
    } else {
      try {
        const tests = parseTestResults(input.testXml);
        out.tests = tests;
        if (tests.failed > 0 || tests.result.startsWith('Failed')) fail(`${tests.failed} of ${tests.total} test(s) failed`);
        else if (tests.total === 0) fail('no test ran');
        else notes.push(`${tests.passed} of ${tests.total} test(s) passed`);
      } catch (error) {
        fail(error.message);
      }
    }
    if (name === 'playtests') {
      const play = checkPlayStates(input.states ?? [], input.pictures ?? [], fail, notes);
      out.match = play.match;
      out.pictures = play.pictures;
    }
  } else {
    if (input.stepJsonError) fail(`the step file is not valid: ${input.stepJsonError}`);
    else if (input.stepJson === null || input.stepJson === undefined) fail('no step file');
    else if (input.stepJson.ok !== true) fail(`the step says: ${input.stepJson.error || 'not ok'}`);
    if (exitCounts && input.exitCode !== 0) fail(`exit code ${input.exitCode ?? input.signal}`);
    if (name === 'models' && input.stepJson) {
      const models = checkModels(extractModelRows(input.stepJson.details ?? null), input.unitTypes ?? null);
      out.models = models.table;
      for (const problem of models.problems) fail(problem);
      if (models.problems.length === 0) notes.push(`${models.table.length} model(s) built`);
    }
    if (name === 'shot') {
      const picture = input.picture ?? null;
      if (picture === null) fail('no picture');
      else {
        out.picture = picture;
        const problems = checkPicture(picture);
        for (const problem of problems) fail(problem);
        if (problems.length === 0) notes.push(`${picture.file}: ${picture.colours} colours`);
      }
    }
    if (name === 'match' && input.stepJson) {
      const assets = matchAssetsOf(input.stepJson.details ?? {});
      out.matchAssets = assets;
      if (assets.firstBuildScene !== MATCH_SCENE) {
        fail(`the first build scene is ${assets.firstBuildScene === '' ? 'not named' : assets.firstBuildScene}, not ${MATCH_SCENE}`);
      }
      notes.push(`${assets.materials.length} material(s), prefabs for ${assets.prefabs ?? '?'} of ${assets.matchTypes ?? '?'} match type(s)`);
      if (assets.modelsRebuilt) notes.push('the models were rebuilt');
    }
  }
  out.status = ok ? 'pass' : 'fail';
  out.summary = notes.join('; ');
  const logText = input.logText ?? '';
  out.errorLines = ok ? [] : errorExcerpt(logText);
  // A crash or a hang often names no error at the end of the log, and an editor log holds error lines that do not
  // matter. So a failed step that ended without its result, or whose log names no error, also gets its last lines.
  out.lastLines = !ok && (out.errorLines.length === 0 || endedWithoutResult(name, input)) ? logTail(logText) : [];
  return out;
}

/** Whether the editor of a step was stopped, ended by a signal, or left no step file or result file. */
function endedWithoutResult(name, input) {
  if (input.spawnError || input.timedOut || input.signal) return true;
  if (TEST_STEPS[name] !== undefined) return typeof input.testXml !== 'string';
  if (METHODS[name] !== undefined) return (input.stepJson === null || input.stepJson === undefined) && !input.stepJsonError;
  return true; // the step open has no result file: when it fails, its log is all there is
}

function mdText(text) {
  return String(text).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
    .replaceAll('|', '\\|').replace(/\r\n|\r|\n/g, ' ');
}

function mdCode(text) {
  return `\`${String(text).replaceAll('`', "'").replaceAll('|', '\\|').replace(/\r\n|\r|\n/g, ' ')}\``;
}

/** A code span outside a table: "|" stays as it is, and the fence is longer than any run of backticks in the text. */
function mdCodeSpan(text) {
  const flat = String(text).replace(/\r\n|\r|\n/g, ' ');
  const runs = flat.match(/`+/g) ?? [];
  if (runs.length === 0) return `\`${flat}\``;
  const fence = '`'.repeat(Math.max(...runs.map((run) => run.length)) + 1);
  return `${fence} ${flat} ${fence}`;
}

function formatSize(value) {
  return value === null ? '?' : value.toFixed(3);
}

/** A value of a states file in a table cell: '?' when it is missing. */
function mdValue(value) {
  return value === null || value === undefined ? '?' : mdText(String(value));
}

function renderTests(lines, heading, tests) {
  lines.push(`## ${heading}`, '');
  if (tests === null) lines.push('No result.');
  else {
    lines.push(`Total ${tests.total}, passed ${tests.passed}, failed ${tests.failed}, skipped ${tests.skipped}, inconclusive ${tests.inconclusive}.`);
    for (const failure of tests.failures) lines.push(`- ${mdCode(failure.name)}: ${mdCode(failure.message)}`);
  }
  lines.push('');
}

/** The first line of a play-mode test: its result and its fault. */
function stateLine(state) {
  const fault = typeof state.fault === 'string' && state.fault !== '' ? state.fault : 'none';
  return `Result: ${state.ok === true ? 'pass' : 'fail'}. Fault: ${mdText(fault)}.`;
}

function resultRow(label, result) {
  if (result === null || typeof result !== 'object') return `| ${label} | ? | ? | ? | ? |`;
  const winner = result.winner === null ? 'none' : mdValue(result.winner);
  return `| ${label} | ${winner} | ${mdValue(result.reason)} | ${mdValue(result.ticks)} | ${mdValue(result.finalHash)} |`;
}

function renderMatch(lines, assets, match) {
  lines.push('## Match', '', '### Assets (step match)', '');
  if (assets === null) lines.push('No result.');
  else {
    lines.push(`Scene ${mdCode(assets.scene || '?')}, first in the build list: ${mdCode(assets.firstBuildScene || '?')}.`);
    lines.push(`Prefabs for ${mdValue(assets.prefabs)} of ${mdValue(assets.matchTypes)} match type(s). Models rebuilt: ${assets.modelsRebuilt ? 'yes' : 'no'}.`, '');
    if (assets.materials.length === 0) lines.push('No material.');
    else {
      lines.push('| Material | Shader | Render queue |', '|---|---|---|');
      for (const material of assets.materials) {
        lines.push(`| ${mdText(material.name)} | ${mdText(material.shader)} | ${mdValue(material.renderQueue)} |`);
      }
    }
  }
  lines.push('');

  const watch = match === null ? null : match.watch;
  lines.push('### Watched match', '');
  if (watch === null) lines.push(match === null ? 'No result.' : 'None.');
  else {
    lines.push(stateLine(watch), '', '| | Winner | Reason | Ticks | Final hash |', '|---|---|---|---|---|');
    lines.push(resultRow('Unity', watch.result ?? null), resultRow('Oracle', watch.expected ?? null), '');
    lines.push(`Frames ${mdValue(watch.frames)}, seconds ${mdValue(watch.seconds)}.`);
  }
  lines.push('');

  const scripted = match === null ? null : match.scripted;
  lines.push('### Scripted match', '');
  if (scripted === null) lines.push(match === null ? 'No result.' : 'None.');
  else {
    lines.push(stateLine(scripted), '');
    lines.push(`Frames ${mdValue(scripted.frames)}, last tick ${mdValue(scripted.tick)}, over ${mdValue(scripted.over)}, seconds ${mdValue(scripted.seconds)}.`, '');
    const shots = Array.isArray(scripted.shots) ? scripted.shots.filter((shot) => shot !== null && typeof shot === 'object') : [];
    if (shots.length === 0) lines.push('No picture.');
    else {
      lines.push('| Frame | Tick | Picture |', '|---|---|---|');
      for (const shot of shots) lines.push(`| ${mdValue(shot.frame)} | ${mdValue(shot.tick)} | ${mdCode(shot.picture ?? '?')} |`);
    }
  }
  lines.push('');

  const projection = match === null ? null : match.projection;
  lines.push('### Projection', '');
  if (projection === null) lines.push(match === null ? 'No result.' : 'None.');
  else {
    lines.push(stateLine(projection), '');
    lines.push(`Points ${mdValue(projection.points)}, checked ${mdValue(projection.checked)}.`);
    lines.push(`Largest error in pixels: x ${mdValue(projection.maxErrorX)}, y ${mdValue(projection.maxErrorY)}. Mean error: x ${mdValue(projection.meanErrorX)}, y ${mdValue(projection.meanErrorY)}.`);
  }
  lines.push('');
}

/** Whether the commit or a file that the round reads changed while the round ran. */
function roundMoved(during) {
  return during !== null && (during.commit || during.count > 0);
}

/** What the round prints at its end about the work tree: one line for each thing that the reader must know. */
export function workTreeNotices(workTree, commit) {
  if (workTree === null) return ['git gave no answer about the work tree: the report cannot say which files the round ran.'];
  const lines = [];
  if (workTree.notCommitted.count > 0) lines.push(`The round ran ${workTree.notCommitted.count} path(s) that differ from the commit ${commit}. The report lists them.`);
  if (workTree.duringRound === null) lines.push('git gave no answer at the end of the round: the report cannot say what changed while the round ran.');
  else if (roundMoved(workTree.duringRound)) {
    lines.push('The commit or a file that the round reads changed while the round ran: its steps may have run different files. The report says so.');
  }
  return lines;
}

/** The lines at the top of the report about the work tree: at the start of the round, and while the round ran. */
function workTreeLines(workTree) {
  if (workTree === null) return ['- Work tree at the start of the round: not known (git gave no answer). The report cannot say which files the round ran.'];
  const others = (count, verb) => (count === 0 ? ''
    : ` ${count} other path(s) ${verb} (the round does not read them, and the report does not name them).`);
  const start = workTree.notCommitted;
  const lines = [];
  if (start.count > 0) {
    lines.push(`- Work tree at the start of the round: **${start.count} path(s) that the round reads differ from the commit**. The round ran files that are not in the commit.${others(start.others, 'not committed')}`);
  } else if (start.others > 0) {
    lines.push(`- Work tree at the start of the round: the files that the round reads are as in the commit.${others(start.others, 'not committed')}`);
  } else {
    lines.push('- Work tree at the start of the round: the same as the commit (a new file of a kind that Unity writes is not counted).');
  }
  const during = workTree.duringRound;
  if (during === null) lines.push('- While the round ran: not known (git gave no answer at the end).');
  else if (!roundMoved(during)) lines.push(`- While the round ran: no change of the commit or of a file that the round reads.${others(during.others, 'changed')}`);
  else {
    const what = [during.commit ? 'the commit changed' : '', during.count > 0 ? `${during.count} path(s) that the round reads changed` : '']
      .filter((part) => part !== '').join(', and ');
    lines.push(`- While the round ran: **${what}**. The steps of the round may have run different files.${others(during.others, 'changed')}`);
  }
  return lines;
}

/** One list of paths of the report: at most MAX_LISTED_PATHS names, then the number of the rest. */
function renderPathList(lines, label, part) {
  lines.push(label, '');
  const listed = part.paths.slice(0, MAX_LISTED_PATHS);
  for (const item of listed) lines.push(`- ${mdCodeSpan(item)}`);
  if (part.count > listed.length) lines.push(`- and ${part.count - listed.length} more (report.json names at most ${MAX_JSON_PATHS})`);
  lines.push('');
}

/** The section that names the paths. It is there only when the round ran a file that is not as in the commit. */
function renderWorkTreePaths(lines, workTree) {
  if (workTree === null) return;
  const start = workTree.notCommitted;
  const during = workTree.duringRound;
  const moved = during !== null && during.count > 0;
  if (start.count === 0 && !moved) return;
  lines.push('## Files that the round reads and that are not as in the commit', '');
  if (start.count > 0) renderPathList(lines, 'At the start of the round:', start);
  if (moved) renderPathList(lines, 'Changed while the round ran:', during);
}

function renderMarkdown(report) {
  const lines = [];
  lines.push('# Unity test round', '');
  lines.push(`- Date: ${mdText(report.date)}`);
  lines.push(`- Commit: ${mdText(report.commit || 'unknown')}`);
  lines.push(...workTreeLines(report.workTree));
  lines.push(`- Editor: ${mdText(report.editorVersion || 'unknown')}`);
  lines.push(`- System: ${mdText(report.system)}`);
  lines.push(`- Result: **${report.result}**`, '');
  renderWorkTreePaths(lines, report.workTree);

  lines.push('## Steps', '', '| Step | Result | Seconds | Exit code | Note |', '|---|---|---|---|---|');
  for (const step of report.steps) {
    const exit = step.exitCode === null || step.exitCode === undefined ? '' : String(step.exitCode);
    const seconds = step.seconds === null || step.seconds === undefined ? '' : String(step.seconds);
    lines.push(`| ${step.name} | ${step.status} | ${seconds} | ${exit} | ${mdText(step.summary ?? '')} |`);
  }
  lines.push('');

  lines.push('## Compiler errors', '');
  if (report.compilerErrors.length === 0) lines.push('None.');
  for (const error of report.compilerErrors) {
    const where = error.file === '' ? 'no file' : `${mdCode(error.file)} line ${error.line}, column ${error.column}`;
    lines.push(`- ${where}: ${error.code} ${mdCode(error.message)}`);
  }
  lines.push('');

  renderTests(lines, 'Edit-mode tests', report.tests);
  renderTests(lines, 'Play-mode tests', report.playTests);

  lines.push('## Models', '');
  if (report.models === null) lines.push('No result.');
  else {
    lines.push('| Type | Model | Result | Triangles | Size x, y, z (tiles) | Error |', '|---|---|---|---|---|---|');
    for (const row of report.models) {
      const size = `${formatSize(row.sizeX)}, ${formatSize(row.sizeY)}, ${formatSize(row.sizeZ)}`;
      const triangles = row.triangles === null ? '?' : String(row.triangles);
      lines.push(`| ${mdText(row.typeId)} | ${mdText(row.modelId)} | ${row.ok ? 'ok' : 'fail'} | ${triangles} | ${size} | ${mdText(row.error)} |`);
    }
  }
  lines.push('');

  renderMatch(lines, report.matchAssets, report.match);

  lines.push('## Pictures', '');
  if (report.pictures.length === 0) lines.push('None.');
  for (const picture of report.pictures) {
    if (picture.error) lines.push(`- ${mdCode(picture.file)}: ${mdText(picture.error)}`);
    else lines.push(`- ${mdCode(picture.file)}: ${picture.width} x ${picture.height} pixels, ${picture.colours} colours`);
  }
  lines.push('');

  const failed = report.steps.filter((step) => step.errorLines.length > 0 || step.lastLines.length > 0);
  if (failed.length > 0) {
    lines.push('## Log lines of the failed steps', '');
    const block = (label, logLines) => {
      if (logLines.length > 0) lines.push(label, '', '```text', ...logLines.map((line) => line.replaceAll('```', "'''")), '```', '');
    };
    for (const step of failed) {
      lines.push(`### ${step.name}`, '');
      block('Error lines:', step.errorLines);
      block('Last lines of the log:', step.lastLines);
    }
  }
  return `${lines.join('\n').trimEnd()}\n`;
}

/**
 * Builds the report from the collected round: { json (object), jsonText, markdown }. Every string goes through
 * the scrubber; the caller must still check both texts with findLeaks before it writes them.
 */
export function buildReport(round, scrubber) {
  const steps = round.steps.map((step) => ({
    name: step.name,
    status: step.status,
    seconds: step.seconds ?? null,
    exitCode: step.exitCode ?? null,
    timedOut: step.timedOut === true,
    summary: step.summary ?? '',
    errorLines: (step.errorLines ?? []).map((line) => cutLine(scrubber.scrub(line))),
    lastLines: (step.lastLines ?? []).map((line) => cutLine(scrubber.scrub(line))),
  }));
  const compilerErrors = [];
  const seen = new Set();
  for (const step of round.steps) {
    for (const error of step.compilerErrors ?? []) {
      const key = `${error.file}|${error.line}|${error.column}|${error.code}|${error.message}`;
      if (seen.has(key)) continue;
      seen.add(key);
      compilerErrors.push({ ...error, step: step.name });
    }
  }
  const ran = steps.filter((step) => step.status !== 'not run');
  const passed = ran.length > 0 && ran.every((step) => step.status === 'pass');
  /** A value that the step `name` collected, or null when that step did not collect it. */
  const collected = (name, key) => {
    const step = round.steps.find((item) => item.name === name);
    return step === undefined || step[key] === undefined ? null : step[key];
  };
  const json = scrubber.scrubValue({
    schema: 1,
    date: round.date,
    commit: round.commit ?? '',
    workTree: round.workTree ?? null,
    editorVersion: round.editorVersion ?? '',
    system: round.system,
    result: passed ? 'pass' : 'fail',
    steps,
    compilerErrors,
    tests: collected('tests', 'tests'),
    playTests: collected('playtests', 'tests'),
    models: collected('models', 'models'),
    matchAssets: collected('match', 'matchAssets'),
    match: collected('playtests', 'match'),
    pictures: round.pictures ?? [],
  });
  return { json, jsonText: `${JSON.stringify(json, null, 2)}\n`, markdown: renderMarkdown(json) };
}

/** Where a changed path of `git status` belongs when the round pushes. */
export function classifyPath(relPath) {
  const p = relPath.replaceAll('\\', '/');
  if (p.startsWith('unity/Report/')) return 'report';
  if (p === 'unity/Assets/Rts/Generated.meta' || p.startsWith('unity/Assets/Rts/Generated/')) return 'generated';
  // URP writes its global settings and its default volume profile to the root of Assets/ when they are missing.
  // ProjectSettings/GraphicsSettings.asset refers to the global settings by id, so both files go with the settings.
  // Exact names keep any other new file at the root of Assets/ out of the commit.
  if (p === 'unity/Assets/UniversalRenderPipelineGlobalSettings.asset' || p === 'unity/Assets/DefaultVolumeProfile.asset') return 'commit';
  if (p.startsWith('unity/Assets/') && p.endsWith('.meta')) return 'commit';
  // The build list holds the path and the id of the generated match scene, which differ on each machine.
  // The step match writes it again on each machine.
  if (p === 'unity/ProjectSettings/EditorBuildSettings.asset') return 'generated';
  if (p.startsWith('unity/ProjectSettings/')) return 'commit';
  // Unity may write the package manifest again when it resolves the packages. It goes with the lock file.
  if (p === 'unity/Packages/packages-lock.json' || p === 'unity/Packages/manifest.json') return 'commit';
  return 'other';
}

/**
 * Parses `git status --porcelain=v1 -z` into { code, path } entries. A rename or a copy gives both of its paths,
 * whichever of the two columns of the code names it (" R" is a rename that only the work tree has).
 */
export function parseStatus(text) {
  const entries = [];
  const parts = text.split('\0');
  for (let i = 0; i < parts.length; i++) {
    const part = parts[i];
    if (part === '') continue;
    const code = part.slice(0, 2);
    entries.push({ code, path: part.slice(3) });
    if (code[0] === 'R' || code[0] === 'C' || code[1] === 'R' || code[1] === 'C') {
      i++;
      if (parts[i]) entries.push({ code, path: parts[i] });
    }
  }
  return entries;
}

/**
 * The paths of `git status` (parseStatus) that matter for the report of a round, sorted by path, as
 * { path, read, unityMade }:
 * - read: the round reads the file. That is every path under unity/, and the files of ROUND_READ_FILES.
 * - unityMade: a file of a kind that Unity writes (classifyPath: 'commit'). A new one (NEW_FILE_CODES) is left out,
 *   whoever made it: every round leaves such files, and --push commits them later. One that the commit holds and
 *   that differs now is kept, also in a merge that is not finished: Unity or a person changed it, and the round
 *   ran it.
 * The generated files and the report itself are left out. Git prints every path with forward slashes, so a
 * backslash in a path belongs to a file name and stays as it is.
 */
export function uncommittedPaths(entries) {
  const found = new Map();
  for (const entry of entries) {
    const kind = classifyPath(entry.path);
    if (kind === 'report' || kind === 'generated') continue;
    if (kind === 'commit' && NEW_FILE_CODES.has(entry.code)) continue;
    const read = entry.path.startsWith('unity/') || ROUND_READ_FILES.has(entry.path);
    found.set(entry.path, { path: entry.path, read, unityMade: kind === 'commit' });
  }
  return [...found.values()].sort(byPath);
}

function byPath(a, b) {
  if (a.path === b.path) return 0;
  return a.path < b.path ? -1 : 1;
}

/**
 * What the report says about the work tree. `before` and `after` are { head, commit, items } at the start and at
 * the end of the round, or null when git gave no answer: head is the full id of the commit, commit its short form,
 * and items come from uncommittedPaths, each with `print`, a text that changes when the content of the file
 * changes. The result is null when the start is not known.
 * - notCommitted: the start. `count` paths that the round reads, of which `paths` names at most MAX_JSON_PATHS, and
 *   `others` paths that the round does not read. The report is public: it never names one of the others.
 * - duringRound: what differs at the end, or null when the end is not known. `commit` compares the full ids,
 *   because the short form of one commit can get longer while a round runs. A path counts when it is in the list at
 *   one end only, or when its print differs. The files that Unity writes are not looked at here: the round changes
 *   them itself. The two files of the tool are not looked at either: Node loaded them before the start. A file that
 *   is as in the commit at both ends does not show, whatever happened in between.
 */
export function describeWorkTree(before, after) {
  if (before === null) return null;
  const count = (items) => {
    const paths = items.filter((item) => item.read).map((item) => item.path);
    return { count: paths.length, paths: paths.slice(0, MAX_JSON_PATHS), others: items.length - paths.length };
  };
  let duringRound = null;
  if (after !== null) {
    const watched = (state) => new Map(state.items.filter((item) => !item.unityMade && !ROUND_TOOL_FILES.has(item.path)).map((item) => [item.path, item]));
    const atStart = watched(before);
    const atEnd = watched(after);
    const moved = [...atStart.values()].filter((item) => atEnd.get(item.path)?.print !== item.print);
    for (const item of atEnd.values()) if (!atStart.has(item.path)) moved.push(item);
    duringRound = { commit: after.head !== before.head, ...count(moved.sort(byPath)) };
  }
  return { notCommitted: count(before.items), duringRound };
}

/**
 * The keys of a project settings file that hold a cloud project id or an organisation id. The key names are those
 * of ProjectSettings/ProjectSettings.asset in Unity's own sample projects (an older editor; no 6000.3 page names
 * the keys of this file).
 */
export function findCloudIds(text) {
  const found = [];
  const pattern = /^[ \t]*(cloudProjectId|organizationId)[ \t]*:[ \t]*(.*?)[ \t]*$/gm;
  for (const match of text.matchAll(pattern)) {
    const value = match[2];
    if (value !== '' && value !== "''" && value !== '""' && value !== '~' && value !== 'null') found.push(match[1]);
  }
  return found;
}

/**
 * The problems of a file that --push would commit: private texts, and in a project settings file a cloud project id
 * or an organisation id. The bytes are read as UTF-8, the encoding of Unity's text files, so that a name with letters
 * outside ASCII is found.
 */
export function commitFileProblems(file, bytes, scrubber) {
  const text = Buffer.from(bytes).toString('utf8');
  const problems = [];
  const leaks = scrubber.findLeaks(text);
  if (leaks.length > 0) problems.push(`${file}: holds ${leaks.join(', ')}`);
  if (file.startsWith('unity/ProjectSettings/')) {
    for (const key of findCloudIds(text)) problems.push(`${file}: ${key} is set`);
  }
  return problems;
}

/** setTimeout runs a longer delay at once (Node documentation of setTimeout). */
const MAX_TIMER_MS = 2 ** 31 - 1;

/** The time limit of --timeout in minutes, or null when the option is not given. */
export function parseTimeoutMinutes(text) {
  if (text === undefined) return null;
  const minutes = Number(text);
  if (!(Number.isFinite(minutes) && minutes > 0)) {
    throw new UsageError(`--timeout must be a number of minutes above 0, got ${text}`);
  }
  if (minutes * 60_000 > MAX_TIMER_MS) {
    throw new UsageError(`--timeout must be at most ${Math.floor(MAX_TIMER_MS / 60_000)} minutes, got ${text}`);
  }
  return minutes;
}

// ---------------------------------------------------------------------------------------------------------------
// The round on a machine with Unity
// ---------------------------------------------------------------------------------------------------------------

function realpathOrNull(target) {
  try {
    return fs.realpathSync(target);
  } catch {
    return null;
  }
}

/** The first line that a command prints, or null when it prints none. A command that fails is said: the report then replaces one name less. */
function commandLine(program, args, what) {
  const result = spawnSync(program, args, { encoding: 'utf8' });
  if (result.error || result.status !== 0) {
    console.error(`warning: could not read ${what} (${path.basename(program)}); the report does not replace it`);
    return null;
  }
  const line = result.stdout.split(/\r?\n/)[0].trim();
  return line === '' ? null : line;
}

/**
 * The other names of a Mac and of its user. The host name of os.hostname() can come from the network; the local
 * host name and the computer name ("Sam's laptop") are set on the machine, and the account has a full name next to
 * its short user name (Apple's page "Change your computer's name or local hostname on Mac"; the manual pages of
 * scutil and id).
 */
function macNames() {
  if (process.platform !== 'darwin') return { computers: [], fullNames: [] };
  return {
    computers: [
      commandLine('/usr/sbin/scutil', ['--get', 'LocalHostName'], 'the local host name'),
      commandLine('/usr/sbin/scutil', ['--get', 'ComputerName'], 'the computer name'),
    ],
    fullNames: [commandLine('/usr/bin/id', ['-F'], 'the full name of the user')],
  };
}

function machineScrubber() {
  const users = [process.env.USER, process.env.USERNAME, process.env.LOGNAME];
  try {
    users.push(os.userInfo().username);
  } catch {
    // Some systems have no entry for the user: the names of the environment remain.
  }
  return makeScrubber({
    repos: [REPO, realpathOrNull(REPO)],
    homes: [os.homedir(), realpathOrNull(os.homedir())],
    users,
    hosts: [os.hostname()],
    ...macNames(),
  });
}

function systemFamily() {
  const names = { darwin: 'macOS', win32: 'Windows', linux: 'Linux' };
  return `${names[process.platform] ?? process.platform} ${process.arch}`;
}

function relativeToRepo(target) {
  return path.relative(REPO, target).split(path.sep).join('/');
}

/** Turns a path given by the developer into the editor program: an .app or a Hub version folder is accepted. */
function editorFromGivenPath(given, source) {
  let candidate = path.resolve(given);
  if (process.platform === 'darwin' && candidate.endsWith('.app')) {
    candidate = path.join(candidate, 'Contents', 'MacOS', 'Unity');
  } else if (fs.existsSync(candidate) && fs.statSync(candidate).isDirectory()) {
    candidate = editorExecutable(candidate, process.platform);
  }
  if (!fs.existsSync(candidate)) throw new Error(`${source}: no editor program at ${candidate}`);
  return candidate;
}

function resolveEditor(option) {
  if (option !== undefined) return editorFromGivenPath(option, '--unity');
  if (process.env.UNITY_EDITOR) return editorFromGivenPath(process.env.UNITY_EDITOR, 'UNITY_EDITOR');
  const folders = hubEditorFolders(process.platform, process.env, os.homedir());
  const found = [];
  for (const folder of folders) {
    if (!fs.existsSync(folder)) continue;
    const entries = fs.readdirSync(folder);
    found.push(...entries);
    const name = pickNewestEditor(entries);
    if (name !== null) {
      const program = editorExecutable(path.join(folder, name), process.platform);
      if (fs.existsSync(program)) return program;
    }
  }
  throw new Error([
    'No Unity 6000.3 editor was found.',
    `Searched the default folder of the Unity Hub: ${folders.join(', ')}.`,
    found.length > 0 ? `Versions there: ${found.join(', ')}.` : 'That folder has no editor.',
    'Install Unity 6.3 LTS with the Unity Hub, or give the editor program with --unity <path>',
    'or the environment variable UNITY_EDITOR.',
  ].join('\n'));
}

function editorVersionOf(program) {
  for (const part of program.split(/[\\/]/)) {
    const version = parseUnityVersion(part);
    if (version !== null) return version.text;
  }
  return '';
}

let currentChild = null;

function killTree(child, signal) {
  if (child.pid === undefined) return;
  if (process.platform === 'win32') {
    // Without /F, taskkill only asks the windows of a process to close, and the editor in batch mode has none.
    // So /F ends the editor and its children (/T) at once, and the polite first stop is the same as the last.
    spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true });
    return;
  }
  try {
    process.kill(-child.pid, signal); // the editor leads its own process group (detached start)
  } catch (error) {
    if (error.code !== 'ESRCH') console.error(`warning: could not stop the editor (${error.message})`);
  }
}

/**
 * Starts the editor and waits for it. It is stopped at `timeoutMs`, or `GRACE_AFTER_DONE_MS` after `isDone()`
 * first returns true (the step has written its result but the editor did not quit).
 */
function runEditor(program, args, timeoutMs, isDone) {
  return new Promise((resolve) => {
    let settled = false;
    let timedOut = false;
    let stoppedAfterDone = false;
    let doneAt = null;
    let killTimer = null;
    const child = spawn(program, args, {
      cwd: PROJECT, // so that a relative path in an editor method (Report/steps/...) lands in unity/
      stdio: 'ignore',
      detached: process.platform !== 'win32',
      windowsHide: true,
    });
    currentChild = child;
    const stop = () => {
      killTree(child, 'SIGTERM');
      killTimer = setTimeout(() => killTree(child, 'SIGKILL'), GRACE_AFTER_TERM_MS);
    };
    const limit = setTimeout(() => {
      timedOut = true;
      stop();
    }, timeoutMs);
    const poll = setInterval(() => {
      if (doneAt === null && isDone()) doneAt = Date.now();
      if (doneAt !== null && !stoppedAfterDone && Date.now() - doneAt > GRACE_AFTER_DONE_MS) {
        stoppedAfterDone = true;
        stop();
      }
    }, POLL_MS);
    const finish = (result) => {
      if (settled) return;
      settled = true;
      clearTimeout(limit);
      clearInterval(poll);
      if (killTimer !== null) clearTimeout(killTimer);
      currentChild = null;
      resolve({ timedOut, stoppedAfterDone, ...result });
    };
    child.on('error', (error) => finish({ exitCode: null, signal: null, spawnError: error.message }));
    child.on('exit', (code, signal) => finish({ exitCode: code, signal, spawnError: null }));
  });
}

/**
 * The command line of the editor for one step. No step gets -nographics: the shot step and the play-mode tests draw
 * pictures, and the edit-mode tests run the model pipeline (import, materials, mesh bake), which must run as it does
 * in the models step.
 */
export function editorArguments(step, logPath) {
  const common = ['-batchmode', '-projectPath', PROJECT, '-logFile', logPath];
  if (step === 'open') return [...common, '-quit'];
  // -quit is not supported while tests run; the round reads the result file and stops the editor if needed.
  const test = TEST_STEPS[step];
  if (test !== undefined) return [...common, '-runTests', '-testPlatform', test.platform, '-testResults', test.results];
  // The editor methods end the editor themselves; -quit covers a method that returns without doing so.
  return [...common, '-quit', '-executeMethod', METHODS[step].method];
}

function readFileIfNewer(file, sinceMs) {
  try {
    const stat = fs.statSync(file);
    if (stat.mtimeMs < sinceMs) return null;
    return fs.readFileSync(file, 'utf8');
  } catch {
    return null;
  }
}

function findStepFile(step, sinceMs) {
  if (!fs.existsSync(STEP_DIR)) return null;
  for (const name of fs.readdirSync(STEP_DIR)) {
    if (!isStepFileOf(step, name)) continue;
    const file = path.join(STEP_DIR, name);
    if (fs.statSync(file).mtimeMs >= sinceMs) return file;
  }
  return null;
}

function readUnitTypes() {
  try {
    const parsed = JSON.parse(fs.readFileSync(UNITS_JSON, 'utf8'));
    if (parsed === null || typeof parsed.units !== 'object' || parsed.units === null) return null;
    return Object.keys(parsed.units);
  } catch {
    return null;
  }
}

function collectPngPaths(value, out) {
  if (typeof value === 'string' && value.toLowerCase().endsWith('.png')) out.push(value);
  else if (Array.isArray(value)) for (const item of value) collectPngPaths(item, out);
  else if (value !== null && typeof value === 'object') for (const item of Object.values(value)) collectPngPaths(item, out);
}

function newestPngUnder(folder, sinceMs) {
  let best = null;
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        if (full !== LOG_DIR) walk(full);
      } else if (entry.name.toLowerCase().endsWith('.png')) {
        const mtime = fs.statSync(full).mtimeMs;
        if (mtime >= sinceMs && (best === null || mtime > best.mtime)) best = { file: full, mtime };
      }
    }
  };
  if (fs.existsSync(folder)) walk(folder);
  return best === null ? null : best.file;
}

/** Finds the picture of the shot step, copies it into Report/ when it lies elsewhere, and measures it. */
function measureShot(stepJson, sinceMs) {
  const named = [];
  if (stepJson) collectPngPaths(stepJson.details ?? null, named);
  let source = null;
  for (const name of named) {
    const options = path.isAbsolute(name) ? [name] : [path.join(PROJECT, name), path.join(REPO, name), path.join(REPORT_DIR, name)];
    source = options.find((option) => fs.existsSync(option)) ?? null;
    if (source !== null) break;
  }
  if (source === null) source = newestPngUnder(REPORT_DIR, sinceMs);
  if (source === null) return null;
  let target = source;
  const inside = path.relative(REPORT_DIR, source);
  if (inside.startsWith('..') || path.isAbsolute(inside) || inside.split(path.sep)[0] === 'logs' || inside.split(path.sep)[0] === 'steps') {
    target = path.join(REPORT_DIR, path.basename(source));
    fs.copyFileSync(source, target);
  }
  return measurePicture(target);
}

/** Decodes a picture inside Report/ and counts its colours. `file` in the answer is relative to Report/. */
function measurePicture(target) {
  const file = path.relative(REPORT_DIR, target).split(path.sep).join('/');
  try {
    const image = decodePng(new Uint8Array(fs.readFileSync(target)));
    return { file, width: image.width, height: image.height, colours: countColours(image) };
  } catch (error) {
    return { file, error: error.message };
  }
}

/** The files of Report/play/ with the extension `extension` that were written after `sinceMs`, by name. */
function playFilesSince(extension, sinceMs) {
  if (!fs.existsSync(PLAY_DIR)) return [];
  return fs.readdirSync(PLAY_DIR, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.toLowerCase().endsWith(extension))
    .map((entry) => path.join(PLAY_DIR, entry.name))
    .filter((file) => fs.statSync(file).mtimeMs >= sinceMs)
    .sort();
}

/** The states files of the play-mode tests written by this step: { file, json } or { file, error }. */
function readPlayStates(sinceMs) {
  return playFilesSince('.json', sinceMs).map((full) => {
    const file = path.relative(REPORT_DIR, full).split(path.sep).join('/');
    try {
      return { file, json: JSON.parse(fs.readFileSync(full, 'utf8')) };
    } catch (error) {
      return { file, error: error.message };
    }
  });
}

async function runStep(step, program, timeoutMs) {
  const logPath = path.join(LOG_DIR, `${step}.log`);
  // Files of this step are those written after its start; the margin covers file systems with coarse times.
  const started = Date.now() - MTIME_MARGIN_MS;
  const test = TEST_STEPS[step];
  const isDone = step === 'open'
    ? () => false
    : test !== undefined
      ? () => (readFileIfNewer(test.results, started) ?? '').includes('</test-run>')
      : () => findStepFile(step, started) !== null;
  const run = await runEditor(program, editorArguments(step, logPath), timeoutMs, isDone);
  const seconds = Math.round((Date.now() - started - MTIME_MARGIN_MS) / 1000);
  const input = { ...run, logText: readFileIfNewer(logPath, started) ?? '' };
  if (test !== undefined) input.testXml = readFileIfNewer(test.results, started);
  if (step === 'playtests') {
    input.states = readPlayStates(started);
    input.pictures = playFilesSince('.png', started).map(measurePicture);
  }
  if (METHODS[step] !== undefined) {
    const file = findStepFile(step, started);
    input.stepJson = null;
    if (file !== null) {
      try {
        input.stepJson = JSON.parse(fs.readFileSync(file, 'utf8'));
      } catch (error) {
        input.stepJsonError = error.message;
      }
    }
  }
  if (step === 'models') input.unitTypes = readUnitTypes();
  if (step === 'shot') input.picture = measureShot(input.stepJson, started);
  const result = evaluateStep(step, input);
  return { ...result, seconds, exitCode: run.exitCode, timedOut: run.timedOut, logVersion: editorVersionInLog(input.logText) };
}

/**
 * A text that changes when the content of the file changes: its hash, or its size and its time for a file above
 * `limit` bytes. A link gives the place that it points to. A folder (git names a repository inside the work tree
 * as one path) gives a fixed text: what is in it is not compared.
 */
export function printOf(fullPath, limit = MAX_HASHED_BYTES) {
  try {
    const stat = fs.lstatSync(fullPath);
    if (stat.isSymbolicLink()) return `a link to ${fs.readlinkSync(fullPath)}`;
    if (stat.isDirectory()) return 'a folder';
    if (!stat.isFile()) return 'not a plain file';
    if (stat.size > limit) return `${stat.size} bytes, changed at ${stat.mtimeMs}`;
    return crypto.createHash('sha256').update(fs.readFileSync(fullPath)).digest('hex');
  } catch {
    return 'no file, or a file that cannot be read';
  }
}

/** The environment for a git command of this tool: without the variables that name another repository. */
export function gitEnvironment(from = process.env) {
  const env = { ...from };
  for (const name of GIT_LOCATION_VARIABLES) delete env[name];
  return env;
}

/**
 * The commit and the paths that are not committed, as they are now (describeWorkTree says what the report makes of
 * them), or null when git gives no answer: no git, no repository, no commit yet, or a tool that does not stand in
 * the top folder of its repository (in a folder of another repository, git would answer for that one). The read
 * takes no lock, so that it cannot stand in the way of a git command that runs in the clone at the same time.
 */
function readWorkTree() {
  const run = (args) => spawnSync('git', args, { cwd: REPO, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024, env: gitEnvironment() });
  const prefix = run(['rev-parse', '--show-prefix']);
  if (prefix.status !== 0 || prefix.stdout.trim() !== '') return null;
  const head = run(['rev-parse', 'HEAD']);
  const short = run(['rev-parse', '--short', 'HEAD']);
  const status = run(['--no-optional-locks', 'status', '--porcelain=v1', '-z', '--untracked-files=all']);
  if (head.status !== 0 || short.status !== 0 || status.status !== 0) return null;
  const items = uncommittedPaths(parseStatus(status.stdout)).map((item) => ({ ...item, print: printOf(path.join(REPO, item.path)) }));
  return { head: head.stdout.trim(), commit: short.stdout.trim(), items };
}

function writeReport(round) {
  const scrubber = machineScrubber();
  const report = buildReport(round, scrubber);
  const leaks = [...new Set([...scrubber.findLeaks(report.jsonText), ...scrubber.findLeaks(report.markdown)])];
  if (leaks.length > 0) throw new Error(`The report still holds ${leaks.join(', ')}. It was not written.`);
  fs.mkdirSync(REPORT_DIR, { recursive: true });
  fs.writeFileSync(path.join(REPORT_DIR, 'report.json'), report.jsonText);
  fs.writeFileSync(path.join(REPORT_DIR, 'report.md'), report.markdown);
  return report.json;
}

/**
 * macOS: asks the system not to sleep while this process lives. A round can take hours, and a laptop that sleeps
 * stops the editor in the middle of a step. caffeinate is part of macOS: -i holds off the sleep of an idle system,
 * and with -w it ends when this process ends, however that happens (manual page of caffeinate). The display may
 * still sleep, and a closed lid still sleeps the machine.
 */
function keepAwake() {
  if (process.platform !== 'darwin') return;
  const child = spawn('/usr/bin/caffeinate', ['-i', '-w', String(process.pid)], { stdio: 'ignore' });
  child.on('error', (error) => {
    console.error(`warning: could not ask macOS to stay awake (${error.message}). Keep the Mac awake during the round.`);
  });
  child.on('spawn', () => {
    console.log('macOS: the round asks the system to stay awake until it ends. Keep the lid open and the power plugged in.');
  });
  child.unref();
}

/**
 * Ctrl-C, a closed terminal window (SIGHUP) and a polite stop (SIGTERM) must not leave the editor behind. It leads
 * its own process group, so the signal does not reach it, and it would keep the project open. Only a round sets
 * these: --push runs git calls that block, and a handler would hold the signal back until the push is done.
 */
function stopEditorOnSignals() {
  for (const [signal, exitCode] of [['SIGINT', 130], ['SIGTERM', 143], ['SIGHUP', 129]]) {
    process.on(signal, () => {
      if (currentChild !== null) killTree(currentChild, 'SIGKILL');
      process.exit(exitCode);
    });
  }
}

async function runRound(values) {
  stopEditorOnSignals();
  const steps = parseStepList(values.steps);
  const timeoutMinutes = parseTimeoutMinutes(values.timeout);
  if (!fs.existsSync(PROJECT)) throw new Error(`No Unity project at ${relativeToRepo(PROJECT)}`);
  const program = resolveEditor(values.unity);
  keepAwake();
  const pathVersion = editorVersionOf(program);
  console.log(`Editor: ${pathVersion || 'version not known from its path; the round reads it from the editor log'}`);
  if (pathVersion !== '' && !pathVersion.startsWith('6000.3.')) {
    console.log(`warning: the project targets Unity 6000.3, this editor is ${pathVersion}`);
  }
  fs.mkdirSync(LOG_DIR, { recursive: true });
  fs.mkdirSync(STEP_DIR, { recursive: true });
  // The report of an earlier round goes first, so that --push never sends it when this round writes none.
  for (const name of ['report.md', 'report.json']) fs.rmSync(path.join(REPORT_DIR, name), { force: true });

  const date = new Date().toISOString();
  // The commit and the work tree before the first step: the report must say which files the round ran.
  const treeAtStart = readWorkTree();
  const results = [];
  let openFailed = false;
  for (const step of STEP_NAMES) {
    if (!steps.includes(step)) {
      results.push({ name: step, status: 'not run', summary: 'not asked for' });
      continue;
    }
    if (openFailed) {
      results.push({ name: step, status: 'skipped', summary: 'the open step failed' });
      continue;
    }
    const minutes = timeoutMinutes ?? DEFAULT_TIMEOUT_MINUTES[step];
    console.log(`[${step}] started (time limit ${minutes} min, log ${relativeToRepo(path.join(LOG_DIR, `${step}.log`))})`);
    const result = await runStep(step, program, minutes * 60_000);
    results.push(result);
    console.log(`[${step}] ${result.status} in ${result.seconds} s${result.summary ? `: ${result.summary}` : ''}`);
    if (step === 'open' && result.status !== 'pass') openFailed = true;
  }

  // The version that the editor wrote into its log is the one that ran; the path only names a folder.
  const logVersions = [...new Set(results.map((result) => result.logVersion).filter((version) => version))];
  if (logVersions.length > 1) console.log(`warning: the editor logs name more than one version: ${logVersions.join(', ')}`);
  const editorVersion = logVersions[0] ?? pathVersion;
  if (logVersions.length > 0 && pathVersion !== '' && logVersions[0] !== pathVersion) {
    console.log(`warning: the editor path names ${pathVersion}, the editor log ${logVersions[0]}; the report gives the log's version`);
  }
  if (editorVersion !== pathVersion && editorVersion !== '' && !editorVersion.startsWith('6000.3.')) {
    console.log(`warning: the project targets Unity 6000.3, this editor is ${editorVersion}`);
  }

  // The picture of the shot step first, then those of the play-mode tests (watch, scripted, projection).
  const pictures = [];
  for (const result of results) {
    if (result.picture !== undefined) pictures.push(result.picture);
    if (result.pictures !== undefined) pictures.push(...result.pictures);
  }
  // The commit of the report is the one of the start. What changed until now goes into the report as well: each
  // step compiles the files as they are when it starts.
  const report = writeReport({
    date,
    commit: treeAtStart === null ? '' : treeAtStart.commit,
    workTree: describeWorkTree(treeAtStart, readWorkTree()),
    editorVersion,
    system: systemFamily(),
    steps: results,
    pictures,
  });
  console.log(`Result: ${report.result}. Report: ${relativeToRepo(path.join(REPORT_DIR, 'report.md'))}`);
  for (const line of workTreeNotices(report.workTree, report.commit)) console.log(line);
  const logLines = report.steps.reduce((sum, step) => sum + step.errorLines.length + step.lastLines.length, 0);
  if (logLines > 0) {
    console.log(`The report holds ${logLines} line(s) of the editor logs (section "Log lines of the failed steps"). --push makes them public: read them first.`);
  }
  console.log('Next: node tools/unity/run.mjs --push');
  return report.result === 'pass' ? 0 : 1;
}

// ---------------------------------------------------------------------------------------------------------------
// --push
// ---------------------------------------------------------------------------------------------------------------

class UsageError extends Error {}

/** The identity of the commits of --push, as git reads it from the environment. pushRound sets it once. */
let identityEnv = {};

function git(args, { env = {}, input, allowFail = false } = {}) {
  // No signature: a commit of --push carries the identity of the clone and nothing else of the person (a signing
  // key set for every repository of the machine would add one).
  const result = spawnSync('git', ['-c', 'commit.gpgSign=false', ...args], {
    cwd: REPO,
    encoding: 'utf8',
    input,
    maxBuffer: 256 * 1024 * 1024,
    env: { ...gitEnvironment(), GIT_LITERAL_PATHSPECS: '1', ...identityEnv, ...env },
  });
  if (result.error) throw new Error(`git ${args[0]} did not start: ${result.error.message}`);
  if (result.status !== 0 && !allowFail) {
    throw new Error(`git ${args.join(' ')} failed (exit ${result.status}):\n${result.stderr.trim()}`);
  }
  return result;
}

/**
 * The name and the address of the commits of --push. Both go to a public place, so they must be set on purpose in
 * this clone. With no setting at all git takes the full name of the account and <user>@<host> (git-commit, section
 * "Commit information"), and a setting for every repository of a machine may not be meant for this one.
 */
function commitIdentity() {
  const read = (key) => git(['config', '--local', '--get', key], { allowFail: true }).stdout.trim();
  const name = read('user.name');
  const address = read('user.email');
  const faults = identityFaults(name, address);
  if (faults.length > 0) {
    throw new Error([
      'The commits of --push are public and carry a name and an address. Both must be set for this clone:',
      ...faults.map((fault) => `  ${fault}`),
      'Set them with your own values, without the < and the >:',
      '  git config user.name "<name>"',
      '  git config user.email "<address>"',
      'When the last commit of this branch is yours, these two lines take both values from it. They need a shell',
      'that knows $(...), so not cmd.exe:',
      '  git config user.name "$(git log -1 --format=%an)"',
      '  git config user.email "$(git log -1 --format=%ae)"',
      'Nothing was committed or pushed.',
    ].join('\n'));
  }
  return { name, address };
}

/**
 * What is wrong with the name and the address of the commits, one line for each. A value can be a text that nobody
 * replaced: a placeholder between "<" and ">", as the documents and the message above write it, or a "$(...)" that
 * the shell did not run (cmd.exe does not know it). git would put such a value into the public commits.
 */
function identityFaults(name, address) {
  const faults = [];
  for (const [key, value] of [['user.name', name], ['user.email', address]]) {
    if (value === '') {
      faults.push(`${key} is not set in this clone, or is empty`);
    } else if (/^<.*>$/.test(value)) {
      faults.push(`${key} is ${JSON.stringify(value)}: a value between < and > is a placeholder. Set the value itself, without the < and the >`);
    } else if (value.includes('$(')) {
      faults.push(`${key} is ${JSON.stringify(value)}: the shell did not run the $(...). Set the value itself`);
    }
  }
  return faults;
}

function remoteHasBranch(branch) {
  return git(['ls-remote', '--heads', 'origin', `refs/heads/${branch}`]).stdout.trim() !== '';
}

function fetchBranch(branch) {
  git(['fetch', 'origin', `+refs/heads/${branch}:refs/remotes/origin/${branch}`]);
  return git(['rev-parse', '--verify', `refs/remotes/origin/${branch}^{commit}`]).stdout.trim();
}

/** Commits `files` (paths relative to the repository) as the whole tree of a new commit on the report branch. */
function commitReportBranch(files, message) {
  const parent = remoteHasBranch(REPORT_BRANCH) ? fetchBranch(REPORT_BRANCH) : null;
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'unity-report-index-'));
  const env = { GIT_INDEX_FILE: path.join(temp, 'index') };
  try {
    git(['read-tree', '--empty'], { env });
    for (const file of files) {
      const blob = git(['hash-object', '-w', '--', file]).stdout.trim();
      git(['update-index', '--add', '--cacheinfo', '100644', blob, file], { env });
    }
    const tree = git(['write-tree'], { env }).stdout.trim();
    if (parent !== null && git(['rev-parse', `${parent}^{tree}`]).stdout.trim() === tree) {
      return { commit: null, parent };
    }
    const args = ['commit-tree', tree, '-m', message];
    if (parent !== null) args.push('-p', parent);
    const commit = git(args).stdout.trim();
    // A plain push: the new commit has the remote tip as its parent, so it is a fast-forward.
    git(['push', '--no-follow-tags', 'origin', `${commit}:refs/heads/${REPORT_BRANCH}`]);
    return { commit, parent };
  } finally {
    fs.rmSync(temp, { recursive: true, force: true });
  }
}

function pushRound() {
  if (git(['rev-parse', '--is-inside-work-tree'], { allowFail: true }).stdout.trim() !== 'true') {
    throw new Error('--push needs a git work tree.');
  }
  // Git runs in the folder of the repository, so an empty prefix says that this folder is the top of the work tree.
  // No path is compared: on Windows, git and Node can spell the same folder with a different drive letter case.
  if (git(['rev-parse', '--show-prefix']).stdout.trim() !== '') throw new Error('--push must run in the repository that holds this tool.');
  const branch = git(['symbolic-ref', '--quiet', '--short', 'HEAD'], { allowFail: true }).stdout.trim();
  if (branch === '') throw new Error('--push needs a checked-out branch (HEAD is detached).');
  if (branch === REPORT_BRANCH) throw new Error(`--push does not run on the branch ${REPORT_BRANCH}.`);

  // Every commit of --push (the report, the files of the branch, the rebase) carries the identity of this clone.
  // It is given to git in the environment, so that an identity from the shell cannot take its place.
  const identity = commitIdentity();
  identityEnv = {
    GIT_AUTHOR_NAME: identity.name,
    GIT_AUTHOR_EMAIL: identity.address,
    GIT_COMMITTER_NAME: identity.name,
    GIT_COMMITTER_EMAIL: identity.address,
    TZ: 'UTC', // the commits give their time in UTC, as the report does, not with the offset of the machine
  };
  console.log(`The commits of --push carry: ${identity.name} <${identity.address}>`);

  const scrubber = machineScrubber();

  // 1. The report: it must exist and hold no private text.
  const reportJsonPath = path.join(REPORT_DIR, 'report.json');
  const reportMdPath = path.join(REPORT_DIR, 'report.md');
  if (!fs.existsSync(reportJsonPath) || !fs.existsSync(reportMdPath)) {
    throw new Error('No report: run node tools/unity/run.mjs first.');
  }
  const reportJsonText = fs.readFileSync(reportJsonPath, 'utf8');
  const reportMdText = fs.readFileSync(reportMdPath, 'utf8');
  const reportLeaks = [...new Set([...scrubber.findLeaks(reportJsonText), ...scrubber.findLeaks(reportMdText)])];
  if (reportLeaks.length > 0) throw new Error(`The report holds ${reportLeaks.join(', ')}. Nothing was pushed.`);
  const report = JSON.parse(reportJsonText);
  const reportFiles = [relativeToRepo(reportMdPath), relativeToRepo(reportJsonPath)];
  for (const picture of report.pictures ?? []) {
    const file = path.resolve(REPORT_DIR, picture.file);
    const inside = path.relative(REPORT_DIR, file);
    if (inside.startsWith('..') || path.isAbsolute(inside)) throw new Error(`The picture ${picture.file} is outside unity/Report/.`);
    if (fs.existsSync(file)) reportFiles.push(relativeToRepo(file));
  }

  // 2. What stands in the way of a commit to the current branch. None of it stops the report: the report is the
  //    only way the result of a round comes back, so it is pushed first.
  const entries = parseStatus(git(['status', '--porcelain=v1', '-z', '--untracked-files=all']).stdout);
  const others = entries.filter((entry) => classifyPath(entry.path) === 'other');
  const toCommit = [...new Set(entries.filter((entry) => classifyPath(entry.path) === 'commit').map((entry) => entry.path))];
  // `blockers` is said on this machine. `publicBlockers` goes into the message of the report's commit, which is
  // public: it names only the paths of the Unity project, because those tell which file of Unity the round does
  // not know. The name of another file of the work tree stays on the machine.
  const blockers = [];
  const publicBlockers = [];
  const block = (...lines) => {
    blockers.push(...lines);
    publicBlockers.push(...lines);
  };
  if (others.length > 0) {
    const head = 'The work tree has changes that the round may not commit. Commit, stash or remove them first:';
    const row = (entry) => `  ${entry.code} ${entry.path}`;
    const inProject = others.filter((entry) => entry.path.replaceAll('\\', '/').startsWith('unity/'));
    blockers.push(head, ...others.map(row));
    publicBlockers.push(head, ...inProject.map(row));
    if (inProject.length < others.length) publicBlockers.push(`  and ${others.length - inProject.length} changed path(s) outside unity/`);
  }

  // 3. The files for the current branch: no private text, no cloud project id, no organisation id.
  const problems = [];
  for (const file of toCommit) {
    const full = path.join(REPO, file);
    if (!fs.existsSync(full)) continue; // a deletion
    problems.push(...commitFileProblems(file, fs.readFileSync(full), scrubber));
  }
  if (problems.length > 0) block('These files need a look first:', ...problems.map((problem) => `  ${problem}`));

  // 4. The current branch must not hold local commits that are not on the remote: --push pushes only its own.
  //    This is the first call that reaches origin, so a question of git for a sign-in comes here.
  console.log('Contacting origin. Git may ask you to sign in to the git host.');
  const remoteBranch = remoteHasBranch(branch);
  if (remoteBranch) {
    fetchBranch(branch);
    const ahead = Number(git(['rev-list', '--count', `refs/remotes/origin/${branch}..HEAD`]).stdout.trim());
    if (ahead > 0) block(`The branch ${branch} has ${ahead} local commit(s) that are not on origin. Push or drop them first.`);
  } else {
    // Origin has no branch of this name. A push would send every commit of the branch that origin does not have.
    const unknown = Number(git(['rev-list', '--count', 'HEAD', '--not', '--remotes=origin']).stdout.trim());
    if (unknown > 0) block(`The branch ${branch} is not on origin and has ${unknown} commit(s) that origin does not have. Push the branch yourself first.`);
  }

  // 5. The report branch. When something blocks the commit to the current branch, the message of the report's
  //    commit says what, so that the reader of the report branch knows it too.
  const subject = `Unity test round: ${report.result}, ${report.editorVersion || 'editor unknown'}, ${report.system}, ${report.date}`;
  const message = scrubber.scrub(blockers.length === 0
    ? subject
    : `${subject}\n\nThe files that Unity made were not committed to ${branch}:\n${publicBlockers.join('\n')}`);
  const { commit: reportCommit } = commitReportBranch(reportFiles, message);
  if (reportCommit === null) console.log(`The report is the same as on ${REPORT_BRANCH}: nothing pushed there.`);
  else console.log(`Pushed the report (${reportFiles.length} file(s)) to ${REPORT_BRANCH}: commit ${reportCommit.slice(0, 12)}.`);
  if (blockers.length > 0) {
    console.error(`Nothing was committed to ${branch}. The report is on ${REPORT_BRANCH}.\n${blockers.join('\n')}`);
    return 2;
  }

  // 6. The current branch.
  if (toCommit.length === 0) {
    console.log(`No .meta file, pipeline setting, project setting or package lock changed: nothing to commit on ${branch}.`);
    return 0;
  }
  git(['add', '-A', '--pathspec-from-file=-', '--pathspec-file-nul'], { input: toCommit.join('\0') });
  const staged = git(['diff', '--cached', '--name-only', '-z']).stdout.split('\0').filter((p) => p !== '');
  const strays = staged.filter((p) => classifyPath(p) !== 'commit');
  if (strays.length > 0) throw new Error(`The index holds other files: ${strays.join(', ')}. Nothing was committed.`);
  git(['commit', '-m', 'Unity: .meta files, pipeline settings, project settings and package files from a test round', '-m',
    'Written by node tools/unity/run.mjs --push on a machine with Unity.']);
  const commit = git(['rev-parse', 'HEAD']).stdout.trim();
  console.log(`Committed ${staged.length} file(s) to ${branch}: commit ${commit.slice(0, 12)}.`);
  if (remoteBranch) {
    git(['pull', '--rebase', 'origin', branch]);
    console.log(`Pulled ${branch} from origin with rebase.`);
  }
  git(['push', '--no-follow-tags', 'origin', `refs/heads/${branch}:refs/heads/${branch}`]);
  console.log(`Pushed ${branch} to origin.`);
  return 0;
}

// ---------------------------------------------------------------------------------------------------------------
// Self-test
// ---------------------------------------------------------------------------------------------------------------

function selfTest() {
  const cases = [];
  const check = (name, fn) => {
    try {
      fn();
      cases.push({ name, ok: true });
    } catch (error) {
      cases.push({ name, ok: false, error: error.message });
    }
  };
  const expect = (condition, message) => {
    if (!condition) throw new Error(message);
  };

  check('compiler errors: form, duplicates, warnings, Windows paths', () => {
    const log = [
      'Refreshing native plugins',
      "Assets/Rts/Game/UnitVisual.cs(12,34): error CS0103: The name 'colour' does not exist in the current context",
      "Assets/Rts/Game/UnitVisual.cs(12,34): error CS0103: The name 'colour' does not exist in the current context",
      'Assets/Rts/Game/UnitVisual.cs(20,1): warning CS0168: The variable is declared but never used',
      'Assets\\Rts\\Editor\\Shots.cs(7,5): error CS0246: The type or namespace name \'Foo\' could not be found',
      'error CS2001: Source file could not be found.',
    ].join('\r\n');
    const errors = findCompilerErrors(log);
    expect(errors.length === 3, `3 errors expected, got ${errors.length}`);
    expect(errors[0].file === 'Assets/Rts/Game/UnitVisual.cs' && errors[0].line === 12 && errors[0].column === 34, 'first error');
    expect(errors[0].code === 'CS0103', 'first code');
    expect(errors[1].file === 'Assets/Rts/Editor/Shots.cs' && errors[1].code === 'CS0246', 'second error');
    expect(errors[2].file === '' && errors[2].code === 'CS2001', 'error without a file');
  });

  check('error excerpt: only error lines, each once, at most the limit', () => {
    const log = ['ok', 'Error: one', 'fine', 'Error: one', 'NullReferenceException: x', 'Aborting batchmode due to failure'].join('\n');
    const lines = errorExcerpt(log, 2);
    expect(lines.length === 2 && lines[0].startsWith('NullReference') && lines[1].startsWith('Aborting'), JSON.stringify(lines));
  });

  const sampleXml = `<?xml version="1.0" encoding="utf-8"?>
<test-run id="2" testcasecount="3" result="Failed(Child)" total="3" passed="2" failed="1" inconclusive="0" skipped="0" asserts="0">
  <test-suite type="Assembly" name="Rts.Tests.Editor.dll" result="Failed">
    <test-case id="1001" name="ParsesModels" fullname="Rts.Tests.ManifestTests.ParsesModels" result="Passed" duration="0.01" />
    <test-case id="1002" name="Case(&quot;a&gt;b&quot;)" fullname="Rts.Tests.ManifestTests.Case(&quot;a>b&quot;)" result="Passed"></test-case>
    <test-case id="1003" name="FindsTurret" fullname="Rts.Tests.ManifestTests.FindsTurret" result="Failed" label="">
      <failure>
        <message><![CDATA[  Expected: "Turret"
  But was:  null
]]></message>
        <stack-trace><![CDATA[at Rts.Tests.ManifestTests.FindsTurret ()]]></stack-trace>
      </failure>
    </test-case>
  </test-suite>
</test-run>`;
  check('last lines of a step that crashed or hung, and the version in the log header', () => {
    const header = 'Built from \'6000.3/staging\' branch; Version is \'6000.3.2f1 (0a1b2c3d4e5f) revision 1\'; Build Type \'Release\'';
    const crash = [header, '[Licensing::Module] Error: Access token is unavailable', 'Received signal SIGSEGV', 'Crash!!!'].join('\n');
    const result = evaluateStep('match', { exitCode: 1, logText: crash, stepJson: null });
    expect(result.status === 'fail' && result.errorLines.length === 1 && result.lastLines.at(-1) === 'Crash!!!', JSON.stringify(result));
    const hang = evaluateStep('setup', { exitCode: null, signal: 'SIGTERM', timedOut: true, logText: 'Error: z\nwaiting', stepJson: null });
    expect(hang.lastLines.join() === 'Error: z,waiting', JSON.stringify(hang.lastLines));
    const said = evaluateStep('setup', { exitCode: 1, logText: 'x\nError: y', stepJson: { ok: false, error: 'e' } });
    expect(said.errorLines.join() === 'Error: y' && said.lastLines.length === 0, 'a step file and an error line: no last lines');
    const silent = evaluateStep('setup', { exitCode: 1, logText: 'x\ny', stepJson: { ok: false, error: 'e' } });
    expect(silent.errorLines.length === 0 && silent.lastLines.join() === 'x,y', 'no error line: the last lines');
    expect(evaluateStep('open', { exitCode: 0, logText: 'Error: y' }).lastLines.length === 0, 'a passed step: no lines');
    expect(editorVersionInLog(crash) === '6000.3.2f1' && editorVersionInLog('no header') === '', 'version in the log');
  });

  check('test results: counts and failures', () => {
    const tests = parseTestResults(sampleXml);
    expect(tests.total === 3 && tests.passed === 2 && tests.failed === 1, JSON.stringify(tests));
    expect(tests.failures.length === 1, 'one failure');
    expect(tests.failures[0].name === 'Rts.Tests.ManifestTests.FindsTurret', tests.failures[0].name);
    expect(tests.failures[0].message.startsWith('Expected: "Turret"'), tests.failures[0].message);
  });
  check('test results: a file without <test-run> is an error', () => {
    let threw = false;
    try {
      parseTestResults('<xml/>');
    } catch {
      threw = true;
    }
    expect(threw, 'no error');
  });

  const scrubber = makeScrubber({
    repos: ['/Users/sam/work/game'],
    homes: ['/Users/sam'],
    users: ['sam'],
    hosts: ['sams-box.local'],
  });
  check('scrubber: folders, names, word edges', () => {
    const text = 'Loaded /Users/sam/work/game/unity/Assets/x.cs and /users/SAM/Library/Unity; user sam on sams-box; samsung';
    const out = scrubber.scrub(text);
    expect(out === 'Loaded <repo>/unity/Assets/x.cs and <home>/Library/Unity; user <user> on <host>; samsung', out);
    expect(scrubber.findLeaks(out).length === 0, `leaks: ${scrubber.findLeaks(out)}`);
    expect(scrubber.findLeaks('at /Users/sam/x').includes('the home folder'), 'home not found');
    expect(scrubber.findLeaks('by sam.').includes('the user name'), 'user not found');
    expect(scrubber.findLeaks('host sams-box.local').includes('the host name'), 'host not found');
  });
  check('scrubber: Windows folders, both slashes, JSON escapes', () => {
    const windows = makeScrubber({ repos: ['C:\\Users\\Sam\\game'], homes: ['C:\\Users\\Sam'], users: ['Sam'], hosts: [] });
    const out = windows.scrub('C:/Users/Sam/game/unity and c:\\users\\sam\\AppData');
    expect(out === '<repo>/unity and <home>\\AppData', out);
    const json = JSON.stringify({ path: 'C:\\Users\\Sam\\game\\x' });
    expect(windows.findLeaks(json).includes('the repository folder'), 'escaped path not found');
    expect(windows.findLeaks(JSON.stringify(windows.scrubValue({ path: 'C:\\Users\\Sam\\game\\x' }))).length === 0, 'scrubValue');
  });

  check('scrubber: an e-mail address, an IP address and an id are replaced; package ids and versions stay', () => {
    const cases = [
      ['no entitlement for sam.doe+unity@mail.example.org now', 'no entitlement for <email> now'],
      ['git@example.com:owner/game.git', '<email>:owner/game.git'],
      ['Packages/com.unity.inputsystem@1.20.1/InputSystem/Keyboard.cs(12,3)', null],
      ['Library/PackageCache/com.unity.render-pipelines.universal@a55da47cc43f/Shaders/Lit.shader', null],
      ['[IP] 192.168.1.23 [Port] 55504 [Id] OSXEditor(0,box)', '[IP] <ip> [Port] 55504 [Id] OSXEditor(0,box)'],
      ['Host joined multi-casting on [225.0.0.222:54997]', 'Host joined multi-casting on [<ip>:54997]'],
      ['mscorlib, Version=4.0.0.0, Culture=neutral, PublicKeyToken=b77a5c561934e089', null],
      ['Unity 6000.3.2f1 with the package 17.3.0 and the tool v1.2.3.4', null],
      ['Machine Id: QxXa8+/b3kLmN0pQ==', 'Machine Id: <id>'],
      ['External correlation Id: "0b4e7a1c-55aa-4d0e-9a53-000000000000"', 'External correlation Id: <id>'],
      ['(Machine Id: QxXa8b3kLmN0pQ9z)', '(Machine Id: <id>)'],
      ['Process Id: 4242, entity Id: 17', null],
      ['Serial number assigned to: "F4-ABCD-1234-EFGH-5678"', 'Serial number assigned to: <id>'],
      ['SerializationException: the type Rts.Game.MatchBoot is not marked as serializable', null],
      // The end of a sentence, and a number after "=".
      ['Connecting to 192.168.1.23.', 'Connecting to <ip>.'],
      ['peer=10.0.0.7, port=4242', 'peer=<ip>, port=4242'],
      ['Assembly Version 4.0.0.0 and build 1.2.3.4.5 and 300.1.2.3', null],
      // Ids in a name and in JSON; a serial in a name. An asset id of Unity stays.
      ['machineId=QxXa8b3kLmN0pQ9z', 'machineId=<id>'],
      ['{"machineId":"QxXa8b3kLmN0pQ9z","ok":true}', '{"machineId":<id>,"ok":true}'],
      ['cloudProjectId: 0b4e7a1c-55aa-4d0e-9a53-000000000000', 'cloudProjectId: <id>'],
      ['serialNumber=F4ABCD1234EFGH', 'serialNumber=<id>'],
      ['{fileID: 2100000000, guid: 0000000000000000f000000000000000, type: 0}', null],
      // A file name with a size suffix is not an address.
      ['Assets/Icons/button@2x.png(3,4): error', null],
    ];
    for (const [line, expected] of cases) {
      const out = scrubber.scrub(line);
      expect(out === (expected ?? line), `${line} -> ${out}`);
    }
    expect(scrubber.findLeaks('jo.doe@mail.example.org at 192.168.1.23, Machine Id: QxXa8b3kLmN0pQ9z').length === 0, 'a pattern must not stop a report');
    expect(scrubber.scrub('mail sam@sams-box.local') === 'mail <email>', 'an address with the user name and the host name is one <email>');
    const value = scrubber.scrubValue({ lines: ['at 10.0.0.7', { mail: 'a.b@example.org' }], count: 3 });
    expect(JSON.stringify(value) === '{"lines":["at <ip>",{"mail":"<email>"}],"count":3}', JSON.stringify(value));
  });
  check('report: a log line is cut after the private texts are replaced, not before', () => {
    // The private text crosses the cut: a line that is cut first would keep "/Use" or "sam@s", and no rule would
    // find such a piece.
    const filler = 'x'.repeat(MAX_LINE_LENGTH - 12);
    const logText = `Error: ${filler} /Users/sam/work/game/unity/Assets/x.cs failed\nlast ${filler} sam@sams-box.local`;
    const failed = evaluateStep('setup', { exitCode: 1, logText, stepJson: null });
    expect(failed.errorLines[0].length > MAX_LINE_LENGTH && failed.lastLines.at(-1).endsWith('sam@sams-box.local'), 'the step keeps whole lines');
    const report = buildReport({ date: 'd', system: 's', steps: [failed], pictures: [] }, scrubber);
    const lines = [...report.json.steps[0].errorLines, ...report.json.steps[0].lastLines];
    expect(lines.every((line) => line.length <= MAX_LINE_LENGTH + 4), 'a line is too long');
    expect(lines.every((line) => !/Users|sam|box/i.test(line)), lines.join(' | '));
    expect(report.json.steps[0].errorLines[0].endsWith(' <rep ...') && report.json.steps[0].lastLines.at(-1).endsWith(' <email ...'), lines.map((line) => line.slice(-12)).join(' | '));
    expect(scrubber.findLeaks(report.jsonText).length === 0 && scrubber.findLeaks(report.markdown).length === 0, 'leaks');
  });
  check('scrubber: the other names of a Mac are replaced and never stop a report', () => {
    const mac = makeScrubber({ users: ['sam'], hosts: ['box.lan'], computers: ['Sams-Laptop', 'Sam\u2019s Laptop', 'Mac'], fullNames: ['Alex Doe', 'Al'] });
    const out = mac.scrub('host Sams-Laptop.local, name "Sam\u2019s Laptop", licence of Alex Doe, user sam on box, a Mac, by Al');
    expect(out === 'host <host>.local, name "<host>", licence of <user>, user <user> on <host>, a Mac, by Al', out);
    expect(mac.findLeaks('the laptop of Alex Doe is Sams-Laptop').length === 0, 'a computer name or a full name must not stop a report');
    expect(mac.findLeaks('user sam').join() === 'the user name' && mac.findLeaks('on box.lan').join() === 'the host name', 'the user name and the host name still stop it');
  });

  check('editor versions: newest 6000.3 final release', () => {
    const names = ['6000.3.1f1', '6000.3.10f1', '6000.3.10f2', '6000.4.0f1', '6000.3.12b1', '2022.3.5f1', 'notes'];
    expect(pickNewestEditor(names) === '6000.3.10f2', String(pickNewestEditor(names)));
    expect(pickNewestEditor(['6000.4.0f1']) === null, 'other minor');
    expect(parseUnityVersion('6000.3.2f1').patch === 2, 'parse');
    expect(editorExecutable('/A/6000.3.2f1', 'darwin').endsWith(path.join('Unity.app', 'Contents', 'MacOS', 'Unity')), 'mac path');
  });

  check('editor command lines of the steps', () => {
    const log = path.join(LOG_DIR, 'x.log');
    for (const step of STEP_NAMES) {
      const args = editorArguments(step, log);
      expect(args[0] === '-batchmode' && args.includes('-projectPath') && args.includes('-logFile'), `${step}: common`);
      expect(!args.includes('-nographics'), `${step}: -nographics`);
      expect(args.includes('-quit') === (step !== 'tests' && step !== 'playtests'), `${step}: -quit`);
    }
    const tests = editorArguments('tests', log);
    expect(tests.includes('-runTests') && tests[tests.indexOf('-testPlatform') + 1] === 'EditMode'
      && tests[tests.indexOf('-testResults') + 1] === TEST_RESULTS, 'tests');
    const playtests = editorArguments('playtests', log);
    expect(playtests.includes('-runTests') && playtests[playtests.indexOf('-testPlatform') + 1] === 'PlayMode'
      && playtests[playtests.indexOf('-testResults') + 1] === PLAY_TEST_RESULTS, 'playtests');
    expect(editorArguments('shot', log).at(-1) === 'Rts.Editor.BatchEntry.ModelRowShot', 'shot method');
    expect(editorArguments('setup', log).at(-1) === 'Rts.Editor.BatchEntry.Setup', 'setup method');
    expect(editorArguments('models', log).at(-1) === 'Rts.Editor.BatchEntry.Models', 'models method');
    expect(editorArguments('match', log).at(-1) === 'Rts.Editor.BatchEntry.Match', 'match method');
  });

  check('step files: names of the editor methods', () => {
    expect(isStepFileOf('shot', 'ModelRowShot.json') && isStepFileOf('shot', 'shot.json'), 'shot');
    expect(isStepFileOf('setup', 'Setup.json') && !isStepFileOf('setup', 'models.json'), 'setup');
    expect(isStepFileOf('models', 'models.json') && !isStepFileOf('models', 'models.txt'), 'models');
    expect(isStepFileOf('match', 'Match.json') && isStepFileOf('match', 'match.json'), 'match');
    expect(!isStepFileOf('match', 'models.json') && !isStepFileOf('models', 'match.json'), 'match and models apart');
  });

  check('step list: the order of the contract and a time limit for each step', () => {
    const steps = parseStepList('playtests,match');
    expect(steps.length === 2 && steps[0] === 'match' && steps[1] === 'playtests', JSON.stringify(steps));
    for (const step of STEP_NAMES) {
      expect(Number.isFinite(DEFAULT_TIMEOUT_MINUTES[step]) && DEFAULT_TIMEOUT_MINUTES[step] > 0, `${step}: no time limit`);
    }
  });

  check('models step: a missing type and a placeholder fail', () => {
    const stepJson = {
      step: 'models', ok: true, seconds: 3, error: '',
      details: {
        results: [
          { typeId: 'vehicle_tank', modelId: 'tank-zsky', ok: true, error: '', triangles: 2796, sizeX: 2.3, sizeY: 0.811, sizeZ: 0.941 },
          { typeId: 'infantry_rifle', modelId: 'soldier', ok: true, placeholder: true, error: '', triangles: 12, sizeX: 1, sizeY: 1, sizeZ: 1 },
        ],
      },
    };
    const result = evaluateStep('models', { exitCode: 0, logText: '', stepJson, unitTypes: ['vehicle_tank', 'infantry_rifle', 'structure_hq'] });
    expect(result.status === 'fail', result.status);
    expect(result.summary.includes('infantry_rifle: placeholder') && result.summary.includes('structure_hq: no row'), result.summary);
    expect(result.models.length === 2 && result.models[0].ok, 'rows');
    const good = { ...stepJson, details: { results: [stepJson.details.results[0]] } };
    expect(evaluateStep('models', { exitCode: 0, logText: '', stepJson: good, unitTypes: ['vehicle_tank'] }).status === 'pass', 'good models');
  });

  check('models step: a box of a type not in units.json passes', () => {
    const stepJson = {
      step: 'models', ok: true, seconds: 3, error: '',
      details: {
        results: [
          { typeId: 'vehicle_tank', modelId: 'tank-zsky', ok: true, placeholder: false, error: '', triangles: 2796, sizeX: 2.3, sizeY: 0.811, sizeZ: 0.941 },
          { typeId: 'new_type', modelId: null, ok: true, placeholder: true, error: '', triangles: 12, sizeX: 1, sizeY: 1, sizeZ: 1 },
        ],
      },
    };
    const result = evaluateStep('models', { exitCode: 0, logText: '', stepJson, unitTypes: ['vehicle_tank'] });
    expect(result.status === 'pass', result.summary);
    const box = result.models.find((row) => row.typeId === 'new_type');
    expect(box.ok && box.box && box.error === 'box (no model)', JSON.stringify(box));
    const report = buildReport({ date: 'd', system: 's', steps: [result], pictures: [] }, scrubber);
    expect(report.markdown.includes('| new_type |  | ok | 12 | 1.000, 1.000, 1.000 | box (no model) |'), 'box row');
  });

  const passingXml = `<?xml version="1.0" encoding="utf-8"?>
<test-run id="2" testcasecount="3" result="Passed" total="3" passed="3" failed="0" inconclusive="0" skipped="0">
  <test-case id="1" fullname="Rts.Tests.Play.PlayMatchTests.WatchedMatchEndsAsTheOracleSays" result="Passed" />
  <test-case id="2" fullname="Rts.Tests.Play.PlayMatchTests.ScriptedMatchOfAPersonPlays" result="Passed" />
  <test-case id="3" fullname="Rts.Tests.Play.PlayMatchTests.ProjectionMatchesUnity" result="Passed" />
</test-run>`;
  const oracle = { winner: 1, reason: 'elimination', ticks: 6314, finalHash: 2581276989 };
  const watchState = {
    test: 'watch', ok: true, fault: '', seconds: 41.5, frames: 1830, result: { ...oracle }, expected: { ...oracle },
    pictures: ['play/watch-start.png', 'play/watch-end.png'],
  };
  const goodPictures = [
    { file: 'play/watch-start.png', width: 1920, height: 1080, colours: 40000 },
    { file: 'play/watch-end.png', width: 1920, height: 1080, colours: 40000 },
  ];
  check('playtests: results, states and pictures', () => {
    const failed = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: sampleXml, states: [{ file: 'play/watch.json', json: watchState }], pictures: goodPictures });
    expect(failed.status === 'fail' && failed.summary.includes('1 of 3 test(s) failed'), failed.summary);
    const good = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states: [{ file: 'play/watch.json', json: watchState }], pictures: goodPictures });
    expect(good.status === 'pass', good.summary);
    expect(good.match.watch.result.winner === 1 && good.match.scripted === null && good.pictures.length === 2, JSON.stringify(good.match));
    expect(good.tests.total === 3, 'counts');
    const small = [goodPictures[0], { file: 'play/watch-end.png', width: 800, height: 600, colours: 40000 }];
    const wrongSize = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states: [{ file: 'play/watch.json', json: watchState }], pictures: small });
    expect(wrongSize.status === 'fail' && wrongSize.summary.includes('play/watch-end.png has 800 x 600 pixels'), wrongSize.summary);
    const missing = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states: [{ file: 'play/watch.json', json: watchState }], pictures: [goodPictures[0]] });
    expect(missing.status === 'fail' && missing.summary.includes('play/watch-end.png: not among'), missing.summary);
    const none = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states: [], pictures: [] });
    expect(none.status === 'fail' && none.summary.includes('no states file'), none.summary);
    const broken = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states: [{ file: 'play/watch.json', error: 'Unexpected end of JSON input' }], pictures: [] });
    expect(broken.status === 'fail' && broken.summary.includes('play/watch.json: not valid JSON'), broken.summary);
    const thrown = { ...watchState, ok: false, fault: 'the test threw System.Exception: x\n  at A.B () in /a/b.cs:1', pictures: [] };
    const stack = evaluateStep('playtests', { exitCode: 2, logText: '', testXml: sampleXml, states: [{ file: 'play/watch.json', json: thrown }], pictures: [] });
    expect(stack.summary.includes('; watch: the test threw System.Exception: x;') && stack.match.watch.fault === thrown.fault, stack.summary);
    const outside = { ...watchState, pictures: ['../../x.png'] };
    const escape = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states: [{ file: 'play/watch.json', json: outside }], pictures: [] });
    expect(escape.status === 'fail' && escape.pictures.length === 0, escape.summary);
  });

  check('match step: the match scene first in the build list', () => {
    const details = {
      materials: [{ name: 'Fog', shader: 'Sprites/Default', path: 'Assets/Rts/Generated/Resources/Rts/Materials/Fog.mat', renderQueue: 2900 }],
      scene: MATCH_SCENE, firstBuildScene: MATCH_SCENE, matchTypes: 8, prefabs: 8, modelsRebuilt: false,
    };
    const good = evaluateStep('match', { exitCode: 0, logText: '', stepJson: { step: 'match', ok: true, error: '', details } });
    expect(good.status === 'pass' && good.matchAssets.materials[0].renderQueue === 2900, good.summary);
    const other = { ...details, firstBuildScene: 'Assets/Scenes/Other.unity' };
    const bad = evaluateStep('match', { exitCode: 0, logText: '', stepJson: { step: 'match', ok: true, error: '', details: other } });
    expect(bad.status === 'fail' && bad.summary.includes('Assets/Scenes/Other.unity'), bad.summary);
  });

  check('shot step: size and colours', () => {
    const stepJson = { step: 'shot', ok: true, seconds: 5, error: '', details: {} };
    const few = evaluateStep('shot', { exitCode: 0, logText: '', stepJson, picture: { file: 'model-row.png', width: 1920, height: 1080, colours: 5 } });
    expect(few.status === 'fail' && few.summary.includes('5 colours'), few.summary);
    const good = evaluateStep('shot', { exitCode: 0, logText: '', stepJson, picture: { file: 'model-row.png', width: 1920, height: 1080, colours: 40000 } });
    expect(good.status === 'pass', good.summary);
    const none = evaluateStep('shot', { exitCode: 1, logText: '', stepJson: null, picture: null });
    expect(none.status === 'fail' && none.summary.includes('no step file') && none.summary.includes('no picture'), none.summary);
  });

  check('open and tests steps', () => {
    const log = 'Assets/Rts/Game/A.cs(1,2): error CS1002: ; expected';
    const open = evaluateStep('open', { exitCode: 1, logText: log });
    expect(open.status === 'fail' && open.compilerErrors.length === 1 && open.errorLines.length === 1, JSON.stringify(open));
    expect(evaluateStep('open', { exitCode: 0, logText: 'done' }).status === 'pass', 'clean open');
    const tests = evaluateStep('tests', { exitCode: 2, logText: '', testXml: sampleXml });
    expect(tests.status === 'fail' && tests.tests.failed === 1, tests.summary);
    expect(evaluateStep('tests', { exitCode: 0, logText: '', testXml: null }).summary === 'no result file', 'no file');
    expect(evaluateStep('setup', { exitCode: null, timedOut: true, logText: '', stepJson: null }).summary.startsWith('stopped at the time limit'), 'timeout');
  });

  check('colour count of a picture written and read with tools/lib/png.mjs', () => {
    const width = 40;
    const height = 30;
    const data = new Uint8Array(width * height * 4);
    for (let i = 0; i < width * height; i++) {
      data[i * 4] = i % 256;
      data[i * 4 + 1] = Math.floor(i / 256);
      data[i * 4 + 2] = 7;
      data[i * 4 + 3] = i % 2 === 0 ? 255 : 128; // alpha does not make a new colour
    }
    const image = decodePng(encodePng({ width, height, channels: 4, data }));
    expect(countColours(image) === width * height, String(countColours(image)));
    const grey = decodePng(encodePng({ width: 4, height: 1, channels: 1, data: Uint8Array.of(0, 0, 9, 255) }));
    expect(countColours(grey) === 3, String(countColours(grey)));
  });

  check('report: built, scrubbed, no leaks, tables', () => {
    const steps = [
      evaluateStep('open', { exitCode: 0, logText: '' }),
      { ...evaluateStep('setup', { exitCode: 1, logText: 'Error at /Users/sam/work/game/unity/Assets/x.cs by sam', stepJson: { ok: false, error: 'failed at /Users/sam/tmp' } }), seconds: 4, exitCode: 1 },
      evaluateStep('tests', { exitCode: 2, logText: '', testXml: sampleXml }),
      { name: 'models', status: 'not run', summary: 'not asked for' },
      { name: 'shot', status: 'skipped', summary: 'the open step failed' },
    ];
    const report = buildReport({ date: '2026-12-07T10:00:00.000Z', commit: 'abc1234', editorVersion: '6000.3.2f1', system: 'macOS arm64', steps, pictures: [] }, scrubber);
    expect(scrubber.findLeaks(report.jsonText).length === 0, `json leaks ${scrubber.findLeaks(report.jsonText)}`);
    expect(scrubber.findLeaks(report.markdown).length === 0, `markdown leaks ${scrubber.findLeaks(report.markdown)}`);
    const json = JSON.parse(report.jsonText);
    expect(json.result === 'fail' && json.steps.length === 5 && json.tests.failed === 1, 'json shape');
    expect(json.steps[1].summary.includes('<home>/tmp'), json.steps[1].summary);
    expect(report.markdown.includes('| setup | fail | 4 | 1 |'), 'step row');
    expect(report.markdown.includes('&lt;home&gt;/tmp'), 'token escaped in markdown');
    expect(report.markdown.includes('## Log lines of the failed steps') && report.markdown.includes('### setup\n\nError lines:')
      && report.markdown.includes('<repo>/unity/Assets/x.cs by <user>') && json.steps[1].lastLines.length === 0, 'error lines');
    expect(report.markdown.includes('Rts.Tests.ManifestTests.FindsTurret'), 'failed test');
    expect(report.markdown.includes('## Edit-mode tests') && json.playTests === null && json.match === null, 'edit-mode only');
  });

  check('report: match and play-mode sections', () => {
    const scripted = {
      test: 'scripted', ok: false, fault: 'frame 451: no unit at /Users/sam/work/game/unity/Report/play', seconds: 95.2, frames: 3600, tick: 7200, over: false,
      shots: [{ frame: 451, tick: 300, picture: 'play/scripted-tick-000300.png' }],
      pictures: ['play/scripted-tick-000300.png'],
    };
    const states = [
      { file: 'play/scripted.json', json: scripted },
      { file: 'play/watch.json', json: watchState },
    ];
    const pictures = [...goodPictures, { file: 'play/scripted-tick-000300.png', width: 1920, height: 1080, colours: 2000 }];
    const playtests = evaluateStep('playtests', { exitCode: 0, logText: '', testXml: passingXml, states, pictures });
    const details = { materials: [], scene: MATCH_SCENE, firstBuildScene: MATCH_SCENE, matchTypes: 8, prefabs: 8, modelsRebuilt: true };
    const match = evaluateStep('match', { exitCode: 0, logText: '', stepJson: { ok: true, error: '', details } });
    const report = buildReport({
      date: 'd', system: 's', steps: [match, playtests], pictures: playtests.pictures,
    }, scrubber);
    const md = report.markdown;
    expect(md.includes('## Play-mode tests') && md.includes('## Match') && md.includes('## Edit-mode tests'), 'sections');
    expect(md.includes('| Oracle | 1 | elimination | 6314 | 2581276989 |') && md.includes('| Unity | 1 | elimination | 6314 | 2581276989 |'), 'watch rows');
    expect(md.includes('| 451 | 300 | `play/scripted-tick-000300.png` |'), 'shot row');
    expect(md.includes('`play/watch-end.png`: 1920 x 1080 pixels') && md.includes('### Projection\n\nNone.'), 'pictures and a missing test');
    expect(playtests.summary.includes('scripted: frame 451') && playtests.pictures[0].file === 'play/watch-start.png', playtests.summary);
    expect(scrubber.findLeaks(report.jsonText).length === 0 && scrubber.findLeaks(md).length === 0, 'leaks');
    const json = JSON.parse(report.jsonText);
    expect(json.playTests.total === 3 && json.match.scripted.fault.includes('<repo>/unity/Report/play'), 'json');
    expect(json.matchAssets.modelsRebuilt === true && json.tests === null, 'match assets');
  });

  check('push: classification of changed paths', () => {
    expect(classifyPath('unity/Assets/Rts/Game/UnitVisual.cs.meta') === 'commit', 'meta');
    expect(classifyPath('unity/Assets/Rts/Generated/Prefabs/x.prefab') === 'generated', 'generated');
    expect(classifyPath('unity/Assets/Rts/Generated.meta') === 'generated', 'generated meta');
    expect(classifyPath('unity/ProjectSettings/ProjectSettings.asset') === 'commit', 'settings');
    expect(classifyPath('unity/Packages/packages-lock.json') === 'commit', 'lock');
    expect(classifyPath('unity/Packages/manifest.json') === 'commit', 'manifest');
    expect(classifyPath('unity/Report/report.md') === 'report', 'report');
    expect(classifyPath('unity/Assets/Rts/Game/UnitVisual.cs') === 'other', 'source');
    expect(classifyPath('unity/ProjectSettings/EditorBuildSettings.asset') === 'generated', 'build list');
    expect(classifyPath('unity/Assets/StreamingAssets/Maps/spike-crossing/map.json.meta') === 'commit', 'map meta');
    expect(classifyPath('unity/Assets/StreamingAssets/Maps/spike-crossing/map.json') === 'other', 'map file');
    expect(classifyPath('unity/Assets/UniversalRenderPipelineGlobalSettings.asset') === 'commit', 'pipeline global settings');
    expect(classifyPath('unity/Assets/DefaultVolumeProfile.asset') === 'commit', 'default volume profile');
    expect(classifyPath('unity/Assets/DefaultVolumeProfile.asset.meta') === 'commit', 'default volume profile meta');
    expect(classifyPath('unity/Assets/Other.asset') === 'other', 'other asset at the root');
    const status = parseStatus(' M unity/ProjectSettings/a.asset\0R  new.meta\0old.meta\0?? unity/Report/x\0');
    expect(status.length === 4 && status[1].path === 'new.meta' && status[2].path === 'old.meta', JSON.stringify(status));
  });

  check('status: a rename or a copy has two paths, in either column of the code', () => {
    const staged = parseStatus('R  unity/Assets/b.cs\0unity/Assets/a.cs\0?? x.txt\0');
    expect(staged.map((entry) => entry.path).join('|') === 'unity/Assets/b.cs|unity/Assets/a.cs|x.txt', JSON.stringify(staged));
    const inWorkTree = parseStatus(' R unity/Assets/b.cs\0unity/Assets/a.cs\0 M unity/Assets/c.cs\0');
    expect(inWorkTree.map((entry) => `${entry.code}:${entry.path}`).join('|') === ' R:unity/Assets/b.cs| R:unity/Assets/a.cs| M:unity/Assets/c.cs', JSON.stringify(inWorkTree));
    const copied = parseStatus(' C unity/Assets/d.cs\0unity/Assets/a.cs\0');
    expect(copied.length === 2 && copied[1].path === 'unity/Assets/a.cs', JSON.stringify(copied));
  });

  check('work tree: which paths count, which the round reads, and what moved while the round ran', () => {
    const entries = parseStatus([
      ' M unity/Assets/Rts/Game/UnitVisual.cs', '?? unity/Assets/Rts/Game/New Folder/New.cs', ' M tools/unity/run.mjs', ' M tools/lib/png.mjs',
      ' M tools/unity/test/e2e.mjs', ' M docs/unity/round-log.md', '?? notes of sam.txt', '?? unity-private.txt',
      '?? unity\\Assets\\Rts\\Game\\Backslash.cs', '?? unity/Assets/Rts/Game/UnitVisual.cs.meta', 'A  unity/Assets/Rts/Game/Staged.cs.meta',
      '?? unity/ProjectSettings/ProjectVersion.txt', '?? unity/Packages/packages-lock.json', ' M unity/Packages/manifest.json',
      'M  unity/ProjectSettings/ProjectSettings.asset', ' D unity/Assets/Rts/Game/Gone.cs.meta', '?? unity/ProjectSettings/EditorBuildSettings.asset',
      '?? unity/Assets/Rts/Generated/Scenes/Match.unity', '?? unity/Report/report.md',
      'R  unity/Assets/Rts/Game/Renamed.cs', 'unity/Assets/Rts/Game/Old.cs', 'MM unity/Assets/Rts/Game/UnitVisual.cs',
      // The tests of the round read two oracle files and the source of the map; they read no other oracle file.
      ' M dotnet/oracle/engine-hashes.jsonl', ' M maps/spike-crossing/map.json', ' M dotnet/oracle/play/controller.txt',
      // A file of Unity in a merge that is not finished: the commit holds it. One that git only knows by name: new.
      'AA unity/Assets/Rts/Game/Merged.cs.meta', ' A unity/Assets/Rts/Game/Intent.cs.meta', 'AM unity/Assets/Rts/Game/Added.cs.meta',
      // A file of Unity that the commit holds, with a new name.
      'R  unity/Assets/Rts/Game/NewName.cs.meta', 'unity/Assets/Rts/Game/OldName.cs.meta', '',
    ].join('\0'));
    const items = uncommittedPaths(entries);
    const read = ['dotnet/oracle/engine-hashes.jsonl', 'maps/spike-crossing/map.json', 'tools/lib/png.mjs', 'tools/unity/run.mjs',
      'unity/Assets/Rts/Game/Gone.cs.meta', 'unity/Assets/Rts/Game/Merged.cs.meta', 'unity/Assets/Rts/Game/New Folder/New.cs',
      'unity/Assets/Rts/Game/NewName.cs.meta', 'unity/Assets/Rts/Game/Old.cs', 'unity/Assets/Rts/Game/OldName.cs.meta', 'unity/Assets/Rts/Game/Renamed.cs',
      'unity/Assets/Rts/Game/UnitVisual.cs', 'unity/Packages/manifest.json', 'unity/ProjectSettings/ProjectSettings.asset'];
    const others = ['docs/unity/round-log.md', 'dotnet/oracle/play/controller.txt', 'notes of sam.txt', 'tools/unity/test/e2e.mjs', 'unity-private.txt',
      'unity\\Assets\\Rts\\Game\\Backslash.cs'];
    expect(items.filter((item) => item.read).map((item) => item.path).join('|') === read.join('|'), items.filter((item) => item.read).map((item) => item.path).join('|'));
    expect(items.filter((item) => !item.read).map((item) => item.path).join('|') === others.join('|'), items.filter((item) => !item.read).map((item) => item.path).join('|'));
    expect(items.map((item) => item.path).join('|') === [...read, ...others].sort().join('|'), 'sorted by path, each path once');
    expect(items.filter((item) => item.unityMade).map((item) => item.path).join('|') === ['unity/Assets/Rts/Game/Gone.cs.meta', 'unity/Assets/Rts/Game/Merged.cs.meta',
      'unity/Assets/Rts/Game/NewName.cs.meta', 'unity/Assets/Rts/Game/OldName.cs.meta', 'unity/Packages/manifest.json', 'unity/ProjectSettings/ProjectSettings.asset'].join('|'),
    'the files of Unity that the commit holds and that differ');

    const HEAD = '35be162d0c1f4a7e9b2d3c4e5f60718293a4b5c6';
    const state = (head, list, prints = {}) => ({ head, commit: head.slice(0, 7), items: list.map((item) => ({ ...item, print: prints[item.path] ?? 'as before' })) });
    expect(describeWorkTree(null, state(HEAD, [])) === null, 'a start that is not known');
    const clean = describeWorkTree(state(HEAD, []), state(HEAD, []));
    expect(JSON.stringify(clean) === '{"notCommitted":{"count":0,"paths":[],"others":0},"duringRound":{"commit":false,"count":0,"paths":[],"others":0}}', JSON.stringify(clean));
    const dirty = describeWorkTree(state(HEAD, items), state(HEAD, items));
    expect(dirty.notCommitted.count === 14 && dirty.notCommitted.others === 6 && dirty.notCommitted.paths.join('|') === read.join('|'), JSON.stringify(dirty.notCommitted));
    expect(JSON.stringify(dirty.duringRound) === '{"commit":false,"count":0,"paths":[],"others":0}', JSON.stringify(dirty.duringRound));
    expect(describeWorkTree(state(HEAD, items), null).duringRound === null, 'an end that is not known');

    // The short form of one commit can get longer while a round runs: only the full id decides.
    const longer = describeWorkTree({ head: HEAD, commit: HEAD.slice(0, 7), items: [] }, { head: HEAD, commit: HEAD.slice(0, 8), items: [] });
    expect(longer.duringRound.commit === false, 'the same commit with a longer short form');
    expect(describeWorkTree(state(HEAD, []), state(HEAD.replace('3', '4'), [])).duringRound.commit === true, 'another commit');

    // A file that was not committed at the start is changed again: its print differs. A file of Unity is not watched,
    // and the tool is not watched: Node loaded it before the start.
    const again = describeWorkTree(state(HEAD, items), state(HEAD, items, {
      'unity/Assets/Rts/Game/UnitVisual.cs': 'changed again', 'docs/unity/round-log.md': 'changed again', 'unity/Packages/manifest.json': 'changed again',
      'tools/unity/run.mjs': 'changed again', 'tools/lib/png.mjs': 'changed again', 'dotnet/oracle/engine-hashes.jsonl': 'changed again',
    }));
    expect(JSON.stringify(again.duringRound) === '{"commit":false,"count":2,"paths":["dotnet/oracle/engine-hashes.jsonl","unity/Assets/Rts/Game/UnitVisual.cs"],"others":1}', JSON.stringify(again.duringRound));

    // Paths that are in the list at one end only. The numbers of the start and of the round differ on purpose.
    const item = (path, isRead) => ({ path, read: isRead, unityMade: false });
    const moved = describeWorkTree(state(HEAD, [item('unity/Z.cs', true), item('x.txt', false), item('y.txt', false)]),
      state(HEAD, [item('unity/B.cs', true), item('unity/A.cs', true), item('x.txt', false)]));
    expect(JSON.stringify(moved.notCommitted) === '{"count":1,"paths":["unity/Z.cs"],"others":2}', JSON.stringify(moved.notCommitted));
    expect(JSON.stringify(moved.duringRound) === '{"commit":false,"count":3,"paths":["unity/A.cs","unity/B.cs","unity/Z.cs"],"others":1}', JSON.stringify(moved.duringRound));

    // A settings file that a step of the round itself changed is in the list at the end only: that is no change by a person.
    const settings = { path: 'unity/ProjectSettings/GraphicsSettings.asset', read: true, unityMade: true };
    expect(JSON.stringify(describeWorkTree(state(HEAD, []), state(HEAD, [settings])).duringRound) === '{"commit":false,"count":0,"paths":[],"others":0}', 'a file that the round wrote');
    expect(describeWorkTree(state(HEAD, [settings]), state(HEAD, [])).notCommitted.count === 1, 'the same file at the start counts');

    const many = Array.from({ length: 600 }, (_, index) => item(`unity/Assets/F${String(index).padStart(3, '0')}.cs`, true));
    const capped = describeWorkTree(state(HEAD, many), state(HEAD, many)).notCommitted;
    expect(capped.count === 600 && capped.paths.length === 500 && capped.paths[499] === 'unity/Assets/F499.cs', `${capped.count} ${capped.paths.length}`);
  });

  check('work tree: the print of a file, and the environment of git', () => {
    const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'unity-self-test-'));
    try {
      const file = path.join(folder, 'a.txt');
      fs.writeFileSync(file, 'one');
      const first = printOf(file);
      expect(/^[0-9a-f]{64}$/.test(first), first);
      const time = fs.statSync(file).mtime;
      fs.writeFileSync(file, 'two');
      fs.utimesSync(file, time, time);
      expect(printOf(file) !== first && /^[0-9a-f]{64}$/.test(printOf(file)), 'the same size and the same time, another content');
      // Above the limit: the size and the time stand for the content.
      const large = printOf(file, 2);
      expect(/^3 bytes, changed at \d/.test(large), large);
      const later = new Date(time.getTime() + 5000);
      fs.utimesSync(file, later, later);
      expect(printOf(file, 2) !== large && printOf(file, 3) === printOf(file), 'a large file: another time is another print; at the limit the content is read');
      expect(printOf(folder) === 'a folder' && printOf(path.join(folder, 'none.txt')) === 'no file, or a file that cannot be read', 'a folder and a missing file');
      if (process.platform !== 'win32') {
        const link = path.join(folder, 'link');
        fs.symlinkSync('a.txt', link);
        expect(printOf(link) === 'a link to a.txt', printOf(link));
        fs.rmSync(link);
        fs.symlinkSync('b.txt', link);
        expect(printOf(link) === 'a link to b.txt', 'a link that points to another place');
      }
    } finally {
      fs.rmSync(folder, { recursive: true, force: true });
    }
    const env = gitEnvironment({ GIT_DIR: 'a', GIT_WORK_TREE: 'b', GIT_INDEX_FILE: 'c', GIT_COMMON_DIR: 'd', GIT_OBJECT_DIRECTORY: 'e', GIT_CONFIG_GLOBAL: 'kept', PATH: 'kept too' });
    expect(JSON.stringify(env) === '{"GIT_CONFIG_GLOBAL":"kept","PATH":"kept too"}', JSON.stringify(env));
  });

  check('work tree: the files outside unity/ that the tests of the round read', () => {
    // The list ROUND_READ_FILES is written by hand. This case reads the C# code of the Unity project and fails when
    // that code asks for another file outside unity/ in one of the forms that it uses now: a folder two levels above
    // Application.dataPath, a path built from that folder, the helper ReadOracle, and the constant ORACLE_FILE. A read
    // in a form that the code does not use today can get past it.
    const sources = [];
    const walk = (folder) => {
      for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
        if (entry.isDirectory()) walk(path.join(folder, entry.name));
        else if (entry.name.endsWith('.cs')) sources.push(fs.readFileSync(path.join(folder, entry.name), 'utf8'));
      }
    };
    walk(path.join(PROJECT, 'Assets', 'Rts'));
    const code = sources.join('\n');
    const count = (pattern) => (code.match(pattern) ?? []).length;
    // The places where the code goes up from unity/Assets to the repository, and the names that hold that folder.
    const tops = [...code.matchAll(/(\w+)\s*=\s*Path\.GetFullPath\(Path\.Combine\([^;]*?"\.\.",\s*"\.\."\)\)/g)].map((match) => match[1]);
    const pairs = count(/"\.\.",\s*"\.\."/g);
    expect(tops.length === 2 && pairs === 2, `the C# code goes up two folders in ${pairs} places, and ${tops.length} of them are of the known form`);
    expect(count(/GetDirectoryName\(\s*(?:Path\.)?GetDirectoryName\(/g) === 0 && count(/Directory\.GetParent|\.Parent\b/g) === 0, 'the C# code has another way up to the repository');
    // Every path that the code builds from such a folder.
    const built = [];
    for (const name of new Set(tops)) {
      for (const match of code.matchAll(new RegExp(`Path\\.Combine\\(${name},\\s*([^;]*?)\\);`, 'g'))) built.push(match[1].replace(/\s+/g, ' '));
    }
    expect(built.sort().join(' | ') === '"dotnet", "oracle", ORACLE_FILE | "dotnet", "oracle", fileName | "maps", "spike-crossing", "map.json"', built.join(' | '));
    // The file names that stand behind fileName and ORACLE_FILE.
    const asked = [...new Set([...code.matchAll(/ReadOracle\(([^)]*)\)/g)].map((match) => match[1].trim()))].sort();
    expect(asked.join(' | ') === '"engine-hashes.jsonl" | "engine-match-hashes.jsonl" | string fileName', asked.join(' | '));
    expect(count(/ORACLE_FILE = "engine-match-hashes\.jsonl";/g) === 1 && count(/ORACLE_FILE\s*=/g) === 1, 'the constant ORACLE_FILE');
    const outside = [...ROUND_READ_FILES].filter((item) => !ROUND_TOOL_FILES.has(item)).sort();
    expect(outside.join('|') === 'dotnet/oracle/engine-hashes.jsonl|dotnet/oracle/engine-match-hashes.jsonl|maps/spike-crossing/map.json', outside.join('|'));
    for (const item of ROUND_READ_FILES) expect(fs.existsSync(path.join(REPO, item)), `${item} is not in the repository`);
  });

  check('work tree: what the round prints at its end', () => {
    const part = (count, others = 0) => ({ count, paths: [], others });
    const still = { commit: false, ...part(0) };
    expect(workTreeNotices(null, '').join('|') === 'git gave no answer about the work tree: the report cannot say which files the round ran.', 'no answer');
    expect(workTreeNotices({ notCommitted: part(0, 3), duringRound: { commit: false, ...part(0, 2) } }, 'abc1234').length === 0, 'paths that the round does not read give no line');
    expect(workTreeNotices({ notCommitted: part(600), duringRound: still }, 'abc1234').join('|') === 'The round ran 600 path(s) that differ from the commit abc1234. The report lists them.', 'the full count');
    expect(workTreeNotices({ notCommitted: part(0), duringRound: null }, 'abc1234').join('|') === 'git gave no answer at the end of the round: the report cannot say what changed while the round ran.', 'no answer at the end');
    const moved = 'The commit or a file that the round reads changed while the round ran: its steps may have run different files. The report says so.';
    expect(workTreeNotices({ notCommitted: part(0), duringRound: { commit: true, ...part(0) } }, 'abc1234').join('|') === moved, 'a changed commit');
    expect(workTreeNotices({ notCommitted: part(1), duringRound: { commit: false, ...part(1) } }, 'abc1234').join('|')
      === `The round ran 1 path(s) that differ from the commit abc1234. The report lists them.|${moved}`, 'both lines, the start first');
  });

  check('report: the work tree at the start of the round and while the round ran', () => {
    const steps = [evaluateStep('open', { exitCode: 0, logText: '' })];
    const build = (workTree) => buildReport({ date: 'd', commit: 'abc1234', system: 's', steps, pictures: [], workTree }, scrubber);
    const part = (paths, others = 0, count = paths.length) => ({ count, paths, others });
    const still = { commit: false, ...part([]) };
    const OTHERS = '(the round does not read them, and the report does not name them).';
    const SECTION = '## Files that the round reads and that are not as in the commit';

    const unknown = build(undefined);
    expect(unknown.json.workTree === null && unknown.markdown.includes('- Commit: abc1234\n- Work tree at the start of the round: not known (git gave no answer). '
      + 'The report cannot say which files the round ran.\n- Editor:'), unknown.markdown.slice(0, 300));
    expect(!unknown.markdown.includes('While the round ran') && !unknown.markdown.includes(SECTION), 'not known: no other line');

    const clean = build({ notCommitted: part([]), duringRound: still });
    expect(clean.markdown.includes('- Commit: abc1234\n- Work tree at the start of the round: the same as the commit (a new file of a kind that Unity writes is not counted).\n'
      + '- While the round ran: no change of the commit or of a file that the round reads.\n- Editor:'), clean.markdown.slice(0, 400));
    expect(!clean.markdown.includes(SECTION) && !clean.markdown.includes('other path(s)') && clean.json.workTree.notCommitted.count === 0, 'clean: no section, no count of others');

    const othersOnly = build({ notCommitted: part([], 2), duringRound: { commit: false, ...part([], 3) } }).markdown;
    expect(othersOnly.includes(`- Work tree at the start of the round: the files that the round reads are as in the commit. 2 other path(s) not committed ${OTHERS}\n`), othersOnly.slice(0, 400));
    expect(othersOnly.includes(`- While the round ran: no change of the commit or of a file that the round reads. 3 other path(s) changed ${OTHERS}\n`), othersOnly.slice(0, 600));
    expect(!othersOnly.includes('The round ran files that are not in the commit') && !othersOnly.includes('may have run') && !othersOnly.includes(SECTION), 'paths that the round does not read change nothing else');

    const one = build({ notCommitted: part(['unity/Assets/Rts/Game/A.cs']), duringRound: still }).markdown;
    expect(one.includes('- Work tree at the start of the round: **1 path(s) that the round reads differ from the commit**. The round ran files that are not in the commit.\n'), one.slice(0, 400));
    expect(one.includes(`${SECTION}\n\nAt the start of the round:\n\n- \`unity/Assets/Rts/Game/A.cs\`\n\n## Steps`), one.slice(0, 700));
    expect(!one.includes('other path(s)') && !one.includes(' more (') && !one.includes('Changed while the round ran'), 'one path: nothing else');

    const noEnd = build({ notCommitted: part([]), duringRound: null }).markdown;
    expect(noEnd.includes('- While the round ran: not known (git gave no answer at the end).\n'), 'an end that is not known');

    const names = ['unity/Assets/Rts/Game/A|B.cs', 'unity/Assets/Rts/Game/Tick`s.cs', 'unity/Assets/Rts/Game/Two\rLines.cs', 'unity/Assets/sam/Own.cs'];
    const dirty = build({ notCommitted: part(names, 2), duringRound: { commit: true, ...part(['unity/Assets/Rts/Game/A|B.cs', 'unity/Assets/Rts/Game/New.cs'], 1) } });
    const md = dirty.markdown;
    expect(md.includes(`- Work tree at the start of the round: **4 path(s) that the round reads differ from the commit**. The round ran files that are not in the commit. 2 other path(s) not committed ${OTHERS}\n`), md.slice(0, 500));
    expect(md.includes(`- While the round ran: **the commit changed, and 2 path(s) that the round reads changed**. The steps of the round may have run different files. 1 other path(s) changed ${OTHERS}\n`), md.slice(0, 900));
    expect(md.includes(`${SECTION}\n\nAt the start of the round:\n\n- \`unity/Assets/Rts/Game/A|B.cs\`\n- \`\` unity/Assets/Rts/Game/Tick\`s.cs \`\`\n`
      + '- `unity/Assets/Rts/Game/Two Lines.cs`\n- `unity/Assets/<user>/Own.cs`\n\nChanged while the round ran:\n\n- `unity/Assets/Rts/Game/A|B.cs`\n- `unity/Assets/Rts/Game/New.cs`\n\n## Steps'), md.slice(0, 1400));
    expect(!md.includes('\r') && !/^Lines\.cs/m.test(md), 'a carriage return in a name starts no new line');
    expect(dirty.json.workTree.notCommitted.paths[3] === 'unity/Assets/<user>/Own.cs' && dirty.json.workTree.duringRound.commit === true, JSON.stringify(dirty.json.workTree));
    expect(scrubber.findLeaks(dirty.jsonText).length === 0 && scrubber.findLeaks(md).length === 0, 'leaks');

    const onlyCommit = build({ notCommitted: part([]), duringRound: { commit: true, ...part([]) } }).markdown;
    expect(onlyCommit.includes('- While the round ran: **the commit changed**. The steps of the round may have run different files.\n') && !onlyCommit.includes(SECTION), onlyCommit.slice(0, 400));

    const cleanStart = build({ notCommitted: part([]), duringRound: { commit: false, ...part(['unity/Assets/Rts/Game/A.cs']) } }).markdown;
    expect(cleanStart.includes('the same as the commit (a new file of a kind that Unity writes is not counted).\n- While the round ran: **1 path(s) that the round reads changed**. The steps of the round may have run different files.\n'), cleanStart.slice(0, 500));
    expect(cleanStart.includes(`${SECTION}\n\nChanged while the round ran:\n\n- \`unity/Assets/Rts/Game/A.cs\`\n\n## Steps`) && !cleanStart.includes('At the start of the round:\n\n'), cleanStart.slice(0, 800));

    const withReturn = buildReport({
      date: 'd', commit: 'abc1234', system: 's', pictures: [], workTree: null,
      steps: [{ name: 'open', status: 'fail', summary: 'first\rsecond', compilerErrors: [{ file: 'Assets/A.cs', line: 1, column: 2, code: 'CS0103', message: 'left\rright' }] }],
    }, scrubber).markdown;
    expect(!withReturn.includes('\r') && withReturn.includes('| open | fail |  |  | first second |') && withReturn.includes('CS0103 `left right`'), 'a carriage return in a table and in a code span');

    const files = (count) => Array.from({ length: count }, (_, index) => `unity/Assets/Rts/Game/File${String(index).padStart(3, '0')}.cs`);
    const listed = (text) => (text.match(/^- `unity\/Assets\/Rts\/Game\/File\d{3}\.cs`$/gm) ?? []).length;
    const fifty = build({ notCommitted: part(files(50)), duringRound: still }).markdown;
    expect(listed(fifty) === 50 && !fifty.includes(' more ('), 'exactly 50 names: all are listed');
    const fiftyOne = build({ notCommitted: part(files(51)), duringRound: still }).markdown;
    expect(listed(fiftyOne) === 50 && fiftyOne.includes('- and 1 more (report.json names at most 500)\n'), 'the 51st name is counted');
    const capped = build({ notCommitted: part(files(500), 0, 600), duringRound: still });
    expect(listed(capped.markdown) === 50 && capped.markdown.includes('- and 550 more (report.json names at most 500)\n') && capped.json.workTree.notCommitted.paths.length === 500
      && capped.markdown.includes('**600 path(s) that the round reads differ from the commit**'), 'the count is the full number');
  });

  check('push: the name and the address of the commits', () => {
    expect(identityFaults('Sam Doe', '1234+sam@users.noreply.example.invalid').length === 0, 'a set identity');
    expect(identityFaults('Sam <the first> Doe', 'sam@example.invalid').length === 0, 'angle brackets inside a name');
    expect(identityFaults('', 'sam@example.invalid').join('|') === 'user.name is not set in this clone, or is empty', 'no name');
    expect(identityFaults('Sam Doe', '').join('|') === 'user.email is not set in this clone, or is empty', 'no address');
    const placeholders = identityFaults('<name>', '<address>');
    expect(placeholders.length === 2 && placeholders[0].startsWith('user.name is "<name>": a value between < and >')
      && placeholders[1].startsWith('user.email is "<address>": a value between < and >'), JSON.stringify(placeholders));
    // A real address between < and >, as git prints it: refused too, and the line says what to take away.
    const wrapped = identityFaults('Sam Doe', '<sam@example.invalid>');
    expect(wrapped.length === 1 && wrapped[0].endsWith('without the < and the >'), JSON.stringify(wrapped));
    const notRun = identityFaults('$(git log -1 --format=%an)', '$(git log -1 --format=%ae)');
    expect(notRun.length === 2 && notRun[0].startsWith('user.name is "$(git log -1 --format=%an)": the shell did not run')
      && notRun[1].startsWith('user.email is "$(git log -1 --format=%ae)": the shell did not run'), JSON.stringify(notRun));
  });

  check('push: cloud project id and organisation id', () => {
    const asset = 'PlayerSettings:\n  cloudProjectId: \n  organizationId: abc123\n  productName: Rts\n  cloudProjectId: ""\n';
    const found = findCloudIds(asset);
    expect(found.length === 1 && found[0] === 'organizationId', JSON.stringify(found));
  });

  check('push: a file to commit is read as UTF-8, with CRLF line ends', () => {
    const accented = makeScrubber({ repos: [], homes: ['C:\\Users\\Zoë'], users: ['Zoë'], hosts: [] });
    const bytes = new TextEncoder().encode('PlayerSettings:\r\n  organizationId: abc\r\n  path: C:/Users/Zoë/x\r\n');
    const problems = commitFileProblems('unity/ProjectSettings/ProjectSettings.asset', bytes, accented);
    expect(problems.length === 2 && problems[0].includes('the home folder') && problems[0].includes('the user name')
      && problems[1].endsWith('organizationId is set'), JSON.stringify(problems));
    expect(commitFileProblems('unity/Assets/a.meta', new TextEncoder().encode('organizationId: abc\n'), accented).length === 0, 'meta');
  });

  check('editor folders of the Hub and --timeout', () => {
    expect(hubEditorFolders('win32', { ProgramFiles: 'D:\\Programs' }, 'C:\\Users\\x')[0] === 'D:\\Programs\\Unity\\Hub\\Editor', 'win32');
    const linux = hubEditorFolders('linux', {}, '/home/x');
    expect(linux.join() === '/home/x/Unity/Hub/Editor,/opt/Unity/Hub/Editor', linux.join());
    expect(hubEditorFolders('darwin', {}, '/Users/x').join() === '/Applications/Unity/Hub/Editor', 'darwin');
    expect(parseTimeoutMinutes(undefined) === null && parseTimeoutMinutes('0.05') === 0.05 && parseTimeoutMinutes('35791') === 35791, 'valid');
    for (const bad of ['0', '-1', 'x', '35792']) {
      let threw = false;
      try {
        parseTimeoutMinutes(bad);
      } catch (error) {
        threw = error instanceof UsageError;
      }
      expect(threw, `--timeout ${bad} was accepted`);
    }
  });

  let failed = 0;
  for (const result of cases) {
    if (result.ok) console.log(`pass  ${result.name}`);
    else {
      failed++;
      console.log(`FAIL  ${result.name}: ${result.error}`);
    }
  }
  console.log(failed === 0 ? `self-test: pass (${cases.length} cases)` : `self-test: FAIL (${failed} of ${cases.length})`);
  return failed === 0 ? 0 : 1;
}

// ---------------------------------------------------------------------------------------------------------------
// Command line
// ---------------------------------------------------------------------------------------------------------------

function parseStepList(text) {
  if (text === undefined) return [...STEP_NAMES];
  const asked = text.split(',').map((step) => step.trim()).filter((step) => step !== '');
  const unknown = asked.filter((step) => !STEP_NAMES.includes(step));
  if (unknown.length > 0 || asked.length === 0) {
    throw new UsageError(`--steps takes some of ${STEP_NAMES.join(',')}; got ${text}`);
  }
  return STEP_NAMES.filter((step) => asked.includes(step)); // always in the order of the contract
}

async function main(argv) {
  let values;
  try {
    ({ values } = parseArgs({
      args: argv,
      strict: true,
      allowPositionals: false,
      options: {
        unity: { type: 'string' },
        steps: { type: 'string' },
        timeout: { type: 'string' },
        push: { type: 'boolean' },
        'self-test': { type: 'boolean' },
        help: { type: 'boolean', short: 'h' },
      },
    }));
  } catch (error) {
    console.error(`${error.message}\n\n${HELP}`);
    return 2;
  }
  if (values.help) {
    console.log(HELP);
    return 0;
  }
  if (values['self-test']) return selfTest();
  // The project asks for Node 25 or later. An older Node that can start the tool gets a warning, not a stop.
  if (Number(process.versions.node.split('.')[0]) < 25) {
    console.error(`warning: this is Node ${process.versions.node}; the tool is tested with Node 25 and later (docs/unity/README.md).`);
  }
  try {
    if (values.push) {
      if (values.unity !== undefined || values.steps !== undefined || values.timeout !== undefined) {
        throw new UsageError('--push takes no other option: it pushes the report of the last round.');
      }
      return pushRound();
    }
    return await runRound(values);
  } catch (error) {
    console.error(error instanceof UsageError ? `${error.message}\n\n${HELP}` : `error: ${error.message}`);
    return 2;
  }
}

// import.meta.main is true only in the module that Node started (Node 24.2 and later). No path is compared.
if (import.meta.main) {
  process.exitCode = await main(process.argv.slice(2));
} else if (import.meta.main === undefined) {
  // A Node that does not know import.meta.main (before 22.18, and 23.0 to 24.1). Without this branch the tool
  // would print nothing and end with 0.
  console.error(`This tool needs Node 25 or later (docs/unity/README.md); this is Node ${process.versions.node}.`);
  process.exitCode = 2;
}
