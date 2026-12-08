// The text format of the oracle files that the C# tests read: the play layer (tools/port/write-play-oracles.mjs,
// dotnet/oracle/play/) and the parts of Rts.Run (tools/port/write-run-oracles.mjs, dotnet/oracle/run/). The C# twin
// of every helper is in dotnet/Rts.Port.Tests/PlayTest.cs (class Lines, class SectionOut). Change both sides together.
//
// Text rules, the same on both sides:
// - A file is a list of sections. A section starts with a line "## <name>"; the C# test makes one check per section.
// - A case line is "<input> => <output>". The C# test reads the input part, runs its own code on it and writes the
//   line again with its own output. A line without " => " defines an input; the C# test copies it.
// - An integer is written in decimal. A real number x in an output is written as the integer Math.floor(x * 1e6 + 0.5)
//   (micro-units), so that the text does not depend on how a language prints a double; NaN and the infinities as
//   NaN, Infinity, -Infinity. A real number in an input part is written by String(x): the shortest text that reads
//   back as the same double.
// - A list is comma-separated; an empty list is "-". A boolean is true or false.
// - A case that throws gives the output "throws" (the error texts may differ between the languages).

/** A real number as micro-units. C#: Lines.R. */
export function R(x) {
  if (Number.isNaN(x)) return 'NaN';
  if (x === Infinity) return 'Infinity';
  if (x === -Infinity) return '-Infinity';
  return String(Math.floor(x * 1e6 + 0.5));
}

/** A comma-separated list; "-" when empty. C#: Lines.Join, Lines.NumberList, Lines.RealList (format R). */
export function list(values, format = String) {
  const items = Array.from(values, (value) => format(value));
  return items.length === 0 ? '-' : items.join(',');
}

/** C#: Lines.B. */
export function bool(value) {
  return value ? 'true' : 'false';
}

/** Runs a case; "throws" when it throws an Error. C#: SectionOut.Case. */
export function attempt(compute) {
  try {
    return compute();
  } catch (error) {
    if (!(error instanceof Error)) throw error;
    return 'throws';
  }
}

/** Run-length text of a byte array: value x count, comma-separated. C#: Lines.Runs. */
export function runs(values) {
  const parts = [];
  let k = 0;
  while (k < values.length) {
    let end = k;
    while (end < values.length && values[end] === values[k]) end++;
    parts.push(`${values[k]}x${end - k}`);
    k = end;
  }
  return parts.length === 0 ? '-' : parts.join(',');
}

/** The digits of a byte array, one per value, without separator; "-" when empty. C#: Lines.Bits. */
export function bits(values) {
  return values.length === 0 ? '-' : Array.from(values, (value) => String(value)).join('');
}

/** The text of one oracle file: sections of lines. C#: OracleText (read), ProducedText and SectionOut (write). */
export class Text {
  constructor() {
    this.sections = [];
    this.current = null;
  }

  /** Starts the section "## <name>". */
  section(name) {
    this.current = [`## ${name}`];
    this.sections.push(this.current);
  }

  line(text) {
    if (this.current === null) throw new Error(`oracle text: the line "${text}" comes before the first section`);
    this.current.push(text);
  }

  /** "<input> => <output>", the output computed by `compute` or "throws". */
  run(input, compute) {
    this.line(`${input} => ${attempt(compute)}`);
  }

  toString() {
    return this.sections.map((lines) => lines.join('\n')).join('\n') + '\n';
  }
}

/** Sample inputs come from a fixed counter-based generator (the one of write-oracles.mjs), so the files are the same on every run. */
export function sampler(seed = 0x1234abcd) {
  let state = seed;
  const next = () => {
    state = (state + 0x9e3779b9) >>> 0;
    let z = state;
    z = Math.imul(z ^ (z >>> 16), 0x85ebca6b);
    z = Math.imul(z ^ (z >>> 13), 0xc2b2ae35);
    return (z ^ (z >>> 16)) >>> 0;
  };
  return {
    uint32: next,
    below: (bound) => next() % bound,
    /** A real in [low, high) with `steps` steps: low + k * (high - low) / steps. */
    real: (low, high, steps = 1000) => low + ((next() % steps) * (high - low)) / steps,
    pick: (items) => items[next() % items.length],
  };
}
