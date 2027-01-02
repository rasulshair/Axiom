# Confirmed compiler and tooling bugs

### BUG-001 — Vectorization changed a cancellation-sensitive sum
- Found by: test
- Phase: irgen
- Severity: miscompile
- Minimal repro: tests/lit/regress/bug001.ax
- Root cause: Forcing LLVM loop vectorization permitted reassociation of a floating-point recurrence. The new lowering only requests it for straight-line stores indexed by the induction variable. Other loops use the ordinary legality checks.
- Fix: 78e73164f6662448295967e4b796a703225f78d9
- Regression test: tests/lit/regress/bug001.ax

### BUG-002 — Native code can require instructions hidden by a virtual machine
- Found by: test
- Phase: backend
- Severity: crash
- Minimal repro: tests/lit/regress/bug002.ax
- Root cause: The backend selected a CPU model for `-march=native` without passing the guest's feature mask to LLVM. An emulated EPYC Genoa guest with AVX-512 disabled still identified as Zen 4. The vectorized diagonal stores used unsupported instructions and the executable stopped with `SIGILL`.
- Fix: `fix(backend): honor masked CPU features in native builds` in [PR #2](https://github.com/rasulshair/Axiom/pull/2/commits)
- Regression test: tests/lit/regress/bug002.ax

The [initial CI failure](https://github.com/rasulshair/Axiom/actions/runs/49444535571/job/152202144184) occurred while running the native matrix example. The runner's exact feature mask was unavailable. The [restricted CPU test](../tests/masked_cpu.sh) reproduces the failure independently with QEMU. Both the compiler and its output run under the same guest CPU configuration. The expected result is `7`.

### BUG-003 — A leading zero caused rejection of the minimum i64
- Found by: test
- Phase: sema
- Severity: rejects-valid
- Minimal repro: `fn main() -> i64 { return -09223372036854775808; }`
- Root cause: The checker recognized only one spelling of the magnitude of the minimum i64. With padding it tried to parse the operand as a positive signed integer before applying negation.
- Fix: `fix(sema): accept zero-padded minimum i64 literals` in [PR #3](https://github.com/rasulshair/Axiom/pull/3/commits)
- Regression test: tests/lit/regress/bug003.ax

The grammar admits leading zeros in decimal integers. The checker ignores them only for the minimum-value comparison and stores the same canonical value as the unpadded literal. It still rejects [one below the minimum](../tests/errors/type55.ax), [positive overflow](../tests/errors/type56.ax) and [an oversized magnitude with a matching suffix](../tests/errors/type57.ax).

### BUG-004 — Empty output path replaced the default executable
- Found by: test
- Phase: driver
- Severity: data-loss
- Minimal repro: In a scratch directory with an existing `a.out`, run `axc input.ax -o ""` on a valid program with the old driver.
- Root cause: An explicitly empty argument and an omitted option shared the same default value. The linker replaced `a.out`. Object mode could also replace `a.o`.
- Fix: Reject a missing or empty path when parsing `-o`. Check file identity only for commands that generate output. See `fix(driver): reject empty output paths before selecting defaults`.
- Regression test: tests/driver.py

The regression uses temporary files. It checks both existing outputs, all four emission modes and a symbolic link to the source. It also checks that a source named `a.out` can be inspected without writing to it.

### BUG-005 — Experimental graph rejected discarded array references
- Found by: test
- Phase: irgen
- Severity: rejects-valid
- Minimal repro: `fn main()->i64 { let a:[f64;2]; a; return 0; }` with `--via-ir`
- Root cause: The experimental statement builder accepted discarded scalar and void expressions only, even though the language admits a discarded array reference. The direct path already accepted it.
- Fix: Treat the existing typed array-reference expression as an effect-free discard without loading an element or extending its lifetime. See `fix(ir): accept discarded array references and match source diagnostics`.
- Regression test: tests/lit/ir/array.ax

The graph remains experimental; this defect did not affect the accepted direct compiler. The test checks borrowed and locally owned references, verifies the first access occurs only at the actual element read, and compares native output. The invalid-source suite separately checks matching diagnostics and preserves an existing output file.

### BUG-006 — Failed native linking deleted an existing executable
- Found by: test
- Phase: backend
- Severity: data-loss
- Minimal repro: Copy the compiler into a scratch directory, place a corrupt `libaxiom_rt.a` beside it, then compile a valid program with `-o` naming an existing file.
- Root cause: The native linker wrote directly to the requested path and could remove the old file before rejecting an invalid runtime archive.
- Fix: Link into a uniquely named temporary sibling, remove it on failure, and rename it onto the destination only after a successful link. Reject directories and other special paths; replace output symlinks as paths rather than following their targets.
- Regression test: tests/native_link.py

[Red/green evidence](../metrics/verification/native-link-regression.json) records the failing baseline and passing candidate test against real isolated linker invocations. The regression also checks missing runtimes, missing linker driver, temporary-file cleanup, and successful replacement. The rename is atomic on a supported local filesystem, not a crash-durability guarantee.

### BUG-007 — Failed named artifact emission damaged existing output

- Found by: test
- Phase: backend
- Severity: data-loss
- Minimal repro: Emit LLVM IR, assembly or an object to an existing regular
  file while imposing a file-size limit of 64 bytes and ignoring SIGXFSZ.
  The old compiler fails and leaves a truncated file. An output symlink
  also follows its target, and an output FIFO blocks with no reader.
- Root cause: Non-executable emission opened the requested path directly,
  unlike the native linker, and only checked the stream after writing.
- Fix: Validate a named destination, emit into an exclusively opened temporary
  sibling, check stream write and close success, and rename only on success.
  The direct stdout route remains available. Named FIFOs, directories and
  other special destinations fail promptly. Output symlinks are replaced
  as paths without following their targets. Input/output identity protection
  remains in the driver. Replacement cannot broaden existing regular-file
  permission bits (the umask may restrict them further). Ownership, ACLs and
  other metadata are not preserved. This is local-filesystem atomic replacement, not
  a crash-durability guarantee.
- Regression test: tests/artifact_output.py — [artifact output](../tests/artifact_output.py).
  [Raw red/green observations](../metrics/verification/named-artifact-regression.json)
  record real size-limit failures, symlink replacement and FIFO behavior for
  all three artifact types, including private permission bits. Each baseline FIFO trial was bounded by a
  two-second timeout; no timeout is claimed as a successful compiler run.

### BUG-008 — Raw compiler blocked on nonregular source input

- Found by: test
- Phase: driver
- Severity: blocked-process
- Minimal repro: `mkfifo input.ax` in an isolated scratch directory, then
  invoke `axc input.ax --check` when no process writes the FIFO (bound the
  reproduction with a timeout). A directory instead produced a low-level
  file-buffer exception.
- Root cause: The raw driver opened arbitrary paths with an input stream,
  unlike the launcher which checks that the source is a file.
- Fix: Require a regular source path, open nonblocking and close-on-exec,
  verify the opened descriptor is regular, then read until EOF with
  interrupted-read handling. Regular source symlinks remain supported.
  This is local usability hardening, not a general sandbox for untrusted
  or adversarial filesystems.
- Regression test: tests/input_path.py
  [Measured baseline/candidate observations](../metrics/verification/input-path-regression.json)
  cover check, dump and artifact emission, including bounded FIFO attempts
  and valid source/output byte comparisons.

### BUG-009 — Stdout incorrectly consulted a literal dash pathname

- Found by: test
- Phase: driver
- Severity: rejects-valid
- Minimal repro: In a scratch directory, create a valid Axiom source and
  a hard link named `-` to it. Compile the source with `--emit-llvm`
  (default stdout) or `--emit-llvm -o -`. The old compiler rejected the
  source as its own output although stdout was not a named artifact.
- Root cause: The driver's input/output pathname equivalence check also
  ran for non-executable stdout destinations.
- Fix: Skip pathname equivalence only for the actual IR, assembly and
  object stdout routes. Native executable output still names a file and
  all named input aliases are rejected. Text stream write failures still
  produce the write diagnostic; seekable object stdout remains supported.
- Regression test: tests/stdout_identity.py
  [Measured baseline/candidate observations](../metrics/verification/stdout-identity-regression.json)
  compare exact stdout bytes, named alias refusal and real Linux ENOSPC
  stream errors without modifying the source.

### BUG-010 — Object stdout failed or silently corrupted ELF output

- Found by: test
- Phase: backend
- Severity: wrong-output
- Minimal repro: `axc examples/dot.ax -O3 -c -o - | cat > dot.o`.
  The old compiler reported a write error after producing incomplete
  bytes. Append-mode or already-positioned stdout could instead return
  success with incorrect object bytes.
- Root cause: LLVM object emission patches earlier byte offsets. A pipe
  cannot seek; append can append patches and stdout may have an offset.
- Fix: Emit the entire object into a seekable memory buffer for object
  stdout only, then write it to the stream. Named object emission remains
  direct and retains its atomic sibling-file publication. Stream write
  failures still report errors. Buffer memory is proportional to object size.
- Regression test: tests/object_stream.py
  [Measured observations](../metrics/verification/object-stream-regression.json)
  include complete byte comparisons and actual linking and execution of
  piped numerical objects.

### BUG-011 — Inspection stdout write failures returned success

- Found by: test
- Phase: driver
- Severity: wrong-output
- Minimal repro: `axc examples/dot.ax --dump-ir >/dev/full` (Linux).
  The old driver returned success even though no inspection output was
  written.
- Root cause: The dump and version paths did not check the C++ stdout
  state after the last write; buffered failure could be noticed only
  during shutdown, after the exit code was selected.
- Fix: Flush and check stdout before returning success for inspection
  dumps or version. Keep source errors and silent check behavior.
- Regression test: tests/dump_output.py
  [Measured observations](../metrics/verification/dump-output-regression.json)
  verify all seven dump modes, version, a large token stream, ordinary
  output byte identity and diagnostic precedence.

### BUG-012 — Rebuilding a private native executable broadened its permissions

- Found by: test
- Phase: backend
- Severity: access-control
- Minimal repro: `umask 022; touch private; chmod 700 private; axc examples/dot.ax -o private; stat -c %a private`.
  The previous compiler produces mode 755, despite the existing destination
  allowing only owner access.
- Root cause: The unique native linker sibling inherited the linker's usual
  executable mode; publication replaced the old file without its group/other
  access ceiling.
- Fix: Before renaming a successfully linked sibling over a regular file,
  remove group/other permissions absent from the old file. Preserve
  linker-selected owner permissions and any stronger umask restriction.
  New paths and replacement symlinks follow the ordinary linker mode;
  a permission-operation error leaves the old file intact. No hostile
  concurrent-change or ACL preservation guarantee is made.
- Regression test: tests/native_mode.py
  [Red/green output](../metrics/verification/native-mode-regression.log)
  checks real permissions, execution and symlink replacement.

### BUG-013 — Percent signs in output or temporary directory names

- Found by: test
- Phase: backend
- Severity: wrong-output
- Minimal repro: `mkdir -p 'results 100%'; axc examples/dot.ax -o 'results 100%/dot'`.
  The old compiler fails to create its sibling temporary file. Native
  compilation also fails with a valid TMPDIR containing a literal percent.
- Root cause: LLVM expands all percent placeholders in its unique-file
  model, including literal parent directory characters.
- Fix: Generate a random basename independently and join it to the literal
  directory. Exclusively create the file with the original mode, retry
  collisions without overwriting existing files, and retain cleanup and
  atomic named publication. Write the transient native object directly
  through its already-open private descriptor. No new hostile-directory
  concurrency guarantee is made.
- Regression test: tests/literal_temp_paths.py
  [Raw observations](../metrics/verification/literal-path-regression.json)
  retain 18 failures and 14 controls on the previous compiler and verify
  all 32 cases on the candidate.

### BUG-014 — Compiler stack exhaustion while lowering long grouped arithmetic

- Found by: test
- Phase: IR generation
- Severity: compiler crash
- Root cause: A legal sequence of grouped expressions can create a long
  left-associated binary AST. Direct and graph lowering recursively
  walked each left operand even though the parser bounds expression
  nesting and individual operator chains.
- Fix: walk the binary left spine explicitly, then emit each operation
  in the original order. Retain source locations, short-circuit CFG,
  and ordinary recursive lowering of right operands. This does not
  establish a general resource bound for every AST traversal.
- Regression test: tests/long_expressions.py
  Checks native output across direct and graph paths at O0 and O3,
  including ordered floating-point operations, subtraction and
  observable calls with short-circuit conditions.
  [Recorded observations](../metrics/verification/long-expressions.json)
  preserve exit statuses, expected/actual results and sanitizer summaries.

### BUG-015 — Malformed local inspection requests disconnected

- Found by: test
- Phase: playground
- Severity: robustness
- Minimal repro: send a Latin-1 superscript digit as Content-Length, or
  a JSON body with a 5,000-digit optimization-level integer, to the
  authenticated loopback inspection endpoint.
- Root cause: Unicode digit recognition accepted values rejected by
  integer conversion; Python's JSON decoder could also raise an uncaught
  ValueError on an excessive integer token.
- Fix: Require ASCII digit framing and bound the integer token before
  conversion. Return the existing JSON error response and preserve the
  local session, request-size limit, allowed options and valid graph path.
- Regression test: tests/playground_http_bounds.py
  [Raw red/green observations](../metrics/verification/playground-http-regression.json).
  The two prior disconnects and eleven passing controls are retained.

### BUG-016 — Multibyte diagnostic selection obscured the byte range

- Found by: test
- Phase: playground
- Severity: usability
- Minimal repro: Inspect `fn main()->i64 { let x = é; return 0; }`
  in the local viewer. Both invalid byte diagnostics navigate to the same
  selected character, but the editor previously showed only its first
  byte's column, even after clicking a continuation-byte diagnostic.
- Root cause: The source position indicator used only the selection
  start. UTF-16 editor selections cannot isolate UTF-8 continuation bytes.
- Fix: Show the selected single-line byte range when it spans more than
  one byte. Preserve the lexer coordinates, single-byte caret and EOF
  insertion point. No change to language semantics or compiler output.
- Regression test: tests/playground_coordinates_browser.py
  [Baseline](../metrics/verification/coordinate-browser-red.json) and
  [fixed observations](../metrics/verification/coordinate-browser-green.json)
  retain exact diagnostic clicks and repaired LLVM. The existing adapter
  tests also compare CLI and viewer coordinates across both compiler routes.

### BUG-017 — Diagnostic navigation left selected source off-screen

- Found by: test
- Phase: playground
- Severity: usability
- Minimal repro: Inspect a file with a type mistake after one hundred
  comment lines, scroll the editor to the start, and select the diagnostic.
  The highlighted character was still outside the textarea viewport.
  The same occurred horizontally for a long expression.
- Root cause: Setting DOM selection offsets does not require a browser
  to scroll the textarea content into view.
- Fix: Check the target's vertical line bounds and horizontal DOM text
  range using the editor font; reveal the target when outside either
  viewport axis. Handle empty EOF lines without retaining stale horizontal
  scroll. Keep exact UTF-8 locations and complete selected characters.
- Regression test: tests/playground_scroll_browser.py
  [Baseline](../metrics/verification/scroll-browser-red.json) and
  [fixed observations](../metrics/verification/scroll-browser-green.json)
  retain viewport geometry, exact diagnostic labels and selection results.

### BUG-018 — Large inspection output expanded the desktop editor

- Found by: test
- Phase: playground
- Severity: usability
- Minimal repro: Inspect the SAXPY numerical kernel from
  `bench/boundary_bench.py` with one hundred leading comment lines at O3 LLVM
  or O0 native assembly on a desktop viewport. The editor and whole page
  grow to fit the result's intrinsic height instead of keeping it in the
  result pane. The narrow stacked layout already behaved correctly.
- Root cause: The implicit grid row and flexible main box were sized from
  the output content's intrinsic size despite the intended viewport height.
- Fix: Give the desktop grid an explicit shrinkable row and retain the
  specified main height. Restore auto-height rows for the narrow stacked
  layout. Keep output unabridged and the panel's existing scroll container.
- Regression test: tests/playground_layout_browser.py
  [Baseline](../metrics/verification/layout-browser-red.json) and
  [fixed observations](../metrics/verification/layout-browser-green.json)
  compare measured editor/document heights, full output digests, scroll
  endpoints, and source-located remarks.

### BUG-019 — Explicit bare relative compiler path was searched on PATH

- Found by: test
- Phase: driver
- Severity: rejects-valid
- Minimal repro: From the directory containing a built or installed `axc`,
  run `AXIOM_AXC=axc /path/to/Axiom/axiom check /path/to/Axiom/examples/variance.ax`.
  The explicit local file passed the executable check but the shell tried
  a command lookup; with no compiler on PATH it returned 127.
- Root cause: A bare filename is checked relative to the current directory
  by Bash's file tests, but a subsequent command invocation without a
  slash is searched on PATH.
- Fix: Resolve a validated nonabsolute `AXIOM_AXC` path relative to the
  caller before invocation. Absolute and slash-relative paths keep their
  existing behavior. No language, compiler code or default build changes.
- Regression test: [launcher_path.py](../tests/launcher_path.py), included
  in driver checks; [relocated install](../tests/install.py) and
  [clean quickstart](../tests/quickstart.sh). [Red](../metrics/verification/launcher-path-red.json)
  and [green](../metrics/verification/launcher-path-green.json) records
  compare check, direct O3 and graph O3 with both Axiom scalar passes.

### BUG-020 — Linked regression reference was omitted from the defect inventory

- Found by: test
- Phase: reporting
- Severity: wrong-output
- Minimal repro: Generate the reports with BUG-019's leading Markdown
  regression-test link. The verified launcher regression exists, but the
  previous collector counted only 18 references among 19 documented fixes.
- Root cause: The collector extracted a whitespace-delimited token without
  interpreting the Markdown link, and counted matching lines rather than
  counting fixed incident IDs.
- Fix: Evaluate each uniquely numbered incident, check exactly one category
  field per incident, and recognize root-relative test paths or Markdown
  links relative to the defect register. Count each documented fix with
  at least one existing referenced file in tests only once. Missing files
  and incidents without a documented fix do not count.
- Regression test: tests/defect_evidence_checks.py

The [integrated baseline](../metrics/verification/defect-count-red.log)
and [candidate record](../metrics/verification/defect-count-green.log)
show the same 19-entry register corrected from 18 to 19 references before
this new incident was added. The number counts defects with documented
fixes and existing regression files, not distinct tests or independently
passing executions. The inventory CI group and release-evidence replay
exercise the parser.

### BUG-021 — Golden test paths with spaces split into shell arguments

- Found by: test
- Phase: testing
- Severity: broken-test
- Minimal repro: Configure and build in a checkout whose full path contains
  a space, then run `ctest --test-dir build/release -R '^golden$'`.
  On Ubuntu 24.04.5 with lit 18.1.3dev, 41 of 42 fixtures failed after
  ordinary unquoted `%s`, `%S` and `%t` expansion split the paths.
- Root cause: The compiler and FileCheck substitutions were shell-quoted,
  but lit's default source and temporary path substitutions were not.
- Fix: Supply quoted path words through a module-importable lit ShTest
  format before the built-in substitutions. Also protect literal percent
  and regex replacement escapes; keep shell suffix concatenation and the
  existing test fixtures unchanged.
- Regression test: tests/lit_paths.py

The [red](../metrics/verification/lit-20261228-path-red.log) and
[green](../metrics/verification/lit-20261228-path-green.log) records reuse
three fixtures in a temporary checkout and output path containing a space,
an apostrophe and a literal `%s`. The corrected complete golden suite also
passed in the original space-containing checkout. These are existing
numerical/diagnostic cases under a different filesystem layout, not three
new distinct language tests. No compiler or runtime source changed.

### BUG-022 — Late-clean rejection test truncated a recently executed file

- Found by: test
- Phase: testing
- Severity: broken-test
- Minimal repro: The [Clang debug](https://github.com/rasulshair/Axiom/actions/runs/53135098463/job/164540075328)
  and [GCC debug](https://github.com/rasulshair/Axiom/actions/runs/53135098463/job/164540075624)
  push checks failed in `tests/ir_late_cleanup.py` at marker creation with
  Linux `ETXTBSY` (errno 26). A deterministic control opens an executable
  with a live stdin pipe, then attempts to truncate its inode.
- Root cause: The test wrote a sentinel to the same path used for the
  previous native execution. The kernel may still refuse write access to
  an executable inode; this is a harness failure, not a changed numerical result.
- Fix: Reserve a separate, exclusively created, never-executed destination
  for the invalid-policy preservation checks. Keep every flag rejection,
  expected diagnostic, exact sentinel assertion and native oracle comparison.
  Do not retry or swallow errors.
- Regression test: tests/ir_late_cleanup.py

The [recorded CI failure excerpts](../metrics/verification/late-cleanup-debug-ci-red.log)
and [deterministic local red control](../metrics/verification/late-cleanup-marker-red.log)
used a temporary copy of `/bin/cat` whose stdin pipe remained open after
a ready-line round trip. Opening its executable path in write mode
raised errno 26. Reproduce the kernel behavior in an isolated temporary
directory on Linux without truncating any system executable:

```python
import errno, shutil, subprocess, tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    native = Path(folder) / "native"
    shutil.copy2("/bin/cat", native)
    with subprocess.Popen([native], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as process:
        try:
            process.stdin.write(b"ready\n")
            process.stdin.flush()
            assert process.stdout.readline() == b"ready\n"
            try:
                native.write_bytes(b"keep")
            except OSError as error:
                assert error.errno == errno.ETXTBSY
                print("ETXTBSY reproduced")
            else:
                raise AssertionError("expected Linux executable write denial")
        finally:
            process.stdin.close()
```

See [native test output paths](DEVELOPMENT.md#native-test-output-paths)
for the earlier analogous failure in a different test.
