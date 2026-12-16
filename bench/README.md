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

|Input|Axiom instructions off → on|LLVM O0 instructions off → on|LLVM O2 instructions off → on|Median O2 IR generation in µs off → on|
|---|---:|---:|---:|---:|
|[Dead stores](../tests/lit/ir/dead_store.ax)|32 → 29|32 → 29|4 → 4|293.8 → 281.3|
|[Liveness](../tests/lit/ir/liveness.ax)|40 → 39|44 → 43|2 → 2|281.1 → 301.5|
|[Loops](../tests/lit/ir/loops.ax)|104 → 103|112 → 111|8 → 8|282.9 → 300.0|
|[Mutable locals](../tests/lit/ir/state.ax)|48 → 48|48 → 48|6 → 6|294.3 → 336.0|

One pinned core ran one warmup per setting followed by six pairs, alternating which option ran first. Divide the median of `irgen_ns` by 1,000 for microseconds. That phase includes target initialization, lowering and initial LLVM verification. It does not isolate the time spent inside the pass. The raw records also include LLVM phase and full invocation times. The initial three-input run reproduced the instruction counts before adding the mutable-locals control. Only the four-input run is tabulated.

At O2 the paired LLVM module hashes matched in all four cases. The median IR generation time increased in three cases on this shared host. These small samples show no reason to enable the pass by default. This experiment measures compiler behavior. It adds no runtime benchmark cases.
