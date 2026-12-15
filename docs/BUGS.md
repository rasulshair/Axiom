# Confirmed compiler bugs

### BUG-001 — Vectorization changed a cancellation-sensitive sum
- Found by: test
- Phase: irgen
- Severity: miscompile
- Minimal repro: tests/lit/regress/bug001.ax
- Root cause: Forcing LLVM loop vectorization permitted reassociation of a floating-point recurrence. The new lowering only requests it for straight-line stores indexed by the induction variable. Other loops use the ordinary legality checks.
- Fix: 78e73164f6662448295967e4b796a703225f78d9
- Regression test: tests/lit/regress/bug001.ax
