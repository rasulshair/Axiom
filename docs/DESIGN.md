# Design decisions

## Source and diagnostics

The driver retains the source buffer while the lexer and parser borrow slices of it. A token carries its byte offset, line and column. AST nodes own their text and children. The parser uses recursive descent for statements and precedence climbing for binary expressions. It synchronizes after a malformed statement to report later errors. Limits on depth and expression length guard recursive walks of pathological input.

### Binary lowering depth

The parser limits nesting and the length of each operator chain. Grouping
allows a legal expression to have a longer left-associated binary AST than
either limit in isolation. Both native lowering paths collect the left spine,
lower its first leaf, then visit the collected operations in reverse traversal
order. Each operation still evaluates its own right operand exactly when
required, preserving short-circuit branches, source locations and floating-point
rounding. Reassociation or imposing a smaller source limit would change the
language contract. Explicit traversal costs temporary storage linear in the
spine length and avoids that recursive call chain. Other AST walks and nested
right operands retain their existing bounds and are not proved stack-safe by
this change. See [BUG-014](BUGS.md#bug-014--compiler-stack-exhaustion-while-lowering-long-grouped-arithmetic)
and the [native regression](../tests/long_expressions.py).

## Names and types

The first semantic pass registers function signatures so a call can precede its definition. A lexical scope maps names to distinct binding IDs. Later passes use the IDs to resolve shadowed variables. The checker tracks the element type, extents and mutability of each array parameter. Calls pass references to the declared storage. This avoids copying large matrices and lets the checker reject an incompatible shape before code generation.

## Storage and control flow

The lowering places scalar storage in the entry block so LLVM can promote it to SSA values. Fixed arrays up to the specification's 64 KiB boundary use zeroed local storage. Larger arrays use the runtime allocator. The compiler tracks active heap buffers and emits cleanup on normal block exits and early returns. Recursion and many simultaneous stack allocations can still exhaust stack space.

Indices are row-major. The default code checks every dimension before computing the address. Unchecked indexing must be explicitly requested at O2 or higher. It transfers responsibility for valid indices to the caller. Integer division and remainder trap on zero and signed overflow. Short-circuit Boolean expressions use branches and a PHI node so a skipped operand never executes.

## Native output

Axiom constructs an LLVM module and verifies it before and after LLVM optimization. A target machine emits position-independent code. The driver invokes a C compiler driver directly to link the object with the runtime archive and math library. This keeps filenames separate from shell syntax. The native target uses host CPU features only when requested.

The default target is portable x86-64. For `-march=native`, the CPU name supplies tuning information and LLVM's host feature map records which instructions are available. Virtual machines can hide features of the named CPU. Applying exclusions after inclusions prevents implied features from overriding that restriction. If feature detection fails, the compiler keeps the baseline target. An explicit `-mavx2` requests AVX2 from the target regardless of host support. See [BUG-002](BUGS.md) for a case where the distinction matters.

The first-run launcher forwards either explicit target as a single argument
for run and code inspection. It rejects combinations and target options on
read-only modes instead of making a second target-selection policy. The
portable default and checked execution remain unchanged. The alternative,
always choosing native automatically, makes an introductory example depend
on its host and makes code inspection harder to compare across machines.
Inspect either selected target without executing the resulting code; AVX2
execution requires supporting hardware. See the
[launcher target regression](../tests/launcher_targets.py).

See [optimization ownership](OPTIMIZATIONS.md) for floating-point ordering, alias analysis and the LLVM pipeline. [Measurement protocol](../bench/README.md) explains why output initialization occurs before the kernel timer.

## Experimental scalar instructions

The [typed dump](IR.md) uses instruction positions as value IDs within a function. This makes definitions deterministic, catches forward uses with a range check and avoids inventing storage for immutable bindings. Pointer identities would depend on allocation order. Position IDs require remapping when a future transform reorders instructions. For short circuits, a vector records the first instruction index of each block. Removing the explicit loop back edges leaves a forward graph. Intersecting their immediate-dominator chains identifies which earlier values are available on every path. Instruction order alone would allow one side of a branch to read a value defined only on the other side.

A jump carries the selected Boolean to a join. This keeps the right operand in its own block, including any potentially trapping division. The skipped path reuses the known left value. Loop back edges carry no join arguments.

Statement lowering distinguishes a path that continues, a path that returned and a failed lowering. An `if` with two returning arms has no continuation. When only the true arm returns, the false path can continue directly. An arm that needs to skip an `else` body uses a forward `goto`. The type checker gives local bindings distinct IDs and prevents names declared in an arm from escaping. Mutable bindings share storage across arms.

The dump verifies every function before printing any output. This costs memory proportional to the program and avoids giving downstream tools a valid-looking prefix when a later function is unsupported. The direct backend stays independent so it can serve as a reference.

## Native lowering of forward graphs

With `--via-ir`, each surviving scalar function goes through the [graph verifier](../src/ir/ir.cpp) after the selected syntax-tree passes. Each value ID indexes its LLVM definition, so immutable bindings and parameters need no stack slots. Direct lowering remains the default and the reference for [differential tests](../tests/ir_native.py). Both paths share literal parsing, checked integer division, LLVM verification and object emission. The comparison isolates graph construction and instruction selection. Independent expected answers and error locations guard against common errors in shared code.

Axiom numbers blocks in forward order. LLVM allows arbitrary block layout. The [emitter](../src/irgen/lower.cpp) creates all destination blocks first and records a pair of value and actual LLVM predecessor for each value-carrying jump. It can then construct a complete phi instruction when it reaches a join. An integer division inserts a guard, a trap block and a success block. Recording the original block instead of the current insertion block would give the phi an incoming edge that does not exist. The [native fixture](../tests/lit/ir/native.ax) checks the success edge.

Value-carrying back edges would require a second pass to resolve incoming values. The graph keeps loop-carried state in initialized scalar slots. Refusing unsupported functions keeps it clear which path produced an executable.

## Observable output

A `print` instruction consumes one scalar and produces no value. It remains in its original block even if no later instruction uses its input. Modeling it as a value would allow an invalid use of the runtime's void result. The [verifier](../tests/unit/ir.cpp) rejects such uses and the [execution test](../tests/ir_native.py) checks that a trapping argument prints nothing, earlier output survives and later calls never run. Both native paths use the same runtime interface. It takes a zero-extended 32-bit value for a Boolean.

## Mutable scalar storage

The graph gives each mutable scalar its own initialized `slot`. A `load` captures a value at the point of use. A `store` changes the slot without changing earlier loads. The [verifier](../tests/unit/ir.cpp) requires a slot as the first operand of a load or store and rejects it everywhere else. Checking the scalar type alone would let a pointer escape as an integer. The declaration must dominate each use, so a value local to one arm cannot be read on a sibling path.

Explicit storage avoids adding merge instructions for every assignment. This costs loads and stores before LLVM optimization. The emitter reserves scalar storage in the entry block for promotion by LLVM and places the initializer at the declaration. A repeated declaration must reset the slot on each visit.

## Structured loops

A `back` terminator targets an earlier block that dominates the source in the graph of forward edges. Entry and Boolean joins cannot be targets. Removing such an edge from a path removes a cycle through an already visited header. It cannot eliminate the only path bypassing a required definition. This lets the verifier retain its forward dominance check while rejecting jumps into a sibling arm. General irreducible graphs and loop-carried join values would require a more general algorithm.

A counted loop evaluates its lower and upper bounds once before entering the header. Only the induction slot changes. The signed comparison excludes the upper bound, so the increment cannot overflow even at the largest legal upper bound. The [range-bound regression](../tests/range_bounds.py) compares the accepted compiler with both current lowering paths and optional scalar passes. Its independent oracle observes the lower call before the upper call, verifies that later writes cannot change the saved bounds, and distinguishes traps in either endpoint from traps in a skipped body. A `while` condition lives inside the header and may itself create short-circuit blocks. Only a body path that continues emits a back edge. The false condition always has a continuation, including when every path through the body returns.

## Scalar slot liveness

A slot is live on exit if its current contents might be needed on any outgoing edge. Union the live-in sets of successors. Traverse instructions backwards to find live-in. A load adds its slot, a store removes it and a declaration removes the new slot. A self-update reads the old value before the store, so the earlier load makes the old value live again.

The [analysis](../src/ir/liveness.cpp) verifies reachability and operands before building predecessor lists. It starts with empty sets and revisits predecessors when a block's input changes. Transfer is monotone and the set of slots is finite. A second backwards walk with the final facts identifies stores that cannot reach a read. Reporting stores during the initial walk could incorrectly mark a loop-carried write as dead. The [regressions](../tests/unit/liveness.cpp) include a value read only on the next iteration, conflicting writes and an unreachable block.

Only slot contents are tracked. SSA temporaries, possible integer traps and observable output need separate treatment. The analysis records effect sites and makes no code changes.

## Removing dead stores

The [dead store pass](../src/ir/liveness.cpp) rebuilds a verified function while omitting only stores classified as dead after convergence. The argument computation retains its position relative to prints and traps. The pass never removes an initializer, load or arithmetic instruction. Keeping unused pure arithmetic for later passes limits the reduction but makes the safety argument local.

The replacement graph uses compact instruction indices. Each old index maps to the current length of the replacement before the instruction is processed. Operands refer only to earlier definitions, so they already have a mapping. A removed first instruction maps the block entry to the first survivor. Terminators always survive, block numbers stay fixed and branch targets require no adjustment. The original graph is replaced only after verification succeeds. The [tests](../tests/unit/liveness.cpp) cover a removed block head, idempotence, a loop-carried write and an invalid graph.

## Constants across scalar blocks

The [constant pass](../src/ir/constants.cpp) uses forward data flow on a verified
graph. A fact records the literal text of a scalar value or a slot's current
contents. The entry starts with no facts. An unvisited block has no incoming
constraints yet. A first predecessor initializes its facts; subsequent paths
retain a fact only when the literal text agrees. The worklist follows both
branch arms and loop back edges until the incoming maps stop changing. Each
entry can lose facts after its first visit, so the finite worklist converges.

A declaration initializes its slot on every visit. A write replaces the old
fact or removes it when the source is unknown. A load can establish a separate
immutable snapshot fact, which survives a later write to the slot. Finite
floating-point negation and Boolean not can carry facts without changing graph
instructions. Values such as positive and negative zero remain distinct.
Different spellings of the same number may conservatively lose a fact. No
arithmetic evaluation or branch pruning is performed by this pass.

Only after convergence are known loads replaced with constants at the same
instruction IDs and source coordinates. The original graph is retained if
verification fails. Divisions, remainders, prints and terminators are unchanged.
When enabled together, constant propagation precedes dead store elimination:
removing reads can make earlier writes unnecessary. Both transformations verify
their result. No change is made to the default direct lowering path.

An alternative is sparse conditional constant propagation over SSA values and
executable edges. It could reason about known conditions and simplify more
loops but would first need a general treatment of mutable slots and merges.
The current conservative analysis requires agreement even on a branch whose
condition might later be folded. It trades precision and some memory for
simple semantics and a separately testable pass. Large graphs can carry many
facts, so compile cost is a remaining measurement objective.

## Scalar calls and program verification

A function-local verifier cannot prove that a named target exists, so
the experimental backend now builds and verifies all graphs before defining
any LLVM function. The program-level check finds each named callee, compares
its leading parameter instructions against the caller's arguments and
checks the result type. Duplicate names, an absent or invalid main entry
and mismatched signatures are errors. Forward and recursive references use the same lookup rather than
depending on definition order.

Scalar and fixed-array parameters and scalar or void returns are supported. A call may print,
trap or recurse without returning. The [liveness analysis](../src/ir/liveness.cpp)
classifies it conservatively as potentially trapping. Passes preserve every
call, including one whose result feeds a dead store, and the program is
verified again after each enabled pass. Caller scalar storage is private; calls can mutate an array only through a writable borrowed reference. No interprocedural
constant propagation is attempted.

The LLVM declarations already exist before definitions begin, so the graph
backend maps verified calls directly to those declarations. Each recursive
invocation gets its own slots. The [native comparison](../tests/ir_calls.py)
checks the exact observable trace against the accepted compiler. The
graph interpreter remains limited to single-function integer and Boolean
programs; it does not test recursion.


## Retaining live constant facts

A constant fact may describe a slot or an earlier load snapshot. Keeping
every snapshot in every later block makes a sequence of small branches
retain increasingly many map entries even after each snapshot's last use.
The [scaling test](../tests/unit/constants.cpp) reproduces this shape with
1,000 branches and checks the number of facts retained at block entries.

The forward must-agree analysis now first computes a backward may-read
fixed point over trackable scalar definitions and slots. A definition or
store kills the prior entry fact. Each operand can make its definition
live, except a store destination. Literal constants need no stored fact.
Back edges propagate future reads to their predecessors. At the first
visit to a block the forward analysis copies only facts needed on entry;
later visits must still agree with those facts.

The [snapshot regression](../tests/unit/constants.cpp) retains a value
defined outside a loop and used during and after it, even when its original
slot is overwritten. This avoids a last-use-by-instruction-index heuristic
that would incorrectly discard facts needed on a back edge. The extra
backward analysis has its own cost; the [scaling evidence](../metrics/RESULTS.md#constant-analysis-scaling)
measures the tradeoff on a deliberately small-live-set program family,
not an arbitrary program. Worst-case large live sets still cost memory.

## Scalar math and clock instructions

Math built-ins are represented as typed operations, not as unchecked
function names. The local verifier can reject a wrong arity or type without
looking up another function. The direct path and graph backend use the same
LLVM lowering helper, preserving the existing behavior of floating-point
intrinsics and wrapping integer absolute value. No new algebraic rewrites
are enabled, and constant propagation does not evaluate these operations.
The clock is a distinct zero-argument f64 instruction. It remains in the
graph and the liveness effect list even if a store using its result dies,
and is marked as potentially trapping because the runtime exits on a
failed clock query.
The [native tests](../tests/ir_builtins.py) compare exact values and traps
except for actual timestamps, which are checked only for monotonic order.
The bounded graph execution oracle still excludes built-ins.

## Void calls, returns and discarded expressions

Procedures use `call_void` rather than a value-producing `call`.
This makes the local operand rule explicit: an effect or terminator
cannot define a scalar value. The whole-program check verifies the
void signature exactly as for scalar calls. A void function's return has
no operand. When a body can fall through, the builder creates a return
at that final block. Explicit returns of void expressions first evaluate
the expression (so a print or procedure effect remains).

The experimental builder evaluates scalar expression statements even when
their values are discarded. It preserves the operation rather than
guessing that it is pure. The [tests](../tests/ir_procedures.py) exercise
a discarded integer division by zero and compare observable effects with
the direct compiler. No language semantics or default backend behavior
change.

## Fixed-array references and lifetimes

Shape-bearing references are not scalar slots. The builder emits
`array_local` for an owning declaration and `param` for a borrowed
array. Both carry shape and writable capability. The whole-program
verifier checks exact shapes and requires writable actual arguments for
writable formals. Arrays cannot escape as return values or be stored
through scalar slots. A local is zero-initialized on each declaration,
using entry-block stack storage up to 64 KiB and the existing allocation
runtime above that threshold.

Bounds checks are individual instructions, not part of a combined
load/store. In a matrix access, evaluation and checking of the first
index precede evaluation of the second. Assignment checks its destination
before evaluating the right-hand side. The verifier requires the checked
values to come from the right reference and dimension. Both backends share
the same comparison, source diagnostic and address calculation. The
explicit unchecked mode has the same optimization-level restriction as
the direct backend.

The builder emits `array_end` in reverse declaration order at normal scope
exit, and after evaluating a returned expression but before its return.
The local verifier checks equality of live owning reference sets at
every forward join and loop back edge. It rejects use after end, repeated
initialization without end and ownership left at a normal return. A
borrowed parameter never participates in ownership. A runtime trap exits
the process, as on the direct path.

The handwritten scalar passes do not remove array accesses or bounds checks.
The [native fixtures](../tests/ir_arrays.py) and verifier mutation tests
cover shape, permission, aliasing, order, zeroing and ownership.

## Closed-program array alias proof

The graph lowering examines each call to an internal function after whole-program
verification. Two distinct owned arrays, or an owned array and a borrowed
parameter, cannot overlap: allocations have independent live storage and the
language has no slices, escaping addresses or array returns. Two forwarded
parameters may overlap even if their value IDs differ. A repeated reference ID
also may overlap. Either uncertain pattern at any call site disables array
noalias attributes for that callee. Recursive forwarding is treated the same
way. This deliberately sacrifices precision rather than assume provenance
not guaranteed by the language. The proof never changes bounds-check order
or requests forced vectorization. The [alias fixture](../tests/lit/ir/array_alias.ax)
checks both emitted attributes and native behavior; the accepted direct
backend is untouched. See [paired measurements](../metrics/RESULTS.md#paired-alias-proof-runtime).

## Explicit tiling and its legality boundary

The [matrix generator](../bench/compare_tiling.py) emits an untiled i-k-j loop
or ii-kk-jj tiles containing i-k-j loops. Each partial tile clamps its end to
the known extent. For a fixed output element, the k blocks and then the k
indices within each block are visited in ascending order. This preserves the
sequence of floating-point multiplications and additions, not merely the
mathematical sum. The two source programs initialize the same disjoint local
arrays. An independent C++ i-j-k implementation and the Python regression
model check every result, including order-sensitive cancellation and
nonzero output initialization.

This is not an automatic transformation: a general borrowed mutable output
might alias a read buffer, and then reordering operations across output
indices changes the program. In checked execution, changing the order of
possibly trapping operations could also change the first diagnostic. The
explicit program uses statically bounded accesses, no side effects inside the
kernel except the output stores, and separate arrays, so these concerns do
not arise. The unmodified program remains the default benchmark. All paired
tiled medians were slower on the recorded host, and no compilation mode turns
this transformation on automatically. A future experiment must isolate the
hot-loop code generation and tile-control overhead before proposing a
profitability model; the current timing data cannot attribute the regression
to cache behavior alone.

### Full-width inner loop alternative

A second source experiment keeps j contiguous across the whole matrix row
and blocks only i and k. Each element still sees increasing k in the same
order, and the test continues to use disjoint arrays. The 128/32 three-axis
source loses packed arithmetic in LLVM's emitted hot kernel; LLVM reports
that it could not prove floating-point reordering safe. The row/k variant
has successful eight-lane vectorization remarks and packed operations in
both checked and unchecked graph modes. The additional 259 and 515 cases
include partial tiles and retain the full codegen observations and timings.
This evidence associates vectorization differences with the source loop
shape but does not isolate all costs of LLVM loop transformations, bounds
checks and cache behavior. The approach remains an explicit source
alternative, not a new optimization pass. No reassociation or new alias
assumption is introduced.

## Bounded worker-team prototype

The independent C11 library exposes an opaque synchronous team. The caller
chooses a total worker count from 1 through 32 (including itself). This is
an internal implementation cap, not part of the language. A request for one
worker uses a null handle and runs the entire range serially. If allocation
or pthread setup fails, every initialized resource and started worker is
released before returning the same serial handle. Invalid counts fail
without executing any work. No global pool or automatic worker selection
is introduced.

A successful multi-worker dispatch publishes the callback, context and range
under a mutex, increments a generation, and wakes the workers. Each active
worker receives a nonempty contiguous interval using quotient and remainder
partitioning; endpoints remain representable even for a range of SIZE_MAX.
The caller handles interval zero and waits for the other workers to finish
before returning. The shared callback context is borrowed only until that
return. The generation predicate also handles spurious condition wakeups.
Persistent workers amortize setup without requiring an independent scheduler.

The owner must ensure the team's lifetime outlasts all API calls and
callbacks. Nonempty overlapping or recursive dispatch on a live multithreaded
team returns false before executing any nested callback; an empty range is
a no-op even during dispatch. The null serial handle has no state, so the
caller must uphold the same exclusive-dispatch and non-reentrancy contract.
Destroying an active team is an invariant failure, not recoverable fallback.
After setup, unexpected synchronization errors abort rather than rerun
possibly partially completed work. A callback must complete normally and
must not destroy its team.

The initial runtime experiment left the compiler unchanged. This API alone does not prove callback
independence: before lowering any Axiom kernel to it, we must establish
nonoverlapping writes, no cross-iteration dependencies, no aliasing that
invalidates the proof, and no observable trap or side-effect reordering.
Floating-point reductions must preserve the existing language contract;
the initial candidate is independent elementwise work, not a reassociated
reduction. The alternative of creating threads per operation was rejected
as the default prototype because it obscures setup amortization. Both
startup and steady-state overhead still need measurement before any
profitability policy. The runtime remains separate from the accepted
serial compiler and opt-in for a minimal build.

## Read-only independent-loop legality analysis

The [analysis](../src/ir/parallel.cpp) runs on the verified, unoptimized
typed graph and does not modify it. It locates back-edge headers, then
accepts only a three-block counted loop with a zero-initialized i64
induction slot, constant positive exclusive upper bound, header load and
less-than branch, one body block, one unit increment and one back edge.
The header and body must have the expected predecessor sets. Additional
uses of the induction storage or any loop-defined SSA value outside the loop
are declined. A verified synthetic graph exposing the final header snapshot
was initially misclassified; the new use-boundary regression rejects it even
though the source grammar does not expose the induction variable after its loop. This pattern deliberately
excludes general induction expressions, early exits, nested control flow
and dynamic bounds.

Within the body, every accepted array access is one-dimensional, checked
against a fixed extent that contains the entire range. Its check and access
must refer to the same array and the exact header induction snapshot.
The graph verifier establishes type, domination and live ownership before
this additional proof. We accept only constants, induction casts and
floating-point add/subtract/multiply/negate over known values, plus the
array operations and canonical increment. We decline calls, clock/print,
allocation, noncanonical scalar stores, integer division/remainder, other
arithmetic and out-of-range or shifted indices. This sacrifices precision
to keep traps, side effects and loop-carried state serial.

Read and write reference IDs must be disjoint. Distinct owned arrays have
separate live storage. For borrowed references the closed-program call-site
check is conservative: repeated references or multiple forwarded parameters
at any site disable the borrowed-array proof for the callee, even when
individual calls might be safe. No array slices or escaping references are
available in the current language. This initial analysis even rejects
same-array elementwise reads/writes that a later proof might establish safe.
It is not sufficient merely to show stores indexed by the induction
variable; dependencies and trap order matter.

The read-only command reports a candidate count and referenced arrays
or the first specific rejection class. A candidate is a sufficient result
only within this narrow pattern; it does not select a team, emit a callback
or guarantee speed. The inspector itself never links the runtime. Native lowering must preserve per-iteration operation
order, ownership, serial fallback and the accepted direct path, and use
the exact verified graph (or recheck after transformations). All uncertain
loops continue to compile normally. The [unit tests](../tests/unit/parallel.cpp)
and [CLI workflow](../tests/parallel_proof.py) exercise positive and negative
cases, malformed graph rejection, source locations and unchanged native
outputs.

## Explicit native parallel lowering

[`--parallel-workers N`](../src/driver/main.cpp) accepts 1–32, requires
`--via-ir`, and is separate from the read-only inspector. One selects the
ordinary serial graph. With a larger request, the backend rechecks the
exact graph after any selected scalar passes; it selects only the
independent-loop candidates described above. No eligible loop means no
team allocation or additional link dependency.

The native entry point creates one opaque team (including the caller), and
passes its handle as an internal extra parameter to every graph function,
including recursive calls; no mutable global state is introduced. The
[lowering](../src/irgen/lower.cpp) outlines each verified body as a private
LLVM function accepting a half-open index interval and a pointer to a
stack-owned context of the proven array references. The callback evaluates
the same per-element arithmetic order. It may omit the checked-index
diagnostic only because the exact proof guarantees every access is within
the array's stated extent. The caller waits synchronously before any array
or stack context can be released. The induction slot and header/body
snapshots can be discarded only because the proof rejects escaping uses.
Any other loop, including ordered reductions, remains serial.

The callback's arithmetic whitelist is a correctness boundary, not a
profitability heuristic. The [binary64 regression](../tests/parallel_float_edges.py)
checks observable signed zero, subnormal rounding, overflow, NaN and
separate multiply/add rounding against an independent oracle. A pure
square-root operation is intentionally outside this initial proof and
retains serial lowering. Its [raw native outputs and LLVM IR](../metrics/verification/parallel-float-edges.json.gz)
demonstrate both the allowed arithmetic shape and refusal without expanding
the set of accepted operations. Explicit SLP and unroll passes are also
tested together with the worker outline around vector-size and worker-limit
boundaries. A schedule selection cannot bypass the same eligibility proof,
and its different IR must still agree with the independent native oracle.
The ordinary numerical tests do not establish actual worker counts
or general floating-point parallel legality. A separate
[composed-schedule race check](../scripts/verify_parallel_schedule.py)
instruments actual outlined LLVM definitions and links a test-only
thread lifecycle observer. It requires the normal run to create and
join 31 noncaller threads, then injects partial setup failure and checks
that the one successfully created thread is joined and the numerical
result remains unchanged. This exercises the synchronous fallback
without modifying the runtime or adding a production failure switch.
Thread creation does not prove each thread processed data, and clean
TSan results are limited to those instrumented observations.
The [combined-pass regression](../tests/parallel_float_composed.py) separately
composes constant propagation and dead-store elimination with explicit SLP
and late unroll. It compares direct O3 and the serial/parallel graph
against the same independent binary64 oracle. Refused calls remain serial
even when all four options are requested; no automatic schedule is selected.
The [all-pass race verifier](../scripts/verify_parallel_composed_race.py)
adds real memory instrumentation and thread lifecycle/fallback observations
for all seven eligible shapes, with the same separately installed main
reference; it does not promote the parallel proof to automatic operation.

Successful setup can select the null serial handle after a partial setup
failure; this executes the identical callback over the whole range. An
unexpected dispatch failure aborts, not retries possibly completed work.
The entry destroys the team on normal exit. The existing process-exit
semantics of traps remain unchanged. Object files referencing the internal
runtime require the matching parallel archive and pthread linkage; the
native executable driver arranges this explicitly. The accepted direct
path never links the separate library.

Unlike creating a fresh team around every loop, a process-owned team
amortizes startup and avoids passing thread ownership through recursive
calls. The cost is a hidden parameter and early team creation even when a
potentially eligible function is never called. The explicit option makes
this cost visible and leaves ordinary programs unaffected. The
[compiled benchmark](../metrics/RESULTS.md#opt-in-compiled-independent-kernels)
shows that small kernels regress and large kernels may benefit on the
measured host. No automatic threshold is selected. The native and
[instrumented callback tests](../scripts/verify_compiled_parallel.py) test
the actual lowering, not a general theorem of race freedom. No language
or floating-point reduction semantics are changed.

## Explicit LLVM unroll scheduling

The default direct and graph paths pass the default tuning options to
LLVM's PassBuilder. An experimental switch for optimized graph code
selects either disabling ordinary LLVM unrolling or additionally running
its loop unroll pass at the end. Deferring the unroll can preserve a
packed loop before duplicating it; disabling it can leave substantial
loop overhead. Both are explicit experimental choices, not a
shape-dependent optimization or a change to ordered floating-point
semantics. Reject the switch for direct compilation, O0 and inspection
modes before code generation. The numerical evidence does not support
changing the default: packed arithmetic at length 32 did not yield a
speedup; length 33 improved while lengths 7 and 9 regressed. See
[results](../metrics/RESULTS.md#explicit-llvm-unroll-scheduling-experiment)
and [native checks](../tests/ir_unroll.py).

## Explicit LLVM SLP experiment

A [linked query](../metrics/verification/llvm18-tuning.log) shows LLVM
18's standalone `PipelineTuningOptions` defaults SLP vectorization to
off, distinct from loop vectorization (on). The `--ir-slp` flag opts
into LLVM's superword-level parallelism (SLP) on the graph route at O2
or O3. SLP groups independent scalar operations after other LLVM
transformations; it is not a new Axiom pass or permission to reassociate
floating-point operations. The parser rejects direct compilation,
analysis modes and O0/O1. The existing default stays unchanged, and
`--ir-unroll` may be selected independently: their interaction matters.
See the [paired experiment](../metrics/RESULTS.md#explicit-llvm-slp-comparison)
and the [native differential checks](../tests/ir_slp.py). No automatic
profitability rule is selected.


## Initialization sensitivity control

The short-loop benchmark uses statically specified input patterns, which can
let whole-program optimization specialize away some setup and memory accesses.
To examine that sensitivity without changing Axiom's language contract,
the paired probe introduces a runtime clock guard before initialization
and checks the zero-bias marker on every execution. Both observed variants
therefore receive the same numerical values; an unexpected marker rejects
the observation. This is a benchmark control, not an external-input feature.
An alternative would be an external opaque function or independently
compiled input producer; that requires new linkage or input semantics and
would not be a matched test of the current language. The
[measured contrasts](../metrics/RESULTS.md#saxpy-initialization-sensitivity-control)
and static timer-window IR show that different schedules remain sensitive
to setup and code shape. Preserve opt-in SLP/unroll, ordered floating-point
operations and the accepted direct path until a general policy has broader
evidence.


### Source anchors for optimization remarks

The LLVM loop-vectorization and SLP diagnostics identify the optimized
function, but inlining can put several original loops inside one function.
For the existing opt-in `--remarks` mode, emit temporary LLVM line-table
metadata tied to frontend/graph locations, including the original loop
for an outlined callback. Save and restore the builder location across
nested direct lowering. The diagnostic handler reports basename, line and
column if LLVM retains a location; otherwise it explicitly says unavailable.
Custom instruction tags would require maintaining a separate provenance
map through LLVM transformations and cannot reliably identify merged
instructions. Temporary line metadata uses LLVM's own provenance and is
stripped before emitting LLVM IR, assembly or native binaries. This is
not an emitted debugging ABI, and missing remarks or locations do not
prove that a loop was not optimized. The exact artifact comparisons and
native output checks are recorded in
[remarks-locations.json](../metrics/verification/remarks-locations.json).

## Same-value array writes and optimization ownership

The [controlled source study](../bench/README.md#isolate-same-value-initialization-stores)
uses separate known local arrays, fixed in-bounds addresses, and exact
same-value initializers. Optional redundant writes remain array stores
in Axiom's typed graph before and after its scalar propagation and dead
store passes. This is expected: those passes track scalar slots rather
than proving array element values across induction-variable loops.
Checked O0 LLVM retains the explicit element addresses.

In the recorded host/toolchain, a redundant write can prevent large SLP
packs even though all numerical outputs are identical. Deferring loop
unrolling restores width-8 loop-vectorized code shape in the tested
controls, but static counts neither establish execution cost nor authorize
automatic schedule selection. Removing arbitrary array writes would
require proofs of exact prior value on every path, in-bounds execution,
absence of intervening aliasing or observable effects, and preservation
of operand evaluation and traps. Keep the verified scalar passes and
native default unchanged until that analysis and its counterexamples
are independently validated.

## Restricted initialization-store proof

The explicit `--ir-array-rse` pass matches a verified CFG with a nonempty
constant half-open range, a scalar induction slot freshly initialized at a
single preheader, exact load/less/branch header, one loop body with a unit
increment and back edge, and an immediate exit reached only from the
header. Each candidate array must be a separately owned rank-one local,
written once in the body at the exact induction index and in bounds for
the full range. Calls, other scalar stores, nested control flow, array
lifetime changes and conflicting initialization stores prevent a match.
A call or interfering write in the exit invalidates the fact. An operand
proof substitutes the target constant index into the initialization
expression and compares exact constants or unchanged dominating SSA
snapshots. It recognizes only a bounded subset of checked integer
arithmetic, exact integer-to-double conversion, literal sign and zero
identities. It preserves distinct signed zeros and never assumes
floating-point reassociation, arbitrary memory equality, or a
profitability policy.

Only the proven `ArrayStore` is removed, with all original bounds
checks and operand computations retained. Instruction references and block
starts are remapped and the result is verified before replacement. The
pass is graph-only opt-in, after existing scalar passes when requested;
parallel-worker composition is rejected pending verification. This
approach is deliberately narrower than MemorySSA or general alias-aware
value numbering, sacrificing opportunities to establish exact legality
without an expensive memory model. [Proof](../src/ir/array_rse.cpp),
[unit tests](../tests/unit/array_rse.cpp) and
[native counterexamples](../tests/ir_array_rse.py).


### Complete pass composition and generated legality

Test the full explicit scalar/scheduling pipeline against both independently
constructed exact answers and a separate installed direct compiler. A test
that only compares the two compiled paths can miss a shared bug. Checking
the actual dispatch call as well as the callback definition distinguishes an
eligible outline from code that never calls it. Aliased, dependent, dynamic,
ordered reduction and trapping cases stay serial. Preserve the existing
generated inputs and fingerprints; mode observations are aliases, not new
test identities. The test does not establish that every requested worker
executes a partition, nor does it measure performance. The runtime remains
explicitly enabled only for experimental parallel installation.


The generated all-pass race verification uses the existing test-only
second-create failure wrapper rather than guessing from elapsed time or
emitted dispatch calls. The verifier checks actual instrumentation inside
the outlined callback and the full independent direct/native answer for
normal and fallback paths, including shorter-than-team and large-tail
shapes. Thread lifecycle counts cannot establish active worker occupancy.
Keep this proof separate from the uninstrumented timing and legality
archive; neither can establish general race freedom.

### Dependent dispatch and observed team reuse

Successive eligible kernels can read the output of an earlier dispatch.
The runtime contract is synchronous and caller-exclusive, so the next
kernel must not start until the preceding one has returned. The generated
chain cases check first/second/first calls with independent arrays, plus
a serial in-place shifted alias between the second and third calls. A
post-dispatch checked trap must retain prior output and the exact source
diagnostic. LLVM basic-block layout is not an execution trace: count the
static dispatch targets, but verify actual callback order and team reuse
with a test-only linker wrapper around the real dispatcher. The wrapper
observes the caller thread only, forwards each actual dispatch, and
combines these observations with the existing injected partial-creation
failure wrapper. No runtime ABI or language semantics change.
[Native test](../tests/parallel_multi_dispatch.py) ·
[TSan verifier](../scripts/verify_parallel_multi_dispatch_race.py).

### Observed worker counts in compiled timing

The earlier compiled timing cohort intentionally did not infer successful
worker setup from requested counts. For the explicit complete-pass cohort,
link a test-only observer around actual team creation and destruction:
measure their wall times separately, verify the returned team size,
verify that the same team is torn down, and reject a fallback rather than
label it as a parallel measurement. Keep the real dispatch unwrapped
inside the source timer. This is narrower than adding a production
instrumentation ABI; no runtime state or language semantics change.
A separate fallback probe establishes the numerical serial path without
counting it as a successful multi-worker measurement. Result dispersion,
first-call cost and repeated-call cost must all remain visible. Neither
actual team size nor successful creation proves active partition occupancy.
[Method](../bench/README.md#observed-compiled-team-lifecycle).

### Minimum optimization level for complete composition

The same explicit LLVM SLP option is supported at O2 and O3, but LLVM's
optimization pipeline differs between those levels. An O3-only archive
therefore cannot validate the O2 legality and observable-effect boundary.
Keep the exact accepted direct O2 baseline, compare independent complete
numeric/trapping oracles, and verify actual callback dispatch/refusal and
bounds-check locations. Combining array RSE with parallel workers remains
rejected. Native O2 callback race checks keep the test-only setup-failure
wrapper and instrument actual LLVM memory operations; the resulting
worker lifecycle and output evidence is narrower than a general race
freedom or profitability guarantee. No new default schedule is implied.
[Serial O2](../tests/ir_array_rse_composed_o2.py) ·
[Parallel O2](../tests/parallel_o2_composed.py) ·
[Race checks](../scripts/verify_parallel_o2_race.py).

### Recursive dispatch and frame-local storage

[Native test](../tests/parallel_recursive.py) ·
[TSan verifier](../scripts/verify_parallel_recursive_race.py).

A recursive caller borrows one hidden team synchronously: it dispatches
its pre-recursion callback, calls the next frame, then dispatches its
post-recursion callback after returning. Distinct frame-local arrays
may not be shared across invocations, and the outer frame's temporary
must survive the inner invocation. The generated stack and heap examples
check complete ordered output, including each frame's separate values
and values read before its post-recursion dispatch. The alias example
passes the same local array twice; that target remains serial while the
independent post-recursion loop is allowed. A checked trap stops at the
innermost frame, with earlier stdout visible; no unwinding result is
inferred. Zero recursion depth must dispatch neither target.

Static LLVM callback identities are not evidence of runtime order.
The test-only wrapper observes actual calls on the dispatching thread,
labels distinct callback addresses by first appearance, and verifies
team identity, extent, worker count and completion. The expected descent
then unwind order distinguishes frame ownership from an incorrect
interleaving with equal call count. TSan instruments both callback
memory accesses, and the partial-startup mode must use the synchronous
null-team fallback. It does not measure worker occupancy or prove race
freedom for arbitrary programs. No new legal shape or ABI is introduced.

### Generated parallel proof adversaries

The conservative proof sees verified source-level identities, not
pointer arithmetic or a runtime alias check. The [fuzz oracle](../tests/fuzz/parallel_oracle.hpp)
generates valid bounded local loops with exact independent contents and
observations, then checks the precise sets of array definitions read
and written for all scalar pass combinations. A separate whole-program
generator varies direct and forwarded calls; a single repeated actual
reference can invalidate borrowed-array conclusions for every call to
the callee. Refusal is a safe conservative outcome, not a promised
performance property. This test cannot establish native correctness or
race freedom, which require the installed reference and generated
callback tests. No new legal shapes are authorized by fuzz results.


### Scalar-pass-selected legality inspection

The inspection-only `--dump-parallel` route can apply constant propagation
and dead-store elimination on a verified graph, in the same order as
`--dump-ir`. This lets the programmer distinguish an unproved dynamic
snapshot from a proven constant bound, without constructing native code
or starting a team. The original dump remains byte-identical when no
passes are selected. The heading names the selected graph passes.
It is not the actual native AST/LLVM pipeline or a parallelism guarantee;
`--ir-array-rse`, worker-count, SLP and schedule switches remain
incompatible with the inspector. [Practical example](IR.md#inspecting-why-a-bound-becomes-provable)
and [regression](../tests/parallel_inspection.py).


### Local proof inspection control parity

Scalar graph passes are allowed for the read-only proof mode as well
as the graph view and explicit graph-native IR/assembly views.
The HTTP allowlist and browser controls use this mode decision; worker
counts, native execution, arbitrary flags, LLVM scheduling, SLP and
remarks remain outside parallel candidate inspection. Both the raw and
transformed graph are useful teaching views, not a promise of emitted
native scheduling. [HTTP regression](../tests/playground.py) and
[real browser](../tests/playground_parallel_browser.py).


### Serial post-unroll cleanup

The existing `late` alternative appends LLVM unroll after the ordinary
optimization pipeline. The [matched short-width control](../metrics/RESULTS.md#checked-short-width-serial-composition)
found a retention of intermediate multiplies and stack operands in the
composed AVX-512 loop. A separate `--ir-unroll=late-clean` policy appends
non-speculative LLVM LICM, MemorySSA EarlyCSE, DSE and InstCombine after
that late unroll. The policy is explicit, only available for serial
`--via-ir` native compilation at O2/O3; it does not alter the default,
`none`, `late`, bounded parallel scheduling or the language's strict FP
contract. These are LLVM passes, not new handwritten Axiom passes.
The alternative of changing the default schedule would expose all inputs
to new optimization and profitability behavior, which short SAXPY
measurements cannot justify. No new launcher browser option is exposed.
The [regression](../tests/ir_late_cleanup.py) exercises precise checked
traps, zero-trip/conditional loops, print ordering, alias and call effects,
integer edges, strict FP and independent array oracles. The
[measurement](../metrics/RESULTS.md#opt-in-post-unroll-cleanup) separately
checks unchanged direct/graph/none/late/RSE code hashes.
