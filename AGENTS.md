# Axiom engineering instructions

Read [the specification](docs/SPEC.md), [roadmap](docs/ROADMAP.md), [handoff](docs/STATUS.md), [design](docs/DESIGN.md), [optimization ownership](docs/OPTIMIZATIONS.md) and [defect register](docs/BUGS.md). Confirm the repository is rasulshair/Axiom. Inspect both branch tips, recent history, PRs and checks. Pull the latest changes with fast-forward updates or retrieve a verified snapshot of the corresponding Git trees. Reconcile any unpublished work with the remote state.

## Work cycle

1. Pick the highest-priority unfinished acceptance item. Prioritize miscompiles, failing tests and regressions. Preserve the approved language contract. Ask the owner before changing language semantics or making an architectural decision that requires approval.
2. Begin with a test that describes correct behavior. Reduce a bug to its smallest reproducer. Document the cause and link the regression. Make a coherent implementation change and check the results against the C++ reference.
3. Run the full suite, sanitizers and other verification for the changed area. Capture the raw measurements. A missing or interrupted test has no passing result. Record any environment limits.
4. Commit verified work in small Conventional Commits under the authorized account's verified identity using repository-local configuration. Preserve mandatory platform attribution. No empty commits, fabricated measurements or history rewrites.
5. Push each verified change promptly to development by fast-forward only. Check the expected parent, then read back the new remote commit and its tree. Never force-push or bypass review. Open or update the PR. Squash into main only when all required checks and the full workflow pass for that exact head and GitHub permits the merge. After a squash, preserve development history and incorporate main through ordinary forward updates.
6. Update docs/STATUS.md and the changelog with decisions, evidence, limitations and the next concrete task. Leave a private handoff with the Pacific date, actual commit IDs, test results, CI, blockers and unpublished work. Skip empty commits when nothing changed.
7. After an interruption, reconstruct progress from the remote branches, CI and any surviving handoff. Recheck incomplete changes before publishing. If a limit is near, save finished evidence and an accurate handoff while possible.

## Release review

Verify each acceptance row in docs/SPEC.md, including the scaffold. Review the measurements and public claims for accuracy. Results from one host only apply to that run. Release wording and résumé bullets require checked-in evidence and successful remote CI. Do not change visibility as part of a routine build.

Record v1.0 acceptance against a specific merged revision. Continue with the next unfinished item in the roadmap. Preserve the baseline for comparisons. At each weekly review, link the relevant code, decision, test and remaining work in the handoff. Dates and numerical goals never establish completion.
