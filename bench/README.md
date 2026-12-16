# Benchmark protocol

Run `python3 bench/run_bench.py` after building the release preset. The driver specializes only the fixed extent in each .ax source. For each language, the same initialized data goes into the same operation. The six programs cover five families because sum and max have separate implementations. SAXPY uses f64 as specified by Axiom's array type.

The primary C++ baseline uses clang++-18 -std=c++20 -O3 -march=native. Both C++ and Axiom use i-k-j matrix multiplication and a ten-step double-buffered stencil. Both consume the result after stopping their internal monotonic timer. Python uses scalar loops. NumPy uses library operations, including BLAS for matmul. A separate Google Benchmark target samples the C++ kernels as a cross-check.

Hyperfine times complete processes with one warm-up followed by ten recorded runs. Each process also reports a kernel duration and a checksum. The runner checks every trial and rejects inconsistent checksums. Relative tolerance against C++ is 1e-9. Checksums cannot detect every possible permutation. The report distinguishes kernel timings from total process timings and compares single-thread medians. The saved stages ran on different pinned virtual cores of the same shared host, with other work running concurrently. Expect variability, especially on short kernels. Reproduce on an idle machine before drawing hardware-level conclusions.

Use `--stage native`, `--stage python`, `--stage numpy` and finally `--stage report` to run the stages separately. `--core N` selects an available logical core. Keep the same source revision and machine across stages. A full run takes considerable time because pure Python multiplies the largest matrices without BLAS.

For the Google Benchmark cross-check, configure the release preset with `-DAX_BENCH=ON`, rebuild it, then run `taskset -c 0 build/release/axiom_google --benchmark_out=metrics/google.json --benchmark_out_format=json`. Pick an available core. The standalone native comparison is the primary timing source. The packaged Google Benchmark library reported a debug build. Do not compare its separate measurements to the primary medians.

## Output initialization

The C++ reference constructs zero-initialized vectors before starting its timer. The initial Axiom matrix multiply and stencil benchmarks used zero-filled output from calloc. On Linux, some of that memory can stay unallocated until the first write. This can charge page allocation to one kernel while the other has already paid that cost during setup.

Both Axiom cases now write zeroes to their output before reading the clock. The loop bodies, order of arithmetic, ten stencil steps, checksums and compiler flags stay the same. The full process measurements include setup. The matrix and stencil cases were rerun for all native modes. The other native trials were unchanged. See [initial samples](../metrics/initial) for the original cases.

Run `scripts/first_touch.py --core 0` on Linux to probe the effect separately. The script builds a temporary diagnostic executable, reads per-process minor page faults around each kernel and checks all three outputs. It compares C++, implicit allocation and explicit preparation. The [observations](../metrics/first-touch.json) contain the raw fault counts. This instrumentation is absent from the timed executables. The diagnostic does not establish how much wall time each fault consumed.

The archived native results use the same virtual core across C++ and Axiom. Python and NumPy ran on separate virtual cores. The baseline trials, verification and other system activity overlapped. Treat the ratios as observations on this host. Kernel medians from this run cannot establish a universal speed guarantee.

## Validating saved trials

Before replacing either benchmark table, the report stage reads every expected trial and verifies the source digest for Axiom, native flags, a positive warmup, paired kernel and process times, successful process exits, statistics and agreement with the C++ checksum. The direct metrics collector independently compares the entire saved table with rows rebuilt from those samples. If validation fails, inspect the named trial and rerun the affected stage on the original configuration. Keep the raw files for diagnosis.

The [regression suite](../tests/benchmark_reports.py) changes copies of real samples in temporary directories. It checks that a bad trial leaves earlier tables intact and that the unchanged archive reproduces both tables byte for byte. Run it with `python3 tests/benchmark_reports.py`.

The generator also checks the recorded hyperfine command against each case, including the requested Python or NumPy implementation. A checksum alone cannot tell which implementation produced an equal value. CPU model, SIMD flags, operating system and tool versions must agree across the run. Each native measurement must use the same logical core as its C++ counterpart. Other stages may use different pinned cores. Matching metadata cannot prove physical machine identity or an idle host.
