// Layout of the asset sheet (docs/spike/asset-spec.md, sections 7, 13 and 14.3): where each row of copies stands. Plain
// numbers, no Babylon.js, so that tests can check it.
//
// The camera looks along +Z and down. A block lists its rows from the farthest to the nearest. Each row's label lies on
// the ground in front of its copies and hangs down the screen, towards the next row. So between the centres of two
// rows there is room for the first row's reach, its label, the next row's reach, and the ground that the next row's
// height covers on screen: a model of height h hides h * riseShare tiles of the ground behind it.
//
// A deep sheet gives its far rows too few pixels for a label, and a label is wider than its row, so more than
// SINGLE_BLOCK_ROWS rows stand in two or more blocks of at most MAX_BLOCK_ROWS rows, side by side, with BLOCK_GAP
// between them.

/** Space between two copies of a row, as a multiple of the longest model, and at least this many tiles. */
const SPACING_PER_LENGTH = 1.6;
const MIN_SPACING = 3;
/** Ground between the copies of a row and the top of its label, in tiles. */
export const LABEL_MARGIN = 0.3;
/** Ground that a label covers below its top, in tiles: room for two lines of text (38 pixels) at the far rows of a sheet of 20 models in three blocks, in a view of 1024 x 768 (set by eye and by a check of the label rectangles, section 14.6). */
export const LABEL_DEPTH = 6.5;
/** Up to this many rows stand in one block; more rows are split evenly over two blocks or more. */
export const SINGLE_BLOCK_ROWS = 5;
/** No block has more rows than this: more rows make one block more. */
export const MAX_BLOCK_ROWS = 7;
/** Ground between two blocks, in tiles: the labels of far rows are wider than their rows. */
export const BLOCK_GAP = 7;

/**
 * The size of the model of one row, in tiles: how far any point of it gets from its origin horizontally, and its
 * height. Both are 0 for a model that failed to load.
 */
export type RowSize = { readonly reach: number; readonly height: number };

export type SheetLayout = {
  /** Distance between two copies of a row, along x. */
  readonly spacing: number;
  readonly blocks: number;
  /** Rows of each block but the last; the last block has the others. */
  readonly rowsPerBlock: number;
  /** Centre of each row, relative to the centre of the sheet: x of its block, z of its copies. */
  readonly rows: readonly { readonly x: number; readonly z: number }[];
  /**
   * Size of the sheet in tiles, centred on its centre. The depth holds every copy, the ground that the far rows
   * cover on screen, and the labels of the near rows.
   */
  readonly width: number;
  readonly depth: number;
};

/**
 * @param sizes one entry per row, in the order of the sheet
 * @param longest the longest model of the sheet in tiles; it sets the distance between copies
 * @param columns copies per row
 * @param riseShare ground that a height of one tile covers on screen: the tangent of the camera's angle from the vertical
 */
export function computeLayout(sizes: readonly RowSize[], longest: number, columns: number, riseShare: number): SheetLayout {
  if (sizes.length === 0) throw new Error('asset sheet layout: no rows');
  const spacing = Math.max(MIN_SPACING, longest * SPACING_PER_LENGTH);
  const wanted = sizes.length <= SINGLE_BLOCK_ROWS ? 1 : Math.max(2, Math.ceil(sizes.length / MAX_BLOCK_ROWS));
  const rowsPerBlock = Math.ceil(sizes.length / wanted);
  // Even rows per block can leave the last block empty (5 rows in 4 blocks of 2); then there is one block less.
  const blocks = Math.ceil(sizes.length / rowsPerBlock);
  const blockWidth = columns * spacing;
  /** Ground that a row needs behind its centre: its reach, and what its height covers. */
  const farSide = (size: RowSize): number => size.reach + size.height * riseShare;
  /** Ground that a row needs in front of its centre: its reach and its label. */
  const nearSide = (size: RowSize): number => size.reach + LABEL_MARGIN + LABEL_DEPTH;

  // Each row's distance from the far edge of its block, and the depth of each block.
  const fromFarEdge: number[] = [];
  const blockDepths: number[] = [];
  for (let block = 0; block < blocks; block++) {
    const blockSizes = sizes.slice(block * rowsPerBlock, (block + 1) * rowsPerBlock);
    let offset = 0;
    for (const [i, size] of blockSizes.entries()) {
      offset += (i === 0 ? 0 : nearSide(blockSizes[i - 1])) + farSide(size);
      fromFarEdge.push(offset);
    }
    blockDepths.push(offset + nearSide(blockSizes[blockSizes.length - 1]));
  }

  // The blocks share their far edge: the far rows have the fewest pixels, so they get the same depth in every block.
  const depth = Math.max(...blockDepths);
  const rows = fromFarEdge.map((offset, row) => {
    const block = Math.floor(row / rowsPerBlock);
    return { x: (block - (blocks - 1) / 2) * (blockWidth + BLOCK_GAP), z: depth / 2 - offset };
  });
  return { spacing, blocks, rowsPerBlock, rows, width: blocks * blockWidth + (blocks - 1) * BLOCK_GAP, depth };
}
