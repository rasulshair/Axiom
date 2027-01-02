# Benchmark protocol

Run `python3 bench/run_bench.py` after building the release preset. The driver specializes only the fixed extent in each .ax source. For each language, the same initialized data goes into the same operation. The six programs cover five families because sum and max have separate implementations. SAXPY uses f64 as specified by Axiom's array type.

The primary C++ baseline uses clang++-18 -std=c++20 -O3 -march=native. Both C++ and Axiom use i-k-j matrix multiplication and a ten-step double-buffered stencil. Both consume the result after stopping their internal monotonic timer. Python uses scalar loops. NumPy uses library operations, including BLAS for matmul. A separate Google Benchmark target samples the C++ kernels as a cross-check.

Hyperfine times complete processes with one warm-up followed by ten recorded runs. Each process also reports a kernel duration and a checksum. The runner checks every trial and rejects inconsistent checksums. Relative tolerance against C++ is 1e-9. Checksums cannot detect every possible permutation. The report distinguishes kernel timings from total process timings and compares single-thread medians. The saved stages ran on different pinned virtual cores of the same shared host, with other work running concurrently. Expect variability, especially on short kernels. Reproduce on an idle machine before drawing hardware-level conclusions.

Use `--stage native`, `--stage python`, `--stage numpy` and finally `--stage report` to run the stages separately. `--core N` selects an available logical core. Keep the same source revision and machine across stages. A full run takes considerable time because pure Python multiplies the largest matrices without BLAS.

For the Google Benchmark cross-check, configure the release preset with `-DAX_BENCH=ON`, rebuild it, then run `taskset -c 0 build/release/axiom_google --benchmark_out=metrics/google.json --benchmark_out_format=json`. Pick an available core. The standalone native comparison is the primary timing source. The packaged Google Benchmark library reported a debug build. Do not compare its separate measurements to the primary medians.

## Output initialization

The C++ reference constructs zero-initialized vectors before starting its timer. The initial Axiom matrix multiply and stencil benchmarks used zero-filled output from calloc. On Linux, some of that memory can stay unallocated until the first write. This can charge page allocation to one kernel while the other has already paid that cost during setup.

Both Axiom cases now write zeroes to their output before reading the clock. The loop bodies, order of arithmetic, ten stencil steps, checksums and compiler flags stay the same. The full process measurements include setup. The original comparison reran only the matrix and stencil cases for all native modes. The December 16 refresh covers the entire suite. See [initial samples](../metrics/initial) for the original cases.

Run `scripts/first_touch.py --core 0` on Linux to probe the effect separately. The script builds a temporary diagnostic executable, reads per-process minor page faults around each kernel and checks all three outputs. It compares C++, implicit allocation and explicit preparation. The [observations](../metrics/first-touch.json) contain the raw fault counts. This instrumentation is absent from the timed executables. The diagnostic does not establish how much wall time each fault consumed.

## Measured revisions

The December 16 runtime suite used [be9dd3e](https://github.com/rasulshair/Axiom/commit/be9dd3ef0eade286002769792f12b7bdd1f1f2fb) for all twelve cases. Clang 18.1.8 compiled the release preset. The [earlier trials](https://github.com/rasulshair/Axiom/tree/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/trials) remain available with their [original report](https://github.com/rasulshair/Axiom/blob/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/RESULTS.md). A new run of a case does not increase the case count.

The [compiler measurements](../metrics/ir.json) use [d454186](https://github.com/rasulshair/Axiom/commit/d4541867d9a0f8fd451122a5874f25a4da9414f2), which includes the empty output path fix. The following check recompiles each benchmark in all four Axiom modes using both builds. It stops on a byte difference. Both builds need the matching runtime next to each compiler, the same native CPU and a common linker. Run from this checkout after building the two revisions in separate directories.

```sh
python3 bench/compare_binaries.py ../be9dd3e/build/release/axc ../d454186/build/release/axc
```

All 48 pairs matched on this host. See the [executable digests](../metrics/verification/native-binaries.sha256). The digests document this comparison. Different linkers, library versions or CPU features can change them. Matching binaries do not establish equal wall times.

Axiom and C++ used logical CPU 6. Python and NumPy used logical CPU 3 in separate stages. The baseline trials, verification and other system activity overlapped. Treat the ratios as observations on this host. Kernel medians from this run cannot establish a universal speed guarantee.

## Validating saved trials

Before replacing either benchmark table, the report stage reads every expected trial and verifies the source digest for Axiom, native flags, a positive warmup, paired kernel and process times, successful process exits, statistics and agreement with the C++ checksum. The direct metrics collector independently compares the entire saved table with rows rebuilt from those samples. If validation fails, inspect the named trial and rerun the affected stage on the original configuration. Keep the raw files for diagnosis.

The [regression suite](../tests/benchmark_reports.py) changes copies of real samples in temporary directories. It checks that a bad trial leaves earlier tables intact and that the unchanged archive reproduces both tables byte for byte. Run it with `python3 tests/benchmark_reports.py`.

The generator also checks the recorded hyperfine command against each case, including the requested Python or NumPy implementation. A checksum alone cannot tell which implementation produced an equal value. CPU model, SIMD flags, operating system and tool versions must agree across the run. Each native measurement must use the same logical core as its C++ counterpart. Other stages may use different pinned cores. Matching metadata cannot prove physical machine identity or an idle host.

## Scalar dead store comparison

From the repository root with the release build and LLVM 18 tools available, run the [measurement script](../scripts/compare_dse.py).

```sh
python3 scripts/compare_dse.py > build/dead-stores.json
```

The [raw samples](../metrics/verification/dead-stores.json) record the compiler hash, source hashes, host and timings in nanoseconds. The experiment disables AST folding and dead-code elimination and uses `--via-ir` throughout. Compare the graph with and without `--ir-dse` and count the LLVM instructions at O0 and O2. For these fixtures each indented non-comment LLVM instruction occupies one line. Each module must assemble, and its hash must stay constant across repetitions. A slot initializer also emits a store in LLVM.

The [generated table](../metrics/RESULTS.md#experimental-scalar-graphs) compares the instruction counts and phase timing with the pass disabled and enabled. Run `python3 bench/run_bench.py --stage report` to rebuild it from the archived records.

One pinned core ran one warmup per setting followed by six pairs, alternating which option ran first. Divide the median of `irgen_ns` by 1,000 for microseconds. That phase includes target initialization, lowering and initial LLVM verification. It does not isolate the time spent inside the pass. The raw records also include LLVM phase and full invocation times. The initial three-input run reproduced the instruction counts before adding the mutable-locals control. Only the four-input run is tabulated.

At O2 the paired LLVM module hashes matched in all four cases. The median IR generation time increased in three cases on this shared host. These small samples show no reason to enable the pass by default. This experiment measures compiler behavior. It adds no runtime benchmark cases.

## Cross-block constant comparison

Run `python3 scripts/compare_constants.py` with the release compiler built.
The script holds the source and compiler fixed, records the compiler and source
hashes, pins a core and rotates the four combinations of scalar passes after
warming each one. AST folding and DCE are disabled in the measured native
compilations, and both LLVM O0 and O2 are captured. Compare the load count
and store count in the Axiom graph, the LLVM instruction count and the
recorded IR-generation timings. These are compile-time and structural
measurements. They do not add numerical runtime benchmark cases.

The [raw records](../metrics/verification/constant-phases.json) and the
[results table](../metrics/RESULTS.md#scalar-constant-propagation) report the
measured comparison. A reduction at O0 can disappear after LLVM promotes
scalar storage at O2. Check that distinction before claiming any benefit.

## Constant analysis scaling

The [generator](../scripts/compare_constant_scale.py) creates four sizes
of a function with sequential branches, repeated loads and one mutable
slot. Both branch arms write the same constant. The number of possible
future reads per block is small even when the function is large.

Build the recorded pre-change and candidate sources with the release
preset. Run:

```sh
python3 scripts/compare_constant_scale.py /path/to/baseline/axc build/release/axc \
  --cpu 0 > /tmp/constant-scale.json
```

Use a CPU allowed by the current affinity. Each size and setting gets one
warmup and five measured child processes in rotated order. The Linux
`wait4` result gives peak RSS in KiB. Wall time includes launch, parsing,
verification, analysis, textual graph output and process exit. Every
optimized graph must have the same SHA-256 with both implementations,
and raw candidate graphs provide a comparison without the pass. Keep
the [recorded samples](../metrics/verification/constant-scale.json),
CPU, compiler digests and source revision. Compare distributions rather
than expecting identical timings on another machine. This experiment
does not measure numerical kernel runtime or add runtime benchmark cases.

## Experimental graph runtime comparison

The array graph first supports all existing numerical examples and benchmark
kernels at [6e5126c](https://github.com/rasulshair/Axiom/commit/6e5126c616adaa7ad6ab090ed7248bd0aa9848a5).
Build that revision in a separate checkout. The current measurement driver
can be copied into its `bench/` directory, then run from the exact checkout
with the matching release binary and runtime:

```sh
python3 bench/compare_graph_runtime.py --core 0 > /tmp/graph-runtime.jsonl
```

Use an allowed logical CPU. The experiment uses the same twelve extents as the
initial suite and the same C++ algorithm. It runs O3 native direct and graph
lowering, the graph with both scalar passes, and each graph/direct setting
with bounds checked or explicitly unchecked. It warms each of seven modes
once, then rotates the seven modes across seven measured rounds on one pinned
core. Every sample records the native checksum, internal kernel time,
external process wall time, input digest, binary digest, order and flags.
The report rejects incomplete rounds, mismatching inputs, changed checksums
or binaries, and invalid timing. The [compressed archive](../metrics/verification/graph-runtime.jsonl.gz)
contains 84 warmups and 588 measured processes. The [generated table](../metrics/RESULTS.md#numerical-runtime-on-the-experimental-graph)
uses medians. The run took place on a shared AMD EPYC VM while independent
fuzz work was active; it is an observation, not an idle-hardware guarantee.

The initial graph has no array no-alias attributes or forced vectorization
hints, unlike direct lowering. Checked matrix multiplication at extent 128
was about 2.5 times slower in the raw graph path than direct lowering; the
unchecked ratio at that extent was about 1.9. The remaining data includes
both slower and faster observations, and the large matrix case is close to
parity. These measurements motivate examining alias information and emitted
assembly rather than enabling the graph path automatically. They do not
establish why the difference occurs. Repeated modes and samples do not add
benchmark cases.

## Paired graph alias comparison

Build the before compiler from e5a66d7 and the candidate with the graph alias
proof, using the same release toolchain. Run from the candidate checkout:

```sh
python3 bench/compare_graph_alias.py /path/before/build/release/axc build/release/axc --before-source /path/before --core 0 > /tmp/alias-runtime.jsonl
python3 scripts/compare_alias_codegen.py /path/before/build/release/axc build/release/axc > /tmp/alias-codegen.json
```

Choose an available CPU core. The paired protocol tests the same twelve shapes,
with five rotated measured rounds and one warmup per mode. The five modes are
independent C++, checked and unchecked graphs before/after the proof, with both
scalar passes enabled. All outputs must match C++. The raw source inventories
differ only in graph lowering. The code-generation inspection uses the same
compiler digests but disables inlining to isolate the kernel, preserves exact
kernel IR and assembly with hashes and full optimization remarks, and is not
a timing run. Ratios are shared-host observations, not a universal speedup.
The workload count remains twelve.

## Explicit matrix tiling

Generate an editable 3-by-3 matrix product with a partial final tile:

```sh
python3 bench/compare_tiling.py source --extent 3 --tile 2 --tiled > /tmp/tiled.ax
./axiom run /tmp/tiled.ax -O3 --via-ir --ir-cprop --ir-dse
./axiom ir /tmp/tiled.ax -O3 --via-ir --ir-cprop --ir-dse
```

The first printed value is a kernel duration (seconds, not a fixed expected
value). The next nine values in row-major order are `5 8 6 17 29 21 1 8 15`.
Omit `--tiled` to generate the untiled loop with identical inputs and output
shape. The `--pattern cancellation` option initializes the output to 3 and
uses large cancelling terms. The [regression suite](../tests/ir_tiling.py)
checks all printed elements against both a Python model and independent C++
i-j-k arithmetic. It exercises single-element matrices, tiles of width one,
partial tiles, exact multiples and a tile larger than the matrix. Deliberately
dropping a k contribution or reversing the reduction is rejected by the model.

Reproduce the paired timing experiment on an otherwise idle Linux host:

```sh
cmake --preset release
cmake --build --preset release
python3 bench/compare_tiling.py measure build/release/axc > /tmp/tiling-runtime.jsonl
```

The generator holds the original i-k-j operation order for each element and
clamps all three tile ends. Only the source loop structure changes. For each
of seven extent/tile settings, it compiles checked and unchecked direct and
opt-in graph variants at identical `-O3 -march=native --no-inline` settings;
the graph runs also enable both scalar passes. Each of eight modes executes
one warmup and eight measured samples, rotating order within each round.
The single-core C++ oracle independently computes every element using i-j-k
with contraction disabled; it is not a timed baseline. All timed processes
emit the complete matrix outside the timed interval. The runner validates its
binary64 digest, including the sign of zero. This extra output makes process
wall time inappropriate for comparison with the original checksum-only
suite. Wall time is retained only to audit internal timer validity.

The [raw data](../metrics/verification/tiling-runtime) records source,
compiler and executable identities, host, flags, rotation, output digests,
all warmups and raw samples. The recorded compiler was
[`ab7d4e0`](https://github.com/rasulshair/Axiom/commit/ab7d4e08e5207b39a27c9e05bc60cc21c2de5d7c).
The [report](../metrics/RESULTS.md#explicit-matrix-tiling-experiment) includes
all 28 paired medians and ranges. On the shared pinned host, every tiled
median was slower (1.039–3.796 times the untiled median); there is no measured
benefit here and the independent C++ reference is not a performance sample.
The experiment revisits three baseline extents and adds three nonmultiple
extents for the paired Axiom comparison, with two tile sizes at extent 128.
Changing tile size or route does not create a new workload. The original
12-case multi-language benchmark inventory is unchanged. See the
[design rationale](../docs/DESIGN.md#explicit-tiling-and-its-legality-boundary).

## Keeping the full-width inner loop

The [second experiment](row_blocks.py) compares untiled, three-axis tiling
and i/k blocking with no j tiling. This isolates a change to the inner trip
count without changing the increasing-k accumulation order. It uses the
same generator, initialized data, compiler and graph flags. The [native
regression](../tests/ir_row_blocks.py) covers the same five small shapes and
two input patterns, including cancellation and partial k blocks. The C++
reference agrees with the Python model and every route. The original
compiler and default source remain unchanged.

```sh
python3 bench/row_blocks.py build/release/axc > /tmp/row-blocks-raw.jsonl
```

To inspect an editable 3-by-3 partial row/k tile instead of running timings:

```sh
PYTHONPATH=bench python3 -c 'from row_blocks import row_source; print(row_source(3,2,"ordinary","row-k"),end="")' > /tmp/row-k.ax
./axiom run /tmp/row-k.ax -O3 --via-ir --ir-cprop --ir-dse
./axiom asm /tmp/row-k.ax -O3 --via-ir
```

The expected nine matrix entries are the same as the previous example,
following the duration line: `5 8 6 17 29 21 1 8 15`.

The runner emits the complete hot-kernel IR, optimization remarks and
assembly in the raw JSONL as well as the output-checked timings. The saved
[plaintext records](../metrics/verification/row-blocks-runtime) preserve
each timing sample, full remarks, the exact packed/scalar add and multiply
mnemonic sequence and digests of the complete emitted hot functions. This
projection is reproducible with `public_records` in the
[validator](../scripts/row_blocks_evidence.py); a raw compiler function can
be large. Static code counts do not represent dynamic instructions retired.
The six modes (three variants × checked/unchecked) use one warmup and six
rotated measurement rounds at each of three extents: 128, 259 and 515.
The [results](../metrics/RESULTS.md#full-width-inner-loop-experiment) retain
the full comparisons, including an adverse case. These are shared-host
observations; the test neither establishes a cache-miss mechanism nor
permits automatically tiling general borrowed arrays.

## Bounded runtime dispatch

This is a standalone C experiment, not an Axiom-language benchmark. It
builds the separate worker library and an elementwise numerical callback at
Clang 18 `-O3 -ffp-contract=off`. On Linux, the harness uses up to eight
available logical CPUs as a common affinity mask, inherited by every worker.
It records the actual mask, reported topology, CPU flags, RAM and compiler
version. Run on an otherwise quiet machine:

```sh
python3 bench/measure_parallel.py /tmp/parallel-dispatch.jsonl
```

The output file must not already exist. Each process initializes two
arrays, separately measures team creation, the first dispatch, five reused
dispatches, and destruction; printing, allocation and elementwise checking
are outside these timers. The first dispatch can include the cost of threads
actually reaching their wait loops. Every result is checked against the
independent expected value, then replaced by a negative sentinel. A Python
periodic checksum provides a second check. An unexpected setup fallback
invalidates the requested worker-count measurement. The known-small and
million-element extents expose overhead and available parallel work; four
process rounds rotate the worker counts. The serial version uses the same
callback but no team allocation or synchronization.

The [record](../metrics/verification/parallel-dispatch.jsonl) is a single
shared-host experiment, not a throughput guarantee. The [report](../metrics/RESULTS.md#creation-and-reused-numerical-dispatch)
retains setup, first dispatch, steady-state min/median/max and teardown.
A speed benefit for a reused team does not establish one-shot benefit,
automatic profitability or language-level legality. The numerical workload
does not change the baseline benchmark inventory. See the
[standalone runtime design](../docs/DESIGN.md#bounded-worker-team-prototype).

## Compiled parallel kernels

The [compiled benchmark](measure_compiled_parallel.py) generates a
one-dimensional source function computing `out[i] = a[i]+2.0*b[i]`.
It compiles all requested worker counts using the same graph, O3 and
no-inline flags. It checks that the outlined call occurs only for the
multi-worker path. Build the release compiler with its matching runtime,
then run with new output and raw-output paths:

```sh
python3 bench/measure_compiled_parallel.py build/release/axc /tmp/compiled-parallel.jsonl /tmp/compiled-parallel-raw
```

The experiment uses 1,024 and 1,000,000 elements, up to eight pinned
logical CPUs, four rotated process rounds, one first and five reused
calls per process. Timing brackets only the kernel call in Axiom source;
allocation, team setup, output reset and verification are excluded.
All elements are checked after every timed call, and the final printed
vector must match an independent periodic oracle. The collector saves
each actual stdout and stores its hash plus the actual timing lines in
the [public structured records](../metrics/verification/compiled-parallel.jsonl).
The report validator reconstructs and hashes the expected output bytes,
checks each raw time and verified checksum, and requires all observations.
Actual thread count after possible serial fallback is not instrumented;
table labels describe requested counts. First dispatch includes any
remaining worker wakeup. No additional multi-language benchmark cases
are counted. [Results](../metrics/RESULTS.md#opt-in-compiled-independent-kernels).

## Matched repeated SAXPY boundary workloads

The separate December 19 cohort measures a repeated update
`b[i] = 3*a[i] + b[i]` with signed, exactly representable f64 inputs.
It tests lengths immediately below, at and above 8 and 32 (SIMD tails
and short loops), 2048 (32 KiB total for two arrays), 8192 (64 KiB
per-array allocation boundary), and 32768 (512 KiB total working set).
These are controlled working-set sizes, not measured cache-capacity
or cache-miss thresholds. All three sizes in a triplet use the same
number of repetitions. Mutating the output on each repetition prevents
discarding the work as identical stores. C++ uses compile-time extents,
the same arithmetic order, `-O3 -march=native -ffp-contract=off`;
Axiom uses the direct checked/unchecked and opt-in graph unchecked
routes. Scalar Python uses lists of floats and NumPy uses float64 arrays
with preallocated scratch storage for separate multiplication and
addition. NumPy therefore moves additional data. There is no claim of
identical allocation mechanisms or generated instructions.

The closed-form integer oracle independently computes each final
element. Output comparison is exact and checks all elements after
every process, including warmups and the untimed correctness run on
the accepted v1.0 compiler. All timed children use the same logical
CPU and single-thread library environment variables. Each shape has
one warmup and seven measured rotated rounds per mode. Initialization
and output are outside kernel time. Process time includes startup,
initialization and output, so it is not a kernel-only measure.
Small triplets time many updates rather than a single call, and may
expose timer resolution, loop overhead or unrolling effects. The
archived raw record pins the compiler/reference, sources, flags,
machine, times and complete output hashes. Replay reconstructs the
expected stdout from each raw timing line and every output value.
Repeated modes and trials never add new cases.

Generate an editable nine-element case and inspect or execute it:

```sh
python3 bench/boundary_bench.py source 9 2 > /tmp/boundary.ax
./axiom run /tmp/boundary.ax -O3 --via-ir --ir-cprop --ir-dse
./axiom asm /tmp/boundary.ax -O3
```

The first printed number is the measured duration in seconds. The
nine subsequent elements are `-20 -13 -6 1 8 10 17 -18 -11`.

Build the accepted revision in a separate worktree at
`d0daefdde1502682b19a494c4e697a227745a6b8` and the measured development
revision (see the record). With Clang 18, Python and NumPy installed,
choose an available logical CPU and run:

```sh
python3 bench/boundary_bench.py record --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --core 0 \
  --output /tmp/boundary-bench.json
python3 tests/boundary_checks.py
```

Record to a fresh location. The tests replay the tracked evidence
without needing NumPy and reject missing cases, changed outputs,
bad timing, reordered samples, wrong flags and failed processes.
Fresh timings are expected to vary. The initial twelve-case baseline
and its target evaluation remain unchanged; the new cohort has its
own table in [results](../metrics/RESULTS.md#matched-repeated-saxpy-boundary-workloads).

## Full-protocol SAXPY boundary remeasurement

The earlier paired seven-run study is exploratory, because the specification
requires ten Hyperfine runs and complete host provenance. The separate
[remeasurement](../metrics/verification/boundary-hyperfine.json) uses the same
15 shapes and six modes, one warmup and ten timed process runs/mode, a common
capture wrapper and a pinned core. Mode order is rotated by shape. Every
output is checked in full; per-iteration output hashes and raw timing samples
are saved, together with visible CPU count, RAM, OS, SIMD, LLVM and thread
settings. Kernel intervals exclude setup/output, while process timings include
the capture wrapper. All 60 native binaries matched the earlier measurements.
The old archive remains unchanged; these are not 15 additional cases.

```sh
python3 bench/boundary_hyperfine.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --output /tmp/boundary-hyperfine.json
python3 tests/boundary_hyperfine_checks.py
```

Install Hyperfine and NumPy before running. Keep other workloads off the
measurement core and use an idle host for cross-machine comparisons.
[Results](../metrics/RESULTS.md#full-protocol-saxpy-boundary-remeasurement).

## Explicit LLVM unroll scheduling

The same 15 boundary workloads can be compared in five matched modes:
C++, direct unchecked, default graph unchecked, and two explicit graph
unroll schedules. `none` disables ordinary LLVM loop unrolling; `late`
also runs LLVM's unroll pass after the default optimization pipeline.
The controls apply only to optimized graph native compilation; they
never select a default based on extent. In particular, some short
arrays become much slower even though another shape benefits.

```sh
python3 bench/boundary_bench.py source 33 2048 > /tmp/loop.ax
./axiom run /tmp/loop.ax -O3 --via-ir --ir-cprop --ir-dse --ir-unroll=late
./axiom asm /tmp/loop.ax -O3 --via-ir --ir-unroll=none
python3 bench/unroll_bench.py --compiler build/release/axc --output /tmp/unroll-bench.json
```

The launcher uses checked execution. The recorder uses unchecked
compilation, with the same explicitly specified flags for all paired
graph modes and one pinned CPU. Each full output must match the
independent oracle. The [archive](../metrics/verification/unroll-bench.json)
records the binary/source hashes, individual raw timing lines,
and complete assembly and optimized LLVM IR for length 32. The
[replay](../scripts/unroll_evidence.py) extracts static scalar and packed
adds between timer calls. Compare the observed distributions in
[the results](../metrics/RESULTS.md#explicit-llvm-unroll-scheduling-experiment)
rather than assuming packed adds always improve execution. Neither
alternative is a new Axiom optimization pass.

## C++ container control and executable code size

The [original C++ source](cpp/boundary_saxpy.cpp) uses vectors. The
[automatic-duration control](cpp/boundary_array_saxpy.cpp) uses
`std::array<double, EXTENT>` objects with the same initialization,
arithmetic and output, under identical compile flags. LLVM may
eliminate or transform storage, so this is not a direct measurement
of allocation latency. Both exclude initialization and output from
the kernel timer.

```sh
python3 bench/storage_bench.py --compiler build/release/axc --output /tmp/storage-bench.json
```

The five paired modes revisit the exact same 15 shapes. The recorder
retains every complete-output digest, raw timing and wall time, the
GNU `size -A` report for each emitted executable, and full LLVM IR
and assembly for the length-32 case. The [validator](../scripts/storage_evidence.py)
recomputes .text size, static arithmetic counts and timing medians.
The [report](../metrics/RESULTS.md#c-container-control-and-executable-code-size)
compares the shape-dependent results without adding distinct benchmark
cases. Whole executable text size is not hot-loop size; neither
packed instructions nor smaller text alone establishes a speedup.

## Explicit LLVM SLP comparison

The opt-in `--ir-slp` is evaluated separately from loop unroll scheduling
using the exact 15 prior repeated SAXPY inputs. The C++ reference and
three graph alternatives are supplemented by SLP with late unroll;
all inputs, independent full-output oracle, pinned single-core rotation,
seven measured rounds and one warmup are unchanged. SLP changes LLVM
pipeline tuning, not floating-point semantics, and no extra workloads
are counted. To make a new archive on your machine (not overwrite the
historical evidence):

```sh
cmake --preset release
cmake --build build/release
python3 bench/slp_bench.py --compiler build/release/axc --output /tmp/slp-new.json
python3 tests/slp_checks.py
```

The checks replay the checked-in archive. The new measurement archive
contains its own host, compiler and source digests, per-sample timing and
output hashes and actual length-32 IR and assembly. The report compares
three unchanged executable references against the preceding archive.
See [Results](../metrics/RESULTS.md#explicit-llvm-slp-comparison).

## Rectangular matrix-vector accumulation

Nine shapes cover short inner reductions around eight lanes, swapped odd
rectangular shapes, and matrix storage below/at/above 64 KiB. All modes
accumulate `y[i] += A[i,k] * x[k]` into the same initialized vector.
The row and column loop orders each preserve increasing k for every y[i]
and use the same row-major input storage. C++ uses strict FP contraction
settings, Axiom retains the language's ordered arithmetic, and Python
scalar follows row order. NumPy computes the library dot product into a
preallocated scratch vector before adding it to y. That different
arithmetic order is exactly equivalent for the selected bounded integer
f64 inputs, not in general. Output initialization and printing occur
outside the timer; every output is checked against an independent
integer oracle. Hyperfine takes one warmup and ten measured runs per
mode and shape, pinned to one logical core. Mode order rotates across
shapes; trials within a mode are grouped. A small shell capture wrapper
is included in the end-to-end timing, and writes distinct stdout/stderr
files using the Hyperfine iteration ID; the internal kernel timer does
not include that wrapper. The raw archive includes every exit, time and
validated output digest, CPU/core count, visible RAM, SIMD, OS and LLVM
version. A repeated shape with a different traversal or compiler
policy counts as one workload.

```sh
python3 bench/matvec_bench.py --compiler build/release/axc \
  --reference ../accepted/build/release/axc --output /tmp/matvec-new.json
python3 tests/matvec_checks.py
```

Build `../accepted` from the accepted [reference revision](../docs/ACCEPTANCE.md)
with matching runtime and toolchain. The runner rejects a wrong reference
revision. Record a new archive rather than overwrite the historical record.
The checks replay the tracked evidence. Full output hashes, host and
individual kernel/process timings are retained in the
[archive](../metrics/verification/matvec-bench.json); see the
[results](../metrics/RESULTS.md#rectangular-matrix-vector-accumulation).

## Repeated ordered dot products

The [dot cohort](dot_bench.py) adds nine vector lengths around 8, 32 and
128. It changes one input element per repetition so the same reduction
cannot simply be hoisted. The C++ and scalar Python implementations
accumulate in increasing index order. For the exact bounded integer-valued
binary64 inputs, the NumPy library dot is also comparable. The oracle uses
integer arithmetic and the analytic change in the dot product for each
input update, and verifies the accumulated total and every final input.
It rejects input ranges where the bound on intermediate values would no
longer guarantee exact integer representation.

Using the same built compiler and separate accepted-reference checkout
described above, choose an unused output path and run:

```sh
python3 bench/dot_bench.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --output /tmp/dot.json
python3 bench/dot_codegen.py --compiler build/release/axc \
  --output /tmp/dot-codegen.json
python3 tests/dot_checks.py
```

The saved [archive](../metrics/verification/dot-bench.json) has one
warmup and ten Hyperfine samples per mode and case, and one reference
execution per case. Both input changes and reductions are inside the
kernel timer. The process timer includes startup and capture. The
record compares direct checked/unchecked, graph checked/unchecked,
explicit SLP and alternate loop-unroll policies against C++ and Python.
No mode is selected automatically from these measurements.
The [assembly archive](../metrics/verification/dot-codegen.json)
retains the complete static native code for lengths 32 and 33.
Static arithmetic counts between the timer calls are not counts of
executed instructions or evidence of a causal speedup. The tests
replay both tracked archives, not arbitrary new files.

## Repeated five-point stencils

The [stencil cohort](stencil_bench.py) varies the interior width around
8, 32 and 128 with 256 interior rows, a fixed one-cell halo and ten steps.
It uses the original five-point kernel: four times the center plus the
four neighbors, multiplied by one eighth. Both buffers retain the same
nonzero, asymmetric boundary. Each input starts with integer magnitudes
at most six. The independent oracle evolves integer numerators over
powers of eight; convex weights bound their magnitudes by six times
the denominator. Thus the binary64 operations are exact for these
cases. It compares the scaled final field cell by cell, including the
halo and corners, against the accepted reference and every timed mode.

Use an unused archive path and the matching verified reference build:

```sh
python3 bench/stencil_bench.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --output /tmp/stencil.json
python3 bench/stencil_codegen.py --compiler build/release/axc \
  --output /tmp/stencil-codegen.json
python3 tests/stencil_checks.py
```

The [timing archive](../metrics/verification/stencil-bench.json) retains
the same ten-run Hyperfine protocol and rotated mode order. Only the ten
stencil steps are timed in the kernel measurement; setup and whole-field
printing affect process measurements. Actual allocation placement can
differ between fixed C++ arrays and Axiom above its heap threshold.
The [assembly archive](../metrics/verification/stencil-codegen.json)
retains the complete emitted native assembly for widths 8 and 32.
The static counts distinguish outlined calls from inlined timed loops;
they are not dynamic instruction counters or a proof of causation.
The tests replay both tracked archives. See [results](../metrics/RESULTS.md#repeated-five-point-stencils).

## SAXPY initialization sensitivity control

The same seven matched SAXPY workload sizes are run twice: constant bias and
runtime-dependent bias. The runtime variant reads the monotonic clock before
timing, using a guard whose result the compiler cannot assume. Every output
includes the bias marker; the independent oracle requires zero and all
expected numerical values. Thus the supported Linux execution observes the
same inputs in both variants, although the extra clock call changes setup
and whole-process timing. This is a controlled probe of compile-time
knowledge, not support for arbitrary numerical input.

```sh
python3 bench/saxpy_runtime_control.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --output /tmp/saxpy-runtime-control.json
python3 tests/saxpy_runtime_checks.py
```

Use a separate checkout of the accepted revision as in the existing benchmark
protocol. The runner alternates variant order by shape, rotates native mode
order, verifies every full output including the marker, and captures actual
Hyperfine results with one warmup and ten measured processes. The C++ mode
uses the same initialization and strict multiply/add flags. The archive
retains source hashes, host metadata, reference results, kernel and
wrapper-inclusive process samples. To split the recorded artifact into
the checked-in timing and compressed codegen files, use:

```sh
python3 - /tmp/saxpy-runtime-control.json <<'PY'
import gzip, json, pathlib, sys
data = json.loads(pathlib.Path(sys.argv[1]).read_text())
codegen = data.pop('codegen')
root = pathlib.Path('metrics/verification')
(root/'saxpy-runtime-control.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
(root/'saxpy-runtime-codegen.json.gz').write_bytes(gzip.compress(
    (json.dumps(codegen,separators=(',',':'))+'\n').encode(),mtime=0))
PY
```

Use fresh output paths and do not overwrite a previously reported cohort
unless intentionally recording a new one. The [raw codegen](../metrics/verification/saxpy-runtime-codegen.json.gz)
includes LLVM IR, assembly and remarks at lengths 32 and 2048. The static
textual window between timer calls is not a dynamic operation count or proof
of causal speedup. The [results](../metrics/RESULTS.md#saxpy-initialization-sensitivity-control)
show favorable and adverse results. These are repeated workload shapes, not
additional benchmark identities.


### Locate the short SAXPY regression

This study is not a new timing campaign. It uses the existing paired
initialization control at lengths 31, 32 and 33, both initialization
variants, and five native compiler options. Build the exact recorded
timing compiler revision `a6fb2163101d312d36cf51fc5c5e3414d471a0bc`
and the source-located compiler with Clang 18 on the matching supported
host. The runner verifies the baseline compiler SHA and requires an
identical runtime archive; different toolchains or host code generation
may require a new independent timing study rather than passing this
strict replay.

```sh
python3 bench/saxpy_location_study.py \
  --compiler /path/to/current/axc --baseline /path/to/timed/axc \
  --output /tmp/saxpy-source-locations.json.gz
python3 tests/saxpy_location_checks.py
```

The archive includes exact generated IR, assembly, source anchors and
numerical output for all 30 replayed native artifacts. The compiler's
reported source anchors distinguish initialization from ordered kernel
operations. Static module-wide counts supplement the textual timer-window
counts, which omit late-unroll blocks at some lengths; neither is an
executed instruction profile. Do not infer profitability from source
remarks or static instruction counts alone.

### Logical length 31 with a physical padding lane

This control holds the existing length-31 SAXPY workload and repeat count
fixed. Compare three explicit sources: compact storage (31 elements, 31
updates), larger storage (32 elements, 31 updates), and one additional
active lane (32 elements, 32 updates). The extra input is the checked
bias, which is zero on the supported host, and the last output starts at
the finite nonzero sentinel 12345. All 31 logical outputs, the sentinel
and the bias must match a closed-form integer oracle. Constant and
runtime-opaque initialization are separate arms. This is not a general
floating-point padding transformation: signed zero, exceptions, aliasing
and extra bounds accesses may invalidate widening a user loop.

Compile matching fixed C++ arrays with contraction disabled, the direct
Axiom path, the opt-in graph and its SLP configuration. The accepted
compiler is independently built and executes each same-source control.
Generate a new record after other builds and verification stop:

```sh
python3 bench/saxpy_padding_study.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --core 0 \
  --output /tmp/saxpy-padding-control.json.gz
python3 tests/saxpy_padding_checks.py
```

Each fresh native process runs on the same available core; one warmup
round and ten recorded rounds interleave all arms and modes with
deterministic rotated/reversed order. The record retains full stdout,
stderr, status, elapsed kernel time, host process wall time, generated
LLVM/assembly, remarks, source/flags/compiler/runtime hashes and exact
order. These process measurements are not the previous Hyperfine
cohort and do not add benchmark identities. Module-wide instruction
counts are static, not a dynamic profile. Compare the three arms within
the same initialization variant, interpret sample spread, and do not
infer an automatic profitability policy.

### Isolate same-value initialization stores

Starting from the physical length-32 control, initialize all 32 elements
in the same loop. The existing formulas yield `a[31] = bias` and
`b[31] = -1`. A factorial control optionally repeats either assignment,
both or neither. Thus the logical length-31 outputs, natural final guard
and checked zero bias are identical across all eight sources. With the
accepted direct compiler, current direct compiler, graph, SLP, late and
SLP-late routes, compare complete native outputs. Capture typed graph
before and after Axiom scalar passes, O0 checked LLVM, and O3 native IR,
assembly and source remarks for each current route:

```sh
python3 bench/saxpy_store_study.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc \
  --output /tmp/saxpy-redundant-store.json.gz
python3 tests/saxpy_store_checks.py
```

The control records static module-wide counts; the elapsed field is
read solely to validate successful output, not compared as a performance
sample. The redundant stores are known same-value and in-bounds only for
these explicit local sources. Do not generalize them to arbitrary arrays,
aliasing, stores that might trap, or floating-point expressions with
observable differences. Compare the alternative late schedule without
changing any default.

### Explicit array RSE control

After building the experimental proof, compare it off/on with the same
eight short SAXPY programs. The runner requires all flag-off native
binaries to match the previous same-value-store cohort byte-for-byte.
Both samples must have complete correct output; inspect the graph, LLVM,
assembly and remarks. No timing claim is made.

```sh
python3 bench/saxpy_rse_study.py --compiler build/release/axc \
  --previous metrics/verification/saxpy-redundant-store.json.gz \
  --output /tmp/saxpy-array-rse.json.gz
python3 tests/array_rse_evidence_checks.py
```

This is a matched-host/toolchain protocol (including the earlier native
target selection), not a portable requirement for identical machine
code. Use the recorded compiler and reference revisions and a new output
path. The direct and graph-without-switch baselines remain unchanged.

### Paired array RSE timing

Use the exact compiler/runtime hashes from the preceding shape archive
on the same supported native target. Stop concurrent builds and local
verification before this short-kernel experiment. Choose a permitted
CPU and a fresh output path.

```sh
python3 bench/saxpy_rse_timing.py --compiler build/release/axc \
  --shape metrics/verification/saxpy-array-rse.json.gz \
  --core 0 --output /tmp/saxpy-array-rse-timing.json.gz
python3 tests/saxpy_rse_timing_checks.py
```

All sixteen timed executables must match the raw code-shape hashes. One
warmup and ten measured adjacent flag-off/on pairs per source, with balanced
orientation and rotated order, check the complete output in every process.
Report kernel and end-to-end process medians and retain every observation.
Identical-binary pairs measure host noise, not an optimization. The short
kernel and shared host do not establish a portable policy or new workload.

## Repeat-length sensitivity

The shorter paired control used 2,048 in-process kernel repetitions.
The [longer control](saxpy_rse_long.py) changes only that bound to
1,048,576. It retains the same eight existing inputs and explicit SLP
flag-off/on policy, runs the accepted compiler for the full numerical
oracle, and captures the recompiled binary hashes, LLVM IR, assembly and
every balanced adjacent timing pair. Run from the repository root with
the accepted compiler built at the revision in the specification:

```sh
python3 bench/saxpy_rse_long.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --core 0 \
  --output /tmp/saxpy-rse-long.json.gz
python3 tests/saxpy_rse_long_checks.py
```

Choose an available CPU and unused output path. The archived evidence
was collected with the same compiler/runtime hashes, CPU model, core and
LLVM version as the short control. The generated report validates the
recorded observations and retained code shape. A long repeat improves
timer resolution but does not remove shared-host scheduling variation.
Retain identical-binary controls, outliers and adverse pairs. This is a
repeat-count sensitivity analysis, not another Hyperfine workload identity
or an automatic policy.

## Observed compiled team lifecycle

The earlier [compiled kernel comparison](#compiled-parallel-kernels)
identified requested workers but could not distinguish successful team
construction from silent serial fallback. The [new recorder](measure_compiled_team.py)
reuses the same 1,024- and 1,000,000-element workloads and source oracle,
with explicit constant propagation, dead-store elimination, SLP and
late unroll on the graph route, plus no inlining. All modes have the
same flags except the requested worker count. It compiles actual object
files with the installed compiler and links the matching installed
runtime archives. The [test-only observer](cpp/compiled_team_observer.c)
wraps team create and destroy, checks the actual team size and normal
lifetime, and measures those two phases outside the source-level kernel
timer. It does not wrap dispatch or modify the compiler/runtime. A
request of one has no team or phase marker. Reject a requested parallel
sample if actual size differs, creation/destruction is missing, or the
team pointer differs. Every first and reused call checks every output
element, and the final full stdout is compared byte-for-byte.

Use the separately installed candidate with the [recorded install provenance](../metrics/verification/ubuntu-20261230-multi-dispatch-provenance.json).
For a fresh build, reproduce the separate pinned installation and genuine
provenance in a disposable checkout as described in
[dependent multi-dispatch verification](../docs/DEVELOPMENT.md#dependent-multi-dispatch-verification).
The recorder rejects an installed compiler or runtime whose digest does
not match that provenance; record a new dated cohort, not altered old
evidence. The production files in that worktree must match the pinned compiler
revision. The [published recorder checkpoint](https://github.com/rasulshair/Axiom/commit/48b19e23105ad3b31cc9264bafbb9ce3507c8e5a)
has the same compiler/runtime source as the recorded installation. If the
current compiler has changed, use that historical checkout for this protocol:

```sh
historical=$(mktemp -d)
git worktree add --detach "$historical" 48b19e23105ad3b31cc9264bafbb9ce3507c8e5a
cd "$historical"
```

The archive replay below still works on newer checkouts. A newly built
compiler may differ in binary digest even when the source matches; record
fresh genuine installation provenance for a new cohort in the disposable
worktree, never replace the archived public evidence. Then, on a quiet
local machine with at least two available logical CPUs and the supported
LLVM 18 toolchain:

```sh
scratch=$(mktemp -d)
python3 bench/measure_compiled_team.py /absolute/path/to/parallel-install/bin/axc \
  "$scratch/compiled-team.jsonl" "$scratch/compiled-team-raw"
python3 scripts/compiled_team_evidence.py "$scratch/compiled-team.jsonl" "$scratch/compiled-team-raw"
```

Use unused output paths. The recorder pins up to eight logical CPUs,
rotates worker counts over four process rounds and preserves each original
stdout (compressed), stderr, and emitted LLVM IR. The public
[structured](../metrics/verification/compiled-team.jsonl) and
[raw archive](../metrics/verification/compiled-team-raw.zip) can be replayed
without executing a benchmark:

```sh
python3 scripts/compiled_team_evidence.py metrics/verification/compiled-team.jsonl \
  metrics/verification/compiled-team-raw.zip
python3 tests/compiled_team_evidence_checks.py
```

[Results](../metrics/RESULTS.md#compiled-worker-counts-and-observed-setupteardown)
report phase medians and full ranges. The first source call may include
workers reaching their wait loops. Setup/destruction observations include
the real runtime call and clock overhead, but no per-dispatch observer
inside the source timer. Actual team size is not active thread occupancy.
The host is shared, and full sample dispersion remains visible; there is
no automatic threshold or general speedup claim. This is a separate
explicit-pass cohort, not a direct comparison to earlier measurements
with different flags or a new comparable workload count.

## Checked short-width serial composition

The earlier long-repeat control isolated one width with unchecked SLP.
Repeat the existing 31/32/33 short widths, with the same independent
integer oracle and runtime-dependent bias. A natural initialization and
an otherwise identical source with one redundant final b store are two
controls, not new distinct comparable workload identities. The
1,048,576 in-process repeats reduce the relative timer resolution cost.
Every full output vector and the bias marker must match.

At each of O2 and O3, compare the accepted direct compiler, current
direct compiler, scalar graph (cprop/DSE), explicit SLP plus late LLVM
unroll composition, and the same composition with array-RSE enabled.
Run each in checked and unchecked mode with the same source. Match C++
at the corresponding optimization level and disable FP contraction; the
C++ vector subscript has no explicit Axiom-style bounds trap, so it is
a numerical/time reference, not a safety-equivalent checked compiler.
No unsafe native trap program is ever run unchecked.

Each checked route separately compiles an edited source whose kernel
upper bound is one beyond the fixed array. It must exit 2, preserve the
preceding print and report the exact indexed source location. No
unchecked counterexample is executed. Record source, compiler and
runtime hashes, pinned logical CPU, LLVM/toolchain and all flags; use
one warmup and ten measured whole-process observations per mode.
Rotate and reverse the source/configuration order within each round.
Kernel times come from the program's two clock reads; process wall
times include launch/capture. Pair the same round for an observed RSE
on/off ratio; report the full range and distinguish identical native
binary controls. Do not discard outliers or infer causality from
static whole-module LLVM counts. A shared host is not an isolated
performance laboratory, and these are interleaved native samples,
not an additional Hyperfine cohort.

```sh
python3 bench/saxpy_checked_composition.py --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc --core 0 \
  --output /tmp/saxpy-checked-composition.json.gz
python3 scripts/saxpy_checked_archive.py /tmp/saxpy-checked-composition.json.gz \
  /tmp/saxpy-checked-composition.json
python3 tests/saxpy_checked_evidence_checks.py
```

The [archived manifest](../metrics/verification/saxpy-checked-composition.json)
and its named UTF-8 chunks retain every actual output, elapsed time,
binary digest, checked trap, and complete emitted LLVM/assembly.
The partition deduplicates identical code artifacts within each case,
validates each chunk and reconstructs the exact complete raw JSON
digest. It changes no observation. The report replay validates before
aggregating and rejects missing cases, wrong flags, samples, traps or
code shapes. The experiment does not enable an optimization by default.


## Opt-in post-unroll cleanup

A separate matched comparison of the original late schedule and
`late-clean` preserves the exact previous direct, graph, none, late
and late+RSE IR, assembly and executable hashes across all widths,
initializations, levels and safety cohorts. It uses the same inputs,
round count, pinned core, per-round rotation, oracle and checked trap
controls as the [checked short-width study](#checked-short-width-serial-composition).
The prior compiler must be built from the verified study revision
`d19972b32bbec8cbf02f45ddb3290ed58f4fdefd`, using LLVM 18. Use the
new compiler built from a revision containing the opt-in policy and the
same runtime. Do not run competing tests or timing programs.

```sh
python3 bench/saxpy_late_cleanup.py --compiler build/release/axc \
  --baseline /path/to/verified-prior/build/release/axc --core 0 \
  --output /tmp/late-cleanup-new.json.gz
```

Select an available logical CPU; the pinned recorded core is in the
[archive index](../metrics/verification/saxpy-late-cleanup.json). Actual
full stdout/diagnostics, kernel and process times, compiler/runner/source
hashes, every emitted IR/assembly/executable digest and the focal
width-32 O2 checked raw LLVM/assembly are retained in separate named
JSON chunks. The archive is reconstructed by
`scripts/saxpy_late_cleanup_evidence.py`, preserving its canonical
uncompressed JSON digest; the original raw compressed record can also
be retained privately. The new study is not a distinct Hyperfine cohort
and timing repetitions are not new test or fuzz identities.

## Broad matched post-unroll cleanup controls

Repeat the comparison on existing long-tail SAXPY (2049 and 8193),
ordered dot (33 and 129), rectangular matvec (33×31 and 64×129) and
halo stencil (33 and 129 interior columns). Each shape uses its existing
source generator, repetition count and independent full-output oracle.
Compile C++ with the corresponding defines, `-ffp-contract=off`,
matching O2/O3 and native target; compare accepted direct, current
direct, late and late-clean with checked and unchecked cohorts separate.
One full warmup round and ten measured rounds rotate and alternate case
and mode order. Pin every executable to the same available logical CPU,
do not time during another workload, and retain all individual samples.

Build the [accepted reference](https://github.com/rasulshair/Axiom/commit/d0daefd)
and [published cleanup revision](https://github.com/rasulshair/Axiom/commit/1136c0d2c10a1b1102fa1c567a3c7d043acd94f9)
separately with LLVM 18. Run the follow-up benchmark from this checkout:

```sh
python3 bench/late_cleanup_breadth.py --compiler /path/to/cleanup/build/release/axc \
  --reference /path/to/accepted/build/release/axc --core 0 \
  --output /tmp/late-cleanup-breadth-new.json.gz
python3 scripts/late_cleanup_breadth_evidence.py \
  /tmp/late-cleanup-breadth-new.json.gz /tmp/late-cleanup-breadth-new.json
python3 tests/late_cleanup_breadth_checks.py
```

Use a logical CPU available in the current affinity mask. Capture exact
compiler/runtime/source hashes, output hashes, assembly/LLVM/executable
fingerprints, command flags, actual elapsed lines and original complete
numerical suffixes (identical per shape, checked on every process).
Named UTF-8 chunks reconstruct the complete archive and retain every
observation, including unfavorable samples. The aggregate validator
ties the recorded tool digests to previous published evidence. A new
measurement is a separate archive, not a replacement for that evidence.
No claims of new comparable benchmark identities or fuzz executions;
a favorable microbenchmark cannot justify general default selection.

### Rectangular matvec schedule controls

The `33×31` O3 row-major reduction was adverse compared with the
preserved direct compiler despite a favorable ratio against C++.
The [schedule runner](matvec_schedule.py) reuses that shape, the reversed
`31×33` shape, and the `64×129` storage-boundary control. It keeps the
per-output accumulation in increasing column order, checks each full
numerical suffix against the independent integer oracle, and compares
accepted/direct, graph, explicit SLP, SLP without unrolling, late unroll,
and late-clean schedules separately at O2 and O3 with and without bounds
checks. C++ is compiled once per shape/optimization level in each round
using matched row-major order and disabled FP contraction.

From a local release build and a separately built accepted reference
checkout (see [measured revisions](#measured-revisions)):

```sh
python3 bench/matvec_schedule.py \
  --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc \
  --core 0 --output /tmp/axiom-matvec-schedule
```

Choose an available CPU and new output directory. Do not run other
local builds/tests concurrently with measurement. The host is shared;
a CPU pin is not an isolation guarantee. The runner records exact
compiler/runtime, source, emitted LLVM/assembly and executable hashes.
It checks that remarks do not alter LLVM, and that every repeated build
of each configuration emits the same binary fingerprint. A fresh output
path is linked for every build. Each configuration receives one warmup
and ten measured full compile/link observations in rotating, alternating
order; then the native binaries execute in a separate phase with the
same order. Compile/link wall time includes launch, code generation and
linking; native kernel time comes from `clock()`, not process time.

Raw output retains timing lines and every numerical value, build
observations, remarks and the static assembly between the two clock
calls. Full LLVM/assembly are in the runner's `artifacts/` directory;
complete rounds are independently checkpointed. The public manifest
and its six content-addressed cohorts are checked by the
[schedule evidence validator](../scripts/matvec_schedule_evidence.py)
and [corruption tests](../tests/matvec_schedule_evidence_checks.py).

To cross-check the six public cohorts against complete emitted artifacts
and the independently retained round checkpoints from your own run:

```sh
PYTHONPATH=bench python3 scripts/matvec_schedule_evidence.py /tmp/axiom-matvec-schedule
```

The archived-study validator binds the recorded compiler binaries to the
earlier published cleanup study. A rebuild with different binary hashes
is a fresh observation, not a replacement for these measurements.

Static instruction counts describe textual emitted instructions, not
dynamic execution: a call may move work outside the clock-delimited
region. These comparisons isolate schedule settings, not the runtime cost
of any individual pass. No new benchmark identity is counted and no
default, floating-point contract or safety mode is changed.

### Explicit-target rectangular matvec controls

The [target controls](matvec_target_controls.py) compare native and
explicit AVX2 on the same pinned current CPU, using the existing 31×33
and 33×31 inputs and all previous schedule and safety controls at O2/O3.
Axiom uses generic x86-64 plus AVX2 (no native CPU selection); C++ uses
`-march=x86-64 -mavx2 -mno-avx512f`, with the same strict contraction
setting as the native controls. This changes target configuration, not
just one instruction or vector width, so it is not an isolated ISA
microbenchmark.

```sh
python3 bench/matvec_target_controls.py \
  --compiler build/release/axc \
  --reference /path/to/accepted/build/release/axc \
  --core 0 --output /tmp/axiom-matvec-target-controls
PYTHONPATH=bench python3 scripts/matvec_target_evidence.py /tmp/axiom-matvec-target-controls
```

Choose an available core and a fresh directory. The archive validator
binds to the recorded compiler and runtime hashes as in the preceding
schedule study. The 120 modes compile once before timing; one warmup and
ten rotating, interleaved native rounds compare the complete independent
numerical oracle. This protocol does not collect compile-cost data.
The raw artifact audit binds emitted LLVM (including remarks-invariance),
assembly, and each round by digest and exact content. An AVX2 textual
register guard rejects zmm/mask-register syntax; it is not a complete
ISA decoder. The 16 accepted/current direct LLVM, assembly and binary
triples must agree within each same-target cohort. Public raw chunks
retain exact outputs, all individual times and static timed-region
text. Reproduce on the earlier CPU model before making cross-host or
automatic profitability claims.
