// What-if gain or loss, the same formula as src/canary/shock.py (tests/test_site.py checks they agree).

export const SCENARIOS = { // name -> moves, fixed in ADR 0021
  "Stocks fall 20%": { nifty: -0.2, sp500: -0.2 }, // -0.2 means a fall of 20%
  "Rupee strengthens 10%": { usdinr: -0.1 }, // the dollar buys 10% fewer rupees
  "Rupee weakens 10%": { usdinr: 0.1 }, // the dollar buys 10% more rupees
  "Rates jump": { us10y_bp: 200, gsec: -0.1 }, // US yields up 2%, Indian bonds down 10%
  "Everything goes wrong": { nifty: -0.2, sp500: -0.2, usdinr: -0.05, us10y_bp: 200, gsec: -0.1 }, // all of them at once
};

export function pnl(s, { nifty = 0, sp500 = 0, usdinr = 0, us10y_bp = 0, gsec = 0 } = {}) { // s = sensitivities from stress.json
  const dy = us10y_bp / 10000; // basis points -> fraction
  const bond = -s.ust_duration * dy + 0.5 * s.ust_convexity * dy ** 2; // price move from duration and convexity
  const us = Math.max(s.us_beta * sp500, -1); // a stock cannot lose more than everything
  const out = {
    "India stocks": s.india_eq_inr * Math.max(s.india_beta * nifty, -1), // beta x index move
    "US stocks": s.us_eq_inr * ((1 + us) * (1 + usdinr) - 1), // dollar move, then the rupee
    "US 10-year": s.ust_inr * ((1 + bond) * (1 + usdinr) - 1), // same for the Treasury
    "India bond": s.gsec_inr * gsec, // direct price move
  };
  return { ...out, Total: Object.values(out).reduce((a, b) => a + b, 0) }; // blocks and their sum
}
