# Locked-window log

The locked window (2025-01-01 to 2026-11-30) may be opened only once, by `canary open-locked` ([ADR 0019](../adr/0019-locked-window-opening.md)).
The command adds one "Opened" line before it computes anything and refuses to run if such a line exists.

## Openings

- Opened 2026-12-10 19:33 at commit `a516d6976b0c6926e3cfc4b5776db47b72113239`, window 2025-01-01 to 2026-11-30.
  - Finished 2026-12-10 19:43: M4 passes the gate; keep-ML rule not met. Report: [locked_verdict.md](locked_verdict.md).
