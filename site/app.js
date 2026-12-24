// Draws the page from results/*.json. No framework and no build step.
import { pnl, SCENARIOS } from "./shock.js";
import { $, CR, crore, day, el, still, svg } from "./tools.js";
import { edges, game, header, reveal, run, story, tape, word } from "./motion.js";

const LIVE = "https://raw.githubusercontent.com/AlanChrist-A/Canary/main/docs/results/live/"; // public, so new forecasts appear by themselves
const PLAIN = { // the same methods for people who do not know finance
  M4: "Watches how wild recent days were, and expects rare big shocks", M6: "Invents 100,000 possible tomorrows, with rare big shocks", M5: "Replays past days, resized to today's mood",
  M3: "Watches how wild recent days were, but expects no big shocks", M2: "Assumes losses follow a tidy average pattern", M1a: "Assumes tomorrow looks like the last year", M1b: "Assumes tomorrow looks like the last two years",
};
const NAMES = { // method code -> plain name
  M4: "EWMA, fat tails", M6: "Monte Carlo, fat tails", M5: "Filtered history", M3: "EWMA, bell curve",
  M2: "Bell curve", M1a: "Past 250 days", M1b: "Past 500 days",
};
async function json(url) { // download one JSON file
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}
let keyboard = false; // was the last action a key press? those get no animation
addEventListener("keydown", () => { keyboard = true; }, true);
addEventListener("pointerdown", () => { keyboard = false; }, true);

/* ---------- latest forecast ---------- */
async function latest() {
  let f;
  try { f = (await json(LIVE + "latest.json")).forecast; } // newest, straight from GitHub
  catch { f = (await json("results/latest.json")).forecast; } // GitHub not reachable: the copy shipped with the page
  const m = f.methods.M4; // the chosen method
  const age = Math.floor((Date.now() - new Date(f.as_of + "T00:00:00Z")) / 864e5); // days since
  $("entry").replaceChildren(
    el("p", { className: "entry-line" }, "Latest answer: on 99 days in 100 it should lose less than ", el("strong", {}, crore(m.var_99)), "."),
    el("p", {}, `That is ${(100 * m.var_99 / f.nav_inr).toFixed(2)}% of its ${crore(f.nav_inr, 1)}. On the worst days, the average loss would be ${crore(m.es_975)}.`),
    el("p", { className: "stamp" }, `Forecast from the close of ${day(f.as_of)}.` + (age > 5 ? ` The ${age} days since include missed runs, and those stay blank.` : "")),
  );
  $("end").textContent = `The next number is already written down: ${crore(m.var_99)}.`;
}
async function live() { // the last line of the book
  const text = await (await fetch(LIVE + "scores.csv")).text();
  const rows = text.trim().split("\n").slice(1).map((r) => r.split(",")).filter((r) => r[2] === "M4"); // the chosen method only
  const broke = rows.filter((r) => /true/i.test(r[7])).length;
  $("live").textContent = rows.length
    ? `Live since December 2026: ${rows.length} ${rows.length === 1 ? "forecast" : "forecasts"} marked, ${broke} broke the limit.`
    : "Live since December 2026: no forecast has been marked yet.";
}

/* ---------- the book ---------- */
const ROW = 44, LIMIT = 21, WIDE = 262; // row height, where the limit sits (both px), days across a full year
let D, rows = [], method = "M4", shown, frame, picked = -1; // data, year rows, chosen method, drawn values, animation, selected day

function build() { // one table row per year
  const years = {};
  D.dates.forEach((d, i) => (years[d.slice(0, 4)] ??= []).push(i)); // year -> day numbers
  for (const [year, ids] of Object.entries(years)) {
    if (ids[0] === D.dev_days) { // the locked years start here
      $("rows").append(el("tr", { className: "divider" }, el("td", { colSpan: 5 }, "Locked until every method was final, then opened once")));
    }
    const s = svg("svg", { viewBox: `0 0 ${WIDE} ${ROW}`, preserveAspectRatio: "none", "aria-hidden": "true" });
    const parts = { quiet: svg("path", { class: "quiet" }), limit: svg("path", { class: "limit", d: `M0 ${LIMIT}H${ids.length}` }),
      broke: svg("path", { class: "broke" }), ends: svg("path", { class: "ends" }), cursor: svg("path", { class: "cursor" }) };
    s.append(...Object.values(parts));
    const broke = el("td", { className: "n breaks" });
    const strip = el("td", { className: "strip" }, s);
    const tr = el("tr", {}, el("th", { scope: "row" }, year), strip, el("td", { className: "n days" }, String(ids.length)), broke,
      el("td", { className: "n exp" }, (ids.length / 100).toFixed(1)));
    $("rows").append(tr);
    rows.push({ ids, first: ids[0], strip, count: broke, ...parts });
  }
}
function draw(broken) { // put the current values on screen
  for (const r of rows) {
    let quiet = "", broke = "", ends = "";
    r.ids.forEach((i, x) => {
      const v = shown[i] * LIMIT; // the limit is 1.0
      if (broken.has(i)) { broke += `M${x + 0.5} 0V${v.toFixed(1)}`; ends += `M${x + 0.5} ${v.toFixed(1)}h0`; } // red line with a round end
      else quiet += `M${x + 0.5} 0V${Math.max(v, 1.2).toFixed(1)}`; // a day with a gain is a small tick
    });
    r.quiet.setAttribute("d", quiet); r.broke.setAttribute("d", broke); r.ends.setAttribute("d", ends);
  }
}
function show(m) { // switch to another method's limits
  method = m;
  const broken = new Set(D.breach[m]);
  const goal = D.loss.map((l, i) => Math.max(l, 0) / D.var[m][i]); // loss as a share of the limit
  for (const r of rows) { // breaks per year
    const n = r.ids.filter((i) => broken.has(i)).length;
    r.count.textContent = n;
    r.count.classList.toggle("some", n > 4); // well above the 2.5 expected
  }
  cancelAnimationFrame(frame);
  if (!shown || keyboard || still.matches) { shown = goal; draw(broken); } // first draw, keys, reduced motion: at once
  else {
    const from = shown.slice(), t0 = performance.now(); // start from what is on screen, so a quick second click never jumps
    const step = (t) => {
      const p = Math.min((t - t0) / 260, 1), e = 1 - (1 - p) ** 4; // ease-out
      shown = from.map((a, i) => a + (goal[i] - a) * e);
      draw(broken);
      if (p < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }
  if (picked >= 0) pick(picked); // refresh the sentence for the selected day
}
function pick(i) { // read out one day
  picked = i;
  for (const r of rows) {
    const x = i - r.first;
    r.cursor.setAttribute("d", x >= 0 && x < r.ids.length ? `M${x + 0.5} -4V${ROW}` : "");
  }
  const loss = D.loss[i] * 1e5, limit = D.var[method][i] * 1e5, broke = D.breach[method].includes(i);
  const what = loss > 0 ? `lost ${crore(loss)}` : `gained ${crore(loss)}`;
  $("readout").replaceChildren(el("strong", {}, day(D.dates[i])), ` ${what}. Limit ${crore(limit)}.`, broke ? el("em", {}, " Broke the limit.") : "");
}
function wireBook() {
  for (const m of Object.keys(NAMES)) { // the method switch: ordinary radio buttons
    const input = el("input", { type: "radio", name: "method", value: m, checked: m === method });
    input.addEventListener("change", () => show(m));
    $("switch").append(el("label", {}, input, el("span", {}, NAMES[m])));
  }
  $("rows").addEventListener("pointermove", scrub);
  $("rows").addEventListener("pointerdown", scrub);
  function scrub(e) { // the day under the pointer
    const r = rows.find((q) => q.strip === e.target.closest?.(".strip"));
    if (!r) return;
    const box = r.strip.firstChild.getBoundingClientRect();
    const x = Math.floor((e.clientX - box.left) / box.width * WIDE);
    pick(r.first + Math.min(Math.max(x, 0), r.ids.length - 1));
  }
  const jump = (dir) => () => { // to the next or previous red line
    const b = D.breach[method], from = picked < 0 ? (dir > 0 ? -1 : D.dates.length) : picked;
    const i = dir > 0 ? b.find((k) => k > from) ?? b[0] : b.findLast((k) => k < from) ?? b.at(-1); // wraps round
    pick(i);
    rows.find((r) => r.ids.includes(i)).strip.scrollIntoView({ block: "nearest", behavior: "auto" });
  };
  $("prev").addEventListener("click", jump(-1));
  $("next").addEventListener("click", jump(1));
}
function results() { // the seven methods, one exam at a time
  const body = $("results").tBodies[0], lanes = {};
  for (const m of Object.keys(NAMES)) {
    const fill = el("i"), goal = el("u"), count = el("span"), mark = el("td");
    lanes[m] = { fill, goal, count, mark };
    body.append(el("tr", { className: D.gate_dev[m] && D.gate_locked[m] ? "held" : "" }, el("th", { scope: "row" }, el("b", {}, NAMES[m]), el("small", {}, PLAIN[m])),
      el("td", {}, el("span", { className: "run" }, fill, goal, count)), mark));
  }
  const exams = [["First exam, 2013 to 2024", false, 31], ["Final exam, 2025 to Nov 2026", true, 5]];
  const show = ([, late, want]) => {
    const n = (m) => D.breach[m].filter((i) => (i >= D.dev_days) === late).length, most = Math.max(...Object.keys(NAMES).map(n)) * 1.15;
    for (const [m, l] of Object.entries(lanes)) {
      const ok = (late ? D.gate_locked : D.gate_dev)[m];
      l.fill.style.transform = `scaleX(${n(m) / most})`; l.goal.style.transform = `translateX(${100 * want / most}%)`;
      l.count.textContent = n(m); l.mark.textContent = ok ? "Passed" : "Failed"; l.mark.className = ok ? "pass" : "fail";
    }
    $("exam-note").textContent = `The yellow mark is the target: ${want} breaks. Dark bars are the two methods that passed both exams.`;
  };
  exams.forEach((x, i) => {
    const r = el("input", { type: "radio", name: "exam", checked: i === 0 });
    r.addEventListener("change", () => show(x));
    $("exam").append(el("label", {}, r, el("span", {}, x[0])));
  });
  show(exams[0]);
}
function ticks() { // one tick per broken limit, 2013 to 2024
  const t0 = Date.parse("2013-01-01"), span = Date.parse("2025-01-01") - t0;
  for (const [m, name] of [["M5+GARCH", "GARCH"], ["M5+LGBM", "LightGBM"]]) {
    const s = svg("svg", { viewBox: "0 0 1000 36", preserveAspectRatio: "none", "aria-hidden": "true" });
    s.append(svg("path", { d: D.ml[m].map((d) => `M${((Date.parse(d) - t0) / span * 1000).toFixed(1)} 0V36`).join("") }));
    $("ticks").append(el("p", {}, el("strong", {}, name), ` broke ${D.ml[m].length} times`), s);
  }
  $("ticks").append(el("p", { className: "axis" }, el("span", {}, "2013"), el("span", {}, "2024")));
  reveal($("ticks"));
}

/* ---------- crises ---------- */
function crises(S) {
  const W = Math.min($("crisis-chart").clientWidth || 760, 860), H = W < 500 ? 300 : 380, L = 46, R = 12, T = 14, B = 34, last = 205, floor = -28; // chart size in real pixels so labels stay readable on a phone, margins, longest crisis, lowest value
  const x = (d) => L + d / last * (W - L - R), y = (v) => T + (4 - v) / (4 - floor) * (H - T - B); // +4% at the top
  const c = $("crisis-chart"), path = (v) => "M" + v.map((q, i) => `${x(i).toFixed(1)} ${y(q).toFixed(1)}`).join("L");
  c.setAttribute("viewBox", `0 0 ${W} ${H}`);
  for (const v of [0, -5, -10, -15, -20, -25]) { // ruled lines
    c.append(svg("path", { class: v ? "rule" : "rule zero", d: `M${L} ${y(v)}H${W - R}` }), svg("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, v ? `−${-v}%` : "0"));
  }
  for (const d of [0, 50, 100, 150, 200]) c.append(svg("text", { x: x(d), y: H - 10, "text-anchor": "middle" }, d ? `Day ${d}` : "Start"));
  const lim = -100 * S.var_99 / S.nav_inr; // one day's limit on the same scale
  c.append(svg("path", { class: "limit", d: `M${L} ${y(lim)}H${W - R}` }), svg("text", { class: "lim", x: W - R, y: y(lim) + 15, "text-anchor": "end" }, "Canary's one-day line"));
  const lines = S.crises.map((k) => svg("path", { class: "line", d: path(k.path_pct) }));
  const hot = svg("path", { class: "line on" }), dot = svg("circle", { class: "dot", r: 7 }); // the chosen crisis is drawn day by day
  c.append(...lines, hot, dot);
  let frame, now = 0, first = true;
  const at = (k, t) => { // everything as it stood t days in
    const v = k.path_pct, i = Math.floor(t), y1 = i + 1 < v.length ? v[i] + (v[i + 1] - v[i]) * (t - i) : v[i];
    hot.setAttribute("d", path(v.slice(0, i + 1)) + `L${x(t).toFixed(1)} ${y(y1).toFixed(1)}`);
    dot.setAttribute("cx", x(t)); dot.setAttribute("cy", y(y1));
    $("crisis-value").firstChild.textContent = `${crore(S.nav_inr * (1 + y1 / 100), 0)} left`;
    $("crisis-value").lastChild.textContent = `Day ${i}, ${y1 < 0 ? "down" : "up"} ${Math.abs(y1).toFixed(1)}%`;
  };
  $("crisis-value").append("", el("small"));
  const choose = (n, move = true) => { // play one crisis from its first day
    now = n;
    const k = S.crises[n], low = Math.min(...k.path_pct), end = k.path_pct.length - 1;
    cancelAnimationFrame(frame);
    $("crisis-text").textContent = `${k.crisis}: down ${crore(k.worst_loss, 0)} at the lowest point, after ${k.path_pct.indexOf(low)} trading days. The worst single day lost ${crore(k.worst_day_loss, 1)}, `
      + `${(k.worst_day_loss / S.var_99).toFixed(1)} times Canary's one-day line on ${day(S.as_of)}.`;
    if (!move || still.matches) return at(k, end); // all at once
    const t0 = performance.now(), long = 1200 + end * 12; // longer crises take a little longer
    const step = (t) => { const p = Math.min(Math.max((t - t0) / long, 0), 1); at(k, p * end); if (p < 1) frame = requestAnimationFrame(step); };
    frame = requestAnimationFrame(step);
  };
  $("replay").addEventListener("click", () => choose(now));
  new IntersectionObserver(([e], o) => { if (e.isIntersecting) { o.disconnect(); if (first) choose(now); } }, { threshold: 0.4 }).observe(c); // plays when you arrive
  S.crises.forEach((k, n) => { // the list, ordinary radio buttons again
    const input = el("input", { type: "radio", name: "crisis", checked: n === 0 });
    input.addEventListener("change", () => { first = false; choose(n); });
    const cut = k.crisis.lastIndexOf(" ");
    $("crisis-list").append(el("label", {}, input, el("span", {}, el("b", {}, k.crisis.slice(0, cut)), el("i", {}, k.crisis.slice(cut + 1)), el("em", {}, `−${(100 * k.worst_loss / S.nav_inr).toFixed(1)}%`))));
  });
  choose(0, false);
}

/* ---------- shocks ---------- */
const SLIDERS = [ // key, label, range, step, unit, size of one unit in the formula
  ["nifty", "Nifty 50", 40, 1, "%", 0.01], ["sp500", "S&P 500", 40, 1, "%", 0.01], ["usdinr", "Dollar against the rupee", 20, 1, "%", 0.01],
  ["us10y_bp", "US 10-year yield", 300, 25, " bp", 1], ["gsec", "Indian government bond price", 20, 1, "%", 0.01],
];
const signed = (v, unit = "") => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v) + unit; // +5% or −5%
function shocks(S) {
  const inputs = {};
  const groups = [["Indian shares", "India stocks", "india_eq_inr"], ["American shares", "US stocks", "us_eq_inr"], ["Indian government bonds", "India bond", "gsec_inr"], ["American government bonds", "US 10-year", "ust_inr"]];
  for (const g of groups) { // one block of squares per type of holding, each square 1% of the fund
    const own = Math.round(100 * S.sensitivities[g[2]] / S.nav_inr), val = el("span"), box = el("div", { ariaHidden: "true" });
    for (let i = 0; i < own + 25; i++) box.append(el("i", { className: i < own ? "" : "none" })); // 25 spare places for gains
    $("tiles").append(el("div", {}, el("p", {}, el("span", {}, g[0]), val), box));
    g.push(own, val, [...box.children]);
  }
  const update = () => { // recompute everything from the sliders
    const move = {};
    for (const [key, , max, , unit, size] of SLIDERS) {
      const { input, out } = inputs[key], v = Number(input.value);
      move[key] = v * size;
      out.textContent = signed(v, unit);
      input.setAttribute("aria-valuetext", signed(v, unit) || "0");
      input.style.setProperty("--a", `${50 + Math.min(v, 0) / max * 50}%`); // the filled part runs from the middle
      input.style.setProperty("--b", `${50 + Math.max(v, 0) / max * 50}%`);
    }
    const p = pnl(S.sensitivities, move), t = p.Total;
    const flat = Math.abs(t) < 5e4; // rounds to zero
    $("total").textContent = flat ? "No change" : `${t < 0 ? "Lose" : "Gain"} ${crore(t, 1)}`;
    $("total").className = flat ? "" : t < 0 ? "down" : "up";
    $("times").textContent = flat ? "Move a slider, or pick a ready-made shock." : `${(100 * Math.abs(t) / S.nav_inr).toFixed(1)}% of the fund, or ${(Math.abs(t) / S.var_99).toFixed(1)} times Canary's one-day line of ${crore(S.var_99)} on ${day(S.as_of)}.`;
    for (const [, k, , own, val, tiles] of groups) {
      const change = Math.round(100 * p[k] / S.nav_inr), edge = own + change; // squares lost or gained
      tiles.forEach((t, i) => {
        t.className = i < own ? (i >= edge ? "lost" : "") : i < edge ? "extra" : "none";
        t.style.setProperty("--k", i < own ? own - i : i - own); // the ones at the end go first
      });
      val.textContent = Math.abs(p[k]) < 5e4 ? "no change" : `${p[k] < 0 ? "−" : "+"}${crore(p[k], 1)}`;
      val.className = Math.abs(p[k]) < 5e4 ? "" : p[k] < 0 ? "down" : "up";
    }
    document.querySelectorAll("#presets button").forEach((b) => b.setAttribute("aria-pressed", String(SLIDERS.every(([key, , , , , size]) => Math.abs((b.move[key] ?? 0) - Number(inputs[key].input.value) * size) < 1e-9))));
  };
  for (const [key, label, max, step] of SLIDERS) {
    const input = el("input", { type: "range", min: -max, max, step, id: "s-" + key });
    input.value = 0;
    const out = el("output", { htmlFor: input.id });
    inputs[key] = { input, out };
    input.addEventListener("input", update);
    $("sliders").append(el("div", {}, el("label", { htmlFor: input.id }, label), out, input));
  }
  for (const [name, move] of [...Object.entries(SCENARIOS), ["Back to zero", {}]]) { // ready-made shocks
    const b = el("button", { type: "button", className: "btn" }, name);
    b.move = move;
    b.addEventListener("click", () => {
      for (const [key, , , , , size] of SLIDERS) inputs[key].input.value = Math.round((move[key] ?? 0) / size);
      update();
    });
    $("presets").append(b);
  }
  $("presets").children[0].click(); // open on a worked example
}

/* ---------- start ---------- */
header(); word(); run();
const fail = (id, text) => (e) => { console.error(e); $(id).textContent = text; }; // say what is missing, keep the rest working
latest().catch(fail("entry", "The latest forecast could not be loaded. Reload the page to try again."));
live().catch(fail("live", "The live record could not be loaded from GitHub."));
json("results/days.json").then((d) => { D = d; build(); wireBook(); show(method); results(); ticks(); reveal($("rows").closest("table")); tape(d); edges(d); story(d); game(d); run(); }).catch(fail("readout", "The record could not be loaded. Reload the page to try again."));
json("results/stress.json").then((s) => { crises(s); shocks(s); }).catch(fail("crisis-text", "The crisis results could not be loaded. Reload the page to try again."));
