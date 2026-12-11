// Layout of the asset sheet (src/render/asset-sheet/layout.ts): rows in one block, or in two blocks or more of at most
// MAX_BLOCK_ROWS rows, with room between two rows for the label of the first and for the height of the second.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BLOCK_GAP, LABEL_DEPTH, LABEL_MARGIN, MAX_BLOCK_ROWS, SINGLE_BLOCK_ROWS, computeLayout, type RowSize } from '../src/render/asset-sheet/layout.ts';

const COLUMNS = 3;
/** The game's camera looks down at 40 degrees from the vertical. */
const RISE_SHARE = Math.tan((40 * Math.PI) / 180);
const EPSILON = 1e-9;

const small: RowSize = { reach: 0.9, height: 0.8 };
const tall: RowSize = { reach: 1.9, height: 3.2 };

/** `count` rows of the same size. */
function rowsOf(count: number, size: RowSize = small): RowSize[] {
  return Array.from({ length: count }, () => size);
}

test('up to five rows stand in one block on the centre line; up to 14 rows are split evenly over two blocks', () => {
  for (const count of [1, 2, SINGLE_BLOCK_ROWS]) {
    const layout = computeLayout(rowsOf(count), 2, COLUMNS, RISE_SHARE);
    assert.deepEqual([layout.blocks, layout.rowsPerBlock], [1, count], `${count} rows`);
    assert.deepEqual(layout.rows.map((row) => row.x), rowsOf(count).map(() => 0), `${count} rows`);
  }
  for (const [count, perBlock] of [[6, 3], [7, 4], [11, 6], [12, 6], [13, 7], [14, 7]]) {
    const layout = computeLayout(rowsOf(count), 2, COLUMNS, RISE_SHARE);
    assert.deepEqual([layout.blocks, layout.rowsPerBlock, layout.rows.length], [2, perBlock, count], `${count} rows`);
    const blockOf = layout.rows.map((row) => Math.sign(row.x));
    // The first block is on the left and holds the first rows; an odd count leaves the second block one row short.
    assert.deepEqual(blockOf, [...rowsOf(perBlock).map(() => -1), ...rowsOf(count - perBlock).map(() => 1)], `${count} rows`);
  }
});

test('more than 14 rows make a block more, each of at most seven rows; the 20 models of the sheet stand in blocks of 7, 7 and 6', () => {
  assert.equal(MAX_BLOCK_ROWS, 7);
  for (const [count, blocks, perBlock] of [[15, 3, 5], [20, 3, 7], [21, 3, 7], [22, 4, 6], [29, 5, 6]]) {
    const layout = computeLayout(rowsOf(count), 2, COLUMNS, RISE_SHARE);
    assert.deepEqual([layout.blocks, layout.rowsPerBlock, layout.rows.length], [blocks, perBlock, count], `${count} rows`);
    const xs = [...new Set(layout.rows.map((row) => row.x))];
    assert.equal(xs.length, blocks, `${count} rows: one x per block`);
    const pitch = COLUMNS * layout.spacing + BLOCK_GAP;
    xs.forEach((x, block) => assert.ok(Math.abs(x - (block - (blocks - 1) / 2) * pitch) < EPSILON, `${count} rows: block ${block} at its place`));
    for (const [row, { x }] of layout.rows.entries()) assert.equal(x, xs[Math.floor(row / perBlock)], `${count} rows: row ${row} in its block`);
    assert.ok(Math.abs(layout.width - (blocks * COLUMNS * layout.spacing + (blocks - 1) * BLOCK_GAP)) < EPSILON);
  }
  // The 20 rows of the sheet: every block starts at the far edge, and every row and label is inside the sheet.
  const sizes = Array.from({ length: 20 }, (_, i) => (i % 3 === 0 ? tall : small));
  const layout = computeLayout(sizes, 4, COLUMNS, RISE_SHARE);
  for (let block = 0; block < 3; block++) {
    const first = block * 7;
    const top = layout.rows[first].z + sizes[first].reach + sizes[first].height * RISE_SHARE;
    assert.ok(Math.abs(top - layout.depth / 2) < EPSILON, `block ${block} starts at the far edge`);
    const last = Math.min(first + 6, 19);
    for (let row = first; row < last; row++) {
      const labelBottom = layout.rows[row].z - sizes[row].reach - LABEL_MARGIN - LABEL_DEPTH;
      const nextTop = layout.rows[row + 1].z + sizes[row + 1].reach + sizes[row + 1].height * RISE_SHARE;
      assert.ok(Math.abs(labelBottom - nextTop) < EPSILON, `rows ${row} and ${row + 1}`);
    }
    assert.ok(layout.rows[last].z - sizes[last].reach - LABEL_MARGIN - LABEL_DEPTH >= -layout.depth / 2 - EPSILON, `block ${block} ends inside`);
  }
});

test('the copies are spaced by the longest model, at least three tiles, and the two blocks are a block and a gap apart', () => {
  assert.equal(computeLayout(rowsOf(2), 1, COLUMNS, RISE_SHARE).spacing, 3);
  const layout = computeLayout(rowsOf(8), 3.4, COLUMNS, RISE_SHARE);
  assert.ok(Math.abs(layout.spacing - 3.4 * 1.6) < EPSILON);
  const blockWidth = COLUMNS * layout.spacing;
  assert.ok(Math.abs(layout.rows[4].x - layout.rows[0].x - (blockWidth + BLOCK_GAP)) < EPSILON);
  assert.ok(Math.abs(layout.rows[0].x + layout.rows[4].x) < EPSILON, 'the blocks are centred on the sheet');
  assert.ok(Math.abs(layout.width - (2 * blockWidth + BLOCK_GAP)) < EPSILON);
});

test('between two rows there is room for the label of the first and for the reach and the height of the second', () => {
  const sizes: RowSize[] = [small, tall, small, tall, { reach: 0, height: 0 }, small, tall];
  const layout = computeLayout(sizes, 3.4, COLUMNS, RISE_SHARE);
  assert.equal(layout.rowsPerBlock, 4);
  for (const [first, block] of [[0, sizes.slice(0, 4)], [4, sizes.slice(4)]] as const) {
    for (let i = 0; i + 1 < block.length; i++) {
      const far = layout.rows[first + i];
      const near = layout.rows[first + i + 1];
      assert.equal(far.x, near.x, 'rows of one block share their x');
      // The bottom of the far row's label, and the far end of what the near row covers on screen.
      const labelBottom = far.z - block[i].reach - LABEL_MARGIN - LABEL_DEPTH;
      const nearTop = near.z + block[i + 1].reach + block[i + 1].height * RISE_SHARE;
      assert.ok(Math.abs(labelBottom - nearTop) < EPSILON, `rows ${first + i} and ${first + i + 1}: ${labelBottom} against ${nearTop}`);
    }
  }
});

test('a tall model in the next row moves the rows apart by what its height covers on screen', () => {
  const flat = computeLayout([small, { reach: tall.reach, height: 0 }], 3.4, COLUMNS, RISE_SHARE);
  const high = computeLayout([small, tall], 3.4, COLUMNS, RISE_SHARE);
  const step = (layout: ReturnType<typeof computeLayout>): number => layout.rows[0].z - layout.rows[1].z;
  assert.ok(Math.abs(step(high) - step(flat) - tall.height * RISE_SHARE) < EPSILON);
  // With a camera that looks straight down, a height covers no ground.
  const fromAbove = computeLayout([small, tall], 3.4, COLUMNS, 0);
  assert.ok(Math.abs(step(fromAbove) - step(flat)) < EPSILON);
});

test('the sheet is as deep as its deeper block; both blocks start at the far edge; every row and its label are inside', () => {
  const sizes: RowSize[] = [tall, tall, tall, small, small, small];
  const layout = computeLayout(sizes, 3.4, COLUMNS, RISE_SHARE);
  const farEdge = layout.depth / 2;
  for (const [first, block] of [[0, sizes.slice(0, 3)], [3, sizes.slice(3)]] as const) {
    const top = layout.rows[first].z + block[0].reach + block[0].height * RISE_SHARE;
    assert.ok(Math.abs(top - farEdge) < EPSILON, `block of row ${first} starts at the far edge`);
    const last = first + block.length - 1;
    const bottom = layout.rows[last].z - block[block.length - 1].reach - LABEL_MARGIN - LABEL_DEPTH;
    assert.ok(bottom >= -farEdge - EPSILON, `block of row ${first} ends inside the sheet`);
  }
  // The block of tall models is the deeper one: its last label ends on the near edge.
  const tallBottom = layout.rows[2].z - tall.reach - LABEL_MARGIN - LABEL_DEPTH;
  assert.ok(Math.abs(tallBottom + farEdge) < EPSILON);
  // No two rows share a place.
  const places = new Set(layout.rows.map((row) => `${row.x.toFixed(6)} ${row.z.toFixed(6)}`));
  assert.equal(places.size, sizes.length);
});

test('a sheet without rows is an error', () => {
  assert.throws(() => computeLayout([], 1, COLUMNS, RISE_SHARE), { message: 'asset sheet layout: no rows' });
});
