// Balance matrix (milestone-1 slice 11): AI against AI over the 16 faction pairings on spike-crossing.
//   node tools/balance-matrix.mjs [seeds=20] [--map=spike-crossing] [--matches] [--kills] [--superweapons=off] [--minutes=60] [--from=1] [--pair=china,iraq] [--json=out.json]
// Prints the win percent of each side per non-mirror pairing (35 to 65 is the target), wins per faction outside the
// mirrors, the match-length median and range, and per faction the units trained and the credits of enemy units and
// structures each own type destroyed. --matches adds one line per match, --kills the top killer>victim pairs. Runs the pairings in parallel worker threads.
// Kill credits come from the killer the sim names on the killing hit: a load hook adds one callback to deaths.ts
// in this process only (the sim files are not changed).
import { readFileSync, writeFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { availableParallelism } from 'node:os';
import { join } from 'node:path';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

const root = join(import.meta.dirname, '..');

if (isMainThread) {
  const args = process.argv.slice(2);
  const opt = (name, fallback) => args.find((a) => a.startsWith(`--${name}=`))?.slice(name.length + 3) ?? fallback;
  const seeds = Number(args.find((a) => /^\d+$/.test(a)) ?? 20);
  const map = opt('map', 'spike-crossing');
  const superweapons = opt('superweapons', 'on') !== 'off';
  // A match still running at this length counts as a draw (the game's own limit is 2 hours, PLAY_MAX_TICKS).
  const maxTicks = Number(opt('minutes', 60)) * 1800;
  // The first seed: --from=21 with 20 seeds plays seeds 21 to 40, a second sample to confirm a result.
  const from = Number(opt('from', 1));
  // Only the two orders of one pairing (and no mirror), to study it with more seeds.
  const only = opt('pair', null)?.split(',');
  const detail = args.includes('--matches');
  const kills = args.includes('--kills');
  const { FACTION_IDS, MATCH_UNIT_TYPES } = await import('../src/data/match-data.ts');
  const cost = Object.fromEntries(MATCH_UNIT_TYPES.map((t) => [t.id, t.build?.cost ?? 0]));
  // One job per pairing and block of 5 seeds, so the workers stay busy.
  const pairs = FACTION_IDS.flatMap((a) => FACTION_IDS.map((b) => [a, b]));
  const jobs = pairs.filter((f) => only === undefined || (f[0] !== f[1] && only.includes(f[0]) && only.includes(f[1]))).flatMap((f) =>
    Array.from({ length: Math.ceil(seeds / 5) }, (_, k) => ({ factions: f, first: from + k * 5, last: from + Math.min(seeds, k * 5 + 5) - 1, map, superweapons, maxTicks })),
  );
  const results = [];
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(jobs.length, availableParallelism()) }, async () => {
      while (next < jobs.length) {
        const job = jobs[next++];
        results.push(await run(job));
      }
    }),
  );
  const order = (r) => FACTION_IDS.indexOf(r.factions[0]) * 1000 + FACTION_IDS.indexOf(r.factions[1]) * 100 + r.matches[0].seed;
  results.sort((a, b) => order(a) - order(b));
  report(results, FACTION_IDS, detail, kills, cost);
  const out = opt('json', null);
  if (out !== null) writeFileSync(out, JSON.stringify(results));
} else {
  // Worker: one pairing, all seeds.
  registerHooks({
    load(url, context, nextLoad) {
      const loaded = nextLoad(url, context);
      if (!url.endsWith('/src/sim/deaths.ts')) return loaded;
      const source = String(loaded.source).replace(
        'function awardDeath(state: WorldState, victim: number): void {',
        '$& (globalThis as any).__onDeath?.(state, victim);',
      );
      return { ...loaded, source };
    },
  });
  const { createAiPlayer } = await import('../src/ai/index.ts');
  const { MATCH_UNIT_TYPES } = await import('../src/data/match-data.ts');
  const { parseMapFile } = await import('../src/match/map-file.ts');
  const { createMatch } = await import('../src/match/match.ts');
  const { entitySerials } = await import('../src/sim/index.ts');
  const { factions, first, last, map: mapName, superweapons, maxTicks } = workerData;
  const map = parseMapFile(JSON.parse(readFileSync(join(root, 'maps', mapName, 'map.json'), 'utf8')));
  const matches = [];
  for (let seed = first; seed <= last; seed++) {
    const sides = [0, 1].map(() => ({ trained: {}, kills: {}, lost: {}, pairs: {} }));
    let world;
    globalThis.__onDeath = (state, victim) => {
      const vType = MATCH_UNIT_TYPES[state.typeIndex[victim]];
      const vOwner = state.owner[victim];
      add(sides[vOwner].lost, vType.id, 1);
      const k = state.killer[victim];
      if (k < 0 || state.owner[k] === vOwner) return;
      const kType = MATCH_UNIT_TYPES[state.typeIndex[k]].id;
      add(sides[state.owner[k]].kills, kType, vType.build.cost);
      add(sides[state.owner[k]].pairs, `${kType}>${vType.id}`, vType.build.cost);
    };
    const match = createMatch({ seed, map, maxTicks, factions, superweapons }, createAiPlayer);
    world = match.world;
    const seen = new Set();
    while (!match.over) {
      match.step();
      if (world.tick % 15 !== 0) continue;
      const serials = entitySerials(world);
      for (let i = 0; i < world.highWater; i++) {
        if (world.alive[i] !== 1) continue;
        const key = i * 2 ** 32 + serials[i];
        if (seen.has(key)) continue;
        seen.add(key);
        if (world.tick > 15) add(sides[world.owner[i]].trained, MATCH_UNIT_TYPES[world.typeIndex[i]].id, 1);
      }
    }
    const r = match.result();
    matches.push({ seed, winner: r.winner, reason: r.reason, ticks: r.ticks, sides });
  }
  parentPort.postMessage({ factions, matches });
}

function add(table, key, n) {
  table[key] = (table[key] ?? 0) + n;
}

function run(data) {
  return new Promise((resolve, reject) => {
    const w = new Worker(new URL(import.meta.url), { workerData: data });
    w.once('message', resolve);
    w.once('error', reject);
  });
}

function report(results, factionIds, detail, kills, cost) {
  const lengths = [];
  const wins = Object.fromEntries(factionIds.map((f) => [f, 0]));
  const games = Object.fromEntries(factionIds.map((f) => [f, 0]));
  const perFaction = Object.fromEntries(factionIds.map((f) => [f, { trained: {}, kills: {}, lost: {}, pairs: {}, sides: 0 }]));
  const pair = {};
  for (const { factions, matches } of results) {
    for (const m of matches) {
      lengths.push(m.ticks / 1800);
      if (detail) console.log(`${factions[0]} v ${factions[1]} seed ${m.seed}: winner ${m.winner} ${m.reason} ${(m.ticks / 1800).toFixed(1)} min`);
      for (let p = 0; p < 2; p++) {
        const f = perFaction[factions[p]];
        f.sides += 1;
        for (const k of ['trained', 'kills', 'lost', 'pairs']) for (const [id, n] of Object.entries(m.sides[p][k])) add(f[k], id, n);
      }
      if (factions[0] === factions[1]) continue;
      const key = [...factions].sort().join(' v ');
      pair[key] ??= { a: [...factions].sort()[0], aWins: 0, n: 0, draws: 0 };
      pair[key].n += 1;
      if (m.winner === null) pair[key].draws += 1;
      else if (factions[m.winner] === pair[key].a) pair[key].aWins += 1;
      for (const f of factions) games[f] += 1;
      if (m.winner !== null) wins[factions[m.winner]] += 1;
    }
  }
  lengths.sort((a, b) => a - b);
  const mid = lengths.length / 2;
  const median = lengths.length % 2 ? lengths[Math.floor(mid)] : (lengths[mid - 1] + lengths[mid]) / 2;
  const quart = (q) => lengths[Math.floor((lengths.length - 1) * q)].toFixed(1);
  console.log(`\nmatches ${lengths.length}; median ${median.toFixed(1)} min (${lengths[0].toFixed(1)} to ${lengths.at(-1).toFixed(1)}; quartiles ${quart(0.25)} / ${quart(0.75)})`);
  console.log('\npairing (both orders)        first-named side wins   draws   in 35-65?');
  let misses = 0;
  for (const [key, p] of Object.entries(pair)) {
    const pct = (100 * p.aWins) / p.n;
    const ok = pct >= 35 && pct <= 65;
    if (!ok) misses += 1;
    console.log(`${key.padEnd(28)} ${String(p.aWins).padStart(3)} / ${p.n} = ${pct.toFixed(0).padStart(3)}%   ${String(p.draws).padStart(5)}   ${ok ? 'yes' : 'NO'}`);
  }
  console.log(`pairings outside 35-65: ${misses} of ${Object.keys(pair).length}`);
  console.log('\nwins outside mirrors:', factionIds.map((f) => `${f} ${wins[f]}/${games[f]}`).join(', '));
  for (const f of factionIds) {
    const d = perFaction[f];
    if (d.sides === 0) continue;
    const fmt = (t, div) => Object.entries(t).sort((a, b) => b[1] - a[1]).map(([id, n]) => `${id.replace(`${f}_`, '')} ${(n / div).toFixed(div === 1 ? 0 : 1)}`).join(', ');
    const total = (t) => Object.entries(t).reduce((sum, [id, n]) => sum + n * (cost[id] ?? 0), 0) / d.sides;
    const destroyed = Object.values(d.kills).reduce((a, b) => a + b, 0) / d.sides;
    console.log(`\n${f} (${d.sides} sides) per side: trained ${total(d.trained).toFixed(0)} credits, lost ${total(d.lost).toFixed(0)}, destroyed ${destroyed.toFixed(0)}`);
    console.log(`  trained: ${fmt(d.trained, d.sides)}`);
    console.log(`  lost:    ${fmt(d.lost, d.sides)}`);
    console.log(`  kill credits: ${fmt(d.kills, d.sides)}`);
    if (kills) console.log(`  top kills (killer>victim, credits): ${fmt(d.pairs, d.sides).split(', ').slice(0, 15).join(', ')}`);
  }
}
