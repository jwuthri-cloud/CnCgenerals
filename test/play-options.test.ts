import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readPlayOptions } from '../src/web/play-options.ts';

test('an empty query gives the defaults of play-spec section 13', () => {
  assert.deepEqual(readPlayOptions(''), {
    seed: 1,
    watch: false,
    speed: 1,
    fog: true,
    map: 'spike-crossing',
    resources: 100,
    shadows: true,
    bloom: true,
    maxDpr: 2,
    models: true,
  });
});

test('every parameter is read', () => {
  assert.deepEqual(readPlayOptions('?seed=4294967295&speed=4&fog=0&map=other-map-2&resources=25&shadows=0&bloom=0&maxDpr=0.25&models=0'), {
    seed: 4294967295,
    watch: false,
    speed: 4,
    fog: false,
    map: 'other-map-2',
    resources: 25,
    shadows: false,
    bloom: false,
    maxDpr: 0.25,
    models: false,
  });
});

test('resources: a whole percent from 10 to 400', () => {
  assert.equal(readPlayOptions('resources=10').resources, 10);
  assert.equal(readPlayOptions('resources=400').resources, 400);
  for (const bad of ['9', '401', '50.5', '-5', 'x', '']) assert.throws(() => readPlayOptions(`resources=${bad}`), /resources/);
});

test('models: 1 by default, 0 draws built-in shapes only', () => {
  assert.equal(readPlayOptions('').models, true);
  assert.equal(readPlayOptions('models=1').models, true);
  assert.equal(readPlayOptions('models=0').models, false);
  assert.equal(readPlayOptions('watch=1&speed=max&models=0').models, false);
});

test('watch mode allows speeds 8 and max and has no fog', () => {
  const max = readPlayOptions('watch=1&speed=max&seed=0');
  assert.equal(max.watch, true);
  assert.equal(max.speed, 'max');
  assert.equal(max.fog, false);
  assert.equal(max.seed, 0);
  assert.equal(readPlayOptions('watch=1&speed=8').speed, 8);
  assert.equal(readPlayOptions('watch=0&speed=2').speed, 2);
});

test('speeds 8 and max need watch=1', () => {
  assert.throws(() => readPlayOptions('speed=8'), /"speed=8" needs watch=1/);
  assert.throws(() => readPlayOptions('speed=max&watch=0'), /"speed=max" needs watch=1/);
});

test('fog is not allowed with watch=1, whatever its value', () => {
  assert.throws(() => readPlayOptions('watch=1&fog=0'), /"fog" is not allowed with watch=1/);
  assert.throws(() => readPlayOptions('fog=1&watch=1'), /"fog" is not allowed with watch=1/);
});

test('unknown and repeated parameters throw', () => {
  assert.throws(() => readPlayOptions('seeds=2'), /unknown query parameter "seeds"/);
  assert.throws(() => readPlayOptions('bench=1'), /unknown query parameter "bench"/);
  assert.throws(() => readPlayOptions('seed=1&seed=2'), /"seed" is given more than once/);
  assert.throws(() => readPlayOptions('models=1&models=0'), /"models" is given more than once/);
});

test('malformed values throw', () => {
  const cases: [string, RegExp][] = [
    ['seed=-1', /"seed" must be a non-negative integer/],
    ['seed=1.5', /"seed" must be a non-negative integer/],
    ['seed=', /"seed" must be a non-negative integer/],
    ['seed=4294967296', /"seed" must be between 0 and 4294967295/],
    ['seed=1e3', /"seed" must be a non-negative integer/],
    ['watch=2', /"watch" must be 1 or 0/],
    ['watch=true', /"watch" must be 1 or 0/],
    ['speed=3', /"speed" must be one of 1, 2, 4, 8, max/],
    ['speed=MAX', /"speed" must be one of/],
    ['speed=toString', /"speed" must be one of/],
    ['fog=yes', /"fog" must be 1 or 0/],
    ['map=Spike', /"map" must be a map name/],
    ['map=../secret', /"map" must be a map name/],
    ['map=', /"map" must be a map name/],
    ['shadows=on', /"shadows" must be 1 or 0/],
    ['bloom=', /"bloom" must be 1 or 0/],
    ['maxDpr=0.2', /"maxDpr" must be between 0.25 and 8/],
    ['maxDpr=8.5', /"maxDpr" must be between 0.25 and 8/],
    ['maxDpr=-1', /"maxDpr" must be a non-negative number/],
    ['maxDpr=.5', /"maxDpr" must be a non-negative number/],
    ['models=2', /"models" must be 1 or 0/],
    ['models=', /"models" must be 1 or 0/],
    ['models=true', /"models" must be 1 or 0/],
  ];
  for (const [query, message] of cases) {
    assert.throws(() => readPlayOptions(query), message, query);
  }
});
