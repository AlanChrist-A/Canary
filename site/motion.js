// The moving parts: scroll helpers, the big name, the tape, the borders, the dot story, the game. No library.
import { $, el, svg, day, crore, still } from "./tools.js"; // small shared helpers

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
addEventListener("scroll", ask, { passive: true }); // ask again on every scroll
addEventListener("resize", ask); // and when the window changes size

export function reveal(node) { // draw something in the first time it is seen
  if (still.matches) return; // less movement: leave it as it is
  node.classList.add("wipe"); // hidden at first (see .wipe in style.css)
  // when 30% of it is visible, draw it in once and stop watching
  new IntersectionObserver(([e], o) => { if (e.isIntersecting) { node.classList.add("seen"); o.disconnect(); } }, { threshold: 0.3 }).observe(node);
}

function screen2d(canvas) { // match the canvas to its size on screen, sharp on every display
  // screen sharpness (at most 2) and the size on the page
  const k = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * k; canvas.height = h * k; // real pixels
  const g = canvas.getContext("2d"); // the drawing tool
  g.setTransform(k, 0, 0, k, 0, 0); // from here on, draw in page units
  g.font = '500 15px "Anek Latin", sans-serif'; // the font for words on the canvas
  return { g, w, h, k }; // hand everything back
}
function say(g, text, x, y) { // words with a dark outline, readable on top of bars
  // draw the outline first, then the words on top
  g.strokeStyle = "#07080d"; g.lineWidth = 5; g.lineJoin = "round"; g.strokeText(text, x, y); g.fillText(text, x, y);
}

/* ---------- header: a small price line under each link ---------- */
export function header() {
  const links = [...$("nav").children]; // all links in the menu
  const wiggle = [5, 2, 6, 3, 7, 1, 4, 2]; // heights of the little line
  document.fonts.ready.then(() => { // widths are final once the font is here
    for (const a of links) { // every link gets its own line
      const w = a.clientWidth - 22, s = svg("svg", { "aria-hidden": "true" }); // the width inside the link's padding
      // the eight heights, spread over that width
      s.append(svg("path", { pathLength: 1, d: "M" + wiggle.map((y, i) => `${(i / 7 * w).toFixed(1)} ${y}`).join("L") }));
      a.append(s); // put it under the link
    }
  });
  const parts = links.map((a) => document.querySelector(a.hash)); // the part of the page each link points to
  let now = -1; // the part being read
  jobs.push(() => { // on every scroll
    document.documentElement.classList.toggle("past", scrollY > innerHeight * 0.6); // the big name has left
    const i = parts.findLastIndex((p) => p.getBoundingClientRect().top < innerHeight * 0.45); // the last part whose top has passed the middle
    if (i === now) return; // still the same part: nothing to do
    links[now]?.removeAttribute("aria-current"); // unmark the old link
    links[i]?.setAttribute("aria-current", "true"); // mark the new one
    now = i; // remember it
    if (i >= 0) $("nav").scrollTo({ left: links[i].offsetLeft - 60, behavior: still.matches ? "auto" : "smooth" }); // keeps it visible on a phone
  });
}

/* ---------- the big name: letters stretch like bars near the pointer ---------- */
export function word() {
  // the letters, their current heights and the heights they move to
  const h = $("word"), letters = [...h.children], size = letters.map(() => 1), goal = size.slice();
  jobs.push(() => { const y = scrollY; if (y < innerHeight && !still.matches) $("photo").style.transform = `scale(${1 + y / innerHeight * 0.12})`; }); // the chart comes closer
  if (still.matches || !matchMedia("(hover: hover) and (pointer: fine)").matches) return; // needs a real pointer
  let frame = 0; // the running animation, 0 when none
  const step = () => { // move a little towards the goal every frame
    frame = 0; // this frame has arrived
    let busy = false; // is any letter still moving?
    letters.forEach((l, i) => { // for each letter
      size[i] = mix(size[i], goal[i], 0.14); // go 14% of the way
      if (Math.abs(size[i] - goal[i]) > 0.002) busy = true; // not there yet
      l.style.transform = `scaleY(${size[i].toFixed(3)})`; // stretch the letter
    });
    if (busy) frame = requestAnimationFrame(step); // keep going until all are still
  };
  const wake = () => { frame ||= requestAnimationFrame(step); }; // start only if not already running
  h.addEventListener("pointermove", (e) => { // the mouse moves over the name
    const x = e.clientX, unit = h.clientWidth / 6; // mouse position, and the width of one letter
    letters.forEach((l, i) => { const d = (x - unit * (i + 0.5)) / unit; goal[i] = 1 + 0.2 * Math.exp(-d * d); }); // the closest letter grows most
    wake(); // start moving
  });
  h.addEventListener("pointerleave", () => { goal.fill(1); wake(); }); // mouse gone: back to normal height
}

/* ---------- the tape: the last trading days, moved by scrolling ---------- */
export function tape(D) {
  const n = D.dates.length, box = $("tape"); // number of days, and the strip
  for (let i = n - 1; i > n - 41; i--) { // newest first
    // the loss, written as "-₹1.20 cr" in red or "+₹0.80 cr" in green
    const l = D.loss[i], b = el("b", { className: l > 0 ? "loss" : "" }, `${l > 0 ? "−" : "+"}₹${cr(Math.abs(l))} cr`);
    box.append(el("span", {}, day(D.dates[i], { day: "numeric", month: "short" }) + " ", b)); // the date, then the amount
  }
  // slide it left as the page scrolls down
  jobs.push(() => { if (scrollY < innerHeight * 1.2 && !still.matches) box.style.transform = `translateX(${-scrollY * 0.9}px)`; });
}

/* ---------- moving borders between two parts of the page ---------- */
export function edges(D) {
  const from = ["2020-02-20", "2016-10-20", "2024-05-20", "2022-01-03", "2025-03-20"]; // five real stretches of days
  document.querySelectorAll("[data-edge]").forEach((part, k) => { // every part marked data-edge in index.html
    // the shape and the line on top of it
    const s = svg("svg", { class: "edge", "aria-hidden": "true" }), land = svg("path", { class: "land" }), wire = svg("path", { class: "wire", pathLength: 1 });
    s.append(land, wire); // put both in the drawing
    part.prepend(s); // and the drawing in the part
    // 46 days of losses and the biggest of them
    const start = D.dates.findIndex((d) => d >= from[k]), loss = D.loss.slice(start, start + 46), top = Math.max(...loss.map(Math.abs));
    const dark = part.classList.contains("dark"), yellow = part.classList.contains("play"); // the kind of part it belongs to
    land.style.fill = dark ? "#07080d" : getComputedStyle(part).backgroundColor; // same colour as the part it belongs to
    if (yellow) wire.style.setProperty("--wire", "#f3f5fa"); // yellow on yellow would not show
    let was = -1; // progress at the last drawing
    jobs.push(() => { // on every scroll
      const r = part.getBoundingClientRect(), p = still.matches ? 0.6 : clamp((innerHeight - r.top + 80) / (innerHeight * 0.95)); // 0 when it appears below, 1 near the top
      if (r.top > innerHeight + 300 || r.top < -300 || (p === was && s.clientWidth === s.w)) return; // off screen or unchanged
      was = p; s.w = s.clientWidth; // remember this drawing
      // size, and how wild the line is now
      const w = s.clientWidth, h = s.clientHeight, a = mix(0.95, 0.16, smooth(p)); // rough at first, calm when it settles
      // 46 points, their heights from the losses, slowly swaying
      const pts = loss.map((l, i) => `${(i / 45 * w).toFixed(1)} ${(h - h * a * (0.5 + 0.48 * l / top * Math.sin(1.2 + i * 0.05 + p * 2.4))).toFixed(1)}`);
      land.setAttribute("d", `M0 ${h + 1}L${pts.join("L")}L${w} ${h + 1}Z`); // close the shape at the bottom and fill it
      wire.setAttribute("d", "M" + pts.join("L")); // the line follows the same points
      wire.style.strokeDashoffset = still.matches ? 0 : 1 - clamp(p * 1.5); // the line draws itself while you scroll
    });
  });
}

/* ---------- the story: 3,607 dots, five pictures ---------- */
const HOLD = [["Indian shares", 0.5], ["American shares", 0.25], ["Indian government bonds", 0.15], ["American government bonds", 0.1]]; // starting weights, config/universe.toml
export function story(D) {
  // canvas, number of days, limits, broken days, and the text blocks
  const c = $("stage"), N = D.dates.length, lim = D.var.M4, broke = new Set(D.breach.M4), steps = [...document.querySelectorAll(".step")];
  // put the real numbers in the text
  $("step-broke").textContent = `On ${broke.size} of ${N.toLocaleString("en-IN")} days the loss went through the line. We call that a break. About ${Math.round(N / 100)} were expected.`;
  let g, w, h, k, box, P, bins, seen = -1, at = 0, frame = 0; // canvas, chart area, positions, last drawn moment
  const isBreak = Uint8Array.from(D.dates, (_, i) => broke.has(i)); // 1 for a broken day
  let pic, ink, ox, oy, px, py; // the picture of dots, its pixels, its corner, one dot's place
  const size = () => { // work out every position; runs again when the window changes
    ({ g, w, h, k } = screen2d(c)); // fit the canvas
    const wide = w > 896, side = Math.max(20, (w - 74 * 17) / 2); // same margins as the text // is there room for text beside the chart?
    // the chart area: beside the text, or above it on a phone
    box = wide ? { l: side + 440, r: w - side, t: h * 0.2, b: h * 0.86 } : { l: 18, r: w - 18, t: h * 0.13, b: h * 0.56 };
    // chart size, the zero line, and day -> x, loss -> y
    const W = box.r - box.l, H = box.b - box.t, zero = box.t + H * 0.5, X = (i) => box.l + i / (N - 1) * W, Y = (v) => zero + v / 1400 * H * 0.5; // 14 crore each way
    P = [0, 1, 2].map(() => new Float32Array(N * 2)); // fund, timeline, pile
    const row = H / 4, tall = Math.max(1, Math.round(Math.sqrt(N * 0.5 * row * 0.42 / W))); // how many dots high each bar is
    const cell = W / Math.ceil(N * 0.5 / tall); // the biggest holding fills the width
    let i = 0;
    box.rows = HOLD.map(([name, share], k) => { // the first picture: one bar of dots per holding
      const n = k === 3 ? N - i : Math.round(N * share); // how many dots this holding gets
      // place each dot, column by column
      for (let j = 0; j < n; j++, i++) { P[0][2 * i] = box.l + Math.floor(j / tall) * cell; P[0][2 * i + 1] = box.t + row * k + row * 0.42 + (j % tall) * cell; }
      return [`${name}, ${Math.round(share * 100)}%`, box.t + row * k + row * 0.42 - 12]; // the bar's label and its height
    });
    bins = {}; // for the pile: slot number -> its days
    const step = W / 54, per = Math.max(1, Math.floor(step / 4)), col = []; // slot width and how many dots fit side by side
    // sort days into 54 slots by loss divided by limit
    for (let j = 0; j < N; j++) { const b = clamp(Math.floor((D.loss[j] / lim[j] + 2.3) * 10), 0, 53); (bins[b] ??= []).push(j); }
    // dot spacing, squeezed so the tallest pile fits
    const up = Math.min(4.4, H * 0.95 / (Math.max(...Object.values(bins).map((a) => a.length)) / per));
    // the third picture: stack each slot from the bottom up
    for (const [b, ids] of Object.entries(bins)) ids.forEach((j, k) => { P[2][2 * j] = box.l + b * step + (k % per + 0.5) * step / per; P[2][2 * j + 1] = box.b - Math.floor(k / per) * up - 2; });
    for (let j = 0; j < N; j++) { P[1][2 * j] = X(j); P[1][2 * j + 1] = Y(D.loss[j]); } // the second picture: date to the right, loss downwards
    ox = Math.floor(box.l - 6); oy = Math.floor(box.t - 34); // the corner of the picture of dots
    pic = g.createImageData(Math.ceil((W + 14) * k), Math.ceil((H + 44) * k)); // an empty picture big enough for all dots
    ink = new Uint32Array(pic.data.buffer); // one number per pixel
    Object.assign(box, { X, Y, zero, W, cut: box.l + 33 * step }); // the limit is bin 33: (1 + 2.3) x 10 // keep these for drawing
    seen = -1; // forces a new drawing
  };
  // write a word with a see-through level and a colour
  const label = (text, x, y, a, colour = "#b4bccd", align = "left") => { g.globalAlpha = a; g.fillStyle = colour; g.textAlign = align; g.fillText(text, x, y); };
  const draw = (s) => { // s runs from 0 to 4, one per step
    const part = (k) => smooth(clamp((s - k - 0.3) / 0.45)); // how far the move after step k has gone
    // progress of: timeline, yellow line, red dots, pile
    const toLine = clamp((s - 0.25) / 0.55), limit = part(1), red = part(2), toPile = clamp((s - 3.2) / 0.6);
    g.clearRect(0, 0, w, h); // wipe the canvas
    // dot size, and how visible the bars and the chart are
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
    const side = Math.max(2, Math.round(sizeOf * k)); // dot width in real pixels
    const wide = pic.width; // picture width
    ink.fill(0); // empty the picture
    for (let i = 0; i < N; i++) { // all ordinary days go into one picture: far faster than 3,607 small drawings
      if (isBreak[i]) continue; // broken days are drawn later
      place(i); // find its place
      // its pixel, and its colour: white for a loss, green for a gain
      const x = Math.round((px - ox) * k), y = Math.round((py - oy) * k), c = D.loss[i] > 0 ? white : green;
      if (x < 0 || y < 0 || x + side > wide || y + side > pic.height) continue; // outside the picture
      for (let q = 0; q < side; q++) for (let z = 0, at0 = (y + q) * wide + x; z < side; z++) ink[at0 + z] = c; // fill a small square of pixels
    }
    g.putImageData(pic, ox * k, oy * k); // replaces what was there, so it goes first
    for (const [text, y] of box.rows) if (bar > 0.02) label(text, box.l, y, bar, "#f3f5fa"); // names of the holdings
    if (chart > 0.02) { // zero line, years, scale
      g.globalAlpha = chart * 0.7; g.fillStyle = "#59627a"; g.fillRect(box.l, box.zero, box.W, 1); // the zero line
      // a few years below
      for (const y of [2013, 2016, 2020, 2024]) label(String(y), box.X(D.dates.findIndex((d) => d.startsWith(y))), box.b + 26, chart);
      // what up and down mean
      label("made money", box.r, box.t - 8, chart, "#4fd991", "right"); label("lost money", box.r, box.b, chart, "#b4bccd", "right");
    }
    if (limit > 0 && toPile < 1) { // the yellow line, drawn from 2013 to today
      // get the yellow pen ready, fading as the pile forms
      g.globalAlpha = 1 - clamp(toPile * 3); g.strokeStyle = "#ffd84a"; g.lineWidth = 2; g.beginPath();
      const end = Math.floor(limit * (N - 1)); // how far the line has come
      for (let i = 0; i <= end; i += 3) g.lineTo(box.X(i), box.Y(lim[i])); // every third day is smooth enough
      g.stroke(); // draw it
    }
    g.globalAlpha = 1; g.fillStyle = red > 0 ? "#ff5160" : "#dfe4f0"; // breaks go last, on top
    const big = mix(sizeOf, 7, red); // red dots grow from 2.4 to 7
    for (const i of broke) { place(i); g.fillRect(px - big / 2, py - big / 2, big, big); } // one square per broken day
    if (toPile > 0.4) { // the limit, now upright
      const a = clamp((toPile - 0.4) / 0.5); // how far it has grown
      g.globalAlpha = a; g.fillStyle = "#ffd84a"; g.fillRect(box.cut - 1, box.b - (box.b - box.t) * a, 2, (box.b - box.t) * a); // the upright line
      label("Canary's line", box.cut - 8, box.t + 14, a, "#ffd84a", "right"); // its name
      label("good days", box.l, box.b + 26, a); label("bad days", box.r, box.b + 26, a, "#b4bccd", "right"); // what left and right mean
    }
    g.globalAlpha = 1; // back to solid for the next drawing
  };
  const goal = () => { // which step is in the middle of the screen
    // the middle of the screen and of each text block
    const m = innerHeight / 2, r = steps.map((e) => { const b = e.getBoundingClientRect(); return b.top + b.height / 2; });
    return clamp((m - r[0]) / (r[1] - r[0]), 0, 4); // 0 at the first block, 4 at the last
  };
  const step = () => { // follow the scroll with a little weight
    frame = 0; // this frame has arrived
    const to = goal(); // where the scroll says we should be
    at = still.matches ? Math.round(to) : mix(at, to, 0.16); // go 16% of the way, or jump when less movement is wanted
    if (Math.abs(at - to) < 0.002 && !still.matches) at = to; // close enough: stop exactly there
    if (at !== seen) { draw(at); seen = at; } // draw only if something changed
    if (at !== to && !still.matches) frame = requestAnimationFrame(step); // go on until we are there
  };
  size(); at = goal(); step(); // first drawing
  addEventListener("resize", () => { if (c.clientWidth !== w || Math.abs(c.clientHeight - h) > 90) { size(); step(); } }); // a phone's address bar does not count
  document.fonts.ready.then(() => { size(); step(); }); // again once the font has loaded
  // on scroll, animate only while it is on screen
  jobs.push(() => { const r = c.getBoundingClientRect(); if (r.top < innerHeight && r.bottom > 0) frame ||= requestAnimationFrame(step); });
}

/* ---------- the game: draw your own limit ---------- */
export function game(D) {
  const c = $("game"), input = $("guess"), lim = D.var.M4; // canvas, slider, and Canary's own limits
  const years = [["2017", "a calm year"], ["2020", "the Covid crash"], ["2024", "one terrible day"]]; // the three years to choose from
  let ids, top, g, w, h, shown = 0, frame = 0, ran = false; // days, scale, canvas, days revealed so far
  const Y = (v) => 34 + v / top * (h - 60), X = (k) => 14 + (k + 0.5) / ids.length * (w - 28); // zero is at the top, losses hang down
  const mine = () => Number(input.value) * LAKH100; // the visitor's line
  const count = (f) => ids.slice(0, Math.floor(shown)).filter(f).length; // how many of the revealed days match a test
  function paint() { // draw the whole game
    g.clearRect(0, 0, w, h); // wipe the canvas
    const v = mine(), wid = Math.max(1.4, (w - 28) / ids.length * 0.55); // the visitor's line and the width of a bar
    g.fillStyle = "#59627a"; g.fillRect(14, 34, w - 28, 1); // the "no loss" line at the top
    // labels for the top and the bottom
    g.fillStyle = "#b4bccd"; g.textAlign = "left"; g.fillText("no loss", 14, 25); g.textAlign = "right"; g.fillText(`₹${(top / LAKH100).toFixed(0)} crore lost`, w - 14, h - 10);
    ids.slice(0, Math.ceil(shown)).forEach((i, k) => { // one bar per revealed day
      const l = D.loss[i], grow = clamp(shown - k), bad = l > v; // its loss, how far it has grown, and whether it breaks the line
      g.fillStyle = bad ? "#ff5160" : l > 0 ? "#aab4c8" : "#4fd991"; // red: broke, grey: a loss, green: a gain
      const y = l > 0 ? Y(l) : 28; // a day with a gain is a small green tick
      g.fillRect(X(k) - wid / 2, 34, bad ? wid * 1.8 : wid, (y - 34) * grow); // draw the bar downwards
    });
    if (ran && shown >= ids.length) { // Canary's own line, once the year is over
      g.strokeStyle = "#f3f5fa"; g.lineWidth = 1.5; g.setLineDash([4, 4]); g.beginPath(); // a thin dashed white pen
      ids.forEach((i, k) => g.lineTo(X(k), Y(lim[i]))); // one point per day
      g.stroke(); g.setLineDash([]); // draw it, then back to solid lines
      g.fillStyle = "#f3f5fa"; g.textAlign = "left"; say(g, "Canary's line", 18, Y(lim[ids[0]]) + 24); // its name
    }
    g.fillStyle = "#ffd84a"; g.fillRect(0, Y(v) - 1.5, w, 3); // the visitor's line and its handle
    g.beginPath(); g.arc(w / 2, Y(v), 11, 0, 7); g.fill(); // the round handle in the middle
    g.textAlign = "right"; say(g, "your line", w - 14, Y(v) + (Y(v) < 60 ? 22 : -10)); // its name, kept inside the canvas
  }
  function tell() { // numbers and one plain sentence
    // the line, is the year over?, breaks so far, and the target
    const v = mine(), over = ran && shown >= ids.length, b = count((i) => D.loss[i] > v), good = ids.length / 100;
    $("guess-out").textContent = `₹${Number(input.value).toFixed(1)} crore`; // the number beside the slider
    input.setAttribute("aria-valuetext", `${input.value} crore rupees`); // the same for screen readers
    $("you-broke").textContent = ran ? b : "–"; // the visitor's breaks
    $("canary-broke").textContent = ran ? count((i) => D.breach.M4.includes(i)) : "–"; // Canary's breaks on the same days
    // not over yet: only the instruction
    if (!over) { if (!ran) $("verdict").textContent = "Drag the line on the chart, or use the slider. Then run the year."; return; }
    const mean = ids.reduce((a, i) => a + lim[i], 0) / ids.length; // Canary's average limit that year
    // more than twice the target
    $("verdict").textContent = (b > good * 2 ? `Too low. Your line broke ${b} times, so you were caught out again and again.`
      : b === 0 ? "Safe, but maybe too safe. It never broke, so you may have set aside more than you needed." // no breaks at all
        : `Good line. It broke ${b} ${b === 1 ? "time" : "times"}, close to the target.`) // close to the target
      // and always how Canary did it
      + ` Canary moved its line every day, averaging ₹${cr(mean)} crore, and it never saw the future. Now drag yours and compare.`;
  }
  const both = () => { paint(); tell(); }; // redraw and rewrite together
  function start() { // play the year, about four seconds
    cancelAnimationFrame(frame); // stop a year that is still playing
    ran = true; shown = still.matches ? ids.length : 0; // started; with less movement, all days at once
    $("verdict").textContent = "The year is running…"; // say that it is running
    const t0 = performance.now(), long = 4200; // start time and length in milliseconds
    // reveal days by time passed, until all are shown
    const step = (t) => { shown = clamp((t - t0) / long) * ids.length; both(); if (shown < ids.length) frame = requestAnimationFrame(step); };
    if (still.matches) both(); else frame = requestAnimationFrame(step); // play it, or show the end at once
  }
  function pick(y) { // load one year, hidden again
    cancelAnimationFrame(frame); // stop the old year
    ids = D.dates.flatMap((d, i) => (d.startsWith(y) ? [i] : [])); // day numbers that belong to this year
    top = Math.max(...ids.map((i) => Math.max(D.loss[i], lim[i]))) * 1.08; // the deepest loss or limit, plus a little room
    // slider range for this year, starting at 45% of it
    input.max = (top / LAKH100).toFixed(1); input.min = 0.1; input.value = (top / LAKH100 * 0.45).toFixed(1);
    $("good-broke").textContent = Math.round(ids.length / 100); // the target: 1 day in 100
    ran = false; shown = 0; both(); // nothing revealed yet
  }
  for (const [y, what] of years) { // one radio button per year
    const r = el("input", { type: "radio", name: "game-year", value: y, checked: y === "2020" }); // the button, 2020 chosen first
    r.addEventListener("change", () => pick(y)); // choosing it loads that year
    $("game-years").append(el("label", {}, r, el("span", {}, `${y}, ${what}`))); // its visible label
  }
  input.addEventListener("input", both); // the slider moves the line
  $("run").addEventListener("click", start); // the "Run the year" button
  const drag = (e) => { input.value = ((e.clientY - c.getBoundingClientRect().top - 34) / (h - 60) * top / LAKH100).toFixed(1); both(); }; // the line follows the finger
  // press on the chart: hold on to the pointer and move the line
  c.addEventListener("pointerdown", (e) => { c.setPointerCapture(e.pointerId); drag(e); });
  c.addEventListener("pointermove", (e) => { if (c.hasPointerCapture(e.pointerId)) drag(e); }); // keep moving it until release
  const fit = () => { ({ g, w, h } = screen2d(c)); }; // fit the canvas to its size
  fit(); pick("2020"); // start with 2020
  addEventListener("resize", () => { fit(); paint(); }); // again when the window changes
  document.fonts.ready.then(() => { fit(); paint(); }); // and once the font has loaded
}
