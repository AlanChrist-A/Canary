# ADR 0022: The dashboard runs in the browser, hosted on Cloudflare

**Date:** 2026-12-22 · **Status:** Accepted (replaces the Streamlit Community Cloud part of ADR 0008)

**Context:** The user already has a Cloudflare account from Hammer Time. Streamlit needs a Python server, and Cloudflare's free plan serves static files.

**Decision:** `cloudflare/public/index.html` runs the unchanged `app/streamlit_app.py` in the visitor's browser with stlite (Streamlit on Pyodide, which is Python compiled for browsers). Cloudflare serves that one page. The app and the results come from the public GitHub repo at each visit.

**Why:** No server to pay for or wake up, no second version of the app, and a new daily forecast appears without a deploy.

**Trade-offs:**
- The first visit downloads Python, which can take up to a minute on a slow machine or connection.
- The page needs GitHub and the jsDelivr CDN to be up. If GitHub fails, it says so.
- A push to `main` changes the live app at once, so CI must stay green. A new report or chart must be added to `FILES` in the page.
- A link to one page, such as `/crisis`, opens the first page: stlite does not read the address.
- stlite is pinned to 1.14.0, whose Streamlit (1.65) is a little older than the local one (1.69).

**Deploy:** `npx wrangler deploy -c cloudflare/wrangler.jsonc`, only needed when a file in `cloudflare/` changes.
