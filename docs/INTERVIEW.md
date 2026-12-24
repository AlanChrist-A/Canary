# Interview pack

Short answers to say out loud. Every number comes from `docs/results/`.

## The project in 60 seconds
"Canary forecasts how much a paper ₹100 crore fund could lose tomorrow. I wrote the questions and pass rules down before seeing any result, and compared seven risk methods over 3,110 days. One simple method won: EWMA volatility with fat tails. I then opened a locked test window exactly once, and it still passed, with 6 breaches against 5 expected. Machine learning did not help, and I report that. A live run now commits each forecast to GitHub before the outcome exists."

## Each phase in one breath
| Phase | Say this |
|---|---|
| 0 Setup | I tested every data source and the RAM first. NSE blocks scripts, so I changed the plan instead of evading it |
| 1 Bronze | Raw files are stored as received with a fingerprint, so a second run adds 0 rows |
| 2 Silver | Prices are cleaned, aligned across two calendars and converted to rupees. Failed checks stop the pipeline |
| 3 Portfolio | 12 holdings chosen by a dated 2006 rule to avoid survivorship bias. Ten random days match Excel |
| 4 Questions | Tests and pass rules were committed to git before any backtest |
| 5 Methods | Seven variants, from plain history to Monte Carlo with fat tails |
| 6 Backtest | Each day uses only data up to the day before. Only M4 and M6 passed |
| 7 Live run | Each forecast is sealed in git before its outcome. Missed days stay missing |
| 8 ML | LightGBM had 156 breaches against 32 for GARCH, so the answer is "no gain" |
| 9 Locked window | Opened once, by a command that refuses a second run |
| 10 Spark | NumPy, DuckDB and Spark run the same simulation with the same memory cap. Spark never won for the real 12-asset fund; it won from 1 million scenarios at 100 assets |
| 11 Crises | Lehman replayed on today's fund loses 25.5% in 10 weeks |
| 12 Dashboard | It reads only computed results. A test checks that no raw price is published |
| 13 Release | CI runs lint and all tests on a clean machine |

## Likely questions
**VaR or ES?** VaR 99% is the loss exceeded on about 1 day in 100. ES 97.5% is the average loss on the worst 2.5% of days. VaR says how often, ES says how bad. In the 2008 replay the worst day was 7.4 times VaR, and VaR alone would not warn you of that size.

**Why does a bell curve underestimate crashes?** It gives extreme days almost no chance, but markets have fat tails. M3 (EWMA with a bell curve) had 50 breaches with 31 expected. M4 is the same method with a Student-t, and had 35.

**What is look-ahead bias?** Using data that was not known on the forecast day. My walk-forward engine cuts the data at the previous close, and features are lagged.

**What is survivorship bias?** Picking only companies that did well. I picked by a list printed in 2006, so weak performers such as Citigroup and GE are in the fund.

**How does the Basel traffic light work?** Count breaches in 250 days: 0-4 is green, 5-9 yellow, 10 or more red. M4 had two yellow years and no red one.

**Why do 99% tests need so much data?** Breaches are rare, about 2.5 a year. In the locked window M4's true rate could be anywhere from 0.44% to 2.61%.

**Why did ML lose?** Its VaR was too low: 13 breaches in the locked window with 5 expected. I scaled it on its own training rows, where trees fit too closely. Trees also cannot forecast above the wildest day they were trained on. On 19 March 2020 GARCH forecast 2.2% daily volatility and LightGBM 0.4%.

**What do Iceberg snapshots give you?** Each write makes a new snapshot, so I can read a table as it was on an earlier date.

**What is an idempotent pipeline?** Running it twice changes nothing. I skip any file whose SHA-256 fingerprint is already loaded.

**What are shuffle and skew in Spark?** A shuffle moves rows between workers, which is slow. Skew means one worker gets far more rows than the others. My job needs little shuffling; its cost was computing the scenarios twice, so I cached them.

**When is Spark the wrong tool?** When the data fits in one machine's memory. The real dataset here does, so the risk engine uses NumPy. In my benchmark NumPy beat Spark at every size for the real 12 assets. At 100 assets and 1 million scenarios Spark won, 5.2 s against 8.3 s. At 1,000 assets it won because NumPy ran out of its 3 GB; I did not test NumPy in smaller batches.

**What would you do next?** Move the tables to a shared cloud catalog, so the live run stops depending on my laptop.

## Two-minute demo script
| Time | Show | Say |
|---|---|---|
| 0:00 | Dashboard, top of the page, then scroll the story | "This fund could lose about this much tomorrow. The number was committed before the market opened." |
| 0:20 | GitHub history of `docs/results/live/forecasts/` | "Git shows when each forecast was made, so I cannot edit it later." |
| 0:40 | Q1 page | "Seven methods, rules fixed in advance. Only two passed." |
| 1:00 | Final verdict page | "I opened this window once. The winner held: 6 breaches, 5 expected." |
| 1:15 | Q2 page | "Machine learning lost, and I report that." |
| 1:30 | Crisis Replay, then move a stress slider | "Here is 2008 on today's fund. And here is any shock you like." |
| 1:50 | README limitations | "These are the limits I know about." |

Record with the Windows Snipping Tool (Win + Shift + R). Open the [dashboard](https://canary.alanchrist.workers.dev) before recording.
