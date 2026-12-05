"""Great Expectations checks on the silver tables. If any rule fails, silver is not written."""  # what this file does

import great_expectations as gx  # GX Core: data rules checked automatically
import great_expectations.expectations as gxe  # the rule types
import pandas as pd  # tables
from great_expectations.data_context.types.base import ProgressBarsConfig  # GX's progress-bar setting

RETURN_CAP = 0.25  # an index ETF never really moves 25% in a day (same cap as the bad-price rule)
RANGES = {"DGS10": (-1, 20), "VIXCLS": (5, 100), "^INDIAVIX": (5, 100)}  # plausible values per series


def _validate(df: pd.DataFrame, name: str, rules: list) -> dict:  # run some rules on one table
    ctx = gx.get_context(mode="ephemeral")  # a throwaway GX project in memory (nothing written to disk)
    ctx.variables.progress_bars = ProgressBarsConfig(globally=False)  # no progress bars in the terminal
    batch = (ctx.data_sources.add_pandas(name).add_dataframe_asset(name)  # "this table is a pandas DataFrame"
             .add_batch_definition_whole_dataframe(name).get_batch(batch_parameters={"dataframe": df}))  # check all rows
    suite = ctx.suites.add(gx.ExpectationSuite(name=name, expectations=rules))  # the suite = the list of rules
    result = batch.validate(suite)  # run every rule
    failed = [r.expectation_config.type for r in result.results if not r.success]  # names of broken rules
    return {"table": name, "rules": len(rules), "failed": failed}  # a small summary


def check_silver(prices: pd.DataFrame, fx: pd.DataFrame, series: pd.DataFrame) -> list[dict]:  # all suites
    p = prices.sort_values(["symbol", "date"]).copy()  # returns need date order within each symbol
    p["ret"] = p.groupby("symbol")["adj_close_inr"].pct_change().fillna(0)  # daily return in INR (first day = 0)
    price_rules = [gxe.ExpectColumnValuesToNotBeNull(column=c) for c in ("symbol", "date", "adj_close_inr")]  # keys
    price_rules += [gxe.ExpectColumnValuesToBeBetween(column="adj_close_inr", min_value=0, strict_min=True),  # > 0
                    gxe.ExpectCompoundColumnsToBeUnique(column_list=["symbol", "date"]),  # one row per instrument-day
                    gxe.ExpectColumnValuesToBeBetween(column="ret", min_value=-RETURN_CAP, max_value=RETURN_CAP)]  # sane
    fx_rules = [gxe.ExpectColumnValuesToNotBeNull(column="usdinr"),  # no gaps
                gxe.ExpectColumnValuesToBeBetween(column="usdinr", min_value=40, max_value=120),  # plausible rupee
                gxe.ExpectColumnValuesToBeUnique(column="date")]  # one rate per day
    out = [_validate(p, "prices", price_rules), _validate(fx, "fx", fx_rules)]  # the first two suites
    for name, (lo, hi) in RANGES.items():  # one suite per series: yields and VIX in a plausible range
        s = series[series["series"] == name]  # rows for this series
        out.append(_validate(s, name, [gxe.ExpectColumnValuesToBeBetween(column="value", min_value=lo, max_value=hi),
                                       gxe.ExpectColumnValuesToBeUnique(column="date"),  # one value per day
                                       gxe.ExpectTableRowCountToBeBetween(min_value=1)]))  # not empty
    return out  # one summary per suite
