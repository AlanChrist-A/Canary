// The moving parts: scroll helpers, the big name, the tape, the borders, the dot story, the game. No library.
import { $, el, svg, day, crore, still } from "./tools.js";

const LAKH100 = 100; // days.json stores rupees in units of 1 lakh, and 100 of those make 1 crore
const clamp = (v, a = 0, b = 1) => Math.min(Math.max(v, a), b); // keep v between a and b
const smooth = (t) => t * t * (3 - 2 * t); // gentle start and end
const mix = (a, b, t) => a + (b - a) * t; // somewhere between a and b
const cr = (v) => (v / LAKH100).toFixed(2); // 312 -> "3.12"

/* ---------- one scroll listener for the whole page ---------- */
const jobs = []; // functions to run when the page moves
let queued = false; // is a run already waiting?
export function run() { queued = false; for (const f of jobs) f(); } // do all of them once
function ask() { if (!queued) { queued = true; requestAnimationFrame(run); } } // at most once per frame
addEventListener("scroll", ask, { passive: true });
addEventListener("resize", ask);

export function reveal(node) { // draw something in the first time it is seen
  if (still.matches) return; // less movement: leave it as it is
  node.classList.add("wipe");
  new IntersectionObserver(([e], o) => { if (e.isIntersecting) { node.classList.add("seen"); o.disconnect(); } }, { threshold: 0.3 }).observe(node);
}

function screen2d(canvas) { // match the canvas to its size on screen, sharp on every display
  const k = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * k; canvas.height = h * k;
  const g = canvas.getContext("2d");
  g.setTransform(k, 0, 0, k, 0, 0);
  g.font = '500 15px "Anek Latin", sans-serif';
  return { g, w, h, k };
}
function say(g, text, x, y) { // words with a dark outline, readable on top of bars
  g.strokeStyle = "#07080d"; g.lineWidth = 5; g.lineJoin = "round"; g.strokeText(text, x, y); g.fillText(text, x, y);
}

/* ---------- header: a small price line under each link ---------- */
export function header() {
  const links = [...$("nav").children];
  const wiggle = [5, 2, 6, 3, 7, 1, 4, 2]; // heights of the little line
  document.fonts.ready.then(() => { // widths are final once the font is here
    for (const a of links) {
      const w = a.clientWidth - 22, s = svg("svg", { "aria-hidden": "true" });
      s.append(svg("path", { pathLength: 1, d: "M" + wiggle.map((y, i) => `${(i / 7 * w).toFixed(1)} ${y}`).join("L") }));
      a.append(s);
    }
  });
  const parts = links.map((a) => document.querySelector(a.hash));
  let now = -1; // the part being read
  jobs.push(() => {
    document.documentElement.classList.toggle("past", scrollY > innerHeight * 0.6); // the big name has left
    const i = parts.findLastIndex((p) => p.getBoundingClientRect().top < innerHeight * 0.45);
    if (i === now) return;
    links[now]?.removeAttribute("aria-current");
    links[i]?.setAttribute("aria-current", "true");
    now = i;
    if (i >= 0) $("nav").scrollTo({ left: links[i].offsetLeft - 60, behavior: still.matches ? "auto" : "smooth" }); // keeps it visible on a phone
  });
}

/* ---------- the big name: letters stretch like bars near the pointer ---------- */
export function word() {
  const h = $("word"), letters = [...h.children], size = letters.map(() => 1), goal = size.slice();
  jobs.push(() => { const y = scrollY; if (y < innerHeight && !still.matches) $("photo").style.transform = `scale(${1 + y / innerHeight * 0.12})`; }); // the chart comes closer
  if (still.matches || !matchMedia("(hover: hover) and (pointer: fine)").matches) return; // needs a real pointer
  let frame = 0;
  const step = () => { // move a little towards the goal every frame
    frame = 0;
    let busy = false;
    letters.forEach((l, i) => {
      size[i] = mix(size[i], goal[i], 0.14);
      if (Math.abs(size[i] - goal[i]) > 0.002) busy = true;
      l.style.transform = `scaleY(${size[i].toFixed(3)})`;
    });
    if (busy) frame = requestAnimationFrame(step);
  };
  const wake = () => { frame ||= requestAnimationFrame(step); };
  h.addEventListener("pointermove", (e) => {
    const x = e.clientX, unit = h.clientWidth / 6;
    letters.forEach((l, i) => { const d = (x - unit * (i + 0.5)) / unit; goal[i] = 1 + 0.2 * Math.exp(-d * d); }); // the closest letter grows most
    wake();
  });
  h.addEventListener("pointerleave", () => { goal.fill(1); wake(); });
}

/* ---------- the tape: the last trading days, moved by scrolling ---------- */
export function tape(D) {
  const n = D.dates.length, box = $("tape");
  for (let i = n - 1; i > n - 41; i--) { // newest first
    const l = D.loss[i], b = el("b", { className: l > 0 ? "loss" : "" }, `${l > 0 ? "−" : "+"}₹${cr(Math.abs(l))} cr`);
    box.append(el("span", {}, day(D.dates[i], { day: "numeric", month: "short" }) + " ", b));
  }
  jobs.push(() => { if (scrollY < innerHeight * 1.2 && !still.matches) box.style.transform = `translateX(${-scrollY * 0.9}px)`; });
}

/* ---------- moving borders between two parts of the page ---------- */
export function edges(D) {
  const from = ["2020-02-20", "2016-10-20", "2024-05-20", "2022-01-03", "2025-03-20"]; // five real stretches of days
  document.querySelectorAll("[data-edge]").forEach((part, k) => {
    const s = svg("svg", { class: "edge", "aria-hidden": "true" }), land = svg("path", { class: "land" }), wire = svg("path", { class: "wire", pathLength: 1 });
    s.append(land, wire);
    part.prepend(s);
    const start = D.dates.findIndex((d) => d >= from[k]), loss = D.loss.slice(start, start + 46), top = Math.max(...loss.map(Math.abs));
    const dark = part.classList.contains("dark"), yellow = part.classList.contains("play");
    land.style.fill = dark ? "#07080d" : getComputedStyle(part).backgroundColor; // same colour as the part it belongs to
    if (yellow) wire.style.setProperty("--wire", "#f3f5fa"); // yellow on yellow would not show
    let was = -1;
    jobs.push(() => {
      const r = part.getBoundingClientRect(), p = still.matches ? 0.6 : clamp((innerHeight - r.top + 80) / (innerHeight * 0.95)); // 0 when it appears below, 1 near the top
      if (r.top > innerHeight + 300 || r.top < -300 || (p === was && s.clientWidth === s.w)) return; // off screen or unchanged
      was = p; s.w = s.clientWidth;
      const w = s.clientWidth, h = s.clientHeight, a = mix(0.95, 0.16, smooth(p)); // rough at first, calm when it settles
      const pts = loss.map((l, i) => `${(i / 45 * w).toFixed(1)} ${(h - h * a * (0.5 + 0.48 * l / top * Math.sin(1.2 + i * 0.05 + p * 2.4))).toFixed(1)}`);
      land.setAttribute("d", `M0 ${h + 1}L${pts.join("L")}L${w} ${h + 1}Z`);
      wire.setAttribute("d", "M" + pts.join("L"));
      wire.style.strokeDashoffset = still.matches ? 0 : 1 - clamp(p * 1.5); // the line draws itself while you scroll
    });
  });
}

/* ---------- the story: 3,607 dots, five pictures ---------- */
const HOLD = [["Indian shares", 0.5], ["American shares", 0.25], ["Indian government bonds", 0.15], ["American government bonds", 0.1]]; // starting weights, config/universe.toml
export function story(D) {
  const c = $("stage"), N = D.dates.length, lim = D.var.M4, broke = new Set(D.breach.M4), steps = [...document.querySelectorAll(".step")];
  $("step-broke").textContent = `On ${broke.size} of ${N.toLocaleString("en-IN")} days the loss went through the line. We call that a break. About ${Math.round(N / 100)} were expected.`;
  let g, w, h, k, box, P, bins, seen = -1, at = 0, frame = 0; // canvas, chart area, positions, last drawn moment
  const isBreak = Uint8Array.from(D.dates, (_, i) => broke.has(i)); // 1 for a broken day
  let pic, ink, ox, oy, px, py; // the picture of dots, its pixels, its corner, one dot's place
  const size = () => {
    ({ g, w, h, k } = screen2d(c));
    const wide = w > 896, side = Math.max(20, (w - 74 * 17) / 2); // same margins as the text
    box = wide ? { l: side + 440, r: w - side, t: h * 0.2, b: h * 0.86 } : { l: 18, r: w - 18, t: h * 0.13, b: h * 0.56 };
    const W = box.r - box.l, H = box.b - box.t, zero = box.t + H * 0.5, X = (i) => box.l + i / (N - 1) * W, Y = (v) => zero + v / 1400 * H * 0.5; // 14 crore each way
    P = [0, 1, 2].map(() => new Float32Array(N * 2)); // fund, timeline, pile
    const row = H / 4, tall = Math.max(1, Math.round(Math.sqrt(N * 0.5 * row * 0.42 / W))); // how many dots high each bar is
    const cell = W / Math.ceil(N * 0.5 / tall); // the biggest holding fills the width
    let i = 0;
    box.rows = HOLD.map(([name, share], k) => {
      const n = k === 3 ? N - i : Math.round(N * share);
      for (let j = 0; j < n; j++, i++) { P[0][2 * i] = box.l + Math.floor(j / tall) * cell; P[0][2 * i + 1] = box.t + row * k + row * 0.42 + (j % tall) * cell; }
      return [`${name}, ${Math.round(share * 100)}%`, box.t + row * k + row * 0.42 - 12];
    });
    bins = {};
    const step = W / 54, per = Math.max(1, Math.floor(step / 4)), col = [];
    for (let j = 0; j < N; j++) { const b = clamp(Math.floor((D.loss[j] / lim[j] + 2.3) * 10), 0, 53); (bins[b] ??= []).push(j); }
    const up = Math.min(4.4, H * 0.95 / (Math.max(...Object.values(bins).map((a) => a.length)) / per));
    for (const [b, ids] of Object.entries(bins)) ids.forEach((j, k) => { P[2][2 * j] = box.l + b * step + (k % per + 0.5) * step / per; P[2][2 * j + 1] = box.b - Math.floor(k / per) * up - 2; });
    for (let j = 0; j < N; j++) { P[1][2 * j] = X(j); P[1][2 * j + 1] = Y(D.loss[j]); }
    ox = Math.floor(box.l - 6); oy = Math.floor(box.t - 34);
    pic = g.createImageData(Math.ceil((W + 14) * k), Math.ceil((H + 44) * k));
    ink = new Uint32Array(pic.data.buffer); // one number per pixel
    Object.assign(box, { X, Y, zero, W, cut: box.l + 33 * step }); // the limit is bin 33: (1 + 2.3) x 10
    seen = -1;
  };
  const label = (text, x, y, a, colour = "#b4bccd", align = "left") => { g.globalAlpha = a; g.fillStyle = colour; g.textAlign = align; g.fillText(text, x, y); };
  const draw = (s) => { // s runs from 0 to 4, one per step
    const part = (k) => smooth(clamp((s - k - 0.3) / 0.45)); // how far the move after step k has gone
    const toLine = clamp((s - 0.25) / 0.55), limit = part(1), red = part(2), toPile = clamp((s - 3.2) / 0.6);
    g.clearRect(0, 0, w, h);
    const sizeOf = 2.4, bar = 1 - part(0), chart = part(0) * (1 - smooth(clamp(toPile * 1.6)));
    const [A, B, C] = P; // the three pictures: fund, timeline, pile
    const place = (i) => { // where dot i is right now; early days leave first. The answer goes into px and py
      const late = i / N * 0.45, n = 2 * i;
      let a = (toLine - late) / 0.55, b = (toPile - late) / 0.55; // how far each move has gone
      if (b >= 1) { px = C[n]; py = C[n + 1]; return; } // already in the pile
      if (a <= 0) { px = A[n]; py = A[n + 1]; return; } // has not left yet
      px = B[n]; py = B[n + 1]; // on the timeline
      if (a < 1) { a = a * a * (3 - 2 * a); px = A[n] + (px - A[n]) * a; py = A[n + 1] + (py - A[n + 1]) * a - 104 * a * (1 - a); } // flying there in an arc
      if (b > 0) { b = b * b * (3 - 2 * b); px += (C[n] - px) * b; py += (C[n + 1] - py) * b; } // sliding to the pile
    };
    const dim = mix(0.95, 0.5, red) * 255 << 24, white = dim | 0xf0e4df, green = toLine > 0.4 ? dim | 0x91d94f : white; // colours as the screen stores them
    const side = Math.max(2, Math.round(sizeOf * k));
    const wide = pic.width;
    ink.fill(0);
    for (let i = 0; i < N; i++) { // all ordinary days go into one picture: far faster than 3,607 small drawings
      if (isBreak[i]) continue;
      place(i);
      const x = Math.round((px - ox) * k), y = Math.round((py - oy) * k), c = D.loss[i] > 0 ? white : green;
      if (x < 0 || y < 0 || x + side > wide || y + side > pic.height) continue; // outside the picture
      for (let q = 0; q < side; q++) for (let z = 0, at0 = (y + q) * wide + x; z < side; z++) ink[at0 + z] = c;
    }
    g.putImageData(pic, ox * k, oy * k); // replaces what was there, so it goes first
    for (const [text, y] of box.rows) if (bar > 0.02) label(text, box.l, y, bar, "#f3f5fa");
    if (chart > 0.02) { // zero line, years, scale
      g.globalAlpha = chart * 0.7; g.fillStyle = "#59627a"; g.fillRect(box.l, box.zero, box.W, 1);
      for (const y of [2013, 2016, 2020, 2024]) label(String(y), box.X(D.dates.findIndex((d) => d.startsWith(y))), box.b + 26, chart);
      label("made money", box.r, box.t - 8, chart, "#4fd991", "right"); label("lost money", box.r, box.b, chart, "#b4bccd", "right");
    }
    if (limit > 0 && toPile < 1) { // the yellow line, drawn from 2013 to today
      g.globalAlpha = 1 - clamp(toPile * 3); g.strokeStyle = "#ffd84a"; g.lineWidth = 2; g.beginPath();
      const end = Math.floor(limit * (N - 1));
      for (let i = 0; i <= end; i += 3) g.lineTo(box.X(i), box.Y(lim[i]));
      g.stroke();
    }
    g.globalAlpha = 1; g.fillStyle = red > 0 ? "#ff5160" : "#dfe4f0"; // breaks go last, on top
    const big = mix(sizeOf, 7, red);
    for (const i of broke) { place(i); g.fillRect(px - big / 2, py - big / 2, big, big); }
    if (toPile > 0.4) { // the limit, now upright
      const a = clamp((toPile - 0.4) / 0.5);
      g.globalAlpha = a; g.fillStyle = "#ffd84a"; g.fillRect(box.cut - 1, box.b - (box.b - box.t) * a, 2, (box.b - box.t) * a);
      label("Canary's line", box.cut - 8, box.t + 14, a, "#ffd84a", "right");
      label("good days", box.l, box.b + 26, a); label("bad days", box.r, box.b + 26, a, "#b4bccd", "right");
    }
    g.globalAlpha = 1;
  };
  const goal = () => { // which step is in the middle of the screen
    const m = innerHeight / 2, r = steps.map((e) => { const b = e.getBoundingClientRect(); return b.top + b.height / 2; });
    return clamp((m - r[0]) / (r[1] - r[0]), 0, 4);
  };
  const step = () => { // follow the scroll with a little weight
    frame = 0;
    const to = goal();
    at = still.matches ? Math.round(to) : mix(at, to, 0.16);
    if (Math.abs(at - to) < 0.002 && !still.matches) at = to;
    if (at !== seen) { draw(at); seen = at; }
    if (at !== to && !still.matches) frame = requestAnimationFrame(step);
  };
  size(); at = goal(); step();
  addEventListener("resize", () => { if (c.clientWidth !== w || Math.abs(c.clientHeight - h) > 90) { size(); step(); } }); // a phone's address bar does not count
  document.fonts.ready.then(() => { size(); step(); });
  jobs.push(() => { const r = c.getBoundingClientRect(); if (r.top < innerHeight && r.bottom > 0) frame ||= requestAnimationFrame(step); });
}

/* ---------- the game: draw your own limit ---------- */
export function game(D) {
  const c = $("game"), input = $("guess"), lim = D.var.M4;
  const years = [["2017", "a calm year"], ["2020", "the Covid crash"], ["2024", "one terrible day"]];
  let ids, top, g, w, h, shown = 0, frame = 0, ran = false; // days, scale, canvas, days revealed so far
  const Y = (v) => 34 + v / top * (h - 60), X = (k) => 14 + (k + 0.5) / ids.length * (w - 28); // zero is at the top, losses hang down
  const mine = () => Number(input.value) * LAKH100; // the visitor's line
  const count = (f) => ids.slice(0, Math.floor(shown)).filter(f).length;
  function paint() {
    g.clearRect(0, 0, w, h);
    const v = mine(), wid = Math.max(1.4, (w - 28) / ids.length * 0.55);
    g.fillStyle = "#59627a"; g.fillRect(14, 34, w - 28, 1);
    g.fillStyle = "#b4bccd"; g.textAlign = "left"; g.fillText("no loss", 14, 25); g.textAlign = "right"; g.fillText(`₹${(top / LAKH100).toFixed(0)} crore lost`, w - 14, h - 10);
    ids.slice(0, Math.ceil(shown)).forEach((i, k) => {
      const l = D.loss[i], grow = clamp(shown - k), bad = l > v;
      g.fillStyle = bad ? "#ff5160" : l > 0 ? "#aab4c8" : "#4fd991";
      const y = l > 0 ? Y(l) : 28; // a day with a gain is a small green tick
      g.fillRect(X(k) - wid / 2, 34, bad ? wid * 1.8 : wid, (y - 34) * grow);
    });
    if (ran && shown >= ids.length) { // Canary's own line, once the year is over
      g.strokeStyle = "#f3f5fa"; g.lineWidth = 1.5; g.setLineDash([4, 4]); g.beginPath();
      ids.forEach((i, k) => g.lineTo(X(k), Y(lim[i])));
      g.stroke(); g.setLineDash([]);
      g.fillStyle = "#f3f5fa"; g.textAlign = "left"; say(g, "Canary's line", 18, Y(lim[ids[0]]) + 24);
    }
    g.fillStyle = "#ffd84a"; g.fillRect(0, Y(v) - 1.5, w, 3); // the visitor's line and its handle
    g.beginPath(); g.arc(w / 2, Y(v), 11, 0, 7); g.fill();
    g.textAlign = "right"; say(g, "your line", w - 14, Y(v) + (Y(v) < 60 ? 22 : -10));
  }
  function tell() { // numbers and one plain sentence
    const v = mine(), over = ran && shown >= ids.length, b = count((i) => D.loss[i] > v), good = ids.length / 100;
    $("guess-out").textContent = `₹${Number(input.value).toFixed(1)} crore`;
    input.setAttribute("aria-valuetext", `${input.value} crore rupees`);
    $("you-broke").textContent = ran ? b : "–";
    $("canary-broke").textContent = ran ? count((i) => D.breach.M4.includes(i)) : "–";
    if (!over) { if (!ran) $("verdict").textContent = "Drag the line on the chart, or use the slider. Then run the year."; return; }
    const mean = ids.reduce((a, i) => a + lim[i], 0) / ids.length;
    $("verdict").textContent = (b > good * 2 ? `Too low. Your line broke ${b} times, so you were caught out again and again.`
      : b === 0 ? "Safe, but maybe too safe. It never broke, so you may have set aside more than you needed."
        : `Good line. It broke ${b} ${b === 1 ? "time" : "times"}, close to the target.`)
      + ` Canary moved its line every day, averaging ₹${cr(mean)} crore, and it never saw the future. Now drag yours and compare.`;
  }
  const both = () => { paint(); tell(); };
  function start() { // play the year, about four seconds
    cancelAnimationFrame(frame);
    ran = true; shown = still.matches ? ids.length : 0;
    $("verdict").textContent = "The year is running…";
    const t0 = performance.now(), long = 4200;
    const step = (t) => { shown = clamp((t - t0) / long) * ids.length; both(); if (shown < ids.length) frame = requestAnimationFrame(step); };
    if (still.matches) both(); else frame = requestAnimationFrame(step);
  }
  function pick(y) { // load one year, hidden again
    cancelAnimationFrame(frame);
    ids = D.dates.flatMap((d, i) => (d.startsWith(y) ? [i] : []));
    top = Math.max(...ids.map((i) => Math.max(D.loss[i], lim[i]))) * 1.08;
    input.max = (top / LAKH100).toFixed(1); input.min = 0.1; input.value = (top / LAKH100 * 0.45).toFixed(1);
    $("good-broke").textContent = Math.round(ids.length / 100);
    ran = false; shown = 0; both();
  }
  for (const [y, what] of years) {
    const r = el("input", { type: "radio", name: "game-year", value: y, checked: y === "2020" });
    r.addEventListener("change", () => pick(y));
    $("game-years").append(el("label", {}, r, el("span", {}, `${y}, ${what}`)));
  }
  input.addEventListener("input", both);
  $("run").addEventListener("click", start);
  const drag = (e) => { input.value = ((e.clientY - c.getBoundingClientRect().top - 34) / (h - 60) * top / LAKH100).toFixed(1); both(); }; // the line follows the finger
  c.addEventListener("pointerdown", (e) => { c.setPointerCapture(e.pointerId); drag(e); });
  c.addEventListener("pointermove", (e) => { if (c.hasPointerCapture(e.pointerId)) drag(e); });
  const fit = () => { ({ g, w, h } = screen2d(c)); };
  fit(); pick("2020");
  addEventListener("resize", () => { fit(); paint(); });
  document.fonts.ready.then(() => { fit(); paint(); });
}
