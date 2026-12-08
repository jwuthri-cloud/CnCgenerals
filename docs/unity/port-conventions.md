# C# port: conventions

Date: 2026-12-07. This file is the contract for everyone who ports the game logic from TypeScript to C#. Read it in full before you write a line of C#.

The goal of the port: the C# code gives the same bytes as the TypeScript code. The proof is a differential test (section 9). A port that reads well but differs in one hash is wrong.

## 1. What is ported, and where it goes

| TypeScript | C# folder | Namespace |
|---|---|---|
| `src/sim/` | `unity/Assets/Rts/Core/Sim/` | `Rts.Sim` |
| `src/ai/` | `unity/Assets/Rts/Core/Ai/` | `Rts.Ai` |
| `src/data/` | `unity/Assets/Rts/Core/Data/` | `Rts.Data` |
| `src/match/` | `unity/Assets/Rts/Core/Match/` | `Rts.Matches` |
| `src/scenario/` | `unity/Assets/Rts/Core/Scenario/` | `Rts.Scenarios` |
| `src/play/` (later) | `unity/Assets/Rts/Core/Play/` | `Rts.Play` |

- All of it is one assembly, `Rts.Core` (`unity/Assets/Rts/Core/Rts.Core.asmdef`, with `noEngineReferences`). It may not use `UnityEngine`, `UnityEditor`, files, clocks, threads or random sources of the platform.
- The namespaces `Rts.Matches` and `Rts.Scenarios` are plural on purpose: a namespace with the name of a type (`Match`, `Scenario`) breaks name lookup in C#.
- The TypeScript code stays the reference. Do not change a file under `src/`.

## 2. One C# file per TypeScript file

- `src/sim/flow-field.ts` gives `Sim/FlowFieldModule.cs`. The name is the file name in PascalCase (a `-` starts a new word) plus `Module`. Examples: `flowfield.ts` gives `FlowfieldModule.cs`, `hash-sequence.ts` gives `HashSequenceModule.cs`, `match-data.ts` gives `MatchDataModule.cs`, `index.ts` gives `IndexModule.cs`.
- The file holds `public static class <Name>Module` with every function and every constant of the TypeScript file, in the same order.
- The types that the TypeScript file declares become C# classes in the same C# file, after the static class.
- A file that only re-exports names (`src/sim/index.ts`) gives no C# file. A caller uses the module that defines the name.
- Keep the comments of the TypeScript code that explain a rule or a limit. Add a comment where the C# differs from the TypeScript for a reason of this file (for example `// JS: Math.imul`).

## 3. Names

| TypeScript | C# |
|---|---|
| Exported function `acquireField` | `public static ... AcquireField(...)` (first letter upper case, nothing else changes) |
| Function that is not exported | `private static`, or `internal static` when another file of the port needs it; same name rule |
| Constant `FP_ONE` | `public const int FP_ONE` (same name) in the module's static class |
| Parameter, local variable | The same name |
| Field of a type (`state.goalX`, `config.unitTypes`) | A public field with the same name (`goalX`, `unitTypes`). Not a property |
| Type `FlowCache` | `public sealed class FlowCache` |

- Use `using static` to mirror the imports. `import { tileOf, setOrder } from './world.ts'` becomes `using static Rts.Sim.WorldModule;`, and the code calls `TileOf(...)` and `SetOrder(...)`.
- Every C# file starts with `using System;`, `using System.Collections.Generic;` and `using static Rts.Sim.Js;` (the helpers of section 6).
- When a C# keyword or a clash forbids a name (`params`, `object`, `event`, `base`, `in`, `out`, `ref`, `lock`, `checked`, `fixed`, `string`), add an underscore at the end (`params_`) and say so in a comment.

## 4. Types

### 4.1 The world

- TypeScript has a public type `World` and a private type `WorldState` for the same object. C# has one class: `public sealed class WorldState` in `Sim/WorldModule.cs`. A TypeScript parameter of type `World` is a `WorldState` in C#.
- `toState(world)` stays as `ToState(world)`: it returns its argument, and throws on `null`.
- The brand symbol (`WORLD_BRAND`) and `Object.freeze` have no C# twin. Where the TypeScript copies an object to protect it (`copyConfig`, `copyMap`), the C# makes the same copy.

### 4.2 Arrays

| TypeScript | C# | Write of a value `v` |
|---|---|---|
| `Int32Array` | `int[]` | `a[i] = v` when `v` is an `int`; `a[i] = unchecked((int)v)` when `v` is a `long` that may wrap (say why in a comment) |
| `Uint16Array` | `ushort[]` | `a[i] = (ushort)v`. If the TypeScript relies on the wrap at 65,536, write `unchecked((ushort)v)` and say so |
| `Uint8Array` | `byte[]` | `a[i] = (byte)v`; same rule for a wrap at 256 |
| `number[]`, `readonly number[]` | `int[]`; `List<int>` when the TypeScript changes the length | |
| `readonly (readonly number[])[]` | `int[][]` | |
| `T[]` that grows or shrinks (`pending`) | `List<T>` | |

- `new Int32Array(n).fill(v)` becomes `Js.Filled(n, v)`.
- `a.includes(v)`, `a.indexOf(v)`, `a.slice()`, `a.map(...)`, `a.filter(...)`, `a.flat()`: write a loop, or use a helper of `Js` if one exists. No LINQ in the port.

### 4.3 Numbers

Every `number` of the game logic is an integer. Choose its C# type by its range:

| Range of the value | C# type |
|---|---|
| A position, a distance, a tile, an index, a count, a tick, hit points, credits, an angle: anything that the code keeps below 2^31 | `int` |
| A squared distance, a product of two positions or distances, an input of `isqrt`, any value that can pass 2^31 | `long` |
| A hash, a random state, any value that the TypeScript makes unsigned with `>>> 0` | `uint` |

- When you are not sure that a value stays below 2^31, use `long` for the computation and convert at the place where the TypeScript stores it in an `Int32Array`.
- The differential test builds the C# with overflow checks. A plain `int` product that overflows throws there. That is wanted: it shows a place where JavaScript kept an exact value and `int` would wrap. Fix it with `long`, not with `unchecked`.
- Use `unchecked(...)` only where the TypeScript wraps on purpose: `Math.imul`, the hash, the random generators, `>>> 0`, `| 0`, a write into a typed array that relies on the wrap.
- No `float`, no `double`, no `decimal`, no `System.Math`, no `System.Random`, no `DateTime`, no `Guid`, no `GetHashCode` for logic. A test scans the source files and fails on them.

### 4.4 Objects, unions, strings

- A TypeScript object type becomes a `public sealed class` with public fields. `{ typeIndex, owner, x, y }` becomes `new ScenarioSpawn { typeIndex = typeIndex, owner = owner, x = x, y = y }`.
- An optional number (`maxEntities?: number`) becomes `int?`. `config.maxEntities ?? DEFAULT` stays as it is. An optional object (`structure?: StructureDef`) is a field that can be `null`; `def.structure !== undefined` becomes `def.structure != null`.
- A union of string literals (`'move' | 'attackMove' | 'stop'`, the refusal reasons, `Doctrine`) stays a `string` with the same texts. `null` stays `null`.
- The three command types are one class in C#, declared in `Sim/TypesModule.cs`:

```csharp
/// TS: AnyCommand = Command | BuildCommand | TrainCommand. `type` says which fields are used.
public sealed class Command
{
    public int tick;
    public int player;
    public int seq;
    public string type;   // "move", "attackMove", "stop", "build", "train"
    public int[] units;   // move, attackMove, stop; null for build and train
    public int x;         // move, attackMove; 0 for stop
    public int y;
    public int typeIndex; // build, train
    public int tileX;     // build
    public int tileY;
    public int structure; // train
}
```

- A value of unknown shape (`unknown`, parsed JSON, the raw data literals) is a `Rts.Sim.JsonValue` (section 6). The raw data literals of `src/data/` are not typed by hand: a tool writes them as JSON text into a generated C# file, and the ported validators read that text.
- A function type becomes a delegate (`Func<...>`, `Action<...>`) or an interface with one method; an object with methods (`AiPlayer`, `Match`) becomes a class or an interface with the same method names in PascalCase.
- `throw new Error(text)` becomes `throw new SimException(text)` (`Rts.Sim.SimException`). The text needs not be the same. A `never` function (`fail`) returns the exception, so that the caller writes `throw Fail(...)`.

## 5. JavaScript semantics that C# does not share

Each row can change a hash without an error. Check your code against every row.

| JavaScript | C# |
|---|---|
| `Math.imul(a, b)` | `Js.Imul(a, b)` for `int`; `unchecked(a * b)` for `uint` |
| `x >>> 0` | `(uint)x` for an `int` `x` inside `unchecked`, or `Js.ToUint32(x)` for a `long` |
| `x >>> n` | `(uint)x >> n`. C# 9 has no `>>>` |
| `x | 0`, `~~x` on a value that can pass 2^31 | `Js.ToInt32(x)` |
| `a >> n`, `a << n`, `a & b`, `a | b`, `a ^ b` | The same operators on `int`. JavaScript first cuts both sides to 32 bits: if a side is a `long` in your C#, write `Js.ToInt32(side)` first |
| `Math.trunc(a / b)` | `a / b` on `int` or `long` (C# cuts toward zero) |
| `Math.floor(a / b)` | `a / b` when both sides are never negative (say so in a comment); else `Js.FloorDiv(a, b)` |
| `a % b` | `a % b` (the sign of the left side, in both languages) |
| `Math.abs`, `Math.min`, `Math.max` | `Js.Abs`, `Js.Min`, `Js.Max` (they exist for `int` and for `long`) |
| `Math.clz32(x)` | `Js.Clz32(x)` |
| `Number.isInteger(x)`, `Number.isSafeInteger(x)` on a typed value | Always true for an `int` or a `long`: keep only the range check |
| `array.sort(compare)`, `array.toSorted(compare)` | `Js.StableSort(list, compare)`. JavaScript's sort is stable; `Array.Sort` and `List<T>.Sort` are not |
| A comparator that returns `a - b` | Return `Js.Compare(a, b)`: a difference of two `long` values does not fit an `int` |
| `for (const x of list)`, `list.forEach` | `foreach`, or a `for` loop over the index. Never change a list while a `foreach` runs over it |
| `Map`, `Set` | `Dictionary`, `HashSet` for lookups only. Never iterate over one: its order is not the order of JavaScript |
| `Object.keys(o)`, `Object.entries(o)` on a JSON value | `JsonValue.keys`: the keys in the order of the text |
| `array.length = n`, `array.pop()`, `array.push(x)`, `array.splice(i, 0, x)` | `List<T>` with `RemoveRange`, `RemoveAt(Count - 1)`, `Add`, `Insert` |
| `a === b` on numbers | `a == b` |
| `a ?? b`, `a?.b` | The same in C# |
| A string made for an error text | Any text |
| `atob(text)` | `Js.Atob(text)`: the bytes |

## 6. Helpers that exist (do not write your own)

`unity/Assets/Rts/Core/Sim/Js.cs` (`Rts.Sim.Js`, a static class) and `unity/Assets/Rts/Core/Sim/JsonValue.cs`. Read both files before you port. If you need a helper that is missing, write it in your own module as a private function and name it in your report; do not edit these two files.

| Helper | Meaning |
|---|---|
| `Js.Imul(int a, int b)` | `Math.imul` |
| `Js.ToInt32(long x)`, `Js.ToUint32(long x)` | The 32-bit wrap of JavaScript |
| `Js.Clz32(int x)`, `Js.Clz32(uint x)` | `Math.clz32` |
| `Js.FloorDiv(long a, long b)`, `Js.FloorDiv(int a, int b)` | `Math.floor(a / b)` for any signs |
| `Js.Abs`, `Js.Min`, `Js.Max` (for `int` and `long`) | |
| `Js.Compare(long a, long b)` | -1, 0 or 1 |
| `Js.StableSort<T>(List<T> list, Comparison<T> compare)`, `Js.StableSort<T>(T[] array, Comparison<T> compare)` | A stable sort in place |
| `Js.Sorted<T>(IList<T> list, Comparison<T> compare)` | `toSorted`: a sorted copy as a `List<T>` |
| `Js.Filled(int length, int value)`, `Js.FilledBytes`, `Js.FilledUshorts` | `new Int32Array(n).fill(v)` and its twins |
| `Js.Copy(int[] a)`, `Js.Copy(byte[] a)`, `Js.Copy(ushort[] a)` | `slice()`, `Uint8Array.from(a)` |
| `Js.IndexOf(int[] a, int v)`, `Js.IndexOf(string[] a, string v)`, `Js.Includes(...)` | |
| `Js.Atob(string text)` | Base64 text to `byte[]` |
| `JsonValue.Parse(string text)` | A JSON text as a tree. Integers only: a number with a fraction or an exponent is kept as text and `isInteger` is false |
| `JsonValue` fields | `kind` (`JsonKind.Null`, `Bool`, `Number`, `String`, `Array`, `Object`), `boolValue`, `isInteger`, `intValue` (`long`), `stringValue`, `items` (`List<JsonValue>`), `keys` (`List<string>`, in the order of the text), `Get(key)` (the member, or `null` when it is missing), `Has(key)` |
| `SimException` | The exception of the port |

## 7. What a ported file must keep

1. The order of every loop and of every side effect. The simulation is deterministic because the order is fixed.
2. Every check that throws. The checks are part of the behaviour.
3. Every branch, also the ones that look unreachable.
4. The order in which random numbers are drawn.
5. The same split into functions. Do not merge or inline functions, and do not "improve" the algorithm. Speed comes later, with the test as the guard.

## 8. Report of a port agent

For each file: the C# file path; every exported function with its C# signature; every place where you used `long`, `uint`, `unchecked` or a helper of section 5, with the TypeScript line; every doubt (a value whose range you could not prove, a construct with no rule in this file). Doubts are welcome. A hidden doubt costs a hash.

## 9. How the port is tested

Nobody compiles C# on a developer machine. The branch `unity` is pushed, and a CI run (`.github/workflows/csharp-port.yml`) builds `dotnet/Rts.Core` (the files of `unity/Assets/Rts/Core/`, as .NET Standard 2.1 with C# 9 and overflow checks) and runs `dotnet/Rts.Port.Tests`, a console program with no packages:

| Test | Passes when |
|---|---|
| `purity` | No source file of `Rts.Core` has a banned word of section 4.3 |
| `unit` | The helpers and the small pure functions give the values of `dotnet/oracle/unit/` (written by Node) |
| `scenario` | The output for 20 seeds (335 hashes each) has the same bytes as `dotnet/oracle/engine-hashes.jsonl` |
| `match` | The output for 20 matches has the same bytes as `dotnet/oracle/engine-match-hashes.jsonl` |

On the first hash that differs, the test writes the state of the C# world around that tick to `dotnet/out/` (an artifact of the run). `node tools/port/dump-state.mjs` writes the state of the TypeScript world at the same tick in the same text format. The first line that differs names the tick, the entity and the field.

## 10. Decisions for names that cross modules

These decisions settle the places where two groups of files meet. They win over a design note that says otherwise.

1. **The computer player types exist once,** in `Match/MatchModule.cs` (`Rts.Matches`). The TypeScript declares the same shape in `src/match/match.ts` and in `src/ai/index.ts`; C# needs one type.

```csharp
public sealed class AiPlayer
{
    public int player;
    public Action<WorldState> Think; // TS: think(world)
}

public sealed class AiOptions
{
    public int player;
    public uint seed;
}

public delegate AiPlayer AiFactory(AiOptions options);
```

   The files of `Rts.Ai` use these types (`using Rts.Matches;`) and declare no `AiPlayer` and no `AiOptions`. `Rts.Ai.IndexModule.CreateAiPlayer(AiOptions options)` returns `new AiPlayer { player = ..., Think = world => ... }`, so that it can be passed where an `AiFactory` is wanted. `CreateAiBrain` takes the same `AiOptions`.
2. **Seeds.** `SimConfig.seed`, `ScenarioOptions.seed` and `MatchOptions.seed` are `long`, so that the range check of the TypeScript ([0, 2^32 - 1]) keeps its meaning. A seed that has passed its check may be a `uint` (`AiSeed`, `AiOptions.seed`, `SetupMatchWorld`). A `uint` converts to a `long` parameter without a cast; the other way needs `(uint)` after the check. Random states and hashes are `uint` (`WorldState.random`, `AiRandom.state`, `HashWorld`, `MatchResult.finalHash`).
3. **`Command.seq` is an `int`.** The TypeScript accepts values up to 2^32 - 1; every producer in the project counts up from 0. The check in `commands.ts` becomes [0, INT32_MAX].
4. **Shared signatures of `src/sim/`:** `int RequireInt(int value, long min, long max, string label)` and `long RequireInt(long value, long min, long max, string label)`; `int Isqrt(long n)`; `int IsqrtSmall(int n)`; `long DivTrunc(long a, long b)`; `long DistSq(int ax, int ay, int bx, int by)`; `int AngleOf(long dx, long dy)`; `uint SeedRandom(long seed)`; `uint NextRandom(ref uint random)`; `uint HashWorld(WorldState world)`; `List<uint> CollectHashes(WorldState world, int ticks)`.
5. **Config arrays:** `SimConfig.unitTypes` is `UnitTypeDef[]`, `armorTable` is `int[][]`, `playerTeams` is `int[]`, `resources` is `ResourceNode[]` (`null` when absent); `maxEntities`, `startCredits` and `maxUnitsPerPlayer` are `int?`.
6. **The type `Random` of `src/scenario/random.ts` is `ScenarioRandom`** in C#, with the methods `NextUint32()` and `NextInt(int bound)`. The name `Random` would clash with `System.Random`.
7. **Raw data.** `Rts.Data.RawDataGenerated.RAW_UNIT_DATA_JSON` and `RAW_MATCH_DATA_JSON` are generated constants (`tools/port/write-raw-data.mjs`); do not edit that file. `Rts.Data.IndexModule.RAW_UNIT_DATA` is `JsonValue.Parse(RawDataGenerated.RAW_UNIT_DATA_JSON)`, and `Rts.Data.MatchDataModule.RAW_MATCH_DATA` is the parse of the other text. The helper `combatUnit` of `match-data.ts` is not ported: its result is inside the generated text.
8. **`MatchData` is its own sealed class** with the fields of `UnitData` and `start`. It does not inherit.
9. **JSON values.** A JSON `null` is a `JsonValue` of kind `Null`. A missing key gives the C# `null` from `Get`. So `value === undefined` becomes `value == null`; `value === null` becomes `value != null && value.kind == JsonKind.Null`; "is a record" (`typeof value === 'object' && value !== null && !Array.isArray(value)`) becomes `value != null && value.kind == JsonKind.Object`; `Number.isInteger(value)` on a JSON value becomes `value.kind == JsonKind.Number && value.isInteger`.
10. **No regular expressions.** Check the characters of a name by hand.
11. **Visibility.** A constant or a function that the TypeScript does not export is `private`; it is `internal` only when another file of the port needs it. A type that is not exported is `internal`, unless a public field or signature uses it (then `public`).
12. **`using static`** only for a module that has a static class. `TypesModule.cs` has none: its types are visible through the namespace.
13. **A method, a delegate or a type with the name of an imported function hides it.** Call the function with its class name: `CommandsModule.IssueCommand(world, command)`, `StepModule.Step(world)`.
