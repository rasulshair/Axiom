# Axiom: typed numerical compilation with a conservative experimental graph

**Working technical report · December 27, 2026**

## Abstract

Axiom is a statically typed numerical language and C++20 compiler that
targets x86-64 Linux through LLVM 18. This report investigates whether a
small Axiom-specific typed intermediate representation can expose useful
transformations and make the compiler more inspectable without changing
the behavior of its original direct lowering. The original compiler's
v1.0 acceptance is recorded at [d0daefd](https://github.com/rasulshair/Axiom/commit/d0daefdde1502682b19a494c4e697a227745a6b8);
experimental control flow, scalar data flow, alias analysis, parallel
lowering and the local inspection viewer remain separate from that
acceptance. The archived baseline's twelve unchecked O3 kernel comparisons
all met the 1.3× C++ target, with a median ratio of 0.940. Experiments
with the graph show that replacing a lowering path, introducing cache
blocking or adding workers is not inherently beneficial: smaller matrix
and dispatch cases regress. The report presents the measurements and
their limitations rather than treating optimization as a guaranteed
speedup. It is a working evaluation, not a claim of an accepted extended
release.

## 1. Language and compiler architecture

The [language contract](SPEC.md) defines scalar i64, f64 and bool values,
fixed-shape arrays, typed functions, control flow, checked indexing,
observable traps and ordered floating-point arithmetic. Mutable
array parameters borrow storage; ordinary local arrays have scoped
ownership. The language does not provide general pointer arithmetic,
array slices or external asynchronous tasks.

The compiler lexes source into located tokens, builds an AST, and
type-checks names, expressions and array shapes. The baseline runs
handwritten AST folding and dead-code elimination, constructs LLVM IR
directly, verifies it, invokes LLVM's configured optimization pipeline,
and emits a native object and optionally links it against a C runtime.
The [optimization inventory](OPTIMIZATIONS.md) distinguishes these Axiom
passes from LLVM transformations such as instruction simplification,
mem2reg, vectorization and target code generation.

The opt-in route inserts a [typed graph](IR.md) between semantic checking
and LLVM lowering. Typed operations carry source coordinates, block
terminators encode explicit transfers, and immutable values coexist
with named mutable scalar slots and array references. The verifier
checks type and use boundaries, dominance, targets, joins, back edges
and array lifetimes. It is run before graph transformations and again
afterward. A source expression is not itself a native instruction;
the separate graph is an explicit, inspectable contract between the
frontend and backend.

The original path remains available and is compared against a separately
built accepted revision. The [native executable digest inventory](../metrics/verification/native-binaries.sha256)
contains 48 benchmark/mode outputs, not 48 distinct benchmark workloads.
Byte agreement is useful evidence of preservation on the recorded
machine, but not a proof of all possible programs.

## 2. Scalar analysis and correctness

For a basic block B, backward scalar liveness computes the union of
successor live-in sets as live-out. Walking instructions backward adds
a slot on a load and removes it on a store or definition. The
[liveness implementation](../src/ir/liveness.cpp) starts with empty
sets and requeues predecessors when a fact changes. The fixed point
allows an unread scalar store to be removed; computation feeding
that store is not automatically removed because it may trap or have
observable side effects.

[Constant propagation](../src/ir/constants.cpp) moves forward with
exact known scalar facts. At control-flow joins, a value is kept
only when incoming facts agree; an unknown or conflicting value is
not assumed constant. The facts distinguish a loaded snapshot from
the mutable slot it came from. Literal spelling is conservative:
negative and positive floating zero are not merged using host equality.
Facts that cannot be read along successor paths are dropped to bound
analysis work. The graph's own verifier constrains replacements.

A comparison of four scalar test programs found that the two optional
graph passes sometimes cut pre-LLVM operations but did not change the
final LLVM O2 instruction counts in these fixtures. For example,
`constant_slots` went from two loads and three stores to one load and
one store, and LLVM O0 instructions from 24 to 21, while LLVM O2 remained
four instructions. In `dead_store`, O2 IR generation took a median
215.1 μs without either graph pass and 309.7 μs with both. These
[phase measurements](../metrics/RESULTS.md#scalar-constant-propagation)
are not native runtime comparisons or evidence of universal improvement.

### 2.1 Counted-range snapshots and observable effects

The [range regression](../tests/range_bounds.py) specifies the behavior of
an effectful lower bound followed by an effectful upper bound. Both are
evaluated once before the loop. Their values are retained as snapshots
even if the body overwrites the bindings or aliased storage from which the
bounds were calculated. The signed half-open condition also permits a
valid final increment at the maximum endpoint without incrementing past
it. Reevaluating an upper expression in the header would instead risk
repeating the call or changing the trip count.

The six independently checked programs cover two effectful calls, empty
and reversed ranges, bound snapshots with shadowed induction variables,
both signed extremes and a trap in either endpoint. Across the accepted
reference and six current native routes at O0/O3, all 84 exact
stdout/stderr/status observations matched the independent oracle. The
[raw record](../metrics/verification/range-bounds.json) pins both compiler
digests and the source generator, and the current release tests repeat
the current paths. The route repetitions do not add 84 distinct tests.

Correctness comparisons exercise direct and graph output, branch paths,
checked failures, ordered reductions, array ownership and independent
reference calculations. The [defect register](BUGS.md) describes
the actual fixed defects and regressions, including an ordered
floating-point reduction miscompile. A pass that improves timing while
changing a required result fails the evaluation.

## 3. Experimental numerical transformations

### 3.1 Array alias and vectorization

Baseline and graph lowering share the C runtime for ownership and bounds,
but the initial graph emitted less array alias information. On the first
paired graph experiment, matrix multiplication at extent 128 was 2.497×
the direct checked time; adding both scalar passes made the ratio 2.285×.
The comparison uses the same input and flags with a C++ checksum
reference; measurements for larger workloads and other kernels appear
in the [full graph table](../metrics/RESULTS.md#numerical-runtime-on-the-experimental-graph).

The [alias analysis](DESIGN.md) conservatively recovers disjoint borrowed
references only when closed-program call sites support the claim. A
repeated reference or uncertain multiple forwarded references invalidates
the assumption. The implementation leaves dependent calls valid rather
than promising LLVM that aliases do not exist. The [paired alias
measurements](../metrics/RESULTS.md#paired-alias-proof-runtime) include
adverse and favorable outcomes.

LLVM reported vectorization in eight of twelve hot loops in a no-inline
probe. Matrix multiplication, SAXPY and stencil were amenable to packed
operations; ordered dot, sum and maximum loops did not produce those
successful remarks. The [probe](../metrics/RESULTS.md#compilation)
describes a measured host and compiler, not an architecture-independent
guarantee. Axiom does not reclassify LLVM's vectorizer as a handwritten
pass.

### 3.2 Explicit scheduling and same-value initialization

The optional SLP and late-unroll switches configure **LLVM** passes, not
new Axiom implementations of vectorization or unrolling. The
[SLP study](../metrics/RESULTS.md#explicit-llvm-slp-comparison) checked
all output elements in 600 observations of the 15 boundary workloads.
For n=32, SLP/default graph median kernel time was 0.352×, but for n=8191
it was 1.052×. These pairs use the recorded toolchain and workload;
combining scheduling changes need not preserve a benefit.

A later Axiom-specific [same-value store proof](../src/ir/array_rse.cpp)
recognizes a narrow nonempty constant-bound loop writing a local rank-one
array at the exact induction index, when a preceding proof establishes
the same initialized value. Unknown intervening values, aliases, calls,
observable effects, signed-zero distinctions and unsupported control flow
cause refusal. Eliminating a store does not eliminate its checked index
operation. This is less aggressive than general memory SSA or alias
analysis, but makes the proof surface small and inspectable.

The [native and graph checks](../metrics/RESULTS.md#opt-in-same-value-local-array-store-elimination)
cover 41 source cases and 410 exact native comparisons. A [generated
counterexample cohort](../metrics/RESULTS.md#array-rse-generated-counterexamples-and-paired-timing)
adds six distinct complete programs covering 48 loop/mutation classes.
In the existing constant-initialization SAXPY control with a redundant
write to b, the optimization reduces static scalar additions from 208
to zero in the later LLVM module and increases vector additions from 16
to 64. The exact flag-off/on paired kernel median ratio was 0.534×,
but the runtime-knowledge counterpart had a per-round ratio range
0.229–3.029×. Identical-binary controls also varied. This motivates retaining
the proof as an explicit feature, not enabling an automatic profitability
policy from one shared host's timings. The pass cannot be combined with
experimental parallel workers. In the [stencil shape controls](../metrics/RESULTS.md#stencil-initialization-store-llvm-shape-controls),
LLVM O3 already erased one apparent benefit: one proven graph store
removal left identical LLVM IR. Static counts and graph removals are not
executed operation counts.

### 3.3 Cache tiling

Explicit matrix tiling was compared at partial and complete tile sizes
with the same checked or unchecked route and independent full-output
oracles. The [three-axis comparison](../metrics/RESULTS.md#explicit-matrix-tiling-experiment)
found all 28 median ratios greater than one (1.039–3.796×).
The loops preserved the reduction order, but the overhead of extra
loops and altered SIMD shape mattered. A follow-up kept the full-width
inner j loop and blocked only the i/k dimensions. The
[follow-up measurements](../metrics/RESULTS.md#full-width-inner-loop-experiment)
showed row/k ratios 0.732–1.014× across six graph settings, including
one regression. At 128/32 the three-axis kernel had no packed add/multiply
instructions in the static hot-function trace while row/k restored
eight-lane loop-vectorization remarks and packed arithmetic. This is
evidence about the emitted code, not a hardware cache-miss measurement
or an automatic tiling profitability policy.

### 3.4 Bounded parallel execution

The [runtime](../runtime/axiom_parallel.c) owns a bounded synchronous
team of at most 32 requested participants including the caller.
It partitions the half-open range using quotient and remainder without
overflow, publishes the callback and context under a mutex, waits
for the workers to finish, and destroys the team on normal exit.
Partial thread-setup failures roll back to a null serial handle
before any work begins. The API rejects overlapping or reentrant
dispatch on a live team. No user-level asynchronous semantics are
introduced.

A [verified graph legality check](../src/ir/parallel.cpp) establishes a
narrow canonical zero-to-constant counting loop, exact checked
same-index access inside the fixed shape, disjoint input/output
references, nontrapping arithmetic, and no escaping loop-defined
values. It rejects uncertain aliases, reductions, dynamic bounds,
shifted accesses and observable operations. The native lowering outlines
an eligible body into a private callback and passes stack-resident
reference context into the synchronous call. The original serial
route remains the default; `--parallel-workers N` requires `--via-ir`
and N=1 is serial. This is not general dependence analysis.

The standalone [runtime measurements](../metrics/RESULTS.md#creation-and-reused-numerical-dispatch)
separate setup, first dispatch, repeated work and teardown. The
[compiled Axiom comparison](../metrics/RESULTS.md#opt-in-compiled-independent-kernels)
times only the kernel call in source while checking every output per
trial. On the recorded pinned host, 1,024 elements took 81.428–282.235×
the serial median with 2–8 requested workers; at 1,000,000 elements
the ratios were 0.476/0.420/0.480× at 2/4/8. The four-requested-worker
median was 299.827 μs versus 713.578 μs serial, with visible dispersion.
Actual participant count after possible fallback was not instrumented
in the compiled experiment, so the comparison is by requested counts.
There is no universal threshold or monotonic scalability claim.


For a concrete trace, the [editable example](../examples/parallel.ax)
uses this fixed-shape assignment:

```text
for i in 0..17 {
    out[i] = a[i] + 2.0 * b[i];
}
```

The graph dump contains a header load, less-than condition and a
conditional terminator:

```text
bb1:
  %7: i64 = load %5 @2:9
  %8: bool = lt %7, %4 @2:9
  br %8, bb2, bb3 @2:9
```

The body checks each array index against its fixed shape, loads the
input elements, multiplies, adds, stores the computed value and
back-transfers to the header. The store is
`array_store %2, %10, %17 @3:9`. Selecting four requested workers
produces the internal callback and a synchronous
`ax_team_run` with range length 17; the ordered `total` function
does not outline. The [raw quick-start output](../metrics/verification/compiled-parallel-quickstart.log)
shows two dispatches (including initialization), one team creation
and one destruction, and matching edited example results. Start-up
is amortized across dispatches; the alternative of allocating a
team per loop avoids passing a hidden handle through all internal
functions but incurs setup cost per call. The implementation avoids
global mutable state and uses one synchronous owner.

The [native tests](../tests/parallel_codegen.py) compare complete
outputs, verify serial fallback after injected pthread creation failure,
exercise recursion, and compare checked traps. The
[instrumented race workloads](../metrics/verification/compiled-parallel-race)
explicitly mark compiler-emitted LLVM definitions for TSan, require
memory instrumentation inside the outlined callback, and compare
24,836 outputs across four runs. No diagnostics were recorded.
These tests are not verification of race freedom for arbitrary programs.

A [generated native differential](../metrics/verification/parallel-generated.jsonl)
adds 56 distinct source programs, each executed in five native modes.
Twenty candidates outlined and 36 dependent or unsupported kernels
remained serial in the inspected graph-route module. Multiple
output arrays, repeated writes, nonmultiple extents, heap-sized
arrays, same and forwarded aliases, dynamic bounds, ordered reductions
and six checked traps were compared with independent arithmetic and
diagnostic oracles. Unary-negated zero is compared byte-for-byte,
not normalized. The 280 native mode outcomes are not 280 distinct
programs or additional fuzz executions. [Method](DEVELOPMENT.md#generated-native-parallel-differential).

## 4. Evaluation methodology and baseline data

The [benchmark protocol](../bench/README.md) distinguishes checked
and explicitly unchecked optimization levels, uses paired kernel time
and process time, records flags, hosts, checksums, inputs and exit codes,
and retains distributions rather than one selected fastest observation.
Baseline timings compare the original compiler to equivalent C++,
scalar Python and NumPy. In the baseline, all twelve unchecked O3
Axiom/C++ ratios met 1.3× and the median was 0.940×; the measured
range was 0.499–1.127×. Python/Axiom speedups varied by workload.
These figures describe the baseline measured revision and host,
not the new graph and runtime. See [every case and raw trial](../metrics/RESULTS.md#kernel-timings).
The independent graph, SIMD, tiling and parallel experiments revisit
workloads and are not counted as additional multi-language baseline cases.

The [December 27 evidence snapshot](https://github.com/rasulshair/Axiom/blob/e4d887e9846d42019026072d693f732875878fb1/metrics/RESULTS.md)
records five local Clang/GCC release/debug and dedicated sanitizer
configurations, each passing 154 CTest groups; the coverage build also
passed 154 groups. Compiler source coverage was 96.14% lines and 91.39%
branches. Local ASan/UBSan used fatal diagnostics with leak detection
disabled. Separate standalone runtime coverage was 98.51% lines and
96.43% branches in its historical test; it is not combined with compiler
coverage. TSan tests are separate from the ASan build.

The [twelve archived fuzz campaigns](https://github.com/rasulshair/Axiom/blob/e4d887e9846d42019026072d693f732875878fb1/metrics/RESULTS.md#fuzz-campaigns)
total 22,272,264 executions, including repeated inputs, with no unique
crash artifacts recorded. The most recent focused frontend mutation run
used six counted-range inputs; seed initialization on the same
instrumented binary increased coverage from 670 to 679 libFuzzer
counters, and the 180-second configured run completed 1,318,787
executions. The [separate full corpus replay](../metrics/verification/range-fuzz-replay.json)
completed 1,215 executions that are explicitly excluded from the total,
as are seed initialization runs. Neither these counters nor mutation
runs imply additional distinct native tests or proof of compiler safety.
All counts describe actual recorded revisions, not a predicted future
release.

## 5. Reproduction and release decision

The [local playground](PLAYGROUND.md) lets a numerical programmer
or learner inspect exact graph, CFG, passes, LLVM and assembly and select
diagnostic locations. Real browser regressions cover multibyte diagnostic
ranges, EOF, off-screen source locations, bounded large-output viewing and
an explicit client-only source download. The fixed allowlist includes an
editable population-variance example. Its [independent rational oracle](../metrics/verification/variance-viewer-green.json)
checks mean 1000000000004 and population variance 5; editing the fourth
measurement yields 1000000000005 and 14. Direct and experimental O3
native execution of downloaded source occurs separately in the terminal.
No server-side save, native execution, service deployment or independent
adoption is claimed.

A practical local workflow after the README quick start is:

```sh
python3 -m playground.server --compiler build/quickstart/axc
```

Inspect the variance example in the loopback viewer, edit one reading,
inspect graph/LLVM output, click Download .ax, and run the downloaded
file with the local launcher. Source bytes are preserved; no browser
save occurs automatically. The viewer is a trusted-local inspection
tool, not a security sandbox.

From a clean supported toolchain, first run the [README](../README.md)
setup. Then verify:

```sh
cmake --preset release
cmake --build --preset release
ctest --preset release
python3 scripts/verify.py
bash scripts/coverage.sh
bash scripts/quality.sh
bash tests/reproduce.sh HEAD
./axiom parallel examples/parallel.ax
./axiom run examples/parallel.ax -O3 --via-ir --parallel-workers=4
```

The last command should print 20 and 204. The [benchmark guide](../bench/README.md)
identifies the exact baseline revisions and recording commands for each
separate performance experiment. Reproduction compares fresh
distributions, not exact timings; the report replay instead regenerates
reports byte-for-byte from the archived raw data. Fresh optional
[TSan](DEVELOPMENT.md#opt-in-compiled-parallel-verification) and
[browser workflows](DEVELOPMENT.md#local-inspection-playground-verification)
have separate commands and dependencies.

The [baseline release review](ACCEPTANCE.md) accepted the v1.0 compiler
source requirements, not a release artifact or version tag; the binary still reports 0.1.0. The extended tree still requires review of CI for its exact head,
permission to merge, and final supported-platform release reproduction.
Its scalar, array, parallel and viewer paths remain opt-in or separately
invoked. No standalone benchmark comparison warrants making an
experimental path the default.

| Extension | Evidence so far | Release constraint |
| --- | --- | --- |
| Baseline reproducibility and hardening | Accepted merged source, clean replay, ordering and defect regressions | Preserve direct path; no unverified tagged artifact |
| Typed IR and CFG | Verified graph, negative tests, direct/native comparisons | Opt-in until complete review |
| Data flow and graph passes | Liveness, constant facts, narrow initialization proof, counterexamples and phase measurements | No universal runtime advantage; RSE remains explicit and excludes parallel mode |
| SIMD and cache experiments | Tail/dependence tests, LLVM remarks, full matrix results, negative timings | Explicit source tiling only; no general cache or automatic tiling policy |
| Bounded workers and native callbacks | Setup rollback, exact partitioning, native outputs, actual TSan instrumentation and requested-worker measurements | Narrow proof; uninstrumented actual worker count in the compiled measurement; keep opt-in |
| Local tooling | Real browser/CLI checks, corrected diagnostic navigation, local download and editable numerical example | Local trusted source, not security-certified or independently adopted |
| Extended release evaluation | Reproducible working report with adverse results | More independent cases, clean release audit and permission/CI checks remain |

The longer-term [roadmap](ROADMAP.md#quality-goals) has explicit open
gaps. The [pinned measured summary](https://github.com/rasulshair/Axiom/blob/e4d887e9846d42019026072d693f732875878fb1/metrics/summary.json)
establishes the following snapshot, not completion of the extended
release:

| Quality target | Measured result | Assessment |
| --- | ---: | --- |
| At least 95% source line coverage | 96.14% (91.39% branches) | Meets the recorded source-scope goal |
| 1,000 distinct meaningful tests | 452 selected identities | Short of the conservative inventory target by 548 |
| 500 million cumulative fuzz executions | 22,272,264 | Short by 477,727,736; repeated inputs included, corpus replays excluded |
| At least 50 comparable benchmark cases | 54 | Meets the case-inventory target, not a speedup guarantee |

The comparable cases comprise 12 baseline, 15 SAXPY boundary and nine
each rectangular matrix-vector, ordered dot and stencil workloads. The
15 matched boundary remeasurements are not 15 additional workloads.
Eleven of the 15 direct unchecked boundary medians met the 1.3× C++
goal; the remaining four include short-loop regressions. The two-array
working-set experiment did not measure hardware cache misses or allocation
latency. This evidence update did not remeasure benchmark timings. The [inventory definition](DEVELOPMENT.md#distinct-test-identities)
excludes repeated configurations; line count is not an acceptance
criterion.

Remaining priorities are continued independent semantic comparisons,
targeted fuzzing at real risk, matched performance controls for short
kernels, and a clean supported-platform release audit. The direct
compiler's accepted source baseline is not a tagged release and the
extensions are not accepted merely because they have working prototypes.
This report is provisional and should be revised as evidence lands;
no final release or independent adoption is claimed.

An additional [paired schedule experiment](../metrics/RESULTS.md#explicit-llvm-unroll-scheduling-experiment)
on the same boundary cases distinguishes two LLVM unroll schedules from
Axiom's handwritten passes. The complete static code at length 32
shows packed versus scalar arithmetic, but its latency does not
improve with late unrolling. Other shapes improve or regress. This
negative result rules out a blanket scheduling change; it does not
identify a universal cause or profitability policy.

The [container control](../metrics/RESULTS.md#c-container-control-and-executable-code-size)
revisits the same shapes using both C++ vectors and automatic-duration
std::array objects. Around lengths 31–33 both C++ variants retain
packed arithmetic and have similar medians; the default Axiom path
remains slower. Thus the source-level choice of container alone does
not explain the short-loop result. Whole-executable text sizes and
the emitted length-32 LLVM IR and assembly are retained; no
allocation-latency or causal conclusion is claimed.

### Explicit SLP experiment

The [paired SLP evaluation](../metrics/RESULTS.md#explicit-llvm-slp-comparison)
controls LLVM's default and late unroll schedules while explicitly enabling
SLP. At length 32 the scalar instruction count in the timed region falls
from 216 to zero and the packed static count rises to 256, matching the
C++ reference. The median on this host was 0.352× default graph. Combining
SLP and late unroll did not produce the same gain. Length 31 remains slower
than C++ despite improvement over the graph. These are exact-output checked
observations on the same workloads, not new cases or an Axiom-authored
vectorization pass; no general automatic tuning policy follows from them.

### Transfer to rectangular matrix-vector accumulation

The [nine-shape cohort](../metrics/RESULTS.md#rectangular-matrix-vector-accumulation)
compares both row and column loop orders with the same row-major matrix
and increasing k arithmetic for each output. All eleven modes used an
independent full-output oracle; the NumPy library variant changes grouping
only on the exact integer-valued f64 inputs. Direct row medians all met
the 1.3× target in this cohort, but the large 33×31 advantage is not
a proven general optimization. SLP and loop order both depend on shape;
row SLP at 64×129 regressed 1.142× and column SLP at 33×31 regressed
1.558×, while row SLP at 64×127 measured 0.917×. The final cohort
uses ten measured Hyperfine runs and includes full host metadata, unlike
the earlier seven-run exploratory paired SAXPY study. This evidence extends
numerical coverage without choosing an automatic policy.

The independent [ordered floating-point checks](../metrics/RESULTS.md#ordered-rectangular-floating-point-correctness)
exercise the same arithmetic structure with six source variants and
exact signed-zero, order, separate rounding and exceptional-value
oracles. All 66 native observations matched, including accepted O0 and
experimental SLP with alternate schedules. NaN sign and payload are not
asserted. A deliberately reversed native reduction fails the oracle.

### Full-protocol SAXPY remeasurement

The [separate remeasurement](../metrics/RESULTS.md#full-protocol-saxpy-boundary-remeasurement)
closes the earlier timing-protocol gap for the same 15 workloads without
rewriting any historical record. All 60 repeated native binary digests
match. With ten measured runs per mode and complete host metadata, 11 of
15 direct unchecked medians again meet the target; lengths 31–33 remain
slower than the matched C++ reference. The pipeline and hardware-level
causes are still unsettled. At that checkpoint, all 36 unique comparable cases had
ten-run Hyperfine cohorts, but repeated trials and experimental flag
comparisons are not additional case identities.

### Repeated ordered dot products

The [new matched cohort](../metrics/RESULTS.md#repeated-ordered-dot-products)
examines nine lengths around 8, 32 and 128 with an input update before
each reduction. The exact binary64 integer oracle independently checks
the accumulated dot contributions and final input. All 990 warmup and
measured outputs and nine accepted-reference executions matched; all
nine direct unchecked binary digests match the accepted reference.
All nine direct unchecked kernel medians are within 1.3× the strict C++
median (0.907–1.010× in this cohort). In particular, at lengths 31–33
the dot workload does not reproduce the earlier SAXPY adverse ratios.
The n=32 SLP assembly has 24 packed multiply instructions and the
default graph assembly has none, yet their kernel medians are almost
identical (1.002× SLP/default). These outcomes argue against using
static packed instruction counts or a length threshold as a general
profitability rule. They are shared-host measurements, not hardware
counter evidence or a causal explanation of SAXPY.

### Repeated five-point stencils

The [matched stencil cohort](../metrics/RESULTS.md#repeated-five-point-stencils)
covers nine interior widths, 256 interior rows and ten steps. It
checks scaled exact binary64 outputs cell by cell, including fixed
nonzero halo values. All 990 warmup and measured outputs and nine
accepted-reference executions matched; all nine direct unchecked
binary digests matched the accepted compiler. Direct unchecked kernel
medians are 0.872–1.079× strict C++. At short widths 7–9, the opt-in
late-unroll mode has 0.145–0.214× the default graph medians. At width 8,
the default native path contains ten outlined step calls; the step body
contains 136 static gather and 32 static scatter instructions.
The none/late modes have no such instructions in their inlined timed
windows. By width 32 the measured graph variants use contiguous packed
operations and differences are much smaller. This comparison identifies
candidate code shapes for further investigation, not a causal
measurement or automatic scheduling policy. The inputs are exact
dyadic values; the separate precision-sensitive differential cohort
below addresses a different correctness question rather than adding
benchmark shapes.

### Precision-sensitive stencil differential

Six generated [programs](../metrics/RESULTS.md#precision-sensitive-stencil-differential-checks)
compare every cell after every step, including fixed boundaries,
cancellation, signed zeros, subnormals, infinities and NaN
classification. All 78 archived native observations passed across
direct and typed graph routes, explicit SLP and unroll combinations
and the accepted O0 reference. A reordered compiled stencil fails the
independent oracle. NaN sign and payload are not part of these
assertions. These small non-exact-input tests are independent of the
timed dyadic cohort and do not justify automatic optimization policy.


### Initialization sensitivity in repeated SAXPY

A [matched control](../metrics/RESULTS.md#saxpy-initialization-sensitivity-control)
varies compile-time knowledge while checking identical observed numerical
inputs on supported Linux. The runtime bias is derived from a pre-timing
monotonic clock guard and verified to equal zero. At length 32 the default
graph had a C++-relative median of 3.699× for constant initialization and
7.939× for the opaque setup; SLP-only was 1.280× and 1.000× respectively.
The length-31 result remained adverse even with SLP. The raw timer-window
IR retains scalar and vector operation counts, including memory operations;
these are not runtime hardware counter measurements. Very short grouped
measurements on one shared host do not establish general profitability.
This repeated-shape control is not counted as an extra benchmark workload,
and it motivates preserving optional schedules rather than choosing an
automatic rule.

### Restricted local-array store proof

A narrow graph pass removes a repeated element store after a canonical
constant counted initialization loop only when the prior value can be
proved identical. It preserves bounds checks and all operand computations.
The direct route remains the accepted reference. The [proof evaluation](../metrics/RESULTS.md#array-rse-generated-counterexamples-and-paired-timing)
includes changed values, clobbers, signed zero, dynamic bounds and independent
full numerical comparisons; [generated legality exploration](../metrics/RESULTS.md#fuzz-campaigns)
retains the exact source and sanitizer-instrumented binary provenance.

The [repeat-length sensitivity](../metrics/RESULTS.md#initialization-proof-repeat-length-sensitivity)
runs the same short-width inputs with 1,048,576 repetitions instead of 2,048.
For changed-binary constant-initialization controls the median paired
enabled/disabled ratio was 0.462–0.481; for runtime initialization repeating
b it was 0.251–0.277. Identical-binary medians ranged 1.008–1.074, and an
individual changed-binary pair had ratio 1.210. Static fadd shape improved
in the same five variants, but elapsed samples and identical-binary
variation preclude an unconditional policy. The results are from a single
pinned core on a shared host, not a portable claim or additional
benchmark identities.

### Optimized-level composition boundary (December 31)

The complete explicit pass combination previously compared at O3 was
also exercised at its minimum supported SLP level, O2. The
[serial composition record](../metrics/RESULTS.md#serial-composition-at-the-o2-slp-boundary)
checks exact native outputs and traps with RSE off/on; graph inspection
matches each bounds check by function, block, dimension and source
position. The [parallel composition record](../metrics/RESULTS.md#complete-parallel-composition-at-o2)
compares the accepted and current direct routes with the one- and
32-worker complete graph routes. The separate native TSan evidence
instruments eligible callback memory accesses and observes normal team
lifecycle and partial-setup synchronous fallback, including dependent
successive dispatches. These are correctness and lifecycle observations
using previously identified inputs, not new benchmark measurements or
proof of general race freedom. The accepted baseline, opt-in flags and
RSE/parallel mutual exclusion remain unchanged. The dated quality table
above remains a historical snapshot; current gaps are in
[status](STATUS.md) and the [generated results](../metrics/RESULTS.md).

### Recursion and synchronous worker reuse

Frame-local array lifetimes are observable across nested calls: an
outer frame's pre-recursion temporary must survive until its
post-recursion loop. The recursive check uses independently derived
exact output (including the inner-frame trap), checked native baseline
comparisons and actual generated callback instrumentation with a
test-only wrapper. Distinct pre/post callback identities yield a
descent-then-unwind trace; checking only static dispatch count cannot
distinguish that trace from a misordered execution. The same borrowed
team and null-team fallback are observed without changing the runtime.
[Results and evidence](../metrics/RESULTS.md#recursive-frame-ownership-and-worker-reuse).
No general race-freedom or recursive parallel speedup claim follows.

### Coverage-guided legality checking

A bounded structured generator exercises the parallel-loop legality
classifier after scalar graph transformations. It compares interpreted
local-array values, checked trap positions and ordered effects to an
independent source model and checks the actual reference sets on
eligible candidates. Separate valid call-site variants test whole-program
alias conservatism. [Campaign and replay](../metrics/RESULTS.md#fuzz-campaigns)
are separate from the native and race observations; no replay execution
is counted as an additional fuzz campaign.


### Read-only proof comparison in local tooling

An observed interpretation gap occurred when a mutable loop limit
became provable only after the explicitly selected scalar passes.
The CLI and local viewer now expose the verified pre-/post-pass
proof with the pass selection named, leaving native execution in the
terminal. [Same-binary browser records](../metrics/verification/parallel-viewer-green.json)
preserve the raw refusal, independently predicted bound, actual alias
refusal and edited checked-bound refusal. They do not show runtime
workers or claim independent adoption.

### Checked short-width composition and adverse O3 timing

The [matched checked/unchecked SAXPY experiment](../metrics/RESULTS.md#checked-short-width-serial-composition)
holds the source, in-process repeats and integer oracle constant across
O2/O3. All accepted/current direct executable and assembly pairs match.
On the recorded shared host, the direct O2 medians are close to the
C++ reference for the existing three short widths, while direct O3
medians are substantially worse on both the accepted and current
compiler. Static O3 scalar arithmetic is replaced by packed operations
under the complete explicit LLVM schedule, but the composition remains
slower than C++ in this control. O2 already has vector arithmetic and
the opt-in composition is not uniformly profitable. RSE on/off
differences include changed-binary regressions and variation in
identical-binary controls. The checked edited bound traps exactly at the
expected source index in every applicable route. Numerical equivalence
does not establish scheduling profitability or a general performance
claim; leave the experimental options explicit and investigate the O2
schedule separately. The [raw manifest and source-linked chunks](../metrics/verification/saxpy-checked-composition.json)
include all observations, flags, and full emitted LLVM/assembly.


### Isolating post-unroll cleanup

The [matched post-unroll study](../metrics/RESULTS.md#opt-in-post-unroll-cleanup)
compares the existing late composition to a separate opt-in
non-speculative LLVM LICM, MemorySSA EarlyCSE, DSE and InstCombine
sequence. The baseline comparison retains exact previous native artifact
hashes. The focal static checked O2 loop loses redundant packed
multiplies and stack operands without changing the packed-add count;
the full paired numerical timing observations, including adverse
individual samples, are archived. Short matched widths on one shared
host cannot establish general profitability. Evaluate long arrays,
ordered reductions, matrix and stencil kernels before any default
change. No new handwritten Axiom pass is claimed for this schedule.

The broader matched controls use the same published cleanup compiler and
the accepted reference for eight existing long-tail SAXPY, dot, rectangular
matrix-vector and halo stencil shapes. All 1,584 complete native outputs
across 144 configurations match independent numeric oracles. All 32
matched safety/shape/level cleanup median ratios are within 1.3 times C++
(0.849–1.244); however only 20 of 32 paired row medians favor cleanup over
the prior schedule, 29 include slower or equal individual pairs, and four
pairs have identical binary hashes. The width-33 dot and 33×31 matvec
show larger median reductions whereas stencil and long SAXPY generally
show much smaller or mixed changes. Shared-host timing dispersion and
identical-binary controls preclude a general profitability rule; the
schedule remains opt-in. Most importantly, cleanup/current-direct ratios
span 0.907–4.123× (19 of 32 slower); the 33×31 O3 matrix-vector case
is roughly four times slower than the direct compiler despite a smaller
time than the preceding late schedule. These are reused benchmark identities, not new
Hyperfine workloads. [Raw controls](../metrics/verification/late-cleanup-breadth.json)
and [method](../bench/README.md#broad-matched-post-unroll-cleanup-controls).

### Rectangular schedule sensitivity across recorded hosts

The [matched schedule and compile-cost study](../metrics/RESULTS.md#rectangular-matvec-schedule-and-compilation-cost)
reuses three rectangular inputs, preserves per-output accumulation order,
and interleaves repeated full compile/link observations separately from
native execution. The exact accepted/current direct binary pairs agree
within the new run. On the current AMD EPYC 9V45 host, default-unroll
direct, graph and graph/SLP retain packed arithmetic/gathers on 33×31 O3;
disabling normal unroll eliminates those textual operations, while late
unroll and non-speculative cleanup emit scalar arithmetic. Cleanup reduces
the checked timed region's scalar multiplies from 31 to 27 and lines using
stack-address syntax from 35 to 28 relative to late. These are static
counts, not executed instruction or cache-traffic measurements.

The previously adverse cleanup/direct ratios on the observed AMD EPYC
9V74 host (4.123× checked and 4.060× unchecked) reverse on the current
9V45 host (0.682× and 0.679×). The Axiom binaries and input/flag bindings
match, but the exposed CPU feature sets and native artifacts differ.
The shared hosts and native target selection prevent attributing the
reversal to one pass or one architectural feature. Both results must
remain in the evaluation. A fixed-ISA comparison and reproduction on
both host models are necessary before proposing a default. No new
workload identity or independent adoption is claimed.

### Same-host target controls

The [explicit-target follow-up](../metrics/RESULTS.md#explicit-target-rectangular-matvec-controls)
keeps the host, pin, compiler/runtime fingerprints and numerical
workload fixed and interleaves native and generic x86-64 plus AVX2
configurations. At 33×31 O3, cleanup/direct medians reverse from
0.675×/0.682× (native checked/unchecked) to 1.497×/1.499× (AVX2).
The reversed 31×33 shape behaves similarly (native 0.686×/0.703×,
AVX2 1.526×/1.567×). Direct's 33×31 O3 checked timed region contains
31 packed-add instructions for both targets, with 31 textual gathers
under native and none under explicit AVX2. This does not establish a
causal cost for gathers: the target changes the tuning model and
other backend decisions, and static textual counts are not dynamic
measurements. The explicit-target result also is not a reproduction on
the earlier 9V74 CPU. All configurations agree with the independent
numerical oracle. The portable policy remains unresolved; no default
change is warranted from these data.
