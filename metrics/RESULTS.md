# Axiom verification results

**12 of 12 cases** met the 1.3× C++ kernel time target. The median of the per-case ratios was 0.940×. See the [measured revisions](../bench/README.md#measured-revisions), [full statistics](BENCHMARKS.md) and [raw trials](trials).

## Kernel timings

Medians in milliseconds. O3 keeps bounds checks. The last two comparisons use unchecked O3. Process times, dispersion, NumPy and GFLOP/s are included in the full statistics.

|Kernel|Extent|O0|O2|O3|O0 / O3|O3 unchecked|C++|Axiom / C++|Python / Axiom|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|matmul|128|8.3377|0.1727|0.1873|44.52×|0.1588|0.3180|0.499×|480.7×|
|matmul|256|69.1205|1.5612|1.3636|50.69×|1.3765|2.3087|0.596×|447.9×|
|matmul|512|543.3470|16.0230|15.4560|35.15×|18.7271|23.7626|0.788×|312.1×|
|matmul|1,024|4512.9875|162.5067|157.6458|28.63×|189.4177|168.1228|1.127×|264.0×|
|dot|1,000,000|6.3100|0.8523|0.8619|7.32×|0.8422|1.1440|0.736×|45.3×|
|dot|10,000,000|61.9955|9.3878|9.1373|6.78×|9.2762|11.6323|0.797×|37.8×|
|saxpy|1,000,000|2.5016|0.4174|0.3507|7.13×|0.3755|0.3456|1.086×|110.9×|
|saxpy|10,000,000|26.1024|7.7034|7.6024|3.43×|7.4831|7.1093|1.053×|57.7×|
|sum|10,000,000|60.8141|8.6495|9.6353|6.31×|9.3767|8.7088|1.077×|14.8×|
|max|10,000,000|66.1618|11.4306|11.7195|5.65×|11.5492|11.5118|1.003×|10.5×|
|stencil|512|20.5183|0.9797|0.8892|23.08×|0.8904|0.9952|0.895×|254.7×|
|stencil|1,024|75.9419|4.9122|5.3665|14.15×|4.9928|5.0648|0.986×|207.2×|

### Output storage and the timer

The initial trials used implicitly zeroed output. The current trials explicitly prepare the matrix and stencil outputs before timing. These measurements also span different compiler revisions and system loads, so they cannot isolate the effect of initialization. [Original paired comparison](https://github.com/rasulshair/Axiom/blob/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/RESULTS.md#output-storage-and-the-timer) · [Initial trials](initial) · [Separate page fault measurements](first-touch.json)

|Case|Initial Axiom ms|Initial C++ ms|Initial ratio|Pre-filled Axiom ms|Pre-filled C++ ms|Pre-filled ratio|
|---|---:|---:|---:|---:|---:|---:|
|matmul-128|0.2209|0.3182|0.694×|0.1588|0.3180|0.499×|
|matmul-256|1.7529|3.1173|0.562×|1.3765|2.3087|0.596×|
|matmul-512|15.8853|24.8244|0.640×|18.7271|23.7626|0.788×|
|matmul-1024|204.5136|192.1796|1.064×|189.4177|168.1228|1.127×|
|stencil-512|1.6204|0.9939|1.630×|0.8904|0.9952|0.895×|
|stencil-1024|9.8619|6.9930|1.410×|4.9928|5.0648|0.986×|

## Builds and tests

The [recorded configurations](verification/matrix.json) each passed 113 CTest entries. The release configuration ran 371 checks. Example and differential checks include multiple flag combinations and do not count distinct programs.

|Group|Checks|
|---|---:|
|unit|86|
|lit|41|
|negative|86|
|differential|65|
|graph_differential|65|
|examples|21|
|driver|1|
|inventory|1|
|version|1|
|install_local|1|
|trials|1|
|campaigns|1|
|ir_constants|1|

Coverage of src/ reached 96.49% of lines and 92.91% of branches. Clang-tidy reported 0 actionable project diagnostics across 14 translation units. The progress log includes suppressed header diagnostics.

[Tests](verification) · [Coverage](coverage.txt) · [Static analysis](analysis.json)

The sanitizer matrix completed without an ASan or UBSan report. Check the [recorded options](verification/matrix.json) for local settings. Leak detection was disabled for the original local sandbox. Hosted CI uses its own settings.

## Fuzz campaigns

|Target|Log|Seconds|CPU seconds|Executions|Saved files|Exit|
|---|---|---:|---:|---:|---:|---:|
|[lexer](fuzz-lexer.json)|[gzip](fuzz-lexer.log.gz)|601.1|599.7|7,431,358|367|0|
|[parser](fuzz-parser.json)|[gzip](fuzz-parser.log.gz)|1801.1|1795.8|4,332,677|1347|0|
|[frontend](fuzz-frontend.json)|[gzip](fuzz-frontend.log.gz)|901.1|899.3|3,376,496|1553|0|
|[array-20261217T112106Z](fuzz-array-20261217T112106Z.json)|[gzip](fuzz-array-20261217T112106Z.log.gz)|901.4|898.1|253,106|813|0|
|[execute-20261217T102844Z](fuzz-execute-20261217T102844Z.json)|[gzip](fuzz-execute-20261217T102844Z.log.gz)|601.1|599.4|228,124|745|0|
|[execute-20261217T105050Z](fuzz-execute-20261217T105050Z.json)|[gzip](fuzz-execute-20261217T105050Z.log.gz)|601.1|598.6|206,577|770|0|
|[flow-20261216T115912Z](fuzz-flow-20261216T115912Z.json)|[gzip](fuzz-flow-20261216T115912Z.log.gz)|601.1|599.2|169,667|467|0|
|[frontend-20261216](fuzz-frontend-20261216.json)|[gzip](fuzz-frontend-20261216.log.gz)|601.1|598.1|2,694,625|1453|0|
|[logic-20261216T111813Z](fuzz-logic-20261216T111813Z.json)|[gzip](fuzz-logic-20261216T111813Z.log.gz)|601.1|598.7|831,947|320|0|

19,524,577 executions in approximately 1.996 CPU-hours. Source inputs accounted for 17,835,156 executions, [generated Boolean programs](../docs/DEVELOPMENT.md#generated-boolean-programs) for 831,947, [generated control flow](../docs/DEVELOPMENT.md#generated-control-flow) for 169,667, [bounded graph execution](../docs/DEVELOPMENT.md#bounded-graph-execution) for 434,701, and [generated array programs](../docs/DEVELOPMENT.md#generated-array-programs) for 253,106. Execution counts include repeated inputs. Unique crash artifacts recorded across the campaigns numbered 0. Each archived log covers the compiler at that milestone. The metadata records any reconstruction of rounded measurements. Saved files count the corpus on disk at exit, which can differ from the live queue.

The [saved array corpus](verification/array-corpus.tar.gz) contains 813 files. The [replay log](verification/array-corpus-replay.log.gz) records 814 executions with the current graph frontend and sanitizer-instrumented interpreter. Those replay executions are deliberately excluded from the campaign total. [Replay provenance](verification/array-corpus-replay.json).


The [defect register](../docs/BUGS.md) contains 5 confirmed compiler defect(s) and 5 regression test(s) for fixes. [Breakdown by discovery method, phase and severity](bugs.json).

## Code inventory

3,537 C++ code lines across src/ and include/. Tests have 5125 lines recognized by tokei and 623 additional Axiom lines. The frontend has 17 AST node kinds, 6 token categories and 84 distinct diagnostic string prefixes. [Inventory](inventory.json) · [File statistics](loc.json)

|Component|Code lines|
|---|---:|
|bench|1829|
|include|233|
|playground|551|
|runtime|200|
|scripts|2699|
|src/ast|36|
|src/backend|230|
|src/diag|21|
|src/driver|225|
|src/ir|1245|
|src/irgen|748|
|src/lexer|86|
|src/opt|153|
|src/parser|271|
|src/sema|289|
|tests|5125|

## Compilation

On 100,000 generated lines the median sum of the lexer, parser and type checker times yielded 857,918 lines per second. Wall times for compilation include process launch and linking, with one invocation at each level.

LLVM reported vectorization for 8/12 hot loops (66.7%) in the no-inline probe. Inlining is enabled in timed builds. A dash indicates no successful loop vectorization remark for the kernel. [Phase data, widths and remarks](ir.json)

|Case|O0 ms|O2 ms|O0 bytes|O2 bytes|Double lanes|
|---|---:|---:|---:|---:|---:|
|matmul-128|40.80|88.45|16808|20896|8|
|matmul-256|38.49|115.76|16808|20896|8|
|matmul-512|41.32|99.24|16808|24992|8|
|matmul-1024|34.71|89.43|16808|20896|8|
|dot-1000000|33.49|104.32|16808|24944|—|
|dot-10000000|34.17|166.97|16808|24944|—|
|saxpy-1000000|44.02|159.25|16808|24944|8|
|saxpy-10000000|40.50|149.05|16816|29040|8|
|sum-10000000|35.59|74.13|16808|20848|—|
|max-10000000|32.44|66.03|16808|20848|—|
|stencil-512|32.26|147.21|16808|33184|8|
|stencil-1024|38.99|119.11|16808|29088|8|

## Handwritten passes

Folding reduced instruction counts by 3.48% on average before LLVM optimization. DCE removed a further 3.64% relative to the folded programs. Both values are arithmetic means of per-program reductions and include test inputs. Code size and runtime are measured separately.

|Input|Raw IR|Folded|Reduction|After DCE|Reduction|
|---|---:|---:|---:|---:|---:|
|examples/branches.ax|53|44|16.98%|44|0.00%|
|examples/dot.ax|60|60|0.00%|60|0.00%|
|examples/factorial.ax|19|19|0.00%|19|0.00%|
|examples/fit.ax|126|126|0.00%|126|0.00%|
|examples/matmul.ax|169|169|0.00%|169|0.00%|
|tests/lit/opt/effects.ax|14|13|7.14%|13|0.00%|
|tests/lit/opt/fold.ax|15|11|26.67%|5|54.55%|
|tests/lit/opt/trap.ax|16|16|0.00%|16|0.00%|
|tests/lit/opt/vector.ax|85|85|0.00%|85|0.00%|
|bench/kernels/dot.ax|101|101|0.00%|101|0.00%|
|bench/kernels/matmul.ax|264|264|0.00%|264|0.00%|
|bench/kernels/max.ax|73|73|0.00%|73|0.00%|
|bench/kernels/saxpy.ax|123|123|0.00%|123|0.00%|
|bench/kernels/stencil.ax|272|268|1.47%|268|0.00%|
|bench/kernels/sum.ax|73|73|0.00%|73|0.00%|

## Experimental scalar graphs

The [native comparison](verification/scalar-paths.jsonl) contains 112 observations of 14 distinct input hashes. Each input ran at O0 and O3 through the accepted reference, the direct backend and the graph with dead store elimination off and on. Replay checks each status and output against the expected answer. [Reproduction](../docs/DEVELOPMENT.md#comparing-native-scalar-paths)

Each column compares dead store elimination off → on. Times are medians across six invocations. The compiler measurements add no runtime benchmark cases. [Phase samples](verification/dead-stores.json) · [Method](../bench/README.md#scalar-dead-store-comparison)

|Input|Axiom instructions|LLVM O0|LLVM O2|O2 IR generation (µs)|
|---|---:|---:|---:|---:|
|[dead_store](../tests/lit/ir/dead_store.ax)|32 → 29|32 → 29|4 → 4|293.8 → 281.3|
|[liveness](../tests/lit/ir/liveness.ax)|40 → 39|44 → 43|2 → 2|281.1 → 301.5|
|[loops](../tests/lit/ir/loops.ax)|104 → 103|112 → 111|8 → 8|282.9 → 300.0|
|[state](../tests/lit/ir/state.ax)|48 → 48|48 → 48|6 → 6|294.3 → 336.0|

## Scalar constant propagation

The [native comparison](verification/constant-paths.jsonl) records 192 outcomes for 16 distinct input hashes, two levels and six routes. The routes use the accepted reference, direct lowering, or the scalar graph with each pass combination. Every output and trap must match the independently specified answer. These counts are separate from the earlier scalar comparisons; repeated routes do not count as distinct tests.

The [phase samples](verification/constant-phases.json) isolate scalar passes with AST folding and DCE disabled. O0 and O2 use identical initial graphs. Times are medians of six measured invocations. The table describes compiler work and LLVM instruction counts; it does not establish native runtime speedups.

|Input|Pass|Graph loads|Graph stores|LLVM O0 instructions|LLVM O2 instructions|O2 IR generation (µs)|
|---|---|---:|---:|---:|---:|---:|
|[constant_slots](../tests/lit/ir/constant_slots.ax)|off|2|3|24|4|225.8|
|[constant_slots](../tests/lit/ir/constant_slots.ax)|cprop|1|3|23|4|273.8|
|[constant_slots](../tests/lit/ir/constant_slots.ax)|dse|2|3|24|4|280.7|
|[constant_slots](../tests/lit/ir/constant_slots.ax)|both|1|1|21|4|246.4|
|[dead_store](../tests/lit/ir/dead_store.ax)|off|3|6|32|4|215.1|
|[dead_store](../tests/lit/ir/dead_store.ax)|cprop|1|6|30|4|264.9|
|[dead_store](../tests/lit/ir/dead_store.ax)|dse|3|3|29|4|269.3|
|[dead_store](../tests/lit/ir/dead_store.ax)|both|1|1|25|4|309.7|
|[loops](../tests/lit/ir/loops.ax)|off|13|8|112|8|279.0|
|[loops](../tests/lit/ir/loops.ax)|cprop|12|8|111|8|347.0|
|[loops](../tests/lit/ir/loops.ax)|dse|13|7|111|8|316.1|
|[loops](../tests/lit/ir/loops.ax)|both|12|7|110|8|356.7|
|[state](../tests/lit/ir/state.ax)|off|13|5|48|6|288.8|
|[state](../tests/lit/ir/state.ax)|cprop|8|5|43|6|286.9|
|[state](../tests/lit/ir/state.ax)|dse|13|5|48|6|264.0|
|[state](../tests/lit/ir/state.ax)|both|8|5|43|6|294.0|

## Scalar calls

The [call comparison](verification/call-paths.jsonl) records 72 outcomes for 6 distinct source hashes, two optimization levels and six routes. It checks forward and recursive calls, evaluation order, preserved effects, signed zero, NaN comparisons and trap locations. These are correctness results, not performance cases.

## Constant analysis scaling

The [scaling records](verification/constant-scale.json) compare dumps of generated sequential branches before and after filtering facts at block boundaries. Every optimized dump must be byte-identical across the two implementations. Times and peak resident set sizes are medians of five child processes pinned to one core; one warmup per setting is excluded. These are compiler measurements, not numerical runtime comparisons. Shared-host conditions limit generalization.

|Branches|Baseline cprop ms|Candidate cprop ms|No cprop ms|Baseline cprop KiB|Candidate cprop KiB|No cprop KiB|
|---:|---:|---:|---:|---:|---:|---:|
|100|11.24|9.90|9.28|50,028|48,880|48,748|
|300|32.17|13.45|12.45|59,828|49,148|49,104|
|600|104.44|19.95|15.64|92,400|50,152|49,960|
|1000|297.74|32.56|23.08|169,908|52,496|52,316|

## Scalar math built-ins

The [built-in comparison](verification/builtin-paths.jsonl) records 48 outcomes for 4 distinct input hashes, two levels and six routes. It checks scalar math, NaN handling, signed zero, trapping arguments and clock reads that must remain after dead-store elimination. Clock values are not compared or timed; the numerical example checks monotonic order. These are correctness results.

## Scalar procedures

The [procedure comparison](verification/procedure-paths.jsonl) records 60 outcomes for 5 distinct inputs, two levels and six routes. It checks implicit and explicit void returns, recursion, return expressions with effects, discarded trapping expressions and empty procedures. These are correctness results.

## Fixed-array graph comparison

The [array comparison](verification/array-paths.jsonl) records 96 outcomes for 8 distinct inputs, two levels and six routes. It covers numerical kernels, allocation lifetimes, aliases and ordered bounds traps. The separate positive unchecked checks are excluded from the recorded count. These are correctness results, not timings.

## Numerical runtime on the experimental graph

The [paired raw observations](verification/graph-runtime.jsonl.gz) use [6e5126c](https://github.com/rasulshair/Axiom/commit/6e5126c616adaa7ad6ab090ed7248bd0aa9848a5) and 7 measured rounds after one warmup per mode. The flags and input, compiler and binary digests are in the archive. The independent C++ checksum matched every native run. Ratios above 1 indicate a slower graph run. Checked and explicit unchecked results are kept separate. See the [protocol](../bench/README.md#experimental-graph-runtime-comparison). This shared-host experiment revisits the existing twelve benchmark cases and does not enlarge the case count. No pass is enabled by default.

|Kernel|Extent|C++ ms|Direct checked ms|Graph checked / direct|Both passes checked / direct|Direct unchecked ms|Graph unchecked / direct|Both passes unchecked / direct|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|matmul|128|0.3188|0.1582|2.497×|2.285×|0.1584|1.928×|2.058×|
|matmul|256|2.4336|1.4037|1.994×|1.719×|1.4737|1.643×|1.626×|
|matmul|512|19.2770|15.5352|1.285×|1.294×|17.0616|1.225×|1.170×|
|matmul|1,024|167.6927|167.8346|0.930×|0.957×|157.6667|0.990×|0.978×|
|dot|1,000,000|1.1334|0.8478|1.018×|1.005×|0.8574|1.007×|0.994×|
|dot|10,000,000|11.8348|9.3247|1.011×|1.010×|9.0867|1.030×|0.997×|
|saxpy|1,000,000|0.4725|0.4473|1.102×|1.127×|0.5422|0.850×|0.835×|
|saxpy|10,000,000|8.3150|8.4451|0.998×|0.968×|8.1668|1.062×|1.081×|
|sum|10,000,000|8.9631|8.7219|1.013×|1.016×|8.7479|1.002×|1.038×|
|max|10,000,000|11.3706|11.4730|1.013×|0.996×|11.3856|1.023×|1.021×|
|stencil|512|1.0052|0.9623|0.934×|0.992×|0.8913|0.999×|0.987×|
|stencil|1,024|6.2162|6.5904|0.858×|0.904×|6.0140|1.057×|1.000×|

## Verified graph array alias information

The [native observations](verification/alias-paths.jsonl) contain 24 outcomes from 2 input hashes, including repeated and recursively forwarded references. The graph emits LLVM noalias attributes only for closed-program callees whose statically present call sites prove disjoint array arguments. This is an Axiom analysis; LLVM performs the subsequent vectorization.

## Paired alias proof runtime

The [raw observations](verification/alias-runtime.jsonl.gz) compare compilers whose recorded source inventories differ only in graph lowering. The before compiler uses [e5a66d7](https://github.com/rasulshair/Axiom/commit/e5a66d711064d226115acddd9f4e60295384a439). All 300 measured processes and 60 warmups matched independent C++ checksums, revisiting the same twelve cases. Ratios above 1 are slower. Both beneficial and adverse changes are retained; these shared-host timings do not establish a universal speedup. [Method](../bench/README.md#paired-graph-alias-comparison).

|Kernel|Extent|Checked before ms|Checked after / before|Unchecked before ms|Unchecked after / before|
|---|---:|---:|---:|---:|---:|
|matmul|128|0.3800|0.497×|0.3380|0.548×|
|matmul|256|2.7343|0.549×|2.7119|0.528×|
|matmul|512|26.9242|0.614×|25.5038|0.840×|
|matmul|1,024|168.4466|1.073×|161.0527|1.165×|
|dot|1,000,000|0.8885|0.962×|0.9108|0.951×|
|dot|10,000,000|9.5512|1.000×|9.3214|1.021×|
|saxpy|1,000,000|0.6868|0.985×|0.9741|0.533×|
|saxpy|10,000,000|8.4300|1.106×|9.3269|0.985×|
|sum|10,000,000|11.2266|0.899×|10.4161|1.017×|
|max|10,000,000|12.0125|0.983×|11.9099|0.995×|
|stencil|512|0.9529|1.068×|0.9369|1.005×|
|stencil|1,024|9.7380|0.548×|4.8019|1.077×|

## Hot kernel code generation

The [recorded LLVM IR, remarks and assembly](verification/alias-codegen.json.gz) use the same compiler digests with inlining disabled for inspection, unlike the timed builds. The counts describe static instructions, not executed operations. LLVM selects the vector width; the compiler adds no forced vectorization hints on this path. A dash means no successful hot-loop vectorization remark. The ordered dot-product reduction remains scalar.

|Kernel|Bounds|Noalias params before → after|Pointer-order comparisons before → after|LLVM hot-loop width before → after|Packed FP arithmetic instructions before → after|
|---|---|---:|---:|---:|---:|
|matmul 128|checked|0 → 3|2 → 0|8 → 8|32 → 128|
|matmul 128|unchecked|0 → 3|2 → 0|8 → 8|32 → 128|
|dot 1,000,000|checked|0 → 2|0 → 0|— → —|0 → 0|
|dot 1,000,000|unchecked|0 → 2|0 → 0|— → —|0 → 0|
|saxpy 1,000,000|checked|0 → 2|2 → 0|8 → 8|80 → 80|
|saxpy 1,000,000|unchecked|0 → 2|2 → 0|8 → 8|80 → 80|
|stencil 512|checked|0 → 2|2 → 0|8 → 8|96 → 96|
|stencil 512|unchecked|0 → 2|2 → 0|8 → 8|96 → 96|

## SIMD boundaries and ordered reductions

The [native results and hot kernel evidence](verification/simd-paths.jsonl.gz) contain 80 outcomes from 10 distinct source extents and eight routes, including the [accepted reference compiler](https://github.com/rasulshair/Axiom/commit/d0daefdde1502682b19a494c4e697a227745a6b8). The independent model compares every printed element, rather than only a checksum. It checks short and partial-vector loops, odd matrix row strides, a partially updated row, overlapping and disjoint arrays with loop-carried dependencies, and cancellation-sensitive sums. The 65-column graph inspection verifies four-lane AVX2 LLVM remarks, 8-byte-aligned vector loads/stores, packed YMM instructions, conservative overlapping-reference attributes and a non-reassociated scalar sum. This is a code-generation and correctness test; no new runtime benchmark case or speedup is counted.

## Explicit matrix tiling experiment

The [raw paired samples](verification/tiling-runtime) use the compiler at [ab7d4e0](https://github.com/rasulshair/Axiom/commit/ab7d4e08e5207b39a27c9e05bc60cc21c2de5d7c). Each shape and tile configuration uses identical data and ordered additions on both source variants. The C++ i-j-k oracle and an independent periodic integer model agree with the binary64 output digest of every process; the separate [correctness suite](../tests/ir_tiling.py) records 140 [native comparisons](verification/tiling-correctness.log), including the accepted reference, and tests nonzero output initialization and cancellation-sensitive inputs. One warmup and eight paired observations per route and variant were recorded on a pinned core. Only kernel time is compared; printing every output element occurs outside that timer. Ratios above 1 are slower. These are source transformations, not Axiom compiler optimizations or a new timed C++ baseline. The original twelve-case baseline inventory is unchanged. [Method and replay](../bench/README.md#explicit-matrix-tiling).

|Extent|Tile|Route|Untiled kernel ms (median; min–max)|Tiled kernel ms (median; min–max)|Tiled / untiled|
|---:|---:|---|---:|---:|---:|
|128|16|direct-checked|0.1929; 0.1581–0.4537|0.3939; 0.3826–0.5445|2.042×|
|128|16|direct-unchecked|0.1717; 0.1582–0.2800|0.4153; 0.3726–0.9263|2.418×|
|128|16|graph-checked|0.1664; 0.1581–0.2137|0.3845; 0.3818–0.4357|2.310×|
|128|16|graph-unchecked|0.1586; 0.1577–0.1914|0.4033; 0.3711–0.4504|2.543×|
|128|32|direct-checked|0.1584; 0.1581–0.2514|0.4276; 0.3729–0.4578|2.701×|
|128|32|direct-unchecked|0.1585; 0.1579–0.2791|0.3794; 0.3651–0.4323|2.394×|
|128|32|graph-checked|0.1583; 0.1579–0.2243|0.3820; 0.3755–0.4562|2.413×|
|128|32|graph-unchecked|0.1618; 0.1579–0.2495|0.3702; 0.3668–0.4534|2.289×|
|130|32|direct-checked|0.2632; 0.2524–0.4494|0.4292; 0.4264–0.4889|1.631×|
|130|32|direct-unchecked|0.2532; 0.2514–2.2403|0.4666; 0.4268–0.5101|1.843×|
|130|32|graph-checked|0.2766; 0.2529–7.1567|0.4386; 0.4272–0.4645|1.586×|
|130|32|graph-unchecked|0.2631; 0.2525–0.3235|0.4347; 0.4270–0.7741|1.652×|
|256|32|direct-checked|1.3980; 1.3173–2.7887|3.4249; 3.2654–3.9888|2.450×|
|256|32|direct-unchecked|1.3548; 1.2646–1.7524|3.4226; 3.0824–3.8265|2.526×|
|256|32|graph-checked|1.4930; 1.3005–1.8976|3.3680; 3.2181–3.7208|2.256×|
|256|32|graph-unchecked|1.3852; 1.2546–1.6547|3.3396; 3.1816–3.7942|2.411×|
|259|32|direct-checked|1.5890; 1.3909–2.3811|5.6489; 5.4487–6.7734|3.555×|
|259|32|direct-unchecked|1.6219; 1.3606–1.7012|3.7941; 3.6477–4.4882|2.339×|
|259|32|graph-checked|1.5324; 1.3859–16.8214|5.8168; 5.2394–8.2931|3.796×|
|259|32|graph-unchecked|1.5148; 1.3951–1.7182|4.3659; 3.7720–6.0385|2.882×|
|512|32|direct-checked|17.5955; 16.7691–25.1913|31.9538; 29.6967–39.3905|1.816×|
|512|32|direct-unchecked|16.4949; 15.4144–18.4709|31.6882; 29.1894–32.6079|1.921×|
|512|32|graph-checked|15.7367; 14.8969–18.6972|32.1783; 29.4383–42.4669|2.045×|
|512|32|graph-unchecked|17.5487; 15.2564–19.8146|31.5944; 30.0860–36.0429|1.800×|
|515|64|direct-checked|15.4892; 13.8017–17.6832|29.2411; 27.4651–33.5673|1.888×|
|515|64|direct-unchecked|15.6489; 14.2666–17.6903|17.4164; 16.1791–20.5343|1.113×|
|515|64|graph-checked|16.0159; 13.9873–18.8982|30.0186; 27.8868–36.7962|1.874×|
|515|64|graph-unchecked|16.7316; 14.2792–19.6791|17.3909; 16.6727–19.2975|1.039×|

## Full-width inner loop experiment

The [follow-up records](verification/row-blocks-runtime) repeat the same compiler, data and graph flags while comparing untiled, three-axis and i/k-blocked kernels. The latter keeps the full-width inner j loop. All 70 [small native comparisons](verification/row-blocks-correctness.log) matched both independent arithmetic models, including the accepted reference. The timing experiment records six rotated measured samples and one warmup per mode. Every matrix output matched exactly. All ratios compare medians with the untiled mode on the same route. The smaller row/k ratios are not universal speedup claims; the adverse case remains. The baseline case count is unchanged.

|Extent|Tile|Route|Untiled ms|3-axis / untiled|Row/k / untiled|Row/k ms (min–max)|
|---:|---:|---|---:|---:|---:|---:|
|128|32|graph-checked|0.1661|2.845×|0.865×|0.1437 (0.1427–0.2125)|
|128|32|graph-unchecked|0.1593|2.754×|0.907×|0.1445 (0.1430–0.4305)|
|259|32|graph-checked|1.6262|3.957×|0.923×|1.5014 (1.3946–1.8416)|
|259|32|graph-unchecked|1.5410|2.993×|1.014×|1.5624 (1.3861–3.1211)|
|515|64|graph-checked|20.9195|1.503×|0.732×|15.3053 (14.4369–16.8399)|
|515|64|graph-unchecked|16.4316|1.135×|0.972×|15.9703 (13.8209–18.0552)|

### Hot-kernel code generation

The same records retain full LLVM remarks, emitted arithmetic mnemonic traces and full hot-function hashes. Widths describe successful LLVM loop-vectorization remarks; a dash means no successful remark. The instruction counts are static, not dynamic. FP reorder means LLVM reported a failed attempt to prove safe floating-point reordering; it is not a change to language semantics. At 128/32, the three-axis kernel has no packed add/multiply instructions, while full-width j has eight-lane remarks and packed arithmetic. This observation does not independently establish cache misses or a general profitability model. [Method](../bench/README.md#keeping-the-full-width-inner-loop).

|Extent|Tile|Route|Variant|LLVM vector widths|Packed add/mul|Scalar add/mul|FP reorder remark|
|---:|---:|---|---|---:|---:|---:|---|
|128|32|graph-checked|untiled|8|128|0|no|
|128|32|graph-checked|three-axis|—|0|256|yes|
|128|32|graph-checked|row-k|8|512|0|no|
|128|32|graph-unchecked|untiled|8|128|0|no|
|128|32|graph-unchecked|three-axis|—|0|256|yes|
|128|32|graph-unchecked|row-k|8|512|0|no|
|259|32|graph-checked|untiled|8|128|12|no|
|259|32|graph-checked|three-axis|8|72|18|no|
|259|32|graph-checked|row-k|8|1216|114|no|
|259|32|graph-unchecked|untiled|8|128|12|no|
|259|32|graph-unchecked|three-axis|—|0|2722|yes|
|259|32|graph-unchecked|row-k|8|1216|114|no|
|515|64|graph-checked|untiled|8|128|6|no|
|515|64|graph-checked|three-axis|8|72|18|no|
|515|64|graph-checked|row-k|8|1408|66|no|
|515|64|graph-unchecked|untiled|8|128|6|no|
|515|64|graph-unchecked|three-axis|8|1152|162|yes|
|515|64|graph-unchecked|row-k|8|1408|66|no|

## Bounded runtime prototype

The separate C11 worker-team library was initially tested without compiler integration. The [standalone verification record](verification/parallel-runtime.json) pins the source and test hashes, build flags and outcomes of Clang ASan/UBSan, GCC release, Clang TSan and instrumented coverage runs. The [runtime tests](../tests/parallel_runtime.c) cover exact range partitioning, overlapping and reentrant dispatch, repeated reuse, independent teams, overflow-sized ranges and injected setup failures. The worker count includes the caller. Unsuccessful setup rolls back and selects serial execution before any callback executes.

|Runtime-only coverage|Covered|Total|Percent|
|---|---:|---:|---:|
|lines|132|134|98.51%|
|branches|54|56|96.43%|

Coverage is measured only for the standalone runtime translation unit and is not combined with compiler coverage. ASan leak detection was disabled locally; TSan did not report a race in the exercised workloads. This is not proof of a parallelizing compiler, general thread safety or improved numerical performance. [Design and constraints](../docs/DESIGN.md#bounded-worker-team-prototype).

### Creation and reused numerical dispatch

A [standalone C benchmark](../bench/cpp/parallel_dispatch.c) uses the runtime at [f2ff019](https://github.com/rasulshair/Axiom/commit/f2ff0195441f87bfca547a0248dcbed2a61d14ed). Each callback writes one disjoint interval of a fixed input pair, computing a[i]+2*b[i] without reassociation or reduction. All outputs are checked outside each timer, and overwritten with a sentinel before the next dispatch. The pinned [raw records](verification/parallel-dispatch.jsonl) include creation, first dispatch, five reused dispatches and teardown in every process, plus host, flags, source and binary hashes. Four rotated process rounds were recorded with one, two, four and eight workers on the same eight-logical-CPU mask. Creation does not include waiting for each worker to start; the first dispatch may include that delay. Ratios compare the median reused dispatch with serial on the same extent, including synchronization. Small ranges regress sharply; the million-element case benefits from reuse on this host, with substantial dispersion and no monotonic benefit from eight workers. No Axiom compiler kernel was parallelized in this standalone experiment and these are not additional multi-language benchmark cases. A separate [TSan smoke run](verification/parallel-dispatch-tsan.json) passed the nine small full-output cases and eight invalid arguments with no race diagnostics. [Reproduce](../bench/README.md#bounded-runtime-dispatch).

|Extent|Workers|Create μs|First dispatch μs|Reused μs (min–max)|Reused / serial|Destroy μs|
|---:|---:|---:|---:|---:|---:|---:|
|1,024|1|0.060|0.310|0.200 (0.190–0.221)|1.000×|0.045|
|1,024|2|38.677|57.069|18.002 (13.019–88.671)|90.007×|28.892|
|1,024|4|92.050|54.406|36.989 (28.031–160.447)|184.947×|177.489|
|1,024|8|302.106|137.983|107.599 (67.239–327.343)|537.995×|628.432|
|1,000,000|1|0.070|1031.111|729.687 (576.651–1101.836)|1.000×|0.040|
|1,000,000|2|94.655|712.481|457.270 (335.314–1287.680)|0.627×|85.066|
|1,000,000|4|209.549|555.669|318.240 (158.164–839.608)|0.436×|120.032|
|1,000,000|8|328.174|655.264|411.322 (213.605–1297.214)|0.564×|574.117|

## Read-only independent-loop legality analysis

The [typed-graph analysis](../src/ir/parallel.cpp) identifies narrow canonical constant-bounded loops without changing the graph or emitting a parallel callback. It requires a single body block, exact induction indices, disjoint read/write references and a small nontrapping arithmetic subset. Unproved aliases, recurrences, observable effects, unsupported control flow and loop-defined SSA values escaping the loop are rejected. The [unit tests](../tests/unit/parallel.cpp) include verified graph counterexamples, and the [CLI test](../tests/parallel_proof.py) exercises inspection and serial native outputs. [Fresh quick-start output](verification/parallel-proof-quickstart.log) records the editable example.

|Analysis source coverage|Covered|Total|Percent|
|---|---:|---:|---:|
|lines|202|211|95.73%|
|branches|188|226|83.19%|

Coverage is included in the compiler-wide scope, not the separate runtime figure. The inspector does not select workers or imply that a candidate is fast. [Design](../docs/DESIGN.md#read-only-independent-loop-legality-analysis).

## Opt-in compiled independent kernels

The [native lowering](../src/irgen/lower.cpp) outlines only an exact verified candidate when explicitly requested through the graph path. Worker count one retains the ordinary serial graph. The caller owns a single synchronous team and passes it through internal calls; the default compiler path is unchanged. In the [compiled kernel experiment](../bench/measure_compiled_parallel.py), the source computes out[i]=a[i]+2*b[i] with the same optimization flags and inputs for every requested worker count. Source timing excludes allocation, initialization, team setup, output verification and teardown; first dispatch can include workers waking. Four rotated rounds, each with one first and five reused calls, compare requested counts on the same pinned CPU mask. Every call checks every output, the final full vector must match an independent periodic oracle, and raw stdout hashes are replayed from those expected bytes plus actual saved timing lines. The runtime can silently fall back to serial after setup failure; actual worker count was not instrumented in this compiled experiment. Ratios are therefore for requested counts, not a guarantee of concurrency. The observed small-range overhead and nonmonotonic large-range results do not justify an automatic threshold or a general speedup.
[Raw records](verification/compiled-parallel.jsonl); [method](../bench/README.md#compiled-parallel-kernels).

|Extent|Requested workers|First dispatch μs|Reused μs (min–max)|Reused / serial|
|---:|---:|---:|---:|---:|
|1,024|1|0.346|0.225 (0.210–0.281)|1.000×|
|1,024|2|48.401|18.362 (12.899–61.330)|81.428×|
|1,024|4|56.868|36.179 (23.896–260.935)|160.437×|
|1,024|8|66.828|63.644 (39.749–309.757)|282.235×|
|1,000,000|1|852.803|713.578 (546.596–1264.365)|1.000×|
|1,000,000|2|539.011|339.366 (289.978–482.672)|0.476×|
|1,000,000|4|524.774|299.827 (189.820–1737.533)|0.420×|
|1,000,000|8|761.478|342.435 (188.288–473.959)|0.480×|

A separate [race verification](verification/compiled-parallel-race) marked all emitted function definitions for Clang ThreadSanitizer, confirmed memory-access instrumentation within the outlined callback, then compiled and executed 4 cases with 24,836 element outputs checked exactly. No sanitizer diagnostics were recorded. This verifies those instrumented workloads, not general race freedom or a production-build sanitizer claim. No additional comparable multi-language cases are counted. [Design](../docs/DESIGN.md#explicit-native-parallel-lowering).

## Local compiler inspection workflow

The [browser record](verification/playground-browser.json) pins exact viewer/test sources, the local compiler binary and Chromium 156.0.8078.149. The [raw browser output](verification/playground-browser.log) confirms real CFG edges and rendered arrows, instruction and diagnostic locations, edited source, before/after scalar passes, both LLVM routes, assembly, recovery and a 390 px viewport. No external requests or page errors were observed. The [HTTP and compiler adapter tests](../tests/playground.py) also verify the loopback Host/Origin/session boundary, bounded process output and time, and rejection of execution requests. This is a local technical workflow test, not independent adoption, a performance metric or a security audit. Compiler coverage excludes the separate Python/JS viewer. The [updated browser record](verification/playground-unroll-browser.json), Chromium 156.0.8078.149, rechecks the established workflow and exact default, late-unroll LLVM IR and disabled-ordinary assembly against the local compiler adapter. Incompatible modes reset the opt-in policy; stale output is cleared. The same local network/viewport and page-error checks passed. [Reproduce](../docs/PLAYGROUND.md).

## Generated native parallel differential checks

The [deterministic generator](../tests/parallel_generated.py) executed 56 distinct source programs in 5 native modes (direct O3, serial graph, requested-four-worker O0/O3 and both scalar passes). The exact typed-graph legality marker matched the independent expectation: 20 outlined kernels and 36 rejected kernels. All full output bytes, including negative zero, matched the independently constructed arithmetic oracle. The 6 trapping cases also matched exact source location, diagnostic and exit code for every mode. The programs cover multiple outputs, repeated stores, nonmultiple lengths, heap-sized arrays, repeated and forwarded aliases, shifted access, dynamic bounds and ordered reductions. The [raw records](verification/parallel-generated.jsonl) pin source and compiler hashes, graph outline observations, mode outcomes and independently replayed stdout/stderr digests. Repeated modes do not count as distinct programs; these are not timed cases or additional libFuzzer executions. [Reproduce](../docs/DEVELOPMENT.md#generated-native-parallel-differential).

## Matched repeated SAXPY boundary workloads

The [December 19 cohort](verification/boundary-bench.json) adds 15 distinct repeated f64 SAXPY workloads to the 12 historical cases. These are separate from the original single-call timings. Each shape is run with the accepted compiler for correctness, then with six modes in rotated order, one warmup and seven measured samples per mode on a single pinned logical CPU. The full signed output of every process is compared byte-for-byte with an integer oracle. 11 of 15 new unchecked direct medians met the 1.3× C++ target (range 0.940–3.658×). Initialization, allocation and output printing are outside kernel timing; process timing includes them. NumPy uses a preallocated temporary and two array passes. The shared-host observations include regressions; the experiment does not isolate cache misses, allocation latency or the effect of any individual optimization. [Method and reproduction](../bench/README.md#matched-repeated-saxpy-boundary-workloads).

Kernel median in microseconds for all repetitions (min–max in parentheses). Individual kernel and process samples, flags, output digests and toolchain are archived.

|Length|Repeats|C++|Axiom checked|Axiom unchecked|Graph unchecked|Python|NumPy|Direct/C++|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|7|8192|6.700 (6.690–6.710)|7.251 (7.231–7.471)|7.271 (7.251–7.391)|7.211 (7.210–7.241)|2223.058 (2182.448–2491.213)|7264.382 (7074.206–11332.059)|1.085×|
|8|8192|6.690 (6.680–6.691)|8.382 (8.323–8.502)|8.372 (8.353–8.383)|8.332 (8.293–8.432)|2403.700 (2308.618–2641.148)|7041.186 (6927.615–7474.929)|1.251×|
|9|8192|6.690 (6.680–28.432)|9.515 (9.454–9.625)|9.494 (9.464–9.564)|9.444 (9.415–9.524)|2920.809 (2711.594–3952.854)|7143.399 (6850.889–7363.171)|1.419×|
|31|2048|2.604 (2.544–2.804)|8.403 (8.373–8.603)|8.383 (8.363–8.412)|8.372 (8.333–8.593)|2074.264 (2016.728–2678.975)|1794.873 (1752.159–1899.542)|3.219×|
|32|2048|2.294 (2.263–2.524)|8.413 (8.373–38.668)|8.392 (8.363–8.543)|8.422 (8.393–8.643)|2039.341 (2000.163–3433.211)|1834.383 (1767.502–2237.951)|3.658×|
|33|2048|2.584 (2.543–2.814)|9.174 (9.144–9.304)|9.124 (9.054–9.424)|9.194 (9.053–9.284)|2201.175 (2058.841–2718.475)|1889.977 (1752.119–2182.438)|3.531×|
|2047|128|33.981 (33.961–34.302)|27.611 (27.031–60.711)|33.721 (26.860–130.147)|27.592 (26.900–60.452)|10039.692 (9804.718–10566.526)|239.922 (211.379–568.587)|0.992×|
|2048|128|26.409 (26.330–26.560)|21.722 (21.573–103.156)|31.938 (21.562–32.900)|21.792 (21.563–32.969)|10377.000 (9789.274–10911.034)|233.692 (207.853–249.536)|1.209×|
|2049|128|26.310 (26.120–26.360)|26.520 (26.229–32.198)|26.981 (26.350–101.503)|32.569 (26.240–54.532)|10185.612 (10123.057–13159.121)|235.284 (210.457–247.953)|1.026×|
|8191|32|41.723 (41.463–42.094)|40.010 (37.346–55.944)|39.209 (37.356–43.876)|42.454 (37.507–58.248)|10348.737 (9943.418–10884.154)|120.732 (117.617–150.647)|0.940×|
|8192|32|36.515 (36.425–36.595)|36.726 (35.563–43.566)|42.685 (35.574–116.806)|41.733 (35.563–71.778)|10449.289 (10177.000–13871.674)|118.929 (118.138–152.990)|1.169×|
|8193|32|36.515 (36.395–41.222)|41.893 (41.632–42.655)|42.074 (41.573–114.442)|41.783 (41.643–146.921)|12213.958 (10938.105–43644.755)|121.182 (119.741–196.536)|1.152×|
|32767|8|46.149 (44.918–47.762)|45.899 (45.389–46.200)|46.360 (45.358–54.772)|45.488 (45.018–48.102)|10617.643 (10350.411–11689.948)|116.986 (107.723–133.782)|1.005×|
|32768|8|43.846 (43.535–55.163)|46.179 (44.717–47.472)|46.640 (45.008–49.074)|46.460 (45.298–65.959)|10360.107 (10109.027–14476.888)|113.451 (110.717–117.387)|1.064×|
|32769|8|44.436 (43.225–45.348)|44.928 (44.447–46.200)|45.538 (44.908–84.497)|45.208 (44.587–108.032)|10561.600 (10100.996–16704.363)|139.000 (111.749–219.982)|1.025×|

## Explicit LLVM unroll scheduling experiment

The [paired trials and raw emitted IR/assembly](verification/unroll-bench.json) repeat the same 15 boundary workloads, rather than adding distinct cases. All 600 process outputs (75 warmups, 525 measured) matched the independent oracle. The alternatives disable LLVM’s ordinary pipeline unrolling; late additionally runs LLVM’s unroll pass after the default pipeline. These are LLVM scheduling experiments, not handwritten Axiom optimization passes. The default paths are unchanged. Results are highly shape-dependent; neither policy is an automatic profitability rule.

|Length|Direct/C++|Default graph/C++|None/default|Late/default|Late/C++|
|---:|---:|---:|---:|---:|---:|
|7|1.090×|1.082×|8.425×|8.773×|9.496×|
|8|1.253×|1.253×|0.798×|0.798×|1.000×|
|9|1.415×|1.413×|8.134×|3.576×|5.054×|
|31|3.270×|3.266×|1.250×|1.005×|3.281×|
|32|3.695×|3.708×|1.906×|1.039×|3.854×|
|33|3.550×|3.550×|1.055×|0.693×|2.460×|
|2047|0.969×|0.968×|1.029×|0.998×|0.966×|
|2048|1.208×|1.249×|1.015×|0.655×|0.818×|
|2049|1.002×|1.005×|1.011×|1.007×|1.012×|
|8191|1.044×|0.934×|1.098×|1.125×|1.051×|
|8192|1.001×|1.003×|1.006×|0.973×|0.976×|
|8193|1.140×|1.132×|0.980×|1.014×|1.148×|
|32767|0.986×|0.992×|0.993×|0.985×|0.977×|
|32768|1.031×|1.032×|0.993×|0.983×|1.014×|
|32769|1.033×|1.034×|0.994×|0.987×|1.021×|

Static add instructions between the timer calls at n=32 (not dynamic counts):

|Mode|Scalar adds|Packed adds|
|---|---:|---:|
|cpp|0|256|
|direct|216|0|
|default|216|0|
|none|0|1|
|late|0|64|

Packed instructions alone are not evidence of speedup. Raw timings, ranges, full-output digests and assembly are retained; the shared host and small timing intervals limit inference. [Reproduction](../bench/README.md#explicit-llvm-unroll-scheduling).

## C++ container control and executable code size

The [storage-control archive](verification/storage-bench.json) repeats the same 15 workloads with automatic-duration C++ array objects as a control against C++ vectors. All 600 full-output checks passed (75 warmups, 525 measured) and all 60 repeated executable hashes matched the preceding study. Both C++ variants are compiled with the same flags, with setup/output outside the timer. The optimizer may remove or transform automatic storage, so source-level container choice does not prove the physical allocation or isolate its causal effect. No new distinct benchmark cases are counted.

|Length|C++ array/vector|Direct/vector|Default graph/vector|Late/vector|
|---:|---:|---:|---:|---:|
|7|1.100×|1.084×|1.091×|9.493×|
|8|1.267×|1.247×|1.244×|1.000×|
|9|1.421×|1.415×|1.415×|8.292×|
|31|1.007×|3.285×|3.270×|3.808×|
|32|1.000×|3.688×|3.710×|3.864×|
|33|0.996×|3.557×|3.553×|2.039×|
|2047|1.004×|0.966×|0.976×|0.963×|
|2048|1.246×|1.209×|1.047×|0.824×|
|2049|1.210×|1.216×|1.220×|1.210×|
|8191|0.992×|1.030×|0.944×|1.035×|
|8192|1.172×|1.161×|1.004×|1.002×|
|8193|1.172×|1.140×|1.143×|1.140×|
|32767|0.914×|1.007×|0.987×|0.975×|
|32768|0.872×|1.016×|1.023×|1.005×|
|32769|1.004×|1.034×|1.041×|1.014×|

Whole executable .text section size (bytes), not hot-loop dynamic instruction counts:

|Length|C++ vector|C++ array|Direct|Default graph|Late|
|---:|---:|---:|---:|---:|---:|
|7|1919|2543|2377|2377|2121|
|8|1899|1980|1753|1753|1561|
|9|2536|2201|1913|1913|2361|
|31|3022|2761|2665|2665|3337|
|32|2414|2265|2681|2681|2777|
|33|2766|2569|2809|2809|3113|
|2047|6286|7081|7241|7241|7241|
|2048|4687|5290|5449|5449|5449|
|2049|4751|5354|5513|5513|5513|
|8191|5006|5593|5753|5753|5753|
|8192|4687|5290|5449|5449|5449|
|8193|4735|5354|5945|5945|6281|
|32767|18734|22185|19897|19897|7049|
|32768|15630|20265|17929|17929|6985|
|32769|15918|20553|17129|17129|6281|

Static adds between timer calls at n=32, independently recomputed from archived assembly:

|Mode|Scalar|Packed|
|---|---:|---:|
|cpp-vector|0|256|
|cpp-array|0|256|
|direct|216|0|
|graph|216|0|
|late|0|64|

The C++ array and vector medians are similar around 31–33 even though the default graph is slower. The packed form persists in both C++ variants. Smaller code in a large workload does not imply faster execution. These shared-host results constrain but do not establish a causal explanation or a profitability heuristic. [Reproduction](../bench/README.md#c-container-control-and-executable-code-size).

## Explicit LLVM SLP comparison

The [SLP archive](verification/slp-bench.json) repeats the 15 boundary cases with the default C++ and graph executables, the explicit late unroll alternative, and SLP off/on under the default and late schedules. All 45 repeated reference executable hashes matched the prior study. All 600 observations checked every output element (75 warmups, 525 measured). SLP uses LLVM’s existing superword-level parallelism pass, not an Axiom-written pass. No new benchmark workload is counted.

|Length|Default graph / C++|SLP / default graph|Late / default graph|SLP + late / default graph|
|---:|---:|---:|---:|---:|
|7|1.081×|1.006×|8.384×|8.376×|
|8|1.249×|1.001×|0.801×|0.800×|
|9|1.412×|1.003×|5.873×|3.578×|
|31|3.296×|0.642×|1.010×|0.986×|
|32|3.690×|0.352×|1.043×|1.045×|
|33|3.559×|0.354×|0.707×|0.694×|
|2047|0.973×|0.986×|1.018×|0.827×|
|2048|1.247×|0.978×|0.970×|0.970×|
|2049|1.238×|1.000×|1.000×|0.986×|
|8191|0.912×|1.052×|1.050×|1.107×|
|8192|1.185×|0.847×|0.972×|0.850×|
|8193|1.140×|0.999×|1.003×|0.998×|
|32767|0.999×|1.004×|0.975×|0.965×|
|32768|1.024×|0.995×|0.986×|0.971×|
|32769|1.025×|0.978×|0.965×|0.951×|

Static add instructions between timer calls at n=32:

|Mode|Scalar|Packed|
|---|---:|---:|
|cpp|0|256|
|default|216|0|
|slp|0|256|
|late|0|64|
|slp-late|0|64|

The new switch remains experimental; the interaction with loop unrolling and the different shapes can be unfavorable. Shared-host results do not establish a general profitability rule. [Reproduction](../bench/README.md#explicit-llvm-slp-comparison).
