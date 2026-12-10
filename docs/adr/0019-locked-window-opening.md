# ADR 0019: Opening the locked window (Phase 9)

**Status:** accepted, 2026-12-10, before the window was opened.

## Choices

| Item | Choice | Why |
|---|---|---|
| Who may open it | Only `canary open-locked`. It sets `config.OPEN` for its own run and resets it afterwards; every lock guard checks that switch | One switch, so no other command can read a locked day by mistake |
| Only once | The command writes one "Opened" line to `docs/results/locked_log.md` **before** it computes anything, and refuses to start if that line exists | A crash halfway still counts as an opening; there is no second try |
| Frozen methods | The command refuses to run if any tracked file has uncommitted changes, and logs the commit hash | The hash proves which code produced the verdict |
| Data | Positions and P&L are rebuilt into new `locked.*` tables from prices up to 2026-11-30. `gold.*` and `live.*` are untouched | The development and live records stay as they were |
| Q1 | All 7 variants exactly as frozen. Holm over 21 tests, the same gate. Headline: does the development winner **M4** still pass? No re-ranking (questions.md §1.6) | As pre-registered |
| Q2 | M5+GARCH and M5+LGBM, run and scored the same way, and the keep-ML numbers shown. **The final Q2 answer stays the development verdict, "no gain from ML"**; the locked numbers only say whether they agree | questions.md §2.4 defines the rule on 2013-2024 only; deciding again on the locked days would be re-ranking. Chosen by the user before opening |
| Report | `docs/results/locked_verdict.md`, failures included, with each breach rate's exact binomial 95% interval | §1.6 honesty note |

## Checked before opening
- A dry run of the same report code on 2024-10 to 2024-12 (development data, already seen) to catch bugs.
- Unit tests: a second opening is refused, a dirty working tree is refused, guards stay shut unless `config.OPEN` is set.
