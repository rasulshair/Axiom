# Compiler release review

December 16, 2026 · v1.0 pending. This is an evidence map for [the specification](SPEC.md#5-compiler-milestones). A passing local test alone cannot approve a release. Recheck the merged commit and its hosted matrix before selecting the reference compiler.

| Milestone | Evidence | Review status |
| --- | --- | --- |
| 0 · Scaffold | [Presets](../CMakePresets.json), [version check](../tests/version.cmake), [Clang and GCC logs](../metrics/verification) | Local builds pass. Check the candidate on [Ubuntu CI](../.github/workflows). |
| 1 · Lexer | [Symbols, literals and coordinates](../tests/unit/lexer.cpp), [token dump](../tests/lit/lex), [lexer campaign](../metrics/fuzz-lexer.json) | The archived 600-second campaign met the ten-minute gate. |
| 2 · Parser | [Exact AST](../tests/lit/parse), [recovery](../tests/unit/parser.cpp), [diagnostics](../tests/errors.py), [parser campaign](../metrics/fuzz-parser.json) | The 29 syntax inputs check the first error message and caret. The archived 1,800-second campaign met the thirty-minute gate. |
| 3 · Types | [Negative cases](../tests/errors), [positive cases](../tests/unit/sema.cpp), [reduced integer case](../tests/lit/regress/bug003.ax) | The 57 semantic inputs include the new decimal overflow boundaries. [Execution log](../metrics/verification/release-detail.log). |
| 4 · Native code | [Output comparison](../tests/examples.py), [IR verification and linker](../src/backend/backend.cpp), [CLI checks](../tests/driver.py) | Example output matches at O0, O3 and unchecked O2. LLVM verifies both sides of the optimization pipeline. |
| 5 · AST passes | [Fold and DCE golden tests](../tests/lit/opt), [C++ comparison](../tests/differential.py), [signed arithmetic](../tests/lit/run/arithmetic.ax) | Test all examples and each reduced kernel. Separate pass switches and checked traps guard against removing observable behavior. |
| 6 · LLVM | [Vector IR check](../tests/lit/opt/vector.ax), [remarks and widths](../metrics/ir.json), [ordering](../tests/lit/regress/bug001.ax), [forwarded buffers](../tests/lit/run/forwarded.ax) | The AVX2 check requires four doubles. The [current remarks](../metrics/ir.json) describe the measured host and compiler at d454186. |
| 7 · Benchmarks | [Procedure](../bench/README.md), [timing samples](../metrics/trials), [report](../metrics/RESULTS.md), [replay](../tests/reproduce.sh) | The reports reproduce from archived inputs. The [new samples](../bench/README.md#measured-revisions) include the CPU feature fix. Generated native binaries matched across the driver change. |
| 8 · Hardening | [Source coverage](../metrics/coverage.txt), [analysis](../metrics/analysis.json), [sanitizer settings](../metrics/verification/matrix.json), [frontend campaign](../metrics/fuzz-frontend.json) | Local line coverage clears 85%. Local ASan and UBSan passed with leak detection disabled. The [new frontend run](../metrics/fuzz-frontend-20261216.json) includes BUG-003. Its symbolizer warning is [documented](DEVELOPMENT.md#fuzz-evidence). |

## Remaining release checks

- Confirm the exact candidate SHA, all four hosted jobs and the post-merge tree. The [README](../README.md) covers setup, syntax, pipeline, measured timings and [pass ownership](OPTIMIZATIONS.md). The [relocation test](../tests/install.py) exercises the installed compiler. The [minimal Ubuntu run](../metrics/verification/ubuntu-quickstart.log) passed independently of the full CI dependencies. Recheck the merged revision.
- Regenerate [results](../metrics/RESULTS.md) and check for missing fields and placeholders. Separate historical and candidate measurements. The [inventory regression](../tests/inventory.py) verifies that scan order cannot change counts or replace a good inventory on failure.
- Review [confirmed defects](BUGS.md) against their fixes and regressions. Check every [release criterion](SPEC.md#9-release-criteria-for-v10) on the merged revision. The compiler still identifies itself as a development build.

The [longer-term targets](ROADMAP.md#quality-goals) have separate counting rules. CTest groups and repeated flag combinations cannot establish the distinct-test goal. Archived fuzz totals and benchmark case counts in [the summary](../metrics/summary.json) remain below their respective targets.
