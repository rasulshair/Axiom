# Axiom project status

**December 14, 2026, Pacific time · baseline merged · v1.0 review pending**

The [first pull request](https://github.com/rasulshair/Axiom/pull/1) merged as [`e6dfebd`](https://github.com/rasulshair/Axiom/commit/e6dfebd351482aa7495565e328cdbaf8751c0aa9). All four [main CI jobs](https://github.com/rasulshair/Axiom/actions/runs/49426662650) passed. Its tree matched development at `deb97e4`.

[Specification](SPEC.md) · [Development guide](DEVELOPMENT.md) · [Roadmap](ROADMAP.md) · [Results](../metrics/RESULTS.md) · [Build history](https://github.com/rasulshair/Axiom/actions)

## First run

The [quick start](../README.md#quick-start) builds only the compiler and runtime. The [line fit](../examples/fit.ax) uses centered observations and the [C++ reference](../bench/cpp/reference.cpp) solves the normal equations independently. The [driver tests](../tests/driver.py) cover modified inputs, exit codes, diagnostics, paths with spaces and cleanup. The archived measurements below describe the original baseline.

## Native target verification

The [native target regression](BUGS.md) reproduced an illegal instruction with the pre-fix compiler at `766b71d` in a restricted QEMU guest. The corrected compiler passed both the reduced test and the matrix multiplication example on that guest. Local Clang and GCC debug and release builds and the separate Clang sanitizer build passed with local leak detection disabled. The [development guide](DEVELOPMENT.md) describes the reproduction procedure. The performance tables predate this change.

## Baseline evidence

|Area|Status and evidence|
|---|---|
|Scaffold and compiler|Clang 18 and GCC 13 built debug and release executables. The CLI example and version test passed. See the [verification matrix](../metrics/verification/matrix.json).|
|Lexer, parser and types|The [grammar](GRAMMAR.md), token tests, exact AST output and invalid programs cover scanning, parsing, recovery, name lookup, array shapes and mutability. The archived logs cover the milestone fuzz runs.|
|Native code|LLVM verifies the IR before and after optimization. The example outputs and independent C++ comparisons passed. The runtime checks bounds by default.|
|Optimization|The [pass descriptions](OPTIMIZATIONS.md), [remarks](../metrics/ir.json) and [regression](../tests/lit/regress/bug001.ax) cover handwritten passes, vectorization and ordered reductions.|
|Performance|The [earlier samples](../metrics/initial), [page fault experiment](../metrics/first-touch.json) and [latest results](../metrics/RESULTS.md) document the effect of initializing output buffers consistently. The code inside the numerical loops did not change.|
|Hardening|See [coverage](../metrics/coverage.txt), [static analysis](../metrics/analysis.json), [tests](../metrics/verification) and the [bug log](BUGS.md). ASan and UBSan ran with fatal diagnostics. The local environment required disabling LeakSanitizer. Hosted CI uses the platform defaults.|

## Measurement history

The temporary workspace reset before the original benchmark samples were published. We reran the complete comparison, retained the new initial timings and repeated the affected cases after fixing setup. The archived logs for the original fuzz campaigns survived. Execution counts come directly from the logs. The rounded CPU times and saved corpus file counts were recovered from the earlier generated report. Each record describes its provenance.

## Next objective

The first [roadmap milestone](ROADMAP.md) covers reproducibility. Previous runs agreed on the measurements, but the file order in [the raw line inventory](../metrics/loc.json) varied. The next regression test should compare two reports generated from identical inputs in a clean checkout and verify stable ordering without changing the raw counts.

The build still identifies itself as a development version. The v1.0 review must cover each acceptance criterion, including arithmetic edge cases, the CLI and the documented build. The accepted revision will serve as the reference for the typed intermediate representation.
