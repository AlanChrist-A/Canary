# Locked-window log

The locked window (2025-01-01 to 2026-11-30) may be opened only once, by `canary open-locked` ([ADR 0019](../adr/0019-locked-window-opening.md)).
The command adds one "Opened" line before it computes anything and refuses to run if such a line exists.

## Openings

