# Confirmed compiler bugs

### BUG-001 — Vectorization changed a cancellation-sensitive sum
- Found by: test
- Phase: irgen
- Severity: miscompile
- Minimal repro: tests/lit/regress/bug001.ax
- Root cause: Forcing LLVM loop vectorization permitted reassociation of a floating-point recurrence. The new lowering only requests it for straight-line stores indexed by the induction variable. Other loops use the ordinary legality checks.
- Fix: See the commit introducing this entry and its regression test.
- Regression test: tests/lit/regress/bug001.ax
