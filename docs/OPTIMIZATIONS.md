# Optimization ownership

|Work|Owner|How to inspect it|
|---|---|---|
|Integer and Boolean folding|Handwritten in [opt.cpp](../src/opt/opt.cpp)|Compare --dump-opt with --fold and --no-fold.|
|Dead-code elimination|Handwritten in [opt.cpp](../src/opt/opt.cpp)|Compare --dce with --no-dce on unused bindings, returns and constant branches.|
|Scalar constant propagation|Handwritten in [constants.cpp](../src/ir/constants.cpp)|Compare `--dump-ir` with and without `--ir-cprop`. Use `--via-ir` for native code. See the [experiment](../bench/README.md#cross-block-constant-comparison).|
|Scalar dead store elimination|Handwritten in [liveness.cpp](../src/ir/liveness.cpp)|Compare `--dump-ir` with and without `--ir-dse`. Native use requires `--via-ir`. See the [experiment](../bench/README.md#scalar-dead-store-comparison).|
|Redundant local initialization stores|Handwritten in [array_rse.cpp](../src/ir/array_rse.cpp)|Compare graph inspection with and without `--ir-array-rse`. Native use requires `--via-ir`; parallel-worker composition is rejected. [Proof and repeat controls](../metrics/RESULTS.md#initialization-proof-repeat-length-sensitivity).|
|Array alias reasoning|Handwritten in [lower.cpp](../src/irgen/lower.cpp)|Inspect parameter attributes with --emit-llvm and the [alias test](../tests/lit/irgen/noalias.ax).|
|Bounds checks|Handwritten in [lower.cpp](../src/irgen/lower.cpp)|Compare the checked IR with --unchecked at O2 or O3.|
|Loop hints|Handwritten in [lower.cpp](../src/irgen/lower.cpp)|The compiler can attach vectorization metadata to counted loops that store per index.|
|Inlining, scalar promotion, vectorization, instruction combining and related passes|LLVM-configured in [pipeline.cpp](../src/backend/pipeline.cpp)|Use --remarks and --emit-llvm at O1 through O3. The optimization level controls which LLVM passes run.|
|Explicit SLP and unroll schedules|LLVM-configured in [pipeline.cpp](../src/backend/pipeline.cpp)|Compare `--ir-slp` at O2/O3 and `--ir-unroll=none` or `late` on the optimized graph route; serial `late-clean` at O2/O3 appends non-speculative LLVM LICM, MemorySSA EarlyCSE, DSE and InstCombine. [Cleanup study](../metrics/RESULTS.md#opt-in-post-unroll-cleanup). [SLP study](../metrics/RESULTS.md#explicit-llvm-slp-comparison).|
|Instruction selection, scheduling and register allocation|LLVM-configured in [backend.cpp](../src/backend/backend.cpp)|Compare --emit-asm with the default target, -mavx2 and -march=native.|

## Correctness limits

The handwritten folder uses unsigned intermediates for wrapping integer arithmetic. It retains potentially trapping divisions. Multiplication by zero can discard an operand only when evaluating it has no visible effect. Dead-code elimination keeps calls, array reads and potentially trapping expressions. It also removes unreachable statements after guaranteed returns.

The alias proof is conservative. Repeated array IDs at one call or a pair of forwarded array parameters can invalidate the proof for a callee. The compiler then omits the noalias promise. See the [runtime alias test](../tests/lit/run/alias.ax).

LLVM makes the final vectorization decision. The compiler does not request reassociation of floating-point reductions. The [cancellation regression](../tests/lit/regress/bug001.ax) protects evaluation order. Some reductions remain scalar. The [results](../metrics/RESULTS.md) use a no-inline probe to identify the hot loop separately from setup and checksumming. Timed builds allow inlining.

The benchmark prepares output pages before the kernel timer. That change makes the timing protocol consistent across languages. It does not change generated code for an existing input program.

The experimental graph now applies its own verified-reference alias proof during
lowering. It uses explicit local/borrowed ownership and conservative call-site
reasoning, not LLVM alias analysis, to decide whether to attach parameter
attributes. LLVM still decides whether to vectorize, including the vector
width and any runtime overlap checks. The graph adds no forced-loop hints.
The [paired timings](../metrics/RESULTS.md#paired-alias-proof-runtime) and
[hot kernel evidence](../metrics/RESULTS.md#hot-kernel-code-generation)
preserve both improvements and regressions. The accepted path remains unchanged.

The restricted initialization-store proof is an Axiom graph transformation,
not an LLVM memory optimization. Its verifier and proof remove only an
identical-value store following a canonical nonempty constant initialization
loop in owned rank-one storage; the checked index and scalar computations
remain. Unknown writes and differing signed-zero values are conservative
counterexamples. LLVM may then emit a different vector shape when the
explicit SLP policy is selected. The [matched repeat controls](../metrics/RESULTS.md#initialization-proof-repeat-length-sensitivity)
separate the Axiom store removal from the LLVM vectorization decision and
retain both improved and adverse measurements. Neither is automatically
enabled by these results.
