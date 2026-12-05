# Source mismatches (Phase 2)

ECB USD/INR vs Yahoo INR=X, tolerance 0.5%. Days compared: 4068. Days over tolerance: 599 (14.7%).

| Year | Days over | Worst gap |
|---|---|---|
| 2011 | 65 | 2.76% |
| 2012 | 92 | 6.27% |
| 2013 | 86 | 4.49% |
| 2014 | 41 | 1.38% |
| 2015 | 28 | 1.13% |
| 2016 | 15 | 1.12% |
| 2017 | 13 | 1.26% |
| 2018 | 62 | 1.49% |
| 2019 | 51 | 1.60% |
| 2020 | 50 | 2.12% |
| 2021 | 10 | 1.17% |
| 2022 | 22 | 1.17% |
| 2023 | 6 | 2.39% |
| 2025 | 19 | 1.05% |
| 2026 | 39 | 2.00% |

Rows are in the Iceberg table `gold.source_mismatches`. ECB fixes at 14:15 CET while Yahoo uses its own close, so small gaps are normal; large ones point to a bad price on one side.
