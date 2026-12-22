"""Instant P&L of a what-if shock, from position values and sensitivities only (ADR 0021).

No imports, so the public dashboard can use it without the rest of the project. All moves are fractions
(-0.20 = -20%) except the US yield, which is in basis points (100 bp = 1 percentage point).
"""  # what this file does

SCENARIOS = {  # name -> moves, fixed in ADR 0021
    "Stocks fall 20%": {"nifty": -0.20, "sp500": -0.20},  # both markets
    "Rupee strengthens 10%": {"usdinr": -0.10},  # dollars buy fewer rupees: bad for US holdings
    "Rupee weakens 10%": {"usdinr": 0.10},  # good for US holdings
    "Rates jump": {"us10y_bp": 200, "gsec": -0.10},  # bonds fall in both countries
    "Everything goes wrong": {"nifty": -0.20, "sp500": -0.20, "usdinr": -0.05, "us10y_bp": 200, "gsec": -0.10},  # all
}


def pnl(s: dict, nifty: float = 0.0, sp500: float = 0.0, usdinr: float = 0.0, us10y_bp: float = 0.0,
        gsec: float = 0.0) -> dict:  # s = sensitivities from stress.json -> INR gain or loss per block
    dy = us10y_bp / 10_000  # basis points -> fraction (200 bp = 0.02)
    bond = -s["ust_duration"] * dy + 0.5 * s["ust_convexity"] * dy**2  # price move from duration and convexity
    us_stock = max(s["us_beta"] * sp500, -1.0)  # a stock cannot lose more than everything
    out = {"India stocks": s["india_eq_inr"] * max(s["india_beta"] * nifty, -1.0),  # beta x index move
           "US stocks": s["us_eq_inr"] * ((1 + us_stock) * (1 + usdinr) - 1),  # dollar move, then the rupee
           "US 10-year": s["ust_inr"] * ((1 + bond) * (1 + usdinr) - 1),  # same for the Treasury
           "India bond": s["gsec_inr"] * gsec}  # direct price move
    return out | {"Total": sum(out.values())}  # blocks and their sum
