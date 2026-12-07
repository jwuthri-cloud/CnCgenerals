// Checked access to the values of an untrusted glTF JSON document. Nothing in the document is
// trusted: every reader checks the kind and range of its value and throws an Error that names the
// place in the document (for example "accessors[2].count").

export type JsonObject = { readonly [key: string]: unknown };

export function fail(where: string, problem: string): never {
  throw new Error(`glTF: ${where} ${problem}`);
}

/** A short text for a bad value in an error message. */
function show(value: unknown): string {
  if (value === undefined) return 'nothing';
  let text: string;
  try {
    text = JSON.stringify(value) ?? typeof value;
  } catch {
    text = typeof value;
  }
  return text.length > 40 ? `${text.slice(0, 40)}...` : text;
}

function at(where: string, key: string): string {
  return where === '' ? key : `${where}.${key}`;
}

/** An own property only, so that keys such as "constructor" never reach the prototype. */
function field(obj: JsonObject, key: string): unknown {
  return Object.hasOwn(obj, key) ? obj[key] : undefined;
}

export function has(obj: JsonObject, key: string): boolean {
  return field(obj, key) !== undefined;
}

export function asObject(value: unknown, where: string): JsonObject {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    fail(where, `must be an object, got ${show(value)}`);
  }
  return value as JsonObject;
}

export function optionalObject(obj: JsonObject, key: string, where: string): JsonObject | null {
  const value = field(obj, key);
  return value === undefined ? null : asObject(value, at(where, key));
}

export function requiredObject(obj: JsonObject, key: string, where: string): JsonObject {
  return asObject(field(obj, key), at(where, key));
}

/**
 * Throws unless `value` is an array with a value at every index. JSON.parse never makes holes, but a document built
 * in code can, and the array methods that the readers use skip them.
 */
function checkArray(value: unknown, where: string): readonly unknown[] {
  if (!Array.isArray(value)) fail(where, `must be an array, got ${show(value)}`);
  // findIndex visits holes as undefined and stops at the first one, so a huge sparse array costs nothing.
  const empty = value.findIndex((item) => item === undefined);
  if (empty >= 0) fail(where, `has no value at index ${empty}`);
  return value;
}

export function optionalArray(obj: JsonObject, key: string, where: string): readonly unknown[] {
  const value = field(obj, key);
  return value === undefined ? [] : checkArray(value, at(where, key));
}

/** A top-level list such as "nodes": every entry must be an object. */
export function objectList(obj: JsonObject, key: string, where: string): JsonObject[] {
  const name = at(where, key);
  return optionalArray(obj, key, where).map((item, i) => asObject(item, `${name}[${i}]`));
}

export function optionalString(obj: JsonObject, key: string, where: string, fallback: string): string {
  const value = field(obj, key);
  if (value === undefined) return fallback;
  if (typeof value !== 'string') fail(at(where, key), `must be a string, got ${show(value)}`);
  return value;
}

export function requiredString(obj: JsonObject, key: string, where: string): string {
  const value = field(obj, key);
  if (typeof value !== 'string') fail(at(where, key), `must be a string, got ${show(value)}`);
  return value;
}

export function optionalBoolean(obj: JsonObject, key: string, where: string, fallback: boolean): boolean {
  const value = field(obj, key);
  if (value === undefined) return fallback;
  if (typeof value !== 'boolean') fail(at(where, key), `must be true or false, got ${show(value)}`);
  return value;
}

function checkNumber(value: unknown, where: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) fail(where, `must be a finite number, got ${show(value)}`);
  return value;
}

export function optionalNumber(obj: JsonObject, key: string, where: string, fallback: number): number {
  const value = field(obj, key);
  return value === undefined ? fallback : checkNumber(value, at(where, key));
}

/** A number in [min, max]. */
export function optionalNumberIn(
  obj: JsonObject,
  key: string,
  where: string,
  fallback: number,
  min: number,
  max: number,
): number {
  const value = optionalNumber(obj, key, where, fallback);
  if (value < min || value > max) fail(at(where, key), `must be between ${min} and ${max}, got ${value}`);
  return value;
}

/** A list of exactly `fallback.length` finite numbers, each in [min, max]. */
export function optionalNumbers(
  obj: JsonObject,
  key: string,
  where: string,
  fallback: readonly number[],
  min = -Infinity,
  max = Infinity,
): number[] {
  const value = field(obj, key);
  if (value === undefined) return [...fallback];
  const name = at(where, key);
  if (!Array.isArray(value) || value.length !== fallback.length) {
    fail(name, `must be a list of ${fallback.length} numbers, got ${show(value)}`);
  }
  return checkArray(value, name).map((item, i) => {
    const number = checkNumber(item, `${name}[${i}]`);
    if (number < min || number > max) fail(`${name}[${i}]`, `must be between ${min} and ${max}, got ${number}`);
    return number;
  });
}

function checkUint(value: unknown, where: string): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) {
    fail(where, `must be a non-negative integer, got ${show(value)}`);
  }
  return value;
}

export function requiredUint(obj: JsonObject, key: string, where: string): number {
  return checkUint(field(obj, key), at(where, key));
}

export function optionalUint(obj: JsonObject, key: string, where: string, fallback: number): number {
  const value = field(obj, key);
  return value === undefined ? fallback : checkUint(value, at(where, key));
}

function checkIndex(value: unknown, where: string, count: number, listName: string): number {
  const index = checkUint(value, where);
  if (index >= count) fail(where, `is ${index}, past the end of ${listName} (${count} entries)`);
  return index;
}

/** An index into a list of `count` entries named `listName`. */
export function requiredIndex(obj: JsonObject, key: string, where: string, count: number, listName: string): number {
  return checkIndex(field(obj, key), at(where, key), count, listName);
}

/** An index into a list, or -1 when the key is absent. */
export function optionalIndex(obj: JsonObject, key: string, where: string, count: number, listName: string): number {
  const value = field(obj, key);
  return value === undefined ? -1 : checkIndex(value, at(where, key), count, listName);
}

/** A list of distinct indices into a list of `count` entries. */
export function indexList(
  obj: JsonObject,
  key: string,
  where: string,
  count: number,
  listName: string,
): number[] {
  const name = at(where, key);
  const seen = new Set<number>();
  return optionalArray(obj, key, where).map((item, i) => {
    const index = checkIndex(item, `${name}[${i}]`, count, listName);
    if (seen.has(index)) fail(name, `lists ${index} twice`);
    seen.add(index);
    return index;
  });
}
