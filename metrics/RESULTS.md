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

The [recorded configurations](verification/matrix.json) each passed 172 CTest entries. The release configuration ran 408 checks. Example and differential checks include multiple flag combinations and do not count distinct programs.

|Group|Checks|
|---|---:|
|unit|96|
|lit|42|
|negative|86|
|differential|75|
|graph_differential|75|
|examples|27|
|driver|1|
|inventory|1|
|version|1|
|install_local|1|
|trials|1|
|campaigns|1|
|ir_constants|1|

Coverage of src/ reached 96.18% of lines and 91.54% of branches. Clang-tidy reported 0 actionable project diagnostics across 15 translation units. The progress log includes suppressed header diagnostics.

[Tests](verification) · [Coverage](coverage.txt) · [Static analysis](analysis.json)

The sanitizer matrix completed without an ASan or UBSan report. Check the [recorded options](verification/matrix.json) for local settings. Leak detection was disabled for the original local sandbox. Hosted CI uses its own settings.

## Distinct test identities

The [selected identity inventory](test-inventory.json) records 486 unique IDs backed by passing release logs or validated native archives. This is a conservative inventory, not a proof that every program exercises distinct semantics. Benchmark and fuzz executions, repeated flag/configuration runs, and suites without explicit identity evidence are excluded.
Unit tests use suite/name; Axiom cases use a token fingerprint retaining invalid characters but ignoring comments and formatting. Source hashes, aliases and available expected-result hashes are retained. The release logs establish group outcomes; archived generated cases are additionally matched to their current source and oracle. The result is not an exhaustive test count.

|Primary category|Selected identities|
|---|---:|
|alias|1|
|array|4|
|array-rse|41|
|array-rse-generated|6|
|builtin|3|
|call|5|
|constant|15|
|example|9|
|float-edges|4|
|golden|42|
|heap-boundary|6|
|long-expression|4|
|matvec-fp|6|
|negative|86|
|parallel-float-edges|14|
|parallel-generated|56|
|parallel-inspection|3|
|parallel-multi-dispatch|9|
|parallel-recursive|6|
|procedure|4|
|range-bounds|6|
|right-expression|4|
|row-blocks|10|
|scalar|7|
|simd|9|
|stencil-fp|6|
|tiling|20|
|unit|96|
|variance-example|4|

[Inventory method and replay](../docs/DEVELOPMENT.md#distinct-test-identities).

## Fuzz campaigns

|Target|Log|Seconds|CPU seconds|Executions|Saved files|Exit|
|---|---|---:|---:|---:|---:|---:|
|[lexer](fuzz-lexer.json)|[gzip](fuzz-lexer.log.gz)|601.1|599.7|7,431,358|367|0|
|[parser](fuzz-parser.json)|[gzip](fuzz-parser.log.gz)|1801.1|1795.8|4,332,677|1347|0|
|[frontend](fuzz-frontend.json)|[gzip](fuzz-frontend.log.gz)|901.1|899.3|3,376,496|1553|0|
|[array-20261217T112106Z](fuzz-array-20261217T112106Z.json)|[gzip](fuzz-array-20261217T112106Z.log.gz)|901.4|898.1|253,106|813|0|
|[arrayrse-20261221T114317Z](fuzz-arrayrse-20261221T114317Z.json)|[gzip](fuzz-arrayrse-20261221T114317Z.log.gz)|91.0|89.7|47,567|120|0|
|[execute-20261217T102844Z](fuzz-execute-20261217T102844Z.json)|[gzip](fuzz-execute-20261217T102844Z.log.gz)|601.1|599.4|228,124|745|0|
|[execute-20261217T105050Z](fuzz-execute-20261217T105050Z.json)|[gzip](fuzz-execute-20261217T105050Z.log.gz)|601.1|598.6|206,577|770|0|
|[flow-20261216T115912Z](fuzz-flow-20261216T115912Z.json)|[gzip](fuzz-flow-20261216T115912Z.log.gz)|601.1|599.2|169,667|467|0|
|[frontend-20261216](fuzz-frontend-20261216.json)|[gzip](fuzz-frontend-20261216.log.gz)|601.1|598.1|2,694,625|1453|0|
|[frontend-20261223T111950Z](fuzz-frontend-20261223T111950Z.json)|[gzip](fuzz-frontend-20261223T111950Z.log.gz)|181.1|180.9|1,381,333|1204|0|
|[frontend-20261227T120924Z](fuzz-frontend-20261227T120924Z.json)|[gzip](fuzz-frontend-20261227T120924Z.log.gz)|181.1|178.7|1,318,787|1199|0|
|[logic-20261216T111813Z](fuzz-logic-20261216T111813Z.json)|[gzip](fuzz-logic-20261216T111813Z.log.gz)|601.1|598.7|831,947|320|0|
|[parallel-20261231T110750Z](fuzz-parallel-20261231T110750Z.json)|[gzip](fuzz-parallel-20261231T110750Z.log.gz)|301.1|299.7|46,638|184|0|

22,318,902 executions in approximately 2.204 CPU-hours. Source inputs accounted for 20,535,276 executions, [generated Boolean programs](../docs/DEVELOPMENT.md#generated-boolean-programs) for 831,947, [generated control flow](../docs/DEVELOPMENT.md#generated-control-flow) for 169,667, [bounded graph execution](../docs/DEVELOPMENT.md#bounded-graph-execution) for 434,701, [generated array programs](../docs/DEVELOPMENT.md#generated-array-programs) for 253,106, [initialization proof programs](../docs/DEVELOPMENT.md#coverage-guided-initialization-proof) for 47,567, and [parallel legality proof programs](../docs/DEVELOPMENT.md#coverage-guided-parallel-legality-proof) for 46,638. Execution counts include repeated inputs. Unique crash artifacts recorded across the campaigns numbered 0. Each archived log covers the compiler at that milestone. The metadata records any reconstruction of rounded measurements. Saved files count the corpus on disk at exit, which can differ from the live queue.

The [saved array corpus](verification/array-corpus.tar.gz) contains 813 files. The [replay log](verification/array-corpus-replay.log.gz) records 814 executions with the current graph frontend and sanitizer-instrumented interpreter. Those replay executions are deliberately excluded from the campaign total. [Replay provenance](verification/array-corpus-replay.json).

The [saved initialization-proof corpus](verification/array-rse-corpus.tar.gz) contains 120 files. The [same-binary replay](verification/array-rse-corpus-replay.log.gz) completed 121 executions, excluded from the campaign total. [Replay provenance](verification/array-rse-corpus-replay.json).

The [saved parallel-legality corpus](verification/parallel-proof-corpus.tar.gz) contains 184 files. The [same-binary replay](verification/parallel-proof-corpus-replay.log.gz) completed 185 executions, excluded from campaign totals. The campaign separately covers bounded local-array graph execution and whole-program alias refusal, not generated native code or thread race freedom. [Replay provenance](verification/parallel-proof-corpus-replay.json).

The focused [float boundary frontend campaign](fuzz-frontend-20261223T111950Z.json) completed 1,381,333 executions with six additional seeds for decimal rounding, integer conversion, signed zeros, unordered values and malformed/extreme exponents. The [saved corpus](verification/frontend-boundary-corpus.tar.gz) contains 1204 files; the [same-binary replay](verification/frontend-boundary-corpus-replay.log.gz) completed 1205 executions, excluded from the campaign total. No sanitizer failure was reported; leak detection was disabled locally. This is frontend robustness, not a numeric execution oracle. [Preflight and replay provenance](verification/frontend-boundary-corpus-replay.json).

The focused [counted-range frontend campaign](fuzz-frontend-20261227T120924Z.json) completed 1,318,787 executions with six additional seeds. On the same instrumented binary, seed initialization covered 670 versus 679 libFuzzer counters and 1764 versus 1974 features (not source coverage). The [deduplicated corpus](verification/range-fuzz-corpus.tar.gz) contains 1214 files; the [same-binary replay](verification/range-fuzz-replay.log.gz) completed 1215 executions. Initialization and replay executions are excluded from the cumulative count. No sanitizer failure was reported; leak detection was disabled locally. This is a frontend campaign, not a native execution oracle. [Provenance](verification/range-fuzz-replay.json).


The [defect register](../docs/BUGS.md) contains 22 confirmed compiler/tooling defect(s), of which 22 have documented fixes and existing regression-test references. [Breakdown by discovery method, phase and severity](bugs.json).

The named-artifact regression records 24 red/green observations for IR, assembly and object emission. A real bounded write failure preserves the requested old file after the fix; named FIFOs are refused and output symlinks are replaced without altering their targets. Private permission bits are not broadened. Baseline FIFO attempts timed out and are not successful executions. [Raw evidence](verification/named-artifact-regression.json) · [Regression](../tests/artifact_output.py).

All 72 paired artifacts were byte-identical across three examples, three compiler routes, two optimization levels and four output modes, with identical native outputs. [Raw replay](verification/named-artifact-binary-replay.json).

The source-path regression records 42 actual baseline/candidate probes for regular, symlinked, special and missing inputs. The prior FIFO trials timed out; the corrected compiler rejects them without touching the output. All 6 valid source-path/mode pairs retained identical output bytes. [Raw evidence](verification/input-path-regression.json) · [Regression](../tests/input_path.py).

The stdout identity regression records 20 paired stream probes, 18 real named input-alias refusals and 4 stream-error probes. A literal dash alias no longer interferes with stdout and actual output bytes are unchanged; named source aliases remain protected. [Raw evidence](verification/stdout-identity-regression.json) · [Regression](../tests/stdout_identity.py).

The object stdout regression captured 32 baseline byte mismatches, including failed pipe writes and silently corrupted append or positioned output. All 40 corrected stream comparisons matched named object bytes, 16 actual ENOSPC probes returned errors, and 2 piped numerical objects linked and ran with the expected output. [Raw evidence](verification/object-stream-regression.json) · [Regression](../tests/object_stream.py).

The inspection stdout regression records 44 real observations. 9 baseline false-success write failures were corrected (9 candidate failures reported); ordinary dump bytes and source diagnostics are unchanged. [Raw evidence](verification/dump-output-regression.json) · [Regression](../tests/dump_output.py).

The native permission regression reproduces a private 0700 executable being replaced with 0755. 24 actual replacement cases across direct/graph routes and two umasks preserve the previous group/other access ceiling and run successfully. All 6 representative native binary/output pairs match. [Regression data](verification/native-mode-regression.json) · [Artifact replay](verification/native-mode-binary-replay.json) · [Test](../tests/native_mode.py).

The literal temporary-path regression recorded 18 baseline failures and 32 successful candidate cases across direct/graph routes, native, LLVM, assembly and object output. The percent-bearing directory or TMPDIR remains literal. All ordinary-path artifact hashes match across the two compiler builds; the candidate preserves private access, cleanup and native output. [Raw observations](verification/literal-path-regression.json) · [Test](../tests/literal_temp_paths.py).

4 distinct floating boundary programs passed 112 exact native comparisons with the accepted compiler and six current routes at O0/O1/O2/O3. The cases cover subnormals/decimal ties, integer-to-f64 rounding, signed zero across joins and loops, and NaN/infinity arithmetic and comparisons. Routes and levels are not counted as separate identities. [Raw observations](verification/float-edges.json) · [Test](../tests/float_edges.py).

6 distinct counted-range programs passed 84 exact native comparisons with the accepted compiler and six current routes at O0/O3. The independently expected outputs and traps cover once-only ordered bound evaluation, snapshots, empty/reversed ranges, shadowed indices and signed extremes. Routes and levels are not separate identities. [Raw observations](verification/range-bounds.json) · [Test](../tests/range_bounds.py).

6 distinct storage/ownership programs passed 72 complete native comparisons and 48 separately linked allocation-audit comparisons against the accepted reference and current direct/graph routes at O0/O3. Rank-one and rank-two storage thresholds, zeroing, recursion, forwarded aliases, early returns and zero-trip loops retain exact outputs. A GNU-link wrapper around the real runtime requires exact allocation sizes and LIFO lifetimes; repeat routes and audits do not multiply the source count. [Raw observations](verification/heap-boundaries.json) · [Test](../tests/heap_boundaries.py).

5 distinct population-variance inputs passed 60 complete native comparisons against the accepted reference and current direct/graph routes at O0/O3. The exact rational oracle includes large common offsets, an edited outlier, constant data, negative offset and reversed order. A separately built C++ shifted two-pass reference matched the original example. This is a checked example, not a timing or general error bound. [Raw observations](verification/variance-example.json) · [Example](../examples/variance.ax).

The [long-expression regression](verification/long-expressions.json) identifies 4 baseline sanitizer stack-overflow failures across the direct and graph native paths. All other baseline controls passed. All 16 candidate observations for 4 source programs matched their exact output, with no compiler or program stderr. Current release output must confirm every route and optimization level. [Test](../tests/long_expressions.py).

## Code inventory

4,134 C++ code lines across src/ and include/. Tests have 13816 lines recognized by tokei and 738 additional Axiom lines. The frontend has 17 AST node kinds, 6 token categories and 93 distinct diagnostic string prefixes. [Inventory](inventory.json) · [File statistics](loc.json)

|Component|Code lines|
|---|---:|
|bench|4811|
|include|242|
|playground|683|
|runtime|200|
|scripts|9926|
|src/ast|36|
|src/backend|378|
|src/diag|21|
|src/driver|297|
|src/ir|1542|
|src/irgen|819|
|src/lexer|86|
|src/opt|153|
|src/parser|271|
|src/sema|289|
|tests|13816|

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
|lines|212|221|95.93%|
|branches|200|238|84.03%|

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

## Compiled worker counts and observed setup/teardown

The [observed-team cohort](../bench/measure_compiled_team.py) reuses the same two compiled numerical workloads with every explicit scalar and scheduling option enabled and no inlining. The 8 compiled extent/worker combinations produced 32 verified process observations on 8 pinned logical CPUs on the recorded shared host (AMD EPYC 9V74 80-Core Processor). Four rotated rounds measure one first and five reused calls per process. A link-only observer records actual successful team size and normal creation/destruction separately, outside the source kernel timer; unexpected serial fallback invalidates an observation. All timed calls check every element, and actual final stdout, raw stderr and emitted IR are retained. One-worker serial graph has no team; setup and teardown are not applicable. Team size does not establish active worker occupancy. First dispatch can include workers reaching their wait loops; shared-host dispersion and explicit scheduling limit generalization. This is not a comparison against the differently flagged historical timings, an automatic worker threshold, or a new comparable workload.

|Extent|Observed team size / serial|Creation (µs)|First call (µs)|Reused calls (µs)|Teardown (µs)|Reused / serial median|
|---:|---:|---:|---:|---:|---:|---:|
|1,024|serial|—|0.371 (0.340–0.511)|0.230 (0.220–0.311)|—|1.000×|
|1,024|2|68.879 (53.030–83.696)|51.908 (41.202–86.651)|20.896 (13.690–60.281)|93.702 (72.129–127.963)|90.852×|
|1,024|4|158.800 (98.940–240.613)|100.367 (70.687–2404.979)|40.762 (29.194–706.376)|125.935 (101.373–270.012)|177.224×|
|1,024|8|329.174 (239.271–648.729)|183.337 (107.232–240.352)|98.469 (57.136–1478.331)|256.091 (222.316–411.191)|428.123×|
|1,000,000|serial|—|1578.411 (1093.771–2193.110)|1227.352 (878.696–3026.616)|—|1.000×|
|1,000,000|2|79.149 (66.230–89.705)|2028.167 (724.083–53001.025)|777.824 (489.759–16826.055)|157.047 (139.961–185.640)|0.634×|
|1,000,000|4|198.385 (129.034–427.179)|961.070 (779.216–3767.815)|781.584 (486.254–3403.696)|236.898 (118.479–2277.722)|0.637×|
|1,000,000|8|738.480 (265.871–2161.551)|1015.808 (773.356–3394.060)|867.820 (525.453–37711.846)|541.038 (262.727–977.676)|0.707×|

Phase values are median (min–max) of the actual samples. [Structured records](verification/compiled-team.jsonl) · [Raw IR and complete output](verification/compiled-team-raw.zip) · [Reproduction](../bench/README.md#observed-compiled-team-lifecycle).

## Local compiler inspection workflow

The [browser record](verification/playground-browser.json) pins exact viewer/test sources, the local compiler binary and Chromium 156.0.8078.149. The [raw browser output](verification/playground-browser.log) confirms real CFG edges and rendered arrows, instruction and diagnostic locations, edited source, before/after scalar passes, both LLVM routes, assembly, recovery and a 390 px viewport. No external requests or page errors were observed. The [HTTP and compiler adapter tests](../tests/playground.py) also verify the loopback Host/Origin/session boundary, bounded process output and time, and rejection of execution requests. This is a local technical workflow test, not independent adoption, a performance metric or a security audit. Compiler coverage excludes the separate Python/JS viewer. The [updated browser record](verification/playground-unroll-browser.json), Chromium 156.0.8078.149, rechecks the established workflow and exact default, late-unroll LLVM IR and disabled-ordinary assembly against the local compiler adapter. Incompatible modes reset the opt-in policy; stale output is cleared. The same local network/viewport and page-error checks passed. The [new SLP workflow](verification/playground-slp-browser.json), Chromium 156.0.8078.79, preserves both historical workflows and adds the editable matrix-vector example, exact default/SLP LLVM and combined late-unroll assembly, stale output clearing, and reset on incompatible route/level/view. The 390 px layout had no page errors or external requests. Historical browser records remain pinned to their actual source revisions. The [located-remarks browser workflow](verification/playground-remarks-browser.json), Chromium 156.0.8078.79, rechecks all three preceding workflows and demonstrates exact LLVM/assembly, correct source navigation, empty remarks and invalidation across option changes, with no page errors or external requests. A [separate clean test-disabled checkout](verification/playground-slp-clean-20270101-late-cleanup.json) ran the matrix-vector and variance launchers and real loopback viewer with five examples and the SLP option; input hashes match the compiler and viewer sources. This is a supported-toolchain smoke check, not independent adoption. [Reproduce](../docs/PLAYGROUND.md).

The local HTTP regression reproduced 2 baseline disconnects and 11 passing controls. All 13 candidate HTTP requests returned the expected JSON response and status, with no stderr or traceback. The valid graph request after malformed requests still succeeded. ASCII framing and bounded integer decoding preserve the local-only inspection boundary. The earlier browser records refer to their historical revisions. Current verification is real HTTP and the clean test-disabled workflow. [Raw observations](verification/playground-http-regression.json) · [Test](../tests/playground_http_bounds.py).

The [grouped-edit browser record](verification/playground-grouped-browser.json) pins the newer verified compiler revision 5c0cd8f. 7 inspections in real Chromium checked 5 exact diagnostic clicks and the restored LLVM output after three ordinary edits. No external requests or page errors were recorded. [Reproduce the separate workflow](../docs/DEVELOPMENT.md#grouped-expression-browser-recovery). This adds no distinct native test identities or adoption evidence.

The [source-coordinate red/green record](verification/coordinate-browser-green.json) checks 6 erroneous edits and 11 diagnostic clicks in real Chromium. The [baseline](verification/coordinate-browser-red.json) displayed only the first byte of a selected multibyte character for 6 clicks; the fixed editor displays the full selected byte range. EOF carets and compiler coordinates are unchanged; the repaired LLVM is identical in both runs. No page errors or external requests, no new native identities. [Reproduce](../docs/DEVELOPMENT.md#source-coordinate-browser-recovery).

The [off-screen source navigation workflow](verification/scroll-browser-green.json) checks 14 real diagnostic selections at desktop and narrow viewport widths. The [baseline](verification/scroll-browser-red.json) left 8 selected targets outside the editor viewport; every candidate target was revealed, including empty EOF after horizontal scrolling. No external requests or page errors. [Reproduce](../docs/DEVELOPMENT.md#revealing-off-screen-source-locations).

The [long-output layout workflow](verification/layout-browser-green.json) checks 6 LLVM and assembly inspections at three viewport widths. The [baseline](verification/layout-browser-red.json) expanded the desktop document and source editor in 4 inspections instead of containing output. The fixed viewer retains a bounded editor, scrollable complete output and visible source-located remarks. Output digests are identical across all comparisons; no external requests or page errors. [Reproduce](../docs/DEVELOPMENT.md#containing-long-inspection-output).

The [source-download workflow](verification/download-browser-green.json) checks 2 actual Chromium downloads and 4 native executions of an edited matrix-vector source. The exact UTF-8 bytes are preserved, and direct O3 and opt-in graph/SLP runs outside the checkout print 12, 32 and 52. The browser makes no request for the download, changes no inspection output and does not execute the program. [Baseline](verification/download-browser-red.json) · [Reproduce](../docs/DEVELOPMENT.md#downloading-edited-source).

The [population-variance viewer workflow](verification/variance-viewer-green.json) checks 2 original/edited numerical sources and 4 native executions through direct and graph O3. The production loopback viewer exposes the existing fixed example, inspects its typed loop and LLVM, and saves exact source bytes. Results match a rational arithmetic oracle: mean 1000000000004 and variance 5, then mean 1000000000005 and variance 14. No external requests or page errors; no new benchmark or fuzz claim. [Baseline](verification/variance-viewer-red.json) · [Reproduce](../docs/DEVELOPMENT.md#population-variance-in-the-viewer).

The [explicit compiler-path workflow](verification/launcher-path-green.json) fixes 3 bare relative filename failures and checks 12 launcher observations across four path forms and check/direct/graph execution. The current driver and relocated install checks revalidate the behavior. The explicit compiler is used relative to the caller, without PATH lookup. [Baseline](verification/launcher-path-red.json) · [Reproduce](../docs/DEVELOPMENT.md#explicit-compiler-paths).

## Generated native parallel differential checks

The [binary64 worker oracle](../tests/parallel_float_edges.py) checks 14 distinct source programs across 112 native observations including the exact-main direct reference, with 32 observed callback IR shapes. The independent arithmetic source includes signed zeros, subnormals, overflow, NaN, and separate multiply/add rounding; the square-root source must remain serial. The explicit SLP and unroll schedules are tested at O3 around eight-element and 32-worker boundaries; no automatic scheduling or specific vector width is inferred. Requested workers do not establish actual worker counts. [Raw output and LLVM IR](verification/parallel-float-edges.json.gz).

The [combined scalar/scheduling regression](../tests/parallel_float_composed.py) verifies 14 existing binary64 programs across 56 installed native observations including separate main direct O3 and candidate direct O3, with 7 actual callback IR shapes. Both scalar passes, SLP and late unroll are explicit, together, on serial and requested-32-worker graph paths. Refused programs remain serial. These are existing identities, not new source programs, worker-participation or timing measurements. [Raw output and IR](verification/parallel-composed.json.gz) · [Installed provenance](verification/ubuntu-20261229-composed-provenance.json).

The [all-pass native race and fallback check](../scripts/verify_parallel_composed_race.py) instruments all 7 eligible existing binary64 shapes across 14 native TSan runs plus separate direct O3 references. Normal runs observed 31 creations and joins; injected second-create failure observed one creation and one join before synchronous fallback. All native outputs matched the oracle, and no TSan diagnostics appeared. This is tested race/fallback behavior, not general race freedom or a count of active processing threads. [Raw instrumented IR and outputs](verification/parallel-composed-race.json.gz).

The [composed-schedule race check](../scripts/verify_parallel_schedule.py) verified 2 existing binary64 source shapes in 4 instrumented native runs with explicit SLP and late unroll at O3, plus two direct O3 reference runs. In normal runs the test-only wrapper observed 31 successful thread creations and joins; after intentionally failing the second creation, it observed one successful creation and join. Both paths matched the independent oracle and no TSan diagnostic appeared. The result verifies these observed runs, not general race freedom, worker utilization or speedup. [Raw IR, output and lifecycle evidence](verification/parallel-schedule-race.json.gz).

The [deterministic generator](../tests/parallel_generated.py) executed 56 distinct source programs in 5 native modes (direct O3, serial graph, requested-four-worker O0/O3 and both scalar passes). The exact typed-graph legality marker matched the independent expectation: 20 outlined kernels and 36 rejected kernels. All full output bytes, including negative zero, matched the independently constructed arithmetic oracle. The 6 trapping cases also matched exact source location, diagnostic and exit code for every mode. The programs cover multiple outputs, repeated stores, nonmultiple lengths, heap-sized arrays, repeated and forwarded aliases, shifted access, dynamic bounds and ordered reductions. The [raw records](verification/parallel-generated.jsonl) pin source and compiler hashes, graph outline observations, mode outcomes and independently replayed stdout/stderr digests. Repeated modes do not count as distinct programs; these are not timed cases or additional libFuzzer executions. [Reproduce](../docs/DEVELOPMENT.md#generated-native-parallel-differential).

The [complete explicit composition](../tests/parallel_generated_composed.py) checks the same 56 programs in 224 installed native observations, including the separately installed direct O3 reference, with 20 observed dispatch shapes. All 24 trapping observations matched the exact prior stdout, source coordinate, diagnostic and exit status. Alias, dependent, dynamic, ordered-reduction and trapping kernels remain serial. These are additional mode observations, not additional source identities or timing measurements. [Raw output and IR](verification/parallel-generated-composed.json.gz) · [Installed provenance](verification/ubuntu-20261230-generated-composed-provenance.json).

The [generated race and fallback verifier](../scripts/verify_parallel_generated_race.py) instruments all 20 eligible generated callbacks, with 40 normal and second-create-failure native TSan observations. The separate direct O3 references and both instrumented runs matched exact output; each normal team created and joined 31 threads, while injected partial setup created and joined one before synchronous fallback. No TSan diagnostic appeared. These observations do not establish general race freedom, active utilization or speedup. [Raw instrumented IR and outputs](verification/parallel-generated-race.json.gz).

The [dependent multi-dispatch inputs](../tests/parallel_multi_dispatch.py) add 9 distinct source identities and 36 installed native observations. There are 27 static dispatch sites across parallel observations and 8 precise post-dispatch trap observations. The same-array shift remains serial and exact output follows its sequential dependency. [Raw native results](verification/parallel-multi-dispatch.json.gz) · [Installed provenance](verification/ubuntu-20261230-multi-dispatch-provenance.json).

The [test-only dynamic wrapper](../tests/parallel_multi_dispatch_wrapper.c) observed three successful dependent dispatches in each of 14 actual TSan runs across 7 nontrapping sources. First, second, first callback identity, team pointer, extent and team size were stable as expected; 32-worker teams and null-team synchronous fallback both matched the independent output. Both callback bodies contained TSan read/write instrumentation. These observations are not general race-freedom or performance claims. [Raw instrumented results](verification/parallel-multi-dispatch-race.json.gz).

### Complete parallel composition at O2

The [O2 native regression](../tests/parallel_o2_composed.py) exercises 79 existing generated, binary64 and successive-dispatch source programs in 316 installed observations, including 32 precise traps and 36 parallel-route programs with actual IR dispatch. The independently installed accepted v1.0 direct and current direct, serial-all and 32-worker-all modes preserve exact output and diagnostic; dependence, alias and other refusals remain serial. [Raw outcomes and LLVM](verification/parallel-o2-composed.json.gz) · [Installed provenance](verification/ubuntu-20261231-parallel-o2-provenance.json).

The [O2 race verifier](../scripts/verify_parallel_o2_race.py) checks 34 eligible nontrapping callback shapes through 68 actual Clang TSan runs. Both normal and injected second-create failure return the exact baseline result; normal setup joins all 31 created workers, partial setup joins one and selects synchronous fallback. In successive dispatch cases the first/second/first callback identity and team reuse are observed, and both callback bodies contain TSan memory instrumentation. No diagnostic was reported in these runs. This is not proof of general race freedom or speedup. [Raw instrumented IR and lifecycle output](verification/parallel-o2-race.json.gz). No new unique source identities or benchmark workloads are counted.

### Recursive frame ownership and worker reuse

The [recursive source generator](../tests/parallel_recursive.py) exercises 6 distinct programs in 48 independently installed native observations at O2 and O3, including 8 precise traps and 10 parallel-route programs with outlined callbacks. Stack and heap frame-local arrays, a tail extent, alias refusal, zero depth and output before the innermost trap are compared to the accepted direct compiler and an independent exact oracle. [Raw native results and LLVM](verification/parallel-recursive.json.gz).

The [recursive race verifier](../scripts/verify_parallel_recursive_race.py) observes 8 eligible source/level pairs and 16 normal and partial-startup-fallback TSan runs. The test-only wrapper identifies callbacks by first appearance and checks the same team, extent and size; AAABBB (three frames) and AAAABBBB (four frames) distinguish descent from unwind, and the repeated-alias case retains only the legal callback. Instrumented loads/stores and the exact independent output passed, with no reported races. This bounded evidence is not general race freedom, throughput or worker occupancy. [Raw instrumented IR and lifecycle](verification/parallel-recursive-race.json.gz).

### Scalar-pass-selected legality inspection

The read-only inspector reports the verified graph before or after explicitly selected scalar passes, without creating native output or enabling scheduling. The editable [bound example](../examples/inspection/parallel_bound.ax) demonstrates the observed variable-limit obstacle, the proven bound after cprop, alias refusal and checked trap. An independent [native comparison](verification/parallel-inspection-native.json.gz) retained 6 accepted reference observations and 24 previous/candidate pairs, including 16 exact trap observations across the paired sides. LLVM, assembly and executable digests matched for every pair. This verifies the sampled native paths, not a proof of all inputs. [Separate build provenance](verification/ubuntu-20261231-parallel-inspection-provenance.json) · [clean workflow](verification/ubuntu-20261231-inspection-clean-quickstart.log.gz).

### Local viewer proof inspection

The [real browser baseline](verification/parallel-viewer-red.json) observed a disabled scalar-pass selector and the original refusal. The [fixed browser record](verification/parallel-viewer-green.json) compares 1 prior raw observation and 4 fixed observations on the same compiler and browser: raw refusal, proven bound, same-array refusal and unsafe bound refusal. Irrelevant LLVM controls remained disabled, the narrow viewport and check-mode switch worked, and no browser error or external request was observed. The actual HTTP regression failed before the change and passed afterwards, and the [real adapter suite](verification/ubuntu-20261231-viewer-parallel-adapter-full.log) passed. [Local-only workflow](../docs/PLAYGROUND.md#parallel-proof-inspection-after-scalar-passes). A [fresh test-disabled compiler browser run](verification/parallel-viewer-clean-browser.json) repeated all four exact observations with the clean workflow compiler digest. An independent [January 1 rerun](verification/parallel-viewer-revalidated-20270101.json) on the same clean binary and browser matched the four observations again. No native execution endpoint, deployment or adoption claim.

## Matched repeated SAXPY boundary workloads

The [original December 19 exploratory cohort](verification/boundary-bench.json) adds 15 distinct repeated f64 SAXPY workloads to the 12 historical cases. These are separate from the original single-call timings. Each shape is run with the accepted compiler for correctness, then with six modes in rotated order, one warmup and seven measured samples per mode on a single pinned logical CPU. The full signed output of every process is compared byte-for-byte with an integer oracle. 11 of 15 new unchecked direct medians met the 1.3× C++ target (range 0.940–3.658×). Initialization, allocation and output printing are outside kernel timing; process timing includes them. NumPy uses a preallocated temporary and two array passes. The shared-host observations include regressions; the experiment does not isolate cache misses, allocation latency or the effect of any individual optimization. [Method and reproduction](../bench/README.md#matched-repeated-saxpy-boundary-workloads).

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

## Full-protocol SAXPY boundary remeasurement

The [separate Hyperfine archive](verification/boundary-hyperfine.json) remeasures the same 15 inputs and six modes. Each mode has one warmup and ten measured runs, with mode order rotated by shape and complete visible host metadata. All 990 full outputs (90 warmups, 900 measured) and 15 accepted-reference outputs matched the independent oracle. All 60 native binary hashes matched the earlier paired cohort. The earlier measurements remain exploratory; their history is not rewritten and no shapes are added twice.
11 of 15 unchecked direct kernel medians met 1.3× C++ (range 0.805–3.704×). The shared host, grouped samples and tiny kernels do not establish hardware causality.

|Length|Direct/C++|Checked/C++|Graph/C++|Python/direct|NumPy/direct|
|---:|---:|---:|---:|---:|---:|
|7|1.085×|1.085×|1.081×|316.455×|993.314×|
|8|1.251×|1.251×|1.249×|302.677×|876.651×|
|9|1.418×|1.421×|1.415×|296.764×|792.955×|
|31|3.284×|3.274×|3.284×|241.820×|217.487×|
|32|3.704×|3.686×|3.693×|249.714×|216.516×|
|33|3.557×|3.562×|3.574×|233.132×|197.169×|
|2047|0.805×|0.964×|0.805×|371.475×|8.195×|
|2048|0.822×|1.016×|1.232×|469.927×|11.137×|
|2049|1.003×|1.102×|1.211×|408.915×|9.522×|
|8191|0.974×|1.031×|1.034×|283.186×|3.205×|
|8192|0.989×|1.159×|1.080×|292.564×|3.616×|
|8193|1.140×|1.143×|1.141×|254.353×|3.158×|
|32767|1.002×|0.996×|0.996×|251.222×|2.619×|
|32768|1.050×|1.052×|1.038×|251.020×|2.448×|
|32769|1.035×|1.050×|1.026×|251.929×|2.549×|

Kernel times in microseconds; wrapper-inclusive process times in milliseconds. Raw samples are retained separately.

|Length|Mode|Kernel median|Kernel min|Kernel SD|Process median|Process min|Process SD|
|---:|---|---:|---:|---:|---:|---:|---:|
|7|cpp|6.7000|6.6900|0.0391|2.2266|1.9333|0.1820|
|7|direct-checked|7.2710|7.2310|0.0361|1.4107|1.1264|0.2393|
|7|direct-unchecked|7.2710|7.2310|7.5167|1.2915|1.1303|0.2815|
|7|graph-unchecked|7.2410|7.2110|0.0262|1.2582|1.1207|0.2169|
|7|python|2300.9415|2127.0650|410.0657|13.8350|12.5426|3.6980|
|7|numpy|7222.3835|6888.0500|407.5910|74.0605|70.8512|2.1036|
|8|direct-checked|8.3720|8.3620|11.0802|1.6501|1.1844|0.2363|
|8|direct-unchecked|8.3725|8.3420|0.0578|1.3091|1.2183|0.5104|
|8|graph-unchecked|8.3575|8.3120|29.3551|1.2647|1.1003|0.6251|
|8|python|2534.1640|2332.3550|776.3548|13.6412|13.0066|0.7180|
|8|numpy|7339.7610|7002.6530|309.8413|73.2237|66.7843|5.7212|
|8|cpp|6.6900|6.6800|0.0135|1.8532|1.6988|0.1645|
|9|direct-unchecked|9.4845|9.4340|0.0280|1.2208|1.1338|0.1308|
|9|graph-unchecked|9.4645|9.4250|0.0498|1.4469|1.1170|0.2232|
|9|python|2814.6565|2592.7470|347.5848|13.6680|13.0758|0.3648|
|9|numpy|7520.7775|6947.8190|1303.9705|75.9941|71.4976|23.0225|
|9|cpp|6.6900|6.6800|0.1614|1.9455|1.7839|0.7765|
|9|direct-checked|9.5040|9.4540|0.0240|1.2073|1.1109|0.1604|
|31|graph-unchecked|8.3875|8.3530|0.0200|1.2005|1.1020|0.0738|
|31|python|2028.2615|1917.2600|111.7406|12.3540|11.8029|0.5321|
|31|numpy|1824.1740|1741.6450|130.5577|67.7638|64.3909|5.0791|
|31|cpp|2.5540|2.5540|0.0047|1.8670|1.7031|1.0463|
|31|direct-checked|8.3620|8.3420|0.0224|1.1661|1.1048|0.0644|
|31|direct-unchecked|8.3875|8.3220|6.2612|1.2856|1.1172|0.1664|
|32|python|2103.2200|1993.5540|69.6830|12.7715|11.8139|0.6520|
|32|numpy|1823.6085|1753.3320|339.5926|69.0046|63.5909|83.8295|
|32|cpp|2.2740|2.2640|0.0077|1.8914|1.7266|0.2041|
|32|direct-checked|8.3825|8.3620|0.0904|1.1799|1.0970|0.1326|
|32|direct-unchecked|8.4225|8.3830|0.0613|1.1857|1.0885|0.1591|
|32|graph-unchecked|8.3970|8.3430|0.0369|1.2774|1.1126|0.1598|
|33|numpy|1787.1385|1710.3670|74.4828|64.7097|60.8107|9.1167|
|33|cpp|2.5485|2.5430|7.5679|1.8279|1.7006|0.2052|
|33|direct-checked|9.0780|9.0440|0.0334|1.3395|1.1275|0.1834|
|33|direct-unchecked|9.0640|9.0230|0.0275|1.1927|1.1134|0.1741|
|33|graph-unchecked|9.1080|9.0540|0.0774|1.2462|1.1647|0.1591|
|33|python|2113.1095|2058.9020|95.9483|11.9243|11.6069|0.2405|
|2047|cpp|34.0160|33.9610|5.6032|2.1964|2.1300|0.6950|
|2047|direct-checked|32.7790|26.8700|2.8916|1.5226|1.4176|0.1441|
|2047|direct-unchecked|27.3965|26.7910|2.9360|1.4883|1.4125|0.5573|
|2047|graph-unchecked|27.3660|26.8100|3.3171|1.4544|1.4131|0.0568|
|2047|python|10177.1055|9880.8990|766.7863|21.6227|21.2520|1.0320|
|2047|numpy|224.5085|208.1030|22.7643|64.0663|62.6321|3.8435|
|2048|direct-checked|26.8150|21.5820|5.4679|1.7459|1.5921|0.1126|
|2048|direct-unchecked|21.6925|21.5530|4.3648|1.4389|1.3677|0.2024|
|2048|graph-unchecked|32.5035|21.7130|8.6370|1.4498|1.3764|0.0557|
|2048|python|10193.8855|9716.8030|369.7474|21.3428|20.3364|0.7523|
|2048|numpy|241.5790|208.7840|107.3023|73.0437|65.2485|29.9805|
|2048|cpp|26.3850|26.3400|5.6150|2.3175|2.1883|0.1442|
|2049|direct-unchecked|26.3895|26.0700|51.3415|1.8295|1.4920|0.1888|
|2049|graph-unchecked|31.8430|26.1790|3.0332|1.4804|1.4199|0.0764|
|2049|python|10791.0510|9937.7440|1074.4780|24.6361|22.5446|1.8766|
|2049|numpy|251.2885|208.9640|81.7299|75.0187|68.7861|28.5362|
|2049|cpp|26.2995|26.1390|0.0924|2.4583|2.1058|0.7125|
|2049|direct-checked|28.9935|26.2200|24.5887|1.5331|1.4031|0.3352|
|8191|graph-unchecked|42.9700|37.4670|6.9048|2.4588|2.1849|1.3380|
|8191|python|11457.8605|10521.6640|947.9418|27.6114|25.5098|1.6361|
|8191|numpy|129.6700|121.1630|23.5362|77.7235|70.5507|5.9003|
|8191|cpp|41.5525|41.2420|0.1455|5.1712|3.2101|1.0285|
|8191|direct-checked|42.8245|37.1660|2.9269|2.2247|2.1381|0.6271|
|8191|direct-unchecked|40.4605|37.0060|2.8649|2.1566|2.1220|0.7431|
|8192|python|10542.3900|10259.4890|805.4187|25.8871|24.6241|1.0543|
|8192|numpy|130.3115|119.9910|57.0180|65.3197|62.3759|25.5843|
|8192|cpp|36.4500|36.3650|13.2700|3.3961|3.1768|0.1228|
|8192|direct-checked|42.2290|36.5050|12.9212|2.4145|2.1531|1.6924|
|8192|direct-unchecked|36.0345|35.5530|3.2878|2.2494|2.1305|0.1085|
|8192|graph-unchecked|39.3835|35.5730|9.9865|2.3246|2.1486|0.1579|
|8193|numpy|131.3625|117.5470|28.7770|72.3984|62.5197|42.3790|
|8193|cpp|36.4950|36.4250|0.0600|3.2759|3.2040|0.1338|
|8193|direct-checked|41.7080|41.3430|1.1777|2.3581|2.2085|0.1149|
|8193|direct-unchecked|41.5925|41.1720|642.4883|2.5255|2.1249|1.4769|
|8193|graph-unchecked|41.6525|41.3720|5.7175|2.2833|2.0944|0.8907|
|8193|python|10579.1805|10201.6710|347.1740|24.7213|23.7238|0.7718|
|32767|cpp|45.0430|44.4770|1.8201|7.5886|7.0417|1.8219|
|32767|direct-checked|44.8775|44.1970|6.5566|4.9413|4.7302|0.2202|
|32767|direct-unchecked|45.1180|44.1360|0.5389|5.3551|4.8539|0.2338|
|32767|graph-unchecked|44.8430|43.9460|11.8520|5.1488|4.7495|0.3170|
|32767|python|11334.6245|10459.4000|392.8232|34.5926|32.7456|1.0431|
|32767|numpy|118.1480|108.6430|48.7826|75.4856|72.8145|52.7732|
|32768|direct-checked|45.9595|44.8880|2.7993|5.6985|5.1420|0.5310|
|32768|direct-unchecked|45.8690|44.2170|14.7509|5.4235|4.8765|0.3882|
|32768|graph-unchecked|45.3635|44.2870|1.0553|5.2573|4.9435|0.4827|
|32768|python|11514.0245|10498.7000|1157.4978|35.2737|33.5238|1.5690|
|32768|numpy|112.2645|108.3940|13.7940|72.6328|69.6810|2.5815|
|32768|cpp|43.7005|42.7240|38.3033|7.3967|6.9073|0.4438|
|32769|direct-unchecked|44.9730|43.9960|15.8001|4.9810|4.8461|0.1684|
|32769|graph-unchecked|44.5670|44.2360|50.0240|5.1431|4.8846|0.1521|
|32769|python|11330.0225|10432.5900|1510.3555|34.4175|32.4186|1.9038|
|32769|numpy|114.6175|110.1460|45.0226|84.2882|74.2240|8.8047|
|32769|cpp|43.4505|43.1150|18.7004|7.8636|7.1212|0.5605|
|32769|direct-checked|45.6190|44.3570|2.8167|4.8843|4.7389|0.1162|

[Method and replay](../bench/README.md#full-protocol-saxpy-boundary-remeasurement).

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

## Ordered rectangular floating-point correctness

6 distinct generated input texts across row and column loop orders, 66 native observations including the accepted compiler. Direct and graph code, baseline/native targets, explicit SLP and alternate unroll schedules were matched against an independent sequential binary64 model. Output is compared exactly (including zero sign); NaN sign and payload are not asserted. No timings are recorded.
The single-column case distinguishes a fused multiply-add from separately rounded arithmetic. Other cases exercise cancellation, odd strides, infinities and NaNs. The test compiles a deliberately reversed reduction and requires the oracle to reject its result.
[Raw outputs](verification/matvec-fp.json) · [Test](../tests/ir_matvec_fp.py) · [Archive checks](../tests/matvec_fp_checks.py).

## Rectangular matrix-vector accumulation

The [rectangular cohort](verification/matvec-bench.json) adds 9 distinct matrix-vector workloads. C++ and Axiom row and column loop orders use the same row-major storage and preserve increasing k operation order per output. The Python scalar follows the row order, while NumPy uses its library matmul then adds the dot to y, equivalent for these exact bounded integer-valued f64 inputs only. This library comparison is not a claim of general floating-point equivalence. Every output element matched the independent integer oracle, with one accepted-reference run and one warmup plus ten Hyperfine measured runs per mode per shape. All nine direct binaries matched the accepted compiler. The final record captures CPU model, logical/available CPUs, visible RAM, SIMD, OS and LLVM version; process timings include the common capture wrapper.

Across the original and extended suites there are 54 comparable distinct workloads, all now represented by ten-run Hyperfine cohorts. The earlier 15 seven-round SAXPY paired trials are preserved as historical exploratory measurements and are not additional workloads. No historical host metadata was backfilled.

9 of 9 direct unchecked row medians met the 1.3× C++ row target. Ratios compare within the exact same shape and trial cohort. Row and column loop orders are alternate implementations of each case, not additional cases.

|Rows×cols|Direct row / C++ row|Graph checked row / C++ row|Graph row / C++ row|SLP row / graph row|
|---|---:|---:|---:|---:|
|3×7|0.726×|0.726×|0.726×|1.000×|
|3×8|0.760×|0.760×|0.760×|1.000×|
|3×9|0.787×|0.787×|0.787×|1.000×|
|31×33|0.986×|0.997×|0.995×|0.999×|
|33×31|0.187×|0.163×|0.198×|0.892×|
|64×127|0.998×|0.998×|1.089×|0.917×|
|64×128|1.061×|0.997×|1.022×|0.980×|
|64×129|0.997×|1.000×|1.000×|1.142×|
|128×64|0.815×|0.820×|0.820×|1.000×|

|Rows×cols|C++ column / row|Graph column / row|SLP column / graph column|Graph checked column / C++ column|Python / C++ row|NumPy / C++ row|
|---|---:|---:|---:|---:|---:|---:|
|3×7|1.000×|1.001×|1.000×|0.725×|221.039×|210.201×|
|3×8|1.000×|1.001×|1.117×|0.763×|211.379×|180.553×|
|3×9|1.000×|1.000×|0.999×|0.787×|207.507×|164.089×|
|31×33|1.029×|0.637×|1.308×|0.615×|195.918×|4.146×|
|33×31|1.088×|3.183×|1.558×|0.580×|190.208×|4.166×|
|64×127|0.640×|0.549×|1.000×|0.935×|123.849×|0.583×|
|64×128|1.767×|1.645×|1.052×|1.035×|118.625×|0.559×|
|64×129|0.639×|0.594×|1.000×|1.009×|119.765×|0.564×|
|128×64|1.236×|1.486×|1.002×|0.986×|154.335×|0.686×|

Kernel and complete-process dispersion (ms). Each cell is median / sample stddev / minimum.

|Rows×cols|Mode|Kernel|Process (Hyperfine)|
|---|---|---:|---:|
|3×7|cpp-row|0.046615 / 0.000027 / 0.046590|1.998356 / 0.140711 / 1.796807|
|3×7|cpp-column|0.046610 / 0.017473 / 0.046600|1.762816 / 0.072442 / 1.694613|
|3×7|direct-row|0.033826 / 0.031089 / 0.033771|1.378772 / 0.217315 / 1.129442|
|3×7|graph-row-checked|0.033840 / 0.080853 / 0.033781|1.134089 / 0.112140 / 1.104103|
|3×7|graph-row|0.033821 / 0.000805 / 0.033761|1.208121 / 0.084503 / 1.109110|
|3×7|graph-row-slp|0.033836 / 0.017638 / 0.033811|1.252117 / 0.120451 / 1.135241|
|3×7|graph-column-checked|0.033811 / 0.000073 / 0.033781|1.166573 / 0.175117 / 1.119367|
|3×7|graph-column|0.033841 / 0.011281 / 0.033800|1.241596 / 0.075072 / 1.157905|
|3×7|graph-column-slp|0.033841 / 0.000064 / 0.033801|1.198230 / 0.115614 / 1.111885|
|3×7|python|10.303727 / 0.322429 / 10.067200|21.980103 / 0.317040 / 21.470996|
|3×7|numpy|9.798516 / 0.427190 / 9.570773|70.255882 / 11.262363 / 68.636392|
|3×8|cpp-column|0.053260 / 0.005301 / 0.053250|1.971777 / 0.284516 / 1.772601|
|3×8|direct-row|0.040496 / 0.007579 / 0.040451|1.232653 / 0.115047 / 1.123813|
|3×8|graph-row-checked|0.040476 / 0.006696 / 0.040431|1.284020 / 0.219724 / 1.153178|
|3×8|graph-row|0.040491 / 0.050993 / 0.040451|1.304241 / 0.116797 / 1.194971|
|3×8|graph-row-slp|0.040501 / 0.000021 / 0.040471|1.177660 / 0.364403 / 1.120078|
|3×8|graph-column-checked|0.040657 / 0.012611 / 0.040511|1.267109 / 0.118135 / 1.169212|
|3×8|graph-column|0.040517 / 0.027263 / 0.040491|1.436465 / 0.545273 / 1.188011|
|3×8|graph-column-slp|0.045263 / 0.000776 / 0.044397|1.797158 / 0.721387 / 1.364106|
|3×8|python|11.261195 / 0.178720 / 10.946186|21.544507 / 0.483995 / 20.979545|
|3×8|numpy|9.618986 / 0.307210 / 9.432786|72.239722 / 2.901303 / 67.967544|
|3×8|cpp-row|0.053275 / 0.000171 / 0.053250|1.768240 / 0.079134 / 1.729216|
|3×9|direct-row|0.047171 / 0.007599 / 0.047141|1.155151 / 0.100986 / 1.122631|
|3×9|graph-row-checked|0.047161 / 0.005678 / 0.047131|1.173999 / 0.155335 / 1.140559|
|3×9|graph-row|0.047171 / 0.005979 / 0.047151|1.171275 / 0.055523 / 1.123693|
|3×9|graph-row-slp|0.047161 / 0.005739 / 0.047132|1.151836 / 0.054555 / 1.122431|
|3×9|graph-column-checked|0.047161 / 0.000030 / 0.047091|1.131990 / 0.052638 / 1.116242|
|3×9|graph-column|0.047191 / 0.008690 / 0.047161|1.232096 / 0.089781 / 1.141440|
|3×9|graph-column-slp|0.047141 / 0.000816 / 0.047071|1.205387 / 0.094043 / 1.125736|
|3×9|python|12.431923 / 3.152113 / 12.056477|23.699235 / 14.081432 / 21.995422|
|3×9|numpy|9.830718 / 0.210504 / 9.497932|75.937048 / 6.749240 / 71.569021|
|3×9|cpp-row|0.059911 / 0.013765 / 0.059901|1.831866 / 0.090128 / 1.754083|
|3×9|cpp-column|0.059911 / 0.080102 / 0.059910|1.899422 / 0.355895 / 1.765570|
|31×33|graph-row-checked|0.084802 / 0.049402 / 0.083296|1.376520 / 0.132667 / 1.260249|
|31×33|graph-row|0.084617 / 0.026297 / 0.084047|1.311411 / 0.102080 / 1.175021|
|31×33|graph-row-slp|0.084527 / 0.000803 / 0.083726|1.325237 / 0.092097 / 1.210835|
|31×33|graph-column-checked|0.053786 / 0.015875 / 0.053691|1.211230 / 0.250680 / 1.168150|
|31×33|graph-column|0.053871 / 0.012738 / 0.053691|1.267044 / 0.103579 / 1.154489|
|31×33|graph-column-slp|0.070466 / 0.005985 / 0.070116|1.244331 / 0.089596 / 1.153598|
|31×33|python|16.657535 / 5.649010 / 15.920559|28.521021 / 5.940922 / 26.926654|
|31×33|numpy|0.352506 / 0.040937 / 0.331159|64.502824 / 2.215504 / 61.414981|
|31×33|cpp-row|0.085023 / 0.022904 / 0.084027|1.797303 / 0.104608 / 1.751529|
|31×33|cpp-column|0.087462 / 0.019497 / 0.087161|1.913032 / 0.108002 / 1.751840|
|31×33|direct-row|0.083796 / 0.024617 / 0.083045|1.250610 / 0.163382 / 1.177355|
|33×31|graph-row|0.016831 / 0.001516 / 0.013801|1.513116 / 0.083195 / 1.411917|
|33×31|graph-row-slp|0.015008 / 0.001488 / 0.012188|1.189046 / 0.113202 / 1.108981|
|33×31|graph-column-checked|0.053581 / 0.006507 / 0.053401|1.160889 / 0.112520 / 1.129672|
|33×31|graph-column|0.053571 / 0.005656 / 0.053481|1.227044 / 0.254683 / 1.145946|
|33×31|graph-column-slp|0.083456 / 0.006131 / 0.082995|1.177359 / 0.096601 / 1.158005|
|33×31|python|16.155066 / 0.525124 / 15.703610|27.279367 / 1.307552 / 26.609823|
|33×31|numpy|0.353798 / 0.041654 / 0.333512|64.563403 / 2.939850 / 59.483064|
|33×31|cpp-row|0.084934 / 0.005267 / 0.083956|1.898566 / 0.701290 / 1.794254|
|33×31|cpp-column|0.092399 / 0.031678 / 0.092089|2.035727 / 0.342944 / 1.774894|
|33×31|direct-row|0.015879 / 0.020113 / 0.012740|1.326063 / 1.050044 / 1.241961|
|33×31|graph-row-checked|0.013881 / 0.001661 / 0.013670|1.192752 / 0.078312 / 1.096322|
|64×127|graph-row-slp|0.141088 / 0.018584 / 0.139600|1.500666 / 0.200427 / 1.288842|
|64×127|graph-column-checked|0.084513 / 0.001529 / 0.084438|1.402734 / 0.232691 / 1.226709|
|64×127|graph-column|0.084532 / 0.006794 / 0.084397|1.445063 / 0.162325 / 1.224805|
|64×127|graph-column-slp|0.084537 / 0.049045 / 0.084437|1.359288 / 0.414317 / 1.234760|
|64×127|python|17.500183 / 4.209212 / 16.156994|31.529070 / 4.576199 / 28.711440|
|64×127|numpy|0.082414 / 0.016786 / 0.079590|63.735947 / 25.984555 / 61.556738|
|64×127|cpp-row|0.141303 / 0.005783 / 0.141153|2.373662 / 0.253772 / 1.855876|
|64×127|cpp-column|0.090371 / 0.000121 / 0.090196|2.054130 / 0.243237 / 1.845311|
|64×127|direct-row|0.141018 / 0.038627 / 0.140943|1.383570 / 0.169685 / 1.335782|
|64×127|graph-row-checked|0.141067 / 0.035017 / 0.140882|1.343695 / 0.092277 / 1.261311|
|64×127|graph-row|0.153857 / 0.078514 / 0.140983|1.365358 / 0.160430 / 1.292497|
|64×128|graph-column-checked|0.260914 / 0.074289 / 0.236566|1.815200 / 0.214859 / 1.366790|
|64×128|graph-column|0.240012 / 0.017041 / 0.237387|1.534568 / 0.416983 / 1.397657|
|64×128|graph-column-slp|0.252535 / 0.059423 / 0.237218|1.653607 / 0.209772 / 1.363775|
|64×128|python|16.932573 / 0.500834 / 16.382319|28.125867 / 0.652780 / 26.989865|
|64×128|numpy|0.079780 / 0.070898 / 0.077326|62.366363 / 35.944768 / 60.780488|
|64×128|cpp-row|0.142740 / 0.021982 / 0.142665|2.104962 / 0.136723 / 1.888887|
|64×128|cpp-column|0.252200 / 0.006330 / 0.249646|2.017641 / 0.086413 / 1.954476|
|64×128|direct-row|0.151504 / 0.032204 / 0.142375|1.403275 / 0.111936 / 1.348222|
|64×128|graph-row-checked|0.142364 / 0.033820 / 0.142224|1.379414 / 0.118991 / 1.256224|
|64×128|graph-row|0.145884 / 0.037320 / 0.142285|1.443731 / 0.301117 / 1.267841|
|64×128|graph-row-slp|0.142905 / 0.015694 / 0.142344|1.332609 / 0.187703 / 1.254841|
|64×129|graph-column|0.085900 / 0.012763 / 0.085809|1.315412 / 0.083491 / 1.224054|
|64×129|graph-column-slp|0.085915 / 0.006834 / 0.085809|1.335287 / 0.156934 / 1.216914|
|64×129|python|17.317058 / 1.988647 / 16.423777|29.585785 / 13.266012 / 28.744482|
|64×129|numpy|0.081503 / 0.001474 / 0.079029|66.030437 / 5.146336 / 62.376634|
|64×129|cpp-row|0.144592 / 0.069895 / 0.144468|2.109534 / 0.160616 / 1.866393|
|64×129|cpp-column|0.092449 / 0.033345 / 0.092349|2.035803 / 0.066731 / 1.965462|
|64×129|direct-row|0.144212 / 0.056107 / 0.144067|1.366334 / 0.092469 / 1.315763|
|64×129|graph-row-checked|0.144613 / 0.034643 / 0.144428|1.506556 / 0.240698 / 1.366208|
|64×129|graph-row|0.144658 / 0.041222 / 0.144498|1.415258 / 0.099576 / 1.327230|
|64×129|graph-row-slp|0.165129 / 0.018782 / 0.144487|1.357536 / 0.112731 / 1.297426|
|64×129|graph-column-checked|0.093326 / 0.047199 / 0.085839|1.387576 / 0.114903 / 1.223894|
|128×64|graph-column-slp|0.147387 / 0.025807 / 0.146942|1.486235 / 0.107676 / 1.310265|
|128×64|python|18.637071 / 2.825094 / 16.877773|32.106347 / 8.544901 / 29.667658|
|128×64|numpy|0.082835 / 0.018071 / 0.077627|65.652285 / 3.694441 / 62.974739|
|128×64|cpp-row|0.120757 / 0.045093 / 0.120482|2.106600 / 0.222057 / 1.883278|
|128×64|cpp-column|0.149210 / 0.016230 / 0.148834|2.051151 / 0.137066 / 1.844890|
|128×64|direct-row|0.098414 / 0.072421 / 0.097858|1.351902 / 0.114702 / 1.254871|
|128×64|graph-row-checked|0.099079 / 0.017294 / 0.098409|1.375673 / 0.166098 / 1.223093|
|128×64|graph-row|0.098994 / 0.037436 / 0.098468|1.363640 / 0.151008 / 1.231366|
|128×64|graph-row-slp|0.098994 / 0.018680 / 0.098438|1.327386 / 0.125968 / 1.222372|
|128×64|graph-column-checked|0.147167 / 0.029907 / 0.146822|1.368117 / 0.098158 / 1.280560|
|128×64|graph-column|0.147136 / 0.039781 / 0.147031|1.444662 / 0.126057 / 1.269954|

Initialization and full output are outside the kernel timer. All raw warmups, measured samples, process times, flags, oracle hashes and compiler identities are retained; loop order and SLP remain experimental alternatives, not an automatic policy. Shared-host data include short timer intervals. [Reproduction](../bench/README.md#rectangular-matrix-vector-accumulation).

## Repeated ordered dot products

The [dot cohort](verification/dot-bench.json) adds 9 distinct vector lengths, 990 full outputs including warmups and 9 accepted-reference executions. One input changes before each reduction. The independent integer oracle uses the analytic change in the dot contribution and compares the accumulated total and every final input element. The bound on all partial sums ensures exact binary64 arithmetic for these cases; NumPy is comparable on this integer-valued input range only. 9 of 9 direct unchecked native binaries matched the accepted reference bytes. Initialization and printing are outside the kernel timer; input updates and repeated reductions are inside. The same ten-run Hyperfine protocol, host metadata and pinned core apply. 9 of 9 direct unchecked medians met the 1.3× C++ target.

|Length|Direct / C++|Graph / C++|SLP / graph|No unroll / graph|Late unroll / graph|
|---:|---:|---:|---:|---:|---:|
|7|1.006×|0.981×|1.047×|2.393×|1.697×|
|8|0.921×|0.920×|1.110×|4.720×|0.984×|
|9|0.907×|0.901×|1.034×|1.508×|1.508×|
|31|1.010×|1.092×|0.880×|1.230×|1.136×|
|32|0.964×|0.979×|1.002×|1.803×|1.200×|
|33|1.009×|0.961×|1.073×|1.682×|1.403×|
|127|0.923×|0.923×|1.004×|1.208×|1.053×|
|128|0.997×|0.994×|1.015×|1.067×|1.000×|
|129|0.957×|1.011×|0.946×|1.140×|0.969×|

Kernel and complete-process dispersion (ms). Each cell is median / sample stddev / minimum.

|Length|Mode|Kernel|Process (Hyperfine)|
|---:|---|---:|---:|
|7|cpp|0.243026 / 0.023271 / 0.229766|2.138760 / 0.259447 / 1.905500|
|7|direct-checked|0.239686 / 0.009021 / 0.236796|1.468726 / 0.174476 / 1.342131|
|7|direct-unchecked|0.244413 / 0.027464 / 0.236957|1.679815 / 0.218841 / 1.349262|
|7|graph-checked|0.245394 / 0.020460 / 0.237347|1.405441 / 0.081082 / 1.323002|
|7|graph-unchecked|0.238444 / 0.033948 / 0.236937|1.392793 / 0.103158 / 1.332938|
|7|graph-slp|0.249701 / 0.077233 / 0.237207|1.452527 / 0.117403 / 1.332627|
|7|graph-none|0.570549 / 0.039001 / 0.515025|1.700195 / 0.131650 / 1.621071|
|7|graph-late|0.404675 / 0.018678 / 0.381545|1.601832 / 0.110334 / 1.505287|
|7|python|45.573123 / 7.592779 / 40.181395|57.054573 / 16.503980 / 51.704285|
|7|numpy|60.490311 / 2.156990 / 56.920921|123.924372 / 4.629917 / 115.236222|
|8|direct-checked|0.064793 / 0.015727 / 0.064718|1.261590 / 0.123519 / 1.169882|
|8|direct-unchecked|0.064888 / 0.029948 / 0.064808|1.319272 / 0.139484 / 1.157503|
|8|graph-checked|0.064783 / 0.031682 / 0.064767|1.346222 / 0.122206 / 1.199476|
|8|graph-unchecked|0.064798 / 0.001419 / 0.064728|1.290373 / 0.107790 / 1.176491|
|8|graph-slp|0.071923 / 0.000204 / 0.071478|1.300684 / 0.106765 / 1.210092|
|8|graph-none|0.305846 / 0.051140 / 0.283918|1.588191 / 0.167206 / 1.392046|
|8|graph-late|0.063776 / 0.032260 / 0.063615|1.282306 / 0.115173 / 1.196862|
|8|python|48.149016 / 4.196680 / 43.369315|60.018060 / 4.108603 / 55.375914|
|8|numpy|60.987705 / 2.042315 / 58.637856|132.037923 / 27.944041 / 121.830851|
|8|cpp|0.070441 / 0.032431 / 0.070396|1.971183 / 0.143932 / 1.756204|
|9|direct-unchecked|0.346036 / 0.014050 / 0.320001|1.671878 / 0.145163 / 1.471506|
|9|graph-checked|0.339692 / 0.038538 / 0.306041|1.658457 / 0.140836 / 1.431065|
|9|graph-unchecked|0.343723 / 0.027265 / 0.313292|1.735889 / 0.169274 / 1.484796|
|9|graph-slp|0.355355 / 0.045582 / 0.326862|1.665227 / 0.185361 / 1.433208|
|9|graph-none|0.518281 / 0.070271 / 0.393102|1.768863 / 0.123408 / 1.542433|
|9|graph-late|0.518341 / 0.064899 / 0.438250|1.736866 / 0.103379 / 1.643395|
|9|python|61.350937 / 12.531515 / 53.388992|73.520524 / 12.316095 / 65.873701|
|9|numpy|61.475873 / 3.489777 / 58.493627|130.646088 / 15.294081 / 124.625196|
|9|cpp|0.381555 / 0.063610 / 0.326772|2.145615 / 0.266845 / 2.018389|
|9|direct-checked|0.342607 / 0.021959 / 0.313642|1.526083 / 0.068069 / 1.415912|
|31|graph-checked|0.252911 / 0.031408 / 0.246821|1.462061 / 0.136071 / 1.349401|
|31|graph-unchecked|0.270327 / 0.021646 / 0.248885|1.555898 / 0.147253 / 1.390273|
|31|graph-slp|0.237758 / 0.077209 / 0.229947|1.506674 / 0.119598 / 1.368230|
|31|graph-none|0.332531 / 0.051881 / 0.300552|1.702509 / 0.193948 / 1.479297|
|31|graph-late|0.307178 / 0.023369 / 0.283196|1.491691 / 0.110107 / 1.437124|
|31|python|42.844876 / 4.554166 / 35.264880|54.865743 / 4.376994 / 47.703840|
|31|numpy|14.751076 / 0.405879 / 14.375126|77.892572 / 34.404082 / 71.802658|
|31|cpp|0.247502 / 0.011326 / 0.235134|2.098425 / 0.136028 / 1.913541|
|31|direct-checked|0.264073 / 0.022496 / 0.228914|1.521541 / 0.948401 / 1.328240|
|31|direct-unchecked|0.249862 / 0.013916 / 0.244899|1.441776 / 0.061399 / 1.368690|
|32|graph-unchecked|0.175058 / 0.024730 / 0.171378|1.388702 / 0.119654 / 1.292166|
|32|graph-slp|0.175474 / 0.058122 / 0.163747|1.378230 / 0.193073 / 1.303803|
|32|graph-none|0.315590 / 0.042409 / 0.295826|1.559248 / 0.125251 / 1.408451|
|32|graph-late|0.210021 / 0.020359 / 0.206260|1.466062 / 0.156341 / 1.354099|
|32|python|45.148853 / 7.653218 / 38.255744|60.841999 / 10.273577 / 51.703253|
|32|numpy|14.753456 / 0.950769 / 14.216076|75.750021 / 5.407198 / 71.738471|
|32|cpp|0.178870 / 0.097041 / 0.168554|1.989706 / 0.202147 / 1.852230|
|32|direct-checked|0.171453 / 0.015685 / 0.171418|1.409733 / 0.126693 / 1.280267|
|32|direct-unchecked|0.172425 / 0.038432 / 0.171378|1.333774 / 0.167450 / 1.266207|
|32|graph-checked|0.194833 / 0.226283 / 0.171198|2.073067 / 2.911356 / 1.296532|
|33|graph-slp|0.219065 / 0.012731 / 0.218859|1.408596 / 0.105645 / 1.340759|
|33|graph-none|0.343482 / 0.018330 / 0.343457|1.582118 / 0.106467 / 1.475081|
|33|graph-late|0.286551 / 0.021051 / 0.285359|1.506203 / 0.069689 / 1.393999|
|33|python|41.214296 / 3.785744 / 36.962614|52.833633 / 7.774172 / 48.089719|
|33|numpy|14.808614 / 0.471395 / 14.101605|74.779660 / 1.724490 / 72.608796|
|33|cpp|0.212465 / 0.009487 / 0.205069|1.923617 / 0.065974 / 1.886019|
|33|direct-checked|0.204302 / 0.010428 / 0.204047|1.334680 / 0.047253 / 1.310273|
|33|direct-unchecked|0.214478 / 0.018557 / 0.204017|1.367920 / 0.087365 / 1.294630|
|33|graph-checked|0.204728 / 0.012061 / 0.204078|1.377459 / 0.042873 / 1.306147|
|33|graph-unchecked|0.204193 / 0.013516 / 0.204057|1.352442 / 0.044940 / 1.299066|
|127|graph-none|0.357043 / 0.053074 / 0.336888|1.675844 / 0.245968 / 1.506148|
|127|graph-late|0.311044 / 0.030354 / 0.292581|1.502727 / 0.073190 / 1.422341|
|127|python|38.307609 / 4.051401 / 33.314135|50.252842 / 4.005512 / 46.337556|
|127|numpy|3.852406 / 1.027844 / 3.669876|67.239471 / 17.983271 / 63.816376|
|127|cpp|0.320227 / 0.138393 / 0.295545|2.277264 / 8.415532 / 2.065110|
|127|direct-checked|0.394859 / 0.104501 / 0.295415|1.892796 / 0.233402 / 1.612658|
|127|direct-unchecked|0.295470 / 0.016092 / 0.294353|1.627385 / 0.711247 / 1.455592|
|127|graph-checked|0.296392 / 0.032451 / 0.295465|1.583660 / 0.091024 / 1.430925|
|127|graph-unchecked|0.295489 / 0.074990 / 0.295385|1.534436 / 0.098544 / 1.411014|
|127|graph-slp|0.296731 / 0.033489 / 0.295445|1.513930 / 0.105973 / 1.438386|
|128|graph-late|0.287603 / 0.014671 / 0.287593|1.516710 / 0.089286 / 1.423013|
|128|python|35.527000 / 4.497632 / 32.736939|47.030217 / 4.553779 / 44.280582|
|128|numpy|3.870689 / 0.229954 / 3.545629|65.344297 / 1.236909 / 63.706425|
|128|cpp|0.289221 / 0.011135 / 0.287613|2.162446 / 0.095197 / 1.999731|
|128|direct-checked|0.293457 / 0.069478 / 0.287593|1.422021 / 0.087748 / 1.399848|
|128|direct-unchecked|0.288489 / 0.011615 / 0.287593|1.493664 / 0.110045 / 1.402632|
|128|graph-checked|0.289190 / 0.010348 / 0.287593|1.426754 / 0.051966 / 1.397584|
|128|graph-unchecked|0.287613 / 0.008344 / 0.287603|1.429813 / 0.037566 / 1.403052|
|128|graph-slp|0.291869 / 0.031080 / 0.287593|1.485722 / 0.093235 / 1.386818|
|128|graph-none|0.306917 / 0.026706 / 0.289737|1.482578 / 0.119363 / 1.440890|
|129|python|38.399655 / 6.687127 / 31.118772|49.898261 / 6.841991 / 42.031955|
|129|numpy|3.770137 / 0.129222 / 3.562184|66.904031 / 2.555875 / 62.271976|
|129|cpp|0.309150 / 0.032551 / 0.295795|2.099422 / 0.225846 / 2.009806|
|129|direct-checked|0.317493 / 0.054149 / 0.295825|1.699425 / 0.226314 / 1.398787|
|129|direct-unchecked|0.295851 / 0.011825 / 0.295815|1.426764 / 0.095283 / 1.380218|
|129|graph-checked|0.297593 / 0.021381 / 0.295775|1.502368 / 0.225995 / 1.416584|
|129|graph-unchecked|0.312681 / 0.017078 / 0.295825|1.548247 / 0.157233 / 1.401972|
|129|graph-slp|0.295841 / 0.009929 / 0.295766|1.517621 / 0.215919 / 1.470184|
|129|graph-none|0.356302 / 0.012159 / 0.338219|1.472443 / 0.090163 / 1.443063|
|129|graph-late|0.303072 / 0.036191 / 0.295044|1.457245 / 0.196685 / 1.403994|

Static arithmetic instructions between the timer calls for lengths 32 and 33. These are code-shape counts, not executed instruction counts.

|Length|Mode|Scalar adds|Packed adds|Scalar multiplies|Packed multiplies|
|---:|---|---:|---:|---:|---:|
|32|cpp|136|0|48|24|
|32|direct-unchecked|136|0|80|0|
|32|graph-unchecked|136|0|80|0|
|32|graph-slp|136|0|48|24|
|32|graph-none|3|0|1|0|
|32|graph-late|68|0|64|0|
|33|cpp|136|0|60|24|
|33|direct-unchecked|140|0|84|0|
|33|graph-unchecked|140|0|84|0|
|33|graph-slp|136|0|60|24|
|33|graph-none|3|0|1|0|
|33|graph-late|70|0|66|0|

[Raw assembly](verification/dot-codegen.json).

These shared-host measurements compare specific implementations and input shapes, with short kernel intervals, process overhead and possible host noise. They do not justify automatic enabling of a graph scheduling option. [Reproduction](../bench/README.md#repeated-ordered-dot-products).

## Repeated five-point stencils

The [stencil cohort](verification/stencil-bench.json) adds 9 distinct interior widths with 256 interior rows, 990 full outputs including warmups, and 9 accepted-reference executions. Physical extents include a one-cell fixed halo. The ten double-buffered steps use the existing weighted stencil (center 4, each neighbor 1, divide by 8). The independent exact integer recurrence tracks numerators over powers of eight and checks every final cell, including fixed nonzero boundaries. The binary64 bound covers every product, partial sum and scaled output. C++, scalar Python and NumPy compute the same dyadic operation; NumPy is not a general reference for arbitrary floating-point inputs. Initialization and complete-output printing are outside the kernel timer, but included in the process measurement. 9 of 9 direct unchecked binaries match the accepted reference bytes. 9 of 9 direct unchecked kernel medians met the 1.3× C++ target.

|Interior width|Direct / C++|Graph / C++|SLP / graph|No unroll / graph|Late unroll / graph|
|---:|---:|---:|---:|---:|---:|
|7|0.900×|0.897×|0.999×|0.212×|0.214×|
|8|0.872×|0.874×|1.003×|0.199×|0.159×|
|9|0.876×|0.876×|1.000×|0.326×|0.145×|
|31|1.058×|1.054×|0.999×|1.003×|0.991×|
|32|1.079×|1.101×|0.999×|0.973×|0.982×|
|33|1.022×|1.043×|0.988×|0.975×|0.980×|
|127|1.026×|1.014×|1.004×|0.990×|1.008×|
|128|1.060×|1.047×|0.996×|1.000×|0.996×|
|129|0.976×|1.142×|0.881×|0.856×|0.861×|

Kernel and complete-process dispersion (ms). Each cell is median / sample stddev / minimum.

|Interior width|Mode|Kernel|Process (Hyperfine)|
|---:|---|---:|---:|
|7|cpp|0.035799 / 0.015741 / 0.035704|2.341451 / 0.136617 / 1.988464|
|7|direct-checked|0.032283 / 0.006317 / 0.032138|1.874572 / 0.297576 / 1.646981|
|7|direct-unchecked|0.032209 / 0.047158 / 0.031988|1.810497 / 0.241333 / 1.566689|
|7|graph-checked|0.032239 / 0.010482 / 0.032118|1.692303 / 0.271907 / 1.568461|
|7|graph-unchecked|0.032119 / 0.025266 / 0.031918|1.666770 / 0.107788 / 1.596424|
|7|graph-slp|0.032088 / 0.001253 / 0.031988|1.696465 / 0.337747 / 1.567751|
|7|graph-none|0.006795 / 0.000139 / 0.006560|1.747181 / 0.191340 / 1.625068|
|7|graph-late|0.006870 / 0.000793 / 0.006559|1.916261 / 0.311740 / 1.647040|
|7|python|2.315782 / 0.700752 / 2.113713|15.014786 / 1.040826 / 13.819781|
|7|numpy|0.222951 / 0.025627 / 0.201374|74.663213 / 8.299035 / 65.033902|
|8|direct-checked|0.035914 / 0.033700 / 0.035804|1.832589 / 0.076506 / 1.740981|
|8|direct-unchecked|0.035849 / 0.000083 / 0.035774|1.886501 / 0.144197 / 1.736285|
|8|graph-checked|0.035974 / 0.084904 / 0.035794|1.955680 / 0.207830 / 1.725118|
|8|graph-unchecked|0.035924 / 0.016339 / 0.035814|1.849651 / 0.111817 / 1.667602|
|8|graph-slp|0.036014 / 0.003154 / 0.035784|1.834217 / 0.495281 / 1.626900|
|8|graph-none|0.007151 / 0.000820 / 0.007091|1.680330 / 0.087526 / 1.578357|
|8|graph-late|0.005713 / 0.000623 / 0.005589|1.798674 / 0.192889 / 1.620440|
|8|python|2.675939 / 0.317836 / 2.407085|16.536853 / 0.659265 / 15.438489|
|8|numpy|0.316752 / 0.084516 / 0.230036|79.063975 / 15.789730 / 69.937968|
|8|cpp|0.041117 / 0.003374 / 0.041032|2.034119 / 0.542898 / 1.935515|
|9|direct-unchecked|0.040556 / 0.011796 / 0.040331|1.922385 / 0.669970 / 1.736956|
|9|graph-checked|0.040311 / 0.000141 / 0.040241|1.873797 / 0.155675 / 1.703075|
|9|graph-unchecked|0.040531 / 0.040090 / 0.040311|1.942525 / 0.256883 / 1.692549|
|9|graph-slp|0.040536 / 0.030479 / 0.040270|2.085576 / 0.249208 / 1.859630|
|9|graph-none|0.013195 / 0.000227 / 0.013030|1.940167 / 0.195409 / 1.699990|
|9|graph-late|0.005874 / 0.000110 / 0.005699|1.953697 / 0.121611 / 1.744567|
|9|python|3.009371 / 0.422402 / 2.686325|17.211641 / 0.953158 / 15.265267|
|9|numpy|0.258294 / 0.108513 / 0.237257|80.215835 / 8.563558 / 62.998798|
|9|cpp|0.046280 / 0.081454 / 0.046109|2.116167 / 0.269111 / 1.945169|
|9|direct-checked|0.040551 / 0.078808 / 0.040311|2.488017 / 0.859914 / 1.857327|
|31|graph-checked|0.025484 / 0.000327 / 0.025078|3.258342 / 0.597998 / 2.976833|
|31|graph-unchecked|0.025383 / 0.006329 / 0.025058|2.936517 / 0.086420 / 2.863162|
|31|graph-slp|0.025348 / 0.000267 / 0.025128|3.001245 / 0.096299 / 2.929131|
|31|graph-none|0.025458 / 0.000373 / 0.025127|3.125146 / 0.590372 / 2.958565|
|31|graph-late|0.025148 / 0.000222 / 0.024878|2.984319 / 0.088086 / 2.797903|
|31|python|9.128962 / 0.284202 / 8.946183|27.920276 / 2.434309 / 25.632400|
|31|numpy|0.391685 / 0.061764 / 0.366252|71.808012 / 34.830316 / 68.863702|
|31|cpp|0.024081 / 0.001917 / 0.023816|2.328537 / 0.435682 / 2.165662|
|31|direct-checked|0.025429 / 0.000303 / 0.025088|2.971581 / 0.210787 / 2.744473|
|31|direct-unchecked|0.025484 / 0.000600 / 0.025218|3.583567 / 1.548260 / 2.806857|
|32|graph-unchecked|0.026520 / 0.000514 / 0.025809|3.121456 / 0.162693 / 2.960318|
|32|graph-slp|0.026500 / 0.000410 / 0.025889|3.186139 / 0.268649 / 2.922881|
|32|graph-none|0.025794 / 0.000627 / 0.025328|3.179953 / 0.157827 / 2.991395|
|32|graph-late|0.026045 / 0.000328 / 0.025278|3.503005 / 0.313265 / 3.082933|
|32|python|9.832963 / 1.588165 / 9.429050|28.497139 / 2.160425 / 27.846394|
|32|numpy|0.428431 / 0.157579 / 0.387894|79.514055 / 15.184363 / 69.455604|
|32|cpp|0.024097 / 0.000291 / 0.023756|2.292853 / 0.750970 / 2.169707|
|32|direct-checked|0.026460 / 0.000468 / 0.025689|3.060760 / 0.875154 / 2.884243|
|32|direct-unchecked|0.025989 / 0.000463 / 0.025578|2.979267 / 0.201861 / 2.888059|
|32|graph-checked|0.026460 / 0.016618 / 0.025889|2.947965 / 0.420329 / 2.851355|
|33|graph-slp|0.026620 / 0.000325 / 0.026049|3.275808 / 0.232416 / 2.983192|
|33|graph-none|0.026270 / 0.000239 / 0.025849|3.362985 / 0.345477 / 2.982131|
|33|graph-late|0.026385 / 0.001045 / 0.025969|3.048887 / 0.285476 / 2.815510|
|33|python|10.116435 / 1.015259 / 9.539585|27.894851 / 2.190425 / 26.988381|
|33|numpy|0.459818 / 0.286948 / 0.427474|79.412436 / 11.479416 / 71.257716|
|33|cpp|0.025813 / 0.000311 / 0.025369|2.290825 / 0.147449 / 2.213673|
|33|direct-checked|0.026385 / 0.009647 / 0.025929|3.081365 / 1.116068 / 2.831974|
|33|direct-unchecked|0.026390 / 0.000421 / 0.026069|2.959267 / 0.134330 / 2.853417|
|33|graph-checked|0.026706 / 0.009514 / 0.026330|3.541393 / 1.357675 / 3.020189|
|33|graph-unchecked|0.026936 / 0.000245 / 0.026590|3.343966 / 0.239484 / 2.943592|
|127|graph-none|0.106295 / 0.023982 / 0.104748|7.907644 / 0.636224 / 7.364290|
|127|graph-late|0.108138 / 0.016731 / 0.105209|8.722365 / 1.759794 / 7.506664|
|127|python|40.398580 / 7.664967 / 37.511698|73.856515 / 15.949399 / 70.715259|
|127|numpy|2.114474 / 0.158980 / 1.934793|94.285635 / 4.732842 / 89.983977|
|127|cpp|0.105880 / 0.016947 / 0.104527|3.580878 / 0.430982 / 3.420190|
|127|direct-checked|0.106841 / 0.012659 / 0.104717|8.702470 / 1.953058 / 7.531712|
|127|direct-unchecked|0.108619 / 0.024625 / 0.105479|8.326904 / 1.084840 / 7.632764|
|127|graph-checked|0.107793 / 0.031834 / 0.105879|8.120914 / 4.127445 / 7.594677|
|127|graph-unchecked|0.107326 / 0.030706 / 0.106090|8.592985 / 0.945817 / 7.938454|
|127|graph-slp|0.107798 / 0.017703 / 0.106019|8.114408 / 0.820491 / 7.556149|
|128|graph-late|0.098834 / 0.020617 / 0.097948|9.206604 / 22.124161 / 7.932214|
|128|python|39.801345 / 3.838726 / 36.403049|77.308882 / 7.992027 / 68.476038|
|128|numpy|1.201279 / 0.685963 / 1.139676|90.754457 / 6.586300 / 85.983052|
|128|cpp|0.094848 / 0.010846 / 0.093932|3.868736 / 1.742491 / 3.580161|
|128|direct-checked|0.100190 / 0.051203 / 0.098038|7.931940 / 0.238282 / 7.547616|
|128|direct-unchecked|0.100577 / 0.010352 / 0.098999|8.000388 / 0.315566 / 7.595958|
|128|graph-checked|0.099319 / 0.027188 / 0.098278|7.908123 / 0.243659 / 7.598713|
|128|graph-unchecked|0.099279 / 0.016200 / 0.098398|7.783352 / 0.200773 / 7.545443|
|128|graph-slp|0.098834 / 0.000968 / 0.097907|7.862500 / 0.365006 / 7.437401|
|128|graph-none|0.099300 / 0.027744 / 0.097617|7.687401 / 0.250414 / 7.238220|
|129|python|39.063626 / 1.852705 / 37.683342|71.262594 / 2.867334 / 67.953471|
|129|numpy|1.272261 / 0.179784 / 1.162220|92.484921 / 18.082729 / 87.567646|
|129|cpp|0.101763 / 0.036668 / 0.099259|4.370291 / 0.353262 / 3.972211|
|129|direct-checked|0.102594 / 0.024779 / 0.099920|8.162592 / 2.162106 / 7.820898|
|129|direct-unchecked|0.099285 / 0.000944 / 0.098418|7.668592 / 0.461441 / 7.444261|
|129|graph-checked|0.101778 / 0.074770 / 0.098788|8.554963 / 0.468874 / 7.591271|
|129|graph-unchecked|0.116210 / 0.018647 / 0.099891|8.120840 / 0.649599 / 7.659234|
|129|graph-slp|0.102324 / 0.032923 / 0.099550|7.909576 / 1.203876 / 7.443799|
|129|graph-none|0.099510 / 0.001700 / 0.097777|9.899220 / 18.688952 / 7.339062|
|129|graph-late|0.100036 / 0.020105 / 0.098639|8.050333 / 0.362054 / 7.550680|

Static code shape for the two captured widths: the outlined step body when called, otherwise the timed inlined window. Counts are static instructions, not dynamic executed operations.

|Interior width|Mode|Static step calls in caller|Body instructions|Gather|Scatter|Packed adds|Packed multiplies|
|---:|---|---:|---:|---:|---:|---:|---:|
|8|direct-unchecked|10|681|136|32|128|64|
|8|graph-unchecked|10|681|136|32|128|64|
|8|graph-slp|10|681|136|32|128|64|
|8|graph-none|0|29|0|0|8|4|
|8|graph-late|0|263|0|0|128|64|
|32|direct-unchecked|0|2285|0|0|1280|640|
|32|graph-unchecked|0|2285|0|0|1280|640|
|32|graph-slp|0|2285|0|0|1280|640|
|32|graph-none|0|48|0|0|8|4|
|32|graph-late|0|463|0|0|256|128|

[Raw assembly](verification/stencil-codegen.json).

Actual allocation placement can differ by language and size; output formatting affects process times, especially for wide fields. These are shared-host, pinned-core measurements of specific shapes and implementation choices, not hardware-cache measurements or a general profitability policy. [Reproduction](../bench/README.md#repeated-five-point-stencils).

## Precision-sensitive stencil differential checks

6 distinct generated cases checked all cells after each stencil step, with 78 native observations (including the accepted O0 reference). The ordered binary64 oracle includes cancellation, signed zeros, subnormal values, infinities and NaN classification, as well as nonmultiple interior widths. NaN sign and payload are not asserted. A deliberately reordered compiled stencil is rejected by the oracle. The cases cover direct and typed graph paths, checked/unchecked operation and explicit unroll/SLP policies. They are correctness checks and are not extra benchmark shapes or proof of automatic scheduling profitability.

[Raw outputs](verification/stencil-fp.json) · [Test](../tests/ir_stencil_fp.py) · [Archive checks](../tests/stencil_fp_checks.py).

## SAXPY initialization sensitivity control

The [paired archive](verification/saxpy-runtime-control.json) repeats 7 existing SAXPY shapes with constant and runtime-dependent initialization, six native modes, one warmup and ten measured samples per mode (924 full-output checks plus 14 accepted-reference runs). The runtime variant reads a monotonic clock before timing and adds an optimizer-opaque bias to the input pattern. The printed bias must be zero for every observation, so both observed variants have identical numerical inputs and expected outputs on the supported Linux host. The extra clock read and marker are outside the kernel timer. This is a control, not general runtime input support or a new distinct workload. All direct/reference executable pairs also matched exactly.

|Length|Initialization|C++ median (µs)|Direct/C++|Graph/C++|SLP/C++|Late/C++|SLP+late/C++|
|---:|---|---:|---:|---:|---:|---:|---:|
|7|constant|6.695|1.088×|1.091×|1.087×|9.486×|9.058×|
|7|runtime|6.670|1.166×|1.167×|1.000×|9.649×|9.095×|
|8|constant|6.690|1.257×|1.255×|1.256×|1.000×|1.000×|
|8|runtime|6.670|1.333×|1.333×|1.333×|0.999×|1.000×|
|9|constant|6.691|1.418×|1.419×|1.419×|5.049×|8.291×|
|9|runtime|6.670|1.499×|1.499×|1.499×|1.125×|1.227×|
|31|constant|2.564|3.287×|3.281×|2.113×|3.531×|3.890×|
|31|runtime|2.523|6.804×|6.802×|3.201×|3.280×|3.963×|
|32|constant|2.273|3.703×|3.699×|1.280×|3.871×|3.893×|
|32|runtime|2.243|7.941×|7.939×|1.000×|2.527×|2.538×|
|33|constant|2.554|3.569×|3.555×|1.286×|2.461×|2.460×|
|33|runtime|2.514|7.244×|7.246×|1.004×|2.380×|2.125×|
|2048|constant|26.380|1.248×|1.210×|1.211×|1.230×|1.210×|
|2048|runtime|26.279|0.830×|1.217×|1.023×|0.834×|0.833×|

Static LLVM IR operations in the textual window between the two timed clock calls. These counts do not measure dynamic execution; code layout, loop unrolling and vector width differ. The [compressed raw LLVM IR, assembly and remarks](verification/saxpy-runtime-codegen.json.gz) retain the original evidence for both selected widths.

|Length|Initialization|Mode|Scalar fadd|Vector fadd|Sum of vector fadd lanes|Vector loads|Vector stores|
|---:|---|---|---:|---:|---:|---:|---:|
|32|constant|cpp|0|256|2048|8|4|
|32|constant|direct-unchecked|216|0|0|0|0|
|32|constant|graph|216|0|0|0|0|
|32|constant|slp|0|64|2048|0|0|
|32|constant|late|0|64|512|128|64|
|32|constant|slp-late|0|64|512|128|64|
|32|runtime|cpp|0|256|2048|8|4|
|32|runtime|direct-unchecked|256|0|0|0|0|
|32|runtime|graph|256|0|0|0|0|
|32|runtime|slp|0|64|2048|0|0|
|32|runtime|late|0|64|512|128|64|
|32|runtime|slp-late|0|64|512|128|64|
|2048|constant|cpp|0|64|512|128|64|
|2048|constant|direct-unchecked|0|64|512|128|64|
|2048|constant|graph|0|64|512|128|64|
|2048|constant|slp|0|64|512|128|64|
|2048|constant|late|0|64|512|128|64|
|2048|constant|slp-late|0|64|512|128|64|
|2048|runtime|cpp|0|64|512|128|64|
|2048|runtime|direct-unchecked|0|64|512|128|64|
|2048|runtime|graph|0|64|512|128|64|
|2048|runtime|slp|0|64|512|128|64|
|2048|runtime|late|0|64|512|128|64|
|2048|runtime|slp-late|0|64|512|128|64|

In particular, constant-folding sensitivity does not imply an input-dependent profitability rule. Grouped shared-host samples and extremely short kernels limit causal conclusions; the runtime guard only varies compile-time knowledge, not the observed input values. [Reproduction](../bench/README.md#saxpy-initialization-sensitivity-control) · [Archive checks](../tests/saxpy_runtime_checks.py).

## Source-located optimization remarks

5 focused modes (including an outlined worker), 56 baseline/candidate corpus comparisons, and 24 optimization-level comparisons were checked. The focused SAXPY modes compare LLVM IR, assembly and native binary bytes with remarks disabled/enabled and independently verify output. The worker case compares LLVM IR and executes the generated callback. Corpus comparisons verify identical emitted LLVM IR; level comparisons verify identical LLVM IR with remarks off/on at O0–O3. A real pre-change compiler failed on the missing initialization-loop anchor. Temporary line metadata is stripped before emission. A source-unavailable remark is not an invented location. No new workload or timing result is inferred. [Raw record](verification/remarks-locations.json) · [Artifact test](../tests/remarks_locations.py) · [Archive checks](../tests/remarks_evidence_checks.py).

## Locating the short SAXPY regression

30 source-located observations replay the exact previously timed native binaries for lengths 31–33, both input-knowledge variants and five Axiom native modes. The baseline compiler and runtime archive were matched; every baseline and current executable matched its archived timed executable byte-for-byte, the current plain and remarks artifacts matched, and every numerical output matched the independent oracle. No new timing or distinct workload identities are claimed. The loop-vectorizer reports initialization vectorization separately from the kernel’s ordered-floating-point diagnostic; SLP remarks may lack locations. Late unrolling reports kernel vectorization. Whole-module instruction counts are static, not a dynamic execution cost. The older text window between timer calls misses some late-unroll blocks at lengths 31 and 33. A separate compiler/runtime build with GCC had different linked binaries despite matching assembly in the 32-element cases; those were not treated as the timed cohort. The matched Clang build retains the baseline runtime identity.

|Length|Initialization|Mode|Whole IR scalar fadd|Whole IR vector fadd|Text-window scalar fadd|Text-window vector fadd|
|---:|---|---|---:|---:|---:|---:|
|31|constant|graph|216|0|216|0|
|31|constant|slp|208|16|208|16|
|31|constant|late|24|56|0|0|
|31|runtime|graph|248|0|248|0|
|31|runtime|slp|240|16|240|16|
|31|runtime|late|24|56|0|0|
|32|constant|graph|216|0|216|0|
|32|constant|slp|0|64|0|64|
|32|constant|late|0|64|0|64|
|32|runtime|graph|256|0|256|0|
|32|runtime|slp|0|64|0|64|
|32|runtime|late|0|64|0|64|
|33|constant|graph|224|0|224|0|
|33|constant|slp|64|64|64|64|
|33|constant|late|16|64|0|0|
|33|runtime|graph|264|0|264|0|
|33|runtime|slp|64|64|64|64|
|33|runtime|late|16|64|0|0|

The residual scalar operations at length 31 accompany the earlier SLP slowdown, but a static shape is not causal evidence. The exact historical timing binaries permit a controlled interpretation of the code-shape record, not an automatic profitability rule. [Matched raw record](verification/saxpy-source-locations.json.gz) · [Reproduction](../bench/README.md#locate-the-short-saxpy-regression) · [Archive checks](../tests/saxpy_location_checks.py).

## Physical padding sensitivity at logical SAXPY length 31

The existing length-31 workload holds logical outputs and repeats fixed. Compact storage has 31 elements/updates, larger storage has 32 elements/31 updates, and the active arm has 32 elements/updates. The extra lane starts at a finite nonzero sentinel and receives the checked runtime bias (zero on this host). All 24 configurations have ten measured native process samples and one warmup, and all six sources were independently run through the accepted direct compiler. Every logical value, sentinel and bias is checked. These are interleaved pinned-core sensitivity samples, not additional Hyperfine workload identities. Wall time includes process launch and capture. LLVM counts cover the entire module and are not executed instruction counts.

|Initialization|Arm|Route|Kernel median µs|Kernel min–max µs|Process median ms|Static scalar fadds|Static vector fadds (widths)|
|---|---|---|---:|---:|---:|---:|---|
|constant|compact|cpp|2.594|2.553–2.754|2.390|64|320 (2, 4, 8)|
|constant|compact|direct|8.387|8.342–10.976|1.691|216|0 (none)|
|constant|compact|graph|8.387|8.362–10.436|1.758|216|0 (none)|
|constant|compact|slp|5.368|5.328–69.535|1.736|208|16 (16)|
|constant|storage|cpp|2.594|2.584–2.794|2.562|64|320 (2, 4, 8)|
|constant|storage|direct|8.397|8.342–10.986|1.659|216|0 (none)|
|constant|storage|graph|8.413|8.362–8.533|1.834|216|0 (none)|
|constant|storage|slp|5.403|5.328–5.899|1.730|208|16 (16)|
|constant|active|cpp|2.264|2.263–2.384|2.588|0|256 (8)|
|constant|active|direct|8.387|8.352–8.513|1.767|216|0 (none)|
|constant|active|graph|8.383|8.352–34.112|1.708|216|0 (none)|
|constant|active|slp|5.458|5.338–5.899|1.685|208|16 (16)|
|runtime|compact|cpp|2.574|2.564–2.944|2.876|64|320 (2, 4, 8)|
|runtime|compact|direct|17.672|17.566–17.877|1.784|248|0 (none)|
|runtime|compact|graph|17.757|17.556–17.957|1.736|248|0 (none)|
|runtime|compact|slp|8.267|7.762–120.912|1.779|240|16 (16)|
|runtime|storage|cpp|2.614|2.573–13.280|3.012|64|320 (2, 4, 8)|
|runtime|storage|direct|17.737|17.577–21.923|1.727|248|0 (none)|
|runtime|storage|graph|17.757|17.596–17.897|1.690|248|0 (none)|
|runtime|storage|slp|8.623|7.752–53.511|1.800|240|16 (16)|
|runtime|active|cpp|2.243|2.233–4.627|2.410|0|256 (8)|
|runtime|active|direct|18.327|18.177–88.733|1.706|256|0 (none)|
|runtime|active|graph|18.268|18.157–18.578|1.719|256|0 (none)|
|runtime|active|slp|9.229|8.172–12.349|1.894|256|16 (16)|

The source-level control is not a general legality or profitability rule: the additional active lane changes physical work, and arbitrary input values, signed zeros, aliases and bounds can make a transformation invalid. Large outliers remain in the raw samples. The Axiom compiler’s default is unchanged. [Raw evidence](verification/saxpy-padding-control.json.gz) · [Protocol](../bench/README.md#logical-length-31-with-a-physical-padding-lane) · [Archive checks](../tests/saxpy_padding_checks.py).

## Same-value initialization store control

Eight generated programs repeat neither, either, or both known same-value local array writes after uniform physical length-32 initialization. Both constant and runtime initialization use the same full logical oracle, including the natural final guard and checked zero bias. All 48 complete outputs (accepted direct and five current routes per program) passed. The typed graph retains each explicit store before and after the scalar passes, and checked O0 LLVM retains the corresponding explicit element addresses. This record includes no new timing comparison or workload identities; counts are static, whole-module LLVM IR.

|Initialization|Repeat a|Repeat b|Route|Array stores in graph|Explicit index-31 addresses|Scalar fadds|Vector fadds (widths)|
|---|---|---|---|---:|---:|---:|---|
|constant|False|False|slp|3|0|0|64 (32)|
|constant|False|False|late|3|0|0|64 (8)|
|constant|False|False|slp-late|3|0|0|64 (8)|
|constant|False|True|slp|4|1|208|16 (16)|
|constant|False|True|late|4|1|0|64 (8)|
|constant|False|True|slp-late|4|1|0|64 (8)|
|constant|True|False|slp|4|1|208|16 (16)|
|constant|True|False|late|4|1|0|64 (8)|
|constant|True|False|slp-late|4|1|0|64 (8)|
|constant|True|True|slp|5|2|208|16 (16)|
|constant|True|True|late|5|2|0|64 (8)|
|constant|True|True|slp-late|5|2|0|64 (8)|
|runtime|False|False|slp|3|0|0|64 (32)|
|runtime|False|False|late|3|0|0|64 (8)|
|runtime|False|False|slp-late|3|0|0|64 (8)|
|runtime|False|True|slp|4|1|256|16 (16)|
|runtime|False|True|late|4|1|0|64 (8)|
|runtime|False|True|slp-late|4|1|0|64 (8)|
|runtime|True|False|slp|4|1|0|64 (32)|
|runtime|True|False|late|4|1|0|64 (8)|
|runtime|True|False|slp-late|4|1|0|64 (8)|
|runtime|True|True|slp|5|2|256|16 (16)|
|runtime|True|True|late|5|2|0|64 (8)|
|runtime|True|True|slp-late|5|2|0|64 (8)|

These source-controlled writes are redundant only under the explicit local initialization and bounds conditions. Late loop scheduling restores a different code shape, not a measured speedup. The default policy remains unchanged. [Raw evidence](verification/saxpy-redundant-store.json.gz) · [Protocol](../bench/README.md#isolate-same-value-initialization-stores) · [Archive checks](../tests/saxpy_store_checks.py).

## Stencil initialization-store LLVM shape controls

|Source case|Optimization|Graph stores removed|Float store sites off/on|Identical LLVM IR|
|---|---|---:|---|---|
|stencil-single-interior|-O0|1|7 / 6|False|
|stencil-single-interior|-O3|1|0 / 0|True|
|stencil-changed-boundary|-O0|0|7 / 7|True|
|stencil-changed-boundary|-O3|0|0 / 0|True|
|stencil-tail-first|-O0|1|7 / 6|False|
|stencil-tail-first|-O3|1|31 / 30|False|
|stencil-runtime-initialization|-O0|0|7 / 7|True|
|stencil-runtime-initialization|-O3|0|44 / 44|True|

Store sites are static scalar or fixed-vector double LLVM store instructions, not executed stores or timing. Each pair uses the same checked graph path and changes only the opt-in proof flag. An identical O3 IR result illustrates an optimization already achieved by LLVM; reduced store sites are not evidence of speedup. [Raw LLVM pairs](verification/stencil-rse-llvm.json.gz) · [Reproduction](../scripts/stencil_rse_shape.py).

## Matched stencil initialization-proof timing (exploratory)

One warmup and ten adjacent balanced off/on pairs per case; all cells checked against an exact integer oracle. The timer covers initialization plus six sweeps; process time includes launch and capture. Paired differences are calculated within each round and are not confidence intervals. The logical core was pinned, but shared physical-host isolation is not established. The shape archive retains all matched LLVM IR, while the proof archive retains exact graph pairs and accepted/current-direct output bodies. These are exploratory comparisons, not new Hyperfine workload identities.

|Case|Identical binaries|Off median (µs)|On median (µs)|Off min–max (µs)|On min–max (µs)|Paired on−off median (range, µs)|Process off/on medians (ms)|
|---|---|---:|---:|---:|---:|---:|---:|
|tail65|False|1.185|1.154|1.098–1.238|1.096–1.243|+0.003 (-0.108 to +0.052)|2.266/2.312|
|heap8193|False|26.591|26.424|26.330–191.497|26.357–43.775|-0.123 (-165.068 to +17.162)|4.312/4.231|
|runtime257|True|1.845|1.843|1.781–2.166|1.764–2.090|-0.006 (-0.285 to +0.099)|2.266/2.192|

The observed intervals overlap, and the identical-binary control also varies. Keep the outliers and adverse process-time outcome. This record does not establish a speedup or justify changing the default proof policy. [Shape](verification/stencil-profitability-shape.json) · [Graphs and reference bodies](verification/stencil-profitability-proof.json.gz) · [Raw observations](verification/stencil-profitability-timing.json.gz).

## Opt-in same-value local array store elimination

41 numerical and trapping source cases, 410 complete native comparisons across the accepted direct compiler and four current routes at O0/O3. Graph assertions check proven removals and retain all index checks. The four full-array stencil controls (widths 3, 17, 65 and 257, six sweeps each) also archive the actual before/after graph text: all 13 index-check source locations and both sweep calls are retained, and both refusal graphs remain identical. The narrow proof only recognizes a nonempty constant-bound, unit-stride single-block loop writing separate local rank-one arrays at the exact induction index, followed by an immediate uniquely reached exit. Unknown values, calls, interfering writes, aliases and different signed zeros are not treated as redundant.

16 native SLP observations compare the new switch off/on for the eight existing same-value store controls. Flag-off native hashes exactly match the previous cohort and all numerical outputs were independently checked. These static counts do not establish runtime speedup or add benchmark identities.

|Initialization|Repeat a|Repeat b|RSE enabled|Proven graph stores removed|Scalar fadds|Vector fadds (widths)|
|---|---|---|---|---:|---:|---|
|constant|False|False|False|0|0|64 (32)|
|constant|False|False|True|0|0|64 (32)|
|constant|False|True|False|0|208|16 (16)|
|constant|False|True|True|1|0|64 (32)|
|constant|True|False|False|0|208|16 (16)|
|constant|True|False|True|1|0|64 (32)|
|constant|True|True|False|0|208|16 (16)|
|constant|True|True|True|2|0|64 (32)|
|runtime|False|False|False|0|0|64 (32)|
|runtime|False|False|True|0|0|64 (32)|
|runtime|False|True|False|0|256|16 (16)|
|runtime|False|True|True|1|0|64 (32)|
|runtime|True|False|False|0|0|64 (32)|
|runtime|True|False|True|0|0|64 (32)|
|runtime|True|True|False|0|256|16 (16)|
|runtime|True|True|True|1|0|64 (32)|

The pass remains explicit and cannot be combined with experimental parallel workers. No default compiler or schedule changes. [Native evidence](verification/array-rse-paths.json) · [Shape evidence](verification/saxpy-array-rse.json.gz) · [Proof](../src/ir/array_rse.cpp) · [Counterexamples](../tests/ir_array_rse.py) · [Reproduction](../bench/README.md#explicit-array-rse-control).

### Complete serial graph and LLVM schedule composition

47 existing source programs, 188 actual independent native observations (20 precise traps), including the accepted v1.0 direct route, current direct and matched serial graph with all scalar/schedule options, with array RSE explicitly off/on. Typed graph proof counts and index checks matched the independent expectations with constant propagation and liveness DSE selected. Raw LLVM IR and exact output are retained; no parallel scheduling, new source identities or timing results are claimed. The current release suite also exercises every case. [Raw record](verification/array-rse-composed.json.gz) · [Installation identity](verification/ubuntu-20261230-rse-composed-provenance.json).

### Serial composition at the O2 SLP boundary

47 already identified programs, 188 actual independent native observations (20 precise traps) and 2 rejected option combinations. Accepted v1.0 and candidate direct O2 routes agree with the complete serial graph with array RSE off/on. Independent store-removal counts and exact index-check function/block/dimension/source locations matched. Both disallowed option combinations preserved an existing destination. No new source identities, performance results or parallel scheduling are claimed. [Raw record](verification/array-rse-composed-o2.json.gz) · [Build log](verification/ubuntu-20261231-rse-o2-builds.log.gz) · [Installation identity](verification/ubuntu-20261231-rse-o2-provenance.json).

## Array RSE generated counterexamples and paired timing

6 independently generated complete source programs cover 48 loop/mutation classes in total, with 60 complete accepted/current native comparisons and graph proof checks. The selected test inventory counts source programs, not individual functions, route reruns or fuzz executions. [Generated evidence](verification/array-rse-generated.json.gz).

On the recorded pinned core, each of the eight existing SAXPY controls was run with the exact previously recorded flag-off/on executable hashes. Each pair was adjacent, with its orientation alternated and its place in the round rotated; one warmup and ten measured pairs per case. Every complete numerical output, including the natural guard and checked bias, passed. The paired ratio is the median of per-round kernel time ratios (enabled/disabled), not a confidence interval. Process medians include launch/capture. Identical-native-binary pairs are controls for timing noise.

|Initialization|Repeat a|Repeat b|Identical binaries|Off median (µs)|On median (µs)|Off min–max (µs)|On min–max (µs)|Paired on/off median (range)|Process off/on medians (ms)|
|---|---|---|---|---:|---:|---:|---:|---:|---:|
|constant|False|False|True|3.045|3.030|2.865–3.315|2.864–3.145|0.979× (0.918–1.041)|1.903/1.833|
|constant|False|True|False|5.518|2.984|5.348–22.614|2.854–3.154|0.534× (0.132–0.578)|1.808/1.899|
|constant|True|False|False|5.458|3.030|5.308–24.978|2.884–3.375|0.546× (0.135–0.572)|1.812/1.889|
|constant|True|True|False|5.533|2.929|5.328–5.619|2.844–3.104|0.534× (0.510–0.583)|1.794/1.828|
|runtime|False|False|True|2.358|2.363|2.253–2.504|2.243–2.644|1.004× (0.896–1.124)|1.913/1.886|
|runtime|False|True|False|9.394|2.354|8.323–10.266|2.233–25.208|0.248× (0.229–3.029)|1.780/1.769|
|runtime|True|False|True|2.363|2.359|2.333–2.374|2.243–2.554|0.996× (0.958–1.095)|2.072/1.782|
|runtime|True|True|False|8.954|2.359|8.423–15.233|2.254–2.434|0.263× (0.156–0.287)|1.857/1.761|

Extremely short kernels and shared-host scheduling limit causal conclusions. Retain outliers and adverse cases; this experiment does not justify an automatic profitability policy or add distinct Hyperfine workload identities. [Raw paired samples](verification/saxpy-array-rse-timing.json.gz) · [Protocol](../bench/README.md#paired-array-rse-timing).

## Initialization proof repeat-length sensitivity

Repeat the same eight source controls with 1,048,576 in-process kernel iterations instead of 2,048. The compiler/runtime hashes, CPU model, pinned core and LLVM version agree with the short control. The source changes only the repeat bound; each recompiled arm retains its own native binary hash and complete LLVM/assembly. Eight accepted direct runs and every flag-off/on observation passed the full numerical oracle; one warmup plus ten balanced adjacent pairs per case. No new comparable Hyperfine workload identity is counted.

|Initialization|Repeat a|Repeat b|Identical binaries|Off median (ms)|On median (ms)|Paired on/off median (range)|Scalar fadds off/on|Vector fadds off/on|
|---|---|---|---|---:|---:|---:|---:|---:|
|constant|False|False|True|1.275|1.290|1.008× (0.293–1.289)|0/0|64/64|
|constant|False|True|False|2.614|1.207|0.469× (0.432–0.493)|208/0|16/64|
|constant|True|False|False|2.747|1.352|0.481× (0.318–1.210)|208/0|16/64|
|constant|True|True|False|2.554|1.175|0.462× (0.307–0.478)|208/0|16/64|
|runtime|False|False|True|1.178|1.266|1.066× (0.982–1.251)|0/0|64/64|
|runtime|False|True|False|4.920|1.264|0.251× (0.216–0.305)|256/0|16/64|
|runtime|True|False|True|1.273|1.357|1.074× (0.916–1.436)|0/0|64/64|
|runtime|True|True|False|4.986|1.326|0.277× (0.207–0.388)|256/0|16/64|

The longer control reduces timer resolution concerns, but unchanged-binary controls still vary and some changed-binary pairs are adverse. No samples are discarded. These are existing short-width kernels on one shared host, not a general profitability rule. [Raw longer-repeat observations and code shape](verification/saxpy-array-rse-long.json.gz) · [Reproduction](../bench/README.md#repeat-length-sensitivity).

## Checked short-width serial composition

The [matched archive](verification/saxpy-checked-composition.json) contains 132 native build configurations, 60 exact checked bounds traps and 1452 full numerical outputs (132 warmups and 1320 measured). All checked traps preserved the preceding print, exit code and precise index diagnostic; no unchecked invalid source was executed. All 24/24 accepted/current direct executable and emitted-assembly pairs had identical hashes. The two input controls retain the existing short widths and the long-repeat protocol; no extra comparable Hyperfine workload is counted. C++ uses unchecked vector subscripting and is a numerical and timing reference, not an equivalent trapping language. The raw named JSON chunks retain every sample and complete LLVM/assembly without opaque compression. No default pass choice is changed.

|Width|Repeat store|Level|Safety|C++ ms|Accepted ms|Direct ms|Graph ms|Composed ms|+RSE ms|Paired RSE/composed (range)|Same binary|
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
|31|False|O2|checked|1.736|1.632|1.633|1.606|5.208|5.587|1.024× (0.562–1.727)|True|
|31|False|O2|unchecked|1.736|1.732|1.598|1.629|5.714|5.619|1.008× (0.249–3.484)|True|
|31|False|O3|checked|1.620|11.353|10.219|10.543|5.197|5.728|1.052× (0.343–1.780)|True|
|31|False|O3|unchecked|1.620|10.402|10.143|10.417|5.159|5.857|1.030× (0.752–2.834)|True|
|31|True|O2|checked|1.657|1.767|1.614|1.670|5.479|5.495|0.989× (0.362–1.390)|False|
|31|True|O2|unchecked|1.657|1.624|1.733|1.677|5.737|5.361|0.971× (0.742–1.342)|False|
|31|True|O3|checked|1.404|10.014|11.492|10.221|6.292|5.177|0.865× (0.320–1.198)|False|
|31|True|O3|unchecked|1.404|10.207|10.496|10.315|6.644|6.004|1.061× (0.260–1.721)|False|
|32|False|O2|checked|1.320|1.215|1.261|1.220|3.404|2.925|0.787× (0.269–1.902)|True|
|32|False|O2|unchecked|1.320|1.262|1.275|1.315|3.100|3.166|0.904× (0.267–1.377)|True|
|32|False|O3|checked|1.303|10.431|10.053|10.260|3.281|3.287|1.094× (0.720–2.839)|True|
|32|False|O3|unchecked|1.303|11.167|11.784|10.964|3.091|3.531|1.034× (0.640–1.589)|True|
|32|True|O2|checked|1.302|1.349|1.276|1.349|3.266|2.991|0.920× (0.678–1.345)|False|
|32|True|O2|unchecked|1.302|1.235|1.207|1.238|3.012|2.596|0.904× (0.198–1.678)|False|
|32|True|O3|checked|1.262|10.687|10.465|10.722|2.750|3.534|1.199× (0.807–5.482)|False|
|32|True|O3|unchecked|1.262|11.286|10.874|11.716|2.889|2.943|0.937× (0.629–1.611)|False|
|33|False|O2|checked|1.505|1.509|1.578|1.567|3.404|3.673|1.000× (0.134–1.345)|True|
|33|False|O2|unchecked|1.505|1.440|1.457|1.378|3.448|3.895|1.096× (0.629–2.098)|True|
|33|False|O3|checked|1.564|10.539|11.014|10.974|3.741|3.871|1.001× (0.338–1.315)|True|
|33|False|O3|unchecked|1.564|11.904|11.322|10.754|3.858|3.631|0.933× (0.682–4.219)|True|
|33|True|O2|checked|1.450|1.378|1.395|1.412|3.528|3.334|1.029× (0.204–3.662)|False|
|33|True|O2|unchecked|1.450|1.474|1.378|1.408|3.603|3.182|0.948× (0.211–1.243)|False|
|33|True|O3|checked|1.339|11.239|10.942|11.012|3.508|3.621|1.054× (0.450–1.542)|False|
|33|True|O3|unchecked|1.339|11.307|10.871|11.410|3.890|3.576|0.853× (0.220–1.555)|False|

Ratios below use medians of identical sources and optimization levels. The individual per-round RSE/composed ratios above use paired samples instead.

|Level|Safety|Direct / C++ range|Direct within 1.3× C++|Composed / C++ range|
|---|---|---:|---:|---:|
|O2|checked|0.940–1.049×|6/6|2.262–3.307×|
|O2|unchecked|0.920–1.046×|6/6|2.291–3.463×|
|O3|checked|6.309–8.291×|0/6|2.179–4.482×|
|O3|unchecked|6.262–9.041×|0/6|2.289–4.733×|

Static whole-module scalar/vector fadd counts for the natural initialization (checked). These are emitted instructions, not dynamic instruction counts.

|Width|Level|Direct scalar/vector|Composed scalar/vector|+RSE scalar/vector|
|---:|---|---:|---:|---:|
|31|O2|24/56|24/56|24/56|
|31|O3|248/0|24/56|24/56|
|32|O2|0/64|0/64|0/64|
|32|O3|256/0|0/64|0/64|
|33|O2|16/64|16/64|16/64|
|33|O3|264/0|16/64|16/64|

For the archived checked O2 natural width-32 assembly, the main function has one self-targeted backedge and a decrement of 16 in all four current graph/direct modes. Count static packed arithmetic and stack operands within that backedge, excluding the prologue and post-loop code.

|Mode|Packed multiplies|Packed adds|Instructions with stack operand|Packed stack stores|
|---|---:|---:|---:|---:|
|direct-checked|0|64|0|0|
|graph-checked|0|64|0|0|
|composed-checked|54|64|115|57|
|rse-checked|54|64|115|57|

This focused x86-64 shape shows a different retention of intermediate values: direct/ordinary graph keep the repeated arithmetic in registers, whereas the late composition repeats packed multiplies and stack stores. This is static evidence for isolating the schedule, not a measured instruction or cache-miss count.

The median paired RSE/composed ratios across changed-binary rows range 0.853–1.199×; across identical-binary rows 0.787–1.096×. These are row medians, not within-row bounds. Identical-binary dispersion and adverse cases limit causal interpretation. O2 direct already has packed arithmetic in these controls; the complete serial composition may change the schedule without improving numerical performance. The O3 direct slowdown also occurs on the accepted baseline. Inspect schedule differences and residual memory traffic before choosing any profitability policy. [Protocol and reproduction](../bench/README.md#checked-short-width-serial-composition) · [Archive checks](../tests/saxpy_checked_evidence_checks.py).

## Opt-in post-unroll cleanup

This matched experiment isolates an explicit serial LLVM post-unroll cleanup policy. The old direct, graph, none, late and late+RSE schedules retain identical LLVM IR, assembly and executable hashes across all 120 matched prior-schedule controls. The compiler is not made default; no parallel policy or language semantics change.

Host: AMD EPYC 9V74 80-Core Processor, logical CPU 0, LLVM 18.1.3. 1,452 complete native outputs including one warmup per mode; 60 checked bounds-trap controls. All outputs matched independent oracles; unchecked invalid programs were not run. Same short widths, natural/redundant store, paired ten measured rounds, checked and unchecked kept separate. [Raw index](verification/saxpy-late-cleanup.json).

|Width|Repeat store|Level|Safety|C++ ms|Direct ms|Late ms|Clean ms|RSE ms|RSE+clean ms|Paired clean/late median (range)|Paired RSE-clean/RSE median (range)|
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|31|False|O2|checked|1.705|1.625|5.206|1.750|6.107|1.685|0.347× (0.113–0.599)|0.308× (0.217–0.420)|
|31|False|O2|unchecked|1.705|1.813|5.741|1.586|6.113|1.662|0.313× (0.223–0.352)|0.293× (0.151–0.361)|
|31|False|O3|checked|1.353|10.476|5.313|1.679|5.433|1.726|0.293× (0.188–0.382)|0.326× (0.109–0.424)|
|31|False|O3|unchecked|1.353|10.461|5.082|1.619|5.299|1.748|0.327× (0.236–0.417)|0.332× (0.273–0.541)|
|31|True|O2|checked|1.717|1.605|5.440|1.694|5.937|1.589|0.314× (0.235–0.354)|0.273× (0.232–0.773)|
|31|True|O2|unchecked|1.717|1.715|5.915|1.795|5.283|1.661|0.291× (0.081–0.393)|0.310× (0.152–0.412)|
|31|True|O3|checked|1.535|10.235|5.945|1.585|4.920|1.618|0.269× (0.180–0.315)|0.328× (0.164–0.492)|
|31|True|O3|unchecked|1.535|11.165|5.688|1.638|5.144|1.611|0.290× (0.108–0.435)|0.296× (0.195–0.543)|
|32|False|O2|checked|1.332|1.170|3.374|1.277|3.138|1.455|0.386× (0.087–0.568)|0.470× (0.111–0.685)|
|32|False|O2|unchecked|1.332|1.419|3.143|1.309|2.771|1.193|0.405× (0.194–0.518)|0.446× (0.098–1.883)|
|32|False|O3|checked|1.425|11.208|3.438|1.255|2.719|1.318|0.417× (0.239–0.564)|0.505× (0.334–0.836)|
|32|False|O3|unchecked|1.425|10.901|3.118|1.300|3.728|1.225|0.458× (0.223–0.667)|0.326× (0.112–0.519)|
|32|True|O2|checked|1.285|1.312|3.171|1.285|2.951|1.250|0.446× (0.325–0.615)|0.430× (0.345–1.029)|
|32|True|O2|unchecked|1.285|1.251|3.082|1.336|2.711|1.256|0.446× (0.250–0.670)|0.449× (0.328–1.042)|
|32|True|O3|checked|1.496|10.802|2.982|1.280|3.505|1.485|0.429× (0.094–0.621)|0.430× (0.319–0.660)|
|32|True|O3|unchecked|1.496|10.755|3.088|1.376|3.786|1.315|0.484× (0.378–0.786)|0.371× (0.086–0.638)|
|33|False|O2|checked|1.478|1.522|3.620|1.467|3.744|1.517|0.429× (0.262–0.780)|0.406× (0.134–0.537)|
|33|False|O2|unchecked|1.478|1.508|3.361|1.435|3.393|1.459|0.425× (0.091–0.555)|0.443× (0.359–1.021)|
|33|False|O3|checked|1.706|11.681|3.399|1.357|3.545|1.409|0.437× (0.096–0.783)|0.436× (0.296–0.592)|
|33|False|O3|unchecked|1.706|11.062|3.613|1.424|3.797|1.701|0.462× (0.304–1.569)|0.434× (0.340–0.666)|
|33|True|O2|checked|1.956|1.481|3.463|1.436|3.545|1.680|0.444× (0.305–0.719)|0.496× (0.088–1.497)|
|33|True|O2|unchecked|1.956|1.603|3.653|1.451|3.436|1.582|0.421× (0.274–0.597)|0.440× (0.331–0.828)|
|33|True|O3|checked|1.485|11.148|3.664|1.578|3.315|1.404|0.460× (0.097–0.517)|0.440× (0.331–0.690)|
|33|True|O3|unchecked|1.485|11.235|3.508|1.433|3.494|1.447|0.442× (0.361–0.667)|0.424× (0.209–0.561)|

|Level|Safety|Clean/C++ median ratio range|Within 1.3× C++|Paired clean/late row-median range|Paired RSE-clean/RSE row-median range|
|---|---|---:|---:|---:|---:|
|O2|checked|0.734–1.026×|6/6|0.314–0.446×|0.273–0.496×|
|O2|unchecked|0.742–1.045×|6/6|0.291–0.446×|0.293–0.449×|
|O3|checked|0.795–1.241×|6/6|0.269–0.460×|0.326–0.505×|
|O3|unchecked|0.834–1.197×|6/6|0.290–0.484×|0.296–0.434×|

Focused O2 checked natural width-32 static backedge (not dynamic instruction counts):

|Mode|Packed multiplies|Packed adds|Instructions with stack operand|Packed stack stores|
|---|---:|---:|---:|---:|
|direct:checked|0|64|0|0|
|late:checked|54|64|115|57|
|clean:checked|0|64|0|0|
|rse:checked|54|64|115|57|
|rse-clean:checked|0|64|0|0|

48/48 paired row medians favor cleanup; 6 rows include at least one slower-or-equal individual pair. 0 rows have identical cleanup/late binary hashes. These shared-host short-loop measurements are not a general profitability rule. The lower stack and multiply counts are static shape evidence, not hardware performance counters. Keep the policy opt-in; broaden evidence to matrix, stencil, long-tail and ordered reduction kernels before considering default selection. [Protocol](../bench/README.md#opt-in-post-unroll-cleanup) · [Regression](../tests/ir_late_cleanup.py) · [Archive checks](../tests/saxpy_late_cleanup_checks.py).

## Broad matched post-unroll cleanup controls

The [raw index](verification/late-cleanup-breadth.json) ties the measured compiler to the previously verified cleanup binary and the accepted direct reference. Long-tail SAXPY, ordered dot, rectangular matvec and halo stencil reuse existing workload identities, O2/O3 with checked and unchecked cohorts separate. 8 shapes, 144 native configurations, 1,584 complete native output observations including warmups. Host: AMD EPYC 9V74 80-Core Processor, logical CPU 0; LLVM 18.1.3. Every output matched an independent oracle. Actual timing lines and one byte-identical full numerical suffix per shape reconstruct the complete stdout hash for every process. This is a paired native study, not an additional Hyperfine cohort, new test identity or fuzz campaign.

|Kernel|Shape / repetitions|Level|Safety|C++ ms|Accepted ms|Direct ms|Late ms|Clean ms|Paired clean/late median (range)|Same clean/late binary|
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
|saxpy|2049 × 128|O2|checked|0.02612|0.03258|0.02917|0.03267|0.03250|0.910× (0.193–1.983)|True|
|saxpy|2049 × 128|O2|unchecked|0.02612|0.02939|0.02926|0.02689|0.02663|1.001× (0.514–4.030)|True|
|saxpy|2049 × 128|O3|checked|0.02633|0.03234|0.03227|0.03216|0.02934|0.994× (0.803–1.679)|True|
|saxpy|2049 × 128|O3|unchecked|0.02633|0.02981|0.02931|0.03234|0.03220|1.001× (0.317–4.417)|True|
|saxpy|8193 × 32|O2|checked|0.03655|0.04180|0.04175|0.04173|0.04173|1.000× (0.278–2.054)|False|
|saxpy|8193 × 32|O2|unchecked|0.03655|0.04185|0.04178|0.04172|0.04186|1.004× (0.993–1.661)|False|
|saxpy|8193 × 32|O3|checked|0.03656|0.04199|0.04179|0.04170|0.04177|1.004× (0.989–3.080)|False|
|saxpy|8193 × 32|O3|unchecked|0.03656|0.04176|0.04189|0.04187|0.04191|0.999× (0.668–2.654)|False|
|dot|33 × 16384|O2|checked|0.22173|0.25462|0.22905|0.28570|0.24889|0.866× (0.601–1.085)|False|
|dot|33 × 16384|O2|unchecked|0.22173|0.22007|0.22435|0.28648|0.22336|0.786× (0.567–1.365)|False|
|dot|33 × 16384|O3|checked|0.22725|0.20489|0.20548|0.30410|0.22270|0.757× (0.398–0.884)|False|
|dot|33 × 16384|O3|unchecked|0.22725|0.21763|0.20455|0.28275|0.22322|0.786× (0.675–0.980)|False|
|dot|129 × 4096|O2|checked|0.31500|0.29229|0.29289|0.32123|0.28966|0.990× (0.509–1.546)|False|
|dot|129 × 4096|O2|unchecked|0.31500|0.28173|0.28335|0.34364|0.28355|0.832× (0.124–1.350)|False|
|dot|129 × 4096|O3|checked|0.29618|0.28169|0.29061|0.29044|0.29193|1.011× (0.577–1.588)|False|
|dot|129 × 4096|O3|unchecked|0.29618|0.28975|0.28967|0.30174|0.28651|0.991× (0.701–1.293)|False|
|matvec|33 × 31 × 256|O2|checked|0.07296|0.06935|0.06936|0.09686|0.07358|0.759× (0.401–0.920)|False|
|matvec|33 × 31 × 256|O2|unchecked|0.07296|0.06942|0.06947|0.09688|0.07358|0.761× (0.544–1.012)|False|
|matvec|33 × 31 × 256|O3|checked|0.08650|0.01693|0.01781|0.09729|0.07344|0.759× (0.356–1.342)|False|
|matvec|33 × 31 × 256|O3|unchecked|0.08650|0.01827|0.01809|0.09676|0.07344|0.759× (0.519–2.094)|False|
|matvec|64 × 129 × 32|O2|checked|0.14557|0.14281|0.14187|0.14448|0.14610|1.000× (0.414–2.102)|False|
|matvec|64 × 129 × 32|O2|unchecked|0.14557|0.14164|0.15978|0.14439|0.14489|1.007× (0.470–2.282)|False|
|matvec|64 × 129 × 32|O3|checked|0.14914|0.14122|0.14143|0.16731|0.14523|0.981× (0.642–2.023)|False|
|matvec|64 × 129 × 32|O3|unchecked|0.14914|0.14441|0.15263|0.14441|0.14476|1.001× (0.890–1.222)|False|
|stencil|33 × 10|O2|checked|0.02626|0.02632|0.02634|0.02635|0.02618|0.993× (0.605–1.008)|False|
|stencil|33 × 10|O2|unchecked|0.02626|0.02627|0.02624|0.02644|0.02628|0.996× (0.970–1.678)|False|
|stencil|33 × 10|O3|checked|0.02742|0.02770|0.02750|0.02655|0.02627|0.993× (0.376–2.210)|False|
|stencil|33 × 10|O3|unchecked|0.02742|0.02758|0.02758|0.02616|0.02632|1.012× (0.378–2.007)|False|
|stencil|129 × 10|O2|checked|0.10102|0.09930|0.10141|0.09956|0.09998|0.996× (0.478–2.730)|False|
|stencil|129 × 10|O2|unchecked|0.10102|0.10128|0.10022|0.10268|0.10207|1.001× (0.731–1.702)|False|
|stencil|129 × 10|O3|checked|0.10226|0.11549|0.10344|0.09882|0.10411|1.034× (0.886–3.450)|False|
|stencil|129 × 10|O3|unchecked|0.10226|0.10211|0.11915|0.10315|0.12484|1.006× (0.718–3.093)|False|

|Kernel|Level|Safety|Clean/C++ ratio range|Within 1.3× C++|Paired clean/late row-median range|
|---|---|---|---:|---:|---:|
|saxpy|O2|checked|1.142–1.244×|2/2|0.910–1.000×|
|saxpy|O2|unchecked|1.020–1.145×|2/2|1.001–1.004×|
|saxpy|O3|checked|1.114–1.143×|2/2|0.994–1.004×|
|saxpy|O3|unchecked|1.146–1.223×|2/2|0.999–1.001×|
|dot|O2|checked|0.920–1.122×|2/2|0.866–0.990×|
|dot|O2|unchecked|0.900–1.007×|2/2|0.786–0.832×|
|dot|O3|checked|0.980–0.986×|2/2|0.757–1.011×|
|dot|O3|unchecked|0.967–0.982×|2/2|0.786–0.991×|
|matvec|O2|checked|1.004–1.009×|2/2|0.759–1.000×|
|matvec|O2|unchecked|0.995–1.008×|2/2|0.761–1.007×|
|matvec|O3|checked|0.849–0.974×|2/2|0.759–0.981×|
|matvec|O3|unchecked|0.849–0.971×|2/2|0.759–1.001×|
|stencil|O2|checked|0.990–0.997×|2/2|0.993–0.996×|
|stencil|O2|unchecked|1.001–1.010×|2/2|0.996–1.001×|
|stencil|O3|checked|0.958–1.018×|2/2|0.993–1.034×|
|stencil|O3|unchecked|0.960–1.221×|2/2|1.006–1.012×|

Cleanup/current direct ratios range 0.907–4.123× (19/32 rows slower); cleanup/accepted direct ratios range 0.901–4.337×. The worst current-direct ratios are rectangular matvec 33×31 O3, despite improvements over late. Meeting the C++ target does not make the experimental schedule preferable to the direct baseline.

32/32 accepted/current direct binary fingerprints match; 4 cleanup/late binary fingerprints match. 20/32 paired row medians favor cleanup, 29 include a slower-or-equal individual pair. Preserve all adverse timings and identical-binary dispersion. This one-host sample does not establish an automatic schedule or general performance rule; the option remains explicit. [Protocol](../bench/README.md#broad-matched-post-unroll-cleanup-controls) · [Evidence tests](../tests/late_cleanup_breadth_checks.py).

## Rectangular matvec schedule and compilation cost

Matched controls reuse three existing rectangular shapes at O2/O3, with checked and unchecked paths. The independent oracle checks every output. Each configuration has one warmup and ten interleaved full compile/link observations, followed by a separate interleaved native execution phase. Build wall time includes the driver/linker and process launch; kernel time uses the program clock. No new comparable workload identity is claimed.

|Shape|Level|Safety|Graph/direct kernel|SLP/direct|None/direct|Late/direct|Cleanup/direct|Cleanup/late|Cleanup/direct build|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|31×33|O2|checked|1.003×|1.000×|1.157×|1.004×|1.006×|1.002×|0.884×|
|31×33|O2|unchecked|0.999×|1.006×|1.157×|0.997×|1.005×|1.008×|0.879×|
|31×33|O3|checked|1.014×|0.998×|1.205×|1.044×|0.721×|0.691×|0.756×|
|31×33|O3|unchecked|1.015×|1.016×|1.216×|1.056×|0.726×|0.687×|0.718×|
|33×31|O2|checked|1.002×|1.001×|1.147×|1.008×|1.002×|0.995×|0.864×|
|33×31|O2|unchecked|1.008×|1.009×|1.149×|1.008×|1.144×|1.135×|0.756×|
|33×31|O3|checked|1.010×|1.002×|1.180×|1.025×|0.682×|0.665×|0.765×|
|33×31|O3|unchecked|1.001×|0.999×|1.172×|1.017×|0.679×|0.668×|0.700×|
|64×129|O2|checked|1.000×|1.003×|1.364×|1.002×|1.009×|1.007×|0.945×|
|64×129|O2|unchecked|0.996×|0.996×|1.370×|0.997×|1.003×|1.006×|0.919×|
|64×129|O3|checked|0.936×|0.932×|1.290×|0.934×|0.987×|1.056×|0.636×|
|64×129|O3|unchecked|0.950×|0.954×|1.309×|0.949×|1.009×|1.063×|0.543×|

Cleanup/direct median kernel ratios span 0.679–1.144× (7/12 rows slower); compile/link wall-time ratios span 0.543–0.945× (0/12 rows slower). Cleanup/C++ kernel ratios span 0.670–1.136×. All twelve accepted/current direct build hashes match within the current study. These are sample medians, not portable performance claims.

Absolute observations for the 33×31 O3 case (median, with the range across all ten measured kernel rounds). C++ has no Axiom bounds-check flag.

|Mode|Safety|Kernel µs median (range)|Compile/link ms median|
|---|---|---:|---:|
|C++|—|61.448 (59.850–560.509)|921.650|
|accepted|checked|60.622 (59.100–294.946)|63.593|
|direct|checked|60.461 (58.989–168.645)|56.551|
|graph|checked|61.053 (59.620–616.894)|47.281|
|slp|checked|60.601 (59.109–61.232)|49.789|
|none|checked|71.348 (69.756–85.720)|39.736|
|late|checked|61.984 (60.602–281.285)|41.681|
|clean|checked|41.208 (40.281–41.592)|43.235|
|accepted|unchecked|60.632 (59.250–89.315)|56.033|
|direct|unchecked|60.577 (59.120–241.846)|60.646|
|graph|unchecked|60.662 (59.270–88.755)|49.822|
|slp|unchecked|60.517 (59.139–93.742)|51.152|
|none|unchecked|70.997 (60.702–124.047)|39.858|
|late|unchecked|61.609 (60.161–62.265)|40.087|
|clean|unchecked|41.152 (40.121–51.217)|42.432|

The following static counts are from emitted assembly between clock calls on the previously adverse 33×31 O3 workload. They count textual occurrences, not executed instructions; a call may move work outside the region. Stack-address syntax counts lines using rsp/rbp addressing, not load/store traffic. No causal or portable timing claim is made.

|Mode|Safety|Scalar add/mul|Packed add/mul|Gather|Stack-address syntax|Fused|Calls|Binary bytes|
|---|---|---:|---:|---:|---:|---:|---|---:|
|direct|checked|31/22|31/19|31|64|0|none|20760|
|graph|checked|31/22|31/19|31|65|0|none|16664|
|slp|checked|30/15|30/27|31|89|0|none|16664|
|none|checked|1/1|0/0|0|5|0|none|16664|
|late|checked|31/31|0/0|0|35|0|none|16664|
|clean|checked|31/27|0/0|0|28|0|none|16664|
|direct|unchecked|31/22|31/19|31|64|0|none|20760|
|graph|unchecked|31/22|31/19|31|65|0|none|16664|
|slp|unchecked|30/15|30/27|31|89|0|none|16664|
|none|unchecked|1/1|0/0|0|5|0|none|16664|
|late|unchecked|31/31|0/0|0|35|0|none|16664|
|clean|unchecked|31/27|0/0|0|28|0|none|16664|

### Cross-session reversal on the previously adverse shape

The earlier breadth run observed **AMD EPYC 9V74 80-Core Processor**; this run observed **AMD EPYC 9V45 96-Core Processor**. Both use a core pin and the same compiler/runtime binary fingerprints and source/flags on this shape, but the CPU models, exposed feature sets and native artifacts differ (0/9 binary hashes and 0/9 assembly hashes match across these selected modes). Native target selection, file-name-dependent artifacts and shared-host timing variation prevent a controlled causal comparison. This is not a fixed-ISA or same-host reproduction.

|Observation|Safety|Direct median µs|Cleanup median µs|Cleanup/direct|Cleanup/late|
|---|---|---:|---:|---:|---:|
|Previous breadth|checked|17.812|73.436|4.123×|0.755×|
|Current matched|checked|60.461|41.208|0.682×|0.665×|
|Previous breadth|unchecked|18.088|73.436|4.060×|0.759×|
|Current matched|unchecked|60.577|41.152|0.679×|0.668×|

Exposed CPU feature differences: prior only rdseed; current only avx512_vp2intersect, avx_vnni.

Retain both observations, including the earlier adverse ratio; the relative schedule result is not portable. The remaining prerequisite is a fixed-target comparison, ideally repeated on both CPU models before attributing the reversal to a specific architecture or changing defaults.

Ratios above use medians; individual samples, exact output and static text are retained in [raw chunks](verification/matvec-schedule). The [protocol](../bench/README.md#rectangular-matvec-schedule-controls) describes the compiler and host binding. The direct path remains the default.

## Explicit-target rectangular matvec controls

Two existing shapes, O2/O3, native and explicit AVX2, checked and unchecked paths. Each of the 120 configurations was compiled once before timing; eleven interleaved native executions (one warmup) checked the complete independent oracle. Axiom explicit AVX2 uses generic x86-64 plus AVX2; C++ uses x86-64 with AVX2 enabled and AVX-512F explicitly disabled. This is a same-run target comparison, not a controlled comparison of two physical CPU models.

|Shape|Level|Safety|Native direct µs|Native cleanup µs|Native cleanup/direct|AVX2 direct µs|AVX2 cleanup µs|AVX2 cleanup/direct|
|---|---|---|---:|---:|---:|---:|---:|---:|
|31×33|O2|checked|62.710|62.705|1.000×|63.001|62.850|0.998×|
|31×33|O2|unchecked|62.780|62.825|1.001×|63.005|63.206|1.003×|
|31×33|O3|checked|62.795|43.065|0.686×|32.960|50.306|1.526×|
|31×33|O3|unchecked|61.257|43.055|0.703×|32.174|50.426|1.567×|
|33×31|O2|checked|62.440|62.489|1.001×|62.174|62.855|1.011×|
|33×31|O2|unchecked|62.099|62.365|1.004×|62.515|62.505|1.000×|
|33×31|O3|checked|61.538|41.524|0.675×|31.508|47.181|1.497×|
|33×31|O3|unchecked|60.526|41.307|0.682×|31.783|47.647|1.499×|

native: cleanup/direct median ratios span 0.675–1.004× (3/8 rows slower).
avx2: cleanup/direct median ratios span 0.998–1.567× (6/8 rows slower).

Prior native results remain in the schedule report above; the explicit-target controls do not reproduce the earlier CPU model. Timing is sample-specific, not causal attribution to vector width or evidence for choosing a default.

|33×31 O3 checked mode|Target|Packed adds|Gathers|Scalar mul|Stack-address lines|
|---|---|---:|---:|---:|---:|
|direct|native|31|31|22|64|
|graph|native|31|31|22|65|
|slp|native|30|31|15|89|
|none|native|0|0|1|5|
|late|native|0|0|31|35|
|clean|native|0|0|27|28|
|direct|avx2|31|0|22|95|
|graph|avx2|31|0|22|95|
|slp|avx2|31|0|15|133|
|none|avx2|0|0|1|5|
|late|avx2|0|0|31|35|
|clean|avx2|0|0|29|74|

Control comparisons on 33×31 O3 (complete ten-round kernel ranges); C++ has no Axiom safety flag. Ratios are not uncertainty estimates.

|Target|Mode|Safety|Median µs (range)|Mode/direct|Mode/C++|
|---|---|---|---:|---:|---:|
|native|C++|—|61.688 (60.441–63.055)|—|1.000×|
|native|accepted|checked|61.473 (59.791–173.403)|0.999×|0.997×|
|native|direct|checked|61.538 (59.470–214.635)|1.000×|0.998×|
|native|graph|checked|61.063 (60.152–224.049)|0.992×|0.990×|
|native|slp|checked|61.769 (59.119–115.665)|1.004×|1.001×|
|native|none|checked|71.033 (69.375–72.680)|1.154×|1.151×|
|native|late|checked|62.154 (60.431–105.509)|1.010×|1.008×|
|native|clean|checked|41.524 (40.141–80.011)|0.675×|0.673×|
|native|accepted|unchecked|60.938 (59.740–92.520)|1.007×|0.988×|
|native|direct|unchecked|60.526 (58.860–88.454)|1.000×|0.981×|
|native|graph|unchecked|61.178 (59.510–95.935)|1.011×|0.992×|
|native|slp|unchecked|60.888 (59.110–63.957)|1.006×|0.987×|
|native|none|unchecked|71.228 (70.186–81.213)|1.177×|1.155×|
|native|late|unchecked|62.600 (60.302–166.632)|1.034×|1.015×|
|native|clean|unchecked|41.307 (40.411–42.885)|0.682×|0.670×|
|avx2|C++|—|40.276 (36.816–113.221)|—|1.000×|
|avx2|accepted|checked|31.177 (30.656–42.545)|0.990×|0.774×|
|avx2|direct|checked|31.508 (30.707–87.272)|1.000×|0.782×|
|avx2|graph|checked|31.598 (30.426–43.807)|1.003×|0.785×|
|avx2|slp|checked|35.108 (33.290–52.930)|1.114×|0.872×|
|avx2|none|checked|71.979 (69.635–73.872)|2.284×|1.787×|
|avx2|late|checked|61.843 (60.101–63.346)|1.963×|1.536×|
|avx2|clean|checked|47.181 (46.079–69.395)|1.497×|1.171×|
|avx2|accepted|unchecked|31.278 (30.496–32.059)|0.984×|0.777×|
|avx2|direct|unchecked|31.783 (30.817–105.710)|1.000×|0.789×|
|avx2|graph|unchecked|31.553 (30.667–276.368)|0.993×|0.783×|
|avx2|slp|unchecked|35.469 (33.421–89.856)|1.116×|0.881×|
|avx2|none|unchecked|71.534 (69.705–76.807)|2.251×|1.776×|
|avx2|late|unchecked|62.379 (60.602–112.190)|1.963×|1.549×|
|avx2|clean|unchecked|47.647 (46.410–138.234)|1.499×|1.183×|

Static emitted text is not a dynamic instruction count. All explicit AVX2 assemblies passed a textual zmm/mask-register guard, not a complete ISA decoder. All 16 accepted/current direct artifact triples matched within their cohorts. No new comparable workload identity is claimed. [Raw samples and code observations](verification/matvec-target-controls). The direct path remains the default; repeat the fixed-target protocol on the earlier host before seeking a portable rule.
