/**
 * Parses `--name value` pairs where every value is a non-negative integer.
 * Every flag must appear in `defaults`; anything else is an error.
 */
export function parseIntegerFlags<K extends string>(
  argv: readonly string[],
  defaults: Readonly<Record<K, number>>,
): Record<K, number> {
  const values: Record<K, number> = { ...defaults };
  for (let i = 0; i < argv.length; i += 2) {
    const flag = argv[i];
    if (!flag.startsWith('--')) throw new Error(`Expected a flag like --name, got "${flag}"`);
    const name = flag.slice(2);
    if (!Object.hasOwn(defaults, name)) {
      throw new Error(`Unknown flag ${flag}; known flags: ${Object.keys(defaults).map((k) => `--${k}`).join(', ')}`);
    }
    const raw = argv[i + 1];
    if (raw === undefined) throw new Error(`Flag ${flag} needs a value`);
    if (!/^\d+$/.test(raw)) throw new Error(`Flag ${flag} needs a non-negative integer, got "${raw}"`);
    values[name as K] = Number(raw);
  }
  return values;
}

/**
 * Removes `--name value` from `argv` for a flag whose value is a string that must match
 * `pattern`. Returns the value (or `fallback` when the flag is absent) and the other arguments,
 * ready for parseIntegerFlags.
 */
export function takeStringFlag(
  argv: readonly string[],
  name: string,
  fallback: string,
  pattern: RegExp,
): { value: string; rest: string[] } {
  const flag = `--${name}`;
  const at = argv.indexOf(flag);
  if (at === -1) return { value: fallback, rest: [...argv] };
  if (argv.indexOf(flag, at + 1) !== -1) throw new Error(`Flag ${flag} is given more than once`);
  const value = argv[at + 1];
  if (value === undefined) throw new Error(`Flag ${flag} needs a value`);
  if (!pattern.test(value)) throw new Error(`Flag ${flag} must match ${pattern}, got "${value}"`);
  return { value, rest: [...argv.slice(0, at), ...argv.slice(at + 2)] };
}

export function requirePositive(name: string, value: number): void {
  if (value < 1) throw new Error(`--${name} must be at least 1, got ${value}`);
}
