# Building and testing Axiom

The [build guide](../README.md#build-and-run) lists the dependencies for x86-64 Linux. [The specification](SPEC.md) defines the language and release criteria. The [roadmap](ROADMAP.md) tracks planned experiments separately from the [current implementation](STATUS.md).

## Reproducing a compiler bug

Start with the smallest program that still fails. For example, [BUG-001](BUGS.md) depends on the order of floating-point additions. The same input must print `1` in both builds below.

```bash
compiler=build/release/axc
input=tests/lit/regress/bug001.ax
"$compiler" "$input" -O0 -o build/sum-o0
"$compiler" "$input" -O3 --unchecked -mavx2 -o build/sum-o3
build/sum-o0
build/sum-o3
```

Run the second binary on an AVX2-capable host. Inspect the optimized code with `--emit-llvm`, `--emit-asm` and `--remarks`. The [optimization notes](OPTIMIZATIONS.md) explain why parallelizing additions can change a result even when every input is finite.

### Testing native code on a restricted CPU

The regular suite exercises [diagonal stores](../tests/lit/regress/bug002.ax) on the current host. With a release build and a `qemu-x86_64` installation that supports the EPYC-Genoa model, run `tests/masked_cpu.sh` to test the same program with AVX-512 disabled. Pass an alternate release compiler as the first argument to compare revisions. Missing-feature warnings from QEMU describe the restricted guest. The script checks that compilation succeeds, the program exits normally and its output matches exactly.

## Verification

Add the regression before the fix. Use [unit tests](../tests/unit) for individual components, [lit](../tests/lit) for compiler output and execution, and [diagnostic cases](../tests/errors) for invalid programs. The [differential suite](../tests/differential.py) compares compiled programs with independent results. Record the cause, reproduction and test in the [defect register](BUGS.md).

From the repository root with the build environment active, run each preset after configuring it.

```bash
for mode in debug release asan; do
  cmake --preset "$mode" &&
  cmake --build --preset "$mode" &&
  ctest --preset "$mode" || exit 1
done
scripts/quality.sh
scripts/coverage.sh
```

The [golden path regression](../tests/lit_paths.py) exercises actual lit
source, source-directory and temporary-file substitutions using three existing
fixtures in a temporary directory with spaces, an apostrophe and a literal
percent sequence. Run `ctest --test-dir build/release -R '^golden(_paths)?$'`
from a configured checkout; the full golden suite must also work when the
checkout path contains spaces. The small [format adapter](../tests/lit/quoted_paths.py)
quotes shell words before lit's unquoted defaults, without editing fixture
source bytes or their expected answers.

Debug builds enable AddressSanitizer and UndefinedBehaviorSanitizer. Generated LLVM modules must pass verification before and after optimization. Record any disabled checks and environment limitations alongside the results. The [measurement protocol](../bench/README.md) describes timing and correctness comparisons.

## Source path verification

The raw compiler, like the launcher, requires a regular source file. A
symlink to an ordinary file is valid. Directories, FIFOs and other
nonregular source paths are rejected. Opening nonblocking and inspecting
the actual descriptor prevents a replaced FIFO from blocking the open;
file contents are read until EOF, including inputs spanning buffers.
This does not make the compiler an adversarial filesystem sandbox.

```sh
ctest --test-dir build/release -R '^input_path$' --output-on-failure
python3 tests/input_path.py build/release/axc
```

The [real source-path observations](../metrics/verification/input-path-regression.json)
retain exact output and bounded baseline timeout dispositions. No timed
out run is represented as a successful compiler exit.

## Named output verification

Named LLVM IR, assembly and object outputs use the same sibling-file
publication rule as native executables. The compiler writes and closes
an exclusive temporary file before replacing the requested destination.
A size-limit error preserves a pre-existing artifact or leaves a fresh
destination absent. Named output symlinks are replaced as directory
entries. Existing regular-file permission bits cannot broaden (the umask
may restrict them further); ownership, ACLs and other metadata are not
preserved. Directories, FIFOs and other special destinations are rejected.
Use the explicit `-o -` stream route (for example, `--emit-llvm -o -`)
for pipelines or shell redirection to special devices. Object stdout
(`-c -o -`) uses a seekable memory buffer because the ELF writer patches
earlier offsets. This avoids invalid headers on pipes, append descriptors
and positioned stdout; the complete object is then written at the caller's
current stream position. Named objects emit directly to a temporary
file. Prefer named output for large objects to avoid additional memory.
The stream destination is not a pathname: even when a literal file named
`-` aliases the input, IR/assembly and object streams remain
available. Actual named hard links and symlinks to source files are
rejected in all emission modes. Native executable `-o -` is a named
path, not a stream. Shell redirection is the caller's responsibility.

```sh
ctest --test-dir build/release -R '^stdout_identity$' --output-on-failure
```


```sh
ctest --test-dir build/release -R '^artifact_output$' --output-on-failure
python3 tests/artifact_output.py build/release/axc
```

The regression issues real limited writes, verifies temporary-file cleanup,
compares successful artifacts byte for byte, and checks that the original
source and unrelated symlink targets survive without broadening private
output permissions. The three-example byte replay is recorded separately
[here](../metrics/verification/named-artifact-binary-replay.json). See [BUG-007](BUGS.md#bug-007--failed-named-artifact-emission-damaged-existing-output).
The 64-byte limit runs in a child process and does not change the
environment's global limits. Atomic replacement assumes a local supported
filesystem and does not imply power-loss durability.

## Object stream verification

```sh
ctest --test-dir build/release -R '^object_stream$' --output-on-failure
build/release/axc examples/dot.ax -O3 -c -o - | cat > /tmp/axiom-dot.o
clang-18 /tmp/axiom-dot.o build/release/libaxiom_rt.a -lm -o /tmp/axiom-dot
/tmp/axiom-dot  # 30
```

The [regression](../tests/object_stream.py) compares named, piped, regular,
append-mode and nonzero-offset output, and checks a real ENOSPC error.
The [measured evidence](../metrics/verification/object-stream-regression.json)
also compares dot and matrix multiply through both paths at O0 and O3,
and links and runs piped objects. A successful stream means exact bytes,
not just ELF magic or zero exit status. The additional memory is
proportional to object size; streams do not offer named-file rollback.

## Inspection output errors

```sh
ctest --test-dir build/release -R '^dump_output$' --output-on-failure
build/release/axc examples/dot.ax --dump-ir >/dev/full  # Linux; must fail
```

The [inspection regression](../tests/dump_output.py) tests real ENOSPC
with all seven dump modes, version and a large token stream. Successful
inspection now flushes stdout and checks the stream state before choosing
the exit status. It does not change ordinary dump bytes, successful
silent `--check`, or source diagnostic failures.
[Raw observations](../metrics/verification/dump-output-regression.json).

## Review and release

- Address wrong output, broken builds and regressions first. Language changes require explicit maintainer approval. Document significant decisions and alternatives in [DESIGN.md](DESIGN.md).
- Use small, tested Conventional Commits with accurate authorship and required attribution. Advance `development` by fast-forward only. Preserve both histories after a squash. Never force-push.
- Squash into `main` only after required reviews and every required check, including the full [CI matrix](../.github/workflows), pass on the current pull request head. Recheck the merge result.
- Keep the [changelog](CHANGELOG.md), [project status](STATUS.md) and measurement records current. Link release decisions to a merged revision, its CI results and the evidence for each acceptance criterion, including the scaffold.

## Reproducing the reports

Run `bash tests/reproduce.sh HEAD` with Git, Python 3 and tokei with JSON support. The script extracts a clean Git snapshot, regenerates the reports twice from the saved trials and compares SHA-256 digests across both passes and against the nine tracked outputs (eight in earlier revisions). A mismatch between passes indicates unstable generation. A mismatch only against the archive indicates stale output or a changed toolchain. It never runs benchmarks or changes working-tree measurements. Pass a different revision to check older inputs. Compare runs using the same tokei version because language recognition can change.

The [evidence tests](../tests/release_evidence.py) run during replay, after the local matrix has been recorded. They damage temporary copies of the logs and verify that inconsistent counts, failed stages and sanitizer or analysis findings stop report generation. These tests run outside CTest because the verification script replaces the matrix incrementally while it runs CTest.

A parallel scan can return file records in different orders. Sorting JSON keys alone leaves arrays untouched. [The normalizer](../scripts/order_loc.py) sorts both per-language reports and child lists by path, including the copies in the total. It preserves file statistics and repeated entries. The scan replaces the previous inventory only after the entire pipeline succeeds. [The CTest regression](../tests/inventory.py) forces opposite orders and a scanner failure, so it can exercise these cases without relying on thread timing or a system tokei installation.

### Distinct test identities

The [selected identity inventory](../metrics/test-inventory.json) is regenerated
by `python3 scripts/test_inventory.py` and included in report replay. It uses
the actual passing release group and detail logs, matches unit names to
definitions, and validates generated native archives against their input and
oracle generators. The token fingerprint ignores comments and the four
whitespace characters accepted by the lexer while retaining token boundaries
and invalid characters. Axiom source identities shared by a golden case and
several execution routes appear once with multiple evidence observations.
Unit identities use their suite and test name. The primary category is only
a deterministic grouping, not a coverage claim. The inventory retains source,
available expected-result and release log digests; it does not infer source
identity from a bare timing or a CTest count. Some groups lack per-case
evidence and are deliberately excluded. Different token sequences are not
proof of different semantics; review the represented behavior rather than
optimizing for the count. Benchmark and fuzz workloads, repeat flag runs and
repeat configurations do not inflate the inventory.

### Long grouped-expression evidence

Run `ctest --test-dir build/release -R '^long_expressions$' --output-on-failure`
to check the same four sources on both native paths at O0 and O3. The
[archive](../metrics/verification/long-expressions.json) contains the earlier
sanitized compiler outcomes, including the failed grouped-addition builds
and the passing controls. Report replay requires the exact source and oracle
for all sixteen candidate mode observations, the recorded baseline
sanitizer summary and every current release result. The four sources enter
the identity inventory once each, not once per route, level or rerun.
Run `python3 tests/long_expression_evidence_checks.py` to exercise rejection
of damaged copies without changing the archived measurement.

### Grouped right operands and observable behavior

`ctest --test-dir build/release -R '^right_expressions$' --output-on-failure`
checks a long grouped expression on the right of subtraction and Boolean
operators. Four generated sources distinguish exact evaluation order,
a skipped right operand, an evaluated right operand, and a trapping
right operand, including preceding output and the original trap location.
The direct compiler and four graph configurations run at O0 and O3.
The live release detail records actual output, exit status and source
fingerprints for each route and level. Report replay verifies the complete
set and counts each source once; no new general stack resource bound or
change to language semantics is implied.

### Rectangular floating-point correctness

`ctest --test-dir build/release -R 'ir_matvec_fp|matvec_fp_evidence' --output-on-failure`
runs the generated small rectangular kernels and validates the archived full
outputs, respectively. To record a new comparison including the independently
built accepted compiler, run:

```sh
python3 tests/ir_matvec_fp.py build/release/axc \
  --reference /path/to/accepted/build/release/axc --evidence /tmp/matvec-fp.json
```

The independent Python model evaluates multiplication and addition separately
and visits each element in increasing shared-dimension order. Hexadecimal
binary64 identities preserve signed zero; infinities are distinguished and
NaN payload/sign are deliberately unspecified. The archive validator rejects
changed expectations, absent compiler modes, failed runs and source changes.
A deliberately reversed compiled reduction must fail the same oracle. This
is correctness evidence, not performance or additional fuzz evidence.

## Minimal Ubuntu installation check

In a clean Ubuntu 24.04 environment, install only the packages in the [quick start](../README.md#quick-start). Run `bash tests/quickstart.sh` in a fresh source checkout. This deliberately runs outside CTest so the test, coverage and benchmark dependencies cannot mask a missing build dependency. It refuses to reuse a pre-existing quick-start build.

The [Ubuntu 24.04.5 log](../metrics/verification/ubuntu-quickstart.log) comes from a clean Ubuntu Base amd64 filesystem in a Linux user namespace. We extracted a source snapshot into a directory with spaces, used the distribution toolchain and omitted recommended packages. The log records package versions and normalizes the temporary directory name. This covers local compilation, inspecting code, a modified prediction, a shape diagnostic and moving the installation. It does not exercise network cloning or a different kernel.

## Fuzz evidence

Build the Clang [fuzz targets](../README.md) and run the frontend with the decimal boundary cases.

```sh
cmake --preset fuzz
cmake --build --preset fuzz --target fuzz_frontend
scripts/fuzz.sh frontend 600
python3 tests/campaigns.py
python3 scripts/collect_metrics.py
```

Each run gets a fresh writable corpus and a UTC timestamp in its filenames. Keep the matching JSON and compressed log together. The frontend adds the padded minimum integer and three overflow cases to the three original seeds. The [December 16 record](../metrics/fuzz-frontend-20261216.json) lists the files and exact compiler revision. That run used the same seven inputs in a single read-only seed directory. Its external symbolizer was unavailable, which limits symbolic stack traces. The fuzzer completed with no sanitizer error.

The [collector](../scripts/collect_metrics.py) compares final counts, seed and target with the metadata. It hashes the decompressed bytes so recompressing a log cannot add executions. A failure or partial record blocks regeneration. Retain failing inputs for reduction as required by the [specification](SPEC.md). Keep interrupted attempts separate from complete campaigns.

## Generated Boolean programs

Mutating text can produce syntax errors before control flow is checked. The [logic target](../tests/fuzz/logic.cpp) takes up to 128 bytes and builds a well-typed condition with at most eight levels of generator recursion. Each choice contributes a fragment of source and an independently computed Boolean answer. Some fragments hide an integer division by zero behind a short-circuit operator.

```sh
cmake --preset fuzz
cmake --build --preset fuzz --target fuzz_logic
scripts/fuzz.sh logic 600
python3 tests/campaigns.py
```

The target lexes, parses and type checks a program with an early return. It lowers the function using the same verifier as `--dump-ir`. A bounded walker follows only the chosen path. A reachable division, failed lowering or different return value aborts the run. The [unit tests](../tests/unit/ir.cpp) exercise the harness without requiring libFuzzer. This comparison covers the forward graph. The [native comparison](../tests/ir_logic.py) checks the reference compiler separately.

The script writes three binary seeds to a fresh directory. Keep them separate from the source corpus. Replay a saved input with `build/fuzz/fuzz_logic path/to/input`. Record the metadata and compressed log once per completed run. The [results](../metrics/RESULTS.md#fuzz-campaigns) separate generated executions from source fuzzing. An execution need not represent a distinct program.

## Native test output paths

The [Clang debug pull request check](https://github.com/rasulshair/Axiom/actions/runs/49788026183/job/153388091473) at `6bd26d6` failed in Python while opening a previously executed binary for writing. The intended test was whether failed compilation preserves an existing file. The [native comparison](../tests/ir_native.py) now assigns each link a fresh path and creates the marker separately. This avoids Linux `ETXTBSY` without retries or ignoring an execution failure. Run `python3 tests/ir_native.py build/debug/axc tests/lit/ir/native.ax` to exercise all comparisons and the preservation check.

The January 1 late-clean push checks hit the same failure pattern in
a different regression, [BUG-022](BUGS.md#bug-022--late-clean-rejection-test-truncated-a-recently-executed-file).
Use exclusive creation of an independent sentinel path for rejection
tests; do not truncate a path previously used for execution. Re-run
`ctest --test-dir build/debug -R '^ir_late_cleanup$' --output-on-failure`
to exercise the 194 native oracle comparisons and the original rejection
assertions.

The native executable path now stages a successful link in a unique sibling
file before renaming it to the requested destination. A failed link leaves an
existing destination untouched. A successful link replaces an output symlink
itself (not its target); directories and special files are rejected. This is
not a crash-durability guarantee or protection from hostile concurrent changes
to a shared directory. Exercise real isolated failures with:

```sh
python3 tests/native_link.py build/release/axc
```

The test copies the compiler and runtime into a scratch directory; it does not
modify an installed runtime. The [red/green record](../metrics/verification/native-link-regression.json)
documents the original failure and the corrected result. Six native artifact
pairs also match the baseline exactly using the [binary replay](../tests/native_link_binary_replay.py)
with an independently built baseline compiler and the current release compiler.
It compares bytes and expected output, not timing.

A successful native rebuild of an existing regular file also treats its
previous group/other access bits as an upper bound. The linker's owner mode
is retained so the new program can be run; a stricter process umask still
applies. This does not copy ownership, ACLs or special permission bits, and
an output symlink is not used as a permissions template. To reproduce the
private replacement regression and verify both compiler paths:

```sh
python3 tests/native_mode.py build/release/axc
# Optionally capture actual red/green evidence with a separately built prior compiler:
# python3 scripts/native_mode_evidence.py "$prior/axc" build/release/axc "$scratch/native-mode.json"
umask 022
: > private-program
chmod 700 private-program
./build/release/axc examples/dot.ax -o private-program
stat -c %a private-program  # 700
./private-program          # 30
```

## Comparing native scalar paths

Build the reference in a separate directory. The following commands use the accepted compiler and the release build from the current checkout.

```sh
scratch=$(mktemp -d)
mkdir "$scratch/reference"
git archive d0daefdde1502682b19a494c4e697a227745a6b8 | tar xf - -C "$scratch/reference"
(cd "$scratch/reference" && cmake --preset release && cmake --build --preset release --target axc)
cmake --preset release
cmake --build --preset release --target axc
python3 tests/ir_native.py build/release/axc tests/lit/ir/native.ax \
  --reference "$scratch/reference/build/release/axc" > "$scratch/observations.jsonl"
diff -u metrics/verification/scalar-paths.jsonl "$scratch/observations.jsonl"
```

The [comparison](../tests/ir_native.py) checks expected exit status, stdout and stderr at O0 and O3. It fails on a discrepancy and records the input hash, including for generated variants that share a filename. The [archive](../metrics/verification/scalar-paths.jsonl) contains one row per input, mode and compiler path. Count distinct hashes when examining input diversity. The graph runs with dead store elimination off and on. The CTest run compares the current paths with the expected answers without requiring the historical checkout.

The [report validator](../scripts/graph_evidence.py) regenerates the input texts without compiling them. It checks the complete set of input hashes, compiler routes and optimization levels, plus each recorded outcome against the native test's independent expected answer. It also checks phase sample counts, source hashes and consistency of instruction counts across identical modules. If a fixture changes, rerun its comparison and refresh the affected archive before updating reports. Replaying saved observations checks internal consistency. Rebuilding and executing the programs is a separate check.

## Generated control flow

The [path checker](../tests/fuzz/flow_oracle.hpp) builds a scalar program from at most 16 bytes. Each byte selects a complete statement, including branches, loops, shadowed bindings, assignments, returns and potentially trapping operations. The target analyzes the resulting graph without executing the generated native code.

```sh
cmake --preset fuzz
cmake --build --preset fuzz --target fuzz_flow
scripts/fuzz.sh flow 600
python3 tests/campaigns.py
```

The compiler computes live slots backwards. The independent check starts at a block boundary or just after a write, then searches forward for a read. A declaration, another write to the same slot or a return stops that path. Visiting each instruction at most once per search bounds the work in cycles. Both sides of a branch remain possible, including branches that could be simplified later. The two methods must agree about each slot at each block boundary and the full set of dead stores.

After elimination, every surviving operation must retain its type, source position, literal and branch targets. The checker computes each expected operand by subtracting the number of earlier removed writes. The revised graph must also pass the ordinary verifier. This tests structural correctness, with the [native comparisons](#comparing-native-scalar-paths) checking observable behavior separately.

The [unit suite](../tests/unit/liveness.cpp) runs fixed examples without libFuzzer. To check sensitivity in a disposable copy, change the worklist condition in [liveness.cpp](../src/ir/liveness.cpp) from `!queued[pred]` to `pred < block && !queued[pred]`. Rebuild the release unit target and run `build/release/unit --gtest_filter=Liveness.CompareForwardPathsWithBackwardFacts`. Omitting loop predecessors caused the checker to abort in this experiment. The unmodified test passed. The deliberately faulty variant is excluded from compiler defect and fuzz counts.

## Cross-block constant propagation

The [constant tests](../tests/ir_constants.py) check the exact graph locations
and number of load replacements, then compile the same programs on five
current routes at O0 and O3. To capture a native comparison against the
accepted reference in a separate checkout, run:

```sh
python3 tests/ir_constants.py build/release/axc \
  --reference /path/to/accepted/build/release/axc > /tmp/constant-paths.jsonl
python3 scripts/compare_constants.py > /tmp/constant-phases.json
```

The reference is the [accepted source revision](ACCEPTANCE.md).
The recorded outcomes include the source hash, flags, route, exit status,
stdout and stderr. The report checks that every outcome matches the
independent expected answer. The compiler measurements pin a core, warm each
setting and rotate the order of six measured rounds per input and level.
They disable AST folding and DCE. LLVM's O0 and O2 output is measured
separately with neither scalar pass, constant propagation, dead store
elimination and both. The graphs are checked independently of native output.
The [analysis rationale](DESIGN.md#constants-across-scalar-blocks) documents
limitations of the conservative fact representation.

## Bounded graph execution

The [execution oracle](../tests/fuzz/execute_oracle.hpp) interprets verified
integer and Boolean graphs without LLVM or native execution. It records the
visited block sequence, exact printed values, return value, trap location or
exhaustion of a 128-block budget. Both operands of a checked division are
evaluated before detecting zero and signed overflow. Unsigned arithmetic
preserves i64 wrapping. The bound counts block entries, so removing a store
does not change the comparison limit.

The [fixed cases](../tests/unit/execute.cpp) check the interpreter separately
against wrapping, signed remainder, division traps, early returns, short circuits
and a bounded infinite loop. A deliberately altered literal in an otherwise
valid graph must give a different execution. The generated comparison constructs
a well-typed program from up to 16 bytes selecting 32 statements. It compares
the unmodified graph with constant propagation, dead store elimination and
both in compiler order. Every candidate must pass the verifier.

```sh
cmake --preset fuzz
cmake --build --preset fuzz --target fuzz_execute
scripts/fuzz.sh execute 600
python3 tests/campaigns.py
```

Three binary seeds start a fresh corpus. Replay a saved generated input using
`build/fuzz/fuzz_execute path/to/input`. These are graph executions; they
do not test native code or floating-point behavior. A budget exhaustion
compares only the bounded prefix, not eventual termination. Native behavior
is independently checked by [the scalar path tests](../tests/ir_constants.py).


## Comparing scalar calls

Use the accepted compiler built as in [the scalar comparison](#comparing-native-scalar-paths).

```sh
python3 tests/ir_calls.py build/release/axc tests/lit/ir/calls.ax \
  --reference "$scratch/reference/build/release/axc" > "$scratch/calls.jsonl"
diff -u metrics/verification/call-paths.jsonl "$scratch/calls.jsonl"
```

The [archive](../metrics/verification/call-paths.jsonl) records exact
stdout, stderr and exit status for every input, optimization level and
route. The test includes mutual recursion, argument and callee traps, calls
whose results are discarded, floating-point returns and short circuits.
Report replay reconstructs the expected answers and checks that no route
is missing. The [quick-start check](../tests/quickstart.sh) also edits a
call argument in a clean minimal build.

## Comparing math built-ins

Use the same accepted compiler and release build as in the native scalar
comparison.

```sh
python3 tests/ir_builtins.py build/release/axc tests/lit/ir/numerics.ax \
  --reference "$scratch/reference/build/release/axc" > "$scratch/builtins.jsonl"
diff -u metrics/verification/builtin-paths.jsonl "$scratch/builtins.jsonl"
```

The expected values include integer minimum absolute value, NaN comparison,
floating-point min/max and a trap in a discarded assignment. The script
also inspects the graph and O0 LLVM output to confirm that both unused
clock reads remain. The raw clock readings are not archived as timing
data. The minimal workflow edits the magnitude example and checks the
predicted result.

## Comparing scalar procedures

With the same release and accepted reference builds:

```sh
python3 tests/ir_procedures.py build/release/axc tests/lit/ir/procedures.ax \
  --reference "$scratch/reference/build/release/axc" > "$scratch/procedures.jsonl"
diff -u metrics/verification/procedure-paths.jsonl "$scratch/procedures.jsonl"
```

The [archive](../metrics/verification/procedure-paths.jsonl) includes implicit
returns, explicit returns on both arms, a loop that returns from its enclosing
procedure, a recursive countdown and a division in an unused expression.
The call, math and procedure tests share a native comparison runner that
uses a fresh output path for every link. Their saved expected answers and
input hashes remain distinct.

## Comparing array kernels

Use the accepted reference executable built as in the native scalar
comparison. The array fixture includes a dot product, non-square
transpose, per-iteration zeroing, heap scopes and early return. The script
also runs the line fit, aliasing and forwarding cases, and index traps
with observable index and right-hand-side expressions.

```sh
python3 tests/ir_arrays.py build/release/axc tests/lit/ir/array_kernel.ax \
  --reference "$scratch/reference/build/release/axc" > "$scratch/arrays.jsonl"
diff -u metrics/verification/array-paths.jsonl "$scratch/arrays.jsonl"
```

The checked comparison records one row per source hash, mode and route.
The positive cases are also exercised with no inlining and explicit
unchecked O3 compilation, with both passes enabled versus the direct
backend. Those additional runs are not part of the archived count.
These are correctness checks, not numerical performance measurements.

The fixture additionally emits native object files and relinks them with the actual
C runtime and [GNU link wrappers](../tests/array_lifetime.c). These verify
four heap allocations, peak nesting two, reverse-order deallocation and
zero live allocations at successful exit in both O0 and O3. This is a
targeted ownership check, not a general leak detector. The independent
C++ differential test also runs all examples and the six benchmark
families through five graph configurations, including checked and explicit
unchecked modes. The usual direct comparison remains unchanged.

The source diagnostic suite also invokes the graph driver on every invalid
syntax and type fixture, checks identical diagnostics and ensures an existing
output file remains unchanged. These are additional route checks on the same
negative inputs, not additional distinct tests. Discarding a valid local or
borrowed array reference does not load an element or extend ownership.

## Generated array programs

```sh
cmake --preset fuzz
cmake --build build/fuzz --target fuzz_array
bash scripts/fuzz.sh array 900
```

Each input of at most 16 bytes describes a bounded fixed-shape array program.
The [generator and independent model](../tests/fuzz/array_oracle.hpp) build
expected values and exact floating-point bit traces independently of the IR
builder. They cover checked array indices, zero initialization, writes,
signed zero, scalar snapshots, nested scopes and loops, early return, and the
first out-of-bounds index, extent and location. The interpreter then compares
all four combinations of scalar passes. It does not execute native code, and
the generated programs do not exercise parameter forwarding or LLVM alias
attributes; the native suites cover those separately. Seed-corpus replay after
compiler changes is a regression check, excluded from cumulative campaign totals.
The archived campaign records compiler source hashes and the independently
matching published compiler revision, alongside the test-only oracle hashes.

Replay the preserved corpus, excluding this run from campaign totals:

```sh
mkdir -p build/array-corpus-replay
tar xzf metrics/verification/array-corpus.tar.gz -C build/array-corpus-replay
build/fuzz/fuzz_array build/array-corpus-replay -runs=0 -max_len=16 -timeout=10 -print_final_stats=1
```

The report validator checks the archive digest, safe member names and the
actual seeds/hashes, and compares the file inventory with the replay log.

## Matrix tiling regression and report replay

```sh
ctest --test-dir build/release -R '^ir_tiling$' --output-on-failure
python3 tests/ir_tiling.py build/release/axc build/release/matmul_oracle
```

To compare against the accepted v1.0 path, build its pinned archive separately
and pass `--reference /path/to/reference/build/release/axc` to the test. The
[correctness record](../metrics/verification/tiling-correctness.json) pins both
compiler hashes, C++ oracle, generator and the raw log. The
[release-evidence suite](../tests/release_evidence.py) rejects missing or
reordered trials, changed source/binary/output digests, impossible timing and
corrupted correctness logs. The timing report also independently derives the
expected ordinary matrix digest from the input residue periods. This checks
record consistency without rerunning the performance experiment; it is not
a claim that replayed numbers were newly measured.

### Row/k-block comparison

```sh
ctest --test-dir build/release -R '^ir_row_blocks$' --output-on-failure
python3 tests/ir_row_blocks.py build/release/axc build/release/matmul_oracle
```

The [raw timing and mnemonic traces](../metrics/verification/row-blocks-runtime)
are checked against the generator, independent exact ordinary-matrix digest,
expected round positions, compiler and flags. The [correctness
log](../metrics/verification/row-blocks-correctness.log) includes comparisons
against the accepted reference and checks small partial tiles on both paths.
To reproduce full code generation, run the [benchmark](../bench/README.md#keeping-the-full-width-inner-loop)
with the exact compiler, flags and host. The complete hot-kernel IR and
assembly are identified by SHA-256 in the public record; the report derives
counts from the retained mnemonic traces, not estimates.

## Standalone bounded runtime

On the supported Linux toolchain, ordinary test builds exercise the separate
C11 team library. Neither the compiler nor an emitted Axiom program links
it. To exercise only the runtime test in an existing build:

```sh
ctest --test-dir build/release -R '^parallel_runtime$' --output-on-failure
```

To build the prototype without any test dependencies:

```sh
cmake -S . -B build/parallel-only -G Ninja -DBUILD_TESTING=OFF -DAX_PARALLEL_RUNTIME=ON
cmake --build build/parallel-only --target axiom_parallel_rt
```

The local [standalone verifier](../scripts/verify_parallel.py) uses Clang 18,
GCC 13, LLVM coverage tools and GNU linker wrapping. It checks normal execution,
ASan/UBSan (leak detection off), TSan and runtime-only source coverage;
failed verification never promotes a partial set of raw records.

```sh
python3 scripts/verify_parallel.py
python3 tests/release_evidence.py ParallelEvidence
```

See [the design contract](DESIGN.md#bounded-worker-team-prototype). The library
is an experimental C API, not a new Axiom language feature or a public API
stability promise. The compiler's checked default execution has not changed.

### Numerical dispatch smoke and measurement

```sh
ctest --test-dir build/release -R '^parallel_(runtime|dispatch)$' --output-on-failure
python3 tests/release_evidence.py DispatchEvidence
python3 bench/measure_parallel.py /tmp/parallel-dispatch.jsonl
```

The smoke test executes the actual callback with small scalar-reference
cases and rejects invalid CLI arguments; it asserts values, not speed.
The evidence validator rejects wrong protocol, reordered or missing records,
changed source, fallback recorded as requested workers, incorrect checksum
even when the raw output agrees, and impossible elapsed times. The
[method](../bench/README.md#bounded-runtime-dispatch) describes timing and
the limitations of this shared-host experiment.

### Loop legality inspection

```sh
ctest --test-dir build/release -R 'ParallelProof|^parallel_proof$' --output-on-failure
./axiom parallel examples/parallel.ax
```

The internal proof is read-only and verifies the complete typed graph
before classification. The unit cases exercise distinct owned and borrowed
arrays, same-array and forwarded aliasing, constant/dynamic/shifted bounds,
scalar recurrences, trap and effect candidates, malformed graphs, and
unsupported control flow. The CLI test runs the editable example through
direct and experimental serial paths, inspects the exact rejection
messages and source locations, and ensures the inspector does not replace
an existing output file. It rejects an invalid source without printing a
partial plan. The separate [C++ example reference](../bench/cpp/parallel_example_reference.cpp)
independently evaluates the example with a closed-form arithmetic progression.
The historical timed benchmark reference remains byte-identical.

## Opt-in compiled parallel verification

Use the existing LLVM 18 build environment. The separate runtime is built
automatically in test builds. The explicit install option places its
archive alongside the matching compiler:

```sh
cmake -S . -B build/parallel -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=OFF -DAX_PARALLEL_RUNTIME=ON
cmake --build build/parallel --target axc
prefix="$HOME/.local/axiom-parallel"  # choose an unused dedicated prefix
cmake --install build/parallel --prefix "$prefix"
work=$(mktemp -d)
"$prefix/bin/axc" "$prefix/share/axiom/examples/parallel.ax" --via-ir \
  --parallel-workers=4 -O3 -o "$work/example"
"$work/example" | diff -u "$prefix/share/axiom/examples/parallel.out" -
python3 tests/install.py cmake build/parallel
```

The installed `axc` accepts both `--parallel-workers=4` (the same spelling
as the launcher) and `--parallel-workers 4`. Counts must be 1 through 32;
choose only one spelling for a given invocation. The explicit graph route
is still required. The expected output is `20`, `204`; an empty diff confirms the result.
The opt-in package includes the matching parallel archive and editable
sample with its expected answer. The installed compiler can be relocated
with both matching archives. Change the sample's `b[i] = 2.0;` to `3.0` in
an editable copy: the result becomes `22`, `238`. The installation test
checks the exact package inventory, direct and graph (one and four worker)
outputs, and LLVM dispatch only for the four-worker path. CI runs this
check on a separate test-disabled opt-in build. The ordinary minimal install
still omits the parallel archive and sample and gives an actionable error
if requested native code actually needs the archive. No automatic parallel
execution is enabled.

```sh
ctest --test-dir build/release -R '^parallel_codegen$' --output-on-failure
python3 scripts/verify_compiled_parallel.py build/release/axc /tmp/axiom-codegen-race
python3 bench/measure_compiled_parallel.py build/release/axc /tmp/axiom-native-parallel.jsonl /tmp/axiom-native-stdout
```

Use new output paths; the evidence tools refuse overwriting prior records.
The race check explicitly marks the emitted IR for TSan and verifies
instrumentation inside the callback before running exact output tests.
This is separate from ordinary ASan/UBSan compiler testing. The benchmark
pins available CPUs, compares requested worker counts with the same
serial graph, and checks every element outside the timer. See the
[protocol](../bench/README.md#compiled-parallel-kernels). No automatic
profitability or new language semantics are enabled.

### Binary64 worker edge cases

The [parallel floating-point regression](../tests/parallel_float_edges.py)
uses a Python binary64 oracle, not compiler output as its expected answer.
A canonical independent 17-element loop checks signed zero by reciprocals,
subnormal rounding, overflow, unordered NaN comparisons and ordered
multiply/add rounding. A second loop uses square root, outside the
outlining subset; it must retain the same answers **without** a callback.
Both cases compare direct and serial graph with requested 2, 4, 17 and 32
workers, with optional graph constant/liveness passes on and off, at O0
and O3. The original two sources also test explicit SLP, no unroll,
late unroll and SLP plus late unroll at O3. Additional independent
arithmetic/refusal shapes have lengths 7/8/9 and 31/32/33. Compare
direct, serial graph, requested 32 workers and the composed SLP plus
late-unroll schedule at O3 around the recorded eight-double vector
width and the worker ceiling. These are shape boundaries, not evidence
that a particular vector width was selected or that all workers ran.
Distinct source programs count once, not once per configuration.

```sh
ctest --test-dir build/release -R '^parallel_float_edges$' --output-on-failure
```

The [recording](../metrics/verification/parallel-float-edges.json.gz)
contains raw program stdout and LLVM IR for the same run with the exact
previous main direct compiler as an additional reference. The
[evidence validator](../scripts/parallel_float_evidence.py) verifies input
and output digests, exact route flags, complete mode coverage, callback dispatch calls and
the reference fingerprint from the recorded clean installation.
Reproduce using a verified relocated compiler from
[83ea9b1](https://github.com/rasulshair/Axiom/commit/83ea9b122d6e27639941168ee4fd68a28f4ec79e)
and a fresh output name. Set `reference_prefix` to that verified
installation directory:

```sh
python3 tests/parallel_float_edges.py build/release/axc \
  --reference "$reference_prefix/bin/axc" \
  --reference-revision 83ea9b122d6e27639941168ee4fd68a28f4ec79e \
  --record /tmp/axiom-parallel-float.json.gz
```

The result verifies numerical behavior and the emitted dispatch/refusal
shape, not the number of workers actually created, profitability,
general parallel legality, or a race-proof guarantee. The experimental
route remains opt-in.

### All four graph options with a separate installed direct baseline

The complete explicit composition is exercised by
[parallel_float_composed.py](../tests/parallel_float_composed.py), without
changing the source-fingerprinted binary64 generator. The regular test
uses direct O3, serial graph (one requested worker), and graph with 32
requested workers; both graph choices explicitly enable constant
propagation, dead-store elimination, SLP, and late unroll. The 14 existing
inputs exercise independent floating-point arithmetic and call refusal.
All output is compared against the independent binary64 oracle. A callback
and an actual dispatch call must both be present only in eligible
requested-parallel cases; a requested worker count is not evidence of how
many threads processed work.

A minimal default installation deliberately omits the optional parallel
runtime. To test the composition in a clean test-disabled candidate,
build and install as follows (configure the verified main reference
separately with the flag OFF):

```sh
cmake -S . -B build/combined -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=OFF -DAX_PARALLEL_RUNTIME=ON
cmake --build build/combined
cmake --install build/combined --prefix /tmp/axiom-combined
python3 tests/parallel_float_composed.py /tmp/axiom-combined/bin/axc
ctest --test-dir build/release -R '^parallel_float_composed$' --output-on-failure
```

The [published archive](../metrics/verification/parallel-composed.json.gz)
adds the direct O3 reference built and installed from a separate verified
main tree. The [installation log](../metrics/verification/ubuntu-20261229-composed-install.log)
and [provenance](../metrics/verification/ubuntu-20261229-composed-provenance.json)
identify both archived source revisions, actual compiler fingerprints and
the opt-in runtime archive. For fresh evidence from a verified pair, install the separately archived
minimal reference and runtime-enabled candidate into a scratch parent
under the protocol names `dec29-reference-install` and
`dec29-parallel-install`. Retain both actual CMake install command logs
and, from the scratch parent, append:

```sh
sha256sum dec29-reference-install/bin/{axc,libaxiom_rt.a}
test ! -e dec29-reference-install/bin/libaxiom_parallel_rt.a
sha256sum dec29-parallel-install/bin/{axc,libaxiom_rt.a,libaxiom_parallel_rt.a}
```

The [provenance recorder](../scripts/record_composed_install.py) checks
those actual files and hash lines and resolves the verified revisions'
trees. Its output reproduced the recorded provenance byte for byte.
Use a new scratch log and provenance file rather than changing the old
archive:

```sh
python3 scripts/record_composed_install.py SCRATCH_PARENT ACTUAL_INSTALL_LOG NEW_PROVENANCE \
  --compiler-revision CANDIDATE_SHA --reference-revision REFERENCE_SHA
```

When deliberately refreshing these reports, keep the new archive and
its corresponding actual installation log/provenance together.
Record native evidence with `--reference REFERENCE --compiler-revision
SHA --reference-revision SHA --record NEW_FILE`. The file digest alone
does not prove the supplied executable was built from the cited Git
revision; use separately archived, verified sources. Preserve historical
evidence; never change a past measurement's fingerprints to match new
sources. Archive checks:

```sh
python3 tests/parallel_composed_evidence_checks.py
```

This is a numerical/legality regression, not a profitability claim.
The [all-pass native race verifier](../scripts/verify_parallel_composed_race.py)
uses the same installed pair and linker observer as the earlier
composed-schedule protocol, but instruments all seven eligible lengths
with both scalar passes and both explicit schedule choices selected.

```sh
python3 scripts/verify_parallel_composed_race.py \
  CANDIDATE_AXC REFERENCE_AXC /tmp/axiom-composed-race.json.gz \
  --compiler-revision CANDIDATE_SHA --reference-revision REFERENCE_SHA
python3 tests/parallel_composed_race_checks.py
```

Use a fresh output and matching actual installation provenance. Each
native instrumented executable links the runtime source and test-only
observer; it does not use the uninstrumented installed parallel archive
for the instrumented run. In normal execution and an injected failure
of the second thread creation, actual callback read/write instrumentation,
the complete thread lifecycle and the same independent output must agree.
The [raw archive](../metrics/verification/parallel-composed-race.json.gz)
records the real native evidence. Live TSan is an explicit supported-host
check; hosted Clang release validates the saved archive. No general
race-freedom or worker-utilization guarantee is inferred. Repeated flag
routes do not increase the unique identity count.

### Composed-schedule race and setup-fallback verification

Run on the supported Linux toolchain with Clang 18 ThreadSanitizer:

```sh
python3 scripts/verify_parallel_schedule.py build/release/axc /tmp/axiom-schedule-race.json.gz
python3 tests/parallel_schedule_evidence_checks.py
```

Use a fresh output filename. The first command compiles the existing
31- and 33-element binary64 arithmetic programs through the direct O3
path and through the graph path with explicitly requested 32 workers,
SLP and late unroll. It marks every emitted function definition for TSan
and verifies actual read/write instrumentation in the outlined callback.
A test-only GNU linker wrapper observes successful thread creation and
joining. Both normal execution and an injected failure of the second
thread creation must return the same independently expected stdout as
the direct compiler. The normal run must create and join 31 threads;
the failure run must create and join exactly one before synchronous
fallback. Any unexpected stderr, sanitizer report, nonzero exit or
incomplete worker lifecycle rejects the record. The wrapper is never
linked into installed or ordinary native programs.

The [archived raw record](../metrics/verification/parallel-schedule-race.json.gz)
retains the LLVM before and after instrumentation, exact output and
stderr, binary/source fingerprints and the verified compiler-base
revision. The recorder requires the compiler's tracked production
source to match HEAD. Build the supplied compiler from that checkout;
a file digest identifies the actual binary but cannot alone prove how
an externally supplied binary was built. The second command validates
the committed archive, including early failure on tampered results. The
Clang release CI job validates the archive; live TSan remains a separate
explicit check rather than a promise about the hosted runner.
New measurements must use matching source fingerprints; do not edit
historical evidence to make a changed compiler appear verified.

This is a separate native race test, not a sanitizer claim for the
ordinary executable or a proof of race freedom for all inputs. Created
threads are not necessarily all executing a callback. The source cases
already belong to the binary64 inventory, so neither the repeated routes
nor the race/fallback checks enlarge the distinct-source count.

## Local inspection playground verification

The normal CTest group requires only Python's standard library and a
real compiler. It tests modes, typed CFG structure, invalid code and
arguments, local HTTP requests, and subprocess bounds.

```sh
ctest --test-dir build/release -R '^playground$' --output-on-failure
```

The separate optional [browser workflow](../tests/playground_browser.py)
requires Playwright and a local compatible Chromium. Run it with an
existing local browser installation, or let Playwright find its installed
Chromium. There is no browser dependency for the compiler or everyday viewer.

```sh
python3 scripts/record_playground.py build/release/axc /tmp/axiom-playground.json \
  --chromium /path/to/chromium --screenshots /tmp/axiom-playground-screens
```

For a fresh checkout with the supported toolchain, configure and build
with `BUILD_TESTING=OFF`, then smoke the actual launcher and new viewer:

```sh
cmake -S . -B build/quickstart -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake --build build/quickstart
python3 tests/playground_clean.py build/quickstart/axc /tmp/playground-clean.json
```

The [clean smoke record](../metrics/verification/playground-slp-clean.json)
includes the compiler digest, build option, source hashes, expected native
output and real HTTP response check. It adds no runtime dependencies to the viewer.

Choose unused output paths. The recorder saves the actual browser log,
source/test hashes and compiler binary digest only after the real workflow
passes. Replay checks the raw log and exact source identity. Browser testing
is separate from C++ coverage. See [trust boundary and usage](PLAYGROUND.md).

## Generated native parallel differential

The [deterministic generator](../tests/parallel_generated.py) produces
56 distinct numerical source programs covering independent two-output
and overwrite kernels, small/nonmultiple extents, the heap boundary,
same-array and forwarded aliases, shifted reads, dynamic (including
zero) bounds, ordered reductions and checked index failure. It compares
complete native output to an independent integer-arithmetic oracle
that explicitly preserves unary-negated zero. For trapped programs it
derives the expected source column, diagnostic and exit code directly,
rather than assuming that agreement with the baseline is sufficient.
It also checks whether the kernel was actually outlined in the emitted
O0 graph-route module against each expected legality class.

```sh
ctest --test-dir build/release -R '^parallel_generated$' --output-on-failure
python3 tests/parallel_generated.py build/release/axc \
  --record /tmp/axiom-parallel-generated.jsonl --raw-dir /tmp/axiom-parallel-generated
```

Use unused raw and record paths. Each recorded mode stores actual
stdout/stderr digests and exit code; the optional raw directory retains
the exact sources, outlined LLVM and full outputs. Replay regenerates
the source and independent expected outputs/diagnostics and rejects
missing or changed observations. Repeated modes are not counted as
new generated programs, timed benchmark cases or fuzz executions.

### Complete explicit pass composition on generated cases

The current-compiler regression checks the independent numerical oracle,
exact checked exit status and source-located diagnostic, and callback
presence/refusal under all four explicit pass flags at O3. Run it after a
test-enabled build:

```sh
ctest --test-dir build/release -R '^parallel_generated_composed$' --output-on-failure
python3 tests/parallel_generated_composed.py build/release/axc
```

For archive reproduction use separate test-disabled installations: a
minimal direct reference and an explicit runtime-enabled candidate. Use
unused paths and actual verified full Git revisions. For the recorded
December 30 pair, extract `844a548d75e3293954b8c7928db23f676654dd58` as the
reference source and `4933d3099e1cd3fe9eda30bbd0ed0045c35d7710` as the
candidate source. Both trees are identical; independent installation
exercises different runtime availability, not different compiler logic.
Configure with `-DBUILD_TESTING=OFF` and `-DAX_PARALLEL_RUNTIME=OFF` or
`ON`, respectively. Build and install each tree; in the parent directory of
`dec30-reference-install` and `dec30-parallel-install`, save the actual
install commands, output and SHA-256 lines for both `bin/axc`, both
`bin/libaxiom_rt.a` and the candidate `bin/libaxiom_parallel_rt.a`.
For example, in a disposable Git checkout with both pinned commits
available, use the following commands (Bash, LLVM 18 and the documented
Clang toolchain).
The disposable copy keeps existing historical records untouched.

```sh
set -euo pipefail
scratch=$(mktemp -d)
reference=844a548d75e3293954b8c7928db23f676654dd58
candidate=4933d3099e1cd3fe9eda30bbd0ed0045c35d7710
mkdir "$scratch/dec30-reference-source" "$scratch/dec30-parallel-source"
git archive "$reference" | tar -xf - -C "$scratch/dec30-reference-source"
git archive "$candidate" | tar -xf - -C "$scratch/dec30-parallel-source"
export CC=clang-18 CXX=clang++-18
export LLVM_DIR="${LLVM_DIR:-/usr/lib/llvm-18/lib/cmake/llvm}"
export PATH="/usr/lib/llvm-18/bin:$PATH"
(
  cd "$scratch"
  for role in reference parallel; do
    runtime=OFF
    if [ "$role" = parallel ]; then runtime=ON; fi
    set -x
    cmake -S "dec30-$role-source" -B "dec30-$role-build" -G Ninja \
      -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DAX_PARALLEL_RUNTIME="$runtime"
    cmake --build "dec30-$role-build" --target axc
    cmake --install "dec30-$role-build" --prefix "$scratch/dec30-$role-install"
    set +x
  done
  sha256sum dec30-reference-install/bin/{axc,libaxiom_rt.a} \
    dec30-parallel-install/bin/{axc,libaxiom_rt.a,libaxiom_parallel_rt.a}
) > "$scratch/install.log" 2>&1
# Only in the disposable checkout: move prior records away before recording.
evidence=metrics/verification
for item in ubuntu-20261230-generated-composed-install.log \
  ubuntu-20261230-generated-composed-provenance.json parallel-generated-composed.json.gz \
  parallel-generated-race.json.gz; do
  if [ -f "$evidence/$item" ]; then mv "$evidence/$item" "$scratch/prior-$item"; fi
done
cp "$scratch/install.log" "$evidence/ubuntu-20261230-generated-composed-install.log"
python3 scripts/record_composed_install.py "$scratch" \
  "$evidence/ubuntu-20261230-generated-composed-install.log" \
  "$evidence/ubuntu-20261230-generated-composed-provenance.json" \
  --compiler-revision "$candidate" --reference-revision "$reference" --prefix dec30
python3 tests/parallel_generated_composed.py "$scratch/dec30-parallel-install/bin/axc" \
  --reference "$scratch/dec30-reference-install/bin/axc" \
  --record "$evidence/parallel-generated-composed.json.gz" \
  --compiler-revision "$candidate" --reference-revision "$reference"
python3 tests/parallel_generated_composed_checks.py
```

The recorder checks the pinned provenance, current generator, complete
observations, outputs and actual emitted LLVM before writing an unused
result path. Compiler and executable digests can differ across builds;
the independent numerical and legality expectations do not. It reports
no new distinct identities or benchmark/fuzz executions.

The same independently installed pair can verify the actual eligible map
and overwrite callbacks with Clang ThreadSanitizer. Instrument the emitted
LLVM definitions and link the same runtime and test-only lifecycle
wrapper that the binary64 race check uses. Each shape runs normally and
with a real injected second-create failure. The separately installed
direct O3 reference and both instrumented runs must match the independent
full-output oracle; the recorded stderr must contain only the expected
creation/join marker, never a sanitizer warning. Use an unused path in
the disposable checkout:

```sh
python3 scripts/verify_parallel_generated_race.py \
  "$scratch/dec30-parallel-install/bin/axc" "$scratch/dec30-reference-install/bin/axc" \
  "$evidence/parallel-generated-race.json.gz" \
  --compiler-revision "$candidate" --reference-revision "$reference"
python3 tests/parallel_generated_race_checks.py
```

Thread creation and joining do not imply all threads processed elements;
the runtime limits active partitions to the actual element count. These
checks cover the tested normal and injected paths, not all possible
scheduling interleavings. Preserve the historical raw archives.

### Precision-sensitive stencil comparison

Run the native step-wise differential check against the selected build
and the separate accepted reference checkout:

```sh
python3 tests/ir_stencil_fp.py build/release/axc   --reference /path/to/accepted/build/release/axc --evidence /tmp/stencil-fp.json
python3 tests/stencil_fp_checks.py
```

The recorder compares every field element after every step against
ordered binary64 operations, including the halo. It checks signed
zero and subnormal magnitudes exactly and NaN classification but not
NaN payload or sign. The intentionally reordered native variant must
fail the oracle. The archive checks replay the tracked raw evidence,
not the new file in /tmp. The CTest group reruns the current compiler
routes independently; the accepted-reference archive is retained.


### Locate a vectorization remark

```sh
./axiom ir bench/kernels/saxpy.ax -O3 --via-ir --remarks
build/release/axc bench/kernels/saxpy.ax -O3 --via-ir --remarks --emit-llvm
```

Optimization remarks go to stderr; emitted IR stays on stdout. With
optimization enabled, a diagnostic ends in `[source basename:line:column]`
when LLVM retains its source location, or `[source unavailable]`
otherwise. These are locations in the original Axiom source, not an
assertion that a particular optimized instruction maps one-to-one to that
source. Do not treat absence of a remark as proof of an optimization's
absence. For exact artifact checks, run
`ctest --test-dir build/release -R '^remarks_' --output-on-failure`.


The current browser recorder also runs
[the source-remarks browser workflow](../tests/playground_remarks_browser.py);
it checks actual source navigation and exact output instead of relying on
visual mockups. A successful clean test-disabled smoke record includes
the located SAXPY kernel and initializer through the loopback endpoint.

## Experimental initialization-store elimination

Inspect or enable the independent graph pass explicitly with the low-level
compiler or quick-start launcher; the viewer and default compiler route
are unchanged. The launcher accepts the proof only for graph inspection
or native commands using the typed graph backend.

```sh
build/release/axc your-program.ax --dump-ir --ir-array-rse
build/release/axc your-program.ax --via-ir --ir-array-rse -O3 -o /tmp/axiom-rse
ctest --test-dir build/release -R 'ArrayRSE|ir_array_rse|array_rse_evidence' --output-on-failure
python3 tests/ir_array_rse.py build/release/axc \
  --reference /path/to/accepted/build/release/axc --record /tmp/array-rse-paths.json
```

Use an unused output path and the accepted revision listed in the
specification for the reference. The native suite checks independent
expected output/status/diagnostics and verifies store removal counts and
retained index checks. The pass refuses parallel-worker composition.
The boundary regressions generate exact expected values with unbounded host
integers masked to signed 64 bits, then apply truncating signed remainder.
They cover wrapping addition, subtraction and multiplication at the selected
index, preserving both stores when the proof cannot establish equality with
checked host arithmetic. Two loop remainder traps retain prior output, exit
status and the source position, and a balanced expression exceeds the proof
evaluator's work budget without exceeding parser depth. The corresponding
unit tests verify that refusal leaves every instruction and block unchanged.
The accepted route and all four current routes must agree with the independent
oracle, including the remainder trap diagnostics.
Static shape observations do not establish run-time profitability.

The generated RSE checks use six fixed seeds, each with eight loop and
mutation classes and two owned arrays. They compare every output element
against an independent integer oracle, expected graph removal counts and
retained index checks, including full/partial/empty initialization,
outside-range and differing stores, a prior clobber and runtime invariant
cases. Reference comparisons use the same accepted compiler.

```sh
python3 tests/ir_array_rse_generated.py build/release/axc \
  --reference /path/to/accepted/build/release/axc --record /tmp/generated-rse.json.gz
python3 tests/array_rse_generated_checks.py
```

Count each generated source once, not each function or native mode. This
is a differential regression suite, not a new coverage-guided fuzz campaign.

## Full-array stencil initialization proof

The [four stencil controls](../tests/ir_array_rse.py) use exact dyadic
arithmetic, six sweeps and complete array output. They distinguish a same
boundary write from a changed one, a tail-first reassertion followed by a
changed boundary, and a runtime-dependent initialization that must refuse.
The graph assertions preserve all 13 index-check locations and both
sweep calls, remove only the first reassertion in the two proven cases,
and require identical graphs on refusal. Native results are independently
modeled in Python and compared across direct and opt-in graph routes.

```sh
work=$(mktemp -d)
PYTHONPATH=tests python3 -c 'from ir_array_rse import stencil_cases; print(next(stencil_cases())[1], end="")' > "$work/stencil.ax"
./axiom graph "$work/stencil.ax" | grep -c 'array_store '
./axiom graph "$work/stencil.ax" --ir-array-rse | grep -c 'array_store '
./axiom run "$work/stencil.ax" --via-ir --ir-array-rse
# 7 then 6 graph stores; output -3, -2, -1 on separate lines.
```

To inspect the complete matched LLVM pairs without making a speed claim:

```sh
python3 scripts/stencil_rse_shape.py build/release/axc "$work/stencil-llvm.json.gz"
```

The [compressed LLVM archive](../metrics/verification/stencil-rse-llvm.json.gz)
keeps both flag-off/on streams at O0 and O3, byte identities and scalar
or fixed-vector double store-site counts. A removed static store site is
not a runtime count or measured speedup.

The [native and raw graph evidence](../metrics/verification/array-rse-paths.json)
records these along with earlier boundary and trapping controls. It is a
correctness comparison, not an inference of speed or a new benchmark.

### Matched stencil timing

The exploratory protocol holds each complete stencil source and the checked
graph route fixed while switching only the initialization-store proof. Two
cases permit the first boundary reassertion to be removed; the runtime-valued
case refuses and its binary is identical. The exact dyadic oracle checks
every output element. The reported clock interval covers initialization and
six sweeps, excluding output; the outer process interval includes launch
and capture. These small intervals and shared-host scheduling prevent a
causal profitability conclusion. Keep adverse results, and do not change
the default proof policy on this evidence.

After preparing the accepted reference worktree as described above, run
from the repository root with the actual reference path and a fresh output
directory. Verify-only performs exact binary and result checks, not timing:

```sh
work=$(mktemp -d)
python3 bench/stencil_profitability_shape.py --compiler build/release/axc \
  --reference "$ref/build/release/axc" --reference-root "$ref" \
  --output "$work/shape.json"
python3 bench/stencil_profitability_proof.py "$work/shape.json" \
  --compiler build/release/axc --reference "$ref/build/release/axc" \
  --output "$work/proof.json.gz"
python3 bench/stencil_profitability_timing.py --compiler build/release/axc \
  --shape "$work/shape.json" --core 0 --verify-only
```

Use an allowed logical core (see the process affinity) and only run the
timing campaign after observing no concurrent local build, fuzz, or other
benchmark activity. Pinning does not guarantee exclusive physical CPU
access. Capture load and process snapshots before and after, and replace
`--verify-only` with `--idle-confirmed --output "$work/timing.json.gz"`.
The runner records every warmup and measured sample and complete output,
with ten balanced adjacent pairs. An incomplete record is not valid
evidence. Replay using:

```sh
python3 scripts/stencil_profitability_evidence.py "$work/shape.json" \
  --archive "$work/timing.json.gz"
python3 bench/stencil_profitability_proof.py "$work/shape.json" \
  --output "$work/proof.json.gz" --replay
```

[Archived result](../metrics/RESULTS.md#matched-stencil-initialization-proof-timing-exploratory)
includes the actual measurements and limitations. The cohort does not add
to the comparable Hyperfine benchmark count.

## Coverage-guided initialization proof

The [array proof target](../tests/fuzz/arrayrse_oracle.hpp) consumes up to
eight bytes as a legal local-array initialization program, varying array
length, initialized range, selected index, bounded arithmetic, same or
changed values, signed zero, prior clobber, duplicate loop writes, dynamic
bounds and conversion beyond exact integer-to-f64 range. It compares every
output bit to the independently calculated source model. Four graph
configurations compare the actual transformed trace, preserve index-check
counts and verify the remapped graph. Fixed seeds run through the standard
unit suite even without libFuzzer.

```sh
cmake --preset fuzz
cmake --build --preset fuzz --target fuzz_arrayrse
scripts/fuzz.sh arrayrse 90
# Use the actual new campaign filename printed in metrics/.
work=$(mktemp -d)
python3 scripts/replay_array_rse.py metrics/fuzz-arrayrse-REPLACE_WITH_TIMESTAMP.json \
  --output-prefix "$work/corpus"
```

Replace the timestamp with the recorded filename. Use a fresh build
directory for replay; the script refuses to overwrite a previous replay
or archive. It requires the exact binary and source file hashes from
the campaign. The recorded compiler revision is the verified base;
the harness and build changes are recorded by source digest. The
[completed campaign](../metrics/fuzz-arrayrse-20261221T114317Z.json) and
[raw log](../metrics/fuzz-arrayrse-20261221T114317Z.log.gz) are independent
of the [saved corpus replay](../metrics/verification/array-rse-corpus-replay.json).
Replay, preliminary exploration and repeated seed tests are excluded
from cumulative campaign totals. Local sanitizer runs disabled leak
detection.

## Floating-point boundary verification

The exact boundary runner checks decimal ties and subnormal values,
integer-to-binary64 conversions around half-way values, signed-zero joins
and loop back edges, and ordered comparisons/arithmetic with NaN and
infinity. Expectations are exact Boolean outputs derived from binary64
rounding and classification, avoiding platform-specific formatting of
nonfinite or subnormal values. The current direct backend (normal and
without AST folding/dead-code elimination) and four graph settings run at
all four optimization levels. With a separately built accepted reference
compiler, the complete native observations can be recreated:

```sh
python3 tests/float_edges.py build/release/axc \
  --reference "$scratch/reference/build/release/axc" > "$scratch/float-edges.jsonl"
```

Without `--reference`, the same runner is a CTest gate for all current
routes. The [saved archive](../metrics/verification/float-edges.json)
includes distinct source hashes and exact outcomes; report replay checks
that the complete live release observations also match. Repeated routes
and optimization levels are not counted as separate source identities.

## Focused floating-point frontend fuzzing

The additional seeds exercise the same boundary sources as the native
oracle plus out-of-range and malformed exponents. The recorded campaign
used the exact historical compiler revision `d30830c`, not a future
compiler or a native execution oracle. Recreate its input setup in a
separate worktree (set `scratch` to an absolute directory outside the
repository):

```sh
git worktree add --detach "$scratch/frontend-reference" d30830cffd4601ab8cc975a77f221c6b9e588b86
cp tests/fuzz/corpus/float-*.ax "$scratch/frontend-reference/tests/fuzz/corpus/"
cp scripts/frontend_boundary_evidence.py "$scratch/frontend-reference/scripts/"
cd "$scratch/frontend-reference"
cmake --preset fuzz -DBUILD_TESTING=OFF
cmake --build --preset fuzz --target fuzz_frontend
python3 scripts/frontend_boundary_evidence.py --capture "$scratch/frontend-preflight.json"
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 scripts/fuzz.sh frontend 180
# Replace the placeholder with the actual printed campaign JSON filename.
python3 scripts/frontend_boundary_evidence.py \
  metrics/fuzz-frontend-REPLACE_WITH_TIMESTAMP.json "$scratch/frontend-preflight.json" \
  "$scratch/frontend-boundary"
```

The preflight captures source/build hashes, exact seed bytes, toolchain
and instrumented binary digest before the campaign. The replay uses the
same binary and checks the source and seed digests before collecting the
entire resulting corpus. The [original campaign](../metrics/fuzz-frontend-20261223T111950Z.json),
[raw log](../metrics/fuzz-frontend-20261223T111950Z.log.gz),
[replay provenance](../metrics/verification/frontend-boundary-corpus-replay.json)
and [archive](../metrics/verification/frontend-boundary-corpus.tar.gz) are
separate from the native numerical checks. New runs have different
seeds, duration and execution counts. The original local environment
disabled leak detection; this is not proof of leak absence. Replaying
the saved corpus does not increase cumulative campaign totals.

## Literal temporary and output paths

Output directories and the native scratch directory may contain percent
signs, spaces and shell metacharacters. The compiler uses exclusive
temporary files with generated basenames and joins them to literal paths,
rather than expanding a template across the whole directory. For example:

```sh
mkdir -p 'results 100%' 'scratch 100%'
TMPDIR="$PWD/scratch 100%" build/release/axc examples/dot.ax -o 'results 100%/dot'
'results 100%/dot'  # prints 30
```

The [regression](../tests/literal_temp_paths.py) checks named output
and scratch paths independently, both routes and all four output modes,
cleanup, prior private access and byte-for-byte equality with a normal
path. Reproduce the archived red/green evidence with a separately built
`5fde18b` compiler and a candidate:

```sh
python3 scripts/literal_path_evidence.py "$scratch/reference/build/release/axc" \
  build/release/axc "$scratch/literal-path-regression.json"
```

The named file's normal replacement and umask rules are unchanged.

## Array storage and recursive lifetime boundary tests

The threshold is measured in elements: fixed arrays through 8,192
64-bit elements use local stack storage; larger arrays use the existing
heap runtime. Borrowed parameters do not acquire ownership. The test
checks both rank-one and rank-two arrays, repeated zeroing, recursive
owned and borrowed aliases, nested early returns and zero-trip loops.
With a separate accepted reference build, reproduce the oracle:

```sh
python3 tests/heap_boundaries.py build/release/axc \
  --reference "$scratch/reference/build/release/axc" > "$scratch/heap-boundaries.jsonl"
```

The [native observations](../metrics/verification/heap-boundaries.json)
include 72 full executable outcomes plus 48 separately linked runs
using test-only GNU linker wrappers around the real allocation runtime.
The observer compares actual requested element counts, LIFO frees and
empty ownership stacks at exit. It is not a general leak detector or
proof about arbitrary programs. Without `--reference`, CTest checks the
current direct and experimental routes at O0/O3. The six distinct inputs
are counted once each, not once per route, level or observation.

## Editable numerical example: population variance

Try the following commands:

```sh
./axiom run examples/variance.ax
./axiom graph examples/variance.ax --ir-cprop
```

The first output is
the mean and the second is population variance, not sample variance. The
running centered update avoids subtracting two large squared values.
Changing the last reading to `1000000000011.0` gives exactly
`1000000000005` and `14` in the verified example. The independent rational
oracle derives five cases and the C++ reference computes the original
variance using a shifted two-pass formula. To reproduce the six-route
native observations, use:

```sh
python3 tests/variance_example.py build/release/axc \
  --reference "$scratch/reference/build/release/axc" > "$scratch/variance.jsonl"
build/release/variance_example_reference
```

The [archive](../metrics/verification/variance-example.json) distinguishes
actual execution from the rational expected values. This is not a bound on
arbitrary floating-point error or a benchmark. The source and expected
answer are distributed with the relocated install. The historical source
remarks archive contains only the 14 sources measured with its original
revision (56 comparison modes), not newly added examples; its validator
checks those exact names and hashes. Current example and differential
suites still discover new examples automatically.

The separate C++ variance executable keeps the shared timed kernel
reference byte-for-byte unchanged, so archived graph/runtime and alias
benchmark provenance remains valid. Adding a user example must not
retroactively alter which compiled C++ source was measured.

## Long grouped arithmetic

Run the same native-output comparison against a debug build with
AddressSanitizer and UndefinedBehaviorSanitizer active, and then against
the release build.

```sh
python3 tests/long_expressions.py build/debug/axc
ctest --test-dir build/release -R '^long_expressions$' --output-on-failure
```

Binary lowering walks a left spine explicitly, without reassociation.
The tests check numerical and evaluation-order behavior on both compiler
paths. The parser's existing chain and nesting limits are unchanged.

## Local inspection request recovery

Run the real HTTP regression with the supported compiler.

```sh
python3 tests/playground_http_bounds.py build/release/axc
ctest --test-dir build/release -R '^playground_http_bounds$' --output-on-failure
```

The [red/green archive](../metrics/verification/playground-http-regression.json)
contains the actual response status, JSON response check and stderr
disposition for each request. The regression uses only the local server
and obtains an ephemeral session token without logging it. Historical
browser evidence remains pinned to the source hashes at its measured
revision. The current request handling is verified by direct HTTP and
a test-disabled workflow independently of browser rendering.

### Grouped-expression browser recovery

The separate, optional real Chromium workflow exercises three ordinary
editing mistakes after a long grouped arithmetic expression: a missing
right operand, a missing closing delimiter, and an incorrect scalar
type. It verifies that diagnostic buttons select the exact source
characters, the following malformed binding is also diagnosed, stale
LLVM output disappears on edits, and the fully corrected source produces
the same compiler output again. To run with an existing compatible
Chromium or headless shell and Playwright:

```sh
python3 tests/playground_grouped_browser.py build/release/axc /tmp/grouped-browser.json --chromium /path/to/chromium
```

The [archived record](../metrics/verification/playground-grouped-browser.json)
pins the compiler revision, actual binary, source fingerprints, exact
observations and local-only request check. The original run used Chromium
156.0.8078.159; a new run records its own installed browser and compiler.
The [archive validator](../scripts/playground_grouped_evidence.py) treats
the saved run as historical evidence rather than as a claim about later
viewer revisions. Browser testing is optional and adds no runtime dependency.

### Source-coordinate browser recovery

The lexer uses one-based UTF-8 byte locations, including the individual
bytes of an unexpected non-ASCII character. In a browser the selection
indexes are UTF-16, so an editor cannot select just one continuation byte.
The editor now displays the entire selected single-line byte range when
it spans multiple bytes; a single-byte selection or empty EOF caret
retains the ordinary column display. No compiler diagnostic coordinates
or accepted syntax changed.

```sh
ctest --test-dir build/release -R '^playground$' --output-on-failure
python3 tests/playground_coordinates_browser.py build/release/axc /tmp/coordinate-browser.json --chromium /path/to/chromium
```

The test uses actual missing delimiters (including EOF after a UTF-8
comment), a two-byte accented character and a four-byte astral character.
The [baseline](../metrics/verification/coordinate-browser-red.json)
and [fixed](../metrics/verification/coordinate-browser-green.json)
browser records pin the same compiler binary, exact source fingerprints,
selection offsets, diagnostic labels, position display and corrected LLVM.
The archive validator rejects altered or omitted observations. The
existing adapter CTest group checks both native routes against the CLI
diagnostics, including preservation of an existing output artifact.

### Revealing off-screen source locations

The viewer's source input uses unwrapped lines. A DOM selection does not
necessarily scroll that textarea; selecting a real diagnostic at line 103
or byte column 230 previously left the correct selection outside its visible
region. Navigation now checks the vertical line bounds and uses an invisible
DOM text range in the actual editor font for horizontal positioning, including
tab stops, Unicode glyphs and the empty EOF insertion point. It moves an axis
only if the target is outside that axis's viewport. No compiler coordinate or
diagnostic format changes.

```sh
python3 tests/playground_scroll_browser.py build/release/axc /tmp/scroll-browser.json --chromium /path/to/chromium
```

The [baseline browser record](../metrics/verification/scroll-browser-red.json)
and [fixed browser record](../metrics/verification/scroll-browser-green.json)
retain measured viewport geometry, selection and diagnostic labels at desktop
and narrow mobile widths. The cases cover long files and lines, reverse clicks
back near the start, and EOF both after a multibyte comment and on an empty
line. The archive validator checks visible geometry rather than trusting
only a stored success marker. Browser verification remains optional.

### Containing long inspection output

Inspecting longer LLVM or assembly previously let the output's intrinsic
height expand the entire desktop grid, including the source editor. The
explicit shrinkable row and non-growing main flex item preserve the desktop
height while the existing output pane scrolls. The narrow view retains
stacked natural rows, with a bounded results pane. No compiler code, output
limits, content or native execution behavior changed.

```sh
python3 tests/playground_layout_browser.py build/release/axc /tmp/layout-browser.json --chromium /path/to/chromium
```

The optional real-browser workflow inspects an edited SAXPY kernel with
leading comments in LLVM O3 and assembly O0 at 1280, 1024 and 390 pixels.
It compares the full displayed output with the local adapter, reaches the
last output line, verifies a located optimization remark selects the correct
visible source, and compares editor height before/after inspection. The
[baseline](../metrics/verification/layout-browser-red.json) and
[fixed](../metrics/verification/layout-browser-green.json) raw measurements
are pinned to exact sources and the same compiler binary; the archive
validator recomputes the geometry claims and rejects changed output digests.

### Downloading edited source

The viewer previously required manually copying editor text to a file before
running an edited numerical program. The explicit **Download .ax** button
creates a UTF-8 Blob from the current textarea at click time and lets the
browser save `playground.ax`. No endpoint, automatic storage, server file
write, permission expansion or native execution was added.

```sh
python3 tests/playground_download_browser.py build/release/axc /tmp/download-browser.json --chromium /path/to/chromium
```

The real browser workflow edits the matrix-vector input and prepends a Unicode
comment, inspects exact LLVM, downloads the editor at desktop and narrow
widths, compares every saved byte, and invokes the launcher separately in a
scratch directory with spaces. Direct O3 and opt-in graph/SLP both print
12, 32 and 52. Resetting the viewer leaves the downloaded file intact; the
existing inspection stays visible and no request occurs during download.
[Baseline](../metrics/verification/download-browser-red.json) and
[fixed record](../metrics/verification/download-browser-green.json) pin the
compiler and exact source maps. The archive validator checks the complete
set of downloads, source/output identities and both native routes.

### Population variance in the viewer

The existing large-offset population-variance example is also available
through the production loopback server's fixed example list, not an
arbitrary filesystem path. The separate optional browser regression starts
the actual server, selects the example, inspects its f64 graph and loop
edge, edits the fourth reading, inspects the real optimized LLVM output,
downloads exact source bytes and runs the saved source outside the
checkout.

```sh
python3 tests/playground_variance_browser.py build/release/axc /tmp/variance-viewer.json --chromium /path/to/chromium
```

The rational arithmetic oracle independently calculates both means and
population variances. Original (1000000000004, 5) and edited
(1000000000005, 14) each match direct O3 and opt-in graph O3 with both
Axiom scalar passes. The [baseline](../metrics/verification/variance-viewer-red.json)
had no selectable variance example; the
[fixed record](../metrics/verification/variance-viewer-green.json)
also verifies narrow reset, no external requests and no browser errors.
The [fresh test-disabled smoke](../metrics/verification/playground-slp-clean.json)
runs the existing examples and checks the exact five-example inventory
and edited variance LLVM through the real loopback endpoint. Source
fingerprints include the variance source and expected output. The
historical browser reports remain pinned to their actual revisions. The HTTP
red/green archive also retains its actual fixed-server and compiler digests;
every new release detail must independently contain all thirteen live HTTP
checks.

### Explicit compiler paths

`AXIOM_AXC` is an executable path, not a command name. A bare relative
filename is relative to the caller, just like a path with a slash.
The [launcher path regression](../tests/launcher_path.py) checks a bare
filename, slash-relative filename, relative directory containing spaces
and an absolute path, all outside the checkout:

```sh
python3 tests/launcher_path.py build/release/axc --output /tmp/launcher-path.json
```

The [baseline](../metrics/verification/launcher-path-red.json) returned
127 on the three bare-name operations even though the file was executable;
all nine controls passed. The [candidate](../metrics/verification/launcher-path-green.json)
passed all twelve observations, preserving silent checks and exact
variance output in direct O3 and opt-in graph O3. The driver reruns these
cases in all configurations, and both the relocated install test and
clean quickstart test the actual installed executable using a relative
filename from its bin directory. The historical records remain pinned
to their measured launcher and compiler; the current release detail
must contain the live checks with current input hashes.

### Counted-range bound semantics

The counted range evaluates each endpoint once, from lower to upper,
before entering the body, and excludes the signed upper bound. A body
assignment cannot change the saved bounds. An empty or reversed range
still evaluates the endpoints but must not execute its body. Distinct
nested binding IDs preserve the outer index when an inner index is
shadowed. See [structured loops](DESIGN.md#structured-loops).

Run the grouped live test with the supported toolchain:

```sh
ctest --test-dir build/release -R '^range_bounds$' --output-on-failure
```

To independently compare with the accepted compiler, use a clean archive
of the accepted revision already in the repository history:

```sh
scratch=$(mktemp -d)
git archive d0daefdde1502682b19a494c4e697a227745a6b8 | tar xf - -C "$scratch"
cmake -S "$scratch" -B "$scratch/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake --build "$scratch/build"
python3 tests/range_bounds.py build/release/axc --reference "$scratch/build/axc" > "$scratch/ranges.jsonl"
```

The six programs assert exact stdout, stderr and process status at O0/O3
against independent literal and integer-range oracles, not just agreement
with the reference compiler. The [raw archive](../metrics/verification/range-bounds.json)
pins the actual reference and measured candidate compiler digests and
the tested source generator; current release runs are required separately
by the report validator. Only distinct source/expected-result identities
count toward the test inventory. No language or production-code change
was necessary.

### Focused counted-range frontend mutation

The native range tests pin observable behavior. Their six source programs
also add seeds covering nested range and call syntax, lexical shadowing,
large signed literals and trapping expressions to the lexer/parser/type
checker. Frontend mutation does not execute the generated programs and
does not establish numerical agreement.

The recorded campaign ran on the historical verified compiler source
tree at `335af5c861ccd492dab78af153d3ee6e44ff3a23`, with the six
additional inputs and the original thirteen seed files. The same
instrumented binary initialized the original and augmented corpora
with seed 142857. The archived logs show 670 versus 679 libFuzzer
counters and 1,764 versus 1,974 features reached, respectively.
These are instrumentation counters, not source line coverage. Seed
initialization is excluded from cumulative fuzz executions.

To reproduce the setup, from the current working tree choose an absolute
scratch directory outside the repository, then run:

```sh
scratch=$(mktemp -d)
git worktree add --detach "$scratch/reference" 335af5c861ccd492dab78af153d3ee6e44ff3a23
cp tests/fuzz/corpus/range-*.ax "$scratch/reference/tests/fuzz/corpus/"
cp tests/range_bounds.py "$scratch/reference/tests/"
cp scripts/{range_fuzz_preflight,range_fuzz_evidence,capture_range_fuzz}.py "$scratch/reference/scripts/"
cd "$scratch/reference"
cmake --preset fuzz -DBUILD_TESTING=OFF
cmake --build --preset fuzz --target fuzz_frontend
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1
export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
python3 scripts/range_fuzz_preflight.py "$scratch/preflight"
scripts/fuzz.sh frontend 180
# Use the actual timestamp printed by the new run.
python3 scripts/capture_range_fuzz.py metrics/fuzz-frontend-REPLACE_WITH_TIMESTAMP.json \
  "$scratch/preflight/preflight.json" "$scratch/preflight/original.log" \
  "$scratch/preflight/augmented.log" "$scratch/replay"
```

The original [campaign record](../metrics/fuzz-frontend-20261227T120924Z.json)
and [compressed raw log](../metrics/fuzz-frontend-20261227T120924Z.log.gz)
record 1,318,787 completed executions, without a reported sanitizer
failure or crash artifact. The [provenance](../metrics/verification/range-fuzz-replay.json)
pins the actual instrumented binary, source and seed hashes. The
[deduplicated corpus](../metrics/verification/range-fuzz-corpus.tar.gz)
contains all 1,214 distinct retained byte inputs including the initial
seeds; its [same-binary replay](../metrics/verification/range-fuzz-replay.log.gz)
completed 1,215 executions independently. Neither the seed initialization
runs nor the replay count toward cumulative campaign executions. Local
LeakSanitizer was disabled; that does not establish absence of leaks.
A second detached historical worktree independently built the target and
ran the documented seed preflight with identical compiler-source and seed
hashes. Its compiler binary digest differed; the counter counts were
again 670 and 679, and feature counts 1,765 and 1,974. The one-feature
difference is why the recorded comparisons refer to the measured binary.
A fresh campaign can produce different counts and corpus contents.

### Defect register counting

The report's defect count is by unique incident heading (BUG-NNN). The
three classification fields are required once per incident. A documented
fix counts toward `fixes_with_test` only if at least one regression
reference resolves to an existing file under tests. A repository-relative
plain path and a Markdown link relative to docs/BUGS.md are both accepted.
Duplicate references cannot inflate the count. This is a documentation
inventory, not a substitute for actual test-run evidence or a count of
distinct native inputs. [Regression checks](../tests/defect_evidence_checks.py)
run in the inventory CI group and clean release report replay.

### Dependent multi-dispatch verification

The [nine generated inputs](../tests/parallel_multi_dispatch.py) test
successive dependent worker dispatches, same-array shifted refusal and
precise checked traps after successful output. The native archive compares
separate installed direct reference and opt-in parallel compiler routes.
The static IR checks target multiplicity, not basic-block listing order.
The seven nontrapping inputs also exercise the actual compiled callbacks
under TSan with a link-only dispatcher observer and injected failure of
the second pthread creation. Trapping processes are checked separately
by the native test; they do not claim explicit team destruction.

To reproduce on the recorded Ubuntu/LLVM 18 toolchain, use a disposable
checkout containing these tests, with production files matching the
historical candidate and no local production changes. Build and install
the exact pinned revision pair separately. Use fresh scratch paths:

```sh
scratch=$(mktemp -d)
reference=844a548d75e3293954b8c7928db23f676654dd58
candidate=d2b69986d49caf87898aa39b1af084d19eb25759
git worktree add --detach "$scratch/reference" "$reference"
git worktree add --detach "$scratch/parallel" "$candidate"
(
  cd "$scratch"
  for role in reference parallel; do
    parallel=OFF
    if [ "$role" = parallel ]; then parallel=ON; fi
    set -x
    CC=clang-18 CXX=clang++-18 cmake -S "$role" -B "dec30-multi-$role-build" \
      -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
      -DAX_PARALLEL_RUNTIME="$parallel" -DLLVM_DIR=/usr/lib/llvm-18/lib/cmake/llvm
    cmake --build "dec30-multi-$role-build" --target axc
    cmake --install "dec30-multi-$role-build" --prefix "$scratch/dec30-multi-$role-install"
    set +x
  done
  sha256sum dec30-multi-reference-install/bin/{axc,libaxiom_rt.a} \
    dec30-multi-parallel-install/bin/{axc,libaxiom_rt.a,libaxiom_parallel_rt.a}
) > "$scratch/install.log" 2>&1
# Only in the disposable checkout: keep the previous evidence intact.
evidence=metrics/verification
for item in ubuntu-20261230-multi-dispatch-install.log \
  ubuntu-20261230-multi-dispatch-provenance.json parallel-multi-dispatch.json.gz \
  parallel-multi-dispatch-race.json.gz; do
  if [ -f "$evidence/$item" ]; then mv "$evidence/$item" "$scratch/prior-$item"; fi
done
cp "$scratch/install.log" "$evidence/ubuntu-20261230-multi-dispatch-install.log"
python3 scripts/record_composed_install.py "$scratch" \
  "$evidence/ubuntu-20261230-multi-dispatch-install.log" \
  "$evidence/ubuntu-20261230-multi-dispatch-provenance.json" \
  --compiler-revision "$candidate" --reference-revision "$reference" --prefix dec30-multi
python3 tests/parallel_multi_dispatch.py "$scratch/dec30-multi-parallel-install/bin/axc" \
  --reference "$scratch/dec30-multi-reference-install/bin/axc" \
  --record "$evidence/parallel-multi-dispatch.json.gz" \
  --compiler-revision "$candidate" --reference-revision "$reference"
python3 scripts/verify_parallel_multi_dispatch_race.py \
  "$scratch/dec30-multi-parallel-install/bin/axc" "$scratch/dec30-multi-reference-install/bin/axc" \
  "$evidence/parallel-multi-dispatch-race.json.gz" \
  --compiler-revision "$candidate" --reference-revision "$reference"
python3 tests/parallel_multi_dispatch_checks.py
python3 tests/parallel_multi_dispatch_race_checks.py
```

The two archive checks replay byte-accurate evidence; they do not
themselves execute the compiler. Compiler and binary fingerprints may
differ on an independent build; the numerical answers, dispatch targets,
actual lifecycle and precise diagnostics must not. Preserve the prior
logs and use a new dated record rather than relabeling runs.

[Native observations](../metrics/verification/parallel-multi-dispatch.json.gz) ·
[Instrumented callbacks and observed lifecycle](../metrics/verification/parallel-multi-dispatch-race.json.gz) ·
[Install provenance](../metrics/verification/ubuntu-20261230-multi-dispatch-provenance.json).

## Complete serial initialization-proof composition

The [composed test](../tests/ir_array_rse_composed.py) checks the 41 existing
handwritten plus six generated local-array proof programs at O3. It
compares ordinary direct code with the serial graph using constant
propagation, liveness DSE, LLVM SLP and late unroll, with array RSE off/on.
Graph dumps compare the same cprop/DSE combination before and after RSE:
the independently expected removal counts must match and all index
checks must remain. The native oracle checks complete output and precise
trap location/status; the LLVM archive must contain no team dispatch.
The already established restriction against composing RSE with parallel
workers remains in force.

```sh
ctest --test-dir build/release -R '^(ir_array_rse_composed|array_rse_composed_evidence)$' --output-on-failure
python3 tests/array_rse_composed_checks.py
```

The [historical archive](../metrics/verification/array-rse-composed.json.gz)
adds a separately installed accepted v1.0 direct compiler to those three
current routes. [Install identities](../metrics/verification/ubuntu-20261230-rse-composed-provenance.json)
link to the actual accepted build log and existing exact candidate install.
The candidate used the published d2b6998 compiler/runtime source (identical
production source at 48b19e2). Build the accepted source at the revision in
[SPEC.md](SPEC.md) and the pinned candidate using the supported LLVM 18
toolchain. To record a new dated cohort, prepare genuine install provenance
for those exact binaries and use the recorder from a source checkout whose
production files match the pinned candidate. The validated archive is not
altered if a later compiler changes. No timing or new distinct input count
is attached to a repeated route observation.

The recorder invocation, from the pinned source-compatible checkout
containing these test scripts, is:

```sh
python3 tests/ir_array_rse_composed.py "$candidate_prefix/bin/axc" \
  --reference "$reference_prefix/bin/axc" \
  --provenance "$new_install_provenance" --record "$new_archive"
```

Set the provenance fields as in the preserved JSON using the actual
candidate and accepted commit/tree IDs (`git rev-parse REV^{tree}`),
SHA-256 hashes of both installed compilers and runtime archives, and the
actual install logs. Record each file fingerprint in the corresponding
log. The historical validator intentionally checks the historical
paths, identities and digests; a new dated cohort needs its own evidence
and validation record rather than replacement of historical logs.

## Serial initialization proof at the SLP boundary

O2 is the minimum supported optimization level for explicit SLP. The
[O2 composition test](../tests/ir_array_rse_composed_o2.py) reuses the
41 handwritten and six generated proof/counterexample sources rather
than treating an optimization-level rerun as new tests. The accepted
direct compiler, current direct compiler, and current graph compiler
with cprop, liveness DSE, SLP and late unroll (RSE off/on) must return
exactly the same complete output or specified trap.

In addition to the independent store-removal counts, graph checks
compare each bounds check's function, block, array dimension and
source location before/after removal. SSA IDs may legitimately be
renumbered. O1 with all options and O2 with RSE plus parallel workers
must both fail with explicit diagnostics without replacing an existing
output. The default and accepted compiler paths are unchanged.

```sh
ctest --test-dir build/release -R '^(ir_array_rse_composed_o2|array_rse_composed_o2_evidence)$' --output-on-failure
python3 tests/array_rse_composed_o2_checks.py
```

The separately installed test-disabled candidate and accepted
reference used LLVM 18.1.3. See the
[actual native observations](../metrics/verification/array-rse-composed-o2.json.gz),
[build log](../metrics/verification/ubuntu-20261231-rse-o2-builds.log.gz)
and [install provenance](../metrics/verification/ubuntu-20261231-rse-o2-provenance.json).
For a new record, build and install both exact trees independently, use
the captured compiler/runtime SHA-256s and install log digest to write
a new provenance JSON, and invoke:

```sh
python3 tests/ir_array_rse_composed_o2.py "$candidate_prefix/bin/axc" \
  --reference "$reference_prefix/bin/axc" --provenance "$new_provenance" \
  --record "$new_archive"
```

Do not rewrite the O3 archive or claim performance from these
correctness observations. The O2 archive validator deliberately rejects
O3 labels and changed check locations even if their graph hashes are
recalculated.

## Complete parallel composition at O2

The [native regression](../tests/parallel_o2_composed.py) evaluates the
existing generated integer-exact numerical programs, binary64 boundary
programs and multi-dispatch inputs at the minimum supported SLP level.
It compares exact output, diagnostic coordinates and status through
ordinary direct code and the opt-in graph with cprop, liveness DSE, SLP
and late unroll, using one or 32 workers. The historical archive adds an
independently installed accepted v1.0 direct O2 reference. LLVM inspection
requires the expected dispatch or refusal, including distinct callbacks
and the remaining serial dependency in the multi-dispatch cases.

```sh
ctest --test-dir build/release -R '^(parallel_o2_composed|parallel_o2_evidence)$' --output-on-failure
python3 tests/parallel_o2_evidence_checks.py
```

The [O2 TSan recorder](../scripts/verify_parallel_o2_race.py) links actual
emitted LLVM definitions after marking them for native instrumentation.
For each eligible nontrapping input it checks memory-access
instrumentation, compares the accepted O2 output, and requires normal
and injected second-worker-creation failure lifecycle markers.
The multi-dispatch wrapper also observes first/second/first identity,
stable team, count and size. The fault injection and wrappers are
test-only; the default runtime and opt-in legality rules are unchanged.
No general race-freedom or performance claim follows from these cases.

Build from the two verified source trees in
[installation provenance](../metrics/verification/ubuntu-20261231-parallel-o2-provenance.json)
using the supported LLVM 18 toolchain, tests disabled and
`AX_PARALLEL_RUNTIME=ON` only for the candidate. Independently
verify source trees and fingerprints from the logs before recording.
The retained exact
[native archive](../metrics/verification/parallel-o2-composed.json.gz)
and [race archive](../metrics/verification/parallel-o2-race.json.gz)
are validated by separate archive checkers; do not rewrite them when
using another compiler revision or creating a new cohort.

```sh
python3 tests/parallel_o2_composed.py "$candidate_prefix/bin/axc" \
  --reference "$reference_prefix/bin/axc" --provenance "$new_provenance" \
  --record "$new_native_archive"
python3 scripts/verify_parallel_o2_race.py "$candidate_prefix/bin/axc" \
  "$reference_prefix/bin/axc" "$new_provenance" "$new_race_archive"
```

The historical provenance validator intentionally pins the dated
installation paths, source trees and hashes. A new dated cohort needs
its own genuine build logs and corresponding provenance validation.
Repeated O2/O3 inputs, worker counts and fault injection runs are not
additional distinct source identities.

The installed workflow was also checked after an ordinary quick-start
build with the parallel library disabled. The launcher reconfigured
that same build to opt in, produced the expected output, then ordinary
line-fit execution remained unchanged. The resulting opt-in installation
ran the same complete O2 composition after relocation, outside the source
tree. [Actual build options](../metrics/verification/ubuntu-20261231-parallel-o2-build-options.log)
and [workflow log](../metrics/verification/ubuntu-20261231-parallel-o2-launcher-upgrade.log).

```sh
./axiom run examples/parallel.ax -O2 --via-ir --parallel-workers=4 \
  --ir-cprop --ir-dse --ir-slp --ir-unroll=late
# Expected: 20 and 204, on separate lines.
```

### Recursive frame and worker reuse checks

The [recursive regression](../tests/parallel_recursive.py) builds six
sources with O2/O3 and direct, complete serial and complete opt-in
parallel modes. It checks stack and heap local arrays across recursive
frames, a nonmultiple extent and fourth frame, repeated-array alias
refusal, precise checked trap ordering and the zero-depth case.

From a supported LLVM 18 build:

```sh
ctest --test-dir build/release -R '^parallel_recursive' --output-on-failure
```

For installed comparison use the accepted v1.0 compiler and a separate
candidate build with the experimental runtime enabled. See the options
of `tests/parallel_recursive.py --help` and
`scripts/verify_parallel_recursive_race.py --help` for the required
paths. The latter instruments the actual outlined callback bodies with
Clang TSan and a test-only lifecycle wrapper on the calling thread.
The [native archive](../metrics/verification/parallel-recursive.json.gz)
and [instrumented archive](../metrics/verification/parallel-recursive-race.json.gz)
retain source hashes, exact output/diagnostics and LLVM. Archive
mutation tests reject same-count reordered callbacks and wrong-frame
output, altered instrumentation, missing runs, bad fallback and invalid
provenance. Preserve the accepted reference and keep the runtime
opt-in; this test does not broaden the legality proof.

### Coverage-guided parallel legality proof

The [parallel fuzz target](../tests/fuzz/parallel.cpp) consumes at most
five bytes to choose a valid small-array shape, extent, loop variant,
bias and reference roles. The test-only model computes exact array
contents and signed-zero outputs, checked traps and print order before
running the bounded graph interpreter. For every combination of the
two scalar graph passes, it requires the original observable result
and checks eligibility, extent and precise read/write reference sets.
The whole-program case generator separately varies direct, repeated,
forwarded and mixed call sites; one fresh local plus one forwarded
reference may be disjoint, whereas multiple forwarded parameters or
repeated arguments conservatively disable the borrowed-array proof.

```sh
CC=clang-18 CXX=clang++-18 cmake --preset fuzz -DBUILD_TESTING=OFF
cmake --build --preset fuzz --target fuzz_parallel
scripts/fuzz.sh parallel 300
```

The script creates 18 fixed binary seeds in a fresh corpus directory
and captures the actual final count, seed, elapsed and CPU time, source
and binary hashes and sanitizer options. Run
`python3 scripts/replay_parallel.py metrics/fuzz-parallel-TIMESTAMP.json`
with the exact campaign path and binary to retain a same-binary corpus
replay; the replay is explicitly excluded from the cumulative count.
No native lowering or callback execution is inferred from graph-only
fuzzing. Native output, worker lifecycle and TSan comparisons are
separate gates. Local leak detection may be unavailable; record the
actual option rather than claiming LeakSanitizer ran.


### Comparing read-only parallel inspection with selected graph passes

```sh
ctest --test-dir build/release -R '^parallel_(proof|inspection|inspection_evidence)$' --output-on-failure
./axiom parallel examples/inspection/parallel_bound.ax
./axiom parallel examples/inspection/parallel_bound.ax --ir-cprop --ir-dse
```

The ordinary inspector refuses the mutable limit, while the selected
constant propagation proves 17 iterations; the snapshot is independent
of worker count. [The regression](../tests/parallel_inspection.py)
compares exact old and opt-in output headings, verifies no output
destination mutation, compares actual O0 native dispatch with pass
selection and independently predicted output, keeps out-of-bounds and
same-array cases refused, and checks incompatible options. This is
inspection only; no runtime is required for the dump itself. The independent
[test-disabled runtime-off build](../metrics/verification/ubuntu-20261231-inspection-runtime-off.log.gz)
verified the selected inspection without a parallel runtime archive.


### Pass-selected parallel proof in the local viewer

The real [HTTP regression](../tests/playground.py) rejects invalid modes,
unroll/SLP/remarks controls and non-allowlisted passes, while the proof
selector accepts the same scalar passes as the compiler in parallel
inspection. Run the optional real-browser check on a supported local
Chromium/Playwright installation:

```sh
python3 tests/playground_parallel_browser.py build/release/axc /tmp/proof-viewer.json   --chromium /path/to/chromium --expect-fixed
```

The [baseline](../metrics/verification/parallel-viewer-red.json) and
[fixed](../metrics/verification/parallel-viewer-green.json) retain the
same compiler and browser digests, exact raw and pass-selected proof
messages, source hashes, control state, narrow viewport and loopback
request constraints. Both preserve the local-only inspection model;
there is no execution endpoint. The browser environment was provisioned
in a private Debian 13 test workspace with official signed-index
[package provenance](../metrics/verification/ubuntu-20261231-browser-toolchain.log).


### Experimental serial post-unroll cleanup

```sh
./axiom run examples/mean.ax -O2 --via-ir --ir-cprop --ir-dse --ir-slp --ir-unroll=late-clean
# Expected: 4, 5.5, true (one per line; see examples/mean.out).
./axiom ir examples/mean.ax -O2 --via-ir --ir-unroll=late-clean
./axiom asm examples/mean.ax -O2 --via-ir --ir-unroll=late-clean
ctest --test-dir build/release -R '^ir_late_cleanup$' --output-on-failure
```

The option is deliberately rejected for O0/O1, graph/check-only inspection,
and any explicit parallel worker request. It is a serial native LLVM
scheduling experiment and does not enable the parallel runtime. The
ordinary launcher still builds without test dependencies. See the
[measurement protocol](../bench/README.md#opt-in-post-unroll-cleanup) for
prior-schedule parity and independent checked controls.

Run `python3 scripts/verify_late_cleanup_targets.py build/release/axc`
to compare actual emitted AVX2 assembly, packed width and identical
LLVM with/without remarks, then check full output at short tails and
the heap boundary. [Raw AVX2 log](../metrics/verification/late-cleanup-avx2.log).
This ran on an AVX-512-capable host with an explicit AVX2 target, not
inside a restricted CPU guest.
