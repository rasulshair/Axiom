# Axiom

Axiom compiles numerical loops and fixed-shape arrays to native x86-64 Linux executables. Change a loop, run it with bounds checks, then inspect the LLVM IR and assembly. The compiler is written in C++20 with LLVM 18 and is in development.

[Project status](docs/STATUS.md) · [Roadmap](docs/ROADMAP.md) · [Language specification](docs/SPEC.md) · [Grammar](docs/GRAMMAR.md) · [Development guide](docs/DEVELOPMENT.md) · [Verification results](metrics/RESULTS.md) · [Working technical report](docs/PAPER.md)

## Quick start

On x86-64 Ubuntu 24.04, install the build dependencies and run the [line-fitting example](examples/fit.ax).

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends ca-certificates git build-essential clang-18 llvm-18-dev cmake ninja-build
git clone https://github.com/rasulshair/Axiom.git
cd Axiom
./axiom run examples/fit.ax
```

The first run builds the compiler in `build/quickstart`. Later runs reuse that build. The launcher runs native code locally, so use programs you trust.

The example fits a straight line to five measurements. It prints three lines, `2` for the slope, `1` for the intercept and `11` for the predicted value at x = 5. Change `predict(samples, 5.0)` to `predict(samples, 6.0)` and run it again. The prediction becomes `13`. Replace the five sample values to fit your own equally spaced readings.

For a second numerical task, try the [population variance example](examples/variance.ax).
It computes a running mean and centered squared deviations (Welford's update)
instead of subtracting two large nearly equal squared values.

```sh
./axiom run examples/variance.ax
./axiom graph examples/variance.ax --ir-cprop
```

The two output lines are `1000000000004` (mean) and `5` (population
variance). Change the final reading from `1000000000007.0` to
`1000000000011.0`; the mean becomes `1000000000005` and the variance
becomes `14`. The [C++ reference](bench/cpp/variance_example_reference.cpp) independently
recomputes the variance using centered two-pass arithmetic. This is a
correctness example, not a speedup or general numerical error bound.

The [rectangular matrix-vector example](examples/matvec.ax) multiplies a 3×4 matrix by a four-element vector:

```bash
./axiom run examples/matvec.ax
./axiom run examples/matvec.ax -O3 --via-ir --ir-slp
./axiom asm examples/matvec.ax -O3 --via-ir --ir-slp
```

Expect `6`, `14`, and `22`. Change `x[1]` from `0.0` to `3.0` to get `12`, `32`, and `52`. The experimental SLP flag enables LLVM's vectorization pass for optimized graph code; it is not a language requirement or guaranteed speedup. Remove the flags to run the verified default backend.

To inspect a redundant numerical initialization, try the [calibration table](tests/lit/ir/initialize.ax):

```sh
./axiom graph tests/lit/ir/initialize.ax
./axiom graph tests/lit/ir/initialize.ax --ir-array-rse
./axiom run tests/lit/ir/initialize.ax --via-ir --ir-array-rse
```

Both graphs represent the same observable result, `64`. The explicitly
selected graph pass removes one repeated array store without removing
bounds checks. Copy the source and edit `coefficients[6] = 13.0` to
`14.0`: the graph retains the second store and execution prints `65`.
[See the proof and limitations](docs/IR.md#inspecting-redundant-initialization).

### Install locally (optional)

After the quick start, install into a dedicated directory you own. Choose an unused prefix and run the example from a scratch directory.

```bash
prefix="$HOME/.local/axiom-dev"
cmake --install build/quickstart --prefix "$prefix"
work=$(mktemp -d)
"$prefix/bin/axc" --version
"$prefix/bin/axc" "$prefix/share/axiom/examples/fit.ax" -O2 -o "$work/fit"
"$work/fit" | diff -u "$prefix/share/axiom/examples/fit.out" -
```

An empty diff means the output matches. Add `$prefix/bin` to your PATH to use `axc` outside the checkout. Keep `libaxiom_rt.a` next to `axc`. You can move the whole directory on the same machine. The compiler still needs LLVM 18 shared libraries and a working `cc` to link programs. To uninstall, remove the dedicated prefix and its PATH entry. The scratch directory contains only the compiled example.

### Inspect a program

```bash
./axiom check examples/fit.ax
./axiom ir examples/fit.ax -O0
./axiom asm examples/fit.ax -O3
```

After the first build, a successful `check` prints nothing when the build is up to date. To see a shape diagnostic, change only the declaration of `samples` from `[f64; 5]` to `[f64; 4]` and run `check` again. The compiler points to the call and reports `expected [f64; 5], got [f64; 4]`. Restore the original shape before running the program.

For a read-only look at why numerical loops are or are not candidates for parallel execution, run
`./axiom parallel examples/parallel.ax`. It does not generate parallel code.
To explicitly try the narrow experimental native path (default execution
remains serial):

```sh
./axiom run examples/parallel.ax -O3 --via-ir --parallel-workers=4
```

Expect `20` and `204` on separate lines. The installed compiler accepts
`--parallel-workers=4` or `--parallel-workers 4`; the launcher uses the
equals form. The worker count includes the caller; uncertain loops remain serial. [Inspect the generated code](docs/IR.md#running-independent-kernels-with-an-explicit-worker-count).
Small kernels may be slower.
See the [editable example and graph trace](docs/IR.md#inspecting-independent-loops).

If a build fails or a result looks wrong, [report a problem](https://github.com/rasulshair/Axiom/issues/new?template=problem.yml) with the smallest input that reproduces it. Use synthetic data in public reports.

## Language example

```rust
fn dot(a: [f64; 4], b: [f64; 4]) -> f64 {
    let mut s = 0.0;
    for i in 0..4 { s = s + a[i] * b[i]; }
    return s;
}
fn main() -> i64 {
    let mut a: [f64; 4];
    for i in 0..4 { a[i] = (i + 1) as f64; }
    print(dot(a, a));
    return 0;
}
```

## Build and run

For the full test suite, sanitizers and benchmarks, start in the repository root on x86-64 Ubuntu 24.04 with LLVM 18.1.x. The primary build uses Clang 18. The compatibility build uses GCC 13.

```bash
sudo apt-get update
sudo apt-get install -y build-essential clang-18 llvm-18-dev llvm-18-tools libclang-rt-18-dev \
  clang-format-18 clang-tidy-18 g++-13 cmake ninja-build libgtest-dev \
  libbenchmark-dev hyperfine python3-venv
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install lit==18.1.8 numpy
export LLVM_DIR=/usr/lib/llvm-18/lib/cmake/llvm
export PATH="/usr/lib/llvm-18/bin:$PATH"
export CC=clang-18 CXX=clang++-18 CMAKE_BUILD_PARALLEL_LEVEL=2
cmake --preset release -DAX_BENCH=ON
cmake --build --preset release
ctest --preset release
build/release/axc examples/dot.ax -O3 -o build/dot
build/dot
```

The example prints `30`. Keep the runtime archive next to `axc` and a C linker driver on PATH. Use `--help` to list flags. Choose an output with `-o path`. Omitting it uses `a.out` for executables or `a.o` for objects. An empty argument is an error. Checked indexing is the default. Use `--unchecked` only after validating the indices and selecting O2 or O3.

To use an already built compiler with the repository launcher, set
`AXIOM_AXC` to its executable path (relative to your working directory
or absolute), for example:

```sh
AXIOM_AXC=build/release/axc ./axiom run examples/variance.ax -O3
```

## Local playground

For an editable source viewer that shows the real compiler's typed IR,
control-flow edges, scalar passes, LLVM IR and assembly:

```sh
./axiom check examples/mean.ax
python3 -m playground.server
```

Open **http://127.0.0.1:8765** locally. Choose an example, edit the source,
select a view, and click **Inspect**. Clicking an instruction or diagnostic
selects its source location. The numerical examples include an editable
matrix-vector product and large-offset population variance. In LLVM IR or
assembly, select Typed graph and O2/O3
to inspect the optional SLP policy. Use **Download .ax** to keep the
current edit, then run the trusted downloaded file with `./axiom run`
separately. The viewer never executes compiled programs. See the [walkthrough and limitations](docs/PLAYGROUND.md).

## Inspect compilation

For a small numerical example, try `./axiom run examples/mean.ax`. It prints the count, updated mean and whether the mean exceeds 5. The [walkthrough](docs/IR.md#updating-a-running-mean) explains how to change the reading and inspect the calculation.

```sh
./axiom graph examples/mean.ax
./axiom run examples/mean.ax --via-ir
./axiom ir examples/mean.ax --via-ir -O0
./axiom asm examples/mean.ax --via-ir -O3
./axiom ir bench/kernels/saxpy.ax --via-ir -O3 --remarks
```

The graph command prints the typed operations before optimization. With `--remarks` on `ir` or `asm` at O1–O3, the launcher keeps generated code on stdout and sends optimization diagnostics with available source locations to stderr. Use `./axiom live tests/lit/ir/liveness.ax` to [inspect live slots and possible traps](docs/IR.md#inspecting-live-scalar-slots). The other commands compile through those operations when given `--via-ir`. Remove the option to compare with direct lowering. Try `./axiom graph tests/lit/ir/scale.ax` to trace a multiplication from its source location to its operands. The [experimental typed dump](docs/IR.md) covers scalar operations, control flow, calls and [fixed-shape arrays](docs/IR.md#inspecting-a-numerical-array-kernel). Native code uses the direct LLVM backend by default. [Run the line fit through the graph](docs/IR.md#inspecting-a-numerical-array-kernel) with the experimental `--via-ir` option.

You can compare generated code for explicit targets without locating the
built compiler:

```sh
./axiom asm bench/kernels/saxpy.ax -O3 -mavx2 --remarks
./axiom asm bench/kernels/saxpy.ax -O3 -march=native --remarks
./axiom run examples/fit.ax -march=native
```

The portable x86-64 target remains the default. Choose at most one target
for `run`, `ir` or `asm`: native selects the host CPU features; explicit
AVX2 uses generic x86-64 with AVX2. Run AVX2 code only on an AVX2-capable
CPU. Inspecting AVX2 code does not require executing it.

```bash
build/release/axc examples/dot.ax --dump-typed
build/release/axc examples/dot.ax -O2 --emit-llvm
build/release/axc bench/kernels/saxpy.ax -O3 -march=native --emit-asm --remarks
```

Named IR, assembly and object files are replaced only after successful
emission. Output symlinks are replaced as paths and named special files
are rejected. For text inspection in a pipeline, keep output on stdout
(`--emit-llvm -o -` or `--emit-asm -o -`). These streams do not
refer to a literal filename named `-`. Object stdout (`-c -o -`)
produces a complete ELF object even when stdout is piped or appended.
Named object output avoids buffering the entire object in memory. Source input must be a regular local file (a symlink to a regular
file is also supported); nonregular and missing source paths are diagnosed.

```mermaid
flowchart TD
    A["Axiom program"] --> B["Lexer and parser"]
    B --> C["Typed AST"]
    C --> D["Folding and dead-code elimination"]
    D --> E["LLVM IR and verification"]
    E --> F["LLVM optimization and verification"]
    F --> G["x86-64 object"]
    G --> H["Native executable"]
    I["C runtime"] --> H
```

The compiler implements parsing, type and shape checking, folding, dead-code elimination, alias reasoning and LLVM IR construction. LLVM provides the optimization pipeline, vectorizer and native backend. Read [optimization ownership](docs/OPTIMIZATIONS.md), [design decisions](docs/DESIGN.md) and [known defects and fixes](docs/BUGS.md) for details.

## Measurements

The table compares median kernel time with an equivalent C++ implementation on the same logical CPU. The [measured compiler](https://github.com/rasulshair/Axiom/commit/be9dd3ef0eade286002769792f12b7bdd1f1f2fb) includes the native CPU feature fix. See the [earlier results](https://github.com/rasulshair/Axiom/blob/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/RESULTS.md) for the original baseline. Lower ratios are faster. Matrix size is its side length. The stencil runs ten iterations.

<!-- benchmark-start -->

|Kernel|Extent|Axiom ms|C++ ms|Axiom / C++|
|---|---:|---:|---:|---:|
|matmul|128|0.1588|0.3180|0.499×|
|matmul|256|1.3765|2.3087|0.596×|
|matmul|512|18.7271|23.7626|0.788×|
|matmul|1,024|189.4177|168.1228|1.127×|
|dot|1,000,000|0.8422|1.1440|0.736×|
|dot|10,000,000|9.2762|11.6323|0.797×|
|saxpy|1,000,000|0.3755|0.3456|1.086×|
|saxpy|10,000,000|7.4831|7.1093|1.053×|
|sum|10,000,000|9.3767|8.7088|1.077×|
|max|10,000,000|11.5492|11.5118|1.003×|
|stencil|512|0.8904|0.9952|0.895×|
|stencil|1,024|4.9928|5.0648|0.986×|

<!-- benchmark-end -->

Axiom used O3, native CPU instructions and unchecked indexing. Clang used `-O3 -march=native`. These measurements describe a shared virtual machine. System load, initialization and cache state can materially change results. See [the protocol](bench/README.md), [initial measurements and full results](metrics/RESULTS.md) and [individual timing samples](metrics/trials). The report separates kernel time from total process time and includes checked runs, Python and NumPy.

## Reproduce the measurements

Install tokei with JSON support for the inventory. Keep the original evidence in Git before rerunning. Use an available CPU in place of core 0. The complete fuzzing and Python runs can take considerable time.

```bash
scripts/verify.py
scripts/quality.sh
scripts/coverage.sh
cmake --preset fuzz
cmake --build --preset fuzz --target fuzz_lexer fuzz_parser fuzz_frontend
scripts/fuzz.sh lexer 600
scripts/fuzz.sh parser 1800
scripts/fuzz.sh frontend 900
scripts/first_touch.py --core 0
taskset -c 0 scripts/ir_stats.py
taskset -c 0 build/release/axiom_google --benchmark_out=metrics/google.json --benchmark_out_format=json
python3 bench/run_bench.py --core 0
```

To rebuild just the reports from saved trials, run `python3 bench/run_bench.py --stage report`. This regenerates the benchmark tables, validates the saved trials and invokes `scripts/collect_metrics.py`. The report will stop on missing records, obsolete native inputs or mismatched statistics.
