// Reads the pixel size of a PNG or JPEG from its header, before the browser decodes it: a small file can declare a
// huge image, and decoding that would take gigabytes. Image bytes come from model files, which are untrusted.

export type ImageSize = { width: number; height: number };

/** Larger textures are refused; 8192 is also the smallest maximum texture size that WebGL2 devices commonly have. */
export const MAX_IMAGE_SIDE = 8192;

const PNG_SIGNATURE = [137, 80, 78, 71, 13, 10, 26, 10];
const PNG_IHDR_END = 24;

const JPEG_MARKER = 0xff;
const JPEG_START_OF_IMAGE = 0xd8;
const JPEG_START_OF_SCAN = 0xda;
/** Markers that stand alone, without a length: TEM and RST0..RST7. */
const JPEG_TEM = 0x01;
const JPEG_RST0 = 0xd0;
const JPEG_RST7 = 0xd7;

/** Returns the declared size and checks it against MAX_IMAGE_SIDE. Throws on a header it cannot read. */
export function readImageSize(bytes: Uint8Array, mimeType: 'image/png' | 'image/jpeg'): ImageSize {
  const size = mimeType === 'image/png' ? readPngSize(bytes) : readJpegSize(bytes);
  if (size.width < 1 || size.height < 1 || size.width > MAX_IMAGE_SIDE || size.height > MAX_IMAGE_SIDE) {
    throw new Error(`image is ${size.width} x ${size.height} pixels; each side must be 1 to ${MAX_IMAGE_SIDE}`);
  }
  return size;
}

/**
 * Pixels of all the textures of one model together: 64 Mpixel, 256 MB as RGBA before mipmaps. Small files can
 * declare many large images, and each decoded texture takes GPU memory; this keeps one model from exhausting it.
 */
export const MAX_MODEL_TEXTURE_PIXELS = 64 * 1024 * 1024;

export type NamedImage = { name: string; bytes: Uint8Array; mimeType: 'image/png' | 'image/jpeg' };

/**
 * Reads the size of every image that one model decodes and throws when an image is unreadable or too large, or
 * when all of them together pass MAX_MODEL_TEXTURE_PIXELS. Returns the total number of pixels.
 */
export function checkTexturePixels(images: readonly NamedImage[]): number {
  let total = 0;
  for (const image of images) {
    let size: ImageSize;
    try {
      size = readImageSize(image.bytes, image.mimeType);
    } catch (error) {
      throw new Error(`${image.name}: ${error instanceof Error ? error.message : String(error)}`);
    }
    total += size.width * size.height;
  }
  if (total > MAX_MODEL_TEXTURE_PIXELS) {
    throw new Error(`the textures of the model have ${total} pixels together, more than the limit of ${MAX_MODEL_TEXTURE_PIXELS}`);
  }
  return total;
}

function readUint16(bytes: Uint8Array, offset: number): number {
  return (bytes[offset] << 8) | bytes[offset + 1];
}

function readUint32(bytes: Uint8Array, offset: number): number {
  return ((bytes[offset] << 24) | (bytes[offset + 1] << 16) | (bytes[offset + 2] << 8) | bytes[offset + 3]) >>> 0;
}

function readPngSize(bytes: Uint8Array): ImageSize {
  if (bytes.length < PNG_IHDR_END || PNG_SIGNATURE.some((value, i) => bytes[i] !== value)) {
    throw new Error('PNG image: bad signature or truncated header');
  }
  // The first chunk must be IHDR: length (4 bytes), type "IHDR", then width and height.
  if (String.fromCharCode(bytes[12], bytes[13], bytes[14], bytes[15]) !== 'IHDR') throw new Error('PNG image: first chunk is not IHDR');
  return { width: readUint32(bytes, 16), height: readUint32(bytes, 20) };
}

/** SOF0..SOF15 carry the frame size, except DHT (C4), JPG (C8) and DAC (CC), which share the range. */
function isStartOfFrame(marker: number): boolean {
  return marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc;
}

function readJpegSize(bytes: Uint8Array): ImageSize {
  if (bytes.length < 4 || bytes[0] !== JPEG_MARKER || bytes[1] !== JPEG_START_OF_IMAGE) throw new Error('JPEG image: bad signature');
  let offset = 2;
  // Every step moves offset forward by at least 2, so the walk ends.
  while (offset + 4 <= bytes.length) {
    if (bytes[offset] !== JPEG_MARKER) throw new Error(`JPEG image: expected a marker at byte ${offset}`);
    const marker = bytes[offset + 1];
    if (marker === JPEG_MARKER) {
      offset += 1; // fill byte
      continue;
    }
    if (marker === JPEG_TEM || (marker >= JPEG_RST0 && marker <= JPEG_RST7)) {
      offset += 2;
      continue;
    }
    if (marker === JPEG_START_OF_SCAN) break;
    const length = readUint16(bytes, offset + 2);
    if (length < 2) throw new Error(`JPEG image: segment length ${length} at byte ${offset}`);
    if (isStartOfFrame(marker)) {
      // Segment: length (2), precision (1), height (2), width (2).
      if (offset + 9 > bytes.length) break;
      return { width: readUint16(bytes, offset + 7), height: readUint16(bytes, offset + 5) };
    }
    offset += 2 + length;
  }
  throw new Error('JPEG image: no frame header before the image data');
}
