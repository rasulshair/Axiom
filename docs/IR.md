# Reading Axiom typed IR

After the [quick start](../README.md#quick-start), compare the checked syntax tree with the experimental instructions and the LLVM IR emitted by the default backend.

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

## Following a short circuit

```sh
src=tests/lit/ir/logic.ax
build/quickstart/axc --dump-ir "$src"
./axiom run "$src"
```

The [logic fixture](../tests/lit/ir/logic.ax) begins with `a || (b && c)`. Each label starts a basic block. The first branch, `br %0, bb5, bb1`, chooses the first target when `a` is true. Block 5 sends the true value to block 6. When `a` is false, block 1 evaluates the nested expression instead. Block 6 receives the selected Boolean at its `join` instruction. The [test walker](../tests/ir_logic.py) compares all eight input combinations with the expression and with native calls at O0 and O3.

In `main`, both divisions by zero belong to skipped blocks. The program exits quietly. In a copy, change `false &&` to `true &&`. Running the changed file now reaches the division and reports `invalid i64 division`. The dump describes both paths in either case.

## Following an early return

```sh
build/quickstart/axc --dump-ir tests/lit/ir/returns.ax
./axiom run tests/lit/ir/returns.ax
```

The [second version of choose](../tests/lit/ir/returns.ax) computes the same Boolean result using nested `if` statements. A true first argument reaches `ret` in block 1 without visiting the rest of the function. A false first argument reaches block 2. The false paths for `b` and `c` converge at block 6. There is no incoming value to select, so an unconditional transfer to this block uses `goto` rather than a value-carrying jump. The same eight input combinations exercise both forms.

## Contract

- The [builder](../src/ir/ir.cpp) reads the type-checked AST before folding and dead-code elimination. Changing the optimization level leaves the dump unchanged. A function starts a new sequence of value IDs. Values are named by instruction index. Terminators, stores, `array_end`, `print` and `call_void` occupy indices without defining values. A `slot` defines storage and can only be read or written through a load or store.
- Parameters come first. Constants carry their source spelling or the canonical spelling of the minimum signed integer. Scalar values have type `i64`, `f64` or `bool`; array references carry their fixed shape and mutability. Each instruction has a one-based source line and column. The [verifier](../tests/unit/ir.cpp) checks references before indexing the instruction list.
- Numeric negation preserves its operand type. Boolean negation takes and returns a Boolean. The sole conversion takes an integer to a double. Binary arithmetic requires both inputs and the result to share a numeric type. Remainder is integer-only. Division and remainder remain explicit operations because they may trap. A return takes a value of the declared result type and defines no value.
- Bodies support immutable and mutable scalar bindings, nested short-circuit expressions, conditionals, `while` and `for` loops, scalar `print` statements, calls and procedures with scalar and fixed-array parameters, scalar or void returns, and zero-initialized local arrays with checked element access. A return ends lowering on that path. An unsupported operation before it fails the entire dump with a source diagnostic. Discarding an array reference has no effect and emits no access. Math built-ins and the clock have their own instructions.
- Blocks are listed in forward order. Each ends with one `br`, `jump`, `goto`, `back` or `ret`. A conditional branch uses a Boolean and names distinct true and false targets. A jump passes a Boolean to a block beginning with `join`. A `goto` transfers control without an argument. Every block must be reachable, and every operand definition must dominate its use. Only `back` can target an earlier block. Its target must be a dominating loop header distinct from the entry and cannot start with a join.

## Following a mutable binding

```sh
./axiom graph tests/lit/ir/state.ax
./axiom run tests/lit/ir/state.ax --via-ir
```

In [the example](../tests/lit/ir/state.ax), `previous` captures 4 before the outer `n` changes to 6. The inner `n` starts at three times that updated value, so the first line is 18. The remaining lines are `4`, `6`, `false` and `18.5`. Change `let mut take = true;` to `let mut take = false;`. Now the output is `4`, `0`, `false` and `0.5`.

A `slot` is labeled with its stored scalar type. `load` reads a slot and defines a value. `store` takes a slot and a value of that type, with no result. The two names spelled `n` refer to different slots.

## Updating a running mean

The [editable example](../examples/mean.ax) starts with three readings averaging 4. A new reading of 10 changes the mean by one fourth of the difference between 10 and 4. Try the direct path, inspect the typed operations and run the graph.

```sh
./axiom run examples/mean.ax
./axiom graph examples/mean.ax
./axiom run examples/mean.ax --via-ir -O3
./axiom ir examples/mean.ax --via-ir -O0
./axiom asm examples/mean.ax --via-ir
```

Both run commands print `4`, `5.5` and `true`, each on its own line. The graph command shows Axiom instructions before optimization. The final two commands show LLVM IR and assembly. Change the reading to `6.0` and recompile. The answers become `4`, `4.5` and `false`. Each `print` takes one argument. Look up its definition by index to find the value's type. The [C++ check](../bench/cpp/reference.cpp) uses the four readings directly.

## Running the graph

The default compiler lowers the syntax tree directly to LLVM. Use `--via-ir` to compile the scalar subset through the verified graph. From the repository root after the quick start, run this [self-check](../tests/lit/ir/native.ax).

```sh
axc=build/quickstart/axc
src=tests/lit/ir/native.ax
"$axc" --via-ir -O0 --emit-llvm "$src"
"$axc" --via-ir -O0 --emit-asm "$src"
work=$(mktemp -d)
"$axc" --via-ir -O3 "$src" -o "$work/check"
"$work/check"
echo "$?"
```

Expect exit status `0` and no program output. In the LLVM listing, look for `phi i1`. It selects the Boolean from the predecessor that actually ran. For checked division, the successful predecessor is a block named `ok` or a numbered variant. The [design note](DESIGN.md#native-lowering-of-forward-graphs) explains why.

To trigger the skipped trap, run the following in the same shell.

```sh
sed 's/false &&/true \&\&/' "$src" > "$work/trap.ax"
"$axc" --via-ir -O3 "$work/trap.ax" -o "$work/trap"
"$work/trap"
```

The edited program exits with status 2 and reports `axiom:14:22: invalid i64 division`. Omit `--via-ir` to compare with the reference. The [native tests](../tests/ir_native.py) check successful values, exact errors and preservation of an existing output on a failed compilation.

The dump always precedes Axiom optimizations. Native compilation uses the selected folding and dead-code passes before graph construction. Use `--no-fold --no-dce` to keep these inputs comparable at higher optimization levels. An unsupported operation still present when graph construction starts stops compilation with a diagnostic. The [array fixture](../tests/lit/ir/array.ax) compares discarded references on the direct and graph backends. The negative tests verify identical invalid-source diagnostics and preserve existing output files.

## Following nested loops

```sh
src=tests/lit/ir/loops.ax
./axiom graph "$src"
./axiom run "$src" --via-ir
echo "$?"
```

The [outer range](../tests/lit/ir/loops.ax) captures the limit 4 once. Setting the variable to zero inside the loop leaves the three iterations intact. The inner counter starts again at zero on each visit. When it reaches the outer index, the short circuit skips a division by zero. The first three output lines are `1`, `2`, `3`. The next is the sum of their squares, `14`. Empty and reversed ranges skip their bodies. A range starting below zero prints `-2`, `-1`, `0`. A final loop deliberately returns status `37`, so run the example in a shell that permits a nonzero exit.

Change the initial limit to 3 and the expected sum to 5. The first lines become `1`, `2`, `5` and the status stays 37. See [structured loops](DESIGN.md#structured-loops) and the [comparison against the reference](DEVELOPMENT.md#comparing-native-scalar-paths).

## Inspecting live scalar slots

```sh
src=tests/lit/ir/liveness.ax
./axiom graph "$src"
./axiom live "$src"
```

A stored value is live at a point if execution could read that value before replacing it. The report lists scalar slots at the entry and exit of each block. The final lines for each function list instruction indices for dead stores, integer divisions or remainders that could trap, and prints. Match those indices to the [graph](../tests/lit/ir/liveness.ax) by counting from zero, including instructions without a result.

In `adjust`, slot `%2` holds `x`. The true arm replaces it, but the false arm still needs the original value. That is why the entry block has `out={%2}`. The assignment at index 12 writes an unused slot. Its argument at index 11 still divides by zero. A dead store does not make the computation of its value safe to discard.

In a copy, change `return x;` to `return unused;`. The assignment disappears from the dead store list, while the division remains a possible trap. The loop in `main` keeps both the counter and the accumulated total live at its header. After exit only the total remains live.

The analysis is read-only. It follows both sides of every branch and reports possible traps even if a constant condition would skip one. The compiler also accepts `--dump-liveness` directly. Like `--dump-ir`, it runs before syntax-tree optimizations.

## Comparing dead stores

Run the [dead store example](../tests/lit/ir/dead_store.ax) after the quick start. The optimization is off unless requested.

```sh
src=tests/lit/ir/dead_store.ax
axc=build/quickstart/axc
./axiom live "$src"
"$axc" --dump-ir "$src" | grep 'store %'
"$axc" --dump-ir --ir-dse "$src" | grep 'store %'
work=$(mktemp -d)
"$axc" --via-ir --ir-dse -O3 "$src" -o "$work/check"
"$work/check"
```

The two branches assign 10 and 11. Neither value is read. A final assignment would store the result of `1 / 0`, but evaluating the expression traps. The pass removes all three writes. Both builds still print 8 and 13, report an invalid integer division at line 13, column 11 and exit with status 2. Output on stdout and stderr can appear in a different order when redirected. No path prints 99.

Use `--ir-dse` with `--via-ir` for code generation or with `--dump-ir` to inspect the rewritten graph. It cannot change direct lowering. The [measurement procedure](../bench/README.md#scalar-dead-store-comparison) isolates this pass from the existing AST optimizations.

## Comparing constant loads

The [scalar scale example](../tests/lit/ir/constant_slots.ax) computes three
scaled readings. Both branches assign the same scale, and the loop changes
the index without changing the scale.

```sh
src=tests/lit/ir/constant_slots.ax
./axiom graph "$src"
./axiom graph "$src" --ir-cprop
./axiom run "$src" --via-ir --ir-cprop --ir-dse -O0
```

The output is 0, 2, 4. In the graph, the read of the scale becomes a literal
while the loop index still needs a load. In a copy, change the else-arm scale
to 3.0. The read must remain because the two incoming paths no longer agree.
Set `choose` to false and the output becomes 0, 3, 6. The pass does not assume
a loop runs or choose a branch on the basis of its condition.

`--ir-cprop` works only with `--dump-ir` or `--via-ir`. The launcher supports
it with `graph`, or with `--via-ir` for `run`, `ir` and `asm`. Combining it
with `--ir-dse` first replaces proven loads and then removes dead writes.
Both passes stay off by default. The [design record](DESIGN.md#constants-across-scalar-blocks)
explains the convergence rule; the [native test](../tests/ir_constants.py)
checks signed zero, zero-trip loops, snapshots and exact trap diagnostics.

## Calling another scalar function

```sh
./axiom graph tests/lit/ir/calls.ax --ir-cprop --ir-dse
./axiom live tests/lit/ir/calls.ax
./axiom run tests/lit/ir/calls.ax --via-ir --ir-cprop --ir-dse
./axiom ir tests/lit/ir/calls.ax --via-ir -O0
```

The [example](../tests/lit/ir/calls.ax) prints 2 from an otherwise unused
assignment, then 3 and 4 while evaluating two arguments in source order.
The weighted function receives 4 and 5 and returns 7 as a double.
The recursive factorial function returns 120. The two short circuits
print false and true without entering the trapping function. The final
call prints 8 even though its result is discarded.

Edit `trace(3)` to `trace(5)`: the second line becomes 5 and the
weighted result becomes 8. The other output lines stay unchanged.
The graph names the callee and lists value IDs in argument order. The
whole-program verifier checks arity, parameter and return types before
LLVM lowering. The liveness report treats calls as potentially trapping
and lists their indices separately from the direct prints.

## Working with scalar math

```sh
./axiom run tests/lit/ir/numerics.ax --via-ir --ir-cprop --ir-dse
./axiom graph tests/lit/ir/numerics.ax
./axiom ir tests/lit/ir/numerics.ax --via-ir -O0
```

The [example](../tests/lit/ir/numerics.ax) calculates the magnitude of
a vector (3, 4) and clips two values to the interval from −2 to 2.
The expected output is 5, 2, −2, 7, −9, 2 and true, each on a separate
line. Change the first vector to (0, 4) and the first answer becomes 4.
The final Boolean checks clock order; the raw clock reading is not
reproducible and is not used as a timing measurement.

The graph distinguishes `sqrt`, `abs`, `min`, `max` and `clock`.
The local verifier checks numeric argument and result types.
Both native lowering paths use the same LLVM math instructions and
runtime clock call. The passes keep a clock read even if its result is
unused, and liveness tracks the runtime read as a potentially trapping call. The [native tests](../tests/ir_builtins.py) also cover NaN,
signed zero, the signed integer minimum and trapping arguments.

## Procedures and discarded values

```sh
./axiom graph tests/lit/ir/procedures.ax --ir-cprop --ir-dse
./axiom run tests/lit/ir/procedures.ax --via-ir --ir-cprop --ir-dse
```

The [example](../tests/lit/ir/procedures.ax) shows a procedure that can
return early, a recursive countdown, and two procedures returning
other void expressions, including a print. The output is 1, 2, 3, 2,
1 and 9 on separate lines. Edit the countdown argument from 3 to 2:
the three disappears and the rest of the caller runs as before.

A `call_void` has no result ID. The verifier rejects using it as an
operand. An explicit or implicit void return has no operand; a scalar
return still requires exactly one value. Discarding a value, for example
in the expression statement `1 / 0;`, must not discard a potential
trap or a call's effects. The [native tests](../tests/ir_procedures.py)
check both kinds of return and these effects. Array parameters are borrowed references; local arrays have explicit ownership instructions.

## Inspecting a numerical array kernel

```sh
./axiom run examples/fit.ax --via-ir --ir-cprop --ir-dse
./axiom graph examples/fit.ax --ir-cprop --ir-dse
./axiom ir examples/fit.ax --via-ir -O0
./axiom run tests/lit/ir/array_kernel.ax --via-ir --ir-cprop --ir-dse
```

The [line fit](../examples/fit.ax) produces slope 2, intercept 1 and prediction
11. In a copy, change the prediction coordinate from 5.0 to 6.0; the final
value becomes 13. The [array kernel](../tests/lit/ir/array_kernel.ax) also
calculates a dot product, transposes a small matrix and exercises local
heap storage during loops and early returns.

An `array_local` defines an owned array reference. Read-only and writable
references are distinct capabilities, shown by the `mut` marker. A
`check_index dim=0` checks the row (or vector index); `dim=1` checks a
matrix column. Each check defines the checked index. `array_load` and
`array_store` require checked indices for that exact array and dimension.
Checking each index before evaluating the next preserves the first failure
and suppresses subsequent effects. `array_end` ends a local lifetime and
releases heap storage when necessary. Parameters borrow storage and
cannot be ended by the callee. See the [design record](DESIGN.md#fixed-array-references-and-lifetimes).
The passes optimize scalar slots only. During LLVM lowering, a separate
[closed-program alias proof](DESIGN.md#closed-program-array-alias-proof)
can mark disjoint array parameters. Uncertain calls remain unannotated.
The graph remains opt-in.

## Vector tails and alias dependencies

The [SIMD fixture](../tests/lit/ir/simd_tails.ax) multiplies a rectangular
matrix, scales full and partial rows, then shifts separate and overlapping
arrays and computes an ordered sum. Its row width is 17, so adjacent rows
have a stride of 136 bytes, not a multiple of 32-byte AVX2 vector alignment.

```sh
./axiom run tests/lit/ir/simd_tails.ax --via-ir --ir-cprop --ir-dse -O3
./axiom ir tests/lit/ir/simd_tails.ax --via-ir --ir-cprop --ir-dse -O3
build/quickstart/axc tests/lit/ir/simd_tails.ax --via-ir --ir-cprop --ir-dse -O3 --unchecked -mavx2 --no-inline --emit-llvm
python3 tests/ir_simd.py build/release/axc tests/lit/ir/simd_tails.ax
```

The wrapper intentionally uses checked native execution and accepts only a
small set of inspection options. The direct compiler command explicitly
requests AVX2 and unchecked IR for inspection. After building the release
preset, the last command checks ten widths from one through 65 against an independent
element-wise model. For an exact comparison with the accepted compiler, add
`--reference /path/to/reference/axc --evidence` to archive the observations.
The 65-column inspection requires LLVM to emit four-lane AVX2
operations for the disjoint scaling function, including unaligned vector
loads/stores and packed assembly, while the potentially overlapping shift
receives no noalias promise. Its successive reads depend on the previous
write when called with the same array. The sum retains its operation order.
These are correctness and code-generation checks, not timing measurements.

## Inspecting independent loops

The read-only inspector works on the verified typed graph before AST
optimization and LLVM lowering. By default it inspects the untransformed
graph; explicitly select scalar graph passes to inspect their verified
result. It does not create threads or change any program.

```sh
./axiom parallel examples/parallel.ax
./axiom graph examples/parallel.ax
./axiom run examples/parallel.ax -O3 --via-ir --ir-cprop --ir-dse
```

The first command identifies three loops in the example:

```text
parallel analysis (inspection only; no code generation)
fn scaled_sum @2:9 bb1: candidate, 17 elements; 2 read arrays, 1 write arrays
fn total @9:9 bb1: serial: operation outside independent arithmetic subset
fn main @19:9 bb1: candidate, 17 elements; 0 read arrays, 2 write arrays
```

Each location identifies the induction variable in the original source, and
the block number identifies the loop header in the graph. The candidate
`scaled_sum` uses the same index to access separate input and output
arrays. The scalar recurrence in `total` must remain serial. The graph
contains the index checks, arithmetic, stores and back edge used by the
proof. Run the program and expect `20` and `204` on separate lines. Change
`b[i] = 2.0;` to `b[i] = 3.0;` and predict `22` and `238`.

If a loop reads and writes the same array, forwards uncertain parameter
aliases, uses a shifted index or dynamic limit, or performs potentially
observable work inside the body, the inspector leaves it serial. An
inspection candidate is not an already-parallel program, nor a guarantee of
speed. See the [design contract](DESIGN.md#read-only-independent-loop-legality-analysis)
and [runtime experiment](../metrics/RESULTS.md#creation-and-reused-numerical-dispatch).
The default native compiler continues to use its usual serial paths.

### Inspecting why a bound becomes provable

The [editable bound example](../examples/inspection/parallel_bound.ax)
stores a fixed value in a mutable scalar before computing the loop
limit. Run:

```sh
./axiom parallel examples/inspection/parallel_bound.ax
./axiom parallel examples/inspection/parallel_bound.ax --ir-cprop --ir-dse
./axiom graph examples/inspection/parallel_bound.ax --ir-cprop --ir-dse
./axiom run examples/inspection/parallel_bound.ax -O0 --via-ir --ir-cprop --ir-dse --parallel-workers=4
```

The untreated graph reports unproved fixed-shape bounds. Constant
propagation retains the precise snapshot of the limit, and the selected
graph then reports a 17-element candidate (zero read arrays, one write
array). The last command should print **16**. Editing `upper = 17`
to 18 still fails the bounds proof and produces the source-located
checked trap in native execution. Reading and writing the same array
in the loop remains conservatively serial.

Pass-selected inspection reports the precise graph passes applied in
the heading. It uses the same scalar pass ordering as graph lowering,
but is not a promise about code emitted after the separate AST and LLVM
pipelines. Array RSE, SLP, unroll scheduling and worker-count options
are not accepted in this inspection command. Use `./axiom ir` or
`./axiom asm` with explicit native options to inspect the actual
generated callbacks and code.

## Running independent kernels with an explicit worker count

```sh
./axiom run examples/parallel.ax -O3 --via-ir --parallel-workers=4
./axiom ir examples/parallel.ax -O0 --via-ir --parallel-workers=4
./axiom asm examples/parallel.ax -O3 --via-ir --parallel-workers=4
```

The first command prints `20` and `204`. The second shows the internal
`ax.parallel.*` callbacks, `ax_team_create`, synchronous `ax_team_run` calls,
and `ax_team_destroy`; the last allows inspecting native instructions.
The scalar total remains ordered. The option accepts 1–32 requested
workers including the caller; one is serial. The launcher builds the
separate runtime on explicit multi-worker opt-in. Ineligible loops
remain serial, and startup failure falls back to serial execution before
any work begins. This narrow experimental path is not automatic
parallelization, arbitrary-thread APIs, or a guarantee of speed.
See the [design](DESIGN.md#explicit-native-parallel-lowering) and
[measured comparison](../metrics/RESULTS.md#opt-in-compiled-independent-kernels).

## Inspecting explicit SLP vectorization

`--ir-slp` enables LLVM's SLP vectorizer for the experimental graph route
at O2/O3. The default is unchanged; the flag is not a language feature.
Compare emitted LLVM and assembly before using the switch for a numerical
workload. It can improve some shapes and regress others, and is orthogonal
to the explicit unroll option.

```sh
./axiom run examples/mean.ax --via-ir -O3 --ir-slp
./axiom ir examples/mean.ax --via-ir -O3 --ir-slp
./axiom asm examples/mean.ax --via-ir -O3 --ir-slp --ir-unroll=late
```

[Design](DESIGN.md#explicit-llvm-slp-experiment) ·
[Measured comparison](../metrics/RESULTS.md#explicit-llvm-slp-comparison).

## Running a rectangular matrix-vector product

The [3-by-4 matrix example](../examples/matvec.ax) implements a row-wise
matrix-vector product without external libraries. Its four input vector
values multiply the matching elements of each matrix row. Inspect both
native paths and the explicit SLP alternative:

```sh
./axiom run examples/matvec.ax
./axiom graph examples/matvec.ax --ir-cprop --ir-dse
./axiom ir examples/matvec.ax -O3 --via-ir --ir-slp
```

The outputs are `6`, `14`, and `22`. Edit the second vector entry from
`0.0` to `3.0`; each row now contributes that column's value three more
times and the outputs become `12`, `32`, and `52`. The benchmark
[compares row and column traversal](../metrics/RESULTS.md#rectangular-matrix-vector-accumulation)
without changing the order of additions for an individual output.

## Inspecting redundant initialization

The [calibration table](../tests/lit/ir/initialize.ax) initializes eight
local coefficients using the integer formula `2*i+1`. For index six,
the already-stored value is 13. The later write is redundant only if
the source still writes 13 and the initialization range covers index six.

```sh
source=tests/lit/ir/initialize.ax
./axiom graph "$source" | grep array_store
./axiom graph "$source" --ir-array-rse | grep array_store
./axiom run "$source" --via-ir --ir-array-rse
work=$(mktemp -d)
sed 's/coefficients\[6\] = 13.0/coefficients[6] = 14.0/' "$source" >"$work/changed.ax"
./axiom graph "$work/changed.ax" --ir-array-rse | grep array_store
./axiom run "$work/changed.ax" --via-ir --ir-array-rse
```

The first graph has two static store instructions; the second has one.
Both keep the index checks. The original example prints 64; the edited
one prints 65 and its optimized graph retains both stores. These are
static graph counts, not measured dynamic instruction counts. The pass
is experimental: it requires the verified, canonical constant counted
loop and proof of an identical value in an owned local rank-one array.
Unknown writes, changed values or uncertain bounds are not optimized
by this proof. Use `--via-ir --ir-array-rse` with `run`, `ir` or `asm`,
and `--ir-array-rse` with `graph`. This does not compose with worker
selection or change the ordinary direct route. The local viewer is
unchanged. See [design](DESIGN.md#restricted-initialization-store-proof)
and [paired evidence](../metrics/RESULTS.md#array-rse-generated-counterexamples-and-paired-timing).
