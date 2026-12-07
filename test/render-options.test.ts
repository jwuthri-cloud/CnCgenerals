// Query options of the render benchmark page (docs/spike/render-spec.md, section 4): defaults, the "models" switch
// of docs/spike/asset-spec.md section 10.7, and strict parsing.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readOptions } from '../src/render/options.ts';

test('an empty query gives the gate scene: 500 units, built-in shapes', () => {
  assert.deepEqual(readOptions(''), {
    units: 500,
    infantryShare: 0.4,
    shadows: true,
    bloom: true,
    particles: 20,
    fog: true,
    healthBars: true,
    maxDpr: 2,
    bench: false,
    seconds: 30,
    seed: 1,
    models: false,
  });
});

test('models=1 switches the vehicle models on; models=0 is the default', () => {
  assert.equal(readOptions('?models=1').models, true);
  assert.equal(readOptions('?models=0').models, false);
  assert.equal(readOptions('?bench=1&units=300&models=1').units, 300);
});

test('a bad, repeated or unknown parameter throws', () => {
  assert.throws(() => readOptions('?models=2'), /query parameter "models" must be 1 or 0, got "2"/);
  assert.throws(() => readOptions('?models=true'), /query parameter "models" must be 1 or 0, got "true"/);
  assert.throws(() => readOptions('?models=1&models=0'), /query parameter "models" is given more than once/);
  assert.throws(() => readOptions('?model=1'), /unknown query parameter "model"/);
  assert.throws(() => readOptions('?units=0'), /query parameter "units" must be between 1 and 20000, got 0/);
});
