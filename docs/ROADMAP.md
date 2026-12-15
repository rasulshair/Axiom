# Axiom engineering roadmap

**December 15, 2026 – March 8, 2027 · Pacific time**

The first milestone is a reproducible v1.0 of the [specified language and compiler](SPEC.md). The next question is whether an Axiom-specific intermediate representation (IR) can improve numerical programs while preserving the behavior of the existing LLVM path. Keep that path available for direct comparison.

The table describes planned work. [Project status](STATUS.md) records what has shipped and what to do next. Each week runs Tuesday through Monday. Fix incorrect output, broken builds and regressions first. Proceed early when prerequisites pass. Carry unfinished work forward explicitly and keep independent verification moving if a dependency blocks implementation.

## Weekly plan

| Week | Dates | Objective | Evidence needed for completion |
| --- | --- | --- | --- |
| 1 | Dec 15–21 | Reproduce the baseline | Build from a clean checkout, regenerate reports twice, test ordering of inventory records and link every v1.0 requirement to evidence or a specific gap. |
| 2 | Dec 22–28 | Harden v1.0 | Exercise overflow, signed zero, short-circuit evaluation, bounds and aliasing. Add regressions for defects. Record the merged revision, CI matrix, sanitizer results and decision against all eight milestones. |
| 3 | Dec 29–Jan 4 | Introduce typed IR behind an option | Document instruction types, source locations and invariants. Compare stable IR dumps with fixtures. Have a verifier reject malformed operands, types and definitions. |
| 4 | Jan 5–11 | Build control-flow graphs and lower to LLVM | Verify branch targets, terminators and joins. Compare programs with nested loops, early returns and skipped operands against the direct path, including output and traps. |
| 5 | Jan 12–18 | Analyze data flow | Define transfer and merge rules. Test convergence on loop back edges, unreachable blocks and conflicting values at joins. Track side effects and possible traps. |
| 6 | Jan 19–25 | Implement optimizations on the new IR | Test cross-block constant propagation and dead-code elimination with each pass on and off. Verify IR after every pass. Compare instruction counts, compile time and output with the original passes and LLVM. |
| 7 | Jan 26–Feb 1 | Investigate SIMD generation | Test short loops, nonmultiple lengths, unaligned inputs, aliases and ordered reductions. Correlate optimization remarks with emitted assembly and checked results. |
| 8 | Feb 2–8 | Measure tiling and cache behavior | Compare tiled and untiled matrix or stencil kernels with the same flags and input data. Test partial tiles, preserve operation order and publish distributions including regressions. |
| 9 | Feb 9–15 | Add a bounded, opt-in parallel runtime | Test worker limits, setup failure, teardown, repeated invocation and serial fallback. Measure startup cost separately from steady-state work. |
| 10 | Feb 16–22 | Parallelize independent numerical loops | Require evidence of disjoint writes and safe reads. Keep uncertain loops serial. Compare results across worker counts, run race checks and report scaling against the serial implementation. |
| 11 | Feb 23–Mar 1 | Build a local compiler playground and debugging tools | Trace a source example through typed IR, a control-flow graph and LLVM output. Step through passes, map diagnostics to source and test malformed input. Keep native execution outside the viewer. |
| 12 | Mar 2–8 | Evaluate the compiler and review release readiness | Reproduce the build and measurements from a clean checkout. Publish a technical paper covering design, methods, negative results and limitations. Update examples and document a release decision for each experimental feature. |

## How to evaluate a change

1. Pin the baseline revision, input and flags. Test a case where the change should help and a counterexample where it must stay disabled. The [ordered reduction regression](../tests/lit/regress/bug001.ax) is one such counterexample.
2. Compare the same program through both paths and, for numerical kernels, the independent C++ reference. A faster result with changed behavior fails. Keep experimental paths opt-in during validation. Changes to language semantics require explicit approval.
3. Follow the [measurement protocol](../bench/README.md). Record hardware, toolchain, flags, worker count, warmups, raw samples and dispersion. Keep checked, unchecked, serial and parallel results separate. Attribute each optimization to [Axiom or LLVM](OPTIMIZATIONS.md).
4. Link the test and evidence to the [design decision](DESIGN.md) or [defect](BUGS.md). Record the remaining uncertainty and one concrete next step in the [handoff](STATUS.md).

## Quality goals

The [v1.0 requirements](SPEC.md) remain in force. These additional targets guide the investigation. Only [measured results](../metrics/RESULTS.md) establish what was achieved.

| Target | Counting rule |
| --- | --- |
| At least 95% source line coverage | Use the existing source scope and report branch coverage alongside it. Keep uncovered paths visible. |
| 1,000 meaningful tests | Count distinct assertions of behavior as test cases with identifiable inputs and expected results. Count a case once across builds, configurations and retries. |
| 500 million cumulative fuzz executions | Sum final counts from distinct logged runs. Keep the target, seeds, duration and findings with each campaign. Exclude duplicate logs and intermediate counters. |
| 50 or more benchmark cases | Identify a case by kernel, shape and workload. Repeated timing samples, baselines and optimization flags belong to that case. |

The initial size estimate of 15,000–30,000 lines carries no acceptance weight. Report source, tests and tooling separately. Prefer the smallest implementation that meets the requirements.

## Weekly review

Every Monday, connect one design decision to a real program. Trace the relevant code, compare an alternative, link the supporting test or measurement and identify the biggest remaining risk. Update the handoff with the week's actual outcome. On March 8, account for every milestone, including incomplete work, and give reproduction steps for the final evidence.
