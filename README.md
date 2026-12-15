# Axiom

Axiom is a statically typed language for numerical loops and fixed-shape arrays. The C++20 compiler generates native x86-64 Linux executables through LLVM 18. The project is in development.

[Project status](docs/STATUS.md) · [Roadmap](docs/ROADMAP.md) · [Language specification](docs/SPEC.md) · [Grammar](docs/GRAMMAR.md) · [Development guide](docs/DEVELOPMENT.md) · [Verification results](metrics/RESULTS.md)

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

Start in the repository root on x86-64 Ubuntu 24.04 with LLVM 18.1.x. The primary build uses Clang 18. The compatibility build uses GCC 13.

```bash
sudo apt-get update
sudo apt-get install -y clang-18 llvm-18-dev llvm-18-tools libclang-rt-18-dev \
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

The example prints `30`. Keep the runtime archive next to `axc` and a C linker driver on PATH. Use `--help` to list flags. Checked indexing is the default. Use `--unchecked` only after validating the indices and selecting O2 or O3.

## Inspect compilation

```bash
build/release/axc examples/dot.ax --dump-typed
build/release/axc examples/dot.ax -O2 --emit-llvm
build/release/axc bench/kernels/saxpy.ax -O3 -march=native --emit-asm --remarks
```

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

The table compares median kernel time with an equivalent C++ implementation on the same logical CPU. Lower ratios are faster. Matrix size is its side length. The stencil runs ten iterations.

<!-- benchmark-start -->

|Kernel|Extent|Axiom ms|C++ ms|Axiom / C++|
|---|---:|---:|---:|---:|
|matmul|128|0.1587|0.3463|0.458×|
|matmul|256|1.3370|2.3368|0.572×|
|matmul|512|16.0739|19.7217|0.815×|
|matmul|1,024|170.9893|157.6980|1.084×|
|dot|1,000,000|0.8478|1.1619|0.730×|
|dot|10,000,000|9.0262|11.5063|0.784×|
|saxpy|1,000,000|0.3872|0.3174|1.220×|
|saxpy|10,000,000|9.0418|8.1548|1.109×|
|sum|10,000,000|8.7108|8.9053|0.978×|
|max|10,000,000|12.1040|11.6331|1.040×|
|stencil|512|0.8912|0.9077|0.982×|
|stencil|1,024|6.4057|5.8227|1.100×|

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
