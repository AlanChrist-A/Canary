# ADR 0022: The dashboard is a static page on Cloudflare

**Date:** 2026-12-22 · **Status:** Accepted (replaces the Streamlit part of ADR 0008; the rules there about sliders and prices still hold)

**Context:** The first version was a Streamlit app that ran Python inside the visitor's browser. The first visit took up to a minute, and it looked like every other Streamlit app. Streamlit's own hosting puts an app to sleep after 12 hours without visitors.

**Decision:** One hand-written page in `site/` (HTML, CSS and JavaScript, no framework, no build step), served by Cloudflare. `canary site` writes its data files from the stored results.

**Why:** Every number is already computed. Only the shock sliders calculate anything live, and that is one short formula. So Python in the browser bought nothing and cost a minute.

**Trade-offs:**
- The shock formula now exists twice, in `src/canary/shock.py` and `site/shock.js`. A test runs both and compares the results.
- History is a snapshot. After new results, run `canary site` and deploy again.
- The latest forecast and the live scores are read from GitHub at each visit, so they need no deploy. If GitHub cannot be reached, the page shows the forecast it was shipped with, and its date.
- `days.json` publishes the fund's daily loss and each method's limit. Both are computed for the whole fund, so no market price can be read from them.

**Deploy:** `npx wrangler deploy -c cloudflare/wrangler.jsonc`
