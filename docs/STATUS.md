# Axiom project status

**January 2, 2027, Pacific time · v1.0 reference compiler verified · opt-in typed graph, bounded native compilation and local inspection**

The [first pull request](https://github.com/rasulshair/Axiom/pull/1) merged as [`e6dfebd`](https://github.com/rasulshair/Axiom/commit/e6dfebd351482aa7495565e328cdbaf8751c0aa9). All four [main CI jobs](https://github.com/rasulshair/Axiom/actions/runs/49426662650) passed. Its tree matched development at `deb97e4`.

[Specification](SPEC.md) · [Development guide](DEVELOPMENT.md) · [Roadmap](ROADMAP.md) · [Results](../metrics/RESULTS.md) · [Build history](https://github.com/rasulshair/Axiom/actions)

## First run

The [quick start](../README.md#quick-start) builds only the compiler and runtime. The [line fit](../examples/fit.ax) uses centered observations and the [C++ reference](../bench/cpp/reference.cpp) solves the normal equations independently. The [driver tests](../tests/driver.py) cover modified inputs, exit codes, diagnostics, paths with spaces and cleanup. The [measurement protocol](../bench/README.md#measured-revisions) distinguishes the original baseline and current trials.

## Native target verification

The [native target regression](BUGS.md) reproduced an illegal instruction with the pre-fix compiler at `766b71d` in a restricted QEMU guest. The corrected compiler passed both the reduced test and the matrix multiplication example on that guest. Local Clang and GCC debug and release builds and the separate Clang sanitizer build passed with local leak detection disabled. The [development guide](DEVELOPMENT.md) describes the reproduction procedure. The [previous timings](https://github.com/rasulshair/Axiom/blob/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/BENCHMARKS.md) predate this change. The latest measurements include it.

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

## Reproducibility review

[PR #2](https://github.com/rasulshair/Axiom/pull/2) landed at `c53b577`. The four [main jobs](https://github.com/rasulshair/Axiom/actions/runs/49445641055) passed. Its tree matched development at `78e5b28`. Two report generations in a clean snapshot differed only in `metrics/loc.json`. Both copies of the file lists now sort by path. See the [regression](../tests/inventory.py) and [replay instructions](DEVELOPMENT.md#reproducing-the-reports).

A clean Debian 13 x86-64 build with Clang and LLVM 18.1.8 returned the expected `2`, `1`, `11` for the line fit. The [local matrix](../metrics/verification/matrix.json) includes Clang and GCC debug and release plus a separate sanitized build. Leak detection was disabled locally. Benchmark timings and fuzz logs remain historical observations. Replaying reports does not measure the new compiler.

## Integer boundary review

[BUG-003](BUGS.md) now accepts the minimum i64 with decimal padding. The [native regression](../tests/lit/regress/bug003.ax) exercises both O0 and O3. The command-line launcher returned the same value in both modes, while out-of-range literals retained the expected diagnostic.

## Hardening and next objective

The [arithmetic](../tests/lit/run/arithmetic.ax), [forwarded alias](../tests/lit/run/forwarded.ax) and [nested short-circuit](../tests/lit/run/skip.ax) cases pass. The [driver](../tests/driver.py) checks exact runtime diagnostics and exit status for both array dimensions and trapping remainder at O0 and O3. The [five configurations](../metrics/verification/matrix.json) passed. [Coverage](../metrics/coverage.txt) reached 95.42% of lines and 93.14% of branches.

The [release review](ACCEPTANCE.md) maps every milestone to evidence and gaps.

A new [installation test](../tests/install.py) moves the compiler, runtime and line-fit example to a path containing spaces. A clean Debian 13 source snapshot passed the [quick start and local install](../README.md#install-locally-optional) without enabling the test targets. The relocated compiler linked the example outside the checkout and its output matched the installed reference. No open user issues were found during this review.

## Compiler measurements

[Compiler revision 0dc5c56](https://github.com/rasulshair/Axiom/commit/0dc5c56ffe857763fdd6db494b79c434d10ab547) passed [the restricted CPU regression](../tests/masked_cpu.sh) with QEMU 10.0.13. The [measurement script](../scripts/ir_stats.py) recorded [frontend samples, executable sizes, phase timings, remarks and instruction counts](https://github.com/rasulshair/Axiom/blob/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/ir.json). Eight of twelve hot loops used eight doubles per vector on the recorded host. The ordered dot products and reductions remained scalar.

Adding the line fit to the measured inputs changed the mean percentage reductions. [Its three instruction counts](../metrics/RESULTS.md#handwritten-passes) are identical. All inputs shared with the [earlier measurement](https://github.com/rasulshair/Axiom/blob/0dc5c56ffe857763fdd6db494b79c434d10ab547/metrics/ir.json) have unchanged counts. This is a change to the sample set, not evidence of a pass regression.

## December 16 verification

The [inventory replay](../tests/reproduce.sh) matched all eight saved outputs at `894751c`. The benchmark report used to write tables before checking sample statistics and could accept failed processes. [Validation](../bench/README.md#validating-saved-trials) now runs before either table changes. The [trial tests](../tests/benchmark_reports.py) cover damaged samples and unchanged input. The historical timing data remains intact.

## Minimal Ubuntu build

Direct coverage runs now keep LLVM’s default profile outside the driver cleanup check. The [coverage script](../scripts/coverage.sh) retains its explicit profile destination.

The [quick-start test](../tests/quickstart.sh) passed on a clean Ubuntu 24.04.5 userspace with the [documented packages](../README.md#quick-start). Ninja 1.11.1 printed a no-work message on successful checks. The launcher filters only that message and still propagates build errors. The [log](../metrics/verification/ubuntu-quickstart.log) covers the edited example, invalid array shape, LLVM IR, assembly and installation outside the source tree. No open user issues were found. This is a local verification result.

## Frontend hardening

The [seven-seed run](../metrics/fuzz-frontend-20261216.json) at `894751c` completed 2,694,625 executions with no crash artifact or sanitizer error. An external symbolizer warning limits stack trace detail. The [archive tests](../tests/campaigns.py) reject repeated logs even after recompression. The [five builds](../metrics/verification/matrix.json) and coverage build each passed 21 CTest entries. Local leak detection remained disabled. [Line and branch coverage](../metrics/coverage.txt) reached 95.42% and 93.14%.

## Driver output protection

[BUG-004](BUGS.md) reproduced with an empty argument after `-o`. The [driver regression](../tests/driver.py) checks that existing files survive and that check-only commands can read a file named `a.out`. The five [local configurations](../metrics/verification/matrix.json) and coverage build each passed all 21 CTest entries. ASan and UBSan passed with leak detection disabled locally. [Coverage](../metrics/coverage.txt) reached 95.63% of lines and 93.29% of branches, with no [project diagnostics](../metrics/analysis.json) from clang-tidy. The Ubuntu quick start, installation and empty-path check passed with Clang 18.1.3.

## Checking the saved reports

The [benchmark tests](../tests/benchmark_reports.py) reject mixed toolchains, missing or incompatible CPU pins and a mislabeled NumPy command. [Replay](../tests/reproduce.sh) now compares against the saved outputs as well as the second pass. Substituting a stale summary in an isolated Git index used to pass both generations. It now identifies the changed digest. Both passes matched all eight outputs at `d454186`. The [restricted CPU test](../tests/masked_cpu.sh) also passed at that revision under QEMU 10.0.13.

## December 16 runtime and compiler measurements

The refreshed [comparison](../metrics/RESULTS.md) uses twelve cases and [84 trial files](../metrics/trials). The [protocol](../bench/README.md#measured-revisions) records the builds, core assignments and links to the earlier report. Each trial has a warmup and ten recorded runs. All checksums matched the C++ reference within tolerance. Unchecked native O3 met the 1.3× C++ target in all twelve cases. The median ratio was 0.940×. For 1,024-square matrix multiplication the ratio was 1.127×. Scalar Python speedups varied from 10.5× to 480.7×. Several cases fell short of a hundredfold speedup. The shared host and concurrent work limit generalization.

All 48 [executable digests](../metrics/verification/native-binaries.sha256) agreed across the driver fix. At `d454186`, the [no-inline probe](../metrics/ir.json) reported vectorization on eight of twelve hot loops. The fifteen sets of instruction counts before and after the handwritten passes matched the earlier measurements. The [trial validation tests](../tests/benchmark_reports.py) include a mislabeled baseline and incompatible machine metadata. No new external usage reports were available. The next usability check is to take the minimal installation through a clean checkout of the merged candidate.

## Reference compiler

The [v1.0 acceptance review](ACCEPTANCE.md) selected [d0daefd](https://github.com/rasulshair/Axiom/commit/d0daefdde1502682b19a494c4e697a227745a6b8) after verifying the merged tree, the [four main CI jobs](https://github.com/rasulshair/Axiom/actions/runs/49779140965) and the minimal installation. This pins a comparison point for experimental work. No release artifact or tag was published.

Six [new evidence checks](../tests/release_evidence.py) reproduced gaps in the handling of damaged build records. The collector now rejects missing commands, contradictory totals, repeated CTest summaries and sanitizer or analysis findings. The [replay](../tests/reproduce.sh) runs these checks on a snapshot. All six local build configurations passed their 21 test groups. There are no known blockers to starting the next experiment.

## Experimental scalar IR

The [typed instruction dump](IR.md) accepts straight-line scalar functions and verifies definitions, operand types, source positions and returns. The [golden tests](../tests/lit/ir) and [verifier tests](../tests/unit/ir.cpp) cover stable output, invalid references, type errors and unsupported constructs. A clean Ubuntu 24.04.5 userspace matched the scale fixture and rejected the conditional dump without partial output. The direct compiler executed the conditional normally. This is a tested workflow. No independent user feedback is available.

At `490727b`, the [five configurations](https://github.com/rasulshair/Axiom/blob/490727bc0050b2905ba51fd2b2e5ac554a8d0414/metrics/verification/matrix.json) and the coverage build each passed 29 test groups. ASan and UBSan reported no errors with local leak detection disabled. [Coverage](https://github.com/rasulshair/Axiom/blob/490727bc0050b2905ba51fd2b2e5ac554a8d0414/metrics/coverage.txt) reached 95.95% of lines and 92.72% of branches. [Static analysis](../metrics/analysis.json) found no project diagnostics. Repeating the [binary comparison](../bench/README.md#measured-revisions) against the accepted compiler matched all 48 archived digests. The numerical measurements still describe the baseline. The experimental representation has no executable backend yet.

## Hosted dependency setup

The [GCC release job](https://github.com/rasulshair/Axiom/actions/runs/49780796406/job/153363265033) for `490727b` failed in package setup when the runner’s unrelated Microsoft feed returned HTTP 403. No compiler test ran in that job. The workflow now selects the runner’s signed Ubuntu sources for both package commands. A clean Ubuntu 24.04.5 userspace reproduced the extra feed in the default URI list and resolved all toolchain packages with only the Ubuntu sources. The package step passed in all eight [push](https://github.com/rasulshair/Axiom/actions/runs/49781307034) and [PR](https://github.com/rasulshair/Axiom/actions/runs/49781315549) jobs at `23f9248`.

## Scalar comparisons

The [comparison fixture](../tests/lit/ir/comparisons.ax) checks the new typed predicates and existing LLVM predicates. [Verifier tests](../tests/unit/ir.cpp) reject mixed types, Boolean ordering, non-Boolean results and missing operands. The [native reference](../tests/lit/run/unordered.ax) produced the expected results for NaN, signed zero and negative integers at O0 and O3 with the accepted compiler and the new build. The Ubuntu minimal installation passed the comparison walkthrough. The typed dump remains inspection-only.

At `2458e75`, all 30 CTest groups passed in each [matrix configuration](https://github.com/rasulshair/Axiom/blob/2458e75fd90eb327376884707a9ba7180e071ced/metrics/verification/matrix.json) and the coverage build. [Coverage](https://github.com/rasulshair/Axiom/blob/2458e75fd90eb327376884707a9ba7180e071ced/metrics/coverage.txt) reached 96.06% of lines and 93.33% of branches. No local sanitizer or project clang-tidy diagnostics appeared. Local leak detection remained disabled. All 48 benchmark executable hashes still matched the accepted compiler. No new benchmark cases or fuzz executions are counted for these checks.

## Short-circuit control flow

The scalar dump landed in [PR #5](https://github.com/rasulshair/Axiom/pull/5) at `26510ea`. The [four main jobs](https://github.com/rasulshair/Axiom/actions/runs/49782357512) passed. The [new block representation](IR.md#following-a-short-circuit) preserves skipped operands of `&&` and `||`. The [test walker](../tests/ir_logic.py) matched all eight Boolean input combinations against the source expression and native code at O0 and O3. [Graph tests](../tests/unit/ir.cpp) reject malformed targets, invalid joins and values unavailable on the selected path.

At `4af3e3c`, the [matrix](https://github.com/rasulshair/Axiom/blob/4af3e3c2f54228def3d74c406d6c376cac65f4ce/metrics/verification/matrix.json) and coverage build each passed 34 CTest groups. Local ASan and UBSan passed with leak detection off. [Line and branch coverage](../metrics/coverage.txt) reached 96.18% and 93.42%. [Static analysis](../metrics/analysis.json) found no project diagnostics. The 48 native benchmark binaries still matched `d0daefd`. A fresh Ubuntu 24.04.5 userspace ran the example without a trap, then changing the guard produced the expected division error at line 5, column 26. The test walker only understands the fixture operations. Native execution still uses direct lowering.

## Conditional returns

The [return fixture](../tests/lit/ir/returns.ax) computes the same truth table using early returns, nested conditionals and fallthrough paths. The [walker](../tests/ir_logic.py) checked every combination against both the reference expression and native execution. Changing the guard on a skipped division in the Ubuntu walkthrough produced the expected error at line 10, column 24. The direct LLVM path remains the reference. General loops and mutable bindings are still unsupported by the dump.

At `38f6a1c`, the [matrix](https://github.com/rasulshair/Axiom/blob/38f6a1cdb5e92aa88c4dc3e1652610fc55b606b9/metrics/verification/matrix.json) and coverage build passed 36 groups each. Clang-tidy flagged an oversized internal enum. The [quality check](../metrics/analysis.json) passed after narrowing its representation and all configurations passed again. Local ASan and UBSan reported no errors with leak detection off. [Coverage](../metrics/coverage.txt) was 96.55% of lines and 93.97% of branches. The 48 native binary comparisons were unchanged.

## Generated control-flow checks

The [logic fuzzer](../tests/fuzz/logic.cpp) builds well-typed conditions and compares their expected answers to paths in the verified graph. Its [record](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/fuzz-logic-20261216T111813Z.json) and [raw log](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/fuzz-logic-20261216T111813Z.log.gz) show 831,947 executions without a crash or sanitizer finding. The [collector tests](../tests/campaigns.py) reject mismatched seeds, input directories and source-corpus options. The [five archived runs](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/RESULTS.md#fuzz-campaigns) cover 17,835,156 source inputs and 831,947 generated inputs, including repeats.

The [verification matrix](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/verification/matrix.json) and coverage build passed 38 groups each. [Coverage](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/coverage.txt) reached 96.56% of lines and 94.12% of branches. The local sanitizer runs disabled leak detection. [Static analysis](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/analysis.json), formatting and a minimal Ubuntu install passed. All 48 [binary hashes](https://github.com/rasulshair/Axiom/blob/62cb7365403522c014d20ae7b6cc8193e684190e/metrics/verification/native-binaries.sha256) matched the reference. The 216 release checks do not establish 1,000 distinct tests. The extended targets of 500 million fuzz executions and 50 comparable benchmarks remain open, with 12 measured benchmark cases.

[PR #6](https://github.com/rasulshair/Axiom/pull/6) awaits merge clearance. The [push](https://github.com/rasulshair/Axiom/actions/runs/49784256739) and [pull request](https://github.com/rasulshair/Axiom/actions/runs/49784265707) checks passed at `38f6a1c`. Check the latest head again before merging.

## Native execution of forward graphs

The [experimental route](IR.md#running-the-graph) now compiles verified scalar graphs to LLVM with `--via-ir`. The [differential tests](../tests/ir_native.py) compare successful exits and exact division and remainder diagnostics at O0 and O3. They check that rejecting unsupported control flow leaves an existing output intact. [Instruction checks](../tests/lit/ir/native.ax) exercise actual LLVM predecessors at a Boolean join after a checked division.

The [matrix](https://github.com/rasulshair/Axiom/blob/271e722d9d33fe5bd3f2ed614fbddb3e1bf54b3c/metrics/verification/matrix.json) and coverage build passed 38 test groups each. The release inventory reports 217 checks. [Coverage](https://github.com/rasulshair/Axiom/blob/271e722d9d33fe5bd3f2ed614fbddb3e1bf54b3c/metrics/coverage.txt) measured 96.69% of lines and 94.63% of branches. Formatting, [static analysis](https://github.com/rasulshair/Axiom/blob/271e722d9d33fe5bd3f2ed614fbddb3e1bf54b3c/metrics/analysis.json) and local ASan and UBSan passed with leak detection off. All 48 direct-path [binary hashes](https://github.com/rasulshair/Axiom/blob/271e722d9d33fe5bd3f2ed614fbddb3e1bf54b3c/metrics/verification/native-binaries.sha256) still matched the reference. These measurements do not establish performance of the new path.

A clean Ubuntu 24.04.5 userspace passed the editable line fit, relocation and the [graph walkthrough](IR.md#running-the-graph). Both paths reported a division error at line 14, column 22 for the edited guard at O0 and O3. This was a local workflow check. No independent usage feedback was available. The [baseline review](ACCEPTANCE.md) stands. Forward scalar graphs still exclude calls, mutable state, loops and arrays.

## Observable scalar output

All [push](https://github.com/rasulshair/Axiom/actions/runs/49786974716) and [PR](https://github.com/rasulshair/Axiom/actions/runs/49786982898) checks passed on the first opt-in LLVM emitter at `271e722`. The [running mean](IR.md#updating-a-running-mean) now prints an integer, a double and a Boolean. A clean Ubuntu install produced `4`, `5.5`, `true` on both paths. Editing the new reading to 6 produced `4`, `4.5`, `false`. The [trap fixture](../tests/lit/ir/output.ax) and [native tests](../tests/ir_native.py) check skipped branches, signed zero, earlier prints and suppression of effects after a trap.

The [matrix](../metrics/verification/matrix.json) and coverage build passed 39 groups each. The 227 release checks include multiple settings per example. [Coverage](../metrics/coverage.txt) reached 96.67% of lines and 94.50% of branches. Formatting, static analysis and ASan and UBSan passed with local leak detection off. The 48 benchmark executables on the default route still matched the reference. The [timed suite](../bench/README.md#measured-revisions) predates this example. No new benchmark or fuzz run is counted here.

## Launcher comparison

The [launcher](../axiom) now accepts `graph` for a pre-optimization dump and `--via-ir` for native execution, LLVM IR and assembly. The [driver tests](../tests/driver.py) exercise both option orders, duplicate and incompatible options, a rejected program and cleanup outside the checkout. The [clean Ubuntu check](../tests/quickstart.sh) passed with a path containing spaces, the edited mean, generated code and installation relocation. This resolves an observed launcher limitation. No user report or independent adoption evidence was available.

All 39 groups passed in each [configuration](../metrics/verification/matrix.json) and the coverage build, including local ASan and UBSan with leak detection disabled. The [source coverage](../metrics/coverage.txt) was 96.67% of lines and 94.50% of branches. Compiler and runtime sources did not change. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Native comparison reliability

The launcher [push](https://github.com/rasulshair/Axiom/actions/runs/49788014006) passed but the [PR run](https://github.com/rasulshair/Axiom/actions/runs/49788026183) failed in Clang debug at `6bd26d6`. A test reused an executable as a marker. Holding its path busy reproduced the error. [Separate output paths](DEVELOPMENT.md#native-test-output-paths) passed the same experiment. The [test](../tests/ir_native.py) still checks exact output, trap locations and preservation of a preexisting file.

Each [local build](../metrics/verification/matrix.json) and the coverage build passed all 39 test groups after the change. ASan and UBSan passed with leak detection disabled locally. Confirm the new PR checks before merging.

## Mutable scalar locals

The [storage test](../tests/unit/ir.cpp) rejects slot references where a scalar value is required, an uninitialized slot and stores of the wrong type. The [native comparisons](../tests/ir_native.py) preserve snapshots, shadowing, arithmetic and updates across a branch. The [example](IR.md#following-a-mutable-binding) and its alternate branch passed with a clean Ubuntu build. The [design record](DESIGN.md#mutable-scalar-storage) explains declaration-time initialization.

All 40 groups passed in each [local configuration](../metrics/verification/matrix.json) and the coverage build after integrating the test repair at `6eb7203`. The release count is 229 checks across multiple settings. [Coverage](../metrics/coverage.txt) reached 96.63% of lines and 94.44% of branches. Local ASan and UBSan passed with leak detection off. [Analysis](../metrics/analysis.json), formatting and the 48 direct-path binary comparisons passed. The [replacement PR job](https://github.com/rasulshair/Axiom/actions/runs/49788845777) passed Clang debug. Check the latest head before merging.

## Structured scalar loops

The native marker fix at `6eb7203` passed all [push](https://github.com/rasulshair/Axiom/actions/runs/49788836065) and [PR](https://github.com/rasulshair/Axiom/actions/runs/49788845777) checks. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open. The [loop example](IR.md#following-nested-loops) captures the upper bound, resets the inner counter and skips division by zero. The original and edited walkthrough passed on clean Ubuntu. Unsupported array handling now has a [separate fixture](../tests/lit/ir/array.ax).

A fresh build of the accepted revision matched the earlier reference executable byte for byte. The [three-path comparison](DEVELOPMENT.md#comparing-native-scalar-paths) recorded [78 observations](https://github.com/rasulshair/Axiom/blob/0c261661ccbdece1c793af315c0f4785e53eb6f4/metrics/verification/scalar-paths.jsonl) for 13 distinct input hashes, two optimization levels and three compiler paths. All outputs, diagnostics and exit codes matched the expected results, including the second iteration trap and early returns. This is a correctness comparison. It adds no performance cases.

The [matrix](../metrics/verification/matrix.json) and coverage build each passed 42 groups. Local ASan and UBSan passed with leak detection off. [Coverage](../metrics/coverage.txt) reached 96.62% of lines and 94.33% of branches. Formatting and [analysis](../metrics/analysis.json) passed. The [48 reference hashes](../metrics/verification/native-binaries.sha256) matched on the direct path. The graph still lacks arrays and general calls. The 233 release checks include repeated compiler settings. The 1,000 distinct test, 500 million execution and 50 benchmark goals remain open.

## Live scalar slots

The [read-only analysis](IR.md#inspecting-live-scalar-slots) reports incoming and outgoing slot sets, dead stores, possible integer traps and prints. [Unit tests](../tests/unit/liveness.cpp) cover convergence around a back edge, both arms replacing the old value and invalid graphs. The [example](../tests/lit/ir/liveness.ax) passed on clean Ubuntu. Returning the formerly unused value made its store live without changing the trap report.

All 48 test groups passed in each [local configuration](../metrics/verification/matrix.json) and the coverage build. The 240 release checks include repeated modes. [Coverage](../metrics/coverage.txt) reached 96.75% of lines and 94.42% of branches. Local ASan and UBSan passed with leak detection off. Formatting and [analysis](../metrics/analysis.json) passed. The 78 [native observations](https://github.com/rasulshair/Axiom/blob/71ac0a75eade23e6fc801c5b1a689019beea9fbb/metrics/verification/scalar-paths.jsonl) and the 48 direct binary hashes reproduced. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Dead store elimination

The [liveness change](https://github.com/rasulshair/Axiom/commit/71ac0a75eade23e6fc801c5b1a689019beea9fbb) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/49790304127) and [PR](https://github.com/rasulshair/Axiom/actions/runs/49790312420) jobs. The [optional pass](IR.md#comparing-dead-stores) removes unread writes after convergence, remaps definitions and verifies the result. In the clean Ubuntu check, six graph stores became three and seven O0 LLVM stores became four. Both versions printed 8 and 13 and trapped at line 13, column 11.

All 51 groups passed in each [configuration](../metrics/verification/matrix.json) and the coverage build. The release inventory reports 244 checks including repeated modes. [Coverage](../metrics/coverage.txt) was 96.75% of lines and 94.40% of branches. Formatting, [analysis](../metrics/analysis.json) and ASan and UBSan passed with leak detection off locally. The [112 observations](../metrics/verification/scalar-paths.jsonl) cover 14 distinct input hashes, two levels and four routes including the accepted compiler. All matched the expected exit statuses, stdout and diagnostics. The 48 direct-path binary hashes were unchanged.

The [pass comparison](../bench/README.md#scalar-dead-store-comparison) found fewer O0 instructions on three inputs and identical O2 LLVM modules on all four. Keep the pass opt-in. There is no measured runtime improvement. The extended test, fuzz and benchmark goals remain open.

## Scalar evidence replay

The [dead store pass](https://github.com/rasulshair/Axiom/commit/bd337b72075c7b98a322bb6f5120808a96aaf292) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/49791172215) and [PR](https://github.com/rasulshair/Axiom/actions/runs/49791179937) jobs. Removing a row from a private copy of the native results initially left report generation successful. The [validator](../scripts/graph_evidence.py) now rebuilds expected inputs and rejects missing combinations, repeated routes and wrong answers even if the backends agree. The [scalar table](../metrics/RESULTS.md#experimental-scalar-graphs) comes from checked phase records. An incomplete build matrix now identifies the missing configuration.

The [evidence tests](../tests/release_evidence.py) passed all 15 cases on the complete records. All 51 groups passed in each clean matrix build and the coverage configuration, including local ASan and UBSan with leak detection off. The release build reproduced all 112 native observations. This changes how results are checked and reported, without adding new executions to the totals. [PR #6](https://github.com/rasulshair/Axiom/pull/6) awaits merge clearance.

## Independent control-flow checks

On December 16 Pacific, all [push](https://github.com/rasulshair/Axiom/actions/runs/49792509234) and [PR](https://github.com/rasulshair/Axiom/actions/runs/49792514815) jobs passed for the evidence validator at `a1c08fd`. The [new test](../tests/fuzz/flow_oracle.hpp) searches forward for reads and compares the answers with the compiler's backward analysis. It checks each remaining instruction after removing unread writes. The [fixed cases](../tests/unit/liveness.cpp) caught a deliberately omitted loop edge in a disposable build. The [generated programs](DEVELOPMENT.md#generated-control-flow) exercised the graph without running native code. The [record](../metrics/fuzz-flow-20261216T115912Z.json) and [compressed log](../metrics/fuzz-flow-20261216T115912Z.log.gz) agree on 169,667 executions with no crash artifacts or sanitizer errors.

All 52 test groups passed in each [local configuration](../metrics/verification/matrix.json) and the coverage build. Local ASan and UBSan passed with leak detection disabled. [Coverage](../metrics/coverage.txt) measured 96.75% of lines and 94.40% of branches. Formatting, [static analysis](../metrics/analysis.json), the restricted CPU regression and the clean Ubuntu quick start passed. A fresh build reproduced all [112 native observations](../metrics/verification/scalar-paths.jsonl) and [48 direct-path hashes](../metrics/verification/native-binaries.sha256). The [running mean](../examples/mean.ax) printed 4, 5.5 and true with `./axiom run examples/mean.ax --via-ir`. No independent feedback was available.

The [six archived campaigns](../metrics/RESULTS.md) total 18,836,770 executions toward 500 million. Seed replays are excluded. The 245 release checks include repeated modes and do not establish 1,000 distinct tests. There are 12 of 50 comparable benchmark cases. The [accepted compiler](ACCEPTANCE.md) remains the reference. The experimental route still excludes arrays and general calls. [PR #6](https://github.com/rasulshair/Axiom/pull/6) awaits merge clearance.

## Cross-block constant propagation

The optional [constant pass](OPTIMIZATIONS.md) replaces scalar loads only when all incoming paths agree on their literal. Conflicting loop assignments and signed-zero differences remain unknown. The pass leaves arithmetic and potential traps intact. The [native tests](../tests/ir_constants.py) compare 192 observations from 16 distinct source hashes, two optimization levels and six routes, including the accepted compiler. The [load reductions and phase measurements](../metrics/RESULTS.md#scalar-constant-propagation) compare four fixtures; LLVM O2 instruction counts do not improve. No runtime speedup is claimed.

All 58 test groups passed in each [local configuration](../metrics/verification/matrix.json) and the coverage build. The release inventory counts 252 checks, including repeated modes. [Coverage](../metrics/coverage.txt) measured 96.77% of lines and 94.30% of branches. Formatting, [static analysis](../metrics/analysis.json), ASan and UBSan passed with local leak detection disabled. The clean Debian 13 minimal build passed the [quick start](../metrics/verification/constant-quickstart.log), including an edited constant-branch example and relocated installation. The existing 112 native observations and all 48 direct-path binary digests matched their archives. No independent user feedback was available. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open. The experimental path still excludes arrays and general calls, and the extended test, fuzz and performance goals remain open.

## Independent graph execution

The constant pass at [f4c68cf](https://github.com/rasulshair/Axiom/commit/f4c68cf0b9b7153fadc8494899251a1afc7a26e3) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50031249996) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50031259660) jobs. The [execution oracle](../tests/fuzz/execute_oracle.hpp) independently interprets no-parameter integer and Boolean graphs. Compare block paths, printed values, return values, signed-integer traps and exhaustion of a fixed block budget with both passes off, individually on and combined. [Six fixed tests](../tests/unit/execute.cpp) cover the interpreter and the comparison, including a deliberately changed literal in a valid graph.

The [December 17 campaign](../metrics/fuzz-execute-20261217T102844Z.json) completed 228,124 executions with no sanitizer error or crash artifact. The [compressed log](../metrics/fuzz-execute-20261217T102844Z.log.gz) records the same final count. The seven archived campaigns total 19,064,894 executions. The bounded interpreter does not run LLVM, native code or floating-point programs. The separate native comparisons remain required.

All 64 groups passed in each [local configuration](../metrics/verification/matrix.json) and the coverage build. Local ASan and UBSan passed with leak detection off. [Coverage](../metrics/coverage.txt) was 96.86% of lines and 94.42% of branches. Formatting, analysis and the restricted CPU regression passed. The compiler executable hash remained unchanged. The 258 release checks include repeated modes; 1,000 distinct tests and 50 benchmark cases remain open. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Verified scalar calls

The bounded graph tests at [c292fcf](https://github.com/rasulshair/Axiom/commit/c292fcf482afbf88e0044faa776c657530fdd174) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50034301909) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50034309582) checks. The experimental path now supports forward and recursive calls with scalar parameters and scalar results. The [whole-program verifier](DESIGN.md#scalar-calls-and-program-verification) checks the entry signature, duplicate names, call targets, argument count and types and return type. Calls remain potentially trapping effects even when their result feeds a dead store.

The [native call comparison](../metrics/verification/call-paths.jsonl) recorded 72 observations for six distinct hashes, two levels and six routes including the accepted compiler. All expected returns, outputs and trap locations matched, including mutual recursion, argument traps and callee traps. The existing 192 constant and 112 scalar observations reproduced. All 48 direct-path executable hashes remain identical to the accepted baseline. The [clean Debian 13 quick start](../metrics/verification/call-quickstart.log) exercised the [example](IR.md#calling-another-scalar-function), edited an argument and relocated the local install. No independent feedback was available.

The [five configurations](../metrics/verification/matrix.json) and coverage build passed all 69 groups, including 264 release checks across repeated settings. [Line coverage](../metrics/coverage.txt) was 96.54% and branch coverage 93.57%. ASan and UBSan passed with local leak detection disabled, and formatting, [analysis](../metrics/analysis.json) and the restricted CPU regression passed. The graph interpreter remains single-function integer and Boolean only. Arrays, procedures with void returns and math built-ins still use the direct backend. The 1,000 distinct test, 500 million fuzz and 50 benchmark goals remain open. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Constant fact retention

The scalar call change at [8372f57](https://github.com/rasulshair/Axiom/commit/8372f5737a37f036e337b0c883390f922d78915c) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50035407250) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50035626122) jobs. Constant propagation previously retained dead snapshots across every later block. A backward may-read analysis now filters entry facts while preserving snapshots used along loop back edges. The [unit regression](../tests/unit/constants.cpp) checks the retained fact bound for 1,000 sequential branches and reuse of a pre-loop snapshot.

The [scaling comparison](../metrics/RESULTS.md#constant-analysis-scaling) measured identical optimized dumps with the baseline and new compiler. On the 1,000-branch example the five-run median peak RSS fell from 169,908 KiB to 52,496 KiB and median process wall time from 297.74 ms to 32.56 ms on the recorded host. The candidate without constant propagation used 52,316 KiB and 23.08 ms. This is compiler-process evidence for the generated family, not numerical runtime or arbitrary-program performance.

The [saved corpus replay](../metrics/verification/constant-corpus-replay.log) passed under ASan and UBSan. A fresh [campaign](../metrics/fuzz-execute-20261217T105050Z.json) recorded 206,577 executions with no sanitizer finding or crash artifact. The eight archived campaigns total 19,271,471 executions; the corpus replay is excluded. All 376 native observations and 48 direct binary hashes reproduced. All 71 groups passed in each [local configuration](../metrics/verification/matrix.json) and coverage build. Source line coverage was 96.61% and branch coverage 93.66%; local leak detection remained off. Formatting, static analysis, the restricted CPU regression and the separate campaign-record checks passed. The 266 release checks include repeated settings; the extended targets remain open. No independent feedback. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Typed scalar mathematics

The constant-retention change at [648b92b](https://github.com/rasulshair/Axiom/commit/648b92ba0dd6d3712614f6c83f64d21ce224ee43) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50037750919) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50037761540) jobs. The experimental graph now handles square root, absolute value, minimum, maximum and monotonic clock reads using the reference LLVM operations. Clock reads remain potentially trapping effects. The [48 native observations](../metrics/verification/builtin-paths.jsonl) cover four source hashes, both optimization levels and six routes. Expected answers include signed zero, integer minimum, NaN handling, traps in arguments and an unused clock read. The previous 376 observations and 48 direct-path binary digests reproduced exactly.

All 73 groups passed in the five [local build configurations](../metrics/verification/matrix.json) and coverage build. The release inventory counts 269 checks including repeated settings. [Line coverage](../metrics/coverage.txt) was 96.46% and branch coverage 93.88%. Local ASan and UBSan passed with leak detection disabled. Formatting, [static analysis](../metrics/analysis.json), the restricted CPU regression and the separate release-evidence checks passed. The [clean Debian 13 quick start](../metrics/verification/builtin-quickstart.log) exercised magnitude, clipping and monotonic time with an edited input and the relocated installation. No independent usage feedback. The experimental route still excludes arrays and void procedures. The extended test, fuzz and benchmark targets remain open. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Scalar procedures

The math built-ins at [6c46f38](https://github.com/rasulshair/Axiom/commit/6c46f38f5c20c9b33c90b933142a3a05145d6abc) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50039438561) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50039448995) jobs. The experimental graph represents void calls as effects without result values. Implicit and explicit void returns preserve all evaluated expressions. Scalar expression statements can discard a result without discarding a trap or call. The [60 recorded outcomes](../metrics/verification/procedure-paths.jsonl) match five distinct sources against independent expected output, status and diagnostics at two levels and six routes, including the accepted compiler. All previous 424 native observations and 48 binary digests reproduced. The [clean quick start](../metrics/verification/procedure-quickstart.log) exercised early return, recursive countdown, modified input and a relocated local installation.

All 76 groups passed in the [five local configurations](../metrics/verification/matrix.json) and coverage build; 273 release checks include repeated modes. [Coverage](../metrics/coverage.txt) measured 96.52% of lines and 94.30% of branches. ASan and UBSan passed with local leak detection off. Formatting, static analysis, the restricted CPU regression and the separate release-evidence tests passed. No independent usage feedback. The experimental graph still excludes fixed-shape array references. Extended test, fuzz and benchmark targets remain open. [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## Fixed-shape numerical arrays

The procedure change at [f4244bd](https://github.com/rasulshair/Axiom/commit/f4244bd0969660f59f817ef9559fa25870674969) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50040745526) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50040752488) jobs. The experimental graph now accepts fixed-shape array parameters and local arrays, with explicit ordered dimension checks, element loads/stores and lifetime ends. The [array verifier](DESIGN.md#fixed-array-references-and-lifetimes) enforces shapes, writable references, checked access operands and matching ownership at control-flow joins and back edges. Heap and stack arrays are initialized on every declaration visit. The graph lowers heap cleanup on early and normal returns.

The [96 archived outcomes](../metrics/verification/array-paths.jsonl) compare eight distinct source hashes at two levels and six routes, including line fit, dot product, matrix transpose, aliasing and exact bounds diagnostics. The separate positive unchecked tests and [heap audit](../tests/array_lifetime.c) check native results, four observed allocations, maximum live depth two and reverse-order cleanup at O0/O3. No general leak-detection claim. All earlier 484 native observations and 48 default executable digests reproduced. The [independent C++ comparison](../tests/differential.py) now includes 60 graph checks across all examples and benchmark families with five different settings. Those are repeated-mode correctness checks, not additional benchmark cases.

All 81 groups passed in each [local configuration](../metrics/verification/matrix.json) and the coverage build. The release inventory counts 338 checks including repeated settings. [Line coverage](../metrics/coverage.txt) measured 96.37% and branch coverage 93.77%. Local ASan and UBSan passed with leak detection disabled. Formatting, static analysis, restricted CPU regression and the separate verification-record tests passed. The [clean Debian quick start](../metrics/verification/array-quickstart.log) used `./axiom run examples/fit.ax --via-ir --ir-cprop --ir-dse` to produce slope 2, intercept 1 and prediction 11; changing the prediction coordinate to 6 produced 13. No independent feedback. The graph does not assume non-aliasing array arguments or force loop vectorization, and still rejects a discarded array-valued expression. No runtime improvement has been established for this path. Extended targets remain open; [PR #6](https://github.com/rasulshair/Axiom/pull/6) remains open.

## First numerical graph runtime comparison

The array graph passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50042268912) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50042281552) jobs. The [paired raw observations](../metrics/verification/graph-runtime.jsonl.gz)
compare the array graph revision [6e5126c](https://github.com/rasulshair/Axiom/commit/6e5126c616adaa7ad6ab090ed7248bd0aa9848a5)
with the direct backend and independently compiled C++ on the existing
twelve workload shapes. All 588 measured processes and 84 warmups returned
matching checksums. The [table](../metrics/RESULTS.md#numerical-runtime-on-the-experimental-graph)
keeps bounds checked and explicitly unchecked modes separate, with and
without both scalar passes. The checked 128-by-128 matmul raw graph median
was 2.497 times the direct backend; the unchecked ratio was 1.928. Other
cases include both directions of difference. This shared-host comparison
does not establish a causal speedup, and the experimental path remains
opt-in. The [measurement protocol](../bench/README.md#experimental-graph-runtime-comparison)
records the paired rotation, full timing observations, host and provenance.
No new benchmark cases are counted. All 81 groups passed again in the five local configurations, including the sanitizer build. Compiler source and coverage evidence are unchanged. The report validation checks completeness, executable/output identity and valid timings.

## Source contract on the graph path

The paired runtime report at [ceeec13](https://github.com/rasulshair/Axiom/commit/ceeec13c5c56bbb681f5685ddbb5eaca628c5574) passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50043318686) and [PR](https://github.com/rasulshair/Axiom/actions/runs/50043328252) jobs. [BUG-005](BUGS.md) tracked a valid source form rejected by the graph builder: an expression statement that merely names an array. The direct compiler already accepted it. The graph now discards a borrowed or local reference without loading an element or extending its lifetime. The [fixture](../tests/lit/ir/array.ax) prints 8 on both paths at O0/O3. An injected unsupported internal expression still rejects the entire graph/liveness dump rather than emitting a valid-looking prefix.

The [syntax and type suite](../tests/errors.py) now compares the two driver routes for each of the existing 86 invalid source fixtures and verifies preservation of a pre-existing output. These are additional routes for existing tests, not additional unique tests. All 81 groups passed in the five [local configurations](../metrics/verification/matrix.json) and coverage build (338 inventoried checks including repeated modes). [Coverage](../metrics/coverage.txt) measured 96.34% lines and 93.64% branches; local ASan and UBSan passed with leak detection disabled. Formatting, static analysis, restricted CPU regression and all 580 archived native observations and 48 direct-path binary digests reproduced. The [clean quick start](../metrics/verification/contract-quickstart.log) passed the discarded-array fixture, line fit and relocated installation. No independent feedback. The graph remains opt-in.

## Closed-program array alias proof

The contract fix at [e5a66d7](https://github.com/rasulshair/Axiom/commit/e5a66d711064d226115acddd9f4e60295384a439)
passed all [push](https://github.com/rasulshair/Axiom/actions/runs/50044420625) and
[PR](https://github.com/rasulshair/Axiom/actions/runs/50044432991) jobs.
The opt-in graph now derives conservative LLVM noalias attributes from the
verified whole-program array reference model. A repeated argument or multiple
forwarded array parameters suppress the promise for the callee; local arrays
own independent storage. The [regression](../tests/lit/ir/array_alias.ax)
checks attributes and native results with disjoint, overlapping and recursive
calls. All 24 new [native observations](../metrics/verification/alias-paths.jsonl)
and 580 archived observations matched; all 48 default-path executable hashes
remained identical to the accepted baseline. The restricted CPU check now
also runs a graph-compiled matrix multiplication without AVX-512F.

The [paired runtime records](../metrics/verification/alias-runtime.jsonl.gz)
contain 300 measured runs and 60 warmups on the existing twelve workload
shapes. Every run matched the independent C++ checksum. The measured compiler
source maps differ only in lowering. At matrix extent 128 the checked
after/before median ratio was 0.497, and unchecked 0.548. At extent 1024,
the ratios were 1.073 and 1.165 (slower). The [kernel IR and assembly records](../metrics/verification/alias-codegen.json.gz)
show two pointer-order comparisons disappearing in the selected matmul, SAXPY
and stencil kernels; LLVM's eight-lane vectorization width remained unchanged
on this host. These static code-generation observations use no-inline builds,
not the timed executables, and do not prove a universal performance gain.
Ordered dot-product reduction remained scalar. Both positive and adverse
results appear in the [generated report](../metrics/RESULTS.md#paired-alias-proof-runtime).
No additional benchmark cases are counted.

All 81 CTest groups passed in the five [local configurations](../metrics/verification/matrix.json)
and coverage build; 339 inventoried checks include repeated flags. Coverage
was 96.34% of lines and 93.71% of branches. Local ASan and UBSan passed with
leak detection disabled, as did formatting, static analysis, 45 evidence
checks and the [clean quick start](../metrics/verification/alias-quickstart.log).
No independent usage feedback. The direct backend remains unchanged;
experimental passes and the graph are opt-in. [PR #6](https://github.com/rasulshair/Axiom/pull/6)
remains open pending merge clearance.

## Independent generated-array verification

The graph alias proof at [fac5e55](https://github.com/rasulshair/Axiom/commit/fac5e55b131a81a78ce89b822ec6c8f39d4a8464)
passed all four [push CI](https://github.com/rasulshair/Axiom/actions/runs/50046106515)
jobs. All four [PR CI](https://github.com/rasulshair/Axiom/actions/runs/50046117268)
jobs also succeeded; the development branch has not been merged.

The [bounded source model](../tests/fuzz/array_oracle.hpp) independently calculates
array updates, zero initialization, signed-zero bit patterns, scalar snapshots,
scope exit, early return and the first failing bounds check. It compares exact
results and trap metadata with the graph interpreter, and checks that both
scalar passes individually and together preserve graph behavior. The two
new [fixed tests](../tests/unit/execute.cpp) cover the generated cases and
detect an intentional changed floating-point literal. The campaign does not
run LLVM or native code and does not model borrowed parameter aliasing; the
separate native suites cover that behavior.

The [campaign](../metrics/fuzz-array-20261217T112106Z.json) and [raw log](../metrics/fuzz-array-20261217T112106Z.log.gz)
record 253,106 executions in 901.38 seconds (898.10 CPU seconds) with no
crash artifacts or sanitizer findings. The recorded compiler source hashes
match [6e5126c](https://github.com/rasulshair/Axiom/commit/6e5126c616adaa7ad6ab090ed7248bd0aa9848a5);
the test-only oracle files have separate hashes. All 813 saved input files
were preserved in the [corpus archive](../metrics/verification/array-corpus.tar.gz).
The current sanitizer-instrumented graph frontend replayed those inputs:
[814 executions](../metrics/verification/array-corpus-replay.log.gz) without
findings, excluded from cumulative counts. Nine distinct campaign logs now
total 19,524,577 executions towards 500 million.

All 83 test groups passed in each of the five [local configurations](../metrics/verification/matrix.json)
and coverage build. The 341 release checks include repeated modes; the 1,000
distinct-test target is not established. Coverage remained 96.34% lines and
93.71% branches. Local ASan and UBSan passed with leak detection disabled.
Formatting, static analysis, 13 campaign record tests and 50 release-evidence
checks passed, and all eight reports reproduced twice from the staged tree.
Compiler/runtime source did not change from the preceding validated alias
revision. The benchmark count is still 12 of 50. No independent usage feedback.
The opt-in backend is not the default and the main revision remains the
accepted v1.0 reference.

## SIMD boundary correctness

The independent array model at [5e6eeaf](https://github.com/rasulshair/Axiom/commit/5e6eeafa802c1c9c83d1ce68b1529388eaec2995)
passed all four [push CI](https://github.com/rasulshair/Axiom/actions/runs/50047223086)
jobs. All four [PR CI](https://github.com/rasulshair/Axiom/actions/runs/50047228395)
jobs also succeeded.

The [rectangular matrix and alias fixture](../tests/lit/ir/simd_tails.ax)
checks ten widths from 1 to 65, including lengths shorter than a vector,
exact widths and nonmultiples. Every element of the product and subsequent
full/partial scaled rows is checked against an [independent model](../tests/ir_simd.py);
odd row strides are not assumed to be vector-aligned. The shift case deliberately
reads an earlier store when both arguments alias. The cancellation-sensitive
sum checks ordered addition. The [80 archived native outcomes](../metrics/verification/simd-paths.jsonl.gz)
cover eight routes including the accepted reference. All matched the model.
The separate 65-column hot-kernel inspection preserves the LLVM IR, remarks
and AVX2 assembly: four-lane operations, 8-byte-aligned vector loads/stores,
packed YMM arithmetic, conservative alias attributes and an ordered scalar
reduction. This does not establish a speedup or add performance cases.

All 83 test groups passed in the five [local configurations](../metrics/verification/matrix.json)
and coverage build; 342 inventoried checks include repeated modes. Coverage
remained 96.34% lines and 93.71% branches, and local ASan/UBSan passed with
leak detection disabled. The compiler executable hash is unchanged from the
alias revision. Formatting, static analysis, and 55 evidence checks passed.
The [clean quick start](../metrics/verification/simd-quickstart.log) now
exercises the width-17 example with checked graph execution and explicit AVX2
inspection via the documented direct compiler command. The wrapper help
describes typed graph compilation, not just scalar compilation; its
checked-only execution policy remains unchanged. The [inspection guide](IR.md#vector-tails-and-alias-dependencies)
gives runnable commands. No independent usage feedback.

## Explicit matrix tiling

The SIMD change at [ab7d4e0](https://github.com/rasulshair/Axiom/commit/ab7d4e08e5207b39a27c9e05bc60cc21c2de5d7c)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50048339230)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50048345383) CI jobs.
The [tile generator](../bench/compare_tiling.py) produces disjoint local
matrices and clamps partial i, k and j tiles. Every output accumulates k in
increasing order. The [regression](../tests/ir_tiling.py) compares 140 native
outcomes across two patterns, five extent/tile settings, both source variants
and seven routes, including the accepted compiler’s O0 path. The Python and
C++ models agree, with every element checked by its binary64 digest. Both
intentionally damaged programs were rejected by the oracle. The [raw
correctness log](../metrics/verification/tiling-correctness.log) and
[provenance](../metrics/verification/tiling-correctness.json) are archived.

The [paired measurements](../metrics/verification/tiling-runtime)
include all 448 samples and 56 warmups over seven extent/tile settings and
four routes, with the same input and compilation flags for each pair. All
28 tiled medians were slower on the recorded host (1.039–3.796× untiled time).
The [report](../metrics/RESULTS.md#explicit-matrix-tiling-experiment) retains
both the distributions and the adverse results. It is a source-level
experiment, not a compiler optimization; no claim of a cache improvement
or new C++ performance baseline is made. The generated 3-by-3 worked example
and edited program passed a [fresh Debian 13 quick-start build](../metrics/verification/tiling-quickstart.log)
in a path with spaces, including LLVM inspection. No independent usage
feedback was available.

All 84 test groups passed in each of the five [local configurations](../metrics/verification/matrix.json)
and the coverage build. The existing release inventory remains 342 checks,
including repeated modes; the new matrix outcomes are reported separately.
[Coverage](../metrics/coverage.txt) remained 96.34% lines and 93.71% branches.
Local ASan and UBSan passed with leak detection disabled. The first build
using an extracted GCC 13 toolchain encountered a local shared C++ library
ABI mismatch with the Debian LLVM/GTest packages; linking the distribution’s
compatible shared libstdc++ and rerunning the entire matrix resolved it
without a source change. Formatting and [static analysis](../metrics/analysis.json)
passed, and all 48 direct-path binary digests reproduced against the accepted
compiler. The report replay retains both timing distributions and the
pre-existing fuzz and benchmark totals.

## Full-width inner loop experiment

The [explicit tiling change](https://github.com/rasulshair/Axiom/commit/6726aec33ff8a9ec724c0d9374b254ad401f6c8b)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50279289798)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50279296068) CI jobs. Keeping
j full-width while blocking i and k is a separate source alternative. The
[regression](../tests/ir_row_blocks.py) matched 70 native outcomes against
both scalar models, including the accepted reference, small partial tiles,
cancellation-sensitive additions and nonzero initial output. The new
[recorded timings and raw mnemonic traces](../metrics/verification/row-blocks-runtime)
compare the same three variants through checked and unchecked graph routes.
All 108 measured processes and 18 warmups produced the expected entire
matrix. At extent 128 with tile 32, the three-axis hot kernel had no packed
add/multiply operations and LLVM reported unsuccessful vectorization. The
row/k variant recovered eight-lane vectorization remarks and packed
arithmetic in both routes. The [timing and codegen report](../metrics/RESULTS.md#full-width-inner-loop-experiment)
retains all six paired comparisons: row/k medians were 0.732–1.014× untiled,
with five faster and one slower in this experiment. No universal speedup or
causal cache claim follows from these shared-host observations. The default
compiler is unchanged, and tiling is not an automatic transformation.
The [editable example](../bench/README.md#keeping-the-full-width-inner-loop)
passed [native execution and assembly inspection](../metrics/verification/row-blocks-quickstart.log)
with the fresh quick-start compiler. No independent user feedback was available.

All 85 test groups passed in every [local configuration](../metrics/verification/matrix.json)
and the coverage build. The pre-existing release inventory is 342 checks
including repeated configurations; the added native comparison outcomes are
reported separately. [Coverage](../metrics/coverage.txt) remained 96.34%
lines and 93.71% branches. ASan and UBSan passed with local leak detection
disabled. Formatting and [static analysis](../metrics/analysis.json) passed.
The compiler and runtime sources are unchanged from the verified baseline.
No new fuzz executions or multi-language baseline cases are counted.

## Bounded worker-team prototype

The [row/k-block change](https://github.com/rasulshair/Axiom/commit/cd9d2cf81febf6980b4c2f271545f60ae7f61482)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50280590978)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50280599064) CI jobs.

The [standalone runtime](../runtime/axiom_parallel.c) introduces reusable,
synchronous worker teams with a caller-inclusive cap of 32, exact contiguous
range partitioning and rollback to serial execution on initialization
failure. A reentry regression initially failed on the prototype; the fix
rejects nonempty overlapping dispatch before executing any callback. The
[tests](../tests/parallel_runtime.c) exercise concurrent independent teams,
partial setup failures, zero and uneven ranges, SIZE_MAX endpoints and
reuse/teardown; they also reject nested and externally overlapping dispatch.
The exact integrated source passed the [independent ASan/UBSan, GCC release,
TSan and coverage checks](../metrics/verification/parallel-runtime.json).
The local ASan run disabled leak detection. Coverage for the runtime source
alone was 98.51% lines and 96.43% branches; the compiler remains measured
separately. The opt-in target built from a fresh test-disabled configuration,
and the default minimal configuration omitted it. All 48 direct native
binary digests still matched the accepted compiler. No Axiom code is
parallelized and no user-facing compiler option or new semantics is enabled.
All 86 test groups passed in each of the five [local configurations](../metrics/verification/matrix.json)
and in the coverage build, with compiler coverage unchanged at 96.34% lines
and 93.71% branches. Formatting and compiler static analysis passed; runtime
static analysis had no user-code diagnostics. The 342-check release inventory
is unchanged and includes repeated modes.
The [design](DESIGN.md#bounded-worker-team-prototype) records the callback
and lifetime restrictions. No independent usage feedback.

## Runtime dispatch measurement

The [bounded team change](https://github.com/rasulshair/Axiom/commit/f2ff0195441f87bfca547a0248dcbed2a61d14ed)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50283121122)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50283127983) CI jobs.
The [standalone callback](../bench/cpp/parallel_dispatch.c) computes disjoint
elementwise output, checks every value and resets the output before the next
dispatch. A deliberately incorrect multiplier was rejected by the oracle.
The [raw samples](../metrics/verification/parallel-dispatch.jsonl) record
32 process starts, 32 first dispatches, 160 reused dispatch times and
destruction for the two extents, four worker counts and four rotated rounds
on eight pinned logical CPUs. Every result was verified and no setup fallback
occurred in a timed process. At 1,024 elements, reused parallel medians were
90.007–537.995× serial; at 1,000,000 elements, two, four and eight workers
were 0.627×, 0.436× and 0.564× serial, respectively. Setup and teardown
costs are separate, and dispersion is visible in the
[report](../metrics/RESULTS.md#creation-and-reused-numerical-dispatch).
These results support investigation of large independent work with reused
teams, not a general profitability threshold or Axiom-language speedup.
The comparison does not add cases to the multi-language baseline.

The [numerical smoke test](../tests/parallel_dispatch.py) exercises nine small
full-output cases and eight invalid arguments; its assertions concern
correctness rather than timing. The [reproduction command](../bench/README.md#bounded-runtime-dispatch)
builds the standalone experiment and records a fresh set of results. No
independent usage feedback. The exact small numerical smoke cases also passed
[Clang ThreadSanitizer](../metrics/verification/parallel-dispatch-tsan.json).
All 87 groups passed each of the five [local configurations](../metrics/verification/matrix.json)
and the coverage build; local ASan/UBSan passed (leak detection off).
Compiler coverage remains 96.34% lines and 93.71% branches, quality passed.
No compiler loop is parallelized.

## Read-only independent-loop legality analysis

The [numerical dispatch measurement](https://github.com/rasulshair/Axiom/commit/e2124bc1e478354db543108bb7c3c2ee031d4c74)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50284497797)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50284505267) CI jobs.
The [verified-graph analysis](../src/ir/parallel.cpp) accepts only a narrow
canonical constant-bounded one-dimensional loop with disjoint read/write
references, exact induction indexing and nontrapping arithmetic. It leaves
any uncertain graph serial. During review, a verified synthetic graph
exposing its header SSA value after the loop was misclassified; the
[test](../tests/unit/parallel.cpp) reproduced this and the fix rejects uses
of loop-defined values outside the loop. Verified nonunit and unsupported
outside-capture mutations are also rejected. No generated program runs in
parallel.

The read-only command `./axiom parallel examples/parallel.ax` shows two
candidates and the ordered scalar sum's serial rejection. The
[fresh quick-start workflow](../metrics/verification/parallel-proof-quickstart.log)
in a path with spaces confirmed the displayed locations, graph stores and
expected outputs `20`, `204`; editing the input produces `22`, `238`.
The minimal build still omits the experimental runtime library. The
[independent C++ reference](../bench/cpp/parallel_example_reference.cpp) computes the result
using the closed-form sum. It is separate from the historical benchmark reference
to preserve exact archived source provenance. All 48 direct native benchmark digests match
the accepted compiler; no new timed baseline cases or fuzz campaigns are
counted. The [CLI test](../tests/parallel_proof.py) preserves existing output
files and rejects invalid input without a partial plan. No independent
user feedback. Compiler coverage is 96.30% lines and 92.66% branches;
analysis source coverage is 95.73% lines and 82.74% branches. All 104
CTest groups passed the five [local configurations](../metrics/verification/matrix.json)
and the coverage build. The release inventory contains 371 checks with
repeated modes; it is not a distinct-test total. ASan/UBSan passed with local
leak detection off, and formatting/static analysis passed. See
[coverage](../metrics/coverage.txt) and [design](DESIGN.md#read-only-independent-loop-legality-analysis).


## Explicit native parallel lowering

The [guarded proof](https://github.com/rasulshair/Axiom/commit/21cab86b4427a908230d9973e17d2f458671acc9)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50288089345)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50288097630) CI jobs.
The graph compiler can now outline an exact post-pass verified independent
loop with the explicit bounded worker flag. The single process-owned
team passes through internal calls, waits synchronously, and destroys
normally; one worker and all uncertain loops keep their serial behavior.
The direct compiler does not link the separate archive. A startup
failure selects serial execution before any callback, as demonstrated by
an injected failure when linking a real generated object.
The [native tests](../tests/parallel_codegen.py) compare complete outputs
for four lengths, worker requests 1/2/4/8, O0/O3, scalar passes, recursive
calls, ordered FP, aliasing and checked traps.

A separate [instrumented native check](../metrics/verification/compiled-parallel-race)
explicitly marks the emitted LLVM definitions for ThreadSanitizer,
confirms load/store instrumentation within the outlined function and
executes four cases checking 24,836 outputs. No race diagnostic was
recorded; this does not prove all programs race-free. The
[compiled comparison](../metrics/verification/compiled-parallel.jsonl)
records 32 processes, 32 first and 160 reused kernel calls on eight
pinned logical CPUs. Every call checks every output outside its timer.
At 1,024 elements, 2/4/8 requested workers gave 81.428/160.437/282.235×
the serial reuse median. At 1,000,000 elements, the ratios were
0.476/0.420/0.480×. Four requested workers had a median of 299.827 μs
versus 713.578 μs serial, with wide dispersion. Setup and teardown
are outside the source-level timer, and actual workers after fallback
were not instrumented. These are not automatic profitability estimates
or new comparative multi-language cases.

A [fresh test-disabled workflow](../metrics/verification/compiled-parallel-quickstart.log)
in a path containing spaces confirmed the default archive is absent,
the explicit option builds it, the example prints 20 and 204,
edited input prints 22 and 238, LLVM and assembly show expected calls,
and relocation of the optional install preserves results. Try
`./axiom run examples/parallel.ax -O3 --via-ir --parallel-workers=4`.
No independent user feedback. The [five configurations](../metrics/verification/matrix.json)
and coverage build each passed 105 groups. Local ASan/UBSan passed (leak
detection off); compiler coverage is 96.45% lines and 92.73% branches.
[Formatting and static analysis](../metrics/analysis.json) passed.
The 371-check release inventory includes repeated modes and does not
include every new grouped test. No language semantics changed.
See the [design](DESIGN.md#explicit-native-parallel-lowering).

## Local compiler playground

The [native outlining change](https://github.com/rasulshair/Axiom/commit/ac57c965a4b407dfbcff06399201c1ade8acf6e1)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/50289868571)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50289875115) CI jobs.
The [local playground](PLAYGROUND.md) uses actual compiler output, not a
model of the language. Choose a source example and inspect typed IR,
control-flow edges and their source locations; select the scalar passes
or view LLVM IR and assembly with either compiler path. The viewer
supports diagnosis and correction of malformed source and does not
execute compiled programs. It has an allowlisted inspection-only endpoint,
strict loopback Host/Origin/session checks, source/output/time limits,
and no external requests. This is not a sandbox for malicious source.

The [real browser test](../metrics/verification/playground-browser.log)
with Chromium 156.0.8078.149 verified rendered control-flow edges and
instruction navigation, edited source, before/after Axiom passes, both
LLVM paths/assembly, a malformed return and recovery, and a 390 px
viewport. No page errors or external requests were observed. The
[record](../metrics/verification/playground-browser.json) pins exact
viewer/test files and compiler binary. The [CLI smoke log](../metrics/verification/playground-local.log)
shows start/stop from a test-disabled checkout, loopback-only access,
real ordered graph edges and error recovery. Try
`./axiom check examples/mean.ax`, then `python3 -m playground.server`;
open the printed loopback URL. No independent user feedback.
The [adapter, HTTP and process-bound checks](../tests/playground.py)
are included in the 106 CTest groups that passed all five
[local configurations](../metrics/verification/matrix.json) and the
coverage build. The sanitizer configuration passed with local leak
detection disabled; compiler coverage remains 96.45% lines and 92.73%
branches, not viewer coverage. Formatting/static analysis passed.

The playground commit `7ce0e9c` passed all four jobs in both
[push CI](https://github.com/rasulshair/Axiom/actions/runs/50292265718)
and [PR CI](https://github.com/rasulshair/Axiom/actions/runs/50292271920)
at that exact revision.

## Generated native differential evidence (December 18 Pacific)

The [generated suite](../tests/parallel_generated.py) checks 56 distinct
source programs in five native modes against independent expected
stdout, stderr and exit status, including exact signed zero (the initial
integer oracle required correction for unary-negated zero). Twenty
programs are outlined and 36 must remain serial; six exercise precise
checked-trap diagnostics. Other cases span multiple outputs, overwrites,
nonmultiple lengths, heap allocation at 8193 elements, forwarded/same
aliases, shifted reads, dynamic zero bounds and ordered reductions.
The [raw structured record](../metrics/verification/parallel-generated.jsonl)
pins source and emitted IR hashes and all 280 mode outcomes.
The [validator](../scripts/parallel_generated_evidence.py) rejects
incomplete or inconsistent evidence. These are distinct generated
programs, not new fuzz campaigns; the release inventory includes
repeated modes and is not a distinct-test total.

All 107 CTest groups passed in each of five
[configurations](../metrics/verification/matrix.json) and the
[coverage build](../metrics/coverage-tests.log); ASan/UBSan passed with
local leak detection disabled. Compiler source coverage is
96.45% lines and 92.77% branches. Formatting/static analysis passed;
all 48 accepted direct-path executable digests matched the reference.
No compiler C++ source was changed for this checkpoint.

The generated differential evidence was published at
[143c9a3](https://github.com/rasulshair/Axiom/commit/143c9a3b6cdb57db5d33e47178b08413e7ccdb2f).
The 107 evidence checks, eight-report replay and exact staged tree
verification passed locally; hosted CI for this revision must be checked
separately.

## Working technical evaluation

The [technical report](PAPER.md) traces the direct and graph compiler paths,
describes the proof and optimization choices, and records the actual
baseline, negative cache-blocking results, requested-worker timings,
generated comparisons, browser workflow and reproduction commands.
It is a provisional evaluation of the measured revisions, not a
release declaration or a replacement for the specification.

## Matched vector-tail and array-boundary benchmarks (December 19 Pacific)

The fresh build of development at `fe6d202` passed the original 107 release
CTest groups and reproduced all eight archived reports twice. Push
[CI](https://github.com/rasulshair/Axiom/actions/runs/50294270345) and
[PR CI](https://github.com/rasulshair/Axiom/actions/runs/50294276850)
passed at that exact head. The accepted reference `d0daefd` was built
separately in a clean worktree.

The [new workload and protocol](../bench/README.md#matched-repeated-saxpy-boundary-workloads)
cover 15 distinct repeated SAXPY sizes in five triplets, including
nonmultiple SIMD lengths, 32 and 512 KiB two-array working sets and the
64 KiB per-array storage boundary. Six modes run on one CPU, including
C++, scalar Python, NumPy, direct checked and unchecked Axiom and the
opt-in graph unchecked path. A separate accepted-compiler execution
was checked for every case. All 720 mode observations (90 warmups,
630 measured) and all 15 reference outputs matched the independent
signed arithmetic oracle byte-for-byte. A preflight was superseded
after formatting the source, and is excluded from these counts.
[Raw samples](../metrics/verification/boundary-bench.json) include the
source and binary hashes, raw timing lines, process wall times and
full output hashes, which the [replay validator](../scripts/boundary_evidence.py)
reconstructs. The [14 focused tests](../tests/boundary_checks.py) passed,
including corrupted or missing evidence mutations. The edited 9-element
example printed the independently expected nine values.

The new cohort is separate from the 12-case historical comparison.
Eleven of 15 direct unchecked medians met the 1.3× C++ target. The
ratios ranged from 0.940 to 3.658×, with the greatest regressions at
31–33 elements. Small timings include repeated loop overhead, and
hardware cache misses and allocation latency were not separately
measured. The original benchmark totals are preserved; the combined
inventory has 27 distinct comparable workloads. The independent
numerical result is required before a performance sample is accepted.

All 108 CTest groups passed in each of five
[configurations](../metrics/verification/matrix.json) and the
[coverage build](../metrics/coverage-tests.log); ASan/UBSan passed with
local leak detection disabled. Compiler coverage remains 96.45% lines
and 92.77% branches. Formatting and static analysis passed; all 48
accepted direct-path executable hashes matched. No compiler implementation
changed in this measurement checkpoint.

## Experimental LLVM loop schedule (December 19 Pacific)

The boundary benchmark checkpoint was published at
[32d71c9](https://github.com/rasulshair/Axiom/commit/32d71c9d4ec843c7eb0d36a63be00fe4b4490532).
All four hosted jobs passed in both [push CI](https://github.com/rasulshair/Axiom/actions/runs/50476993135) and [PR CI](https://github.com/rasulshair/Axiom/actions/runs/50476997375) at that exact revision.
The opt-in `--ir-unroll=none|late` switch is restricted to optimized
native graph compilation. It changes LLVM scheduling, not the Axiom
language or handwritten scalar passes. The [paired archive](../metrics/verification/unroll-bench.json)
contains 600 full-output-checked processes (75 warmups, 525 measured) on
the same 15 shapes and complete emitted IR/assembly at n=32. The
default graph emitted 216 scalar adds and no packed adds in the timed
region; late unrolling emitted 64 packed adds and no scalar adds.
These are static counts. Late/default medians were 0.693× at n=33
and 0.655× at n=2048, but 8.773× at n=7 and 3.576× at n=9;
n=32 itself did not improve (1.039×). The evidence does not justify
a new default policy. The checked and unchecked native tests exercise
all 15 shapes, strictly ordered floating-point cancellation, signed
zero, unchanged trap status and diagnostics, and launcher argument
validation; 10 further tests validate the archived evidence. All 48
[accepted direct-path binary digests](../metrics/verification/unroll-baseline-digests.log)
matched the reference, and all 30
[default direct/graph boundary digests](../metrics/verification/unroll-default-digests.log)
matched the prior measured binaries. The [fresh test-disabled quick start](../metrics/verification/unroll-quickstart.log)
passed edited examples and relocated native installation in the Debian
toolchain environment, including all 33 values of the editable boundary
program. Both explicit schedules passed the existing four-worker
example. These are verified workflows, not evidence of independent
adoption. All 110 groups passed in each of five
[local configurations](../metrics/verification/matrix.json) and the
[coverage build](../metrics/coverage-tests.log); ASan/UBSan passed with
local leak detection disabled. Compiler line coverage is 96.47% and
branch coverage 92.83%. Formatting and static analysis passed.
Historical parallel timing and race evidence initially failed replay
because the validators compared old compiler-source hashes to the
new compiler. A [separate provenance pin](../metrics/verification/compiled-parallel-provenance.json)
was verified against every recorded source at measured revision
[ac57c96](https://github.com/rasulshair/Axiom/commit/ac57c965a4b407dfbcff06399201c1ade8acf6e1).
Replay now requires the exact historical source set and identities,
including the recorded parent. The old timings and race outcomes
were not rerun or claimed for the new compiler.

## Local loop-schedule inspection (December 19 Pacific)

The unroll scheduling change was published at
[922ebc8](https://github.com/rasulshair/Axiom/commit/922ebc8d6004b8b00f0a2a37c30db40af659f0e1).
All four jobs passed in both [push CI](https://github.com/rasulshair/Axiom/actions/runs/50478040595) and [PR CI](https://github.com/rasulshair/Axiom/actions/runs/50478045897) at that exact revision.
The [local viewer](PLAYGROUND.md) now exposes the same explicit policy
for optimized graph LLVM IR and assembly, never execution. Incompatible
mode, level and route changes disable the control and reset it to
default. The server admits only the three enumerated values and
continues to reject arbitrary flags, paths and execution. Old requests
without the field use the default. Twelve real adapter/HTTP tests
passed. The [updated Chromium workflow](../metrics/verification/playground-unroll-browser.log)
rechecked existing graph/diagnostic functionality and compared the
rendered raw LLVM IR and assembly exactly to the corresponding local
compiler adapter outputs. Stale results, reset behavior and narrow
layout passed without page errors or external requests. The original
browser evidence is pinned to its measured source tree
[7ce0e9c](https://github.com/rasulshair/Axiom/commit/7ce0e9c6b8dc8a7957b2f558b8b6c4eb14092519).
A [fresh test-disabled checkout smoke run](../metrics/verification/playground-unroll-local.log)
started the local server, inspected LLVM with the explicit policy, and stopped cleanly.
No external deployment or independent user feedback. All 110 groups
passed in each of five [local configurations](../metrics/verification/matrix.json)
and the coverage build; final [focused adapter checks](../metrics/verification/playground-unroll-adapters.log)
passed in all six configurations. ASan/UBSan passed with local leak
detection disabled, 96.47% compiler source lines and 92.83% branches
covered; formatting and static analysis passed. The compiler binary
hash is identical to the previously measured unroll study. This viewer
change adds no benchmark workloads or fuzz executions.

## C++ container control and code-size evidence (December 19 Pacific)

The local viewer change was published at
[5dd90b7](https://github.com/rasulshair/Axiom/commit/5dd90b762b2160b586ea7aca86d1e3525f13941f).
To test whether C++ container choice alone explained the short-loop
regression, a [matched control](../metrics/verification/storage-bench.json)
compares C++ std::array objects, C++ vectors, direct Axiom, default
graph and explicit late unroll on the same 15 workloads. All 600
full-output observations checked against the independent oracle
(75 warmups, 525 measured); all 60 repeated executable hashes match
the preceding study. An earlier seven-shape preflight is excluded.
For n=31,32,33 C++ array/vector medians were 1.007×, 1.000×,
0.996×, while default graph/vector was 3.270×, 3.710×, 3.553×.
Both C++ variants retained 256 static packed adds at n=32; default
graph retained 216 scalar adds. The whole .text section is measured
separately, not assumed to be hot-loop size: late unrolling at n=32767
had 7049 bytes vs 19897 default but similar measured latency.
These are shared-host observations, not an allocation latency measurement
or proof of causation. [Eleven archive checks](../tests/storage_checks.py)
reject missing trials, changed flags, outputs, section sizes and code.
The preceding playground commit passed all four hosted jobs on both its
[push run](https://github.com/rasulshair/Axiom/actions/runs/50479188554)
and [PR run](https://github.com/rasulshair/Axiom/actions/runs/50479194734).
All 111 CTest groups passed in each of five local configurations and
the coverage build. ASan/UBSan passed with local leak detection
disabled, 96.47% source lines and 92.83% branches covered; formatting
and static analysis passed. No compiler source or default policy
changed, and no new distinct benchmark cases were counted.

## Explicit LLVM SLP experiment (December 19 Pacific)

The container-control checkpoint was published at
[c0e7434](https://github.com/rasulshair/Axiom/commit/c0e74344dfbabe31464036671d8b595ede3e782d).
A linked LLVM 18 tuning query confirmed SLP disabled while loop
vectorization and ordinary loop unrolling were enabled. The new
`--ir-slp` flag opts into LLVM SLP for graph native code at O2/O3; it
is rejected for direct compilation, O0/O1, checks and graph dumps.
The default graph and direct path remain unchanged. The flag combines
with explicit unroll schedules but does not change ordered FP,
bounds, alias or parallel-loop semantics. The
[native checks](../tests/ir_slp.py) compare all elements at 15 shapes
at O2/O3 with checked and unchecked compilation, ordered cancellation,
signed zero, exact trap outputs, fixed-target packed instruction
inspection, existing SIMD dependence and 56 generated parallel oracles,
and launcher combinations. The already-existing oracle inputs are not
counted again toward the distinct test goal.

The [production comparison](../metrics/verification/slp-bench.json)
checked all 600 full outputs (75 warmups, 525 measured); all 45
repeated C++/default graph/late executable hashes matched the prior
study. At n=31/32/33 SLP medians were 0.642×/0.352×/0.354× default
and 2.117×/1.299×/1.260× C++ respectively. Default graph at n=32
emitted 216 scalar adds and zero packed adds between timer calls;
SLP emitted zero scalar and 256 packed adds, like the C++ reference.
Combining SLP with late unroll did not replicate the SLP-only gain
at n=32 (1.045× default); some other small shapes regressed. Shared
host and very short timers make these comparisons noisy. The earlier
private prototype is excluded. No general profitability policy is
selected and no new distinct workload is counted. Eleven focused
[archive checks](../tests/slp_checks.py) passed. All 48 direct native
benchmark executable pairs matched the accepted compiler. A fresh
test-disabled checkout ran the editable mean example (4, 5.5, true)
and generated both LLVM and assembly using the new switch. All
113 CTest groups passed across five local configurations and coverage;
ASan/UBSan passed with leak detection disabled locally. Compiler
coverage reached 96.49% of lines and 92.91% of branches, with formatting
and static analysis passing. The container-control checkpoint passed all four hosted jobs in both
[push](https://github.com/rasulshair/Axiom/actions/runs/50480315179) and
[PR](https://github.com/rasulshair/Axiom/actions/runs/50480318910) CI. See
[Design](DESIGN.md#explicit-llvm-slp-experiment) and
[Results](../metrics/RESULTS.md#explicit-llvm-slp-comparison).

## Rectangular matrix-vector workflow and benchmark (December 19 Pacific)

The SLP checkpoint was published at
[f5d67ef](https://github.com/rasulshair/Axiom/commit/f5d67ef740f4fe1d6d9f767a7a70dfd814536f22).
The [editable 3×4 example](../examples/matvec.ax) supplies independent
expected output and a documented input edit. Both direct and experimental
graph runs are tested; the installed example is packaged with its expected
output and exercised after relocating the installation. Its independent
[C++ reference](../bench/cpp/matvec_example_reference.cpp) derives the
three dot products without reusing the Axiom implementation. Five focused
CTest groups (examples, direct/graph differential, installation and archive)
passed, including the previous missing-installation regression.

The [rectangular cohort](../metrics/verification/matvec-bench.json)
adds nine distinct shapes, including column tails, odd rectangular
strides and matrix sizes around the 64 KiB allocation threshold. Both
C++ and Axiom row/column orders preserve increasing k for each output,
with the same row-major storage and strict contraction settings. Python
scalar uses the row order; NumPy computes dot products separately then
adds to y, exact on these bounded integer-valued f64 inputs only. All
1,089 full-output observations passed (99 warmups, 990 measured), plus
nine accepted-reference runs and identical direct executable digests.
An earlier 792-observation paired preflight is excluded; all 81 native
executable hashes matched between the preflight and final Hyperfine
cohort. The final cohort has ten measured runs per mode and shape, with
mode order rotated between shapes, and full required host metadata.
Twenty [archive and workload checks](../tests/matvec_checks.py) passed.
All nine direct unchecked row medians were within 1.3× C++ row in
this shared-host cohort (0.187–1.061×). The unusually favorable 33×31
case warrants code-generation investigation, not a universal speed claim.
SLP does not reliably improve a different kernel family: at 64×127
row SLP measured 0.917× default graph, while at 64×129 row SLP
measured 1.142× default graph and at 33×31 column SLP measured
1.558× the default column graph. Graph column/row ranged from
0.549× to 3.183×. Loop-order and layout overhead are not isolated
from register allocation and compiler transformations. Neither alternate
loop order nor SLP should be automatically selected from this data.
The 15 earlier SAXPY cases are distinct paired exploratory comparisons
with seven timed runs; they lack full Hyperfine protocol and complete
core-count/RAM provenance. At that point, the original 12 plus these nine were the 21
cases using the full ten-run Hyperfine protocol; not all 36
met it. The later separate remeasurement below closes this protocol gap. No historical host fields are backfilled. A clean test-disabled checkout ran the original and edited example,
emitted graph and assembly, and ran the relocated installed example.
All 114 CTest groups passed across five local configurations and
coverage; local ASan/UBSan passed with leak detection disabled.
Line/branch coverage was 96.49%/92.91%, and formatting and static
analysis passed. The SLP checkpoint passed all four hosted jobs in
[push](https://github.com/rasulshair/Axiom/actions/runs/50481535835)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/50481541577)
CI. No independent user feedback or deployment. See [results](../metrics/RESULTS.md#rectangular-matrix-vector-accumulation).

## Distinct test identity inventory (December 19 Pacific)

The [rectangular checkpoint](https://github.com/rasulshair/Axiom/commit/fbac028fb682ec23a2c27a2472ed41daa25314a7)
is published. The selected [test identity inventory](../metrics/test-inventory.json)
ties 355 selected unique source or unit identities to actual passing release
logs and validated generated native observations (17 identities retain multiple
evidence aliases). It ignores comments and formatting
without joining adjacent tokens, retains invalid characters, rejects duplicate
unit definitions and retains all distinct evidence aliases. Different source
identities are not proof of semantically independent coverage. Uninventoried
suites, benchmark/fuzz trials and repeats across routes/configurations are
excluded. The count must not be inflated by repeated invocations or treated
as an exhaustive test count. All 115 CTest groups passed across five local
configurations and coverage; local ASan/UBSan passed with leak detection
disabled. Source line/branch coverage is unchanged at 96.49%/92.91%;
formatting and static analysis passed. See [method](DEVELOPMENT.md#distinct-test-identities)
and the [deduplication tests](../tests/test_identity_inventory.py).

## Ordered rectangular floating-point correctness (December 19 Pacific)

The [test identity checkpoint](https://github.com/rasulshair/Axiom/commit/16a9fe48b670106379a48d39464f3c72b5290fc4)
is published. The [rectangular f64 tests](../tests/ir_matvec_fp.py) compare six
generated source variants (three shapes, two loop orders) with independently
evaluated scalar binary64 arithmetic. The 3×1 case distinguishes rounding
each multiplication from contraction to a fused multiply-add and preserves
signed zero. The 7×4 and 5×9 cases expose order-sensitive cancellation, odd
strides and exceptional values. NaN sign/payload are not asserted. A compiled
reversed reduction is rejected by the oracle. All 66 native observations
(ten current modes plus accepted O0 per source) matched, including native
target direct and graph SLP paths. Six [archive checks](../tests/matvec_fp_checks.py)
passed. The identity checkpoint had all four hosted jobs green in both
[push](https://github.com/rasulshair/Axiom/actions/runs/50483842957) and
[PR](https://github.com/rasulshair/Axiom/actions/runs/50483846405) CI.
All 117 CTest groups passed across five configurations and coverage.
ASan/UBSan passed with leak detection disabled locally; 96.49% line and
92.91% branch coverage, formatting and static analysis passed. The six
new source identities bring the selected inventory to 361.
No compiler behavior or benchmark timings changed; flags remain
opt-in. See [raw outputs](../metrics/verification/matvec-fp.json).

## Full-protocol SAXPY boundary remeasurement (December 19 Pacific)

The [ordered rectangular check](https://github.com/rasulshair/Axiom/commit/e127cdbd9cd811347bd88cd9c2c61eea35859c52) is published.
The [complete ten-run remeasurement](../metrics/verification/boundary-hyperfine.json)
addresses the previously documented protocol gap without revising the earlier
record or claiming new shapes. All 990 full outputs (90 warmups, 900 measured)
and 15 accepted-reference executions passed. All 60 repeated native binaries
were identical to the earlier seven-round cohort. Eleven of 15 direct unchecked
kernel medians were within 1.3× C++ (0.805–3.704×). The n=31–33 adverse cases
persist; no general optimization policy or causal claim is made. Host metadata
and per-sample Hyperfine process and kernel timing are retained. The total is
still 36 distinct comparable workloads, now all represented by the ten-run
Hyperfine protocol. See [results](../metrics/RESULTS.md#full-protocol-saxpy-boundary-remeasurement)
and [evidence tests](../tests/boundary_hyperfine_checks.py). Eight focused
archive tests passed. All 118 CTest groups passed across five configurations
and coverage. ASan/UBSan passed with leak detection disabled locally;
96.49% line/92.91% branch coverage, formatting and static analysis passed.

## Local inspection of SLP (December 20 Pacific)

The local viewer exposes the explicit LLVM SLP option at O2/O3 when inspecting
the typed graph's LLVM IR or assembly. Other routes, levels and views disable
the control and restore Default. The option is allowlisted as a boolean,
with older requests retaining their original behavior. A user can load,
edit and reset the 3×4 matrix-vector example. The actual Chromium browser
workflow compared exact default and SLP LLVM, combined unroll+SLP assembly,
rechecked stale output clearing and incompatible settings, and verified the
390 px layout with no page errors or external requests. All 14 adapter/HTTP
tests passed. A clean test-disabled checkout ran the launcher and real
loopback viewer with the edited source; the
[smoke record](../metrics/verification/playground-slp-clean.json) pins exact
compile/viewer input hashes. It remains inspection-only on loopback; no
deployment or independent adoption. All 118 CTest groups passed across
five local configurations and coverage. ASan/UBSan passed with local leak
detection disabled; line and branch coverage remain 96.49% and 92.91%.
Formatting and static analysis passed. See [walkthrough](PLAYGROUND.md) and
[raw workflow](../metrics/verification/playground-slp-browser.log).

## Repeated ordered dot products (December 20 Pacific)

The [local SLP viewer checkpoint](https://github.com/rasulshair/Axiom/commit/95829d35e6a04d5a86d0a518e5c6a0351eabaf61) is published.
The [new dot cohort](../metrics/verification/dot-bench.json) used the
unchanged compiler built from [62eb9ef](https://github.com/rasulshair/Axiom/commit/62eb9efd89d515d5c6e3b80cbe7733da242ff1c9) and tests nine
vector lengths at 7/8/9, 31/32/33 and 127/128/129. Each repetition
mutates one input, and the closed-form integer oracle checks the
accumulated dot and every final input element. All 990 warmup/measured
outputs and nine accepted-reference executions matched. All nine
direct unchecked binary digests matched the accepted reference.
All nine direct unchecked kernel medians were within 1.3× C++
(0.907–1.010×). Dot lengths 31–33 did not reproduce the earlier SAXPY
regression; at length 32 the default graph and SLP medians were
nearly the same (1.002× SLP/default), despite different static packed
multiply counts. No general profitability policy or causal claim.
Nine [dot evidence checks](../tests/dot_checks.py) and all 17 combined
boundary/dot checks passed. All 118 CTest groups passed across five
local configurations and coverage; ASan/UBSan passed with local leak
detection disabled. Coverage remains 96.49% line/92.91% branch;
formatting and static analysis passed. See [results](../metrics/RESULTS.md#repeated-ordered-dot-products)
and [raw code shape](../metrics/verification/dot-codegen.json).

## Repeated five-point stencils (December 20 Pacific)

The [previous dot checkpoint](https://github.com/rasulshair/Axiom/commit/5326eef5b90500ec3c504b9b14e1fb7216456927)
is published. The [matched stencil cohort](../metrics/verification/stencil-bench.json)
uses the unchanged compiler from that revision. Nine interior widths
around 8, 32 and 128, 256 interior rows and ten double-buffered steps
exercise neighboring loads, fixed nonzero edges and partial vectors.
The exact integer-numerator oracle verifies every final cell, including
the boundary. All 990 warmup/measured outputs and nine accepted-reference
runs matched. All nine direct unchecked binary digests matched the
accepted reference. All nine direct unchecked medians were within
1.3× strict C++ (0.872–1.079×). With widths 7–9, opt-in late unrolling
gave 0.145–0.214× the default graph kernel median. At width 8 the default
graph calls an outlined step with 136 static gathers and 32 static
scatters; the none/late modes inline contiguous packed arithmetic
without gather/scatter instructions in the timed window. At width 32
the captured modes already avoid gathers/scatters, and little timing
difference appeared. These are static code-shape and shared-host
timing observations, not dynamic counters or proof of causation.
No policy is automatically enabled. Twelve [stencil evidence checks](../tests/stencil_checks.py)
and all 29 combined boundary/dot/stencil checks passed. All 118 CTest
groups passed in five local configurations and coverage; ASan/UBSan
passed with local leak detection disabled. Coverage remains 96.49%
line and 92.91% branch; formatting and static analysis passed. See
[results](../metrics/RESULTS.md#repeated-five-point-stencils) and
[raw assembly](../metrics/verification/stencil-codegen.json).

## Precision-sensitive stencil differential checks (December 20 Pacific)

The [matched stencil checkpoint](https://github.com/rasulshair/Axiom/commit/b98ae103d1b7b5743666ba5612ed0768c1317886)
is published. Six independent [precision stencil programs](../tests/ir_stencil_fp.py)
now compare every cell after each step against ordered binary64
operations. Tests exercise cancellation, signed zeros, subnormals,
infinities and NaN classification, nonmultiple widths and fixed
boundaries. All 78 native observations passed (twelve current modes
and accepted O0 per case), covering 572 cell values per complete
set of inputs across all steps. A deliberately reordered compiled
stencil is rejected by the oracle. Thirteen
[archive and oracle checks](../tests/stencil_fp_checks.py) passed.
New CTest groups execute the native differential and archive validation.
All 120 CTest groups passed in Clang release/debug, GCC release/debug
and ASan/UBSan (local leak detection disabled). Coverage was 96.49%
source lines and 92.91% branches; formatting and static analysis passed.
A separate fresh test-disabled build of the changed build manifest
also reran the actual launcher and local SLP viewer smoke; its
[updated record](../metrics/verification/playground-slp-clean.json)
pins the current input hashes. No compiler semantics or default
optimization policy changed; no new user adoption evidence.
[Raw outputs](../metrics/verification/stencil-fp.json).

## Native link output preservation (December 20 Pacific)

[BUG-006](BUGS.md#bug-006--failed-native-linking-deleted-an-existing-executable)
was reproduced on the published compiler: a real linker error when loading a
corrupt runtime archive deleted the existing output. The backend now links
into a unique sibling and renames only after success, preserving the existing
destination on failure. Output symlinks are replaced as paths rather than
followed. The [isolated regression](../tests/native_link.py) passed in a fresh
test-disabled build, including missing runtimes and linker, cleanup, successful
replacement, symlinks, directory/FIFO rejection, and missing parent. The
[red/green record](../metrics/verification/native-link-regression.json)
records actual subprocess results. Six representative direct/graph SAXPY
[artifact comparisons](../metrics/verification/native-link-binary-replay.json)
matched the old compiler byte-for-byte and matched the independent output
oracle. No new timing or workload identities are claimed. The fresh build
also passed the real
[local launcher and viewer smoke](../metrics/verification/playground-slp-clean.json).
All 120 CTest groups passed across five configurations and coverage;
ASan/UBSan passed with local leak detection disabled. Coverage was
96.51% source lines and 92.89% branches; formatting and static analysis
passed. Five focused archive checks cover red/green and native artifact
provenance. The selected source/unit inventory is unchanged.

## SAXPY initialization sensitivity control (December 20 Pacific)

[Native-link preservation](https://github.com/rasulshair/Axiom/commit/a6fb2163101d312d36cf51fc5c5e3414d471a0bc)
was published and [squash-merged to main](https://github.com/rasulshair/Axiom/commit/828e7f6600695d04680fd295dfdee88e475bde65) through [PR #6](https://github.com/rasulshair/Axiom/pull/6). Both exact-head hosted CI events passed, and the merged tree is identical to the verified development checkpoint. A new [paired control](../metrics/verification/saxpy-runtime-control.json)
observes seven existing lengths with constant versus runtime-dependent
initialization. Both produce identical observed inputs on the supported
Linux host: an opaque clock-dependent bias is initialized before the
timer, and every printed bias marker must equal zero. Strict C++ and five
native Axiom paths are compared, with variant order alternating by shape
and native mode order rotated. All 924 warmup/measured outputs and 14
accepted-reference runs matched the exact oracle; all 14 direct/reference
native binaries matched byte-for-byte. No additional workload identities.

For lengths 31, 32, 33 the default graph/C++ median was
3.281×/3.699×/3.555× with constant input and
6.802×/7.939×/7.246× with runtime-dependent input. At length 32 the
SLP-only median was 1.280× C++ constant and 1.000× runtime; length 31
remained slow (2.113× and 3.201×). The late schedules have adverse cases.
[Raw LLVM IR, assembly and remarks](../metrics/verification/saxpy-runtime-codegen.json.gz)
capture lengths 32/2048. At length 32 default timed text has 216 versus
256 scalar fadd instructions; SLP has 64 vector fadd instructions of 32
lanes; late has 64 eight-lane vector fadd instructions and 128 vector loads
in either initialization. These are static IR counts, not an executed
instruction count. The marker guards observed equivalence rather than
providing general externally supplied inputs. Shared-host timing and code
layout limit causality claims. No default policy change.

Twelve [archive/oracle checks](../tests/saxpy_runtime_checks.py) pass.
[Reproduction](../bench/README.md#saxpy-initialization-sensitivity-control).
The cohort was re-recorded after applying project C++ formatting so
source hashes match the exact checked-in text. The earlier pre-format
private run is excluded. All 121 CTest groups passed across five configurations
and coverage; ASan/UBSan passed with local leak detection disabled. Coverage
was 96.51% source lines and 92.89% branches; formatting and static analysis
passed.

## Source-located vectorization remarks (December 20 Pacific)

The existing vectorization diagnostics named the inlined caller, which did
not distinguish a vectorized initialization loop from an ordered kernel.
The real old compiler fails the new initialization-anchor regression.
With `--remarks` and optimization enabled, AST and graph lowering now
attach temporary source-line metadata; the callback takes its original loop
location. The pass diagnostic includes a source basename, line and column
or explicitly reports that no location survived. Strip the metadata before
emitting artifacts; this is not debugger support.

The [raw record](../metrics/verification/remarks-locations.json) captures five
focused modes, 56 exact emitted IR comparisons against the pre-change
compiler and 24 across O0–O3 with remarks on/off. The four focused native
SAXPY paths also compare assembly and binary bytes and run the output
oracle; the outlined worker emits the same IR and executes the expected
output. At length 32, initialization vectorization is at line 7:9, ordered
kernel arithmetic at 2:38 and late kernel vectorization at 2:9. An SLP
diagnostic may have no surviving location. Seven focused archive checks
passed. All 123 CTest groups passed across five configurations and
coverage. ASan/UBSan passed with local leak detection disabled; source-line
coverage was 96.57% and branch coverage 92.74%. Formatting and static
analysis passed. A fresh test-disabled build passed the launcher and real
loopback viewer smoke.

## Local source navigation for remarks (December 20 Pacific)

The local inspector now exposes **Optimization remarks** for either native
inspection route at O1–O3. The strict boolean allowlist enables a bounded
compiler invocation with `--remarks` only; no native execution is available.
Success diagnostics are displayed separately from errors. Only a valid
UTF-8 source coordinate is clickable; a missing, out-of-bounds or invalid
byte coordinate remains readable and non-navigable. Edits and incompatible
mode changes clear stale output and reset the option at O0.

The real [browser replay](../metrics/verification/playground-remarks-browser.log)
tests four successive workflows, exact LLVM and assembly with remarks
on/off, navigating the repeated SAXPY kernel and initializer (2:38 and
7:9), a real SLP remark without a source location, empty state, and a
390 px viewport. No external requests or page errors were observed.
The fresh test-disabled [launcher and loopback smoke](../metrics/verification/playground-slp-clean.json)
exercises the actual remark endpoint and retains both source anchors.
No independent adoption or real user feedback is recorded. See the
[runnable workflow](PLAYGROUND.md#inspect-optimization-remarks).
All 123 CTest groups passed across five configurations and coverage;
ASan/UBSan passed with local leak detection disabled. Coverage was 96.57%
source lines and 92.74% branches; formatting/static analysis and 128
release evidence checks passed.

## Matched source-location study of short SAXPY (December 20 Pacific)

The [matched study](../metrics/verification/saxpy-source-locations.json.gz)
uses the previously timed source and flags for lengths 31–33, two input
knowledge variants and five Axiom native routes. An initial isolated GCC
runtime build produced different linked binaries even though length-32
assembly matched. Explicit Clang 18 matching restored runtime archive
identity. Each of 30 baseline and current binaries matched the earlier
timed executable exactly; the remarks and ordinary IR/assembly also
matched, and every replay matched the full independent numerical oracle.
On December 21, the [fresh replay](../metrics/verification/saxpy-source-location-replay.log)
rebuilt the exact recorded compiler and runtime hashes and reproduced all 30
timed binary hashes, assembly, source remarks and full numerical results.
Across runs, only the two temporary-source path lines in LLVM IR and the
elapsed output field differed; no new benchmark timing or workload
identities are claimed.

At all three lengths the graph diagnostics distinguish vectorized
initialization from ordered kernel operations; late unrolling locates
vectorization in the kernel. SLP can lack a surviving source anchor.
For length 31 the static module still contains 208/240 scalar fadds and
16 vector fadds (constant/runtime); at length 32 it contains no scalar
fadds and 64 vector fadds. Length 33 has 64 scalar and 64 vector fadds.
This documents code shape, not a proven cause of performance differences.
The earlier textual timer window misses some late-unroll blocks at lengths
31 and 33, so retain full-module counts in the archive and avoid inferring
zero dynamic arithmetic. Eight focused evidence tests passed. The fresh
Clang release/debug, GCC release/debug and ASan matrix each passed 124
CTest groups; the coverage build also passed 124 groups (96.57% source
lines, 92.74% branches). ASan/UBSan passed with local leak detection disabled.
Formatting and static analysis passed. The clean test-disabled launcher and
loopback viewer smoke passed. The local extracted GCC compiler used the
compatible host shared sanitizer runtime.

## Physical padding sensitivity for short SAXPY (December 21 Pacific)

The [controlled comparison](../metrics/verification/saxpy-padding-control.json.gz)
retains the existing logical length-31 workload: 31 allocated/31 active,
32 allocated/31 active, and 32 allocated/32 active with a checked finite
sentinel. Constant and opaque initialization, matching C++ fixed arrays,
direct Axiom, graph and SLP routes were measured on one pinned core after
verification jobs stopped. All 264 observations (one warmup and ten
measured rounds across 24 configurations) passed the complete independent
logical output, sentinel and bias oracle; six accepted compiler executions
also passed. The [results table](../metrics/RESULTS.md#physical-padding-sensitivity-at-logical-saxpy-length-31)
retains kernel min, median, max and process median, including outliers.
No new benchmark identity or Hyperfine cohort is counted.

Constant SLP medians were 5.37, 5.40 and 5.46 µs respectively; runtime
SLP medians were 8.27, 8.62 and 9.23 µs. Storage-only padding retained the
same static scalar/vector add counts as compact storage. Making the
padding lane active did not recover the previous fully packed length-32
code shape: runtime SLP still emitted 256 scalar fadds and 16 vector fadds
of width 16, while matching C++ active storage emitted 256 width-8 vector
fadds and no scalar fadds. The observations include substantial outliers;
these controls do not establish a general padding speedup. No changes
to language behavior or the default optimization policy were made.
Twelve generator and evidence tests passed. All five matrix configurations
and the coverage build passed 125 groups each. ASan/UBSan passed with
local leak detection disabled after the interrupted ASan stage was rerun;
coverage remained 96.57% source lines and 92.74% branches. Formatting,
static analysis and fresh clean test-disabled launcher/viewer smoke passed.

## Quick-start source-located optimization inspection (December 21 Pacific)

The shell launcher previously rejected the compiler's `--remarks` option,
forcing a separate build or the local viewer for source-located inspection.
The new flag is accepted only for `ir` and `asm` at O1–O3, including the
default O2, on direct and graph routes. It leaves emitted IR/assembly on
stdout and sends diagnostic remarks to stderr. The driver regressions
exercise both routes, default/O1, duplicate options, incompatible modes,
O0 rejection, all valid graph inspection flags and a source path with
spaces. The pre-change launcher failed the new regression; the corrected
launcher passed. This changes no language behavior or native default.

```sh
./axiom ir bench/kernels/saxpy.ax --via-ir -O3 --remarks
```

The [fresh test-disabled quickstart](../metrics/verification/launcher-remarks-quickstart.log)
passed actual source-located inspection, editable examples, checked
diagnostics and relocated installation on the supported LLVM 18 Linux
toolchain; the real loopback viewer smoke also passed. No independent user
report or adoption evidence is recorded. All five integrated configurations and the coverage build passed 125 groups each. ASan/UBSan passed (local leak detection disabled); source line coverage was 96.57%, branch coverage 92.74%. Formatting and static analysis passed.

## Same-value array-store sensitivity (December 21 Pacific)

The factorial control repeats neither, either or both of two element-31
initialization assignments after uniform physical length-32 initialization
with the existing formulas. Each is a same-value, in-bounds local store
in these particular programs. Constant and runtime initialization each
exercise four variants. All 48 full numerical outputs from the accepted
direct compiler and five current native routes passed independently. The
typed graph before/after scalar passes retains three base array stores
plus the explicit repeated assignments, and checked O0 LLVM retains one
explicit index-31 address per repetition.

With no repetitions, SLP emits zero scalar fadds and 64 width-32 vector
fadds. Constant initialization with either repetition emits 208 scalar
and 16 width-16 vector fadds. Runtime initialization with only the repeated
`a` write keeps the full packs; repeating `b` alone or both emits 256
scalar and 16 width-16 vector fadds. Late and SLP-late each emit zero scalar
and 64 width-8 vector fadds across all eight sources. These are static
counts, not timing comparisons. No new workload identity or automatic
optimization policy is justified. Raw artifacts and checked report:
[archive](../metrics/verification/saxpy-redundant-store.json.gz),
[generator](../bench/saxpy_store_study.py),
[evidence tests](../tests/saxpy_store_checks.py).
Eight focused archive checks passed. All five integrated build configurations
and the coverage build passed 126 groups each; sanitizer checks used local
leak detection disabled. Coverage remained 96.57% lines and 92.74% branches;
formatting, static analysis, and clean test-disabled launcher/viewer smoke
passed. Replay with the exact compiler/reference/runtime hashes matched all
48 executable hashes, numerical outputs (excluding elapsed field), graph,
assembly, and remarks; textual LLVM IR differed only in temporary source
path spelling. No timing comparisons were made.

## Opt-in local initialization-store elimination (December 21 Pacific)

The new explicit `--ir-array-rse` proof is restricted to a verified
single-body nonempty constant-bound unit-stride initialization loop,
separately owned rank-one arrays, one exact induction-index write per
array, and the immediate unique exit. It compares conservative exact
values and removes only the array store, retaining operand computations,
index checks, source locations and verified control flow. Unknown values,
calls, aliases, inconsistent initialization and signed-zero differences
do not authorize removal. Parallel composition is rejected. Default
compilation, launcher and viewer policy are unchanged.

The 31 numerical/trapping source cases passed across accepted
direct and four current routes at O0/O3 (310 native comparisons), and
four direct C++ proof/rewriting tests passed. The matched short SAXPY
flag-off/on experiment checks all 16 complete outputs and all eight
flag-off binary hashes equal to the prior recorded cohort. For those
cases with a redundant `b` write, explicit RSE restores the full
width-32 SLP shape (zero scalar fadds, 64 vector fadds). The constant
redundant `a` write is also removed; runtime `a` remains conservative.
No timing or automatic profitability claim. All five final matrix configurations
and the coverage build passed 132 groups each, including ASan/UBSan
(local leak detection disabled). Coverage: 96.41% source lines, 91.09%
branches; quality (15 translation units) and fresh clean test-disabled
launcher/viewer/native graph smoke passed. Seven proof evidence checks
passed. Initial static-analysis diagnostics were fixed before the full
reverification; no incomplete stage was treated as passing.
[Native evidence](../metrics/verification/array-rse-paths.json) ·
[SLP evidence](../metrics/verification/saxpy-array-rse.json.gz) ·
[Proof and tradeoffs](DESIGN.md#restricted-initialization-store-proof).

## Array RSE evaluation (December 21 Pacific)

The generated oracle covers six source programs with eight distinct
loop/mutation classes each, two local arrays, varied constant ranges
and runtime snapshots. It compares the full output across five routes at
O0/O3, with explicit expected removal and retained index-check counts.
The timing protocol uses exact matched flag-off/on SLP binary hashes,
adjacent balanced pairs on one pinned core, and independent complete
numerical outputs. All 60 complete native comparisons from the six generated
programs passed (48 internal loop/mutation combinations, not separate
source-test identities). The eight paired controls completed 176 observations
(16 warmups plus 160 measured executions). Five pairs changed the native
binary: median paired enabled/disabled kernel-time ratios were 0.534–0.546
for constant initialization and 0.248–0.263 for runtime initialization with
repeated b stores. Three identical-binary controls ranged 0.979–1.004.
One runtime pair had a 3.029 ratio; process wall times are launch-dominated.
These are short, shared-host measurements on a pinned AMD EPYC core, not
a claim of portable speedup or a default profitability policy. The raw
[generated oracle](../metrics/verification/array-rse-generated.json.gz) and
[paired timing](../metrics/verification/saxpy-array-rse-timing.json.gz)
retain full evidence. All 135 CTest groups passed in the five
[verification configurations](../metrics/verification/matrix.json) and
coverage build (96.44% source lines, 91.34% branches); local ASan/UBSan
passed with leak detection disabled. Formatting and static analysis passed
with zero project diagnostics. The clean test-disabled quick-start,
relocated install and local viewer workflow passed.

## Launcher proof inspection (December 21 Pacific)

The root launcher now accepts the explicit array-store proof for graph
inspection and for native commands selecting the typed graph backend.
The editable calibration fixture distinguishes a redundant repeated
value (64 total, one static store) from a required change (65 total, two
static stores). Both preserve checked indexing; no backend defaults
changed. The fresh test-disabled checkout passed the actual [quick-start
walkthrough](../metrics/verification/array-rse-quickstart.log) and
relocated installation, including the edited example and source-located
remarks. This is a reproduced local obstacle, not external user feedback.
All 135 CTest groups passed in five configurations and coverage;
line coverage was 96.44%, branch coverage 91.37%. Local ASan/UBSan
passed with leak detection disabled. Formatting and static analysis
passed with zero project diagnostics.


## Initialization proof legality and repeat-length sensitivity (December 21 Pacific)

The coverage-guided target independently models complete bit-level output
for ten legal loop and mutation classes, including signed zero and
non-exact integer conversion. The [campaign](../metrics/fuzz-arrayrse-20261221T114317Z.json)
finished 47,567 executions with ASan/UBSan and no crash or sanitizer
finding (local leak detection off). The same binary replayed all 120
saved inputs in 121 executions, excluded from campaign totals.
The archived provenance includes exact compiler base and source/binary
hashes. Campaign accounting and corrupt-replay checks passed.

The longer paired control reused the same short-width inputs with
1,048,576 kernel repetitions rather than 2,048. All eight accepted
reference executions and 176 flag-off/on observations (16 warmups and
160 measured) passed full output verification. Median paired on/off
ratios in the five changed-binary arms were 0.462–0.481 for constant
initialization and 0.251–0.277 for runtime initialization repeating b.
Identical-binary controls had medians 1.008–1.074; an adverse changed
constant pair was 1.210 and the identified identical controls still
varied. Preserve all observations: this is isolated evidence, no
automatic policy or additional Hyperfine identity. [Raw data and
code shape](../metrics/verification/saxpy-array-rse-long.json.gz).
All 136 CTest groups passed in each of the five [verification
configurations](../metrics/verification/matrix.json) and coverage
build; source line coverage 96.44%, branch coverage 91.41%.
Local ASan/UBSan passed with leak detection disabled. Formatting,
static analysis and a clean test-disabled first run/relocated
install/viewer inspection passed. The source digest in the campaign
record matches every integrated compiler and fuzz input file.

## Remaining gates and next objective

The accepted v1.0 compiler remains the reference; the experimental graph is
opt-in. [PR #7](https://github.com/rasulshair/Axiom/pull/7) was merged at
[1e85218](https://github.com/rasulshair/Axiom/commit/1e8521898dd6f2f70344a77dd68d79fa425e5424)
with exact verified tree equality and four successful main CI jobs.
The matched source-location study at [299167c](https://github.com/rasulshair/Axiom/commit/299167cb6b215d9ea0a1c6fbe09edf4c10218942)
passed all eight exact-head CI checks and [PR #8](https://github.com/rasulshair/Axiom/pull/8)
was merged at [312911a](https://github.com/rasulshair/Axiom/commit/312911a8ba1bbc47b0c05d26e4bfec6fcac46793)
with verified matching tree. The [padding experiment](https://github.com/rasulshair/Axiom/commit/c59e935d471be79b91f15ef106aaf4e26a82c2e2)
and the [launcher update](https://github.com/rasulshair/Axiom/commit/87b4cb1bf26aafe17f8502de6fb5b96b0e5ff8f8)
passed all eight exact-head CI checks and [PR #9](https://github.com/rasulshair/Axiom/pull/9)
was merged at [e121a8d](https://github.com/rasulshair/Axiom/commit/e121a8dcfa7c2cd8e97c35171f84c099012dc503)
with exact matching tree and all four main CI jobs successful.
The [same-value store diagnostic](https://github.com/rasulshair/Axiom/commit/b78d801b09296484ef2d63f8bf287a6ce458e144)
passed all eight exact-head checks and [PR #10](https://github.com/rasulshair/Axiom/pull/10)
was merged at [4eab3e6](https://github.com/rasulshair/Axiom/commit/4eab3e60cc5831f022d2486bc1ea5a40b791ae4d)
with exact matching tree and four successful main CI jobs.
The [restricted proof](https://github.com/rasulshair/Axiom/commit/dff52eea3075432652a7cc913c8e382dde0a90a7) was published to development and [PR #11](https://github.com/rasulshair/Axiom/pull/11) passed all eight exact-head CI jobs and was squash merged at
[b1e4280](https://github.com/rasulshair/Axiom/commit/b1e42809f25382aef0ecadf9fa80c2b664a294c7)
with matching source tree and all four post-merge CI jobs successful.
The [paired evaluation](https://github.com/rasulshair/Axiom/commit/8ab50b1f3cb9bc95e3cc00891998c0ee7cae592b)
was published to development with matching verified tree and
[PR #12](https://github.com/rasulshair/Axiom/pull/12) opened.
The [launcher proof example](https://github.com/rasulshair/Axiom/commit/81b7fa7aae4863c9db96540acf075ab3b3befe86)
was published to development; PR #12 now tracks the updated exact head.
The earlier evaluation head was not merged while checks were pending.
The extended targets remain open: 419 selected test identities are documented toward the 1,000 distinct
meaningful-test goal; the target is not established, ten distinct campaigns total 19,572,144 of 500 million
executions, and the benchmark inventory has 54 comparable cases (12 original, 15 repeated SAXPY shapes, nine rectangular matrix-vector shapes, nine repeated dot lengths and nine stencil widths); all 54 have ten-run Hyperfine cohorts, meeting the numerical inventory target without establishing the other release gates. The earlier exploratory trials are not distinct workloads.
The paired alias and three-axis tiling comparisons include regressions. The
full-width j variant is a useful source-level alternative but is not a
validated compiler profitability policy. The explicit worker experiment
likewise contains adverse cases, fallback and unmeasured actual worker counts.
Keep all experimental paths opt-in. The six integer-boundary and proof-budget
regressions are integrated in the December 22 review below.
Keep the default route unchanged before evaluating broader numerical kernels.
Extend verification only when a proven legality or profitability gap requires it. Preserve ordered
arithmetic and the baseline. No automatic policy without repeated
comparative correctness and profitability evidence.
Do not choose an automatic SLP or unroll policy without reproducible
profitability and correctness evidence. Do not infer profitability from
static counts or measure progress by repeated runs.
Preserve the original reference and do not count reruns as distinct cases. The viewer remains local, not a deployed
service or independently audited security boundary. No release declaration
until all relevant evidence and permissions are confirmed.

## December 22 — Integer-boundary proof verification

[PR #12](https://github.com/rasulshair/Axiom/pull/12) merged at
[15e2de47](https://github.com/rasulshair/Axiom/commit/15e2de47f5e6b897dd4361b8fba355fe641aef8b)
after all eight checks on its exact head passed. The merge tree matches
`995c048`; all four main CI jobs passed on the merge revision.
The v1.0 accepted reference remains `d0daefd`.

The [native oracle](../tests/ir_array_rse.py) includes wrapping add, subtract
and multiply, two reachable loop remainder traps, and bounded proof
evaluation with a balanced expression. All 37 source cases and 370 native
comparisons passed against the reference and four current routes at O0/O3.
The six new inputs check exact output, trap status/location, store counts
and preserved index checks. Three new unit tests assert complete graph
preservation on refusal. [Raw native comparisons](../metrics/verification/array-rse-paths.json)
and [annotated proof coverage](../metrics/verification/array-rse-boundary-coverage.txt)
show all three overflow fallbacks executed seven times each and the budget
exhaustion path executed ten times. The proof remains conservative and
opt-in; no compiler or language semantics changed in this verification.
The coverage build ran 139 CTest groups and reached 96.55% source line and
91.58% branch coverage. The proof file reached 96.85% line and 81.25%
branch coverage. All five local configurations passed 139 CTest groups
each, including Clang debug, GCC debug and optimized Clang ASan/UBSan
with leak detection disabled locally. GCC 13 used the host-compatible
shared libstdc++ for local linking. Formatting and static analysis passed
(15 translation units, no actionable diagnostics). The selected identity
inventory is 419; no new timing measurements or fuzz campaigns were run.

Next: harden named LLVM IR, assembly and object emission. Isolated tests
reproduced truncated existing output after a real file-size-limit write
failure, followed output symlinks, and blocked on a FIFO without a reader.
Use the native linker's established temporary-sibling publication rule and
verify all three artifact modes plus the existing stdout and input identity
checks. Keep release and experimental acceptance criteria intact.

The boundary verification was published at [0470971](https://github.com/rasulshair/Axiom/commit/0470971cd851cfd8b36dd3bca60b338472f0c94e);
[PR #13](https://github.com/rasulshair/Axiom/pull/13) opened with CI
in progress. The report archive regenerated byte-for-byte twice and
passed 128 release-evidence tests.

## December 22 — Named artifact output safety (BUG-007)

The [regression](../tests/artifact_output.py) fails on the previous compiler:
a real file-size limit damages an existing artifact. Output symlinks also
modify unrelated targets and an unread FIFO blocks. All three named IR,
assembly and object modes now stage output in an exclusive temporary
sibling, check write and close errors, then atomically rename the successful
artifact. Failure preserves the old contents or leaves a new path absent.
Private regular-file permission bits cannot broaden under the umask;
ownership, ACLs and other metadata are not retained. Named nonregular
destinations fail promptly. Text stdout remains available; native object
stdout to a nonseekable pipe was unsupported before and remains so.

[Raw red/green evidence](../metrics/verification/named-artifact-regression.json)
records 24 real observations, including bounded failed FIFO attempts and
mode-0600 preservation. [Exact artifact comparisons](../metrics/verification/named-artifact-binary-replay.json)
record 72 byte-identical pairs across three example sources, three direct
and graph routes, two optimization levels and four emission modes;
native output matched the checked-in answers. [Clean first run and relocated
installation](../metrics/verification/named-artifact-quickstart.log) and
[local viewer](../metrics/verification/named-artifact-viewer-clean.json)
passed from a fresh test-disabled build. This does not establish independent
user adoption or a crash-durable storage guarantee. All five local
configurations passed 140 CTest groups each, as did coverage with 96.34%
source lines and 91.49% branches. Local fatal ASan/UBSan had leak detection
disabled; formatting and static analysis passed (15 translation units,
zero actionable diagnostics). The exact integrated release binary matches
the recorded candidate binary hash.

Next: handle raw compiler input paths consistently. A directory produces
a low-level file-buffer error and an unread source FIFO blocks (bounded
reproduction); regular source symlinks and missing-file diagnostics must
remain supported. Test direct --check, dump and emission paths before
changing the input reader; preserve checked language semantics and all
acceptance gates.

## December 22 — Source input diagnostics (BUG-008)

The named-artifact work was published on development at
[669218a](https://github.com/rasulshair/Axiom/commit/669218af6c79e208d414c2c8eb6ac44c595c4276).
The raw compiler previously opened arbitrary paths: directory input
produced a low-level exception and an unread source FIFO blocked.
The [regression](../tests/input_path.py) now checks regular files, regular
symlinks, directories, FIFOs and missing inputs in check, dump and emission
modes. The implementation checks the source path and opened descriptor,
opens nonblocking, then reads until EOF while handling EINTR and closing
via RAII. The test exercises a source spanning multiple read buffers and
native expected output. It does not establish adversarial filesystem
security or concurrent-source mutation semantics.

[Raw observations](../metrics/verification/input-path-regression.json)
contain 42 actual baseline/candidate path-mode probes (including six
bounded baseline FIFO timeouts) and six valid output byte comparisons.
The source and unrelated output remained intact for invalid inputs.
No change to language or numerical semantics is intended. All five local
configurations and coverage passed 141 CTest groups each; source line
coverage 96.24%, branch coverage 91.33%. ASan/UBSan passed locally with
leak detection disabled. Formatting/static analysis passed (15 translation
units, no actionable diagnostics). The integrated release binary matched
the measured candidate hash. A fresh test-disabled [quickstart and relocated
install](../metrics/verification/input-path-quickstart.log) and [local
viewer](../metrics/verification/input-path-viewer-clean.json) passed with
exact current source hashes.

Next: correct the real stdout destination identity error found when a
literal dash filename aliases the input. Check text and seekable object
streams and preserve real named alias rejection and write diagnostics.
Retain conservative graph legality and profitability gates.

## December 22 — Stdout destination identity (BUG-009)

The source-input hardening was published at
[53875cf](https://github.com/rasulshair/Axiom/commit/53875cf38aeb74481c188490ef37a95873c72322).
The [stdout regression](../tests/stdout_identity.py) isolates a literal
dash file that is a hard link to the source. The old driver's path
identity check incorrectly refused LLVM IR, assembly and seekable
object stdout. It now skips that check only for non-executable stdout
routes; actual named output aliases remain rejected, native executable
`-o -` remains a named path, and real stream write failures are reported.

[Raw observations](../metrics/verification/stdout-identity-regression.json)
cover 20 stream probes, 18 named alias refusals and four stream-error
probes. The five prior false identity rejections are corrected; successful
candidate output bytes exactly match the previous compiler's ordinary
stdout. The source remained intact in every probe. The real Linux
ENOSPC stream errors report write failures rather than false path aliases.
No change to code generation or numerical language semantics is intended.

The integrated [five-configuration matrix](../metrics/verification/matrix.json)
and [coverage build](../metrics/coverage-tests.log) each passed 142 CTest
entries. Coverage was 96.36% source lines and
91.38% branches. Local ASan/UBSan passed with
leak detection disabled. Formatting/static analysis passed (15 translation
units, no actionable project diagnostics). The integrated release binary
matched the measured candidate hash. The fresh test-disabled [quickstart
and relocated installation](../metrics/verification/stdout-identity-quickstart.log)
and [local viewer](../metrics/verification/stdout-identity-viewer-clean.json)
passed with exact current source hashes. No new benchmark or fuzz results.

Next: extend experimental initialization/store proof correctness evidence
to a representative non-SAXPY numerical kernel with a complete independent
oracle, preserving checked evaluation and the accepted default. Keep any
profitability policy opt-in until supported by paired measurements.


## December 22 — Complete object streams (BUG-010)

The preceding stdout identity fix was published at
[78df449](https://github.com/rasulshair/Axiom/commit/78df449b8172f901ecbd127c643237c2ecbb1df0).
The new [object stdout regression](../tests/object_stream.py) caught
partial output on pipes and silent corruption on append or positioned
stdout. LLVM object emission patches earlier offsets; the fix uses a
memory-backed seekable writer only for object stdout and transfers the
complete bytes to the final stream. Named files retain direct emission
and atomic replacement. Buffer memory is proportional to object size.
No language or default optimizer change.

[Measured raw observations](../metrics/verification/object-stream-regression.json)
cover two numerical examples, both lowering paths and O0/O3. Eight
baseline pipe attempts failed after emitting incomplete data; 24 append
or positioned attempts silently returned success with incorrect bytes.
All 40 candidate stream comparisons exactly matched named object bytes
(including prefixes), and all 16 baseline/candidate ENOSPC probes failed
with a write diagnostic. Both piped numerical objects were linked and
executed against their checked example outputs. No timing or fuzz claim.

The integrated [five-configuration matrix](../metrics/verification/matrix.json)
and [coverage build](../metrics/coverage-tests.log) each passed 143 CTest
entries. Coverage was 96.34% source lines and
91.36% branches. Local ASan/UBSan passed with leak
detection disabled. Formatting/static analysis passed (15 translation
units, no actionable project diagnostics). The integrated release binary
matched the measured candidate hash. A fresh test-disabled [quickstart,
relocated install and piped object link](../metrics/verification/object-stream-quickstart.log)
and [local viewer](../metrics/verification/object-stream-viewer-clean.json)
passed with exact current source hashes.

Next: correct another confirmed stream failure: frontend and graph dumps
and version output return success on ENOSPC. Preserve normal output,
source diagnostics and silent check behavior. Then extend the experimental
initialization-store proof to a full one-dimensional stencil with a complete
independent oracle; retain conservative refusal and index checks.


## December 22 — Inspection stdout error status (BUG-011)

The preceding object stream fix was published at
[0b2a289](https://github.com/rasulshair/Axiom/commit/0b2a28993417dd92696d3c8a36a43321f09c0d81).
The first five December 22 changes were squash-merged in
[PR #13](https://github.com/rasulshair/Axiom/pull/13) at
[245fb9c](https://github.com/rasulshair/Axiom/commit/245fb9cd4d52010890cf00d6449bca6690c9bb31)
after all eight exact-head checks passed ([push](https://github.com/rasulshair/Axiom/actions/runs/51055314356),
[PR](https://github.com/rasulshair/Axiom/actions/runs/51055323719)).
The main tree matched the verified development head; main's post-merge
checks were pending at readback.
The [inspection regression](../tests/dump_output.py) found nine silent
write failures on Linux ENOSPC: all seven dump modes, version and a
large token dump. The driver now flushes and checks successful stdout
inspection before selecting its exit status. Failed source analysis
retains its diagnostic and exit status, while silent check does not
require writable stdout. No numerical or lowering changes.

[Actual baseline/candidate evidence](../metrics/verification/dump-output-regression.json)
records 44 observations. All nine prior false-success ENOSPC outcomes
now report failure; all nine ordinary inspection output pairs are byte
identical, and check/source-diagnostic cases retain behavior.

The integrated [five-configuration matrix](../metrics/verification/matrix.json)
and [coverage build](../metrics/coverage-tests.log) each passed 144 CTest
entries. Coverage was 96.35% source lines and
91.38% branches. Local ASan/UBSan passed with leak
detection disabled. Formatting/static analysis passed (15 translation
units, no actionable project diagnostics). The integrated release binary
matched the actual measured candidate hash. A fresh test-disabled
[quickstart, relocated installation and launcher inspection failure check](../metrics/verification/dump-output-quickstart.log)
and [local viewer](../metrics/verification/dump-output-viewer-clean.json)
passed with exact current source hashes. No new benchmark or fuzz results.

Next: integrate the complete-array stencil proof cases, compare accepted
reference and current routes, retain all index checks and conservative
refusals. Keep experimental optimization opt-in.


## December 22 — Full-array stencil proof controls

The preceding inspection-output fix was published at
[7349ddf](https://github.com/rasulshair/Axiom/commit/7349ddf483c98a1e695198aa11b01a21d019eb60).
The [new stencil cases](../tests/ir_array_rse.py) use a ping-pong
one-dimensional kernel with three passes (six sweeps) at widths 3, 17,
65 and 257. An independent exact dyadic model checks every cell.
A same-value first boundary reassertion and a tail-first reassertion with
a subsequent changed boundary permit one removal each; a changed first
boundary and runtime-dependent initialization must refuse. Graph
checks preserve all 13 bounds-check source locations and both calls to
the sweep function, keep every other store and require byte-identical
graphs on refusal. No production compiler or default-policy change.

The [actual native and graph record](../metrics/verification/array-rse-paths.json)
contains 41 source cases and 410 complete accepted-reference/current-route
comparisons, including 40 complete stencil comparisons. The [eight
matched LLVM pairs](../metrics/verification/stencil-rse-llvm.json.gz)
retain both flags at O0/O3. At O0 each proven case removes one static
double store site (7 to 6); the refusals are identical. At O3 the width-3
pair is identical (0 sites), the width-65 pair changes from 31 to 30
scalar/fixed-vector double store sites, and the width-17 and width-257
refusals are identical (0 and 44 sites respectively). These are static
IR counts, not executed stores or timing. The documented [launcher
inspection workflow](../metrics/verification/stencil-rse-user-workflow.log)
actually printed the three expected values and showed seven versus six
graph store sites. The accepted compiler remains the reference.

Publication: the prior inspection-stream change (7349ddf) passed all eight
CI jobs and was squash-merged through PR #14 as 3f5dfd0; the published
main tree exactly matched that development head.

Verification: all five build configurations passed 144/144 CTest entries;
coverage passed 144/144 with 96.35% source-line and 91.41% branch coverage.
Local ASan/UBSan passed (leak detection disabled in this environment).
Formatting and static analysis passed. No new benchmark timing or fuzz
executions are claimed.

Next: investigate whether the existing opt-in initialization-store proof
has a measurable profitability benefit outside SAXPY, with a matched
numerical stencil comparison and all adverse results retained. Avoid any
default-policy change until supported by legality and measurements.

## December 23 — Matched stencil profitability evidence

The prior full-array proof change at [48a9685](https://github.com/rasulshair/Axiom/commit/48a96850b1534715e0c7d1866ec492a0f2e41314)
passed both [development](https://github.com/rasulshair/Axiom/actions/runs/51060366377)
and [pull request](https://github.com/rasulshair/Axiom/actions/runs/51060427619)
workflows and was squash-merged through [PR #15](https://github.com/rasulshair/Axiom/pull/15)
as `8ec9d82`; all four [main jobs](https://github.com/rasulshair/Axiom/actions/runs/51313684815) passed.

The three timer-instrumented sources independently verify every output
cell on the accepted reference, direct backend and both graph proof routes.
The [matched measurements](../metrics/verification/stencil-profitability-timing.json.gz),
recorded December 22 Pacific, preserve all 66 complete observations including
warmups, plus [raw graph proofs](../metrics/verification/stencil-profitability-proof.json.gz),
[LLVM shape](../metrics/verification/stencil-profitability-shape.json),
reference output bodies, recompiled binary identities and before/after host
snapshots. Today's integration validates exact provenance and within-round
on-minus-off differences rather than comparing unpaired medians alone.
At the measured sizes the off/on timing ranges overlap, and an identical-binary
refusal control also varies. The study is exploratory; no speedup or automatic
policy change is justified. All adverse outcomes remain in the archive.
No new compiler functionality, benchmark workloads or fuzz executions are claimed.
Today's rebuilt accepted and current compiler binaries have distinct compiler
hashes from the original measured binaries. The [independent replay](../metrics/verification/stencil-profitability-replay.log)
matched all twelve native executable/output digests, all six LLVM dumps,
and every graph proof and reference body. The two recorded source revisions
have identical compiler, runtime and CMake files. No timings were replayed.

The six [focused replay tests](../tests/stencil_profitability_checks.py) cover
provenance, sample pairing and tampered numerical records; they now run in
CTest. All five [local configurations](../metrics/verification/matrix.json)
and the [coverage suite](../metrics/coverage-tests.log) passed 145/145 entries;
96.35% source lines and 91.41% branches. ASan/UBSan passed with local leak
detection disabled. Formatting and static analysis passed.
[Reproduction instructions](DEVELOPMENT.md) retain the independent
reference and warmup controls. A [fresh test-disabled quickstart and relocated
installation](../metrics/verification/stencil-profitability-quickstart.log)
and local viewer passed. No independent user feedback is available.

Next: fix the observed native executable replacement mode broadening;
retain the linker's owner-executable mode while preventing new group/other
permissions on a pre-existing regular file. Then verify the reduced regression,
full compiler matrix, baseline equivalence and the documented workflow.


## December 23 — Native executable permission preservation

The [stencil study](https://github.com/rasulshair/Axiom/commit/6a01cf70270391ef2e68cf4abd27fa905490b9b1)
was published to development at `6a01cf7`; [PR #16](https://github.com/rasulshair/Axiom/pull/16)
tracks integration. [BUG-012](BUGS.md) reproduces a regular executable
with private mode 0700 becoming 0755 after recompilation with umask 022.
The native linker stages its successful output as before, but removes
any group/other mode bits absent from the previous regular destination
before renaming. Linker-selected owner access, stronger umask restrictions,
new outputs, symlink replacement and failure isolation remain intact.

The [regression](../tests/native_mode.py) runs the actual resulting program
in 24 replacement cases across two umasks and both compiler routes,
plus four symlink controls. [Raw baseline and candidate observations](../metrics/verification/native-mode-regression.json)
retain the reproduced failure. Six [paired executable and complete output
hashes](../metrics/verification/native-mode-binary-replay.json) match the
verified prior development compiler. The existing native-link failure
regression passed. The [clean test-disabled quickstart](../metrics/verification/native-mode-quickstart.log)
also verifies the documented private executable workflow (mode 700, dot
product 30), relocated installation, and local viewer. No independent
user feedback is available.

All five [local configurations](../metrics/verification/matrix.json) and
[coverage build](../metrics/coverage-tests.log) passed 146/146 entries.
Coverage is 96.27% of source lines and 91.39% of branches. ASan/UBSan passed
with local leak detection disabled; formatting and static analysis passed.
No new performance claims or fuzz executions. The accepted comparison
compiler and opt-in policy remain unchanged.

Next: add and verify exact binary64 decimal rounding, integer conversion
boundaries, signed zero across joins/loops, and unordered/infinite operations
across all optimization levels, comparing direct and experimental paths
against the accepted compiler. The initial independent oracle probe passed;
integrate a durable regression and archive only after full verification.

## December 23 — Binary64 boundaries across optimization levels

The native mode fix at [d30830c](https://github.com/rasulshair/Axiom/commit/d30830cffd4601ab8cc975a77f221c6b9e588b86)
was published to development; [PR #16](https://github.com/rasulshair/Axiom/pull/16)
continues to track the verified changes.
The [new boundary test](../tests/float_edges.py) adds four independently
specified sources: decimal ties and subnormal rounding; integer conversion
at binary64 halfway values and i64 limits; signed-zero joins/back edges;
and unordered comparisons and arithmetic with NaN/infinity. Expected
Boolean outputs avoid unstable nonfinite number formatting. All 112
[archived native observations](../metrics/verification/float-edges.json)
compared the accepted reference and six current routes at O0/O1/O2/O3.
Each current route is now exercised by CTest; the release evidence validator
requires all 96 live current observations and the independent exact answers.
Four unique source identities, not 112 separate tests, are added. All five
[local configurations](../metrics/verification/matrix.json) and
[coverage build](../metrics/coverage-tests.log) passed 147/147 entries.
Coverage remained 96.27% lines and 91.39% branches; local ASan/UBSan passed
with leak detection disabled. Formatting/static analysis and the five new
[archive checks](../metrics/verification/float-edges-evidence-tests.log) passed.
A [clean test-disabled build](../metrics/verification/float-edges-quickstart.log)
ran the current boundary suite, quickstart and viewer. No production compiler or language-contract
change. No new timing claims or external user feedback.

Next: replay the newly added numerical boundary inputs under sanitizer
fuzzing with a focused frontend corpus, covering extreme exponents,
subnormals and malformed tokens; record the actual campaign and findings.

## December 23 — Focused floating-point frontend fuzz

PR #16 merged at [2c5b6c4](https://github.com/rasulshair/Axiom/commit/2c5b6c42d613a0aeccc84bec5dd092cfdbfc5ea9)
after both exact-head workflows passed. The complete binary64 regression
was published at [5fde18b](https://github.com/rasulshair/Axiom/commit/5fde18b3dd18f3db163963c0b032c83b144194d2);
[PR #17](https://github.com/rasulshair/Axiom/pull/17) tracks it.
The [frontend campaign](../metrics/fuzz-frontend-20261223T111950Z.json)
ran the verified historical d30830c frontend instrumented with ASan/UBSan
for 181.108 elapsed seconds, completing 1,381,333 executions. Six focused
seeds cover decimal boundaries, conversion ties, signed zero, nonfinite
operations, extreme and malformed exponents. All 28 preflight source/build
hashes matched the exact verified historical Git revision. No crash or
sanitizer finding was reported; local leak detection was disabled and an
external symbolizer warning limits stack traces. The [replay](../metrics/verification/frontend-boundary-corpus-replay.json)
completed 1,205 executions over the 1,204 [saved inputs](../metrics/verification/frontend-boundary-corpus.tar.gz)
with the same binary; these repeat executions are excluded from totals.
The [evidence tests](../tests/frontend_boundary_checks.py) exercise real
records and reject invalid sanitizer configuration, provenance, seed bytes,
counts, mixed logs and replay duplication. The production compiler and
language contract are unchanged. No new timing claim or user feedback.

All five [local build configurations](../metrics/verification/matrix.json)
and [coverage](../metrics/coverage-tests.log) passed 147/147 entries;
coverage remained 96.27% of source lines and 91.39% of branches.
The separate local ASan/UBSan build passed with leak detection disabled;
formatting and static analysis passed. The focused archive checks passed
11/11, and the campaign accounting CTest passed 26 checks. The [results
report](../metrics/RESULTS.md#fuzz-campaigns) separates the new campaign
from its replays. The distinct source test count is unchanged; evidence
validator reruns are not numerical test cases. The extended coverage and
benchmark thresholds are satisfied by the measured scope, while distinct
test and cumulative fuzz targets remain open. No new release claim.

Next: fix a reproducible user workflow failure when an output directory or
TMPDIR includes a literal percent sign. Preserve exclusive temporary-file
creation, file permissions, cleanup, and byte-identical generated outputs.

## December 23 — Literal temporary directory and output paths

The focused fuzz campaign was published at [6f21c29](https://github.com/rasulshair/Axiom/commit/6f21c29983954c6460e0dffd974e4713d8f90e8a);
[PR #18](https://github.com/rasulshair/Axiom/pull/18) tracks integration.
PR #17 merged after its exact head passed all eight checks at
[7a471ed](https://github.com/rasulshair/Axiom/commit/7a471edeb7f5ddf15adf188e93fae388e7a85093).
[BUG-013](BUGS.md) reproduces failures when either the named output
directory or the native TMPDIR contains percent signs. LLVM's unique
filename model substituted literal parent path characters. Generate the
random basename separately, use exclusive creation with the original
mode and bounded collision retries, then preserve cleanup and atomic
publication. Write the transient native object through the held private
descriptor. Language semantics and optional optimization policy remain
unchanged.

The [regression](../tests/literal_temp_paths.py) recorded 18 genuine
baseline failures and 14 controls. All 32 candidate observations passed,
separating output-only, TMPDIR-only, combined and ordinary metacharacter
paths across two compiler routes and four output modes. Every candidate
artifact matched its ordinary-path reference and all archived baseline
and candidate reference hashes matched. Private access and cleanup were
preserved; native runs printed 42. The integrated compiler reproduced
the isolated candidate's complete observations. See the
[raw record](../metrics/verification/literal-path-regression.json).
The [fresh test-disabled workflow](../metrics/verification/literal-path-quickstart.log)
passed editable examples, viewer, relocated install and the documented
percent-directory dot product (30, no remaining scratch files). An
additional install test initially received a relative build path; since
that test changes its working directory it failed to find the build.
Rerunning with the absolute build path passed, as did the quickstart's
original relocation check. No independent user feedback.

All five [local build configurations](../metrics/verification/matrix.json)
and [coverage](../metrics/coverage-tests.log) passed 148/148 entries,
including the new literal path CTest. Source line coverage was 96.18%,
branch coverage 91.31%; local ASan/UBSan passed with leak detection disabled.
Formatting/static analysis and seven [archive checks](../metrics/verification/literal-path-evidence-tests.log)
passed. No new timing or fuzz claim; no new unique numerical source
identity counted for repeating one input over path combinations.

Next: verify stack/heap storage boundaries, zero initialization,
recursive ownership, forwarded aliasing and nested early-return cleanup
using exact numerical outputs and a test-only native allocation observer
against the accepted compiler and both current lowering implementations.

## December 23 — Verify array storage thresholds and recursive lifetimes

The literal-path fix was published at
[97ef9a9](https://github.com/rasulshair/Axiom/commit/97ef9a98792ec69adce7ffff9b31fb72ab2109a2),
with [PR #18](https://github.com/rasulshair/Axiom/pull/18) tracking integration.
Six distinct numerical inputs exercise the 64 KiB threshold, repeated
zeroing, rank-two borrowing, recursive allocations and forwarded aliases,
nested early returns and zero-trip loops. The independent expected
answers and ownership traces match 72 actual native executions and 48
separately linked runtime allocation audits across the accepted compiler
and five current routes at O0/O3. The audit wraps real allocation and
free calls, verifies sizes and LIFO cleanup, and requires no live
allocations at exit. See the [runner](../tests/heap_boundaries.py),
[observer](../tests/heap_boundary_audit.c) and
[raw evidence](../metrics/verification/heap-boundaries.json). These are
specific bounded cases, not a general memory safety proof. No compiler
or language semantics change, performance measurement or new fuzz claim.
The [fresh test-disabled workflow](../metrics/verification/heap-boundary-quickstart.log)
ran the examples, local viewer, relocated installation and the storage
checks; no independent user feedback has been observed.

All five [local build configurations](../metrics/verification/matrix.json)
and [coverage](../metrics/coverage-tests.log) passed 149/149 entries;
96.18% source line coverage and 91.31% branch coverage were unchanged.
ASan/UBSan passed with local leak detection disabled. Formatting/static
analysis and six [archive checks](../metrics/verification/heap-boundary-evidence-tests.log)
passed. Distinct test and cumulative fuzz targets remain open; retain
baseline and opt-in policy. No new release claim.

Next: add an editable, stable population-variance example, check exact
large-offset cases against an independent oracle and C++ reference, and
verify the documented clean and relocated installed workflows.

## December 23 — Editable large-offset variance example

The ownership checks were published at
[1ff4411](https://github.com/rasulshair/Axiom/commit/1ff44112e162221c802baae34151bbb841903565),
with [PR #18](https://github.com/rasulshair/Axiom/pull/18) tracking integration.
An editable [population variance example](../examples/variance.ax)
computes centered squared deviations using Welford's update, with an
independent shifted two-pass C++ example and a rational arithmetic oracle.
The five numerical cases, including large common offsets, an outlier edit,
constant and reversed inputs, matched 60 complete native comparisons
across the accepted compiler and five current routes at O0/O3. The
[raw record](../metrics/verification/variance-example.json) includes
actual results and the C++ reference result; no general numerical error
bound, timing or new fuzz measurement is claimed. Compiler semantics and
experimental defaults are unchanged.

Run `./axiom run examples/variance.ax` to obtain 1000000000004 and 5;
edit the last reading to 1000000000011.0 to obtain 1000000000005 and 14.
The [fresh test-disabled workflow](../metrics/verification/variance-quickstart.log)
checked original and edited runs, graph inspection, local viewer and
relocated installation. The initial test matrix and coverage gate failed
because the historical remarks validator globbed today's examples instead
of its original measured set. Pin the 14 historical sources from the
original archive and retain their actual 56 comparisons unchanged. The
[regression checks](../metrics/verification/variance-remarks-scope-tests.log)
pass 9/9, including rejection of a missing historical comparison. No
independent user feedback yet.

PR #18 subsequently passed all eight checks on 1ff4411 and merged as
[82d3d51](https://github.com/rasulshair/Axiom/commit/82d3d516021d87c7447b8a4ac8754ae90a8e1693),
with byte-identical verified tree. Report preflight also caught that
adding the example to the shared C++ benchmark reference would invalidate
historical reference digests. Use a separate `variance_example_reference`
executable like the existing specialized examples; the measured shared
C++ reference remains byte-identical. The final local workflow reruns
both differential suites with the separate reference.

Final five local build configurations and coverage passed 150/150,
including current direct/graph differential tests and the relocated
install. Source line coverage remained 96.18%, branch coverage 91.31%;
ASan/UBSan passed with local leak detection disabled. Formatting/static
analysis and five [archive checks](../metrics/verification/variance-evidence-tests.log)
passed. Distinct test and cumulative fuzz targets remain open. No new
release or independent adoption claim.

Next: make malformed local inspection requests reliably return bounded
JSON errors, with real HTTP red/green regression and recovery evidence.
Keep the viewer local and preserve earlier browser provenance.

## December 25 — Long-expression lowering

A debug build of development 6b66823 reproduced stack exhaustion
with a legal grouped arithmetic expression across direct and graph
native compilation at O0 and O3. The three smaller controls passed
on all four routes. Both AST-to-IR lowerers now use an explicit left
spine and emit operations in the original tree order. No language
contract or experimental default changed. The focused candidate
check passed all sixteen observations (four distinct programs).
[Recorded observations](../metrics/verification/long-expressions.json)
retain actual red/green outputs. All 36 ordinary example LLVM and graph
artifact comparisons matched the preceding debug compiler byte for byte.
## December 26 — Complete long-expression verification

The same source/test patch was recovered against the unchanged verified
development tree. Release, Clang debug and GCC release each passed
151/151 on December 25; fresh GCC debug and Clang RelWithDebInfo with
ASan/UBSan passed 151/151 on December 26.
[Matrix and raw summaries](../metrics/verification/matrix.json) retain the
actual run dates; local leak detection was disabled. The independent
[fresh GCC debug regression](../metrics/verification/long-expression-gccdebug-revalidation.json)
passed all sixteen observations again. Coverage passed 151/151 on
December 25 with 96.14% source lines and 91.28% branches. Formatting and
static analysis passed with no actionable project diagnostics. The
[clean test-disabled workflow](../metrics/verification/long-expression-quickstart.log)
ran editable examples, IR, assembly and relocated installation with the
restored Debian toolchain. Report preflight identified stale clean-viewer
source hashes; refreshed the [clean viewer record](../metrics/verification/playground-slp-clean.json)
from a new candidate archive with testing disabled, including editable
matrix-vector inspection and actual source-located remarks. No new
independent user feedback. No new fuzz
executions or benchmark measurements are claimed, and the four regression
programs are separate from the conservative selected identity inventory.
All 206 report-evidence tests passed and two clean archive replays
matched all nine tracked report outputs. All experimental defaults
remain unchanged. The merged reference
acceptance decision is unchanged; no release artifact is claimed.

Next: finish and publish the separately recovered local inspection
HTTP error handling change with its full verification and archive replay.


## December 26 — Local inspection request recovery

The long-expression fix was published at
[9102041](https://github.com/rasulshair/Axiom/commit/9102041806914c8d1b7e2a04e8fab8aa339e3dbd).
[BUG-015](BUGS.md) is the separate local viewer defect recovered from
December 24. The previous verified development server disconnected twice
and returned expected results for eleven controls. The candidate
returns bounded JSON errors and preserves the following valid inspection.
Historical browser evidence is pinned to its actual measured source
revision; current tests use real loopback HTTP and a clean test-disabled
workflow. The fresh test-disabled checkout passed installation, original
and edited numerical examples, IR, assembly, located remarks and HTTP
responses. All 152 release and coverage test groups passed; source line
coverage is 96.14% and branch coverage 91.28%. Five archive checks passed
using actual release detail. All five [local configurations](../metrics/verification/matrix.json)
and coverage passed 152/152 CTest entries, including fresh Clang and
GCC debug builds and the separate fatal ASan/UBSan configuration. Local
leak detection was disabled. Static analysis and formatting passed, with
zero actionable project diagnostics. All 211 release-evidence tests
passed and two clean archive replays matched all nine tracked outputs.
No compiler changes, new benchmark measurements or new fuzz campaigns
are claimed. Experimental defaults
remain unchanged; the viewer stays local.

Next: close the release-report provenance gap for the long-expression
regression by checking the recorded source, exact native outcomes and
current release evidence, without counting repeated modes as distinct tests.

## December 26 — Long-expression release evidence

The separate local viewer recovery was published at
[25f51da](https://github.com/rasulshair/Axiom/commit/25f51da71f529c09f4d97648b58ff987b6b2c6bb).
A temporary archive of the preceding compiler commit accepted a deliberately
incorrect candidate output in the long-expression result when regenerating
reports. The [report-gate log](../metrics/verification/long-expression-report-gate.log)
records the previous successful exit and the corrected rejection.
The [validator](../scripts/long_expression_evidence.py) requires the
original source fingerprint and exact oracle per route and optimization
level, baseline sanitizer outcomes/controls, and the corresponding
current release results. Ten [archive checks](../metrics/verification/long-expression-evidence-tests.log)
passed, including damaged results, missing/duplicated modes and live
evidence. The selected identity inventory now includes the four already
tested sources once each: 442 selected IDs, not four newly authored
programs or sixteen distinct mode runs.

All 221 release-evidence tests passed and two clean archive report
replays matched all nine tracked outputs. The three affected CTest groups
(campaigns, inventory and identity rules) passed in each of six local
configurations, including the sanitizer and coverage builds
([log](../metrics/verification/long-expression-affected-groups.log)).
The native sources, generated test inputs, CTest definitions and viewer
are unchanged from 25f51da; their full matrix, coverage and sanitizer
evidence remains the preceding measured result, not a new native run.
The verified reference compiler and all experimental defaults are
unchanged. No new benchmark, fuzz or independent user adoption claim.

Next: review the remaining grouped-expression AST traversals for practical
compiler resource limits, preserving legal input evaluation and the
reference path. Add focused regressions only for reproduced defects or
specific unverified semantic boundaries.

## December 26 — Grouped right-operand evaluation

The preceding report-validation change was published at
[d9a05f3](https://github.com/rasulshair/Axiom/commit/d9a05f3ef15653562e266a63905e44463c75aa50);
its push and pull request CI workflows succeeded. The new
[right-operand tests](../tests/right_expressions.py) check four generated
programs with long grouped subexpressions: ordered calls and subtraction,
skipped and evaluated Boolean right operands, and a division trap after
observable output with the exact original source location. All five
routes at O0 and O3 match independently specified outcomes. The
[current release detail](../metrics/verification/release-detail.log)
contains forty observations, not forty distinct tests. Six
[archive evidence checks](../metrics/verification/right-expression-evidence-tests.log)
reject missing or incorrect identities and outcomes.

The five [fresh local configurations](../metrics/verification/matrix.json)
and coverage build each passed 153/153 CTest entries, including the
separate fatal ASan/UBSan build (local leak detection disabled).
Coverage remains 96.14% source lines and 91.28% branches. Formatting and
static analysis passed with no actionable project diagnostics. A
[fresh test-disabled quickstart](../metrics/verification/right-expression-quickstart.log)
passed installation, edited examples, inspection and relocation; the
[clean viewer record](../metrics/verification/playground-slp-clean.json)
also matches the new source fingerprints. All 227 release-evidence tests
passed, and two clean archive report replays matched the nine tracked
outputs. The selected identity inventory is now 446, with four new source
programs counted once each. Archived fuzz executions remain 20,953,477
and comparable benchmark cases remain 54; no new performance claims.
No compiler source, language semantics or experimental default changed.
These limited checks establish neither a general AST resource bound nor
independent adoption.

Next: verify the practical local inspection workflow for a long grouped
expression edited to contain a syntax or type error, including exact
source diagnostics and successful subsequent inspection after correction.
Keep the viewer local and retain the direct compiler as reference.

## December 26 — Local grouped-expression editing workflow

The grouped right-operand tests landed on development at
[5c0cd8f](https://github.com/rasulshair/Axiom/commit/5c0cd8f29cbc6725afa44b6dc0ad8a7b31e4c470).
The subsequent [real browser workflow](../tests/playground_grouped_browser.py)
checks long grouped source with three ordinary editing errors. The
[archived Chromium observations](../metrics/verification/playground-grouped-browser.json)
show seven inspections and five exact diagnostic clicks, including
recovery to the subsequent malformed binding and restored LLVM output
after correction. No page errors or external requests were observed.
The packaged headless shell was recovered from signed Debian package
metadata; compiler and viewer sources had no changes. Seven evidence tests
reject corrupted archived results, and the record is explicitly pinned
to its measured compiler revision. All 234 release-evidence tests passed;
[all five affected CTest groups](../metrics/verification/playground-grouped-affected.log)
passed in each of six local configurations, including sanitizer and
coverage. Both archive replays matched all nine tracked outputs. The
full 153-group matrix, 96.14% line coverage and 91.28% branch coverage
remain the preceding measured evidence from 5c0cd8f, not new whole-native
runs. The selected inventory remains 446. This is a tested local workflow,
not a new compiler feature, benchmark, fuzz campaign or evidence of
independent adoption.

Next: check source navigation and diagnostic coordinates for ordinary
tab, CRLF and multibyte-comment edits in the compiler and local viewer;
retain byte-based source locations and do not change the language contract.

## December 27 — Source-coordinate editing clarity

The prior grouped-edit head
[4d5f863](https://github.com/rasulshair/Axiom/commit/4d5f863666f89e73906b5612d581916b8c723bec)
passed both four-job push and PR workflows. The local
[coordinate regression](../tests/playground_coordinates_browser.py) reproduced
six misleading position labels while selecting unexpected UTF-8 bytes.
The [red](../metrics/verification/coordinate-browser-red.json) and
[green](../metrics/verification/coordinate-browser-green.json) observations
show eleven clicks over six invalid inputs: all EOF insertion points were
correct, and the fixed editor displays the full selected byte range for
accented and astral characters. The compiler's byte-based errors, selection
and repaired LLVM remain unchanged. The direct and graph drivers reject
the same malformed sources and preserve an existing output artifact.
All four prior Chromium workflows and grouped editing also passed.

All five [local configurations](../metrics/verification/matrix.json) and
coverage passed 153/153 CTest entries. Clang/GCC debug and dedicated
ASan/UBSan had fatal checks enabled, with local leak detection disabled.
Coverage was 96.14% source lines and 91.39% branches; formatting and static
analysis reported no actionable project findings. The
[clean quickstart](../metrics/verification/coordinate-quickstart.log)
and [test-disabled loopback smoke](../metrics/verification/playground-slp-clean.json)
passed. All 242 release-evidence tests passed and two clean archive
report regenerations matched the nine tracked output digests. The initial GCC debug build lacked the extracted shared sanitizer
dependencies; the failed setup was corrected in the local environment and
the configuration rebuilt and tested, without weakening project checks.
The 446 selected identities, 20,953,477 archived fuzz executions and 54
comparable benchmark cases are unchanged. No native compiler source or
experimental defaults changed. No independent user feedback or new
performance claims.

The development-to-main [PR #19](https://github.com/rasulshair/Axiom/pull/19)
remains open; required main branch protection could not be read through
the GitHub integration, so no merge or new release decision was made.

Next: reveal off-screen diagnostic targets in both editor axes. Real
browser probes showed correct selection but no scrolling for a long file
or expression; validate the correction across desktop and narrow layouts.

## December 27 — Revealing diagnostic targets in long source files

The byte-range change was published at
[40105da](https://github.com/rasulshair/Axiom/commit/40105daa9565bfdc1ec8871fe1e427692b3e2959).
The next independent regression examined diagnostics after one hundred
comment lines and in long unwrapped expressions. The
[baseline browser record](../metrics/verification/scroll-browser-red.json)
shows eight off-screen targets across desktop and narrow widths; the
[corrected browser record](../metrics/verification/scroll-browser-green.json)
shows all fourteen clicks revealed their selected source, including
reverse jumps and a final empty EOF line after horizontal scrolling.
The editor uses actual font/DOM geometry rather than interpreting byte
offsets as pixel counts. No compiler coordinates, language semantics or
native code changed. The existing coordinate, grouped-edit, graph, unroll,
SLP and remark Chromium workflows passed on the new viewer. A separate
typed-graph probe at line 102 also selected the exact instruction location.

All five [local configurations](../metrics/verification/matrix.json) and
coverage passed 153/153 CTest entries again. Local fatal ASan/UBSan and
formatting/static analysis passed (leak detection disabled; no actionable
project diagnostics). Source coverage remains 96.14% lines and 91.39%
branches. The [clean quickstart](../metrics/verification/scroll-quickstart.log)
and [test-disabled loopback smoke](../metrics/verification/playground-slp-clean.json)
passed; all 248 release-evidence checks passed and two clean archive
report regenerations matched nine tracked outputs. The selected native
identity inventory remains 446, archived fuzz executions 20,953,477, and
comparable benchmark cases 54. These are not new fuzz or performance
measurements. No independent adoption evidence.

Next: review containment of large LLVM/assembly output in the desktop
viewer. A repeated SAXPY source with leading comments produced a very
tall editor and document in a real 850 px viewport; the selected remark
was still visible. Check whether preserving the source and controls in a
bounded editor/output layout improves the long-output inspection workflow,
including narrow layouts, before making any change. Keep viewer local
and the reference path unchanged.

## December 27 — Bounded long-output inspection and merged recovery point

Development head [cbefa05](https://github.com/rasulshair/Axiom/commit/cbefa0524549d37356746bdb975d55b3a8d814fd)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/52100467714)
and four [pull-request](https://github.com/rasulshair/Axiom/actions/runs/52100469553)
CI jobs. After confirming the exact head, clean mergeability, repository
rules and permissions, [PR #19](https://github.com/rasulshair/Axiom/pull/19)
was squash-merged into [c22f016](https://github.com/rasulshair/Axiom/commit/c22f016de91180cddee1345fd06917c0b89dce2d).
The merged tree exactly matches the development tree; the next substantive
development commit includes this main revision as an additional parent.
The [main CI run](https://github.com/rasulshair/Axiom/actions/runs/52101792928)
was queued at the initial readback. No new release decision or tag.

The next [baseline browser record](../metrics/verification/layout-browser-red.json)
reproduced desktop output-driven grid expansion in four LLVM/assembly
inspections. At 1280×850 the LLVM result grew the source editor from 564
pixels to 7,437; at 1024×768 it grew from 482 to 9,607. The
[fixed record](../metrics/verification/layout-browser-green.json) confirms
all six inspections at three widths stay bounded, scroll to the end of
complete output and retain visible, correctly selected remarks. The narrow
390 px layout already passed. The output digests are identical across
red/green, and the earlier seven browser workflows passed again. No compiler
or native output behavior changed; there were no external requests or page
errors. No independent user feedback or adoption evidence.

All five [local configurations](../metrics/verification/matrix.json) and
coverage passed 153/153 CTest entries; fatal ASan/UBSan passed with local
leak detection disabled. Source coverage remains 96.14% lines and 91.39%
branches; formatting/static analysis passed with no actionable project
diagnostics. The [clean quickstart](../metrics/verification/layout-quickstart.log)
and [test-disabled loopback smoke](../metrics/verification/playground-slp-clean.json)
passed. All 256 release-evidence checks and two clean report archive
regenerations matched nine tracked outputs. The selected native identities
(446), archived fuzz executions (20,953,477) and comparable benchmark cases
(54) remain unchanged; no repeat runs counted as new measurements.

Next: make the documented edit-to-terminal workflow simpler: provide an
explicit browser-only `.ax` download and verify exact source bytes, native
output from the saved file, and no server write or execution. Keep the local
trust boundary intact and do not save source automatically.

## December 27 — Download edited programs without a manual copy

The layout fix was published at
[0528910](https://github.com/rasulshair/Axiom/commit/0528910d5d61abba689d7a1c6ceeb21a13a71629)
and [PR #20](https://github.com/rasulshair/Axiom/pull/20) opened.
[Main CI](https://github.com/rasulshair/Axiom/actions/runs/52101792928)
completed all four jobs successfully.

A real browser [baseline](../metrics/verification/download-browser-red.json)
confirmed that the documented edit-to-terminal workflow required manual
copying. The new explicit Download .ax action uses a browser Blob of the
current editor text; it does not send the source, write on the server or
execute code. The [fixed browser record](../metrics/verification/download-browser-green.json)
confirms exact 706 UTF-8 bytes at desktop and narrow widths, preserved
inspection output, unchanged downloaded bytes after reset, and independently
expected native output 12, 32, 52 in both direct and opt-in graph/SLP O3
paths. The downloaded file was compiled outside the checkout. All eight
prior browser workflows passed again. For a local workflow:

```sh
python3 -m playground.server --compiler build/quickstart/axc
```

Edit the matrix-vector example, click Download .ax, then compile the saved
file with the local compiler as described in [PLAYGROUND.md](PLAYGROUND.md).
No external requests or browser errors were observed. No native compiler
or language changes, independent adoption or performance claims.

All five [local configurations](../metrics/verification/matrix.json) and
coverage passed 153/153 CTest entries. Fatal ASan/UBSan passed with local
leak detection disabled; formatting/static analysis passed with no
actionable project diagnostics. Source coverage remains 96.14% lines and
91.39% branches. The [clean quickstart](../metrics/verification/download-quickstart.log)
and [test-disabled loopback smoke](../metrics/verification/playground-slp-clean.json)
passed; all 264 release-evidence checks passed. The selected native identity
inventory remains 446, archived fuzz executions 20,953,477 and comparable
benchmark cases 54; reruns are not counted as new tests or measurements.

Next: expose the existing stable population-variance numerical example in
the local viewer's fixed example allowlist. Verify original and edited
native results against an independent oracle, inspect the loop/typed
graph/LLVM, and validate the clean supported workflow. Keep the server
loopback-only, the baseline intact and experimental options opt-in.

## December 27 — Inspect and edit population variance in the local viewer

The source-download change was published at
[9b6bbac](https://github.com/rasulshair/Axiom/commit/9b6bbac43ba5d62cd5ca9bf6a98d28bd3adfae29).
The existing large-offset variance example previously had no choice in the
production local viewer. The new fixed example allowlist and dropdown
expose it, without changing any compiler semantics or allowing arbitrary
paths. The [measured baseline](../metrics/verification/variance-viewer-red.json)
and [real-browser candidate](../metrics/verification/variance-viewer-green.json)
show typed f64 loop inspection, the back edge, exact LLVM inspection and
source download, then four independent native-route executions of two
sources. A rational oracle verifies mean 1000000000004 and population
variance 5 for the original, and mean 1000000000005 and variance 14 after
changing the fourth measurement. The narrow editor reset passed with no
external requests or page errors. The other nine browser workflows
passed again.

```sh
python3 -m playground.server --compiler build/quickstart/axc
./axiom run examples/variance.ax -O3
```

The [fresh test-disabled quickstart](../metrics/verification/variance-viewer-quickstart.log)
and [real loopback smoke](../metrics/verification/playground-slp-clean.json)
passed, including exact five-example inventory, edited LLVM and a
relocated installation. An initial report replay rejected the changed
server hash in the historical HTTP archive; the archive now verifies the
exact originally measured server and compiler digests and still requires
all thirteen current live HTTP checks. Historical raw records are unchanged.

All five [local configurations](../metrics/verification/matrix.json)
and coverage passed 153/153 CTest entries, fatal ASan/UBSan (local leak
detection disabled) and quality checks passed with no actionable project
diagnostics. Source coverage remains 96.14% lines and 91.39% branches.
All 275 release-evidence checks passed and two clean report regenerations
matched nine tracked output digests. Native identity inventory remains 446,
archived fuzz executions 20,953,477 and comparable benchmark cases 54. No new timing or fuzz
measurements, no independent user feedback. The reference route and
experimental defaults remain unchanged.

Next: fix the reproducible launcher failure when AXIOM_AXC is a bare
relative filename in the caller's current directory. An explicit relative
path with a slash succeeds; a bare filename passed the executable check
but was incorrectly searched on PATH. Verify the relocated installed
compiler, exact native results and inspection without altering the build
defaults.

## December 27 — Resolve explicit relative launcher paths

[BUG-019](BUGS.md) was reproduced with a plain relative compiler name in
the caller's working directory: the launcher validated the file but
attempted to execute it using the shell PATH lookup. The launcher now
converts an explicit relative filename to an absolute path after verifying
it is executable. No PATH search, compiler defaults or language semantics
changed. The [red](../metrics/verification/launcher-path-red.json) and
[green](../metrics/verification/launcher-path-green.json) records exercise
four explicit path spellings, including a directory with spaces, checking
and running on both direct and opt-in graph routes. All twelve candidate
observations passed, including native variance results. The actual
relocated installation was also verified with AXIOM_AXC=axc from its bin
directory, as part of the [clean quickstart](../metrics/verification/launcher-quickstart.log).
The locally served variance and download browser workflows passed again.

All five [local configurations](../metrics/verification/matrix.json)
and coverage passed 153/153 CTest entries. Fatal ASan/UBSan (local leak
detection disabled) and quality checks passed; source coverage remains
96.14% lines and 91.39% branches. All 281 release-evidence checks passed.
The native identity inventory remains 446, archived fuzz executions
20,953,477 and comparable benchmark cases 54. No new throughput,
performance, adoption or fuzz measurements.

Next: preserve the accepted range-loop semantics in the experimental
compiler through explicit differential tests for effectful lower/upper
bounds, zero-trip and reversed ranges, shadowing, signed endpoints and
trapping bounds. Compare the accepted revision and current direct/graph
paths at O0/O3; keep the language contract unchanged.

## December 27 — Counted-range evaluation and snapshot regression

The launcher fix was published at
[335af5c](https://github.com/rasulshair/Axiom/commit/335af5c861ccd492dab78af153d3ee6e44ff3a23).
The [counted-range test](../tests/range_bounds.py) exercises six distinct
programs: side-effecting endpoints that share mutable storage, empty and
reversed ranges with skipped traps, nested shadowing and bound snapshots,
both signed boundaries, and a trap in either endpoint. The
[structured-loop rationale](DESIGN.md#structured-loops) remains unchanged:
a signed half-open comparison and once-only endpoint evaluation preserve
observable order without overflowing the induction variable.

All 84 [exact native observations](../metrics/verification/range-bounds.json)
passed against the previously accepted revision and six current routes
at O0/O3. The expected output, diagnostic location and status are checked
against independent oracles in addition to reference agreement. No
compiler or language change was necessary. All five [local configurations](../metrics/verification/matrix.json)
and coverage passed 154/154 CTest entries, including all 72 current-route
observations per configuration. Fatal ASan/UBSan (local leak detection
disabled) and quality checks passed. Source coverage is 96.14% lines
and 91.39% branches. A fresh test-disabled archive passed the quickstart,
relocation and [loopback smoke](../metrics/verification/playground-slp-clean.json).
All 288 release-evidence checks passed and the selected native inventory
grew from 446 to 452 distinct identities; repetitions of the same input
are not counted. Archived fuzz executions remain 20,953,477 and comparable
benchmark cases remain 54. No new timing or user adoption evidence.

Next: add targeted frontend mutation seeds for these range programs,
check seed coverage on the same instrumented frontend, retain the full
campaign log and resulting corpus, and verify its separate replay without
counting replay executions or native test repetitions.

## December 27 — Targeted range frontend mutation

The counted-range test was published at
[fcd1b44](https://github.com/rasulshair/Axiom/commit/fcd1b446de5dc7cae607602e550e324386f31d3e).
Six range source seeds extend the existing frontend corpus to cover
effectful bound calls, empty and reversed loops, shadowing, signed
extremes and trapping expressions. In identical-binary seed initialization,
libFuzzer counters increased from 670 to 679 and features from 1,764
to 1,974; these are not source line coverage.

The [completed campaign](../metrics/fuzz-frontend-20261227T120924Z.json)
and [raw log](../metrics/fuzz-frontend-20261227T120924Z.log.gz)
record 1,318,787 executions in the 180-second configured mutation run,
with exit zero and no sanitizer report or crash artifact. The
[deduplicated retained corpus](../metrics/verification/range-fuzz-corpus.tar.gz)
contains 1,214 byte inputs, including the initial seeds. Its actual
[same-binary replay](../metrics/verification/range-fuzz-replay.log.gz)
completed 1,215 executions, excluded from the campaign total along with
seed initialization. [Provenance and source hashes](../metrics/verification/range-fuzz-replay.json)
are retained. A separately rebuilt historical checkout repeated the
documented seed preflight with matching source and seed hashes and the
same counter counts; its different binary produced a one-feature
difference in the original seed group. No new source coverage, native
numerical result or timing is inferred from this frontend-only run.

All five [local configurations](../metrics/verification/matrix.json)
and coverage passed 154/154, including 33 campaign checks within the
campaign group. The separate fatal ASan/UBSan run (local leak detection
disabled), quality and all 295 release-evidence checks passed. Source
coverage remains 96.14% lines and 91.39% branches; the selected native
identity inventory remains 452. The verified cumulative fuzz count is
now 22,272,264; 54 comparable benchmark cases remain historical.
No production compiler, installation or viewer source changed.

Next: correct a reproducible defect-inventory discrepancy in the report
generator: BUG-019 has an existing regression file referenced by a
Markdown link, but the leading bare-token path parser fails to recognize
it. Count existing test references once per documented fix without
inflating the distinct native test inventory.

## December 27 — Correct defect-report reference counting

The targeted frontend campaign was published at
[e4d887e](https://github.com/rasulshair/Axiom/commit/e4d887e9846d42019026072d693f732875878fb1).
[BUG-020](BUGS.md#bug-020--linked-regression-reference-was-omitted-from-the-defect-inventory)
reproduced a report discrepancy on that exact tree: BUG-019's existing
regression file was linked in Markdown, so the bare-token scanner omitted
it. Actual [red](../metrics/verification/defect-count-red.log) and
[green](../metrics/verification/defect-count-green.log) records compare
the same 19-entry register before recording this new defect; the count
changes from 18 to 19. The new metadata parser counts incident IDs once,
recognizes plain and linked paths within tests, rejects duplicate IDs and
missing classification metadata, and excludes missing files and unfixed
entries. The new register now contains 20 documented fixes with existing
regression-test references. This is a documentation count, not evidence
of 20 unique test programs or of test execution.

The seven [focused checks](../tests/defect_evidence_checks.py) pass in
the existing inventory CI group and release report evidence checks.
All five [local configurations](../metrics/verification/matrix.json)
and coverage passed 154/154, fatal ASan/UBSan (local leak detection
disabled) and quality checks passed, and all 302 release-evidence checks
passed. Coverage is 96.14% lines and 91.39% branches; selected native
identities remain 452, archived fuzz executions 22,272,264 and comparable
benchmark cases 54. No compiler code, user-facing workflow or new
numerical/performance measurement changed.

Next: refresh the provisional technical report with pinned current
evidence, including the counted-range semantics, separate LLVM and
handwritten pass measurements, local numerical workflow, negative
results and measured remaining quality/release gaps. Preserve the
accepted baseline and avoid representing any extension as released.

## December 27 — Refresh the working technical report

The defect inventory correction was published at
[1e9fecb](https://github.com/rasulshair/Axiom/commit/1e9fecbe63050951186e54e45092e8fcd68efd45).
The [working paper](PAPER.md) now distinguishes the accepted baseline
source from the extended compiler, documents the counted-range semantic
oracle and separates handwritten same-value store elimination from
LLVM's SLP/unroll schedules. It preserves adverse timing pairs and
pins the December 27 measured report instead of silently substituting
later metrics. The original acceptance note now links its own historical
summary. No new benchmark timing, language rule or compiler default is
introduced.

In a clean source snapshot using the supported LLVM 18 toolchain, the
[quick start and relocated install](../metrics/verification/paper-quickstart.log),
five-example loopback viewer including edited variance, and the
[parallel/variance/native graph workflow](../metrics/verification/paper-workflow.log)
passed. The parallel example printed 20 and 204, and the variance
example printed 1000000000004 and 5. The paper's
[reference audit](../metrics/verification/paper-link-check.log) verified
60 repository file, anchor or immutable revision references and the
pinned measurements and shortfalls. The local run is not a fresh Ubuntu
installation or evidence of independent users.

All five [local configurations](../metrics/verification/matrix.json)
and the coverage build passed 154/154; fatal ASan/UBSan (local leak
detection disabled), quality and all 302 release-evidence checks passed.
The recorded coverage remains 96.14% source lines and 91.39% branches. The provisional report
retains the 452 selected source/unit identities, 22,272,264 archived
fuzz executions and 54 comparable benchmark cases. The longer-term
test and fuzz targets remain below their required counts; the other
two numerical targets are met at the recorded scope. No released
extension or package is claimed.

Next: reconcile and confirm the exact development-to-main PR head and
all its CI checks before considering a squash, then perform a clean
supported Ubuntu 24.04 installation/reproduction of the reviewed
revision using the documented minimal packages and edited numerical
examples. Keep the direct baseline and opt-in extension gates intact.


## December 28 — Supported installation and checkout-path verification

[PR #20](https://github.com/rasulshair/Axiom/pull/20) was squash-merged as
[`83ea9b1`](https://github.com/rasulshair/Axiom/commit/83ea9b122d6e27639941168ee4fd68a28f4ec79e).
All eight development [push](https://github.com/rasulshair/Axiom/actions/runs/52109307472)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/52109312074)
checks and four [exact main CI jobs](https://github.com/rasulshair/Axiom/actions/runs/52110594321)
passed. Main and development at `c1c8830` shared the tree
`e73cd79dda9333d1a12891d7ca3d79b6ab890768`. No open reported user issues
or independent adoption were observed.

The exact main archive passed the [minimal Ubuntu 24.04.5 quick start](../metrics/verification/ubuntu-20261228-quickstart.log),
including edited numerical examples, shape diagnostics, LLVM/assembly,
relocation and native graph comparisons using Clang/LLVM 18.1.3. The
[loopback record](../metrics/verification/ubuntu-20261228-loopback.json)
checks the five-example inventory, edited matvec/variance and source-located
remarks in a test-disabled build. Two independent source directories and
relocated prefixes on that userspace produced [identical installed file
paths, modes and SHA-256 digests](../metrics/verification/ubuntu-20261228-install-reproduction.log)
for the eight minimal package files. This compares one host/toolchain and
uses a clean Ubuntu Base userspace in a Linux namespace, not a new physical
machine or proof of reproducibility on other systems. The first namespace
attempt had no `/dev/fd` and stopped during the SIMD check; fresh rebuild
with the normal proc-backed descriptors passed. The exact archive [report
replay](../metrics/verification/ubuntu-20261228-main-report-replay.log)
also passed all 302 evidence checks and twice matched all nine saved
outputs; no timing or fuzz rerun is claimed.

The full verification uncovered [BUG-021](BUGS.md#bug-021--golden-test-paths-with-spaces-split-into-shell-arguments):
41 of 42 lit fixtures failed in a source path with spaces after correcting
a separate missing `/dev/shm` namespace setup. A shell-quoted path adapter
and [filesystem-layout test](../tests/lit_paths.py) preserve the existing
fixture bytes and expected outputs. A separate opt-in package usability
check found the installed parallel runtime lacked its editable source and
expected output; the [red](../metrics/verification/parallel-20261228-package-red.log)
and [green](../metrics/verification/parallel-20261228-package-green.log)
checks confirm the corrected conditional inventory, installed program
execution, and edited example (20/204 becomes 22/238). The minimal package
still excludes the parallel runtime and sample; the explicit installation
option includes both and all modes keep the original serial default.

The same path regression (3 fixtures) and the entire 42-fixture suite also
passed with the CI-pinned [lit 18.1.8](../metrics/verification/lit-20261228-pinned-green.log).

A separate clean candidate source directory passed the [test-disabled
installation and real local viewer](../metrics/verification/ubuntu-20261228-candidate-workflow.log).
The [recorded candidate source hashes](../metrics/verification/ubuntu-20261228-candidate-loopback.json)
replace the earlier smoke record because CMake is part of its fingerprint.
The [candidate default package](../metrics/verification/ubuntu-20261228-candidate-default-package.log)
matched the verified main installation in all eight file paths, modes
and SHA-256 digests, including the compiler and serial runtime.

All five [candidate local configurations](../metrics/verification/matrix.json)
passed 155/155 CTest groups, as did the separate [coverage build](../metrics/coverage-tests.log).
Clang/LLVM 18.1.3 and GCC 13.3.0 ran on Ubuntu 24.04.5;
fatal ASan/UBSan passed with local LeakSanitizer disabled.
[Formatting and static analysis](../metrics/analysis.json) passed with
no actionable diagnostics across 15 project translation units.
[Coverage](../metrics/coverage.txt) remains 96.14% source lines and
91.39% branches. No compiler/runtime source or numerical benchmark
timing changed. The selected identity count remains 452; the archived
fuzz count 22,272,264 and 54 comparable workloads are unchanged.
The 1,000-identity and 500-million-execution goals remain unmet.
The candidate does not change the accepted v1.0 reference or enable
any experiment by default.

Next: confirm the exact development head and PR checks, then extend
the independent numerical oracle for the opt-in parallel path to
cover binary64 signed zero, subnormals, overflow, NaN, separate
multiply/add rounding and refusal of unsupported operations.

## December 28 — Parallel binary64 oracle

The package/path changes were published on development as
[742fbdd](https://github.com/rasulshair/Axiom/commit/742fbdd17287adb120e0485dfd14196c9c931b0f)
with verified matching tree. All eight exact-head [push](https://github.com/rasulshair/Axiom/actions/runs/52285207525)
and [pull request](https://github.com/rasulshair/Axiom/actions/runs/52285287252)
jobs succeeded; [PR #21](https://github.com/rasulshair/Axiom/pull/21)
was squash-merged at [8ac01bf](https://github.com/rasulshair/Axiom/commit/8ac01bffdd535980373fad23ba5ed485b7fbb750).
The merged tree matches development exactly. The [merged main run](https://github.com/rasulshair/Axiom/actions/runs/52286835401)
was queued at merge readback; GCC release had passed at follow-up,
while the other three jobs were still in progress. No remaining
post-merge CI success is inferred.
The verified installed reference from [83ea9b1](https://github.com/rasulshair/Axiom/commit/83ea9b122d6e27639941168ee4fd68a28f4ec79e)
is the direct comparison for the independent [binary64 edge regression](../tests/parallel_float_edges.py).
A canonical 17-element independent loop checks signed zero, subnormal
rounding, overflow, NaN and nonfused multiply/add cancellation. A second
source uses square root, outside the permitted independent arithmetic
subset and therefore retained serial. An independent Python binary64
oracle generates exact boolean answers rather than using a compiler
route as its own oracle.

The [raw archive](../metrics/verification/parallel-float-edges.json.gz)
contains 44 native observations (including four exact-main direct
reference observations) and their LLVM IR: the first source has 43
boolean assertions, the second 37. All outputs matched; the positive
source has 16 recorded callback code shapes with matching team dispatch
calls; the negative source has none. The [validator](../scripts/parallel_float_evidence.py)
checks the archived reference fingerprint, source/expected result,
complete route and optimization-level inventory and emitted IR. These
are two distinct source identities, not 44 distinct tests or evidence of
actual worker utilization. No automatic parallel feature, compiler
source, runtime code, language semantics or performance policy changed.
A [clean test-disabled viewer smoke](../metrics/verification/parallel-float-20261228-clean-workflow.log)
also passed with the updated CMake-hashed snapshot. No independent
user feedback was observed.

All five [local configurations](../metrics/verification/matrix.json)
and the [coverage build](../metrics/coverage-tests.log) passed 156/156
CTest groups, including the candidate and refusal regression.
Fatal ASan/UBSan passed with local LeakSanitizer disabled; formatting
and [static analysis](../metrics/analysis.json) passed across 15 project
translation units with no actionable diagnostics. All 311 release-evidence
checks passed; two clean report generations matched all nine tracked
digests. Coverage is still 96.14% source lines and 91.39% branches. The independent case
inventory now contains 454 selected identities. Historical 22,272,264
documented fuzz executions and 54 comparable benchmark cases are
unchanged; 1,000 distinct tests and 500 million fuzz executions remain
unmet. The accepted direct source baseline and opt-in extension
acceptance gates remain unchanged.

Next: confirm the exact published head and all PR checks before
considering a merge. Then verify the composed explicit SLP/unroll
schedules and parallel worker callbacks against the independent
binary64 oracles; do not select an automatic schedule or count
repeated compiler configurations as new source identities.

## December 28 · explicit schedules and outline boundaries

The package/path change [PR #21](https://github.com/rasulshair/Axiom/pull/21)
merged at [8ac01bf](https://github.com/rasulshair/Axiom/commit/8ac01bffdd535980373fad23ba5ed485b7fbb750);
all four [main jobs](https://github.com/rasulshair/Axiom/actions/runs/52286835401)
passed. The binary64 edge change [PR #22](https://github.com/rasulshair/Axiom/pull/22)
passed all four [push](https://github.com/rasulshair/Axiom/actions/runs/52287946850)
and four [pull request jobs](https://github.com/rasulshair/Axiom/actions/runs/52288000609).
Its [squash](https://github.com/rasulshair/Axiom/commit/09fc2cc3cf411f2ee9deeb4cd804f787d34855f4)
was fetched back with the identical development tree. The exact
[post-merge main run](https://github.com/rasulshair/Axiom/actions/runs/52289986151)
passed all four jobs on that merged revision.

The [binary64 regression](../tests/parallel_float_edges.py) now checks
explicit SLP, no unroll, late unroll and combined SLP/late unroll with
the original callback and square-root refusal sources. Independent
arithmetic and refusal cases of lengths 7/8/9 and 31/32/33 compare
direct, serial graph, requested 32 workers and explicitly composed
schedules at O3. The sizes straddle the recorded eight-double vector
width and the 32-worker limit, without assuming actual vector width or
worker participation. The [raw archive](../metrics/verification/parallel-float-edges.json.gz)
contains 112 native output/IR observations, including 16 exact installed
main direct references. All outputs matched the independent oracle;
32 actual callback/dispatch shapes matched eligibility. The evidence
validator rejects mislabeled flags in addition to missing or repeated
observations and changed outputs/IR. No compiler or runtime code, language
contract or automatic schedule changed. This is numerical correctness
evidence rather than a timing or general race-freedom claim.

All five [local configurations](../metrics/verification/matrix.json) and
the separate [coverage build](../metrics/coverage-tests.log) passed
156/156 CTest groups; fatal ASan/UBSan passed with local LeakSanitizer
disabled. Formatting/static analysis passed across 15 translation
units without actionable project diagnostics. All 312 release-evidence
checks passed and both clean report generations matched nine tracked
digests. Coverage remains 96.14% source lines and 91.39% branches;
the [selected identity inventory](../metrics/test-inventory.json) is
466 distinct cases, up by the twelve independent length/refusal shapes.
Documented historical fuzz executions (22,272,264) and comparable
benchmark cases (54) did not change. The 1,000-test and 500-million-fuzz
targets remain unmet. No new independent user feedback or performance
measurements were observed.

Next: verify exact hosted push and PR checks for the composed-schedule
regression. Then extend the repeatable native race/fallback verification
to the composed arithmetic callbacks; preserve the default direct path and
keep scheduling and parallel options explicitly opt-in.

## December 29 — Composed schedule race and partial setup fallback

[PR #23](https://github.com/rasulshair/Axiom/pull/23) merged at
[67e2d30](https://github.com/rasulshair/Axiom/commit/67e2d30f2c0d1795951e1a691499b2c75bbee79d);
all four [merged main jobs](https://github.com/rasulshair/Axiom/actions/runs/52297378488)
passed. The fetched development head `da2db00` and main had the same tree
`419f5a42fb700245bbe7fb995eb9015818a2bbb0`. The previously accepted
v1.0 baseline remains [d0daefd](https://github.com/rasulshair/Axiom/commit/d0daefdde1502682b19a494c4e697a227745a6b8).

The [standalone live verifier](../scripts/verify_parallel_schedule.py)
compares the actual direct O3 compiler against an independent binary64
oracle and the explicitly composed SLP/late-unroll path at lengths 31
and 33 with requested 32 workers. Each emitted function definition is
marked for ThreadSanitizer; the outlined function must contain actual
TSan memory-read/write instrumentation. A test-only linker wrapper
records thread creation and joining and can fail the second creation
without modifying the runtime. Both normal runs observed 31 successful
thread creations and joins. Each forced-failure run observed two creation
attempts, one successful creation and one join. The two direct and four
instrumented observations returned exact independently expected stdout;
the lifecycle line was the only stderr in the instrumented runs.
No TSan diagnostic appeared. The
[raw archive](../metrics/verification/parallel-schedule-race.json.gz)
contains source and executable fingerprints, complete emitted and
instrumented LLVM, exact outputs and worker-lifecycle records. Ten
[archive checks](../tests/parallel_schedule_evidence_checks.py) reject
changed source, missing/mislabeled runs, incorrect direct/native output,
missing instrumentation and incorrect lifecycle evidence. The Clang
release CI job validates the archive; live TSan is an explicit separate
supported-host check.

This is correctness and race/fallback verification for the exercised
programs, not proof of general race freedom, thread utilization or a
performance measurement. The two cases already belong to the binary64
inventory. No compiler/runtime source, default behavior, automatic
schedule or language contract changed. The direct baseline and the
opt-in restrictions remain intact.

A clean archived checkout of the prior merged tree on Ubuntu 24.04.5
with Clang/LLVM 18.1.3 passed the test-disabled first-run command
`bash tests/quickstart.sh`, including editable examples, diagnostics,
typed graph/LLVM/assembly inspection and relocated installation.
[Raw workflow log](../metrics/verification/ubuntu-20261229-quickstart.log).
This is a tested workflow, not evidence of independent adoption.

All five [local configurations](../metrics/verification/matrix.json) and
the separate [coverage build](../metrics/coverage-tests.log) passed
156/156 CTest groups. Fatal ASan/UBSan passed with local LeakSanitizer
disabled; formatting and static analysis across 15 translation units
had no actionable project diagnostics. All 322 release-evidence checks
passed; reports can be replayed from tracked inputs with
`bash tests/reproduce.sh HEAD`. Coverage is 96.14% source lines
(3,511/3,652) and 91.39% branches. The 466 selected test identities,
22,272,264 historical documented fuzz executions and 54 comparable
benchmark cases are unchanged. The test and fuzz targets remain unmet.
No new independent feedback or timing measurements were collected.

Next: verify hosted checks for this race/fallback change, then extend
the binary64 regression to compose the two scalar passes with SLP and
late unroll, checking independent output, direct O3 and proof refusal;
keep all four choices opt-in.

## December 29 — All four explicit passes with an installed reference

[PR #24](https://github.com/rasulshair/Axiom/pull/24) passed all four
[push jobs](https://github.com/rasulshair/Axiom/actions/runs/52503759037)
and all four [PR jobs](https://github.com/rasulshair/Axiom/actions/runs/52503843895)
at development `957965b`. It was squash-merged as
[655e333](https://github.com/rasulshair/Axiom/commit/655e333485ee2bca008ebd67540019db187af0e9);
the fetched main tree exactly matches that development revision.
All four [merged main jobs](https://github.com/rasulshair/Axiom/actions/runs/52505694078) passed.

The [combined-pass regression](../tests/parallel_float_composed.py) uses
the same 14 binary64 inputs without changing the original generator.
Both a clean default installation from the prior main `67e2d30` and the
explicit runtime-enabled installation from `957965b` have the same
compiler executable digest. The candidate runtime library is separately
fingerprinted; the default install excludes it. An initial attempt with
the default build correctly refused native parallel linking with the
documented `AX_PARALLEL_RUNTIME=ON` diagnostic; enabling that setting
allowed the combined path to run. The [install log](../metrics/verification/ubuntu-20261229-composed-install.log)
and [provenance](../metrics/verification/ubuntu-20261229-composed-provenance.json)
identify the exact installed pair.
The [provenance recorder](../scripts/record_composed_install.py) reproduced
that exact archived JSON from the actual installed files and hash log; a
mislabeled runtime hash line was rejected.

All 56 archived native observations (14 each of separate main direct O3,
candidate direct O3, serial graph with all four options, and requested-32
parallel graph with all four options) matched the independent oracle.
All seven eligible parallel cases contained an outline and actual
dispatch call; all other configurations, including the seven refused
call cases, lacked an outline and dispatch. The new regular CTest group
runs the 42 current-compiler comparisons. Ten focused archive checks
reject altered flags, outputs, source and reference provenance, missing
release proof, repeated rows and incorrect callback/refusal shapes.
[Raw native evidence](../metrics/verification/parallel-composed.json.gz).
No new unique source inputs, performance or fuzz measurements, production
compiler/runtime changes, automatic optimization schedule or language
contract changes. The new regular test and archive are explicitly opt-in
for native parallel output; normal installation remains minimal.

A fresh test-disabled candidate checkout (with the new CTest registration
in its CMake inputs) passed the editable quickstart, relocation and real
loopback viewer smoke test. The [new recorded viewer evidence](../metrics/verification/playground-slp-clean-20261229.json)
contains the current source fingerprints; the previous viewer record is
retained unchanged. [Raw quickstart and viewer log](../metrics/verification/ubuntu-20261229-composed-clean-workflow.log).
The default build still omits the experimental runtime. These are
verified workflows, not evidence of independent adoption.

The [all-pass native race verifier](../scripts/verify_parallel_composed_race.py)
also instrumented every eligible shape (seven), using the separate
installed main direct O3 reference. All 14 instrumented configurations
(normal and injected second-create failure for each shape) matched the
independent oracle, with actual callback read/write instrumentation.
Each normal run recorded 31 created/joined threads. Each injected
failure recorded two attempts, one creation and one join before fallback.
No TSan diagnostic appeared. Nine [focused race archive checks](../tests/parallel_composed_race_checks.py)
passed; [raw output and IR](../metrics/verification/parallel-composed-race.json.gz).
These are additional mode observations of the same existing programs,
not new unique identities, evidence of active processing by each thread,
or a general race-freedom guarantee.

All five [local configurations](../metrics/verification/matrix.json) and
the separate [coverage build](../metrics/coverage-tests.log) passed
157/157 CTest groups. Fatal ASan/UBSan passed with local LeakSanitizer
disabled. Formatting and static analysis passed across 15 translation
units with no actionable project diagnostics. All 341 release-evidence
checks passed; reports replay from tracked inputs with
`bash tests/reproduce.sh HEAD`. Coverage is 96.14% source
lines (3,511/3,652) and 91.39% branches. The combined-pass observations
are linked to 14 existing test identities: the conservative total remains
466; no new fuzz executions or comparable case measurements were
collected (22,272,264 historical fuzz executions and 54 comparable
benchmark cases). The distinct-case and cumulative-fuzz targets remain
unmet; no independent user feedback was observed.

Next: verify hosted checks for the combined-pass regression, then
extend the generated numerical and precise checked-trap regression
to the complete explicit composition, preserving alias proof refusal,
separately installed direct O3 baseline and default semantics.

## December 30 — Generated complete-pass legality and checked traps

[PR #25](https://github.com/rasulshair/Axiom/pull/25) was squash-merged
as [844a548](https://github.com/rasulshair/Axiom/commit/844a548d75e3293954b8c7928db23f676654dd58).
Both the exact development push and PR checks passed, and all four
[merged-main CI jobs](https://github.com/rasulshair/Axiom/actions/runs/52728162411)
passed. The main tree matched development at `4933d30`. The accepted v1.0
baseline remains unchanged; no release artifact or tag was published.

Retain the typed graph and its experimental optimizations behind explicit options.
The [generated-composition verifier](../tests/parallel_generated_composed.py)
runs the existing 56 independently predicted source cases through direct O3,
serial graph and parallel graph, with the complete explicit four-pass
composition (constant propagation, dead-store elimination, LLVM SLP and
late unroll) on the graph routes. A separately installed minimal main
direct reference adds a fourth route; its compiler and serial runtime
bytes matched the separately installed opt-in runtime candidate (identical
compiler source trees). All 224 installed observations matched exact
stdout, stderr, exit status and emitted-IR callback legality. Twenty
eligible parallel observations contained an outline and dispatch in emitted LLVM; 24 trapping
observations retained the prior stdout prefix, source coordinate and exact
checked exit status. Equal/forwarded aliases, shifted dependencies,
dynamic bounds, reductions and checked traps stayed serial.
[Raw native output and IR](../metrics/verification/parallel-generated-composed.json.gz) ·
[Install provenance](../metrics/verification/ubuntu-20261230-generated-composed-provenance.json) ·
[Install log](../metrics/verification/ubuntu-20261230-generated-composed-install.log).
Fifteen archive checks reject incomplete/mislabeled observations, stale
provenance and altered numerical/legality evidence. The existing 56
identities are reused, not counted again.

A fresh test-disabled Ubuntu 24.04.5 checkout ran the editable quickstart,
relocated install and the real loopback viewer with five examples, editing
matrix-vector and variance sources and inspecting LLVM and source-located
remarks. [Current viewer record](../metrics/verification/playground-slp-clean-20261230.json) ·
[Quickstart and viewer log](../metrics/verification/ubuntu-20261230-generated-composed-clean-workflow.log).
No user-facing or production compiler/runtime behavior was changed. No
independent usage feedback was observed. The test-disabled direct install
still omits the opt-in parallel library.

The [generated native TSan verifier](../scripts/verify_parallel_generated_race.py)
also instrumented all 20 eligible map and overwrite shapes. All 40
instrumented normal and injected-second-create-failure observations
matched the independent oracle, as did the separate direct O3 reference
runs. Every normal run observed 31 successful thread creations and joins;
each failure run observed two attempts, one creation and one join before
synchronous fallback. No TSan diagnostic appeared. Eleven additional
[archive checks](../tests/parallel_generated_race_checks.py) passed.
[Raw instrumented IR, output and lifecycle markers](../metrics/verification/parallel-generated-race.json.gz).
This verifies the tested shapes and observed setup paths, not general
race freedom, worker occupancy or any speedup.

The [relocated optional-runtime install](../metrics/verification/ubuntu-20261230-opt-in-install.log)
also passed direct, serial graph and four-worker output for the installed
parallel example and its edited input, plus the standard installed example
checks. The clean check was performed in an Ubuntu userspace on the shared
Linux kernel; it is not an independent-machine or adoption claim.

All five [local configurations](../metrics/verification/matrix.json) passed
158/158 CTest entries with zero failures, skips or disabled tests; the
separate [coverage run](../metrics/coverage-tests.log) also passed 158/158.
Fatal ASan/UBSan passed (local LeakSanitizer disabled). The Clang and GCC
toolchains were the Ubuntu 24.04 distributions (Clang/LLVM 18.1.3,
GCC 13.3; distribution lit 18.1.3dev). Formatting and static analysis
passed across 15 translation units without actionable project diagnostics.
All 367 release-evidence checks passed after the complete matrix and
refreshed identity inventory were available.
[Coverage](../metrics/coverage.txt) remains 96.14% of source lines
(3,511/3,652) and 91.39% of branches (2,705/2,960).
[Results](../metrics/RESULTS.md) retain 466 distinct selected identities,
22,272,264 historical fuzz executions and 54 comparable benchmark
cases; no new performance measurements or fuzz campaigns were collected.
The distinct-test and cumulative-fuzz goals remain unmet. Do not enable
automatic experimental schedules or publish a release artifact on this evidence.

Next: verify hosted CI for the exact new development head before merging.
Extend the generated all-pass verification to multiple distinct compiled
callbacks sharing one process-owned team, with dependent successive
dispatches, a serial-refusal control and checked cleanup on partial
setup failure, against the separate direct reference and independent
oracle.

## December 30 dependent multi-dispatch verification

The generated all-pass composition landed in
[PR #26](https://github.com/rasulshair/Axiom/pull/26) at
[da31d89](https://github.com/rasulshair/Axiom/commit/da31d8961a6c3ae587dafa87afe4c9c9061e9714).
All four exact [push](https://github.com/rasulshair/Axiom/actions/runs/52732824363)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/52732841632)
jobs passed. The merged tree was verified identical to development
at [d2b6998](https://github.com/rasulshair/Axiom/commit/d2b69986d49caf87898aa39b1af084d19eb25759).

The [new test](../tests/parallel_multi_dispatch.py) checks nine distinct
dependent multi-dispatch source inputs, including same-array shifted
serial refusal and exact post-dispatch checked traps. The independently
installed direct and opt-in candidates produced 36 matching native
observations, 27 static dispatch sites in the parallel observations, and
eight precise trapping observations. LLVM block order is not a dynamic
trace; static target multiplicity is distinct from actual execution order.
[Raw outputs and IR](../metrics/verification/parallel-multi-dispatch.json.gz) ·
[Install log](../metrics/verification/ubuntu-20261230-multi-dispatch-install.log) ·
[Provenance](../metrics/verification/ubuntu-20261230-multi-dispatch-provenance.json).

Seven nontrapping inputs also passed 14 actual TSan normal and injected
partial-creation-failure runs. The [test-only wrapper](../tests/parallel_multi_dispatch_wrapper.c)
observed three successful calls in first/second/first callback order,
the same team pointer, extent and size for each call, and three null-team
dispatches on the fallback route. Normal teams created and joined 31
threads; injected failure created and joined one thread. Each distinct
callback body was read/write instrumented, the independent exact outputs
matched, and no TSan warning appeared. The 11 native and 16 race archive
checks reject incorrect proof and lifecycle claims.
[Raw instrumented evidence](../metrics/verification/parallel-multi-dispatch-race.json.gz).
These observations cover these inputs, not general race freedom, active
worker occupancy, or execution speed. No production code or language
contract changed; all experimental options remain opt-in.

The [clean test-disabled workflow](../metrics/verification/ubuntu-20261230-multi-dispatch-clean-workflow.log)
passed editable first-run/relocation examples and the real loopback viewer.
[Viewer record](../metrics/verification/playground-slp-clean-20261230-multi.json).
No independent usage feedback was available.

All five [local matrix modes](../metrics/verification/matrix.json)
and the [coverage build](../metrics/coverage-tests.log) passed
159/159 CTest groups each, no failures or skips. Local fatal ASan/UBSan
passed with LeakSanitizer disabled; source line coverage is 96.14%
(3,511/3,652) and branch coverage 91.39% (2,705/2,960).
Formatting and static analysis passed with no actionable diagnostics
across 15 translation units; the test-only C wrapper passed Clang
strict warnings. All 394 release-evidence checks passed.
[Results](../metrics/RESULTS.md) count 475 distinct selected identities
(+9), 406 recorded release subchecks with repeated modes, 22,272,264
historical fuzz executions and 54 comparable benchmark workloads.
No new timing or fuzz campaign is counted for this test-only change.
The distinct-test and cumulative-fuzz goals remain unmet. The v1.0
accepted source revision and ordinary compiler path are unchanged.

Next: confirm exact development CI before merging. Address the existing
compiled parallel benchmark limitation by measuring matched explicit-pass
kernels with observed successful team setup and teardown, rejecting
unexpected serial fallback. Keep startup, first dispatch, reused
dispatches and teardown separate; no automatic worker selection.

## Observed compiled team timing

The dependent multi-dispatch update was published at
[216c90c](https://github.com/rasulshair/Axiom/commit/216c90cd12ef0b34ac334af52e273151240a214a)
with the exact verified tree, and [PR #27](https://github.com/rasulshair/Axiom/pull/27)
was opened. The preceding merged main revision [da31d89](https://github.com/rasulshair/Axiom/commit/da31d8961a6c3ae587dafa87afe4c9c9061e9714)
passed all four [main jobs](https://github.com/rasulshair/Axiom/actions/runs/52734968450).

The [observed-team benchmark](../bench/measure_compiled_team.py) uses
the existing compiled numerical workload and all four explicit
scalar/scheduling options. A test-only observer links the actual compiled
objects to the installed runtime and rejects unexpected serial fallback.
The 32 measured process observations include eight serial and 24
successful multi-worker runs; actual team size, one creation and
same-team teardown matched the requested counts on every parallel
process. All 32 first and 160 reused calls checked every output, and
the final complete numerical results matched the independent periodic
oracle. [Actual raw data](../metrics/verification/compiled-team-raw.zip) ·
[Structured records](../metrics/verification/compiled-team.jsonl) ·
[Run log](../metrics/verification/ubuntu-20261230-compiled-team.log).
Seventeen focused archive checks passed, including altered worker counts,
phases, raw IR/output, binary fingerprints and protocol labels.

On the recorded shared host with eight pinned logical CPUs, the
million-element serial repeated-call median was 1,227.352 µs; two, four
and eight observed workers were 777.824, 781.584 and 867.820 µs
respectively (0.634×, 0.637× and 0.707× serial). The 1,024-element
workload regressed substantially under every multi-worker setting. The
[table](../metrics/RESULTS.md#compiled-worker-counts-and-observed-setupteardown)
includes first-call, creation, repeated-call and teardown phase
distributions with outliers. The instrumentation observes actual team
size, not active occupancy. Different flags and shared-host variance
preclude a comparison to the earlier historical cohort or an automatic
worker threshold. No new comparable workload identities, new fuzz
campaign, production behavior or language changes are claimed.

All five [local matrix modes](../metrics/verification/matrix.json) and the
[coverage build](../metrics/coverage-tests.log) passed 159/159 CTest groups
per mode, no failures/skips. Fatal ASan/UBSan passed with leak detection
locally disabled. Coverage remained 96.14% lines (3,511/3,652) and 91.39%
branches (2,705/2,960). Formatting and static analysis passed over 15
translation units with no actionable diagnostics; all 411 release-evidence
checks passed. The archived compiled cohort is tied to its actual pinned
installed binary, not a new measurement of a future compiler revision.
The [report](../metrics/RESULTS.md) retains 475 distinct selected identities,
22,272,264 cumulative documented fuzz executions and 54 comparable
benchmark workloads. The distinct-test and fuzz targets are still open.

The exact dependent-dispatch PR checks passed four jobs; its separate
[push CI](https://github.com/rasulshair/Axiom/actions/runs/52737252640)
was still pending at verification time. Do not infer merge readiness from
an earlier head. Next: unify the direct compiler worker-count option with
the launcher's documented equals spelling while preserving the spaced form,
explicit opt-in restrictions, and historical measurement evidence. The
installed serial/parallel example was tested locally, not independently
adopted; no external usage feedback is available.

## December 30 — Consistent installed worker-count spelling

The observed-team cohort was published at
[48b19e2](https://github.com/rasulshair/Axiom/commit/48b19e23105ad3b31cc9264bafbb9ce3507c8e5a)
with its verified tree, and [PR #27](https://github.com/rasulshair/Axiom/pull/27)
tracks both dependent-dispatch and timing changes. The previous exact PR
checks passed; the separate push checks had not finished, so the older
head was not merged. The new exact [push](https://github.com/rasulshair/Axiom/actions/runs/52740695919)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/52740703123)
checks were started; merge readiness is evaluated only for the current head.

An installed-compiler workflow exposed a small consistency problem:
`axc ... --parallel-workers=4` returned usage status 1, while the launcher
accepted that spelling and the direct spaced form worked. The [actual probe](../metrics/verification/ubuntu-20261230-worker-option-forms.log)
and [failing regression](../metrics/verification/ubuntu-20261230-worker-flags-red.log)
record the previous behavior. The direct parser now accepts both spellings
through the same integer parser and preserves duplicate, range and native
opt-in validation. No new language rule or automatic scheduling.

The [parallel codegen regression](../tests/parallel_codegen.py) checks
identical LLVM output and exact native results with one, four and 32
workers, malformed counts, duplicate mixed spellings and missing graph
route. The [relocated installation check](../tests/install.py) checks both
four-worker spellings and original/edited expected answers. A clean Ubuntu
24.04 test-disabled default quickstart, edited examples, native/IR/assembly
inspection, relocated package and real local viewer passed. A separate
opt-in package passed the original `20`, `204` and edited `22`, `238`
examples using both spellings. [Raw clean workflow](../metrics/verification/ubuntu-20261230-worker-flags-clean-workflow.log.gz) ·
[new clean source record](../metrics/verification/playground-slp-clean-20261230-worker-flags.json).
See the [runnable installation command](DEVELOPMENT.md#opt-in-compiled-parallel-verification).
This is a tested workflow, not feedback or evidence of independent adoption.
Old clean records and the observed-team benchmark remain historical and
were not rewritten; use the pinned recorder checkout for reproducing the
historical timing protocol.

The dependent-dispatch and timing head 48b19e2 passed all four exact push
and all four PR jobs. [PR #27](https://github.com/rasulshair/Axiom/pull/27)
was squash-merged at
[dd96093](https://github.com/rasulshair/Axiom/commit/dd96093d0e4b782859ce0363602e77102bf3ae53),
with the merged tree read back and matched to development. The new exact
[main CI](https://github.com/rasulshair/Axiom/actions/runs/52742831944)
was pending at this update. All five local matrix modes and the coverage
build for the worker spelling fix passed 159/159 groups per mode. Fatal
ASan/UBSan passed (local LeakSanitizer disabled). Formatting/static
analysis passed, zero actionable diagnostics over 15 translation units.
The source line coverage was 96.14% (3,515/3,656) and branch coverage
91.47% (2,713/2,966). All 411 release-evidence checks passed. The current
report retains 475 selected distinct identities, 4,095 compiler source
lines, 22,272,264 documented fuzz executions and 54 comparable benchmark
workloads. No new workload or fuzz execution is counted from this syntax
improvement.

Next: integrate the explicit **serial** array-store proof composition
with constant propagation, liveness DSE, LLVM SLP and late unroll. Check
all existing proof/counterexamples against the accepted v1.0 compiler
and exact numerical/trap oracle; preserve index checks and keep the
existing array-RSE/parallel incompatibility. Do not claim new test
identities from repeated routes.

## December 30 — Complete serial array-store proof composition

The [composed regression](../tests/ir_array_rse_composed.py) compares
all 41 handwritten and six generated initialization-proof inputs at O3:
the accepted v1.0 direct route, the candidate direct route, the graph
with constant propagation/liveness DSE/SLP/late unroll, and that same
configuration with array RSE. The [native archive](../metrics/verification/array-rse-composed.json.gz)
contains 188 native observations (20 exact traps), 94 LLVM dumps and
47 before/after typed graph pairs. Independent store-removal expectations
and retained index-check counts matched, and no team dispatch appeared
in the serial LLVM output. The [raw native log](../metrics/verification/ubuntu-20261230-rse-composed-native.log),
[install provenance](../metrics/verification/ubuntu-20261230-rse-composed-provenance.json)
and [accepted build log](../metrics/verification/ubuntu-20261230-rse-v1-reference-build.log.gz)
tie the archived runs to independently installed binaries: accepted
v1.0 d0daefd and candidate d2b6998 (same production source as 48b19e2).
The later worker-option parser fix is tested by the current matrix, not
claimed to be the compiler in this historical archive. The
[archive tests](../tests/array_rse_composed_checks.py) reject mismatched
flags, sources, graph proofs, LLVM, native results, provenance and
missing actual current-run markers. RSE and parallel remain incompatible;
no language semantics, workload identities, timings or fuzz counts changed.

The clean Ubuntu test-disabled quickstart, edited source, diagnostics,
inspection, relocated installation and local viewer passed again
([record](../metrics/verification/playground-slp-clean-20261230-rse-composed.json),
[workflow log](../metrics/verification/ubuntu-20261230-rse-composed-clean-workflow.log.gz)).
This is local workflow verification, not evidence of independent
users or external feedback.

The worker spelling fix fbaf8c9 passed all four exact push and all
four PR jobs. [PR #28](https://github.com/rasulshair/Axiom/pull/28)
was squash-merged at
[fbbde62](https://github.com/rasulshair/Axiom/commit/fbbde62aefdb99be972ea6a7ff54627161b33e07).
The merged tree matched development exactly. The preceding main
[dd96093 run](https://github.com/rasulshair/Axiom/actions/runs/52742831944)
passed all four jobs; the new exact
[main run](https://github.com/rasulshair/Axiom/actions/runs/52745476920)
was in progress.

All five [local matrix modes](../metrics/verification/matrix.json)
and the [coverage build](../metrics/coverage-tests.log) passed 161/161
groups per mode, including fatal ASan/UBSan (local LeakSanitizer off).
Formatting/static analysis passed over 15 translation units with no
actionable diagnostics. All 425 release-evidence checks passed after
the full matrix completed. The [report](../metrics/RESULTS.md#complete-serial-graph-and-llvm-schedule-composition)
retains 96.14% line and 91.47% branch coverage, 475 distinct selected
test identities, 4,095 compiler source lines, 22,272,264 documented
cumulative fuzz executions and 54 comparable benchmark workloads.
The test identity and fuzz targets remain open. The report replays
historical measurements rather than remeasuring them. The reference
v1.0 and opt-in restrictions remain unchanged.

Next: exercise the complete serial composition at its minimum
supported optimized level, O2, against the accepted baseline and the
same exact numerical/trap oracle before widening experimental support.
Compare RSE off/on while preserving checks and keep RSE/parallel
mutual exclusion; count distinct inputs only once.

## December 31 — Serial proof composition at the O2 boundary

The previously verified serial proof-composition tree was restored from
its private checkpoint and fully revalidated in a clean Ubuntu 24.04.5
userspace with Clang/LLVM 18.1.3 and GCC 13.3. The recovered tree was
published at [91e0187](https://github.com/rasulshair/Axiom/commit/91e0187962a6955b8af3efb1f541497673db6864).
All four jobs in the exact [push run](https://github.com/rasulshair/Axiom/actions/runs/52948249969)
and all four in the exact [PR run](https://github.com/rasulshair/Axiom/actions/runs/52948276090)
passed. [PR #29](https://github.com/rasulshair/Axiom/pull/29) was squash
merged at [f91cfdd](https://github.com/rasulshair/Axiom/commit/f91cfdd880af2caa2cfdb97f0d09af7e718b7f74),
and its tree exactly matches the verified development tree.
The [post-merge main run](https://github.com/rasulshair/Axiom/actions/runs/52950047760)
was in progress at this checkpoint.

The new [serial O2 regression](../tests/ir_array_rse_composed_o2.py) checks
all 47 existing RSE proof/counterexample inputs at the minimum supported
SLP level with the accepted v1.0 direct compiler, current direct compiler
and the complete serial graph with RSE off/on.
[Actual installed observations](../metrics/verification/array-rse-composed-o2.json.gz)
record 188 complete native results, including 20 exact traps, 94 LLVM
dumps and 47 graph pairs. The proof must preserve each bounds check's
function, block, dimension and source position, not only the total
number of checks. Both forbidden flag combinations preserve a prior
destination and report the specified diagnostic. The O3 archive is
unchanged; no new unique programs or performance claims are counted.
The [13 archive checks](../tests/array_rse_composed_o2_checks.py) test
missing observations, mismatched results and altered check locations
even when hashes are recomputed. The compiler/runtime source and
default path remain unchanged.

A minimal Ubuntu environment initially lacked the unversioned C linker
driver `cc` and failed 34 CTest groups; the
[original failed run](../metrics/verification/ubuntu-20261231-minimal-missing-cc.log.gz)
is retained. Installing the distribution's build-essential dependencies
resolved the setup obstacle; the full Ubuntu dependency command now
explicitly includes build-essential. The new
[clean test-disabled quick-start](../metrics/verification/ubuntu-20261231-o2-clean-quickstart.log.gz)
successfully ran editable examples, a useful type error, IR/assembly,
the relocated installation and five local-viewer examples. A separate
[opt-in runtime installation](../metrics/verification/ubuntu-20261231-parallel-install.log.gz)
also passed. These are tested workflows, not independent user adoption;
no open user issues or independent feedback were observed.

All five [integrated matrix modes](../metrics/verification/matrix.json)
and the [coverage build](../metrics/coverage-tests.log) passed 163/163
CTest groups, including fatal ASan/UBSan (local LeakSanitizer disabled).
Formatting and static analysis passed over 15 translation units with
zero actionable project diagnostics. All 438 release-evidence checks
passed after the full matrix and derived reports were regenerated.
[Current results](../metrics/RESULTS.md#serial-composition-at-the-o2-slp-boundary)
retain 96.14% source line and 91.47% branch coverage, 475 selected
distinct source/test identities, 4,095 compiler source lines,
22,272,264 documented cumulative fuzz executions and 54 comparable
benchmark workloads. The 1,000 distinct identity and 500-million fuzz
targets remain open. Neither replay nor these flag variations adds
fuzz executions or performance cases.

Next: integrate full opt-in parallel composition at O2 (RSE remains
incompatible), compare exact output/traps and callback refusal against
the accepted direct compiler, and verify actual generated callback
TSan instrumentation and partial worker-setup fallback before
considering any broader experimental support.

## December 31 — Complete opt-in parallel composition at O2

The recovery's [post-merge main CI](https://github.com/rasulshair/Axiom/actions/runs/52950047760)
finished with all four jobs successful. Serial O2 was published at
[cc7dca4](https://github.com/rasulshair/Axiom/commit/cc7dca4ed4ff5b75213b5e47c0985639fbb5ff8d).
All four jobs in the exact [push CI](https://github.com/rasulshair/Axiom/actions/runs/52950714931)
and all four in the exact [PR CI](https://github.com/rasulshair/Axiom/actions/runs/52950745388)
passed; [PR #30](https://github.com/rasulshair/Axiom/pull/30) was squash
merged at [c0b3498](https://github.com/rasulshair/Axiom/commit/c0b3498c677f7cb0a7887f96da12c685cbef43ad).
The merged tree equals the verified development tree.
[Main CI](https://github.com/rasulshair/Axiom/actions/runs/52952738340)
was queued at readback.

The [parallel O2 regression](../tests/parallel_o2_composed.py) extends
composition verification to the minimum supported optimized level.
The [installed native archive](../metrics/verification/parallel-o2-composed.json.gz)
compares the accepted v1.0 direct compiler with current direct,
complete serial and complete 32-worker modes on 79 existing source
identities, 316 observations, 32 precise traps and 36 parallel-route
dispatch shapes. It checks the exact output, diagnostics and actual LLVM
callback presence or refusal, not just the number of loops.
The [generated callback TSan verifier](../scripts/verify_parallel_o2_race.py)
observed 34 eligible nontrapping shapes across 68 actual instrumented
normal and partial-startup-fallback runs, with exact numerical output
and worker lifecycle markers. The successive-dispatch cases preserve
callback identity/order and team reuse. No reported TSan diagnostics;
these bounded tests establish neither general race freedom nor speedup.
[Raw race archive](../metrics/verification/parallel-o2-race.json.gz).
No language, compiler/runtime source, default route or legality change.

The clean test-disabled [quickstart](../metrics/verification/ubuntu-20261231-parallel-o2-clean-quickstart.log.gz)
passed editable examples, a useful type error, LLVM/assembly and a
relocated installation; [five local-viewer examples](../metrics/verification/playground-slp-clean-20261231-parallel-o2.json)
also passed. The [launcher upgrade log](../metrics/verification/ubuntu-20261231-parallel-o2-launcher-upgrade.log)
records a normal test-disabled build transitioning to the opt-in runtime
on this command and producing 20 then 204:

```sh
./axiom run examples/parallel.ax -O2 --via-ir --parallel-workers=4 --ir-cprop --ir-dse --ir-slp --ir-unroll=late
```

The ordinary fit example and relocated opt-in executable succeeded.
No independent user feedback or adoption is claimed.

All five [local matrix modes](../metrics/verification/matrix.json) and
[coverage tests](../metrics/coverage-tests.log) passed 165/165 groups,
including fatal ASan/UBSan (local LeakSanitizer disabled). Static analysis
and formatting passed. All 450 release-evidence checks passed after
regenerating reports. [Current results](../metrics/RESULTS.md#complete-parallel-composition-at-o2)
retain 96.14% line and 91.47% branch source coverage, 475 distinct
selected identities, 4,095 compiler source lines, 22,272,264 documented
cumulative fuzz executions and 54 comparable benchmark workloads.
The 1,000 distinct identity and 500-million fuzz targets remain open;
these mode reruns contribute neither additional unique identities nor
new benchmark cases. The accepted baseline and experimental opt-in
requirements remain unchanged.

Next: test recursive pre/post-dispatch order and frame-local array
ownership (stack/heap, independent and repeated arguments, exact
innermost trap and zero-depth case), using an independent oracle,
native reference comparison and actual callback instrumentation.

## December 31 — Recursive array frames and synchronous dispatch order

Serial O2 post-merge [main CI](https://github.com/rasulshair/Axiom/actions/runs/52952738340)
completed all four jobs. Complete parallel O2 was published with the
verified tree at [e065288](https://github.com/rasulshair/Axiom/commit/e065288a422418deb2ead9b5db8f0e799ac2d840).
[PR #31](https://github.com/rasulshair/Axiom/pull/31), its exact
[push checks](https://github.com/rasulshair/Axiom/actions/runs/52953644004)
and [PR checks](https://github.com/rasulshair/Axiom/actions/runs/52953677813)
were in progress when this local matrix finished; no previous head
authorizes merging a later head.

The [recursive frame regression](../tests/parallel_recursive.py) adds
six distinct generated sources: stack and heap frames, a nonmultiple
extent and fourth frame, repeated-argument refusal, checked trap in the
innermost frame after observable output, and zero-depth return. The
[installed raw native observations](../metrics/verification/parallel-recursive.json.gz)
compare the accepted direct baseline and current direct/serial-all/
32-worker-all modes at O2 and O3: 48 observations, eight exact traps and
ten parallel-route programs with outlined callback targets. Zero depth
dispatches neither target. The numerical oracle preserves each
frame's local temporary across recursive descent and unwind.

The [runtime observer](../tests/parallel_recursive_wrapper.c) labels
callbacks by first appearance on the calling thread, not by their
memory addresses in a report. The [TSan verifier](../scripts/verify_parallel_recursive_race.py)
checks eight eligible source/level pairs in sixteen actual normal and
injected partial-startup fallback runs. Three-frame traces of AAABBB
and four-frame traces of AAAABBBB distinguish descent from unwind;
the repeated-argument case retains only the independent second
callback. Exact results, team identity/extent/size and completed calls
match the independent model. Both callback memory accesses are
instrumented. The [raw race archive](../metrics/verification/parallel-recursive-race.json.gz)
and [ten mutation checks](../tests/parallel_recursive_checks.py) reject
reordered same-count callbacks, changed output, missing fallback,
altered instrumentation and bad provenance. No reported TSan
diagnostics. This does not prove general race freedom or measure
worker occupancy or speedup. No compiler/runtime source or default
route change.

A fresh [clean test-disabled workflow](../metrics/verification/ubuntu-20261231-recursive-clean-quickstart.log.gz)
passed the editable examples, diagnostics, inspection and relocation;
the [five-example local viewer](../metrics/verification/playground-slp-clean-20261231-recursive.json)
passed. No independent user activity or feedback observed.

All five [local matrix configurations](../metrics/verification/matrix.json)
and the [coverage suite](../metrics/coverage-tests.log) passed 167/167
groups, zero failures or skips, including fatal ASan/UBSan (local LSan
disabled). Formatting and static analysis passed. All 460 release
evidence checks passed after regeneration. [Verified results](../metrics/RESULTS.md#recursive-frame-ownership-and-worker-reuse)
retain 96.14% line and 91.47% branch source coverage, 481 distinct
selected identities (six new inputs counted once), 4,095 compiler
source lines, 22,272,264 cumulative documented fuzz executions and 54
comparable benchmark workloads. The 1,000 distinct identity and
500-million fuzz targets remain open. Keep experimental flags opt-in
and the accepted v1.0 baseline unchanged.

Next: integrate a structured parallel-legality fuzz target for bounded
valid local graphs and conservative whole-program call-site facts;
compare the exact independent observations before/after scalar passes,
verify read/write sets, refusal modes and same-binary corpus replay.

### December 31 — bounded parallel-legality fuzz oracle (continued)

The prior recursive checkpoint is published on development
([43d4433](https://github.com/rasulshair/Axiom/commit/43d44336186360b69e38ce6f70d90fb96fc41a8b)).
The complete O2 composition checkpoint passed all eight push and PR
matrix jobs and was squash-merged through [PR 31](https://github.com/rasulshair/Axiom/pull/31)
to [9c9dc24](https://github.com/rasulshair/Axiom/commit/9c9dc241041d99732d6def4717751c3ce8202a47);
the main tree matches the tested development tree. The accepted direct
v1.0 route and language contract remain unchanged.

The new [structured target](../tests/fuzz/parallel.cpp) and
[independent oracle](../tests/fuzz/parallel_oracle.hpp) check bounded
local loops, exact binary64 array contents and signed zero, checked
traps, ordered effects, eligibility and precise read/write reference
sets before and after scalar graph transformations. A separate
whole-program generator varies direct, forwarded, repeated and mixed
call sites to exercise conservative array-alias refusal. The two new
[unit tests](../tests/unit/parallel.cpp) exercise the generated
oracles in ordinary CI too. No production/compiler/runtime change.

The completed [sanitized campaign](../metrics/fuzz-parallel-20261231T110750Z.json)
ran 46,638 actual executions with exit 0 and no crash artifacts;
the [raw log](../metrics/fuzz-parallel-20261231T110750Z.log.gz)
records the final count. The source fingerprints match the integrated
target, not a later build. The
[same-binary replay](../metrics/verification/parallel-proof-corpus-replay.json)
covered 184 saved inputs (185 actual replay executions, excluded from
the cumulative campaign count). The earlier draft-target pilot is also
excluded. Fatal ASan and UBSan were enabled, local LSan disabled.
Deliberately weakening the local independence proof or repeated-reference
refusal caused the corresponding seeds to fail
([local mutation](../metrics/verification/parallel-proof-mutation-local.log.gz),
[borrowed mutation](../metrics/verification/parallel-proof-mutation-borrowed.log.gz));
the [restored target](../metrics/verification/parallel-proof-restored.log.gz)
passed both. These test-sensitivity mutations are not compiler defects
or campaign crashes. No native execution, speedup or general race
freedom is inferred from this graph-level campaign.

A [clean test-disabled workflow](../metrics/verification/ubuntu-20261231-parallel-fuzz-clean-quickstart.log.gz)
passed editable examples, helpful error, inspection, relocation and the
[five-example local viewer](../metrics/verification/playground-slp-clean-20261231-parallel-fuzz.json).
No independent adoption or user feedback observed. Remaining acceptance
targets are measured against the unchanged specification; do not count
the repeated runs as new identities. All five [local matrix configurations](../metrics/verification/matrix.json)
and the [coverage suite](../metrics/coverage-tests.log) passed 169/169
groups, zero failures or skips, including fatal ASan/UBSan (local LSan
off). Formatting and static analysis passed with 15 translation units
and zero actionable diagnostics. [Measured results](../metrics/RESULTS.md#fuzz-campaigns)
record 483 selected distinct identities, 22,318,902 cumulative fuzz
executions, 54 comparable benchmark workloads, 4,095 compiler source
lines and 96.14% source line / 91.47% branch coverage. The 1,000-test
and 500-million-execution goals remain open. All 460 aggregate release-evidence
checks passed. The report outputs are regenerated from the recorded raw
evidence, not fresh benchmark timings.

Next: expose explicitly selected scalar-pass graph legality in the
read-only parallel inspector, retaining the original raw dump and
comparing actual native output to the prior accepted paths.

### December 31 — pass-selected read-only parallel inspection (continued)

The bounded proof target and campaign were published on development at
[976e620](https://github.com/rasulshair/Axiom/commit/976e62012f2639b5346c38a8a9676e091239318b);
[PR 32](https://github.com/rasulshair/Axiom/pull/32) now targets that
head. [Push CI](https://github.com/rasulshair/Axiom/actions/runs/52958224654)
and [PR CI](https://github.com/rasulshair/Axiom/actions/runs/52958227605)
were in progress on readback. Both [recursive push checks](https://github.com/rasulshair/Axiom/actions/runs/52956260034)
and [recursive PR checks](https://github.com/rasulshair/Axiom/actions/runs/52956271320)
later completed all eight green for 43d4433; they do not authorize
merging the newer head.
Main remains the tested O2 composition tree at 9c9dc24;
its [four post-merge CI jobs](https://github.com/rasulshair/Axiom/actions/runs/52955954642)
completed successfully.

A concrete inspection obstacle: the untransformed graph refused the
mutable loop limit even though constant propagation on the native path
proved the bound, and the launcher rejected the scalar-pass switches
in inspection mode. The [read-only diagnostics](IR.md#inspecting-why-a-bound-becomes-provable)
now accept `--ir-cprop` and `--ir-dse` and name the selected passes
in the heading, matching the verified graph pass order. The ordinary
dump remains unchanged, and RSE, worker count and LLVM schedule
switches remain unsupported for this mode.

```sh
./axiom parallel examples/inspection/parallel_bound.ax
./axiom parallel examples/inspection/parallel_bound.ax --ir-cprop --ir-dse
./axiom run examples/inspection/parallel_bound.ax -O0 --via-ir --ir-cprop --ir-dse --parallel-workers=4
```

The first command reports an unproved bound; the second a 17-element
candidate, and the third prints 16. Editing the limit to 18 leaves the
proof refused and the native checked trap intact. Reading and writing
the same array remains conservatively serial. A dedicated
[regression](../tests/parallel_inspection.py) checks raw and selected
headers, no destination mutation, invalid source diagnostics, actual
native O0 results, refusals and incompatible options. The new
[independent comparison](../metrics/verification/parallel-inspection-native.json.gz)
retains three editable/modified source cases, six accepted-reference
observations and 24 previous/candidate pairs across O0/O2 and scalar
pass combinations. All paired LLVM IR, assembly and executable hashes
matched; 16 paired checked traps matched exactly. The comparison and
[build provenance](../metrics/verification/ubuntu-20261231-parallel-inspection-provenance.json)
are checked by 11 archive integrity tests. This is sampled equivalence,
not a proof of all native inputs or new schedule legality.

A fresh [test-disabled Ubuntu workflow](../metrics/verification/ubuntu-20261231-inspection-clean-quickstart.log.gz)
passed edited examples, exact diagnostics, package relocation and
the [local five-example viewer](../metrics/verification/playground-slp-clean-20261231-inspection.json).
A separate [runtime-OFF build](../metrics/verification/ubuntu-20261231-inspection-runtime-off.log.gz)
produced the selected inspection with no parallel runtime archive.
No independent user feedback/adoption observed. Local coverage passed
171/171 groups, 96.16% lines (3529/3670) and 91.51% branches
(2727/2980). Formatting/static analysis passed, 15 translation units
with zero actionable diagnostics. The [aggregate evidence audit](../tests/release_evidence.py) passed 471 checks. All five [local matrix configurations](../metrics/verification/matrix.json)
passed 171/171 groups, zero failures/skips, including fatal ASan/UBSan
(local LSan off). [Measured results](../metrics/RESULTS.md#scalar-pass-selected-legality-inspection)
record 486 selected distinct identities, 4,111 compiler source lines,
22,318,902 documented cumulative fuzz executions and 54 comparable
workloads. No new fuzz or performance run for this inspection-only
change; the 1,000-test and 500-million fuzz goals remain open.

Next: align the local viewer's read-only parallel candidate control
with the now explicit scalar graph pass options; test its actual
loopback browser workflow and HTTP allowlist, without enabling native
execution or worker scheduling in the viewer.

## December 31 — Local viewer pass-selected legality

[PR #32](https://github.com/rasulshair/Axiom/pull/32) merged recursive
frame verification and structured legality fuzzing at
[6249231](https://github.com/rasulshair/Axiom/commit/62492311439b5df770d1055c95e1246a3b5118a5).
Both exact-head push and PR CI runs passed all four compiler/build
configurations. The resulting main tree matches development 976e620.

The CLI proof view now exposes the selected scalar graph passes, but
the local viewer rejected the same selection with HTTP 400 and
disabled its control. The [HTTP regression](../tests/playground.py)
reproduced the failure and passed after allowing only the same
read-only pass options in the parallel mode; all 19 adapter tests
passed. [Same-compiler browser records](../metrics/verification/parallel-viewer-green.json)
show the raw refusal, a proven 17-element bound after the selected
passes, and retained refusals for aliasing and the edited unsafe
bound. Irrelevant LLVM controls remain disabled. The narrow viewport
and mode switch worked, with no external requests or browser errors.
No native execution endpoint or worker scheduling was added.

A separate fresh Ubuntu test-disabled build and relocation workflow
passed, then the [actual Chromium run](../metrics/verification/parallel-viewer-clean-browser.json)
repeated all four observations using the exact fresh compiler.
Eight archive integrity checks passed. This is a tested local workflow,
not an external security audit or independent user adoption.
Reproduce the viewer using
`python3 -m playground.server --compiler build/quickstart/axc`;
follow the [editable example](PLAYGROUND.md#parallel-proof-inspection-after-scalar-passes).

The pass-selected CLI proof was published separately to development as
[a78cd22](https://github.com/rasulshair/Axiom/commit/a78cd221a65fe23dedbe844d3e038b2aa07fec94)
and [PR #33](https://github.com/rasulshair/Axiom/pull/33) opened. Its exact
push and PR checks were not yet complete at publication; no merge claim.

## January 1 — Revalidated local proof viewer

[PR #33](https://github.com/rasulshair/Axiom/pull/33) was squash-merged
at [782f673](https://github.com/rasulshair/Axiom/commit/782f67393accc49a8f2ead8d8437ce2d7525d567)
after its exact development [push](https://github.com/rasulshair/Axiom/actions/runs/52960820494)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/52960836247)
CI jobs all passed. Its tree matched development a78cd22. The post-merge
[main CI](https://github.com/rasulshair/Axiom/actions/runs/53127635274)
was still running during local verification.

The December 31 viewer candidate was recovered and revalidated rather
than treating interrupted testing as a pass. Today's [real Chromium
rerun](../metrics/verification/parallel-viewer-revalidated-20270101.json)
matched the earlier clean compiler and the four exact proof observations,
including refused aliasing and the edited out-of-bounds case. Nine
archive integrity tests passed. All five fresh [local build
configurations](../metrics/verification/matrix.json) passed 171/171
groups with no failures or skips, including fatal ASan/UBSan with local
leak detection off. The separate coverage build passed 171/171 groups:
[96.16% lines (3,529/3,670) and 91.51% branches (2,727/2,980)](../metrics/coverage.txt).
Formatting and [static analysis](../metrics/analysis.json) passed with
zero actionable diagnostics in 15 translation units. The [aggregate
release evidence audit](../tests/release_evidence.py) passed 480 checks.
The inventory-order regression passed in each matrix configuration.
No new compiler semantics, native execution endpoint, fuzz campaign,
performance measurement, or independent user feedback. The [measured
totals](../metrics/RESULTS.md) remain 486 selected distinct test
identities, 4,111 compiler source lines, 22,318,902 cumulative fuzz
executions and 54 comparable workloads. The 1,000-test and 500-million
fuzz goals remain unmet.

Next: compare the existing short SAXPY tail widths 31–33 under checked
and unchecked O2/O3, with matched accepted direct, current direct,
scalar graph, full serial composition, array-RSE on/off and C++ controls.
Verify all numerical outputs and checked bounds traps, keep both safety
cohorts separate, and retain raw evidence; do not infer default
profitability from the existing unchecked one-width investigation.


## January 1 — Checked short-width composition controls

The recovered viewer was published as [61c4986](https://github.com/rasulshair/Axiom/commit/61c4986c24179498794a36b0aa5ec3c04c06ab27).
[PR #34](https://github.com/rasulshair/Axiom/pull/34) was squash-merged
at [02e38aa](https://github.com/rasulshair/Axiom/commit/02e38aa047eb25f28b5ee24e348cf9a46edfecf7)
after all eight exact-head [push](https://github.com/rasulshair/Axiom/actions/runs/53129239279)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/53129264828)
jobs passed; the resulting main tree matches development 61c4986.
[Main CI](https://github.com/rasulshair/Axiom/actions/runs/53130782678) began
after the merge. PR #33's main CI also finished successfully.

The [matched study](../metrics/RESULTS.md#checked-short-width-serial-composition)
covers 132 native configurations with 1,452 complete numerical observations
and 60 exact checked bounds-trap controls. All matched their independent
oracles. The accepted and current direct compiler emitted identical native
binary and assembly hashes for all 24 checked/unchecked paired rows.
Direct O2 was within 1.3× of C++ in all 12 safety/shape rows; direct O3
was 6.262–9.041× C++ across the two safety cohorts. The O3 slowdown
also occurs on the accepted baseline. The complete opt-in composition
was 2.179–4.733× C++ here. RSE changed binaries only for the redundant-store
shape and had mixed paired timings; identical-binary dispersion limits
causal claims. The focused checked O2 width-32 static loop includes
54 packed multiplies and 115 stack-operand instructions in the composed
schedule, versus zero in direct/ordinary graph mode. These are emitted
instruction counts, not measured dynamic counts. No default change.

[Raw archive index](../metrics/verification/saxpy-checked-composition.json),
[runner and protocol](../bench/README.md#checked-short-width-serial-composition),
and [archive integrity tests](../tests/saxpy_checked_evidence_checks.py)
retain the actual inputs, commands, hashes, full outputs, individual
timings and disassembly/IR. Thirteen new focused evidence checks and
493 aggregate release evidence checks passed. The five fresh local
build configurations each passed 171/171 CTest groups with no failures
or skips, including fatal ASan/UBSan (local leak detection off).
Coverage passed 171/171 groups with 96.16% lines and 91.51% branches;
formatting and static analysis passed. The study adds no new comparable
Hyperfine workload identities, compiler test identities or fuzz
executions; the measured totals remain 486 / 54 / 22,318,902,
respectively. No independent user feedback was available.

Next: isolate opt-in serial post-unroll memory cleanup (non-speculative
LICM, MemorySSA EarlyCSE, DSE and InstCombine) from the existing late
schedule, test exact checked traps and ordered numerical output against
the reference and original schedule, and compare emitted code and
matched short-tail measurements. Keep existing defaults and bounded
parallel policy unchanged; do not claim profitability before measuring.

## January 1 — Opt-in post-unroll cleanup

The [viewer main CI](https://github.com/rasulshair/Axiom/actions/runs/53130782678)
finished with all four jobs green. The checked study was published on
development as [d19972b](https://github.com/rasulshair/Axiom/commit/d19972b32bbec8cbf02f45ddb3290ed58f4fdefd)
and [PR #35](https://github.com/rasulshair/Axiom/pull/35) was squash-merged
at [1f5c2e3](https://github.com/rasulshair/Axiom/commit/1f5c2e32210bb56aa3038a26ad6432c2e40242c9)
after the exact-head [push](https://github.com/rasulshair/Axiom/actions/runs/53131257321)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/53131283937) jobs all passed.
The merged tree matches development d19972b; [main CI](https://github.com/rasulshair/Axiom/actions/runs/53132865921)
began after merging.

A separate serial native policy, `--ir-unroll=late-clean` at O2/O3,
appends LLVM non-speculative LICM, MemorySSA EarlyCSE, DSE and InstCombine
after the same late unroll. It rejects check/graph inspection, O0/O1
and explicit parallel workers. Existing default/none/late schedules
and language semantics stay unchanged; no browser execution endpoint
or new handwritten Axiom optimization is introduced.

The [matched raw study](../metrics/verification/saxpy-late-cleanup.json)
contains 132 native configurations, 1,452 full native numerical outputs
and 60 precise checked bounds traps, all matched to independent oracles.
The 120 prior-schedule controls (direct, ordinary graph, none, late and
late+RSE) retain identical IR, assembly and executable hashes against
the published prior compiler. Across all 24 short-width safety/shape
rows, cleanup's median time divided by C++ ranges 0.734–1.241×.
All 48 paired cleanup/old-schedule row medians favor cleanup, including
RSE-enabled controls, but six rows include slower/equal individual
pairs. In the focused checked O2 natural width-32 static backedge,
cleanup retains 64 packed adds and removes 54 packed multiplies,
115 stack-operand instructions and 57 packed stack stores. This is
emitted-code shape, not measured cache misses or dynamic counts.
The shared-host study is not a general profitability rule; keep opt-in.

The [independent native regression](../tests/ir_late_cleanup.py)
passed 194 native oracle comparisons including zero-trip and
conditional bounds/division, exact print-before-trap ordering, array
alias/call effects, signed zero, ordered matrix/stencil output and
invalid CLI requests. Thirteen new archive integrity checks passed.
The [explicit AVX2 and remarks audit](../metrics/verification/late-cleanup-avx2.log)
passed 16 comparisons through short tails and the heap boundary on the
actual host, with no AVX-512 registers in emitted assembly and exact
LLVM with/without remarks. It is not a restricted-CPU guest test.

A [clean test-disabled Ubuntu installation](../metrics/verification/ubuntu-20270101-late-cleanup.log)
passed ordinary first-run and the new option with editable mean input,
actual IR and assembly inspection, invalid O1 error and relocated
installed fit execution. The tested release compiler, clean installed
compiler and measured candidate hashes are identical; [source hashes](../metrics/verification/ubuntu-20270101-late-cleanup-source-sha256.txt)
match the clean source. The package ships fit/variance/matvec, not the
mean example; the relocated check uses the existing installed fit
instead of expanding package contents. The readable build log has only
trailing whitespace trimmed; the untrimmed capture is retained in
private recovery evidence. No independent user feedback.

All five fresh local configurations passed 172/172 CTest groups with
zero failures or skips (Clang/GCC Release and Debug, plus fatal ASan/
UBSan; local leak detection off). The focused test passed all 194 native
comparisons in each configuration. Coverage passed all 172 groups
with 96.18% source lines and 91.54% branches; static analysis passed
with zero actionable diagnostics across 15 translation units.
The [new clean viewer smoke](../metrics/verification/playground-slp-clean-20270101-late-cleanup.json)
also passed on the test-disabled build with the measured compiler hash.
The report initially rejected the previous clean-viewer source
fingerprint after compiler edits; refreshed the current evidence with
a real clean workflow and kept historical same-binary browser evidence
linked to its original clean record. All 506 aggregate evidence checks
passed. The conservative inventory remains 486 selected test identities,
54 comparable workloads and 22,318,902 cumulative fuzz executions;
this change does not count reruns as new cases or campaigns.

The accepted v1.0 source reference remains d0daefd. Later graph,
data-flow, scheduling, runtime and local inspection features stay
experimental and independently gated. The next priority is to compare
the cleanup against the unchanged late schedule on existing long-tail
SAXPY, rectangular matvec, ordered dot and stencil workloads, preserving
full numerical output, separate checked/unchecked results and adverse
samples. The short-loop result cannot authorize a default switch or a
release. Future broader measurements and release review are still open.

## January 1 — Broad post-unroll cleanup controls

The verified cleanup feature was published to development as
[1136c0d](https://github.com/rasulshair/Axiom/commit/1136c0d2c10a1b1102fa1c567a3c7d043acd94f9)
with [PR #36](https://github.com/rasulshair/Axiom/pull/36). Its local
source tree and compiler/runtime hashes match the measured candidate.
The study merge already on main passed all four [post-merge jobs](https://github.com/rasulshair/Axiom/actions/runs/53132865921).
The cleanup feature remains on development pending exact-head CI and
merge requirements.

The [broader raw controls](../metrics/verification/late-cleanup-breadth.json)
reused eight existing workload identities: long-tail SAXPY, ordered dot,
rectangular matvec and halo stencil, O2/O3 and separate checked/unchecked
cohorts. All 144 compiled configurations and their 1,584 full numerical
outputs (one warmup plus ten measured rounds) agreed with independent
oracles. All 32 accepted/current direct native executable hash pairs
matched. Cleanup/C++ median ratios span 0.849–1.244× across all 32 rows.
The paired clean/late row medians favor cleanup in 20 rows; 29 have at
least one slower-or-equal individual pair, with four identical-binary
rows. In the 33-element dot and 33×31 matvec cohorts the paired median
ratios range 0.757–0.759× at O3 checked (both reductions preserve the
independent exact output); the stencil controls show mixed differences.
Compared with the preserved current direct path, cleanup median ratios
range 0.907–4.123×, with 19 of 32 rows slower. Rectangular 33×31 O3 is
4.123× direct checked and 4.060× direct unchecked. A better result than
the old late schedule or C++ is not evidence of improvement over the
default compiler. The study establishes correctness only on the sampled inputs; shared
host dispersion limits causal timing conclusions and no default
changes are justified.

[Runner and protocol](../bench/README.md#broad-matched-post-unroll-cleanup-controls),
[raw build/round log](../metrics/verification/late-cleanup-breadth.log)
and [archive tests](../tests/late_cleanup_breadth_checks.py) retain
actual elapsed lines, full numerical suffixes checked at every run and
all executable/IR/assembly fingerprints. The follow-up compiler and
runtime digests match the published cleanup, accepted reference and
earlier matched study. All twelve focused archive checks and 518 aggregate release evidence
checks passed. A fresh [full release test run](../metrics/verification/late-cleanup-breadth-release.log)
passed 172/172 groups without failures or skips (same compiler and runtime
binary hashes as the five-mode/sanitized matrix above). No fresh sanitizer
claim for this evidence-only follow-up. No compiler code or language
changes were made in this follow-up. No independent
user feedback or new fuzz/test/workload identities.

Next: isolate the adverse rectangular 33×31 O3 cleanup/direct gap
with code shape and compile-cost comparisons, retaining late, direct
and safety controls. Keep the direct path and explicit option unchanged.


## January 2 regression repair

PR #36's [development push checks](https://github.com/rasulshair/Axiom/actions/runs/53135098463)
failed both Clang and GCC debug jobs at `af603d2`: the late-clean
policy test attempted to truncate a recently executed native binary to
create its output-preservation marker. The [same-head PR checks](https://github.com/rasulshair/Axiom/actions/runs/53135103230)
and previous [main checks](https://github.com/rasulshair/Axiom/actions/runs/53132865921)
passed; a green PR run does not supersede the failed push run.

[BUG-022](BUGS.md#bug-022--late-clean-rejection-test-truncated-a-recently-executed-file)
records the exact failure and independent Linux errno-26 control.
The [corrected regression](../tests/ir_late_cleanup.py) reserves a
separate exclusively created destination. Its 194 native comparisons,
exact checked traps, launcher cases and all seven invalid-policy
rejections remain unchanged; rejected compilation must preserve the
sentinel bytes. No retries, compiler, runtime, language or default-path
changes. No independent user issue or adoption evidence was found.

The [clean Ubuntu 24.04.5 test-disabled quick start](../metrics/verification/ubuntu-20270102-ci-fix-quickstart.log)
passed the editable examples, incorrect shape and diagnostic, inspected
typed IR/LLVM/assembly, opt-in late-clean mode rejection and installation
relocated to a path with spaces. [Source fingerprints](../metrics/verification/ubuntu-20270102-ci-fix-source-sha256.txt)
match the current compiler/runtime sources. The new clean build's
compiler and serial runtime fingerprints match the earlier published
cleanup evidence. This verifies the workflow, not independent adoption.

All five [fresh local configurations](../metrics/verification/matrix.json)
(Clang and GCC release/debug plus Clang ASan/UBSan) passed 172/172
CTest groups without failures or skips. ASan/UBSan used fatal
diagnostics with local LeakSanitizer disabled. The separate
[coverage test run](../metrics/coverage-tests.log) also passed all 172
groups; [src coverage](../metrics/coverage.txt) remains 96.18% of lines,
91.54% of branches. [Clang-tidy](../metrics/analysis.json) retained zero
actionable project diagnostics on all 15 translation units.
The [report replay](../tests/reproduce.sh) passed all 518 aggregate
evidence checks; both generations matched all nine saved output hashes,
including the inventory ordering check. Historical measured inputs
remain unchanged; no new benchmark or fuzz executions are counted.

Next: isolate the adverse O3 rectangular matvec cleanup/direct gap,
keeping the accepted/direct and individual unroll/SLP controls, with
matched compile/link cost, remarks, static assembly and complete
numerical oracles. Experimental options remain explicit.

### Matvec schedule and compile/link cost

The [published sentinel fix](https://github.com/rasulshair/Axiom/commit/d594c7664b3e2e75762c4c9fcb51fb72a2efa62a)
has the exact locally verified tree. The subsequent
[matched comparison](../metrics/RESULTS.md#rectangular-matvec-schedule-and-compilation-cost)
uses that unchanged compiler/runtime and the accepted reference on three
existing shapes (31×33, 33×31, 64×129), separate O2/O3 and checked/unchecked
cohorts. All 90 configurations passed the independent full numerical oracle
in each of eleven rounds (990 results including the warmup); all 990
separate compile/link observations succeeded with stable repeated binary
fingerprints. All twelve accepted/current direct pairs agree. The
[raw manifest](../metrics/verification/matvec-schedule.json),
[cohorts](../metrics/verification/matvec-schedule) and
[round log](../metrics/verification/matvec-schedule.log) retain exact flags,
timings, outputs, remarks and static timed-region assembly.

On the current AMD EPYC 9V45 host, cleanup/direct median kernel ratios
span 0.679–1.144× (7/12 slower), whereas cleanup/direct full
compile/link median ratios span 0.543–0.945×. At 33×31 O3 the verified
checked/unchecked kernel ratios are 0.682×/0.679×, reversing the earlier
4.123×/4.060× observations on an AMD EPYC 9V74 host. Same Axiom
compiler/runtime fingerprints and input/flags, different observed CPU
models, exposed features and native artifact fingerprints. The direct
O3 shape uses 31 textual packed adds and 31 gathers, while the late
and clean schedules use no packed adds/gathers in that region.
This is not evidence of a portable improvement, a miscompile, or a
causal attribution to a CPU feature. The static region is not a dynamic
instruction count; process launch and linking are included in compile
wall time. Keep the earlier adverse evidence and the direct default.

The 16 focused evidence/corruption checks and 534 aggregate evidence
checks passed; the [fresh release run](../metrics/verification/matvec-schedule-release.log)
passed all 172 CTest groups, zero failures or skips. The study changes
only measurement, validation and documentation; the compiler/runtime
fingerprints are identical to the fresh five-mode matrix above. No new
sanitizer run or new test, fuzz or benchmark identity is claimed for
this study. Private full emitted artifacts and round checkpoints were
independently audited against the raw manifest before aggregation.

Next: compare identical explicitly targeted ISA settings on the current
host and reproduce on the earlier host model when available. Do not
introduce a default scheduling rule or new opt-in policy solely from
the native cross-session reversal.

### Explicit-target matvec controls

The [matched schedule study](https://github.com/rasulshair/Axiom/commit/b4a73ad9881cb33660d493e9322d892c0c119e9e)
is published with its exact verified tree. A separate
[fixed-target follow-up](../metrics/RESULTS.md#explicit-target-rectangular-matvec-controls)
compares native and generic x86-64 plus AVX2 on the current CPU and
same compiler/runtime fingerprints, for two reused rectangular shapes.
All 120 configurations compiled and passed 1,320 full numerical
comparisons (eleven rounds including warmups). All 16 accepted/current
direct artifact triples matched, and full emissions and raw round
checkpoints were audited. The [raw manifest](../metrics/verification/matvec-target-controls.json),
[cohorts](../metrics/verification/matvec-target-controls) and
[round log](../metrics/verification/matvec-target-controls.log)
retain target and schedule settings and complete results.

The O3 result reverses within the same host: 33×31 cleanup/direct
medians are 0.675×/0.682× native checked/unchecked versus
1.497×/1.499× explicit AVX2. On 31×33 they are 0.686×/0.703×
native versus 1.526×/1.567× AVX2. Native direct has 31 textual gathers
on the checked 33×31 O3 timed region; AVX2 direct has none, with
31 packed-add occurrences under both. Changing target configuration
also changes backend tuning, not just vector width; this is not a causal
attribution to gathers or a cross-host fixed-target reproduction. Direct
remains default. No compiler/runtime changes, no new distinct workload
identity, no new fuzz count, no independent user feedback.

The 16 focused corruption checks and 550 aggregate evidence checks
passed. The [fresh release run](../metrics/verification/matvec-target-release.log)
passed 172/172 CTest groups without failures/skips; the compiler/runtime
are unchanged since the fresh five-mode matrix. No separate sanitizer
rerun is claimed for the measurement-only changes. The earlier native
reversal and the explicit-target result both remain in the paper.

Next: reproduce the fixed-target protocol on the earlier CPU model
with the same compiler/runtime and use the results to decide whether
a separate opt-in scheduling experiment is justified. Do not introduce
an automatic rule from the current host only.

### Merged target-study checkpoint and explicit launcher targets

[PR 36](https://github.com/rasulshair/Axiom/pull/36) passed all four
[push CI jobs](https://github.com/rasulshair/Axiom/actions/runs/53289610200)
and all four [pull-request CI jobs](https://github.com/rasulshair/Axiom/actions/runs/53289615503)
for exact head `dbdf8bf`. The squash merge
[`f74f38e`](https://github.com/rasulshair/Axiom/commit/f74f38e1c762c99752828b5a69d49c6e4bac1004)
has the same verified tree as development; the
[post-merge main CI](https://github.com/rasulshair/Axiom/actions/runs/53293164464)
was pending at the time of this checkpoint. No release artifact or
default optimization change is implied.

The earlier first-run launcher rejected an explicit AVX2 request even
though the compiler supported it
([red control](../metrics/verification/launcher-target-red.log)).
The [launcher](../axiom) now forwards one explicit target for run,
IR or assembly, with no fixed argument-count limit for otherwise valid
combinations. It rejects duplicate/conflicting targets and targets on
read-only modes. The portable default and bounds checks remain intact.
The [regression](../tests/launcher_targets.py) checks exact direct/graph
LLVM, assembly and remarks against raw compiler invocation, default
output, editable native example, ambiguous modes, forwarding and
temporary cleanup. Its local argument recorder checks AVX2 run
forwarding independently of host support.

```sh
./axiom asm bench/kernels/saxpy.ax -O3 -mavx2 --remarks
./axiom run examples/fit.ax -march=native
```

Fresh [Ubuntu 24.04.5 test-disabled quickstart (normalized)](../metrics/verification/launcher-target-clean-quickstart.log)
and [relocated explicit-target workflow (normalized)](../metrics/verification/launcher-target-relocated.log)
passed the existing examples, shape error, IR/assembly, target
diagnostic and relocated execution in a path containing spaces.
On the available AVX2-capable host, the [actual run and edit](../metrics/verification/launcher-target-avx2-workflow.log)
returned `2,1,11` and `2,1,13`. The clean build compiler/runtime
fingerprints still match the recorded target studies. [Candidate source
fingerprints](../metrics/verification/launcher-target-source-sha256.txt)
bind the user-facing files and compiler/runtime sources. This is a
verified workflow, not independent adoption or user feedback.

All five [fresh local matrix configurations](../metrics/verification/matrix.json)
(Clang/GCC release/debug and Clang ASan/UBSan) passed 172/172 groups
without failures/skips, including the new target launcher regression
in every driver test. Fatal sanitizer diagnostics were enabled and
local LeakSanitizer disabled. The fresh [coverage run](../metrics/coverage-tests.log)
also passed 172/172; [source coverage](../metrics/coverage.txt) remains
96.18% line and 91.54% branch. [Static analysis](../metrics/analysis.json)
retains zero actionable project diagnostics over 15 translation units.
The compiler and runtime sources are unchanged; no new distinct
numerical workload or fuzz execution count is claimed.

The fresh [clean test-disabled playground evidence](../metrics/verification/playground-slp-clean-20270102-launcher.json)
rebinds the actual launcher and loopback viewer source hashes; the old
record remains archived. Regeneration of the selected identity
inventory binds the new release logs without changing the 486 selected
identities. The full aggregate evidence suite passed all 550 checks.

Next: require the complete archived evidence aggregate in hosted CI
rather than only the existing selected evidence modules. Then
replicate the fixed-target schedule comparison on the earlier CPU when
available; retain the portable direct default until the gates are met.

### Complete archived-evidence CI gate

[PR 37](https://github.com/rasulshair/Axiom/pull/37) opened after
launcher's exact verified development tree was published as `fa9cb40`;
its [push](https://github.com/rasulshair/Axiom/actions/runs/53294518470)
and [PR](https://github.com/rasulshair/Axiom/actions/runs/53294585681)
checks were in progress at this checkpoint. Main remains `f74f38e`;
all four [post-merge CI jobs](https://github.com/rasulshair/Axiom/actions/runs/53293164464)
for that exact main head subsequently passed.

The Clang release CI job previously ran eight selected parallel
evidence test modules. Their 99 unittest identities are all present
in the existing 550-check aggregate; the [selection control](../metrics/verification/ci-aggregate-gate-subset.log)
checks the old identities and unchanged job condition/order. The
[CI step](../.github/workflows/ci.yml) now runs the complete
`python3 tests/release_evidence.py` suite. This expands archive
validation; it does not change the live CTest matrix, sanitizer
configuration, coverage, install, review or permission gates.

A [clean archived checkout and empty Python venv](../metrics/verification/ci-aggregate-gate-clean.log)
passed all 550 checks (pip only; no optional packages). In the earlier
exact target-study archive, a deliberately corrupted chunk caused the
[expected digest rejection](../metrics/verification/ci-aggregate-gate-red.log);
the untouched original was restored. A [differential control](../metrics/verification/ci-aggregate-gate-differential.log)
on the launcher archive made all eight old gates pass the same
corruption, while the new gate rejected it and the original hash
was restored. These checks validate saved
measurements and observations, not a new performance run. No compiler,
launcher, runtime or test code changes in this checkpoint; the fresh
five-mode matrix still applies. Hosted verification of the new step
remains necessary; do not infer a CI pass from local replay.

Next: replicate the fixed ISA matrix-vector schedule comparisons on
the earlier CPU model if available, retaining negative results and
the portable direct path until extension acceptance gates pass.
