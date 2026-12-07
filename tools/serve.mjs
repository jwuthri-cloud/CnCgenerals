// Static file server for the browser pages, with only Node built-ins.
// Usage: node tools/serve.mjs [--port 5173] [--root dist]
//
// - GET/HEAD serve files from --root, and /node_modules/** from the project node_modules (read-only).
// - POST /report?name=<name> saves the JSON body as results/<name>-<UTC timestamp>.json.
// - Every response is cross-origin isolated (COOP/COEP) and not cached.
// - Listens on 127.0.0.1 only.

import { createServer } from 'node:http';
import { createReadStream } from 'node:fs';
import { mkdir, realpath, stat, writeFile } from 'node:fs/promises';
import { pipeline } from 'node:stream/promises';
import { dirname, extname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const projectRoot = join(dirname(fileURLToPath(import.meta.url)), '..');
const nodeModulesDir = join(projectRoot, 'node_modules');
const resultsDir = join(projectRoot, 'results');

const HOST = '127.0.0.1';
const REPORT_BODY_LIMIT = 5 * 1024 * 1024;
const REPORT_NAME = /^[A-Za-z0-9_-]{1,64}$/;

const MIME_TYPES = new Map([
  ['.html', 'text/html; charset=utf-8'],
  ['.js', 'text/javascript; charset=utf-8'],
  ['.mjs', 'text/javascript; charset=utf-8'],
  ['.json', 'application/json; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'],
  ['.png', 'image/png'],
  ['.jpg', 'image/jpeg'],
  ['.jpeg', 'image/jpeg'],
  ['.svg', 'image/svg+xml'],
  ['.wasm', 'application/wasm'],
  ['.glb', 'model/gltf-binary'],
  ['.gltf', 'model/gltf+json'],
  ['.bin', 'application/octet-stream'],
]);

const COMMON_HEADERS = {
  'Cross-Origin-Opener-Policy': 'same-origin',
  'Cross-Origin-Embedder-Policy': 'require-corp',
  'Cache-Control': 'no-store',
};

class HttpError extends Error {
  /** @param {number} status @param {string} message */
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function readOptions() {
  const { values } = parseArgs({
    options: {
      port: { type: 'string', default: '5173' },
      root: { type: 'string', default: join(projectRoot, 'dist') },
    },
    strict: true,
  });
  const port = Number(values.port);
  // Port 0 asks the system for any free port; the chosen port is printed at start.
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    throw new Error(`--port must be an integer from 0 to 65535, got "${values.port}"`);
  }
  return { port, root: resolve(values.root) };
}

/**
 * Maps a URL path to a file inside `baseDir`, or throws 403 if it escapes it.
 * Symbolic links are resolved before the check.
 * @param {string} baseDir real path of the served folder
 * @param {string} urlPath decoded path below the folder, starting with "/"
 */
async function resolveInside(baseDir, urlPath) {
  if (urlPath.includes('\0')) throw new HttpError(400, 'bad path');
  const candidate = resolve(baseDir, '.' + urlPath);
  if (candidate !== baseDir && !candidate.startsWith(baseDir + sep)) {
    throw new HttpError(403, 'path escapes the served folder');
  }
  let real;
  try {
    real = await realpath(candidate);
  } catch {
    throw new HttpError(404, 'not found');
  }
  if (real !== baseDir && !real.startsWith(baseDir + sep)) {
    throw new HttpError(403, 'path escapes the served folder');
  }
  const info = await stat(real);
  if (info.isDirectory()) return resolveInside(baseDir, join(urlPath, 'index.html'));
  if (!info.isFile()) throw new HttpError(404, 'not found');
  return { path: real, size: info.size };
}

/** @param {string} rawPath percent-encoded URL path */
function decodePath(rawPath) {
  try {
    return decodeURIComponent(rawPath);
  } catch {
    throw new HttpError(400, 'bad percent-encoding in path');
  }
}

/**
 * @param {import('node:http').IncomingMessage} req
 * @param {import('node:http').ServerResponse} res
 * @param {URL} url
 * @param {{ siteDir: string, modulesDir: string | null }} dirs
 */
async function serveFile(req, res, url, dirs) {
  const path = decodePath(url.pathname);
  let file;
  if (path === '/node_modules' || path.startsWith('/node_modules/')) {
    if (dirs.modulesDir === null) throw new HttpError(404, 'node_modules folder not found');
    file = await resolveInside(dirs.modulesDir, path.slice('/node_modules'.length) || '/');
  } else {
    file = await resolveInside(dirs.siteDir, path);
  }
  res.writeHead(200, {
    ...COMMON_HEADERS,
    'Content-Type': MIME_TYPES.get(extname(file.path).toLowerCase()) ?? 'application/octet-stream',
    'Content-Length': file.size,
  });
  if (req.method === 'HEAD') {
    res.end();
    return;
  }
  await pipeline(createReadStream(file.path), res);
}

/** @param {import('node:http').IncomingMessage} req @returns {Promise<string>} */
async function readBody(req) {
  const declared = Number(req.headers['content-length'] ?? 0);
  if (declared > REPORT_BODY_LIMIT) throw new HttpError(413, `body larger than ${REPORT_BODY_LIMIT} bytes`);
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > REPORT_BODY_LIMIT) throw new HttpError(413, `body larger than ${REPORT_BODY_LIMIT} bytes`);
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString('utf8');
}

/**
 * @param {import('node:http').IncomingMessage} req
 * @param {import('node:http').ServerResponse} res
 * @param {URL} url
 */
async function saveReport(req, res, url) {
  const name = url.searchParams.get('name') ?? '';
  if (!REPORT_NAME.test(name)) {
    throw new HttpError(400, 'name must be 1 to 64 letters, digits, "-" or "_"');
  }
  const body = await readBody(req);
  let data;
  try {
    data = JSON.parse(body);
  } catch (error) {
    throw new HttpError(400, `body is not valid JSON: ${error instanceof Error ? error.message : String(error)}`);
  }
  // ISO time without ":" and "." so the name is valid on every file system.
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const fileName = `${name}-${stamp}.json`;
  await mkdir(resultsDir, { recursive: true });
  try {
    await writeFile(join(resultsDir, fileName), JSON.stringify(data, null, 2) + '\n', { flag: 'wx' });
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'EEXIST') {
      throw new HttpError(409, `report ${fileName} already exists; send it again`);
    }
    throw error;
  }
  sendJson(res, 201, { file: `results/${fileName}` });
}

/** @param {import('node:http').ServerResponse} res @param {number} status @param {unknown} payload */
function sendJson(res, status, payload) {
  const body = JSON.stringify(payload) + '\n';
  res.writeHead(status, {
    ...COMMON_HEADERS,
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
}

/**
 * @param {import('node:http').IncomingMessage} req
 * @param {import('node:http').ServerResponse} res
 * @param {{ siteDir: string, modulesDir: string | null }} dirs
 */
async function handle(req, res, dirs) {
  const url = new URL(req.url ?? '/', `http://${HOST}`);
  if (url.pathname === '/report') {
    if (req.method !== 'POST') throw new HttpError(405, '/report accepts POST only');
    await saveReport(req, res, url);
  } else if (req.method === 'GET' || req.method === 'HEAD') {
    await serveFile(req, res, url, dirs);
  } else {
    throw new HttpError(405, `method ${req.method} not allowed`);
  }
}

/** @param {string} dir @returns {Promise<string | null>} real path, or null when the folder does not exist */
async function realDirOrNull(dir) {
  try {
    const real = await realpath(dir);
    return (await stat(real)).isDirectory() ? real : null;
  } catch {
    return null;
  }
}

async function main() {
  const { port, root } = readOptions();
  const siteDir = await realDirOrNull(root);
  if (siteDir === null) throw new Error(`--root folder not found: ${root} (run "node tools/build.mjs" first?)`);
  const modulesDir = await realDirOrNull(nodeModulesDir);
  const dirs = { siteDir, modulesDir };

  const server = createServer((req, res) => {
    const started = performance.now();
    res.on('finish', () => {
      const ms = (performance.now() - started).toFixed(1);
      console.log(`${new Date().toISOString()} ${req.method} ${req.url} ${res.statusCode} ${ms}ms`);
    });
    handle(req, res, dirs).catch((error) => {
      const status = error instanceof HttpError ? error.status : 500;
      if (status === 500) console.error(error);
      if (res.headersSent) {
        res.destroy();
      } else {
        sendJson(res, status, { error: error instanceof Error ? error.message : String(error) });
      }
    });
  });
  server.listen(port, HOST, () => {
    const address = server.address();
    const actualPort = typeof address === 'object' && address !== null ? address.port : port;
    console.log(`serving ${siteDir} at http://${HOST}:${actualPort}/ (node_modules: ${modulesDir ?? 'not found'})`);
  });
}

main().catch((error) => {
  console.error(`serve failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
});
