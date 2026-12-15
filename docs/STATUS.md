# Axiom handoff

**December 14, 2026, Pacific time · baseline merged · v1.0 review pending**

Read the [engineering specification](SPEC.md), [12-week roadmap](ROADMAP.md) and [results](../metrics/RESULTS.md). The [first pull request](https://github.com/rasulshair/Axiom/pull/1) merged as [`e6dfebd`](https://github.com/rasulshair/Axiom/commit/e6dfebd351482aa7495565e328cdbaf8751c0aa9). All four [main CI jobs](https://github.com/rasulshair/Axiom/actions/runs/49426662650) passed. Its tree matched development at `deb97e4`. Check the [development history](https://github.com/rasulshair/Axiom/commits/development/) and [Actions](https://github.com/rasulshair/Axiom/actions) for subsequent changes.

## Local evidence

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

Week 1 starts with reproducibility. Regenerate the reports twice in a clean checkout. Previous runs agreed on the measurements, but the file order in [the raw line inventory](../metrics/loc.json) varied. Add a regression test for order-independent reporting, preserve the raw counts and verify that an unchanged input produces a stable report. Then audit the specification row by row, including arithmetic edge cases, the CLI and the documented build.

The build still identifies itself as a development version. When the merged revision meets all v1.0 criteria, record the revision and evidence, deliver the three requested evidence-linked bullets privately and proceed to the typed intermediate representation. Keep the accepted compiler available as the reference for subsequent work.

## Session convention

Record the Pacific date, branch tips inspected, substantive changes, test evidence, remaining gaps and next objective. Use the linked Git history and CI for the commit IDs generated after this document. If interrupted, recover from the last verified remote work and any surviving private handoff. Do not count unpublished or unfinished tests as successful.
