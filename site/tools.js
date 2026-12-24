// Small helpers shared by app.js and motion.js.
export const CR = 1e7; // 1 crore rupees
export const $ = (id) => document.getElementById(id); // short lookup
export const still = matchMedia("(prefers-reduced-motion: reduce)"); // the visitor asked for less movement
export const day = (iso, opts = { day: "numeric", month: "short", year: "numeric" }) => // 2020-03-12 -> 12 Mar 2020
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" }); // read the date as UTC, so it never slips by a day
// 12345678 -> ₹1.23 crore
export const crore = (inr, d = 2) => "₹" + (Math.abs(inr) / CR).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }) + " crore";

export function el(tag, props = {}, ...kids) { // make one HTML element
  const e = Object.assign(document.createElement(tag), props); // create it and set its properties
  e.append(...kids); // put text or other elements inside
  return e; // hand it back
}
export function svg(tag, attrs = {}, text = "") { // make one SVG element
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag); // SVG needs its own kind of element
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); // set each attribute
  e.textContent = text; // text inside, if any
  return e; // hand it back
}
