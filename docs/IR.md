# Reading Axiom scalar IR

After the [quick start](../README.md#quick-start), compare the checked syntax tree with the experimental instructions and the LLVM IR that actually drives native code generation.

```sh
src=tests/lit/ir/scale.ax
build/quickstart/axc --dump-typed "$src"
build/quickstart/axc --dump-ir "$src"
./axiom ir "$src" -O0
./axiom run "$src"
```

The [program](../tests/lit/ir/scale.ax) defines a scaling function and a small arithmetic self-check. The final command exits successfully without printing. The [complete expected dump](../tests/lit/ir/scale.expected) starts with these instructions.

```text
fn scale -> f64
  %0: f64 = param @1:10
  %1: i64 = param @1:18
  %2: f64 = to_f64 %1 @2:16
  %3: f64 = mul %0, %2 @3:14
  ret %3 @3:5
```

The two parameters become values in declaration order. Converting the second to `f64` produces `%2`. The immutable binding `gain` names that value, so it needs no load or copy. Multiplication uses the first parameter and the converted value. Its source location points at the star on line 3, column 14. In `main`, try changing `2 + 3 * 4` to `(2 + 3) * 4`. Inspect the order of `add` and `mul`. The changed program returns 6 instead of 0.

## Reading comparisons

```sh
build/quickstart/axc --dump-ir tests/lit/ir/comparisons.ax
./axiom ir tests/lit/ir/comparisons.ax -O0
./axiom run tests/lit/run/unordered.ax
```

The [comparison fixture](../tests/lit/ir/comparisons.ax) places the typed predicates and direct LLVM predicates next to each other. A comparison takes two values of the same type and produces `bool`. Equality and inequality accept all three scalar types. Ordering requires numeric operands. For integers, ordering is signed. The [native test](../tests/lit/run/unordered.ax) includes a NaN made by dividing zero by zero. Comparing that value with itself gives false for equality and true for inequality. All four ordering tests with a NaN give false. Signed zero compares equal to positive zero.

## Contract

- The [builder](../src/ir/ir.cpp) reads the type-checked AST before folding and dead-code elimination. Changing the optimization level leaves the dump unchanged. A function starts a new sequence of value IDs. Each instruction other than the final return defines exactly one value.
- Parameters come first. Constants carry their source spelling or the canonical spelling of the minimum signed integer. Values have scalar type `i64`, `f64` or `bool`. Each instruction has a one-based source line and column. The [verifier](../tests/unit/ir.cpp) checks references before indexing the instruction list.
- Numeric negation preserves its operand type. Boolean negation takes and returns a Boolean. The sole conversion takes an integer to a double. Binary arithmetic requires both inputs and the result to share a numeric type. Remainder is integer-only. Division and remainder remain explicit operations because they may trap. A return takes a value of the declared result type and defines no value.
- The only supported bodies are straight-line immutable scalar bindings and a scalar return. A return ends lowering of that function. An unsupported operation before it fails the entire dump with a source diagnostic. Arrays, mutable bindings, calls, short-circuit expressions, branches, loops and procedures require further work. In particular, eager evaluation of both sides of a Boolean expression could execute a skipped trap.

This format is inspection-only. The existing [LLVM lowering](../src/irgen/lower.cpp) still compiles all native programs directly from the AST. No program has been executed through the new IR. The [conditional fixture](../tests/lit/ir/conditional.ax) checks both rejection by the dump and success on the direct path.
