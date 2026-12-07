// The game clock of the match worker (play-spec section 7): ticks due from unpaused time and
// speed, the cap of 4 * speed per wake with the backlog dropped, pause, speed changes at the
// next wake, and the time budget of speed 'max'.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { MAX_SPEED_BUDGET_MS, WAKE_INTERVAL_MS, createPacer } from '../src/play/pacer.ts';
import type { Speed } from '../src/play/protocol.ts';

function ticksAt(pacer: ReturnType<typeof createPacer>, nowMs: number): number {
  const plan = pacer.wake(nowMs);
  if (plan.kind !== 'ticks') throw new Error(`expected a tick count, got a ${plan.kind} plan`);
  return plan.ticks;
}

test('speed 1 runs 30 ticks per second of time, counted from the start', () => {
  const pacer = createPacer(1, 1000);
  assert.equal(ticksAt(pacer, 1000), 0);
  assert.equal(ticksAt(pacer, 1033), 0, '33 ms: 0.99 ticks');
  assert.equal(ticksAt(pacer, 1034), 1, '34 ms: 1.02 ticks');
  assert.equal(ticksAt(pacer, 1066), 0, 'tick 2 is due at 66.7 ms');
  assert.equal(ticksAt(pacer, 1067), 1);
  assert.equal(ticksAt(pacer, 1100), 1, '100 ms: 3 ticks in all');
  assert.equal(pacer.nextDelayMs(), WAKE_INTERVAL_MS);
});

test('every numeric speed runs 30 * speed ticks per second over many wakes', () => {
  for (const speed of [1, 2, 4, 8] as const) {
    const pacer = createPacer(speed, 0);
    let total = 0;
    for (let now = WAKE_INTERVAL_MS; now <= 2000; now += WAKE_INTERVAL_MS) total += ticksAt(pacer, now);
    assert.equal(total, 60 * speed, `speed ${speed}`);
  }
});

test('a wake runs at most 4 * speed ticks; a larger backlog is dropped and the clock starts again', () => {
  const pacer = createPacer(2, 0);
  // 1 second late: 60 ticks are due, the wake runs 8.
  assert.equal(ticksAt(pacer, 1000), 8);
  assert.equal(ticksAt(pacer, 1016), 0, 'the clock starts again at 1000 ms: 0.96 ticks');
  assert.equal(ticksAt(pacer, 1017), 1);
  // Exactly the cap is no backlog.
  const exact = createPacer(1, 0);
  assert.equal(ticksAt(exact, 134), 4);
  assert.equal(ticksAt(exact, 167), 1, 'the clock did not restart: 5 ticks are due at 167 ms');
});

test('no ticks while paused; paused time does not count', () => {
  const pacer = createPacer(1, 0);
  assert.equal(ticksAt(pacer, 100), 3);
  pacer.setPaused(true, 100);
  assert.equal(pacer.paused, true);
  assert.equal(ticksAt(pacer, 5000), 0);
  pacer.setPaused(false, 5000);
  assert.equal(ticksAt(pacer, 5000), 0);
  assert.equal(ticksAt(pacer, 5034), 1, '134 ms of unpaused time: 4 ticks in all');
  pacer.setPaused(false, 5040);
  assert.equal(ticksAt(pacer, 5067), 1, 'a repeated resume changes nothing');
});

test('a pause that starts between two wakes keeps the time before it', () => {
  const pacer = createPacer(1, 0);
  assert.equal(ticksAt(pacer, 30), 0);
  pacer.setPaused(true, 40);
  assert.equal(ticksAt(pacer, 44), 0, 'paused: the tick due at 33 ms waits');
  pacer.setPaused(false, 1000);
  assert.equal(ticksAt(pacer, 1000), 1);
});

test('a new speed applies from the next wake, where the clock starts again', () => {
  const pacer = createPacer(1, 0);
  assert.equal(ticksAt(pacer, 30), 0);
  pacer.setSpeed(4);
  assert.equal(pacer.speed, 1, 'not before the next wake');
  assert.equal(ticksAt(pacer, 32), 0, 'the clock starts again at the wake');
  assert.equal(pacer.speed, 4);
  assert.equal(ticksAt(pacer, 41), 1, '9 ms at speed 4: 1.08 ticks');
  pacer.setSpeed(4);
  assert.equal(ticksAt(pacer, 48), 0, 'the same speed again does not restart the clock (1.92 ticks)');
  assert.equal(ticksAt(pacer, 50), 1);
});

test("speed 'max' runs for a time budget and yields with a timer of 0 ms", () => {
  const pacer = createPacer('max', 0);
  assert.deepEqual(pacer.wake(500), { kind: 'budget', untilMs: 500 + MAX_SPEED_BUDGET_MS });
  assert.equal(pacer.nextDelayMs(), 0);
  pacer.setPaused(true, 510);
  assert.deepEqual(pacer.wake(520), { kind: 'ticks', ticks: 0 });
  assert.equal(pacer.nextDelayMs(), WAKE_INTERVAL_MS, 'no busy loop while paused');
  pacer.setPaused(false, 530);
  pacer.setSpeed(1);
  assert.equal(pacer.nextDelayMs(), WAKE_INTERVAL_MS, 'the change waits for the next wake');
  assert.equal(ticksAt(pacer, 540), 0);
  assert.equal(ticksAt(pacer, 574), 1, 'speed 1 counts from the wake at 540 ms');
});

test('invalid speeds and pause values throw', () => {
  assert.throws(() => createPacer(3 as Speed, 0), /speed must be 1, 2, 4, 8 or 'max', got 3/);
  const pacer = createPacer(1, 0);
  assert.throws(() => pacer.setSpeed('fast' as Speed), /speed must be/);
  assert.throws(() => pacer.setPaused('yes' as unknown as boolean, 0), /pause must be a boolean/);
});
