// tools/build.mjs copies maps/** to dist/maps/ byte for byte and adds those files to the source hash
// (play-spec section 11). The build runs on a small project in a temporary folder, never on the real dist/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';

const TOOLS = join(import.meta.dirname, '..', 'tools');
/** A PNG signature plus bytes that text handling would change: the copy must keep them as they are. */
const BINARY_MAP_FILE = Uint8Array.from([137, 80, 78, 71, 13, 10, 26, 10, 0, 255, 13, 10, 128]);

function writeFile(path: string, content: string | Uint8Array): void {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, content);
}

/** A project with the build tool, one source file, one public file and one map. */
function makeProject(): string {
  const root = mkdtempSync(join(tmpdir(), 'build-maps-'));
  for (const file of ['build.mjs', 'lib/js-lexer.mjs']) {
    mkdirSync(dirname(join(root, 'tools', file)), { recursive: true });
    copyFileSync(join(TOOLS, file), join(root, 'tools', file));
  }
  writeFile(join(root, 'src', 'main.ts'), "import { two } from './two.ts';\nexport const four: number = two + two;\n");
  writeFile(join(root, 'src', 'two.ts'), 'export const two: number = 2;\n');
  writeFile(join(root, 'public', 'index.html'), '<!doctype html><title>t</title>\n');
  writeFile(join(root, 'maps', 'tiny', 'map.json'), '{ "name": "tiny" }\n');
  writeFile(join(root, 'maps', 'tiny', 'height.png'), BINARY_MAP_FILE);
  writeFile(join(root, 'maps', 'tiny', '.DS_Store'), 'finder data');
  return root;
}

function build(root: string): { status: number | null; stdout: string; stderr: string; sourceHash: string | null } {
  const result = spawnSync(process.execPath, [join(root, 'tools', 'build.mjs')], { encoding: 'utf8' });
  const infoPath = join(root, 'dist', 'build-info.json');
  const sourceHash = existsSync(infoPath) ? (JSON.parse(readFileSync(infoPath, 'utf8')) as { sourceHash: string }).sourceHash : null;
  return { status: result.status, stdout: result.stdout, stderr: result.stderr, sourceHash };
}

test('the build copies map files as they are to dist/maps/, without dot files, and prints its line', () => {
  const root = makeProject();
  try {
    const result = build(root);
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, /^build: 2 TypeScript files -> dist\/src, public\/ copied to dist\/, 2 map files copied to dist\/maps\/, source hash [0-9a-f]{12}\n$/);
    assert.deepEqual(readFileSync(join(root, 'dist', 'maps', 'tiny', 'height.png')), Buffer.from(BINARY_MAP_FILE));
    assert.equal(readFileSync(join(root, 'dist', 'maps', 'tiny', 'map.json'), 'utf8'), '{ "name": "tiny" }\n');
    assert.equal(existsSync(join(root, 'dist', 'maps', 'tiny', '.DS_Store')), false);
    assert.match(result.sourceHash ?? '', /^[0-9a-f]{64}$/);
    assert.equal(existsSync(join(root, 'dist', 'index.html')), true, 'public/ is still copied');
    assert.match(readFileSync(join(root, 'dist', 'src', 'main.js'), 'utf8'), /from '\.\/two\.js'/);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('the source hash covers the map files: a changed or added map file changes it, a dot file does not', () => {
  const root = makeProject();
  try {
    const first = build(root).sourceHash;
    assert.equal(build(root).sourceHash, first, 'the same files give the same hash');

    writeFile(join(root, 'maps', 'tiny', '.DS_Store'), 'other finder data');
    assert.equal(build(root).sourceHash, first, 'dot files are not part of the build');

    writeFile(join(root, 'maps', 'tiny', 'map.json'), '{ "name": "tiny", "width": 4 }\n');
    const changed = build(root).sourceHash;
    assert.notEqual(changed, first);

    writeFile(join(root, 'maps', 'other', 'entities.json'), '{}\n');
    const added = build(root);
    assert.notEqual(added.sourceHash, changed);
    assert.equal(readFileSync(join(root, 'dist', 'maps', 'other', 'entities.json'), 'utf8'), '{}\n');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('the build fails without a maps folder', () => {
  const root = makeProject();
  try {
    rmSync(join(root, 'maps'), { recursive: true });
    const result = build(root);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /build failed: folder not found: .*maps/);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
