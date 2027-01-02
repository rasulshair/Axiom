# Changelog

## Unreleased · January 2, 2027

- Fix late-clean rejection regression to reserve an independent sentinel path; all native and rejection checks remain intact.
- Record matched rectangular matvec schedule and compile/link observations, including the cross-host reversal and static code-shape controls. No compiler policy changes.
- Add matched explicit AVX2/native rectangular controls: the O3 ordering reverses under the explicit target on the same host, so retain the direct default.
- Expose explicit native/AVX2 target selection through the first-run launcher, preserving portable defaults and checked execution.
- Run the full archived release-evidence aggregate in the existing Clang release CI gate, retaining all prior checks.

## Unreleased · January 1, 2027

- Add opt-in serial LLVM late-unroll cleanup at O2/O3; preserve prior
  policies and strict observable behavior. Archive matched code hashes,
  numerical outputs, checked traps and measured short-width comparisons.

- Measure checked and unchecked O2/O3 short-width SAXPY against the accepted direct compiler, current routes and matched C++; retain exact traps, complete raw evidence and adverse timing results without changing defaults.

## Unreleased · December 31, 2026

- Expose [pass-selected parallel proof inspection](PLAYGROUND.md#parallel-proof-inspection-after-scalar-passes) in the local viewer while preserving its read-only allowlist.

- Inspect [parallel legality after explicit scalar graph passes](IR.md#inspecting-why-a-bound-becomes-provable) without code generation; preserve the original inspection output.

- Add [coverage-guided parallel legality checks](DEVELOPMENT.md#coverage-guided-parallel-legality-proof) for local and borrowed-array proof cases.
- Verify [recursive frame ownership and worker reuse](DESIGN.md#recursive-dispatch-and-frame-local-storage) across O2/O3, exact traps and actual instrumented callback order.
- Verify the complete parallel scalar/LLVM composition at O2 against the accepted reference, including actual callback instrumentation and normal or partial-setup fallback; keep all scheduling options explicit.

- Verify the complete serial graph and LLVM schedule at the O2 SLP boundary, including exact bounds-check sites and rejection without output replacement; retain independent native and build evidence.
- Include build-essential (the unversioned C linker driver) explicitly in the full Ubuntu setup instructions.

## Unreleased · December 30, 2026

- Verify all existing array-store proof inputs with the complete serial scalar/LLVM schedule combination, retaining exact graph proof checks, independent native/trap outputs and LLVM IR.

- Accept the launcher's `--parallel-workers=N` spelling in the installed compiler as well as the existing spaced form; preserve opt-in mode, worker limits and exact numerical results.

- Measure the existing compiled numerical cohort with observed actual team size and separate setup/teardown timing; reject mislabeled fallback and retain per-process raw numerical and LLVM evidence.

- Verify dependent first/second/first worker dispatch, serial shifted alias refusal and precise traps after completed dispatch; observe actual team reuse, callback ordering and partial-creation fallback under TSan.

- Exercise the entire four-pass composition across the existing generated numerical, alias/refusal, and precise trap cases against a separately installed minimal direct reference, verify callback legality and retain the full native outputs and LLVM IR. Verify the generated eligible callbacks with actual ThreadSanitizer instrumentation and observed partial-team fallback.

## Unreleased · December 29, 2026

- Compare all four explicit scalar and schedule options together against independently installed direct O3 and the binary64 oracle; keep call-refused kernels serial, check installation provenance and retain raw IR. Instrument all seven eligible callbacks under TSan and verify normal/partial setup lifecycle and numerical fallback.
- Verify composed SLP/late-unroll callbacks with actual ThreadSanitizer instrumentation, normal worker creation/join and injected partial setup failure with serial fallback; retain independent direct/native output and reproducible lifecycle evidence.

## Unreleased · December 28, 2026

- Exercise explicit SLP/unroll schedules with worker callbacks and serial refusal at binary64 vector-size and worker-limit boundaries; verify exact flags and output/dispatch evidence.

- Compare binary64 boundary arithmetic and square-root refusal across direct, serial graph and explicit worker kernels with an independent oracle and raw LLVM evidence.

- Fix golden test shell path expansion for checkout and output paths with spaces and literal percent characters ([BUG-021](BUGS.md)). Reuse existing fixtures in the filesystem-layout regression.
- Include the editable parallel sample and expected output in explicitly enabled parallel-runtime installations; verify relocated default and opt-in package inventories and edited numerical results. Ordinary installations remain serial by default.

## Unreleased · December 27, 2026

- Refresh the working technical report with pinned current correctness,
  fuzzing, local workflow, pass measurements and unresolved release gaps.

- Count fixed defect references correctly when the regression path is a
  Markdown link; count each documented incident at most once.

- Add focused range-bound frontend mutation seeds and archive a completed
  sanitizer-instrumented campaign with exact seed and corpus replay evidence.

- Check ordered, snapshotted counted-range bounds against the accepted
  compiler and all six current scalar routes, including signed endpoints and
  trapping endpoints.

- Resolve an explicit bare relative AXIOM_AXC compiler path from the caller's
  directory, including a relocated installation.

- Expose the existing large-offset population variance example in the local
  viewer; inspect its typed loop and compare original and edited native results.

- Download exact edited `.ax` source locally from the playground and run the
  downloaded numerical example separately from the browser.

- Keep large LLVM and assembly output in the local scrollable inspection panel
  instead of expanding the desktop source editor and the entire page.

- Reveal off-screen diagnostic targets in the local editor, including long
  unwrapped lines and empty EOF after horizontal scrolling.

- Show the selected UTF-8 byte range for multibyte diagnostic targets in
  the local viewer. Verify exact EOF carets and unchanged compiler diagnostics.

## Unreleased · December 26, 2026

- Verify grouped-expression editing, exact diagnostic navigation and corrected
  LLVM inspection in the real local browser.

- Verify long grouped right operands, short-circuit evaluation, exact
  call order and trap locations across the direct and opt-in graph paths.

- Return bounded JSON errors for malformed local inspection HTTP framing
  and excessively long numeric fields. Retain historical browser provenance
  and verify recovery with loopback requests.

- Lower long left-associated binary expressions without recursively walking
  the left spine. Preserve source locations, operation order and short-circuit
  behavior in direct and experimental graph lowering.

## Unreleased · December 23, 2026

- Add an editable large-offset population variance example and its relocated
  install, exact rational oracle and independent C++ reference. Pin prior
  remark-evidence corpus to the original measured sources.

- Verify 64 KiB storage thresholds, zero initialization, recursive and
  forwarded array ownership, nested early returns, and zero-trip loops
  against exact native output and independent allocation event traces.

- Preserve literal percent signs in native temporary directories and output
  paths for all named artifact modes; retain exclusive creation, cleanup
  and existing permission constraints.

- Archive and verify a focused frontend sanitizer fuzz campaign on binary64
  boundary and malformed-exponent seeds, including same-binary corpus replay
  excluded from cumulative totals.

- Verify decimal-to-binary64 and integer conversion boundaries, signed-zero
  joins and nonfinite math across four optimization levels and six routes.

- Retain the prior group/other access ceiling when replacing an existing
  regular native executable, without changing linker-selected owner mode,
  new output mode or symlink replacement.
- Archive matched stencil profitability observations and exact proof/LLVM
  evidence, keeping the optional optimization policy unchanged.

## Unreleased · December 22, 2026

- Verify the optional initialization-store proof on complete one-dimensional
  ping-pong stencils with independent per-cell answers, exact removed
  boundary store locations, preserved index checks and unchanged refusals.

- Report failed stdout writes for inspection dumps and version output,
  preserving ordinary text, silent checks and source diagnostics.

- Emit complete ELF objects to stdout instead of seeking the output
  descriptor; support pipes, append and positioned stdout while preserving
  named artifacts and stream-error diagnostics.

- Correct stdout destination identity checks when a literal dash filename
  aliases the input; named input aliases and stream write errors remain
  protected.

- Diagnose directories and unread FIFOs passed as raw source input without
  blocking; preserve ordinary source symlinks and handle long files.

- Preserve named LLVM IR, assembly and object artifacts on write failure;
  use exclusive sibling files, replace output symlinks as paths, preserve
  private access bits, and reject special destinations without blocking.

- Harden the optional initialization-store proof against signed integer wrap,
  trapping remainder and bounded expression evaluation. Verify complete native
  output, exact trap diagnostics and untouched graphs on refusal.

## Unreleased · December 21, 2026

- Explore initialization-store legality with a sanitizer-instrumented
  independent bit-level oracle, archive/replay the corpus, and validate
  longer-repeat timing controls with all adverse observations retained.

- Expose the explicit array initialization-store proof in the quick-start
  graph and native commands; include an editable numerical calibration
  regression with retained bounds checks.

- Stress the restricted local-array proof with seeded numerical counterexamples and compare exact matched flag-off/on native binaries using balanced paired timings.

- Add an opt-in graph pass for provably redundant local rank-one array stores immediately after a narrow counted initialization loop. Preserve index checks and operand effects; compare accepted and experimental paths.

- Isolate same-value initialization stores in the short SAXPY regression, comparing five native routes with full numerical oracles and preserving static code-shape evidence.

- Expose source-located optimization remarks through the quick-start IR and assembly launcher without changing emitted artifacts.

- Compare physical storage and active padding on the same logical SAXPY length with interleaved native samples and complete numerical oracles. Preserve negative results and keep SLP opt-in.

- Trace the short SAXPY regression using source-located vectorization remarks and exact replay of previously timed native binaries.

- Expose source-located LLVM remarks in the inspection-only playground, with navigable real anchors and non-navigable missing locations.

- Locate LLVM vectorization diagnostics in the original Axiom source, preserving emitted artifacts and explicitly reporting unavailable locations.

- Compare constant and runtime-dependent SAXPY initialization on seven existing workload shapes, with strict C++, full output checks and captured LLVM code shape.

- Preserve existing native executables after failed links by staging output before replacement; isolate and test real linker failures.

- Add precision-sensitive stencil differential checks and matched dot-product and stencil benchmark cohorts, with independent numerical oracles.

## Unreleased · December 19, 2026

- Expose explicit LLVM SLP and the rectangular matrix-vector example in the local inspection-only playground.

- Check rectangular matrix-vector evaluation order, separate multiply/add rounding, signed zero, infinities and NaNs on direct and opt-in graph paths.

- Add an editable, installable rectangular matrix-vector example and nine matched matrix-vector workloads comparing loop order and explicit SLP.

- Add graph-only opt-in LLVM SLP vectorization at O2/O3, with separate loop-schedule controls, numerical differential checks and paired evidence.

- Compare automatic-duration C++ array objects against vector storage and retain executable code-size evidence for the existing boundary workloads.

- Expose explicit LLVM unroll scheduling in the local inspection viewer, with invalid combinations disabled and no native execution endpoint.

- Add opt-in LLVM loop scheduling for controlled numerical comparisons; preserve default code generation and report regressions alongside improvements.

- Add matched repeated SAXPY boundary measurements across four languages, checked and unchecked native paths, and full-output replay against the accepted compiler and an independent oracle.

## Unreleased · December 18, 2026

- Compare [generated independent and dependent kernels](DEVELOPMENT.md#generated-native-parallel-differential) across five native modes, including exact signed zeros and checked index diagnostics.

- Add the [local compiler playground](PLAYGROUND.md): editable examples, actual typed IR and control-flow edges, source-mapped instructions and errors, scalar-pass inspection, and LLVM IR/assembly. Native execution stays outside the viewer.

- Add explicit [native parallel lowering](IR.md#running-independent-kernels-with-an-explicit-worker-count) for narrowly proven independent loops, with bounded reusable teams, serial fallback, instrumented callback checks and measured requested-worker comparisons.

- Inspect [independent loop candidates](IR.md#inspecting-independent-loops) and conservative serial rejection reasons without generating parallel code.

- Measure [explicit matrix tiling and full-width inner loops](../metrics/RESULTS.md#explicit-matrix-tiling-experiment), preserving arithmetic order and adverse timings.
- Add a separate [bounded synchronous worker team](DESIGN.md#bounded-worker-team-prototype) with serial fallback, race checks, and lifetime constraints.
- Compare [creation, cold and reused numerical dispatch](../metrics/RESULTS.md#creation-and-reused-numerical-dispatch) outside the compiler. Record all requested worker counts, including regressions.

## Unreleased · December 17, 2026

- Experimental graph support for fixed-shape array references, ordered bounds checks and verified local ownership.


- Support [scalar procedures and discarded expressions](IR.md#procedures-and-discarded-values) without dropping returns, traps or effects.
- Support [scalar math built-ins and the clock](IR.md#working-with-scalar-math) using the same LLVM operations as direct lowering.
- Limit retained constant facts to values that may be used across block boundaries; verify preservation of loop snapshots.
- Compile [scalar calls and recursion](IR.md#calling-another-scalar-function) in the opt-in graph with program-level signature verification.
- Add opt-in scalar constant propagation across branches and loops, with independent native and graph comparisons.
- Compare bounded generated integer and Boolean executions before and after both scalar passes; keep native verification separate.

## Unreleased · December 16, 2026

- Check [generated control flow](DEVELOPMENT.md#generated-control-flow) with a forward search independent of the liveness worklist.
- Validate [scalar comparisons and timing records](../metrics/RESULTS.md#experimental-scalar-graphs) during report replay.
- Remove [unread scalar writes](IR.md#comparing-dead-stores) with the optional `--ir-dse` pass while preserving traps and printed output.
- Inspect [live scalar slots](IR.md#inspecting-live-scalar-slots) across branches and loops with `./axiom live`.
- Compile [nested scalar loops](IR.md#following-nested-loops) with checked back edges. Compare both native paths with the accepted reference.
- Track [mutable scalar bindings](IR.md#following-a-mutable-binding) across branches and preserve earlier reads.
- Inspect typed operations with `./axiom graph` and select the graph for `run`, `ir` and `asm` with `--via-ir`.
- Run an [editable running mean](IR.md#updating-a-running-mean) and print scalar values through either native path.
- Compile [forward scalar graphs](IR.md#running-the-graph) with `--via-ir` and compare their native results and traps with direct lowering.
- Compare [generated Boolean programs](DEVELOPMENT.md#generated-boolean-programs) with their verified control-flow graphs under sanitizers.
- Inspect [nested conditionals and early returns](IR.md#following-an-early-return) in the experimental dump.
- Show [short-circuit control flow](IR.md#following-a-short-circuit) in typed dumps and verify definitions on every incoming path.
- Check [typed comparisons](IR.md#reading-comparisons) against LLVM predicates and native behavior with NaN.
- Inspect [typed scalar instructions](IR.md) with the experimental `--dump-ir` option.
- Pin the [verified reference compiler](ACCEPTANCE.md) and validate build records during report replay.
- Refresh the numerical comparison after the native CPU fix and [compare generated executables](../bench/README.md#measured-revisions) across the driver change.
- Reject empty output paths before the compiler can overwrite an existing executable or object ([BUG-004](BUGS.md)).
- Preserve [distinct fuzz campaigns](DEVELOPMENT.md#fuzz-evidence) and check decimal boundaries under ASan and UBSan.
- Keep cached checks silent and verify [the minimal Ubuntu installation](DEVELOPMENT.md#minimal-ubuntu-installation-check).
- Validate benchmark flags, samples and exit statuses before replacing [benchmark tables](../bench/README.md#validating-saved-trials).
- Added a [local installation](../README.md#install-locally-optional) of the compiler, matching runtime and line-fit example.
- Added [optimizer and runtime boundary tests](STATUS.md#hardening-and-next-objective) and mapped the [v1.0 release checks](ACCEPTANCE.md) to evidence.
- Fixed a [decimal integer boundary error](BUGS.md) for the minimum i64 written with leading zeros.
- Made line inventories deterministic and preserved the last successful scan on failure. Added a [clean report comparison](DEVELOPMENT.md#reproducing-the-reports).
- Fixed [native code generation on virtual CPUs](BUGS.md) that expose a processor model with a restricted instruction set.
- Added the `./axiom` launcher for running and inspecting local programs, an editable [linear regression example](../examples/fit.ax) and a [problem report form](../.github/ISSUE_TEMPLATE/problem.yml).
- Added a [12-week engineering plan](ROADMAP.md) with evidence requirements for v1.0 and subsequent compiler experiments.
- Separated the [compiler specification](SPEC.md) from the [development guide](DEVELOPMENT.md), including a reproducible example of the ordered reduction regression.
- Added a C++20 compiler for the [Axiom grammar](GRAMMAR.md), with source diagnostics, scoped types, fixed-shape arrays, native linking and a C runtime.
- Added integer and Boolean folding, dead-code elimination, alias reasoning, LLVM optimization levels and diagnostic switches.
- Fixed a floating-point reduction miscompile. The [defect register](BUGS.md) links its regression test.
- Added compiler tests, sanitizer builds, Clang and GCC CI, coverage, static analysis, differential comparisons, fuzzing and numerical benchmarks.
- Investigated page faults during timed matrix and stencil operations. Prepared the output buffers before timing to match the reference. Retained the initial native measurements and a separate diagnostic for reproducing the effect.
