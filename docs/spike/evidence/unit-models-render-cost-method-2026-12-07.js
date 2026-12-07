// Measurement scripts of unit-models-render-cost-2026-12-07.json. Not part of the game: each script was run in the
// benchmark page through the browser tool (top-level await), right after the page was opened.
//
// Why forced frames: the app window was covered or not in view, so the page got only a few requestAnimationFrame
// callbacks per second. The scripts replace window.requestAnimationFrame, keep the page's own frame callback and
// call it.
//
// Per timed frame:
//   cpuMs  = the frame callback alone (JavaScript and WebGL command encoding)
//   wallMs = the frame callback plus gl.readPixels of one pixel, which waits for the GPU
//   gpuMs  = a GPU timer query (see each script)
// After each frame the script returns to the event loop through a MessageChannel (timers are slowed down in a page
// that is not in view; message channels are not), so that the timer queries can resolve.
//
// After a back-to-back run the page stops with an error: the scripts hand it back to the real requestAnimationFrame,
// whose next timestamp is earlier than the last synthetic one, so the page computes a time step below 0 ("baked
// clips: the time step must be ... at or above 0"). This is after the timed frames and after the result is sent.
//
// Part A is the script of the runs that count (all 500 units drawn). Part B holds the two earlier scripts; their
// page had no bench=1, so it drew only the units that player 0 can see (250 at the start).

// ===============================================================================================================
// Part A. All 500 units. Page: /render.html?bench=1&units=500&seconds=600&models=<0|1>. The statements as run: the
// browser tool got them as the body of an async function with the parameter PROTOCOL ('back-to-back' or 'paced').
// bench=1 makes the page draw every unit; seconds=600 keeps the page's own meter from finishing, so the page
// uploads nothing. gpuMs is the GPU frame time of Babylon.js (the counter that the benchmark page itself reads).
// The result goes to the dev server, which saves it as results/forced-frames-<time>.json.
// ===============================================================================================================
async function measureAll500(PROTOCOL_ARGUMENT) {
  const PROTOCOL = PROTOCOL_ARGUMENT;
  const WARM = PROTOCOL === 'paced' ? 60 : 120;
  const MEASURED = PROTOCOL === 'paced' ? 480 : 600;
  const PACE_MS = 1000 / 60;
  const statusText = () => document.getElementById('status')?.textContent ?? '';
  const yieldTurn = () =>
    new Promise((resolve) => {
      const c = new MessageChannel();
      c.port1.onmessage = () => resolve();
      c.port2.postMessage(0);
    });
  const waitStart = performance.now();
  while (!statusText().startsWith('RUNNING')) {
    if (statusText().startsWith('ERROR')) throw new Error(statusText());
    if (performance.now() - waitStart > 40000) throw new Error('not running after 40 s: ' + statusText());
    await new Promise((r) => setTimeout(r, 200));
  }
  // How many real animation frames the page gets per second: about 1 when the app window is covered, the display rate
  // when it is in view. It is a state of the machine that the measurement cannot set, so it is recorded.
  const countRealFrames = (raf) =>
    new Promise((resolve) => {
      let n = 0;
      const s = performance.now();
      const tick = () => {
        n++;
        if (performance.now() - s < 1000) raf(tick);
        else resolve(n);
      };
      raf(tick);
      setTimeout(() => resolve(n), 2500);
    });
  const original = window.requestAnimationFrame.bind(window);
  const realFramesPerSecondBefore = await countRealFrames(original);
  let pending = null;
  window.requestAnimationFrame = (callback) => {
    pending = callback;
    return 0;
  };
  const capStart = performance.now();
  while (pending === null) {
    if (performance.now() - capStart > 10000) throw new Error('no frame callback captured');
    await new Promise((r) => setTimeout(r, 100));
  }
  const { EngineStore } = await import('@babylonjs/core/Engines/engineStore.js');
  const engine = EngineStore.Instances[0];
  const scene = engine.scenes[0];
  const counter = engine.getGPUFrameTimeCounter();
  const canvas = document.getElementById('render-canvas');
  const gl = canvas.getContext('webgl2');
  const pixel = new Uint8Array(4);
  const wall = [];
  const cpu = [];
  const gpu = [];
  let seenCount = counter.count;
  let drawCalls = null;
  let t = performance.now();
  let measureStart = 0;
  for (let i = 0; i < WARM + MEASURED; i++) {
    const callback = pending;
    pending = null;
    if (callback === null) throw new Error('the page asked for no next frame');
    const measured = i >= WARM;
    if (i === WARM) {
      measureStart = performance.now();
      seenCount = counter.count;
    }
    const t0 = performance.now();
    t = PROTOCOL === 'paced' ? t0 : t + 1000 / 60;
    callback(t);
    const t1 = performance.now();
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
    const t2 = performance.now();
    if (measured) {
      wall.push(t2 - t0);
      cpu.push(t1 - t0);
      drawCalls = engine._drawCalls.current;
    }
    if (PROTOCOL === 'paced') {
      do {
        await yieldTurn();
      } while (performance.now() - t0 < PACE_MS);
    } else {
      await yieldTurn();
    }
    if (measured && counter.count !== seenCount) {
      seenCount = counter.count;
      gpu.push(counter.current / 1e6);
    }
  }
  const measuredSeconds = (performance.now() - measureStart) / 1000;
  window.requestAnimationFrame = original;
  if (pending !== null) original(pending);
  const realFramesPerSecondAfter = await countRealFrames(original);
  const round = (v) => Math.round(v * 1000) / 1000;
  const stats = (values) => {
    if (values.length === 0) return null;
    const s = [...values].sort((a, b) => a - b);
    const q = (p) => s[Math.max(1, Math.ceil(p * s.length)) - 1];
    return { n: s.length, p50: round(q(0.5)), p95: round(q(0.95)), p99: round(q(0.99)), mean: round(s.reduce((a, v) => a + v, 0) / s.length), min: round(s[0]), max: round(s[s.length - 1]) };
  };
  const params = new URLSearchParams(location.search);
  const build = await fetch('/build-info.json').then((r) => r.json());
  const report = {
    kind: 'forced-frames',
    scriptVersion: 3,
    protocol: PROTOCOL,
    page: location.pathname + location.search,
    models: params.get('models') === '1',
    sourceHash: build.sourceHash,
    renderer: engine.getGlInfo().renderer,
    canvas: [canvas.width, canvas.height],
    devicePixelRatio: window.devicePixelRatio,
    documentHidden: document.hidden,
    realFramesPerSecondBefore,
    realFramesPerSecondAfter,
    warmUpFrames: WARM,
    timedFrames: MEASURED,
    timedFramesPerSecond: round(MEASURED / measuredSeconds),
    drawCalls,
    drawnMeshes: scene.meshes.filter((m) => m.isEnabled() && m.thinInstanceCount > 0).map((m) => ({ name: m.name, copies: m.thinInstanceCount, triangles: Math.round(m.getTotalIndices() / 3) })),
    stats: { wallMs: stats(wall), cpuMs: stats(cpu), gpuMs: stats(gpu) },
    frames: { wallMs: wall.map(round), cpuMs: cpu.map(round), gpuMs: gpu.map(round) },
  };
  const saved = await fetch('/report?name=forced-frames', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(report) }).then((r) => r.json());
  return ({ saved, protocol: report.protocol, models: report.models, realFramesPerSecondBefore, realFramesPerSecondAfter, timedFramesPerSecond: report.timedFramesPerSecond, drawCalls, copies: report.drawnMeshes.map((m) => m.name + ':' + m.copies).join(' '), stats: report.stats });
}

// ===============================================================================================================
// Part B. Earlier runs, units in view only. Page: /render.html?units=500&models=<0|1>. gpuMs is a timer query of
// the script around the frame callback.
// ===============================================================================================================
// ---------------------------------------------------------------------------------------------------------------
// 1. Frames back to back: 120 warm-up frames, then 600 timed frames, synthetic timestamps 1/60 s apart.
// ---------------------------------------------------------------------------------------------------------------
async function measureBackToBack() {
  const statusText = () => document.getElementById('status')?.textContent ?? '';
  const yieldTurn = () =>
    new Promise((resolve) => {
      const c = new MessageChannel();
      c.port1.onmessage = () => resolve();
      c.port2.postMessage(0);
    });
  const waitStart = performance.now();
  while (!statusText().startsWith('RUNNING')) {
    if (statusText().startsWith('ERROR')) throw new Error(statusText());
    if (performance.now() - waitStart > 40000) throw new Error('not running after 40 s: ' + statusText());
    await new Promise((r) => setTimeout(r, 200));
  }
  const original = window.requestAnimationFrame.bind(window);
  let pending = null;
  window.requestAnimationFrame = (callback) => {
    pending = callback;
    return 0;
  };
  const capStart = performance.now();
  while (pending === null) {
    if (performance.now() - capStart > 10000) throw new Error('no frame callback captured');
    await new Promise((r) => setTimeout(r, 100));
  }
  const canvas = document.getElementById('render-canvas');
  const gl = canvas.getContext('webgl2');
  const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  const pixel = new Uint8Array(4);
  const WARM = 120,
    MEASURED = 600;
  let t = performance.now();
  const wall = [],
    cpu = [],
    gpu = [];
  let queue = [];
  const drain = () => {
    while (queue.length > 0 && gl.getQueryParameter(queue[0], gl.QUERY_RESULT_AVAILABLE)) {
      const q = queue.shift();
      gpu.push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6);
      gl.deleteQuery(q);
    }
  };
  const loopStart = performance.now();
  for (let i = 0; i < WARM + MEASURED; i++) {
    const callback = pending;
    pending = null;
    if (callback === null) throw new Error('the page asked for no next frame');
    const measured = i >= WARM;
    let q = null;
    if (measured && ext) {
      q = gl.createQuery();
      gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
    }
    const t0 = performance.now();
    t += 1000 / 60;
    callback(t);
    const t1 = performance.now();
    if (q) {
      gl.endQuery(ext.TIME_ELAPSED_EXT);
      queue.push(q);
    }
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
    const t2 = performance.now();
    if (measured) {
      wall.push(t2 - t0);
      cpu.push(t1 - t0);
    }
    await yieldTurn();
    drain();
  }
  const loopMs = performance.now() - loopStart;
  const pollStart = performance.now();
  while (queue.length > 0 && performance.now() - pollStart < 5000) {
    await yieldTurn();
    drain();
  }
  const disjoint = ext ? gl.getParameter(ext.GPU_DISJOINT_EXT) : null;
  window.requestAnimationFrame = original;
  if (pending !== null) original(pending);
  const stats = (values) => {
    if (values.length === 0) return null;
    const s = [...values].sort((a, b) => a - b);
    const q = (p) => s[Math.max(1, Math.ceil(p * s.length)) - 1];
    const r = (v) => Math.round(v * 1000) / 1000;
    return { n: s.length, p50: r(q(0.5)), p95: r(q(0.95)), mean: r(s.reduce((a, v) => a + v, 0) / s.length), min: r(s[0]), max: r(s[s.length - 1]) };
  };
  return {
    url: location.search,
    hidden: document.hidden,
    disjoint,
    unresolvedQueries: queue.length,
    loopMs: Math.round(loopMs),
    wallMs: stats(wall),
    cpuMs: stats(cpu),
    gpuMs: stats(gpu),
  };
}

// ---------------------------------------------------------------------------------------------------------------
// 2. Paced frames: 60 warm-up frames, then 480 timed frames with real timestamps; a frame starts 16.7 ms or more
//    after the one before.
// ---------------------------------------------------------------------------------------------------------------
async function measurePaced() {
  const PACE_MS = 1000 / 60;
  const WARM = 60,
    MEASURED = 480;
  const statusText = () => document.getElementById('status')?.textContent ?? '';
  const yieldTurn = () =>
    new Promise((resolve) => {
      const c = new MessageChannel();
      c.port1.onmessage = () => resolve();
      c.port2.postMessage(0);
    });
  const waitStart = performance.now();
  while (!statusText().startsWith('RUNNING')) {
    if (statusText().startsWith('ERROR')) throw new Error(statusText());
    if (performance.now() - waitStart > 40000) throw new Error('not running after 40 s: ' + statusText());
    await new Promise((r) => setTimeout(r, 200));
  }
  const original = window.requestAnimationFrame.bind(window);
  let pending = null;
  window.requestAnimationFrame = (callback) => {
    pending = callback;
    return 0;
  };
  const capStart = performance.now();
  while (pending === null) {
    if (performance.now() - capStart > 10000) throw new Error('no frame callback captured');
    await new Promise((r) => setTimeout(r, 100));
  }
  const canvas = document.getElementById('render-canvas');
  const gl = canvas.getContext('webgl2');
  const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  const pixel = new Uint8Array(4);
  const wall = [],
    cpu = [],
    gpu = [];
  let queue = [];
  const drain = () => {
    while (queue.length > 0 && gl.getQueryParameter(queue[0], gl.QUERY_RESULT_AVAILABLE)) {
      const q = queue.shift();
      gpu.push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6);
      gl.deleteQuery(q);
    }
  };
  let measureStart = 0;
  for (let i = 0; i < WARM + MEASURED; i++) {
    const callback = pending;
    pending = null;
    if (callback === null) throw new Error('the page asked for no next frame');
    const measured = i >= WARM;
    if (i === WARM) measureStart = performance.now();
    let q = null;
    if (measured && ext) {
      q = gl.createQuery();
      gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
    }
    const t0 = performance.now();
    callback(t0);
    const t1 = performance.now();
    if (q) {
      gl.endQuery(ext.TIME_ELAPSED_EXT);
      queue.push(q);
    }
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
    const t2 = performance.now();
    if (measured) {
      wall.push(t2 - t0);
      cpu.push(t1 - t0);
    }
    do {
      await yieldTurn();
    } while (performance.now() - t0 < PACE_MS);
    drain();
  }
  const measuredSeconds = (performance.now() - measureStart) / 1000;
  const pollStart = performance.now();
  while (queue.length > 0 && performance.now() - pollStart < 5000) {
    await yieldTurn();
    drain();
  }
  const disjoint = ext ? gl.getParameter(ext.GPU_DISJOINT_EXT) : null;
  window.requestAnimationFrame = original;
  if (pending !== null) original(pending);
  const stats = (values) => {
    if (values.length === 0) return null;
    const s = [...values].sort((a, b) => a - b);
    const q = (p) => s[Math.max(1, Math.ceil(p * s.length)) - 1];
    const r = (v) => Math.round(v * 1000) / 1000;
    return { n: s.length, p50: r(q(0.5)), p95: r(q(0.95)), p99: r(q(0.99)), mean: r(s.reduce((a, v) => a + v, 0) / s.length), min: r(s[0]), max: r(s[s.length - 1]) };
  };
  return {
    url: location.search,
    hidden: document.hidden,
    disjoint,
    unresolvedQueries: queue.length,
    framesPerSecond: Math.round((MEASURED / measuredSeconds) * 100) / 100,
    wallMs: stats(wall),
    cpuMs: stats(cpu),
    gpuMs: stats(gpu),
  };
}
