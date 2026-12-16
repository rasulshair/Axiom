# Axiom verification results

**12 of 12 cases** met the 1.3× C++ kernel time target. The median of the per-case ratios was 0.980×. See the [method](../bench/README.md), [full statistics](BENCHMARKS.md) and [raw trials](trials).

## Kernel timings

Medians in milliseconds. O3 keeps bounds checks. The last two comparisons use unchecked O3. Process times, dispersion, NumPy and GFLOP/s are included in the full statistics.

|Kernel|Extent|O0|O2|O3|O0 / O3|O3 unchecked|C++|Axiom / C++|Python / Axiom|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|matmul|128|8.0846|0.1583|0.1587|50.95×|0.1587|0.3463|0.458×|498.2×|
|matmul|256|65.9092|1.3692|1.3167|50.06×|1.3370|2.3368|0.572×|485.2×|
|matmul|512|557.5762|16.6416|15.9046|35.06×|16.0739|19.7217|0.815×|364.5×|
|matmul|1,024|4558.4375|166.2627|173.5341|26.27×|170.9893|157.6980|1.084×|301.5×|
|dot|1,000,000|6.1782|0.8687|0.8678|7.12×|0.8478|1.1619|0.730×|42.0×|
|dot|10,000,000|63.7593|9.3469|9.6047|6.64×|9.0262|11.5063|0.784×|39.7×|
|saxpy|1,000,000|4.1349|0.4593|0.4681|8.83×|0.3872|0.3174|1.220×|122.0×|
|saxpy|10,000,000|24.9748|8.0510|9.0644|2.76×|9.0418|8.1548|1.109×|49.6×|
|sum|10,000,000|61.5386|8.6601|9.2259|6.67×|8.7108|8.9053|0.978×|16.5×|
|max|10,000,000|64.6986|11.5073|11.5983|5.58×|12.1040|11.6331|1.040×|10.1×|
|stencil|512|18.5225|0.8789|0.8941|20.72×|0.8912|0.9077|0.982×|267.4×|
|stencil|1,024|75.9891|5.8373|5.1999|14.61×|6.4057|5.8227|1.100×|180.2×|

### Output storage and the timer

The first run used implicitly zeroed output storage. The next run explicitly zeroed the matrix and stencil outputs before timing both implementations. The numerical kernels are unchanged. The columns below show both sets of native medians. They include run-to-run variability. [Initial trials](initial) · [Separate page fault measurements](first-touch.json)

|Case|Initial Axiom ms|Initial C++ ms|Initial ratio|Pre-filled Axiom ms|Pre-filled C++ ms|Pre-filled ratio|
|---|---:|---:|---:|---:|---:|---:|
|matmul-128|0.2209|0.3182|0.694×|0.1587|0.3463|0.458×|
|matmul-256|1.7529|3.1173|0.562×|1.3370|2.3368|0.572×|
|matmul-512|15.8853|24.8244|0.640×|16.0739|19.7217|0.815×|
|matmul-1024|204.5136|192.1796|1.064×|170.9893|157.6980|1.084×|
|stencil-512|1.6204|0.9939|1.630×|0.8912|0.9077|0.982×|
|stencil-1024|9.8619|6.9930|1.410×|6.4057|5.8227|1.100×|

## Builds and tests

The [recorded configurations](verification/matrix.json) each passed 21 CTest entries. The release configuration ran 192 checks. Example and differential checks include multiple flag combinations and do not count distinct programs.

|Group|Checks|
|---|---:|
|unit|10|
|lit|20|
|negative|86|
|differential|55|
|examples|15|
|driver|1|
|inventory|1|
|version|1|
|install_local|1|
|trials|1|
|campaigns|1|

Coverage of src/ reached 95.63% of lines and 93.29% of branches. Clang-tidy reported 0 actionable project diagnostics across 10 translation units. The progress log includes suppressed header diagnostics.

[Tests](verification) · [Coverage](coverage.txt) · [Static analysis](analysis.json)

The sanitizer matrix completed without an ASan or UBSan report. Check the [recorded options](verification/matrix.json) for local settings. Leak detection was disabled for the original local sandbox. Hosted CI uses its own settings.

## Fuzz campaigns

|Target|Log|Seconds|CPU seconds|Executions|Saved files|Exit|
|---|---|---:|---:|---:|---:|---:|
|[lexer](fuzz-lexer.json)|[gzip](fuzz-lexer.log.gz)|601.1|599.7|7,431,358|367|0|
|[parser](fuzz-parser.json)|[gzip](fuzz-parser.log.gz)|1801.1|1795.8|4,332,677|1347|0|
|[frontend](fuzz-frontend.json)|[gzip](fuzz-frontend.log.gz)|901.1|899.3|3,376,496|1553|0|
|[frontend-20261216](fuzz-frontend-20261216.json)|[gzip](fuzz-frontend-20261216.log.gz)|601.1|598.1|2,694,625|1453|0|

17,835,156 executions in approximately 1.081 CPU-hours. Unique crash artifacts recorded across the campaigns numbered 0. Each archived log covers the compiler at that milestone. The metadata records any reconstruction of rounded measurements. Saved files count the corpus on disk at exit, which can differ from the live queue.

The [defect register](../docs/BUGS.md) contains 4 confirmed compiler defect(s) and 4 regression test(s) for fixes. [Breakdown by discovery method, phase and severity](bugs.json).

## Code inventory

1,746 C++ code lines across src/ and include/. Tests have 585 lines recognized by tokei and 225 additional Axiom lines. The frontend has 17 AST node kinds, 6 token categories and 46 distinct diagnostic string prefixes. [Inventory](inventory.json) · [File statistics](loc.json)

|Component|Code lines|
|---|---:|
|bench|447|
|include|121|
|runtime|35|
|scripts|521|
|src/ast|36|
|src/backend|210|
|src/diag|21|
|src/driver|156|
|src/irgen|403|
|src/lexer|86|
|src/opt|153|
|src/parser|271|
|src/sema|289|
|tests|585|

## Compilation

On 100,000 generated lines the median sum of the lexer, parser and type checker times yielded 1,505,508 lines per second. Wall times for compilation include process launch and linking, with one invocation at each level.

LLVM reported vectorization for 8/12 hot loops (66.7%) in the no-inline probe. Inlining is enabled in timed builds. A dash indicates no successful loop vectorization remark for the kernel. [Phase data, widths and remarks](ir.json)

|Case|O0 ms|O2 ms|O0 bytes|O2 bytes|Double lanes|
|---|---:|---:|---:|---:|---:|
|matmul-128|40.49|92.75|16808|20896|8|
|matmul-256|34.35|90.85|16808|20896|8|
|matmul-512|33.35|89.25|16808|24992|8|
|matmul-1024|32.18|83.66|16808|20896|8|
|dot-1000000|35.31|94.30|16808|24944|—|
|dot-10000000|29.32|103.50|16808|24944|—|
|saxpy-1000000|30.22|102.31|16808|24944|8|
|saxpy-10000000|30.61|108.01|16816|29040|8|
|sum-10000000|33.58|71.86|16808|20848|—|
|max-10000000|35.19|68.58|16808|20848|—|
|stencil-512|42.74|129.23|16808|33184|8|
|stencil-1024|32.18|116.77|16808|29088|8|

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
