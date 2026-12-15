# Axiom language and compiler specification

Axiom is a statically typed language for numerical loops and fixed-shape arrays. The C++20 compiler targets x86-64 Linux through LLVM 18. This document specifies the v0.1 language and the requirements for the v1.0 compiler release.

The performance target is a median kernel time at most 1.3 times that of an equivalent C++ implementation compiled with `-O3`. The suite also measures speedup over scalar Python, with a goal of orders-of-magnitude improvement. The [benchmark protocol](../bench/README.md) defines the comparisons. [Published measurements](../metrics/RESULTS.md) apply to the recorded host and configuration.

## 1. Engineering requirements

- Reproducible measurements require a script in [scripts](../scripts) or [bench](../bench) and archived output in [metrics](../metrics). Unmeasured values remain `TBD` until verified. This applies to documentation and commit messages.
- Features require tests. Each defect requires a regression test before closure. Failing tests block milestone acceptance.
- The [optimization inventory](OPTIMIZATIONS.md) distinguishes passes implemented in Axiom from passes configured through LLVM.
- Changes to syntax, type rules, memory semantics or observable behavior require maintainer approval. The [design record](DESIGN.md) explains significant implementation decisions and their tradeoffs.
- Debug builds must pass AddressSanitizer and UndefinedBehaviorSanitizer without findings.

## 2. Toolchain

| Area            | Choice                                                                                                   |
| --------------- | -------------------------------------------------------------------------------------------------------- |
| Language        | C++20 (concepts, `std::span`, `std::variant`, `std::expected` if available, ranges where it helps)       |
| Backend         | LLVM **18.x** (C++ API: `IRBuilder`, new `PassBuilder`, `TargetMachine`)                                 |
| Build           | CMake ≥ 3.24 + Ninja with presets in `CMakePresets.json` (`debug`, `release`, `asan`, `coverage`)            |
| Compiler        | Clang 18 (primary); GCC 13 must also build                                                               |
| Unit tests      | GoogleTest                                                                                               |
| Compiler tests  | LLVM `lit` + `FileCheck` (golden tests on tokens, AST dumps, IR and output)                              |
| Fuzzing         | libFuzzer (lexer, parser, full frontend)                                                                 |
| Coverage        | `llvm-cov` / `llvm-profdata` (source-based coverage)                                                     |
| Benchmarks      | Google Benchmark (C++ baselines), `hyperfine` (end-to-end executables), Python 3 + NumPy (baselines)     |
| Static analysis | `clang-tidy` (modernize, bugprone, performance checks), `clang-format` (LLVM style)                      |
| Profiling       | `perf`, `-Rpass=loop-vectorize` / `-Rpass-missed` optimization remarks                                   |
| CI              | GitHub Actions: build matrix (Clang/GCC × Debug/Release), tests, ASan/UBSan, coverage report, clang-tidy |
| Runtime         | Small C runtime (`runtime/axiom_rt.c`): printing, heap allocation for large arrays, timing               |

## 3. Language v0.1

The [grammar](GRAMMAR.md) defines tokens, expressions and statements. Ranges exclude their upper bound.

**Types**

- `i64`, `f64` and `bool`.
- Fixed-shape arrays: `[f64; N]` and `[f64; N, M]`, with shapes known at compile time.

**Bindings and control flow**

- `let` (immutable) and `let mut`.
- `if`/`else`, `while`, and `for i in a..b`.
- `return`.

**Functions**

- `fn name(params) -> type { ... }`.
- Arrays are passed by reference.
- `fn main() -> i64` is the entry point.

**Built-ins**

- `sqrt`, `abs`, `min` and `max`.
- `print(x)`.
- `clock()` for in-program timing.

**Conversions, bounds and storage**

Conversions are explicit. An integer expression converts to `f64` with `as f64`. Array access checks each dimension by default. Omitting checks requires `--unchecked` at `-O2` or `-O3`. Arrays larger than 64 KiB use runtime heap allocation.

### Matrix multiplication

The output parameter is mutable. Both inputs have a fixed shape and are passed by reference. The [complete example](../examples/matmul.ax) initializes two diagonal matrices and prints the [expected output](../examples/matmul.out).

```rust
fn matmul(a: [f64; 256, 256], b: [f64; 256, 256], c: mut [f64; 256, 256]) {
    for i in 0..256 {
        for k in 0..256 {
            let aik = a[i, k];
            for j in 0..256 {
                c[i, j] = c[i, j] + aik * b[k, j];
            }
        }
    }
}
```

## 4. Compiler architecture

| Stage | Responsibility |
| --- | --- |
| [Lexer](../src/lexer) and [parser](../src/parser) | Tokenization, recursive descent, expression precedence and error recovery |
| [Syntax tree](../src/ast) and [semantic analysis](../src/sema) | Tree traversal, scopes, type checking and array shapes |
| [AST optimization](../src/opt) | Constant folding and dead-code elimination |
| [IR generation](../src/irgen) | Lowering control flow, array access and calls into LLVM IR |
| [Backend](../src/backend) | LLVM pass pipeline, target selection, object emission and linking |
| [Driver](../src/driver) and [diagnostics](../src/diag) | Command-line options and source locations |
| [C runtime](../runtime) | Printing, heap storage and timing |

### Command line

`axc file.ax -o out` builds a native executable. The compiler accepts `-O0` through `-O3`.

| Options | Purpose |
| --- | --- |
| `--check` | Check the source without generating a binary |
| `--dump-tokens`, `--dump-ast`, `--dump-typed`, `--dump-opt` | Inspect frontend stages |
| `--emit-llvm`, `--emit-asm`, `-c` | Emit LLVM IR, assembly or an object file |
| `--no-fold`, `--no-dce` | Disable individual Axiom passes for controlled comparisons |
| `--remarks`, `--time-passes` | Print optimization remarks and phase timings |

## 5. Compiler milestones

The scaffold precedes eight implementation milestones. The original size estimates are planning context only. The acceptance column defines completion.

| # | Milestone                                                                                                                                                                                                          | Est. LOC    | Done when                                                                                                                    |
| - | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------- | ---------------------------------------------------------------------------------------------------------------------------- |
| 0 | **Scaffold**: CMake presets, LLVM found via `find_package`, CI green, clang-format/tidy, empty `axc`                                                                                                               | 150–250     | CI passes on Clang and GCC; `axc --version` works                                                                            |
| 1 | **Lexer** + GRAMMAR.md                                                                                                                                                                                             | 400–600     | All tokens and literals covered; error on bad characters with line/col; fuzzer runs 10 min clean                             |
| 2 | **Parser + AST** (recursive descent, precedence climbing, error recovery to next statement)                                                                                                                        | 1,500–2,300 | `--dump-ast` golden tests for every construct; ≥ 20 syntax-error tests with exact messages; fuzzer runs 30 min clean         |
| 3 | **Sema** (scopes, name resolution, type checking, shape checking for arrays)                                                                                                                                       | 1,200–1,800 | Type-correct programs pass; ≥ 30 negative tests (type mismatch, undeclared, shape mismatch, wrong arg count, missing return) |
| 4 | **IR gen + backend** (functions, control flow, arrays, calls, runtime link, object emission, link to executable)                                                                                                   | 1,500–2,500 | Every `examples/` program compiles and its output matches the expected file; IR passes `llvm::verifyModule`                  |
| 5 | **Hand-written AST optimizations**: constant folding (incl. algebraic identities `x*1`, `x+0`, `x*0` for ints) and dead-code elimination (unreachable after return, unused pure lets, constant-condition branches) | 600–1,000   | Golden tests show folded/removed nodes; `--no-fold` / `--no-dce` A/B test; semantics preserved (differential tests)          |
| 6 | **LLVM optimization pipeline**: PassBuilder at O1–O3, loop metadata (`llvm.loop.vectorize.enable`), `noalias` on non-aliasing array params, `-march=native`/AVX2 target features                                   | 300–600     | Remarks confirm hot loops vectorize; IR shows `<4 x double>` (AVX2) or wider ops in kernels                                  |
| 7 | **Benchmark suite**                                                                                                                                                                                                | 600–1,000   | `run_bench.py` produces `metrics/bench.json` and the RESULTS.md table (see §8)                                               |
| 8 | **Hardening**: fuzz the full frontend, sanitizer sweep, coverage push, docs                                                                                                                                        | —           | Coverage ≥ 85% lines on `src/`; zero sanitizer findings; fuzz campaign logged                                                |

## 6. Implementation and verification

Each change starts with a test or a minimal reproducer. Small Conventional Commits must build and pass the full suite, including sanitizers. Generated modules must pass `llvm::verifyModule`. The [development guide](DEVELOPMENT.md) covers local checks and the release process. Significant changes belong in the [changelog](CHANGELOG.md).

Use idiomatic C++20, RAII and const-correct interfaces. The AST uses `std::unique_ptr`. Avoid raw `new` and `delete` and global mutable state. Each public function requires a one-line documentation comment. Diagnostics go through `diag/` instead of direct writes to `std::cerr`. A clean clang-tidy run is required for merge.

## 7. Defects and regression tests

Each [defect record](BUGS.md) identifies how the failure was discovered, its phase and severity, a minimal reproducer, the cause, the fixing commit and the regression test. The record format supports automated counts by phase, severity and discovery method.

Miscompiles have highest priority. Fuzzer failures require the original input under `tests/fuzz/corpus/regress/`, minimization with `-minimize_crash=1` and a lit regression. Differential tests compare every program in `examples/` and `bench/kernels/` with the C++ reference. Floating-point comparisons use a relative tolerance of 1e-9.

## 8. Measurement requirements

Measurement scripts save raw JSON in [metrics](../metrics) and generate the [results report](../metrics/RESULTS.md). Benchmark records include CPU model, core count, SIMD support, RAM, operating system and LLVM version.

### 8.1 Codebase

- LOC per component, and total, from `tokei`. Source and tests are reported separately.
- Number of AST node types, token kinds and diagnostic messages.

### 8.2 Testing and quality

- Total tests, split into unit, lit golden, negative/error and differential.
- **Line and branch coverage** of `src/` from llvm-cov.
- **Fuzzing:** total CPU-hours, total executions, corpus size, unique crashes found and fixed.
- **Bugs:** found and fixed, by phase and severity, and how many were found by the fuzzer versus by tests.
- Sanitizer findings (target 0) and clang-tidy warnings (target 0).

### 8.3 Compiler performance

- **Frontend throughput:** lines per second through lexing, parsing and sema, on a generated 100K-line file.
- **End-to-end compile time** for each benchmark kernel at -O0 and -O2, using `--time-passes`.

### 8.4 Optimization impact (A/B, same program)

- **Hand-written passes:** LLVM IR instruction count before and after constant folding, and before and after DCE, as a % reduction per program and on average.
- **LLVM pipeline:** runtime at -O0 versus -O2 versus -O3, as a speedup ×.
- **Vectorization:** % of hot loops vectorized (from remarks) and the vector width used.
- **Binary size** at -O0 versus -O2.
- **Bounds-check cost:** runtime with checks on versus `--unchecked`.

### 8.5 Runtime performance

| Kernel                | Sizes                      |
| --------------------- | -------------------------- |
| Matrix multiply       | 128, 256, 512, 1024        |
| Dot product           | 1M, 10M elements           |
| SAXPY (`y = a*x + y`) | 1M, 10M elements           |
| Reduction (sum, max)  | 10M elements               |
| 2D 5-point stencil    | 512², 1024², 10 iterations |

**Baselines for every kernel**

1. A C++ implementation of the same algorithm, compiled with `clang++ -O3 -march=native`.
2. Pure Python loops.
3. NumPy as an additional reference. Matrix multiplication may use an optimized BLAS implementation.

**Methodology**

- Warm up first, then take the median of ≥ 10 runs with hyperfine. Report the median, the stddev, and the min.
- Pin to one core with `taskset` for single-thread numbers.

**Report**

- Time in ms.
- **Axiom / C++ ratio** (target ≤ 1.3×).
- **Speedup vs Python** (×).
- **GFLOPS** for matmul (2·N³ / time).

## 9. Release criteria for v1.0

- [ ] The scaffold and all eight milestones satisfy their acceptance criteria.
- [ ] Every CI matrix job passes. Source line coverage is at least 85% with zero sanitizer or clang-tidy findings.
- [ ] The generated results report is complete and contains no `TBD` entries.
- [ ] The README covers the language, a sample program, the pipeline diagram, build instructions, benchmark results and the split between Axiom and LLVM optimizations.
- [ ] The optimization inventory accurately identifies each pass and its implementation.
- [ ] The defect register documents confirmed bugs, fixes and regression tests.
