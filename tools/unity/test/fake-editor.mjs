#!/usr/bin/env node
// A stand-in for the Unity editor. Only the end-to-end test of the test round uses it (tools/unity/test/e2e.mjs).
// It proves nothing about Unity: it only lets tools/unity/run.mjs run from start to end on a machine without Unity.
//
// It takes the command line that run.mjs gives the editor and writes what the editor and the project's C# write for
// that step. The names and formats come from the writers, not from run.mjs:
// - the step files: unity/Assets/Rts/Editor/BatchEntry.cs (Report/steps/<step>.json, members and JSON style);
// - the states files and pictures: unity/Assets/Rts/Tests/Play/PlayMatchTests.cs and ReportJson.cs (Report/play/);
// - the test result file: NUnit 3 result XML, the format that the Test Framework's command-line page names
//   (https://docs.nunit.org/articles/nunit/technical-notes/usage/Test-Result-XML-Format.html);
// - the pictures: PNG, RGBA with 8 bits per channel, as Texture2D.EncodeToPNG writes an RGBA32 texture.
// The C# names (methods, step names, tests, picture ticks, materials, scene paths) are read from the C# files at
// run time, so a renamed method or file shows here as it would in Unity.
//
// The environment variable FAKE_EDITOR_SCENARIO chooses what goes wrong (see SCENARIOS). FAKE_EDITOR_VERSION is
// the editor version that the log names. FAKE_EDITOR_PID_FILE, when set, receives the process id: the test uses it
// to check that a stopped editor is gone. FAKE_EDITOR_MEANWHILE stands for a person or a program that works in the
// clone while the round runs: "edit:<file>" adds a line to that file, "same-size:<file>" changes one letter and
// puts the time of the file back, "commit" makes an empty commit, "orphan" leaves the clone on a branch without a
// commit. It happens once, in the start of the step that FAKE_EDITOR_MEANWHILE_STEP names (open when it is not set).

import { spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { crc32, deflateSync } from 'node:zlib';

const SCENARIOS = {
  pass: 'every step passes',
  'compile-error': 'the scripts have two compiler errors, so every start of the editor aborts',
  'edit-test-fails': 'one edit-mode test fails; its message names a file of the project',
  'model-box': 'one model fails and becomes a box',
  'play-test-fails': 'the scripted play-mode test fails and writes its states file',
  'play-test-stopped': 'the test framework stops the watched play-mode test at its time limit',
  hang: 'the step setup never ends',
  'exit-no-file': 'the step match ends the editor with exit code 1 and writes no step file',
  private: 'the step setup fails; its log and step file hold the home folder, the user name, the host name, an e-mail address, an IP address and a machine id',
};

const VALUE_OPTIONS = new Set(['-projectPath', '-logFile', '-executeMethod', '-testPlatform', '-testResults']);
const FLAG_OPTIONS = new Set(['-batchmode', '-quit', '-runTests', '-nographics']);

const scenario = process.env.FAKE_EDITOR_SCENARIO ?? 'pass';
const version = process.env.FAKE_EDITOR_VERSION ?? '6000.3.0f1';

// ---------------------------------------------------------------------------------------------------------------
// Command line and log
// ---------------------------------------------------------------------------------------------------------------

/** Unity's options: "-name value" or "-flag". An option the stand-in does not know is an error. */
function parseCommandLine(argv) {
  const options = { flags: new Set() };
  for (let i = 0; i < argv.length; i++) {
    const name = argv[i];
    if (FLAG_OPTIONS.has(name)) options.flags.add(name);
    else if (VALUE_OPTIONS.has(name)) {
      if (i + 1 >= argv.length) throw new Error(`${name} needs a value`);
      options[name.slice(1)] = argv[++i];
    } else {
      throw new Error(`the stand-in does not know the argument ${name}`);
    }
  }
  return options;
}

class EditorLog {
  constructor(file) {
    this.file = file;
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, '');
  }

  line(...lines) {
    fs.appendFileSync(this.file, `${lines.join('\n')}\n`);
  }

  /** Debug.Log, LogWarning or LogError (`call`) as batch mode writes it: the message, then the managed stack. */
  debug(message, caller, call = 'Log') {
    this.line(message, 'UnityEngine.StackTraceUtility:ExtractStackTrace ()', `UnityEngine.Debug:${call} (object)`, caller, '');
  }

  /** A Debug.LogException line: the type and message, then the stack with the source paths of the project. */
  exception(type, message, frames) {
    this.line(`${type}: ${message}`, ...frames.map((frame) => `  at ${frame}`), '');
  }
}

// ---------------------------------------------------------------------------------------------------------------
// Reading the C# of the project
// ---------------------------------------------------------------------------------------------------------------

function readSource(project, relative) {
  const file = path.join(project, relative);
  if (!fs.existsSync(file)) throw new Error(`the stand-in needs ${relative} in the project`);
  return fs.readFileSync(file, 'utf8');
}

function constString(source, name, file) {
  const match = new RegExp(`const\\s+string\\s+${name}\\s*=\\s*"([^"]*)"`).exec(source);
  if (match === null) throw new Error(`${file}: no const string ${name}`);
  return match[1];
}

function constNumber(source, name, file) {
  const match = new RegExp(`const\\s+(?:int|double|long)\\s+${name}\\s*=\\s*([0-9.]+)`).exec(source);
  if (match === null) throw new Error(`${file}: no number constant ${name}`);
  return Number(match[1]);
}

/** The items of an array initializer `NAME = { a, b, c }`, as raw texts. */
function arrayItems(source, name, file) {
  const match = new RegExp(`\\b${name}\\s*=\\s*\\{([^}]*)\\}`).exec(source);
  if (match === null) throw new Error(`${file}: no array ${name}`);
  return match[1].split(',').map((item) => item.trim()).filter((item) => item !== '');
}

/** BatchEntry's public static methods and the step name that each passes to Run. */
function batchMethods(project) {
  const file = 'Assets/Rts/Editor/BatchEntry.cs';
  const source = readSource(project, file);
  const namespace = /namespace\s+([\w.]+)/.exec(source)[1];
  const methods = new Map();
  for (const match of source.matchAll(/public static void (\w+)\(\)\s*\{\s*Run\("(\w+)"/g)) {
    methods.set(`${namespace}.BatchEntry.${match[1]}`, match[2]);
  }
  return methods;
}

// ---------------------------------------------------------------------------------------------------------------
// Project files that the editor makes
// ---------------------------------------------------------------------------------------------------------------

const YAML_HEAD = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n';

function guid() {
  return crypto.randomBytes(16).toString('hex');
}

function writeIfMissing(file, text) {
  if (fs.existsSync(file)) return;
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
}

function settingsAsset(classId, className, members) {
  return `${YAML_HEAD}--- !u!${classId} &1\n${className}:\n  m_ObjectHideFlags: 0\n${members.map((m) => `  ${m}\n`).join('')}`;
}

/** What the open of a new project writes: ProjectSettings/, the package lock, Library/, UserSettings/. */
function makeProjectFiles(project) {
  const settings = path.join(project, 'ProjectSettings');
  writeIfMissing(path.join(settings, 'ProjectVersion.txt'),
    `m_EditorVersion: ${version}\nm_EditorVersionWithRevision: ${version} (0a1b2c3d4e5f)\n`);
  const assets = [
    [11, 'AudioManager', ['m_Volume: 1', 'Rolloff Scale: 1']],
    [55, 'PhysicsManager', ['m_Gravity: {x: 0, y: -9.81, z: 0}']],
    [1045, 'EditorBuildSettings', ['m_Scenes: []', 'm_configObjects: {}']],
    [159, 'EditorSettings', ['m_SerializationMode: 2', 'm_LineEndingsForNewScripts: 0']],
    [30, 'GraphicsSettings', ['m_CustomRenderPipeline: {fileID: 0}', 'm_RenderPipelineGlobalSettingsMap: {}']],
    [13, 'InputManager', ['m_Axes: []']],
    [126, 'NavMeshProjectSettings', ['areas: []']],
    [19, 'Physics2DSettings', ['m_Gravity: {x: 0, y: -9.81}']],
    [1386491679, 'PresetManager', ['m_DefaultPresets: {}']],
    [129, 'PlayerSettings', [
      'serializedVersion: 28', `productGUID: ${guid()}`, 'companyName: DefaultCompany',
      `productName: ${path.basename(project)}`, 'm_ActiveColorSpace: 0', 'activeInputHandler: 0',
      'scriptingBackend: {}', 'cloudProjectId: ', 'organizationId: ', 'projectName: ', 'cloudEnabled: 0',
    ]],
    [47, 'QualitySettings', ['m_CurrentQuality: 0', 'm_QualitySettings: []']],
    [78, 'TagManager', ['tags: []']],
    [5, 'TimeManager', ['Fixed Timestep: 0.02']],
    [310, 'UnityConnectSettings', ['m_Enabled: 0', 'm_TestMode: 0']],
    [890905787, 'VersionControlSettings', ['m_Mode: Visible Meta Files']],
  ];
  const files = {
    AudioManager: 'AudioManager.asset', PhysicsManager: 'DynamicsManager.asset', EditorBuildSettings: 'EditorBuildSettings.asset',
    EditorSettings: 'EditorSettings.asset', GraphicsSettings: 'GraphicsSettings.asset', InputManager: 'InputManager.asset',
    NavMeshProjectSettings: 'NavMeshAreas.asset', Physics2DSettings: 'Physics2DSettings.asset', PresetManager: 'PresetManager.asset',
    PlayerSettings: 'ProjectSettings.asset', QualitySettings: 'QualitySettings.asset', TagManager: 'TagManager.asset',
    TimeManager: 'TimeManager.asset', UnityConnectSettings: 'UnityConnectSettings.asset', VersionControlSettings: 'VersionControlSettings.asset',
  };
  for (const [classId, className, members] of assets) {
    writeIfMissing(path.join(settings, files[className]), settingsAsset(classId, className, members));
  }
  writeIfMissing(path.join(settings, 'SceneTemplateSettings.json'), '{\n    "templatePinStates": [],\n    "dependencyTypeInfos": []\n}\n');

  // Packages/packages-lock.json: one entry per package of the manifest (registry packages and built-in modules).
  const manifest = JSON.parse(readSource(project, 'Packages/manifest.json'));
  const lock = { dependencies: {} };
  for (const [name, packageVersion] of Object.entries(manifest.dependencies)) {
    const builtin = name.startsWith('com.unity.modules.');
    lock.dependencies[name] = builtin
      ? { version: packageVersion, depth: 0, source: 'builtin', dependencies: {} }
      : { version: packageVersion, depth: 0, source: 'registry', dependencies: {}, url: 'https://packages.unity.com' };
  }
  writeIfMissing(path.join(project, 'Packages', 'packages-lock.json'), `${JSON.stringify(lock, null, 2)}\n`);

  writeIfMissing(path.join(project, 'Library', 'ArtifactDB'), 'artifacts\n');
  writeIfMissing(path.join(project, 'Library', 'ScriptAssemblies', 'Rts.Core.dll'), 'assembly\n');
  writeIfMissing(path.join(project, 'UserSettings', 'EditorUserSettings.asset'), settingsAsset(162, 'EditorUserSettings', ['m_ConfigSettings: {}']));
  writeIfMissing(path.join(project, 'Logs', 'AssetImportWorker0.log'), 'import worker\n');
}

/** The importer block of a .meta file, by the kind of asset. */
function importerOf(file, isFolder) {
  if (isFolder) return 'folderAsset: yes\nDefaultImporter:\n';
  const extension = path.extname(file).toLowerCase();
  if (extension === '.cs') return 'MonoImporter:\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n';
  if (extension === '.asmdef') return 'AssemblyDefinitionImporter:\n';
  if (['.json', '.md', '.txt'].includes(extension)) return 'TextScriptImporter:\n';
  if (extension === '.png') return 'TextureImporter:\n  serializedVersion: 13\n';
  if (['.asset', '.prefab', '.unity', '.mat'].includes(extension)) return 'NativeFormatImporter:\n  mainObjectFileID: 11400000\n';
  return 'DefaultImporter:\n';
}

/** The asset database: every file and folder under Assets/ gets a .meta file (hidden names and names ending in ~ do not). */
function writeMissingMetas(project) {
  const walk = (folder) => {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
      if (entry.name.startsWith('.') || entry.name.endsWith('~') || entry.name.endsWith('.meta')) continue;
      const full = path.join(folder, entry.name);
      writeIfMissing(`${full}.meta`, `fileFormatVersion: 2\nguid: ${guid()}\n${importerOf(full, entry.isDirectory())}  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n`);
      if (entry.isDirectory()) walk(full);
    }
  };
  walk(path.join(project, 'Assets'));
}

function writeAsset(project, relative, className) {
  const file = path.join(project, relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, settingsAsset(114, className, [`m_Name: ${path.basename(relative, path.extname(relative))}`]));
}

function replaceMember(file, key, value) {
  const text = fs.readFileSync(file, 'utf8');
  const pattern = new RegExp(`^(  ${key}:).*$`, 'm');
  if (!pattern.test(text)) throw new Error(`${path.basename(file)} has no member ${key}`);
  fs.writeFileSync(file, text.replace(pattern, `$1 ${value}`));
}

// ---------------------------------------------------------------------------------------------------------------
// JSON as BatchEntry.JsonObject and ReportJson write it: ", " between members, ": " after a key, 6 decimals at most
// ---------------------------------------------------------------------------------------------------------------

function csNumber(value) {
  if (!Number.isFinite(value)) return 'null';
  const text = value.toFixed(6).replace(/\.?0+$/, '');
  return text === '-0' ? '0' : text;
}

function csJson(value) {
  if (value === null) return 'null';
  if (typeof value === 'number') return csNumber(value);
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (typeof value === 'string') return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(csJson).join(', ')}]`;
  return `{${Object.entries(value).map(([key, item]) => `${JSON.stringify(key)}: ${csJson(item)}`).join(', ')}}`;
}

/** BatchEntry.WriteStep: Report/steps/<step>.json under the project folder. */
function writeStepFile(project, step, ok, seconds, error, details) {
  const folder = path.join(project, 'Report', 'steps');
  fs.mkdirSync(folder, { recursive: true });
  const text = `{"step": ${csJson(step)}, "ok": ${csJson(ok)}, "seconds": ${csNumber(seconds)}, "error": ${csJson(error)}, "details": ${csJson(details)}}\n`;
  fs.writeFileSync(path.join(folder, `${step}.json`), text);
}

// ---------------------------------------------------------------------------------------------------------------
// PNG as libpng writes it: a filter chosen per row and the image data split into IDAT chunks of 8192 bytes
// ---------------------------------------------------------------------------------------------------------------

function chunk(type, data) {
  const out = Buffer.alloc(12 + data.length);
  out.writeUInt32BE(data.length, 0);
  out.write(type, 4, 'latin1');
  data.copy(out, 8);
  out.writeUInt32BE(crc32(out.subarray(4, 8 + data.length)), 8 + data.length);
  return out;
}

function filterRow(filter, row, previous, channels) {
  const out = Buffer.alloc(row.length);
  for (let i = 0; i < row.length; i++) {
    const left = i >= channels ? row[i - channels] : 0;
    const up = previous === null ? 0 : previous[i];
    const upLeft = previous !== null && i >= channels ? previous[i - channels] : 0;
    let predictor = 0;
    if (filter === 1) predictor = left;
    else if (filter === 2) predictor = up;
    else if (filter === 3) predictor = (left + up) >> 1;
    else if (filter === 4) {
      const p = left + up - upLeft;
      const pa = Math.abs(p - left);
      const pb = Math.abs(p - up);
      const pc = Math.abs(p - upLeft);
      predictor = pa <= pb && pa <= pc ? left : pb <= pc ? up : upLeft;
    }
    out[i] = (row[i] - predictor) & 0xff;
  }
  return out;
}

function encodeRgbaPng(width, height, pixels) {
  const stride = width * 4;
  const rows = [];
  for (let y = 0; y < height; y++) {
    const row = pixels.subarray(y * stride, (y + 1) * stride);
    const previous = y === 0 ? null : pixels.subarray((y - 1) * stride, y * stride);
    const filter = y % 5;
    rows.push(Buffer.of(filter), filterRow(filter, row, previous, 4));
  }
  const compressed = deflateSync(Buffer.concat(rows));
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8; // bit depth
  header[9] = 6; // RGBA
  const parts = [Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', header)];
  for (let offset = 0; offset < compressed.length; offset += 8192) parts.push(chunk('IDAT', compressed.subarray(offset, offset + 8192)));
  parts.push(chunk('IEND', Buffer.alloc(0)));
  return Buffer.concat(parts);
}

/** A picture of a scene: sky and ground gradients, a grid, and boxes in the two army colours. */
function writePicture(file, width, height, seedText) {
  const seed = crypto.createHash('sha256').update(seedText).digest();
  const pixels = new Uint8Array(width * height * 4);
  const horizon = Math.floor(height * (0.3 + seed[0] / 1024));
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = (y * width + x) * 4;
      if (y < horizon) {
        pixels[i] = 90 + Math.floor((y * 60) / horizon);
        pixels[i + 1] = 140 + Math.floor((y * 50) / horizon);
        pixels[i + 2] = 200 + Math.floor((x * 40) / width);
      } else {
        const shade = ((x * 7 + y * 3 + seed[1]) % 23) - 11;
        pixels[i] = 70 + Math.floor((x * 60) / width) + shade;
        pixels[i + 1] = 110 + Math.floor(((y - horizon) * 70) / (height - horizon)) + shade;
        pixels[i + 2] = 50 + shade + 11;
        if (x % 120 === 0 || (y - horizon) % 90 === 0) pixels[i + 1] -= 30;
      }
      pixels[i + 3] = 255;
    }
  }
  const armies = [[0x2f, 0x6f, 0xe4], [0xd8, 0x43, 0x3a]];
  for (let box = 0; box < 8; box++) {
    const [r, g, b] = armies[box % 2];
    const left = Math.floor(((box + 0.5) * width) / 9);
    const top = horizon + 40 + (seed[2 + box] % 200);
    for (let y = top; y < Math.min(height, top + 80); y++) {
      for (let x = left; x < left + 120; x++) {
        const i = (y * width + x) * 4;
        const light = Math.floor(((x - left) * 40) / 120);
        pixels[i] = Math.min(255, r + light);
        pixels[i + 1] = Math.min(255, g + light);
        pixels[i + 2] = Math.min(255, b + light);
      }
    }
  }
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, encodeRgbaPng(width, height, pixels));
}

// ---------------------------------------------------------------------------------------------------------------
// NUnit 3 result XML (the Test Framework's ResultsWriter: <test-run> with the counts, then the suites)
// ---------------------------------------------------------------------------------------------------------------

function xmlAttribute(value) {
  return String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}

function cdata(text) {
  return `<![CDATA[${text.replaceAll(']]>', ']]]]><![CDATA[>')}]]>`;
}

function attributes(map) {
  return Object.entries(map).filter(([, value]) => value !== undefined).map(([key, value]) => ` ${key}="${xmlAttribute(value)}"`).join('');
}

/**
 * The test cases of the test assemblies of one platform. An assembly whose asmdef includes only the Editor platform
 * runs in edit mode; any other test assembly runs in play mode. Each [Test], [UnityTest] and [TestCase(...)] gives a
 * case; [Explicit] marks a case that a full run skips.
 */
function findTests(project, platform) {
  const tests = [];
  const asmdefs = [];
  const walk = (folder) => {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
      const full = path.join(folder, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith('.asmdef')) asmdefs.push(full);
    }
  };
  walk(path.join(project, 'Assets'));
  for (const asmdef of asmdefs) {
    const definition = JSON.parse(fs.readFileSync(asmdef, 'utf8'));
    if (!(definition.references ?? []).includes('UnityEngine.TestRunner')) continue;
    const editorOnly = JSON.stringify(definition.includePlatforms ?? []) === '["Editor"]';
    if ((platform === 'EditMode') !== editorOnly) continue;
    const folder = path.dirname(asmdef);
    for (const name of fs.readdirSync(folder).filter((file) => file.endsWith('.cs')).sort()) {
      const source = fs.readFileSync(path.join(folder, name), 'utf8');
      const namespace = /namespace\s+([\w.]+)/.exec(source)?.[1] ?? '';
      const className = /\[TestFixture\][\s\S]*?class\s+(\w+)/.exec(source)?.[1];
      if (className === undefined) continue;
      const classFullName = `${namespace}.${className}`;
      let pending = [];
      for (const line of source.split('\n')) {
        const trimmed = line.trim();
        if (trimmed.startsWith('[')) {
          pending.push(trimmed);
          continue;
        }
        const method = /^public\s+(?:void|IEnumerator)\s+(\w+)\s*\(/.exec(trimmed);
        if (method !== null) {
          const explicit = pending.some((attribute) => attribute.startsWith('[Explicit'));
          const reason = /\[Explicit\("([^"]*)"\)\]/.exec(pending.join(' '))?.[1] ?? '';
          const cases = pending.filter((attribute) => attribute.startsWith('[TestCase('));
          if (cases.length > 0) {
            for (const testCase of cases) {
              const args = testCase.slice('[TestCase('.length, testCase.lastIndexOf(')')).split(',').map((arg) => nunitArgument(arg.trim(), source));
              tests.push({ assembly: definition.name, classFullName, method: method[1], name: `${method[1]}(${args.join(',')})`, explicit, reason });
            }
          } else if (pending.some((attribute) => /^\[(?:Test|UnityTest)\b/.test(attribute))) {
            tests.push({ assembly: definition.name, classFullName, method: method[1], name: method[1], explicit, reason, file: path.join(folder, name) });
          }
        }
        if (trimmed !== '' && !trimmed.startsWith('//')) pending = [];
      }
    }
  }
  return tests;
}

/** An argument of [TestCase] as NUnit writes it in a test name: texts quoted, doubles with the suffix d. */
function nunitArgument(text, source) {
  if (/^[A-Z_]+$/.test(text)) return `"${constString(source, text, 'a test file')}"`;
  if (/^-?\d+\.\d+$/.test(text)) return `${text.replace(/0+$/, '').replace(/\.$/, '.0')}d`;
  return text;
}

/** Writes the result file. `outcomes` maps a full test name to { message, stack } for a failure. */
function writeTestResults(file, project, tests, outcomes, started) {
  const time = (date) => date.toISOString().replace('T', ' ').replace(/\.\d+Z$/, 'Z');
  const ended = new Date();
  const duration = ((ended - started) / 1000).toFixed(6);
  const counts = (list) => {
    const failed = list.filter((test) => outcomes.has(`${test.classFullName}.${test.name}`)).length;
    const skipped = list.filter((test) => test.explicit).length;
    return { total: list.length, passed: list.length - failed - skipped, failed, inconclusive: 0, skipped, asserts: 0 };
  };
  const resultOf = (list) => (counts(list).failed > 0 ? 'Failed' : 'Passed');
  let id = 1000;
  const lines = [];
  const all = counts(tests);
  lines.push('<?xml version="1.0" encoding="utf-8"?>');
  lines.push(`<test-run${attributes({ id: 2, testcasecount: tests.length, result: all.failed > 0 ? 'Failed(Child)' : 'Passed', ...all, 'engine-version': '3.5.0.0', 'clr-version': '4.0.30319.42000', 'start-time': time(started), 'end-time': time(ended), duration })}>`);
  // A suite with a failed test carries site="Child" and a failure of its own, as NUnit writes it.
  const openSuite = (indent, list, members) => {
    const suiteCounts = counts(list);
    const failed = suiteCounts.failed > 0;
    lines.push(`${indent}<test-suite${attributes({ ...members, id: id++, runstate: 'Runnable', testcasecount: list.length, result: resultOf(list), site: failed ? 'Child' : undefined, 'start-time': time(started), 'end-time': time(ended), duration, ...suiteCounts })}>`);
    if (failed) lines.push(`${indent}  <failure>\n${indent}    <message>${cdata('One or more child tests had errors')}</message>\n${indent}  </failure>`);
  };
  const writeCase = (indent, test) => {
    const fullname = `${test.classFullName}.${test.name}`;
    const failure = outcomes.get(fullname);
    const common = { id: id++, name: test.name, fullname, methodname: test.method, classname: test.classFullName, seed: 1234567 };
    if (test.explicit) {
      lines.push(`${indent}<test-case${attributes({ ...common, runstate: 'Explicit', result: 'Skipped', label: 'Explicit', 'start-time': time(started), 'end-time': time(started), duration: '0.000000', asserts: 0 })}>`);
      lines.push(`${indent}  <properties>\n${indent}    <property name="_SKIPREASON" value="${xmlAttribute(test.reason)}" />\n${indent}  </properties>`);
      lines.push(`${indent}  <reason>\n${indent}    <message>${cdata(test.reason)}</message>\n${indent}  </reason>`);
    } else if (failure !== undefined) {
      lines.push(`${indent}<test-case${attributes({ ...common, runstate: 'Runnable', result: 'Failed', label: failure.label, 'start-time': time(started), 'end-time': time(ended), duration: '0.250000', asserts: 0 })}>`);
      lines.push(`${indent}  <properties />`);
      lines.push(`${indent}  <failure>\n${indent}    <message>${cdata(failure.message)}</message>\n${indent}    <stack-trace>${cdata(failure.stack)}</stack-trace>\n${indent}  </failure>`);
      lines.push(`${indent}  <output>${cdata(failure.output ?? '')}</output>`);
    } else {
      lines.push(`${indent}<test-case${attributes({ ...common, runstate: 'Runnable', result: 'Passed', 'start-time': time(started), 'end-time': time(ended), duration: '0.010000', asserts: 0 })}>`);
      lines.push(`${indent}  <properties />`);
    }
    lines.push(`${indent}</test-case>`);
  };
  // One suite per part of the namespace, then the fixture; the cases of a [TestCase] method sit in a suite of their own.
  const writeNamespace = (indent, list, prefix) => {
    const depth = prefix === '' ? 0 : prefix.split('.').length;
    for (const part of [...new Set(list.map((test) => test.classFullName.split('.')[depth]))]) {
      const fullname = prefix === '' ? part : `${prefix}.${part}`;
      const inside = list.filter((test) => test.classFullName === fullname || test.classFullName.startsWith(`${fullname}.`));
      if (inside.every((test) => test.classFullName === fullname)) {
        openSuite(indent, inside, { type: 'TestFixture', name: part, fullname, classname: fullname });
        for (const method of [...new Set(inside.map((test) => test.method))]) {
          const cases = inside.filter((test) => test.method === method);
          if (cases.length === 1 && cases[0].name === method) writeCase(`${indent}  `, cases[0]);
          else {
            openSuite(`${indent}  `, cases, { type: 'ParameterizedMethod', name: method, fullname: `${fullname}.${method}`, classname: fullname });
            for (const test of cases) writeCase(`${indent}    `, test);
            lines.push(`${indent}  </test-suite>`);
          }
        }
      } else {
        openSuite(indent, inside, { type: 'TestSuite', name: part, fullname });
        writeNamespace(`${indent}  `, inside, fullname);
      }
      lines.push(`${indent}</test-suite>`);
    }
  };
  openSuite('  ', tests, { type: 'TestSuite', name: path.basename(project), fullname: path.basename(project) });
  for (const assembly of [...new Set(tests.map((test) => test.assembly))]) {
    const inAssembly = tests.filter((test) => test.assembly === assembly);
    openSuite('    ', inAssembly, { type: 'Assembly', name: `${assembly}.dll`, fullname: path.join(project, 'Library', 'ScriptAssemblies', `${assembly}.dll`) });
    writeNamespace('      ', inAssembly, '');
    lines.push('    </test-suite>');
  }
  lines.push('  </test-suite>', '</test-run>');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${lines.join('\n')}\n`);
  return all;
}

// ---------------------------------------------------------------------------------------------------------------
// The steps
// ---------------------------------------------------------------------------------------------------------------

/** The compile at each start. Batch mode aborts when the scripts have compiler errors. */
function compile(log) {
  log.line('[ScriptCompilation] Requested script compilation because: Assetdatabase observed changes in script compilation related files');
  if (scenario !== 'compile-error') {
    log.line('Compilation of the scripts finished.', 'Reloading assemblies after finishing script compilation.');
    return true;
  }
  log.line(
    "Assets/Rts/Game/UnitVisual.cs(42,17): error CS0103: The name 'colour' does not exist in the current context",
    "Assets/Rts/Editor/Shots.cs(7,5): error CS0246: The type or namespace name 'RenderTextureDescriptorX' could not be found (are you missing a using directive or an assembly reference?)",
    'Scripts have compiler errors.',
    'Aborting batchmode due to failure:',
    'Scripts have compiler errors.',
  );
  return false;
}

/** BatchEntry.Run: the body gives null (ok) or the reason; an exception is logged and described; then Exit. */
function runBatchStep(project, log, step, body) {
  const started = Date.now();
  const details = {};
  let error;
  try {
    error = body(details);
  } catch (exception) {
    if (!(exception instanceof CsException)) throw exception;
    log.exception(exception.type, exception.message, exception.frames);
    error = `${exception.type}: ${exception.message}`;
  }
  const ok = error === null;
  writeStepFile(project, step, ok, (Date.now() - started) / 1000, ok ? '' : error, details);
  const exitCode = ok ? 0 : 1;
  log.debug(`BatchEntry ${step}: ${ok ? 'ok' : 'failed'}, exit code ${exitCode}`, `Rts.Editor.BatchEntry:Run (string,Rts.Editor.BatchEntry/StepBody) (at Assets/Rts/Editor/BatchEntry.cs:182)`);
  return exitCode;
}

/** An exception of the C# code, as Debug.LogException writes it. */
class CsException extends Error {
  constructor(type, message, frames) {
    super(message);
    this.type = type;
    this.frames = frames;
  }
}

function stepSetup(project, log, details) {
  const source = readSource(project, 'Assets/Rts/Editor/ProjectSetup.cs');
  if (scenario === 'private') {
    const home = os.homedir();
    const user = os.userInfo().username;
    const host = os.hostname();
    log.line(`[Licensing::Client] Error: the licensing client of ${user} on ${host} did not answer in time`);
    // Texts that are private on any machine. The words follow the licensing and player-connection lines of an
    // editor log; they are not copies of one.
    log.line('[Licensing::Module] Error: no entitlement for sam.doe@example.org (Machine Id: QxXa8b3kLmN0pQ9z)');
    log.line('Player connection [4242] Error: could not join [IP] 192.168.1.23 [Port] 55504');
    throw new CsException('IOException', `Sharing violation on path ${path.join(home, 'Library', 'Unity', 'cache', 'packages', 'settings.lock')}`, [
      'System.IO.FileStream..ctor (System.String path, System.IO.FileMode mode) [0x00000] in <8b2c1a9f>:0',
      `Rts.Editor.ProjectSetup.Apply () [0x00041] in ${path.join(project, 'Assets', 'Rts', 'Editor', 'ProjectSetup.cs')}:61`,
    ]);
  }
  const settingsFolder = constString(source, 'SettingsFolder', 'ProjectSetup.cs');
  const inSettings = (name) => {
    const match = new RegExp(`const string ${name} = SettingsFolder \\+ "([^"]+)"`).exec(source);
    if (match === null) throw new Error(`ProjectSetup.cs: no const string ${name}`);
    return settingsFolder + match[1];
  };
  const pipelinePath = inSettings('PipelineAssetPath');
  const rendererPath = inSettings('RendererAssetPath');
  // ProjectSetup makes the pipeline and renderer assets only when they are missing: they are committed.
  if (!fs.existsSync(path.join(project, pipelinePath))) writeAsset(project, pipelinePath, 'UniversalRenderPipelineAsset');
  if (!fs.existsSync(path.join(project, rendererPath))) writeAsset(project, rendererPath, 'UniversalRendererData');
  // URP makes its global settings and its default volume profile at the root of Assets/ when they are missing.
  writeIfMissing(path.join(project, 'Assets', 'UniversalRenderPipelineGlobalSettings.asset'), settingsAsset(114, 'UniversalRenderPipelineGlobalSettings', ['m_Name: UniversalRenderPipelineGlobalSettings']));
  writeIfMissing(path.join(project, 'Assets', 'DefaultVolumeProfile.asset'), settingsAsset(114, 'VolumeProfile', ['m_Name: DefaultVolumeProfile', 'components: []']));
  const settings = path.join(project, 'ProjectSettings');
  replaceMember(path.join(settings, 'GraphicsSettings.asset'), 'm_CustomRenderPipeline', `{fileID: 11400000, guid: ${guid()}, type: 2}`);
  const player = path.join(settings, 'ProjectSettings.asset');
  replaceMember(player, 'm_ActiveColorSpace', '1');
  replaceMember(player, 'activeInputHandler', '1');
  replaceMember(player, 'companyName', constString(source, 'CompanyName', 'ProjectSetup.cs'));
  replaceMember(player, 'productName', constString(source, 'ProductName', 'ProjectSetup.cs'));
  replaceMember(player, 'scriptingBackend', '{Standalone: 0}');
  fs.writeFileSync(path.join(settings, 'URPProjectSettings.asset'), settingsAsset(114, 'UniversalRenderPipelineEditorProjectSettings', ['m_LastMaterialVersion: 10']));

  details.colorSpace = 'Linear';
  details.defaultPipeline = pipelinePath;
  details.qualityLevels = 6;
  details.qualityLevelsWithPipeline = 6;
  details.scriptingBackend = 'Mono2x';
  details.companyName = constString(source, 'CompanyName', 'ProjectSetup.cs');
  details.productName = constString(source, 'ProductName', 'ProjectSetup.cs');
  details.activeInputHandler = 1;
  return null;
}

/** IndexModule.TILE: fixed point, 1024 per tile. */
const TILE = 1024;

/**
 * ModelPipeline.TypesToBuild: the unit types of the match data in their order, then the other types of units.json.
 * `sides` holds ModelPipeline.TypeSide of each match type: the footprint of a structure, else twice the radius.
 */
function typesToBuild(project) {
  const raw = readSource(project, 'Assets/Rts/Core/Data/RawDataGenerated.cs');
  const literal = /RAW_MATCH_DATA_JSON\s*=\s*("(?:[^"\\]|\\.)*")/.exec(raw);
  if (literal === null) throw new Error('RawDataGenerated.cs: no RAW_MATCH_DATA_JSON');
  const unitTypes = JSON.parse(JSON.parse(literal[1])).unitTypes;
  const matchTypes = unitTypes.map((type) => type.id);
  const sides = new Map(unitTypes.map((type) => [type.id, type.structure ? type.structure.footprint : (2 * type.radius) / TILE]));
  const units = JSON.parse(readSource(project, 'Assets/Rts/Models/units.json')).units;
  return { matchTypes, sides, units, all: [...matchTypes, ...Object.keys(units).filter((type) => !matchTypes.includes(type))] };
}

function stepModels(project, log, details) {
  const { sides, units, all } = typesToBuild(project);
  const prefabsFolder = constString(readSource(project, 'Assets/Rts/Game/MatchResources.cs'), 'PREFABS_FOLDER', 'MatchResources.cs');
  const failing = scenario === 'model-box' ? all.find((type) => units[type] !== undefined) : null;
  const rows = [];
  for (const [index, typeId] of all.entries()) {
    const modelId = units[typeId] ?? null;
    const prefabPath = `${prefabsFolder}/${typeId}.prefab`;
    writeAsset(project, prefabPath, 'GameObject');
    // ModelPipeline.BuildType fails a type of units.json that is not a match type. The stand-in does not copy that path.
    if (!sides.has(typeId)) throw new Error(`the stand-in has no rule for ${typeId}: units.json names it, the match data does not`);
    // SaveBox: a box of the type's side.
    const side = sides.get(typeId);
    if (typeId === failing) {
      const error = `model "${modelId}": the import gave no mesh`;
      log.debug(`Rts models: ${typeId}: ${error}`, 'Rts.Editor.ModelPipeline:BuildPlaceholderOnly (string,string,string) (at Assets/Rts/Editor/ModelPipeline.cs:583)', 'LogError');
      rows.push({ typeId, modelId, prefabPath, ok: false, placeholder: true, error, triangles: 12, sizeX: side, sizeY: side, sizeZ: side });
    } else if (modelId === null) {
      log.debug(`Rts models: ${typeId} has no model in units.json; it is drawn as a box`, 'Rts.Editor.ModelPipeline:BuildPlainBox (string) (at Assets/Rts/Editor/ModelPipeline.cs:606)', 'LogWarning');
      rows.push({ typeId, modelId: '', prefabPath, ok: true, placeholder: true, error: '', triangles: 12, sizeX: side, sizeY: side, sizeZ: side });
    } else {
      rows.push({ typeId, modelId, prefabPath, ok: true, placeholder: false, error: '', triangles: 800 + index * 311, sizeX: 1.2 + index * 0.25, sizeY: 0.75 + index * 0.1, sizeZ: 0.9 + index * 0.05 });
    }
  }
  details.results = rows;
  const failed = rows.filter((row) => !row.ok);
  return failed.length === 0 ? null : `${failed.length} of ${rows.length} models failed: ${failed.map((row) => row.typeId).join(', ')}`;
}

function stepShot(project, log, details) {
  const batch = readSource(project, 'Assets/Rts/Editor/BatchEntry.cs');
  const shotFile = constString(batch, 'ShotFile', 'BatchEntry.cs');
  const width = constNumber(batch, 'ShotWidth', 'BatchEntry.cs');
  const height = constNumber(batch, 'ShotHeight', 'BatchEntry.cs');
  const sceneFolder = constString(readSource(project, 'Assets/Rts/Editor/SceneBuilder.cs'), 'SCENE_FOLDER', 'SceneBuilder.cs');
  const scenePath = `${sceneFolder}/ModelRow.unity`;
  writeAsset(project, scenePath, 'SceneRoots');
  details.scene = scenePath;
  details.camera = 'Main Camera';
  const pngPath = path.join(project, 'Report', shotFile);
  fs.rmSync(pngPath, { force: true });
  writePicture(pngPath, width, height, 'model-row');
  details.picture = `Report/${shotFile}`;
  details.width = width;
  details.height = height;
  details.bytes = fs.statSync(pngPath).size;
  return null;
}

function stepMatch(project, log, details) {
  const resources = readSource(project, 'Assets/Rts/Game/MatchResources.cs');
  const materials = readSource(project, 'Assets/Rts/Run/MatchMaterials.cs');
  const names = arrayItems(materials, 'NAMES', 'MatchMaterials.cs').map((item) => JSON.parse(item));
  const shaders = arrayItems(materials, 'SHADERS', 'MatchMaterials.cs').map((item) => constString(materials, item, 'MatchMaterials.cs'));
  const queues = arrayItems(materials, 'RENDER_QUEUES', 'MatchMaterials.cs').map(Number);
  // A queue of -1 means the shader's own queue: 2000 (geometry) for Lit, 3000 (transparent) for Sprites/Default.
  const shaderQueue = (shader) => (shader.startsWith('Sprites/') ? 3000 : 2000);
  const materialsFolder = constString(resources, 'MATERIALS_FOLDER', 'MatchResources.cs');
  details.materials = names.map((name, i) => {
    const materialPath = `${materialsFolder}/${name}.mat`;
    writeAsset(project, materialPath, 'Material');
    return { name, shader: shaders[i], path: materialPath, renderQueue: queues[i] === -1 ? shaderQueue(shaders[i]) : queues[i] };
  });
  const scene = constString(resources, 'MATCH_SCENE', 'MatchResources.cs');
  writeAsset(project, scene, 'SceneRoots');
  fs.writeFileSync(path.join(project, 'ProjectSettings', 'EditorBuildSettings.asset'),
    settingsAsset(1045, 'EditorBuildSettings', ['m_Scenes:', '  - enabled: 1', `    path: ${scene}`, `    guid: ${guid()}`, 'm_configObjects: {}']));
  // MatchAssets.BuildPrefabs: when a prefab of TypesToBuild is missing, ModelPipeline.BuildAll runs once.
  const { matchTypes, all } = typesToBuild(project);
  const prefabsFolder = constString(resources, 'PREFABS_FOLDER', 'MatchResources.cs');
  const missing = all.filter((type) => !fs.existsSync(path.join(project, prefabsFolder, `${type}.prefab`)));
  if (missing.length > 0) for (const type of all) writeAsset(project, `${prefabsFolder}/${type}.prefab`, 'GameObject');
  details.scene = scene;
  details.firstBuildScene = scene;
  details.matchTypes = matchTypes.length;
  details.prefabs = matchTypes.length;
  details.modelsRebuilt = missing.length > 0;
  return null;
}

/** ReportJson.WriteTo of PlayMatchTests.WriteStates: test, ok, fault, seconds, the details, pictures. */
function writeStates(playFolder, test, fault, seconds, details, pictures) {
  const states = { test, ok: fault === null, fault: fault ?? '', seconds, ...details, pictures };
  fs.writeFileSync(path.join(playFolder, `${test}.json`), `${csJson(states)}\n`);
}

/** The play-mode tests of PlayMatchTests.cs. Returns the failures for the result file, by full test name. */
function runPlayTests(project, log, tests) {
  const file = 'Assets/Rts/Tests/Play/PlayMatchTests.cs';
  const source = readSource(project, file);
  const scripted = readSource(project, 'Assets/Rts/Run/ScriptedPerson.cs');
  const width = constNumber(source, 'WIDTH', file);
  const height = constNumber(source, 'HEIGHT', file);
  const seed = constNumber(source, 'WATCH_SEED', file);
  const pictureTicks = arrayItems(scripted, 'PICTURE_TICKS', 'ScriptedPerson.cs').map(Number);
  const stepNames = arrayItems(scripted, 'STEPS', 'ScriptedPerson.cs').map((item) => JSON.parse(item));
  const runs = new Map([...source.matchAll(/public IEnumerator (\w+)\(\)\s*\{\s*return Drive\(new PlayRun\("(\w+)"\)/g)].map((m) => [m[1], m[2]]));
  const playFolder = path.join(project, 'Report', 'play');
  fs.mkdirSync(playFolder, { recursive: true });
  // MatchBoot loads the materials of the step match through Resources; the first one is missing when that step failed.
  const resources = readSource(project, 'Assets/Rts/Game/MatchResources.cs');
  const firstMaterial = JSON.parse(arrayItems(readSource(project, 'Assets/Rts/Run/MatchMaterials.cs'), 'NAMES', 'MatchMaterials.cs')[0]);
  const materialPath = `${constString(resources, 'MATERIALS_FOLDER', 'MatchResources.cs')}/${firstMaterial}.mat`;
  const ready = fs.existsSync(path.join(project, materialPath));
  const sourceLine = (file, line) => `in ${path.join(project, ...file.split('/'))}:${line} `;
  const oracleFile = path.join(project, '..', 'dotnet', 'oracle', 'engine-match-hashes.jsonl');
  const oracle = fs.readFileSync(oracleFile, 'utf8').split('\n').filter((line) => line.trim() !== '').map((line) => JSON.parse(line)).find((line) => line.seed === seed);
  if (oracle === undefined) throw new Error(`no oracle line for seed ${seed}`);
  const end = { winner: oracle.winner, reason: oracle.reason, ticks: oracle.ticks, finalHash: oracle.finalHash };
  const health = { loggedErrors: 0, partsOff: [], errorLogs: 0 };
  const failures = new Map();

  for (const test of tests) {
    const run = runs.get(test.method);
    if (run === undefined) throw new Error(`${file}: the test ${test.method} does not call Drive(new PlayRun(...))`);
    for (const old of fs.readdirSync(playFolder).filter((name) => name.startsWith(run))) fs.rmSync(path.join(playFolder, old));
    const pictures = [];
    const picture = (name) => {
      writePicture(path.join(playFolder, name), width, height, name);
      pictures.push(`play/${name}`);
    };
    let fault = null;
    let details = {};
    let timeoutMs = null;
    if (!ready) {
      // MatchBoot.FailStart keeps the exception as text (Exception.ToString, with its stack) and logs it as an error.
      // WaitingForStart throws with that text, and Drive keeps the second exception as text too.
      const startError = [
        `System.InvalidOperationException: MatchResources: there is no material ${firstMaterial} at ${materialPath}. Make it with the menu ${constString(resources, 'MENU_PLAY', 'MatchResources.cs')}.`,
        `  at Rts.Game.MatchResources.LoadMaterial (System.Int32 material) [0x00041] ${sourceLine('Assets/Rts/Game/MatchResources.cs', 55)}`,
        `  at Rts.Game.MatchBoot.Start () [0x00090] ${sourceLine('Assets/Rts/Game/MatchBoot.cs', 259)}`,
      ].join('\n');
      log.debug(`MatchBoot: the match could not start. ${startError}`, 'Rts.Game.MatchBoot:LogError (string)', 'LogError');
      fault = [
        `the test threw System.InvalidOperationException: PlayMatchTests: MatchBoot could not start the match: ${startError}`,
        `  at Rts.Tests.Play.PlayMatchTests.WaitingForStart (System.Int32 waited) [0x0001c] ${sourceLine('Assets/Rts/Tests/Play/PlayMatchTests.cs', 564)}`,
        `  at Rts.Tests.Play.PlayMatchTests+<${run[0].toUpperCase()}${run.slice(1)}Steps>d__20.MoveNext () [0x0004e] ${sourceLine('Assets/Rts/Tests/Play/PlayMatchTests.cs', 153)}`,
        `  at Rts.Tests.Play.PlayMatchTests+<Drive>d__36.MoveNext () [0x0004a] ${sourceLine('Assets/Rts/Tests/Play/PlayMatchTests.cs', 498)}`,
      ].join('\n');
      // AddHealth: the app is null, so partsOff is null; the start error was logged once.
      details = { loggedErrors: 1, partsOff: null, errorLogs: 1 };
    } else if (run === 'watch' && scenario === 'play-test-stopped') {
      picture('watch-start.png');
      timeoutMs = constNumber(source, 'WATCH_TIMEOUT_MS', file);
      fault = 'the test framework stopped the test before its end, for example at its time limit; see the result file';
      details = { ...health };
    } else if (run === 'watch') {
      picture('watch-start.png');
      picture('watch-end.png');
      details = { frames: 1830, tick: end.ticks, over: true, result: end, expected: end, ...health };
    } else if (run === 'scripted') {
      // In the failing scenario the script stops at the step build-button, after the picture of the second tick.
      // ScriptedPerson.Fail writes "<step>: <expected> / <seen>"; ScriptedSteps adds the step, the frame and the tick.
      const fails = scenario === 'play-test-fails';
      const taken = fails ? pictureTicks.slice(0, 2) : pictureTicks;
      const shots = taken.map((tick, index) => {
        const name = `scripted-tick-${String(tick).padStart(6, '0')}.png`;
        picture(name);
        return { frame: 1 + tick * 2 + index, tick, picture: `play/${name}` };
      });
      const last = shots.at(-1);
      const failedStep = stepNames.indexOf('build-button');
      if (fails) fault = `step ${stepNames[failedStep]}: ${stepNames[failedStep]}: mode place of type barracks / mode select (frame ${last.frame}, tick ${last.tick})`;
      picture('scripted-end.png');
      const reached = fails ? failedStep : stepNames.length - 1;
      details = {
        frames: last.frame, tick: last.tick, over: false, done: !fails, step: stepNames[reached],
        log: stepNames.slice(0, reached + 1).map((name, i) => `${name} frame ${1 + i * 40} tick ${i * 20}`),
        shots, ...health,
      };
    } else if (run === 'projection') {
      details = {
        points: 50, checked: 50, comparisons: 150, maxErrorX: 0.000183, maxErrorY: 0.000244, meanErrorX: -0.000012,
        meanErrorY: 0.000031, maxRayAngle: 0.000002, forwardError: 0, upError: 0.000001, aspectError: 0, ...health,
      };
      picture('projection.png');
    } else {
      throw new Error(`the stand-in has no play-mode test ${run}`);
    }
    writeStates(playFolder, run, fault, 12.5, details, pictures);
    if (fault !== null) {
      const fullname = `${test.classFullName}.${test.name}`;
      const message = timeoutMs !== null ? `Timeout value of ${timeoutMs}ms was exceeded` : `${run}: ${fault}`;
      failures.set(fullname, {
        message,
        stack: `at ${test.classFullName}+<Drive>d__36.MoveNext () [0x00120] in ${path.join(project, 'Assets', 'Rts', 'Tests', 'Play', 'PlayMatchTests.cs')}:509`,
      });
      log.line(`${fullname}: ${message}`);
    }
  }
  return failures;
}

function runTests(project, log, options) {
  const platform = options.testPlatform ?? 'EditMode';
  if (platform !== 'EditMode' && platform !== 'PlayMode') throw new Error(`the stand-in runs only EditMode and PlayMode tests, not ${platform}`);
  const results = options.testResults ?? path.join(project, 'TestResults.xml');
  const started = new Date();
  const tests = findTests(project, platform);
  log.line(`Executing ${tests.length} test(s) in ${platform}`);
  let failures = new Map();
  if (platform === 'EditMode' && scenario === 'edit-test-fails') {
    const test = tests.find((item) => item.name === 'RealListsNameFilesThatExist');
    if (test === undefined) throw new Error('the scenario edit-test-fails needs the test RealListsNameFilesThatExist');
    // The test calls Check, which calls Assert.Fail with its text: the message names files by their path under Assets/.
    const model = JSON.parse(readSource(project, 'Assets/Rts/Models/models.json')).models[0];
    failures.set(`${test.classFullName}.${test.name}`, {
      message: `expected every model file to exist; faults:\nmodel ${model.id}: the file Assets/Rts/Models/${model.file} does not exist`,
      stack: `at ${test.classFullName}.Check (System.Boolean condition, System.String message) [0x00004] in ${test.file}:193\nat ${test.classFullName}.${test.name} () [0x000c4] in ${test.file}:141\n`,
      output: '',
    });
  }
  if (platform === 'PlayMode') failures = runPlayTests(project, log, tests.filter((test) => !test.explicit));
  const counts = writeTestResults(results, project, tests, failures, started);
  log.line(`Test run completed. Passed: ${counts.passed}, Failed: ${counts.failed}, Skipped: ${counts.skipped}`, `Saving results to: ${results}`);
  // The Test Framework's exit codes: 0 when every test passed, 2 when a test failed.
  return counts.failed > 0 ? 2 : 0;
}

// ---------------------------------------------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------------------------------------------

/** Unity refuses a project that another editor has open (Temp/UnityLockfile of a live process). */
function takeLock(project) {
  const lock = path.join(project, 'Temp', 'UnityLockfile');
  if (fs.existsSync(lock)) {
    const pid = Number(fs.readFileSync(lock, 'utf8'));
    let alive = false;
    try {
      process.kill(pid, 0);
      alive = true;
    } catch {
      alive = false;
    }
    if (alive) return false;
  }
  fs.mkdirSync(path.dirname(lock), { recursive: true });
  fs.writeFileSync(lock, String(process.pid));
  return true;
}

/** The step of the round that this start of the editor belongs to. */
function stepOfThisStart(options, project) {
  if (options.flags.has('-runTests')) return options.testPlatform === 'PlayMode' ? 'playtests' : 'tests';
  if (options.executeMethod !== undefined) return batchMethods(project).get(options.executeMethod) ?? 'no step';
  return 'open';
}

/** What somebody else does in the clone while the round runs (FAKE_EDITOR_MEANWHILE). */
function meanwhile(project) {
  const what = process.env.FAKE_EDITOR_MEANWHILE ?? '';
  if (what === '') return;
  const git = (args) => {
    const result = spawnSync('git', ['-c', 'commit.gpgSign=false', ...args], { cwd: project, encoding: 'utf8' });
    if (result.status !== 0) throw new Error(`git ${args[0]} of FAKE_EDITOR_MEANWHILE failed: ${result.stderr}`);
  };
  if (what.startsWith('edit:')) {
    fs.appendFileSync(what.slice('edit:'.length), '// A line that was added while the round ran.\n');
  } else if (what.startsWith('same-size:')) {
    // One small letter becomes the next one. The file keeps its size, and its time is put back.
    const file = what.slice('same-size:'.length);
    const stat = fs.statSync(file);
    const bytes = fs.readFileSync(file);
    const index = bytes.findIndex((byte) => byte >= 0x61 && byte <= 0x79);
    if (index < 0) throw new Error(`FAKE_EDITOR_MEANWHILE: ${file} has no small letter to change`);
    bytes[index] += 1;
    fs.writeFileSync(file, bytes);
    fs.utimesSync(file, stat.atime, stat.mtime);
  } else if (what === 'commit') {
    git(['commit', '--quiet', '--allow-empty', '-m', 'A commit that was made while the round ran']);
  } else if (what === 'orphan') {
    git(['checkout', '--quiet', '--orphan', 'a-branch-without-a-commit']);
  } else {
    throw new Error(`FAKE_EDITOR_MEANWHILE must be "edit:<file>", "same-size:<file>", "commit" or "orphan"; got ${what}`);
  }
}

function main() {
  if (!Object.hasOwn(SCENARIOS, scenario)) {
    console.error(`FAKE_EDITOR_SCENARIO must be one of ${Object.keys(SCENARIOS).join(', ')}; got ${scenario}`);
    return 3;
  }
  if (process.env.FAKE_EDITOR_PID_FILE) fs.appendFileSync(process.env.FAKE_EDITOR_PID_FILE, `${process.pid}\n`);
  const options = parseCommandLine(process.argv.slice(2));
  if (!options.flags.has('-batchmode')) throw new Error('the stand-in runs only in batch mode (-batchmode)');
  if (options.logFile === undefined) throw new Error('the stand-in needs -logFile');
  if (options.projectPath === undefined || !fs.existsSync(path.join(options.projectPath, 'Assets'))) {
    throw new Error('-projectPath must name a folder with an Assets folder');
  }
  const project = path.resolve(options.projectPath);
  if (stepOfThisStart(options, project) === (process.env.FAKE_EDITOR_MEANWHILE_STEP ?? 'open')) meanwhile(project);
  const log = new EditorLog(options.logFile);
  // A real log names the user in the channel of the licensing client, and it holds error lines that do not
  // matter even when every step passes. The round must scrub the first and see past the second.
  log.line(
    '[Licensing::Module] Trying to connect to existing licensing client channel...',
    `[Licensing::IpcConnector] Successfully connected to the License Client on channel: "LicenseClient-${os.userInfo().username}-${version.replace(/[a-z]\d+$/, '')}"`,
    `Built from '${version.split('.').slice(0, 2).join('.')}/staging' branch; Version is '${version} (0a1b2c3d4e5f) revision 1234567'; Using compiler version '160040219'; Build Type 'Release'`,
    `OS: '${os.type()} ${os.release()}' Language: 'en' Physical Memory: ${Math.round(os.totalmem() / 1048576)} MB`,
    'COMMAND LINE ARGUMENTS:',
    process.argv[1],
    ...process.argv.slice(2),
    '[Licensing::Module] Error: Access token is unavailable; failed to update',
  );
  if (!takeLock(project)) {
    log.line('It looks like another Unity instance is running with this project open.', 'Multiple Unity instances cannot open the same project.', `Project: ${project}`);
    return 1;
  }
  log.line(`Successfully changed project path to: ${project}`);
  makeProjectFiles(project);
  writeMissingMetas(project);

  if (options.flags.has('-runTests') && options.flags.has('-quit')) {
    log.line('Error: -quit is not supported while tests run (Test Framework, command-line reference).');
    return 1;
  }
  if (!compile(log)) return 1;

  let exitCode;
  if (options.flags.has('-runTests')) {
    exitCode = runTests(project, log, options);
  } else if (options.executeMethod !== undefined) {
    const methods = batchMethods(project);
    const step = methods.get(options.executeMethod);
    if (step === undefined) {
      log.line(`executeMethod method '${options.executeMethod}' could not be found.`, 'Argument was -executeMethod ' + options.executeMethod);
      return 1;
    }
    if (step === 'setup' && scenario === 'hang') {
      log.line('ProjectSetup.Apply: waiting for the package manager ...');
      return null; // never ends: the round must stop it at its time limit
    }
    const bodies = { setup: stepSetup, models: stepModels, shot: stepShot, match: stepMatch };
    if (bodies[step] === undefined) throw new Error(`the stand-in has no body for the step ${step}`);
    if (step === 'match' && scenario === 'exit-no-file') {
      log.line('Received signal SIGSEGV', 'Obtained 12 stack frames.', '#0  0x0001a2b3c4 in MatchAssets::Build', 'Crash!!!');
      return 1;
    }
    exitCode = runBatchStep(project, log, step, (details) => bodies[step](project, log, details));
  } else if (options.flags.has('-quit')) {
    exitCode = 0;
  } else {
    log.line('Batch mode without -quit: the editor stays open.');
    return null;
  }
  writeMissingMetas(project);
  log.line(exitCode === 0 ? 'Exiting batchmode successfully now!' : `Exiting batchmode with exit code ${exitCode}`, `Application will terminate with return code ${exitCode}`);
  fs.rmSync(path.join(project, 'Temp'), { recursive: true, force: true });
  return exitCode;
}

let code;
try {
  code = main();
} catch (error) {
  console.error(`fake-editor: ${error.stack}`);
  code = 3;
}
if (code === null) setInterval(() => {}, 60_000);
else process.exitCode = code;
