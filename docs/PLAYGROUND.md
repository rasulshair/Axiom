# Local compiler playground

This viewer uses the existing compiler installed on your machine. No
account, cloud service, telemetry, additional packages or native
execution are required. It is intended for trusted local source.

## Start and inspect

From a checkout on the supported x86-64 Linux toolchain, follow the
[quick start](../README.md#quick-start), then:

```sh
./axiom check examples/mean.ax
python3 -m playground.server
```

Open `http://127.0.0.1:8765` in your local browser. Stop it with Ctrl-C
in the terminal. A busy port can be changed with `--port 8766`;
`--port 0` requests an available port and prints the actual address.
If you already have a built compiler, select it explicitly:

```sh
python3 -m playground.server --compiler build/release/axc
```

Choose **Independent loops**, leave **Before passes** selected, and click
**Inspect**. The `scaled_sum` function has a header branch (true and false
edges) and a back edge from the body. Each block and typed instruction is
clickable; the array store maps to the assignment in the source editor.
The exact edge list remains visible below the drawing. Select the `total`
function to inspect its ordered reduction.

Switch to **LLVM IR** or **Native assembly**, choose the graph or direct
baseline route and an LLVM level, and inspect again. The **Axiom passes**
selector shows the graph before passes, after constant propagation,
after dead-store elimination, or after both; these are independent fresh
compilations, not a simulated animated trace. Liveness and parallel
candidates are read-only reports on the unoptimized graph. The viewer
does not select a parallel worker count.

For an inspectable short-loop scheduling experiment, generate the source
from the same independently checked workload:

```sh
python3 bench/boundary_bench.py source 32 2048
```

Copy the printed program into the source editor. Choose **LLVM IR** or
**Native assembly**, **Typed graph**, and **O3**. Switch **LLVM unrolling
(experimental)** between Default, Disable ordinary, and Late unrolling,
then inspect again. These options run independent compilations using
the real LLVM pipeline, not a simulated visualization. The selector is
disabled and resets to default in direct, unoptimized or non-native
views. Packed arithmetic does not guarantee faster execution; see the
[paired trial evidence](../metrics/RESULTS.md#explicit-llvm-unroll-scheduling-experiment).
The viewer continues to inspect only: use **Download .ax** and run trusted
source from the terminal separately if desired.

For the same generated source, switch **LLVM SLP (experimental)** from
Default to Enable SLP, then inspect again. SLP groups independent scalar
operations within a basic block. It is an explicit LLVM tuning option,
not a handwritten Axiom pass or a promise of speed. The control is available
only for typed-graph LLVM IR or assembly at O2/O3; an incompatible selection
disables it and restores Default. It can be combined with the unroll option.
See [measured cases](../metrics/RESULTS.md#explicit-llvm-slp-comparison).

Choose **Matrix-vector product** for an editable 3×4 example. Change
`x[1] = 0.0;` to `x[1] = 3.0;` and inspect the modified source. To run
the original from a terminal:

```sh
./axiom run examples/matvec.ax -O3 --via-ir --ir-slp
```

Expected output is 6, 14, 22 on separate lines; the edited version saved
to a separate file produces 12, 32, 52. Click **Download .ax** to save the
current editor text as `playground.ax` through your browser. From the
checkout, run the downloaded file (use your actual download path):

```sh
./axiom run "$HOME/Downloads/playground.ax" -O3
./axiom run "$HOME/Downloads/playground.ax" -O3 --via-ir --ir-slp
```

Both print the edited results. The viewer itself does not execute native
programs or write the file on the server.

Choose **Population variance** for a stable two-pass calculation on four
large-offset measurements. Inspect the `summarize` function in the typed
graph, including the back edge and f64 loads/stores. Switch to LLVM IR,
Typed graph, O3 and both Axiom passes. Change
`values[3] = 1000000000007.0;` to `values[3] = 1000000000011.0;`,
inspect again and download the edited source. Compare the original and
downloaded program from your terminal:

```sh
./axiom run examples/variance.ax -O3
./axiom run "$HOME/Downloads/playground.ax" -O3 --via-ir --ir-cprop --ir-dse
```

The original prints mean 1000000000004 and population variance 5 on
separate lines; the edit prints mean 1000000000005 and variance 14.
These are independently checked exact results, not a performance claim.
Use your actual download path. No program is executed by the viewer.

To see a useful pass example, replace the source with
`fn main()->i64{let mut x=1;x=2;return x;}`.
Inspect before passes and then with both passes. Compare the retained
stores and resulting return value. Change the final expression to
`true` and inspect: the error reports the expected i64 and selects the
source location. Correct the expression and inspect again. Edits are
not written back to example files; download your source before closing the
viewer or resetting an example. A download includes the current editor text,
not the last inspected revision, with no automatic saving.

## Trust boundary

The Python standard-library server listens only on IPv4 loopback. It
serves a fixed set of static assets and example sources. The inspection
endpoint requires the exact loopback Host and Origin and an unguessable
per-session token. It accepts UTF-8 text, an allowlisted inspection mode,
pass selection, LLVM level, allowlisted unroll policy, boolean SLP selection and boolean remarks selection only; no file paths, shell commands or
execution endpoint. The server writes source to a temporary local file,
runs the selected compiler without a shell or native-link request, and
removes the file. Input is limited to 64 KiB, compiler output to 2 MiB
and compiler wall time to 15 seconds. Inspection is serial. Source and
diagnostics are displayed as text, never interpreted as HTML.

This is not a sandbox for malicious code or an Internet-accessible
service. The compiler is a trusted executable running with the local
user's permissions; there is no comprehensive memory or CPU isolation.
Do not forward the port, expose it externally, or enter untrusted input.
The text dump is parsed conservatively; if its format cannot be understood,
the viewer reports an error instead of inventing edges. Diagrams above
64 basic blocks are omitted, while exact edge and instruction lists
remain available. LLVM/assembly output is text, without instruction stepping. Source-located optimization remarks are navigable when LLVM supplies an anchor.
The viewer does not persist source automatically or make external requests.
The explicit download is a client-only UTF-8 file generated by the browser;
it makes no inspection request and writes nothing on the server.

## Evidence

The [adapter and HTTP tests](../tests/playground.py) use the real compiler.
The [recorded browser workflow](../metrics/verification/playground-browser.log)
checks actual rendered edges, source navigation, before/after passes,
both LLVM paths, assembly, error recovery and a narrow viewport. A
separate [CLI smoke run](../metrics/verification/playground-local.log)
started the server from a test-disabled checkout and stopped it cleanly.
For reproduction, see [development verification](DEVELOPMENT.md#local-inspection-playground-verification).
The [new real-browser workflow](../metrics/verification/playground-unroll-browser.log)
rechecks the established controls and verifies exact emitted IR/assembly,
stale-output invalidation, disabled/reset behavior, narrow layout
and no external requests or page errors. The original record is pinned
to its [measured source revision](../metrics/verification/playground-browser-provenance.json).
The [SLP browser workflow](../metrics/verification/playground-slp-browser.log)
re-runs both established browser checks and adds the matrix-vector edit/reset
and explicit SLP policy comparisons. Older requests that omit SLP still use
the default. Both historical browser source revisions are recorded separately
in their provenance files. No independent user adoption has been established.

### Inspect optimization remarks

The same source-located compiler diagnostics are available without starting
the viewer. From the quick-start checkout:

```sh
./axiom ir bench/kernels/saxpy.ax --via-ir -O3 --remarks > saxpy.ll 2> remarks.txt
```

The emitted IR is unchanged by enabling remarks. Use `asm` in place of
`ir` to inspect native assembly; diagnostics remain on stderr.

Generate the repeated SAXPY example:

```sh
python3 bench/boundary_bench.py source 32 2048
```

Paste it into the source editor. Choose **LLVM IR**, **Typed graph**,
**O3**, **Both passes** and **Show remarks** under **Optimization remarks**.
Inspect. The source-located remarks appear separately from compiler errors;
select the ordered-floating-point remark to navigate to multiplication and
addition in the original kernel, or select the initialization-loop remark
to navigate to the initializer. Switch the SLP option to Enable SLP to
see a real diagnostic that may have lost its source location; that entry
is not clickable. The output remains the original compiler's emitted
text. The option resets at O0 or in non-native inspection modes, and
editing source or options clears stale results. Empty diagnostics do not
prove that an optimization did not run.

Only an allowlisted boolean can enable this inspection option; the server
runs the same bounded compiler call with `--remarks`, never a native
executable. The [real browser replay](../metrics/verification/playground-remarks-browser.log)
checks source navigation, exact artifacts in both routes, unavailable
locations, resets, and mobile layout. The local viewer remains untrusted
as a security sandbox and should not be exposed publicly.

### Malformed request recovery

The inspection endpoint rejects malformed lengths, oversized request
bodies and excessively long numeric JSON tokens with bounded JSON
errors. These responses preserve the same loopback host, origin,
session token and allowed inspection modes. A subsequent valid graph
request remains available. No native execution endpoint is added.

Run `python3 tests/playground_http_bounds.py build/release/axc` to
reproduce the request sequence. See the
[response observations](../metrics/verification/playground-http-regression.json).

### Source coordinates

Select a diagnostic to highlight its source. Columns are one-based UTF-8
byte positions, not Unicode character counts. When an invalid multibyte
character produces several byte diagnostics, clicking any of them selects
the whole character; the editor shows its selected byte range. A missing
closing delimiter at end-of-file selects the empty insertion point.
[Reproduce the browser and CLI coordinate checks](DEVELOPMENT.md#source-coordinate-browser-recovery).

Navigation also scrolls the editor to reveal a selected target that is
outside its visible rows or columns. Long files and unwrapped expressions
do not require manually searching for the highlighted character.
[Reproduce the desktop and mobile checks](DEVELOPMENT.md#revealing-off-screen-source-locations).

Long LLVM or assembly output stays independently scrollable on desktop;
source, mode and inspection controls remain accessible. The narrow view
keeps stacked editor and results, with a bounded result pane. Selecting an
optimization remark still navigates to its source.
[Reproduce long-output inspection](DEVELOPMENT.md#containing-long-inspection-output).


### Parallel proof inspection after scalar passes

Start the same local viewer with the newly built compiler:

```sh
python3 -m playground.server --compiler build/quickstart/axc
```

Copy the editable [bound example](../examples/inspection/parallel_bound.ax)
into the editor. Select **Parallel candidates**, choose **Before passes**
and inspect: the mutable loop limit is not yet proven. Select **Both passes**
(or **Const propagation**) and inspect again: the heading names the
graph passes and reports a 17-element candidate. Edit the limit to 18,
or replace the store's right-hand side with `a[i]`; inspection retains
the checked-bound or same-array refusal. LLVM-only controls are disabled
in this view. The inspection is read-only, does not start threads or emit
a native binary, and is not a guarantee of actual native scheduling.
Use the [terminal example](IR.md#inspecting-why-a-bound-becomes-provable)
for opt-in native execution and its expected result.
