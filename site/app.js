// Draws the page from results/*.json. No framework and no build step.
import { pnl, SCENARIOS } from "./shock.js"; // the what-if formula and the ready-made shocks
import { $, CR, crore, day, el, still, svg } from "./tools.js"; // small shared helpers
import { edges, game, header, reveal, run, story, tape, word } from "./motion.js"; // everything that moves on the page

const LIVE = "https://raw.githubusercontent.com/AlanChrist-A/Canary/main/docs/results/live/"; // public, so new forecasts appear by themselves
const PLAIN = { // the same methods for people who do not know finance
  // plain words for M4, M6 and M5
  M4: "Watches how wild recent days were, and expects rare big shocks", M6: "Invents 100,000 possible tomorrows, with rare big shocks", M5: "Replays past days, resized to today's mood",
  // plain words for the four simpler methods
  M3: "Watches how wild recent days were, but expects no big shocks", M2: "Assumes losses follow a tidy average pattern", M1a: "Assumes tomorrow looks like the last year", M1b: "Assumes tomorrow looks like the last two years",
};
const NAMES = { // method code -> plain name
  // the four methods that react to recent days or fat tails
  M4: "EWMA, fat tails", M6: "Monte Carlo, fat tails", M5: "Filtered history", M3: "EWMA, bell curve",
  M2: "Bell curve", M1a: "Past 250 days", M1b: "Past 500 days", // the three simplest methods
};
async function json(url) { // download one JSON file
  const r = await fetch(url); // ask the server for the file
  if (!r.ok) throw new Error(`${url}: ${r.status}`); // stop with a clear error if it is not there
  return r.json(); // turn the text into an object
}
let keyboard = false; // was the last action a key press? those get no animation
addEventListener("keydown", () => { keyboard = true; }, true); // a key was pressed
addEventListener("pointerdown", () => { keyboard = false; }, true); // the mouse or a finger was used

/* ---------- latest forecast ---------- */
async function latest() {
  let f; // will hold the forecast
  try { f = (await json(LIVE + "latest.json")).forecast; } // newest, straight from GitHub
  catch { f = (await json("results/latest.json")).forecast; } // GitHub not reachable: the copy shipped with the page
  const m = f.methods.M4; // the chosen method
  const age = Math.floor((Date.now() - new Date(f.as_of + "T00:00:00Z")) / 864e5); // days since
  $("entry").replaceChildren( // replace the "loading" text with three lines
    // the limit in crore, in bold
    el("p", { className: "entry-line" }, "Latest answer: on 99 days in 100 it should lose less than ", el("strong", {}, crore(m.var_99)), "."),
    // the same limit as a share of the fund, and the average of the worst days
    el("p", {}, `That is ${(100 * m.var_99 / f.nav_inr).toFixed(2)}% of its ${crore(f.nav_inr, 1)}. On the worst days, the average loss would be ${crore(m.es_975)}.`),
    // the date, with a warning when it is older than 5 days
    el("p", { className: "stamp" }, `Forecast from the close of ${day(f.as_of)}.` + (age > 5 ? ` The ${age} days since include missed runs, and those stay blank.` : "")),
  );
  $("end").textContent = `The next number is already written down: ${crore(m.var_99)}.`; // repeat the number at the end of the page
}
async function live() { // the last line of the book
  const text = await (await fetch(LIVE + "scores.csv")).text(); // download the marks as text
  const rows = text.trim().split("\n").slice(1).map((r) => r.split(",")).filter((r) => r[2] === "M4"); // the chosen method only
  const broke = rows.filter((r) => /true/i.test(r[7])).length; // how many of them broke the limit (column 7 is true or false)
  $("live").textContent = rows.length // write one sentence, or say there is nothing yet
    // "1 forecast" but "2 forecasts"
    ? `Live since December 2026: ${rows.length} ${rows.length === 1 ? "forecast" : "forecasts"} marked, ${broke} broke the limit.`
    : "Live since December 2026: no forecast has been marked yet."; // shown before the first mark
}

/* ---------- the book ---------- */
const ROW = 44, LIMIT = 21, WIDE = 262; // row height, where the limit sits (both px), days across a full year
let D, rows = [], method = "M4", shown, frame, picked = -1; // data, year rows, chosen method, drawn values, animation, selected day

function build() { // one table row per year
  const years = {}; // will map each year to its days
  D.dates.forEach((d, i) => (years[d.slice(0, 4)] ??= []).push(i)); // year -> day numbers
  for (const [year, ids] of Object.entries(years)) { // go through the years in order
    if (ids[0] === D.dev_days) { // the locked years start here
      // a dark row that explains the locked years
      $("rows").append(el("tr", { className: "divider" }, el("td", { colSpan: 5 }, "Locked until every method was final, then opened once")));
    }
    const s = svg("svg", { viewBox: `0 0 ${WIDE} ${ROW}`, preserveAspectRatio: "none", "aria-hidden": "true" }); // the drawing area for this year
    // grey lines for normal days, and the dashed limit
    const parts = { quiet: svg("path", { class: "quiet" }), limit: svg("path", { class: "limit", d: `M0 ${LIMIT}H${ids.length}` }),
      // red lines, their round ends, and the line under the pointer
      broke: svg("path", { class: "broke" }), ends: svg("path", { class: "ends" }), cursor: svg("path", { class: "cursor" }) };
    s.append(...Object.values(parts)); // put all five shapes into the drawing
    const broke = el("td", { className: "n breaks" }); // the cell that counts breaks
    const strip = el("td", { className: "strip" }, s); // the cell that holds the drawing
    // the row: year, drawing, number of days, breaks
    const tr = el("tr", {}, el("th", { scope: "row" }, year), strip, el("td", { className: "n days" }, String(ids.length)), broke,
      el("td", { className: "n exp" }, (ids.length / 100).toFixed(1))); // one break is expected per 100 days
    $("rows").append(tr); // add the row to the table
    rows.push({ ids, first: ids[0], strip, count: broke, ...parts }); // remember the row so it can be redrawn later
  }
}
function draw(broken) { // put the current values on screen
  for (const r of rows) {
    let quiet = "", broke = "", ends = ""; // the three shapes start empty
    r.ids.forEach((i, x) => { // go through the year's days; x is the position in the row
      const v = shown[i] * LIMIT; // the limit is 1.0
      if (broken.has(i)) { broke += `M${x + 0.5} 0V${v.toFixed(1)}`; ends += `M${x + 0.5} ${v.toFixed(1)}h0`; } // red line with a round end
      else quiet += `M${x + 0.5} 0V${Math.max(v, 1.2).toFixed(1)}`; // a day with a gain is a small tick
    });
    r.quiet.setAttribute("d", quiet); r.broke.setAttribute("d", broke); r.ends.setAttribute("d", ends); // hand the finished shapes to the browser
  }
}
function show(m) { // switch to another method's limits
  method = m; // remember the choice
  const broken = new Set(D.breach[m]); // day numbers that broke this method's limit
  const goal = D.loss.map((l, i) => Math.max(l, 0) / D.var[m][i]); // loss as a share of the limit
  for (const r of rows) { // breaks per year
    const n = r.ids.filter((i) => broken.has(i)).length; // breaks in this year
    r.count.textContent = n; // write the count
    r.count.classList.toggle("some", n > 4); // well above the 2.5 expected
  }
  cancelAnimationFrame(frame); // stop an animation that is still running
  if (!shown || keyboard || still.matches) { shown = goal; draw(broken); } // first draw, keys, reduced motion: at once
  else {
    const from = shown.slice(), t0 = performance.now(); // start from what is on screen, so a quick second click never jumps
    const step = (t) => {
      const p = Math.min((t - t0) / 260, 1), e = 1 - (1 - p) ** 4; // ease-out
      shown = from.map((a, i) => a + (goal[i] - a) * e); // move every day part of the way to its new value
      draw(broken); // draw this moment
      if (p < 1) frame = requestAnimationFrame(step); // not finished: go again on the next frame
    };
    frame = requestAnimationFrame(step); // start the animation
  }
  if (picked >= 0) pick(picked); // refresh the sentence for the selected day
}
function pick(i) { // read out one day
  picked = i; // remember the day
  for (const r of rows) { // move the pointer line in every row
    const x = i - r.first; // the day's position inside this row
    r.cursor.setAttribute("d", x >= 0 && x < r.ids.length ? `M${x + 0.5} -4V${ROW}` : ""); // draw it if the day is in this row, otherwise clear it
  }
  // loss and limit in rupees (stored in units of 1 lakh), and whether it broke
  const loss = D.loss[i] * 1e5, limit = D.var[method][i] * 1e5, broke = D.breach[method].includes(i);
  const what = loss > 0 ? `lost ${crore(loss)}` : `gained ${crore(loss)}`; // say "lost" or "gained"
  // write the sentence
  $("readout").replaceChildren(el("strong", {}, day(D.dates[i])), ` ${what}. Limit ${crore(limit)}.`, broke ? el("em", {}, " Broke the limit.") : "");
}
function wireBook() { // connect the buttons and the pointer to the record
  for (const m of Object.keys(NAMES)) { // the method switch: ordinary radio buttons
    const input = el("input", { type: "radio", name: "method", value: m, checked: m === method }); // one radio button per method
    input.addEventListener("change", () => show(m)); // choosing it redraws the record
    $("switch").append(el("label", {}, input, el("span", {}, NAMES[m]))); // its visible label
  }
  $("rows").addEventListener("pointermove", scrub); // follow the pointer
  $("rows").addEventListener("pointerdown", scrub); // a tap works too
  function scrub(e) { // the day under the pointer
    const r = rows.find((q) => q.strip === e.target.closest?.(".strip")); // which row is it over?
    if (!r) return; // not over a drawing: nothing to do
    const box = r.strip.firstChild.getBoundingClientRect(); // where that drawing is on the screen
    const x = Math.floor((e.clientX - box.left) / box.width * WIDE); // turn the screen position into a day number
    pick(r.first + Math.min(Math.max(x, 0), r.ids.length - 1)); // stay inside the year, then read out that day
  }
  const jump = (dir) => () => { // to the next or previous red line
    // start from the selected day, or from the end when none is selected
    const b = D.breach[method], from = picked < 0 ? (dir > 0 ? -1 : D.dates.length) : picked;
    const i = dir > 0 ? b.find((k) => k > from) ?? b[0] : b.findLast((k) => k < from) ?? b.at(-1); // wraps round
    pick(i); // read it out
    rows.find((r) => r.ids.includes(i)).strip.scrollIntoView({ block: "nearest", behavior: "auto" }); // scroll only if its row is out of sight
  };
  $("prev").addEventListener("click", jump(-1)); // the "Previous break" button
  $("next").addEventListener("click", jump(1)); // the "Next break" button
}
function results() { // the seven methods, one exam at a time
  const body = $("results").tBodies[0], lanes = {}; // the table body, and one lane per method
  for (const m of Object.keys(NAMES)) { // build one table row per method
    const fill = el("i"), goal = el("u"), count = el("span"), mark = el("td"); // the bar, the target mark, the number and the pass or fail cell
    lanes[m] = { fill, goal, count, mark }; // keep them so they can be updated
    // name and plain description; "held" marks methods that passed both exams
    body.append(el("tr", { className: D.gate_dev[m] && D.gate_locked[m] ? "held" : "" }, el("th", { scope: "row" }, el("b", {}, NAMES[m]), el("small", {}, PLAIN[m])),
      el("td", {}, el("span", { className: "run" }, fill, goal, count)), mark)); // the bar cell and the verdict cell
  }
  // name, is it the locked window?, breaks expected
  const exams = [["First exam, 2013 to 2024", false, 31], ["Final exam, 2025 to Nov 2026", true, 5]];
  const show = ([, late, want]) => { // show one exam
    // count a method's breaks in that exam, and find the longest bar
    const n = (m) => D.breach[m].filter((i) => (i >= D.dev_days) === late).length, most = Math.max(...Object.keys(NAMES).map(n)) * 1.15;
    for (const [m, l] of Object.entries(lanes)) { // update every lane
      const ok = (late ? D.gate_locked : D.gate_dev)[m]; // did this method pass this exam?
      // stretch the bar and move the target mark
      l.fill.style.transform = `scaleX(${n(m) / most})`; l.goal.style.transform = `translateX(${100 * want / most}%)`;
      // write the number and the verdict
      l.count.textContent = n(m); l.mark.textContent = ok ? "Passed" : "Failed"; l.mark.className = ok ? "pass" : "fail";
    }
    // explain the marks under the table
    $("exam-note").textContent = `The yellow mark is the target: ${want} breaks. Dark bars are the two methods that passed both exams.`;
  };
  exams.forEach((x, i) => { // one radio button per exam, the first one chosen
    const r = el("input", { type: "radio", name: "exam", checked: i === 0 }); // the button itself
    r.addEventListener("change", () => show(x)); // choosing it updates the lanes
    $("exam").append(el("label", {}, r, el("span", {}, x[0]))); // its visible label
  });
  show(exams[0]); // start with the first exam
}
function ticks() { // one tick per broken limit, 2013 to 2024
  const t0 = Date.parse("2013-01-01"), span = Date.parse("2025-01-01") - t0; // the start of the time line, and its length
  for (const [m, name] of [["M5+GARCH", "GARCH"], ["M5+LGBM", "LightGBM"]]) { // the two volatility models of question 2
    const s = svg("svg", { viewBox: "0 0 1000 36", preserveAspectRatio: "none", "aria-hidden": "true" }); // a drawing 1000 units wide
    // one upright line per broken day, placed by date
    s.append(svg("path", { d: D.ml[m].map((d) => `M${((Date.parse(d) - t0) / span * 1000).toFixed(1)} 0V36`).join("") }));
    $("ticks").append(el("p", {}, el("strong", {}, name), ` broke ${D.ml[m].length} times`), s); // the name and the count above the drawing
  }
  $("ticks").append(el("p", { className: "axis" }, el("span", {}, "2013"), el("span", {}, "2024"))); // the first and last year below
  reveal($("ticks")); // draw it in when it is first seen
}

/* ---------- crises ---------- */
function crises(S) { // the crisis chart and its list
  const W = Math.min($("crisis-chart").clientWidth || 760, 860), H = W < 500 ? 300 : 380, L = 46, R = 12, T = 14, B = 34, last = 205, floor = -28; // chart size in real pixels so labels stay readable on a phone, margins, longest crisis, lowest value
  const x = (d) => L + d / last * (W - L - R), y = (v) => T + (4 - v) / (4 - floor) * (H - T - B); // +4% at the top
  // the chart, and a helper that turns values into a line
  const c = $("crisis-chart"), path = (v) => "M" + v.map((q, i) => `${x(i).toFixed(1)} ${y(q).toFixed(1)}`).join("L");
  c.setAttribute("viewBox", `0 0 ${W} ${H}`); // tell the browser the drawing's size
  for (const v of [0, -5, -10, -15, -20, -25]) { // ruled lines
    // a grey line and its label, such as -10%
    c.append(svg("path", { class: v ? "rule" : "rule zero", d: `M${L} ${y(v)}H${W - R}` }), svg("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, v ? `−${-v}%` : "0"));
  }
  // day labels along the bottom
  for (const d of [0, 50, 100, 150, 200]) c.append(svg("text", { x: x(d), y: H - 10, "text-anchor": "middle" }, d ? `Day ${d}` : "Start"));
  const lim = -100 * S.var_99 / S.nav_inr; // one day's limit on the same scale
  // the yellow line and its label
  c.append(svg("path", { class: "limit", d: `M${L} ${y(lim)}H${W - R}` }), svg("text", { class: "lim", x: W - R, y: y(lim) + 15, "text-anchor": "end" }, "Canary's one-day line"));
  const lines = S.crises.map((k) => svg("path", { class: "line", d: path(k.path_pct) })); // every crisis as a thin grey line
  const hot = svg("path", { class: "line on" }), dot = svg("circle", { class: "dot", r: 7 }); // the chosen crisis is drawn day by day
  c.append(...lines, hot, dot); // add them to the chart, the chosen one on top
  let frame, now = 0, first = true; // running animation, chosen crisis, and "not touched yet"
  const at = (k, t) => { // everything as it stood t days in
    // the value at time t, between two days if needed
    const v = k.path_pct, i = Math.floor(t), y1 = i + 1 < v.length ? v[i] + (v[i + 1] - v[i]) * (t - i) : v[i];
    hot.setAttribute("d", path(v.slice(0, i + 1)) + `L${x(t).toFixed(1)} ${y(y1).toFixed(1)}`); // the red line up to that moment
    dot.setAttribute("cx", x(t)); dot.setAttribute("cy", y(y1)); // the dot at its tip
    $("crisis-value").firstChild.textContent = `${crore(S.nav_inr * (1 + y1 / 100), 0)} left`; // money left in the fund
    $("crisis-value").lastChild.textContent = `Day ${i}, ${y1 < 0 ? "down" : "up"} ${Math.abs(y1).toFixed(1)}%`; // day number and percent
  };
  $("crisis-value").append("", el("small")); // an empty text and a small line, filled in above
  const choose = (n, move = true) => { // play one crisis from its first day
    now = n; // remember the choice
    const k = S.crises[n], low = Math.min(...k.path_pct), end = k.path_pct.length - 1; // the crisis, its lowest value and its last day
    cancelAnimationFrame(frame); // stop the one that is playing
    // explain the crisis in words
    $("crisis-text").textContent = `${k.crisis}: down ${crore(k.worst_loss, 0)} at the lowest point, after ${k.path_pct.indexOf(low)} trading days. The worst single day lost ${crore(k.worst_day_loss, 1)}, `
      + `${(k.worst_day_loss / S.var_99).toFixed(1)} times Canary's one-day line on ${day(S.as_of)}.`; // compare its worst day with today's limit
    if (!move || still.matches) return at(k, end); // all at once
    const t0 = performance.now(), long = 1200 + end * 12; // longer crises take a little longer
    // draw one frame, then ask for the next until the end
    const step = (t) => { const p = Math.min(Math.max((t - t0) / long, 0), 1); at(k, p * end); if (p < 1) frame = requestAnimationFrame(step); };
    frame = requestAnimationFrame(step); // start playing
  };
  $("replay").addEventListener("click", () => choose(now)); // the "Play again" button
  new IntersectionObserver(([e], o) => { if (e.isIntersecting) { o.disconnect(); if (first) choose(now); } }, { threshold: 0.4 }).observe(c); // plays when you arrive
  S.crises.forEach((k, n) => { // the list, ordinary radio buttons again
    const input = el("input", { type: "radio", name: "crisis", checked: n === 0 }); // one radio button per crisis
    input.addEventListener("change", () => { first = false; choose(n); }); // choosing it plays that crisis
    const cut = k.crisis.lastIndexOf(" "); // the last space splits the name from the year
    // label: name, year, and the worst loss in percent
    $("crisis-list").append(el("label", {}, input, el("span", {}, el("b", {}, k.crisis.slice(0, cut)), el("i", {}, k.crisis.slice(cut + 1)), el("em", {}, `−${(100 * k.worst_loss / S.nav_inr).toFixed(1)}%`))));
  });
  choose(0, false); // draw the first crisis finished, without moving
}

/* ---------- shocks ---------- */
const SLIDERS = [ // key, label, range, step, unit, size of one unit in the formula
  // the two share markets and the dollar
  ["nifty", "Nifty 50", 40, 1, "%", 0.01], ["sp500", "S&P 500", 40, 1, "%", 0.01], ["usdinr", "Dollar against the rupee", 20, 1, "%", 0.01],
  // US yields in basis points (100 bp = 1%) and Indian bonds
  ["us10y_bp", "US 10-year yield", 300, 25, " bp", 1], ["gsec", "Indian government bond price", 20, 1, "%", 0.01],
];
const signed = (v, unit = "") => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v) + unit; // +5% or −5%
function shocks(S) { // the sliders and the squares
  const inputs = {}; // slider key -> its slider and its number
  // label, name used by shock.js, name used in stress.json
  const groups = [["Indian shares", "India stocks", "india_eq_inr"], ["American shares", "US stocks", "us_eq_inr"], ["Indian government bonds", "India bond", "gsec_inr"], ["American government bonds", "US 10-year", "ust_inr"]];
  for (const g of groups) { // one block of squares per type of holding, each square 1% of the fund
    // squares this holding owns, a place for its result, and the box
    const own = Math.round(100 * S.sensitivities[g[2]] / S.nav_inr), val = el("span"), box = el("div", { ariaHidden: "true" });
    for (let i = 0; i < own + 25; i++) box.append(el("i", { className: i < own ? "" : "none" })); // 25 spare places for gains
    $("tiles").append(el("div", {}, el("p", {}, el("span", {}, g[0]), val), box)); // show the label, the result and the squares
    g.push(own, val, [...box.children]); // keep them for later updates
  }
  const update = () => { // recompute everything from the sliders
    const move = {}; // market moves for the formula
    for (const [key, , max, , unit, size] of SLIDERS) { // read every slider
      const { input, out } = inputs[key], v = Number(input.value); // the slider, its number, and its value
      move[key] = v * size; // convert to the unit the formula needs
      out.textContent = signed(v, unit); // show the value beside the slider
      input.setAttribute("aria-valuetext", signed(v, unit) || "0"); // the same for screen readers
      input.style.setProperty("--a", `${50 + Math.min(v, 0) / max * 50}%`); // the filled part runs from the middle
      input.style.setProperty("--b", `${50 + Math.max(v, 0) / max * 50}%`); // where the filled part ends
    }
    const p = pnl(S.sensitivities, move), t = p.Total; // run the formula
    const flat = Math.abs(t) < 5e4; // rounds to zero
    $("total").textContent = flat ? "No change" : `${t < 0 ? "Lose" : "Gain"} ${crore(t, 1)}`; // the big result
    $("total").className = flat ? "" : t < 0 ? "down" : "up"; // red for a loss, green for a gain
    // the result as a share of the fund and against the daily limit
    $("times").textContent = flat ? "Move a slider, or pick a ready-made shock." : `${(100 * Math.abs(t) / S.nav_inr).toFixed(1)}% of the fund, or ${(Math.abs(t) / S.var_99).toFixed(1)} times Canary's one-day line of ${crore(S.var_99)} on ${day(S.as_of)}.`;
    for (const [, k, , own, val, tiles] of groups) { // update each block of squares
      // how many squares change, and where the block now ends
      const change = Math.round(100 * p[k] / S.nav_inr), edge = own + change; // squares lost or gained
      tiles.forEach((t, i) => { // give every square its state
        t.className = i < own ? (i >= edge ? "lost" : "") : i < edge ? "extra" : "none"; // lost, still there, gained, or empty
        t.style.setProperty("--k", i < own ? own - i : i - own); // the ones at the end go first
      });
      val.textContent = Math.abs(p[k]) < 5e4 ? "no change" : `${p[k] < 0 ? "−" : "+"}${crore(p[k], 1)}`; // this holding's own result
      val.className = Math.abs(p[k]) < 5e4 ? "" : p[k] < 0 ? "down" : "up"; // its colour
    }
    // mark a ready-made shock as pressed when the sliders match it
    document.querySelectorAll("#presets button").forEach((b) => b.setAttribute("aria-pressed", String(SLIDERS.every(([key, , , , , size]) => Math.abs((b.move[key] ?? 0) - Number(inputs[key].input.value) * size) < 1e-9))));
  };
  for (const [key, label, max, step] of SLIDERS) { // build the sliders
    const input = el("input", { type: "range", min: -max, max, step, id: "s-" + key }); // the slider, from -max to +max
    input.value = 0; // start in the middle
    const out = el("output", { htmlFor: input.id }); // the number beside it
    inputs[key] = { input, out }; // remember both
    input.addEventListener("input", update); // recompute while it moves
    $("sliders").append(el("div", {}, el("label", { htmlFor: input.id }, label), out, input)); // label, number and slider go on the page
  }
  for (const [name, move] of [...Object.entries(SCENARIOS), ["Back to zero", {}]]) { // ready-made shocks
    const b = el("button", { type: "button", className: "btn" }, name); // one button per shock
    b.move = move; // remember its moves on the button
    b.addEventListener("click", () => { // when pressed
      for (const [key, , , , , size] of SLIDERS) inputs[key].input.value = Math.round((move[key] ?? 0) / size); // set every slider to this shock
      update(); // and recompute
    });
    $("presets").append(b); // put the button on the page
  }
  $("presets").children[0].click(); // open on a worked example
}

/* ---------- start ---------- */
header(); word(); run(); // start the header and the big name, and place everything once
const fail = (id, text) => (e) => { console.error(e); $(id).textContent = text; }; // say what is missing, keep the rest working
latest().catch(fail("entry", "The latest forecast could not be loaded. Reload the page to try again.")); // load the newest forecast
live().catch(fail("live", "The live record could not be loaded from GitHub.")); // load the live record
// load the daily record, then build everything that needs it
json("results/days.json").then((d) => { D = d; build(); wireBook(); show(method); results(); ticks(); reveal($("rows").closest("table")); tape(d); edges(d); story(d); game(d); run(); }).catch(fail("readout", "The record could not be loaded. Reload the page to try again."));
// load the crisis results, then build the chart and the sliders
json("results/stress.json").then((s) => { crises(s); shocks(s); }).catch(fail("crisis-text", "The crisis results could not be loaded. Reload the page to try again."));
