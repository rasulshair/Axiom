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
The viewer continues to inspect only: save trusted source to a local
file and run it separately if desired.

To see a useful pass example, replace the source with
`fn main()->i64{let mut x=1;x=2;return x;}`.
Inspect before passes and then with both passes. Compare the retained
stores and resulting return value. Change the final expression to
`true` and inspect: the error reports the expected i64 and selects the
source location. Correct the expression and inspect again. Edits are
not written back to example files; copy your source before closing the
viewer or resetting an example. Trusted source can be saved to a local
`.ax` file and run separately with `./axiom run file.ax`.

## Trust boundary

The Python standard-library server listens only on IPv4 loopback. It
serves a fixed set of static assets and example sources. The inspection
endpoint requires the exact loopback Host and Origin and an unguessable
per-session token. It accepts UTF-8 text, an allowlisted inspection mode,
pass selection, LLVM level and allowlisted unroll policy only; no file paths, shell commands or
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
remain available. LLVM/assembly output is text without source stepping.
The source is not persisted by the viewer, and it makes no external requests.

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
No independent user adoption has been established.
