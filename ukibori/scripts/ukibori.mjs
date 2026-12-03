#!/usr/bin/env node
// ukibori: elevation from one light. Shadows and surfaces for every level, light and dark.
// The engine below runs both here and inside the page, so both always give the same values.

// --- engine start ---
const DEFAULTS = {
  azimuth: 315, altitude: 50, softness: 0.55, strength: 1, layers: 4,
  levels: [0, 1, 3, 6, 12, 24], dark: null, tint: true, hex: false,
};

function normalizeHex(input) {
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(input).trim());
  if (!m) throw new Error(`"${input}" is not a colour ukibori reads. Colours are hex, like #E4572E.`);
  const h = m[1].length === 3 ? m[1].split("").map((c) => c + c).join("") : m[1];
  return "#" + h.toUpperCase();
}

function inRange(name, v, lo, hi, whole) {
  if (String(v).trim() === "") throw new Error(`${name} needs a value from ${lo} to ${hi}.`);
  const n = Number(v);
  if (!Number.isFinite(n) || n < lo || n > hi || (whole && !Number.isInteger(n)))
    throw new Error(`${name} must be ${whole ? "a whole number " : ""}from ${lo} to ${hi}, not ${v}.`);
  return n;
}

function settings(partial) {
  const p = { ...DEFAULTS, ...partial };
  if (p.surface === undefined) throw new Error("Give a surface colour, like #EFE9E1.");
  let levels = p.levels;
  if (typeof levels === "string") levels = levels.split(",").map((x) => x.trim());
  if (!Array.isArray(levels) || levels.length < 1 || levels.length > 12)
    throw new Error("Levels are 1 to 12 heights in px, like 0,1,3,6,12,24.");
  levels = levels.map((x) => inRange("Each level", x, 0, 200, false));
  for (let i = 1; i < levels.length; i++)
    if (levels[i] <= levels[i - 1]) throw new Error("Levels must rise from lowest to highest, like 0,1,3,6,12,24.");
  return {
    surface: normalizeHex(p.surface),
    azimuth: inRange("The light's direction", p.azimuth, 0, 360, false) % 360,
    altitude: inRange("The light's height", p.altitude, 10, 90, false),
    softness: inRange("Softness", p.softness, 0, 1, false),
    strength: inRange("Strength", p.strength, 0.2, 2, false),
    layers: inRange("Layers", p.layers, 1, 5, true),
    levels,
    dark: p.dark ? normalizeHex(p.dark) : null,
    tint: p.tint !== false,
    hex: p.hex === true,
  };
}

function round(x, d) {
  const v = +x.toFixed(d);
  return v === 0 ? 0 : v;
}

function toLinear(c) {
  c /= 255;
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

function fromLinear(c) {
  return c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055;
}

function hexToOklch(hex) {
  const n = parseInt(normalizeHex(hex).slice(1), 16);
  const r = toLinear((n >> 16) & 255), g = toLinear((n >> 8) & 255), b = toLinear(n & 255);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  const C = Math.hypot(A, B);
  let H = (Math.atan2(B, A) * 180) / Math.PI;
  if (H < 0) H += 360;
  return C < 1e-4 ? { L, C: 0, H: 0 } : { L, C, H };
}

function oklchToLinear(L, C, H) {
  const A = C * Math.cos((H * Math.PI) / 180), B = C * Math.sin((H * Math.PI) / 180);
  const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

function oklchToHex(L, C, H, alpha = 1) {
  let rgb = oklchToLinear(L, C, H);
  while (C > 0 && rgb.some((v) => v < -1e-6 || v > 1 + 1e-6)) {
    C = Math.max(0, C - 0.002);
    rgb = oklchToLinear(L, C, H);
  }
  const two = (v) => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, "0");
  const out = "#" + rgb.map((v) => two(fromLinear(Math.min(1, Math.max(0, v))))).join("");
  return (alpha < 1 ? out + two(alpha) : out).toUpperCase();
}

function colour(s, L, C, H, alpha) {
  const l = Math.min(1, Math.max(0, L));
  if (s.hex) return oklchToHex(l, C, H, alpha === undefined ? 1 : Math.min(1, alpha));
  const a = alpha === undefined ? "" : ` / ${round(Math.min(1, alpha), 3)}`;
  return `oklch(${round(l, 3)} ${round(C, 3)} ${C ? round(H, 1) : 0}${a})`;
}

function px(v) {
  return v === 0 ? "0" : `${v}px`;
}

function layerCss(l) {
  return `${l.inset ? "inset " : ""}${px(l.x)} ${px(l.y)} ${px(l.blur)}${l.spread ? " " + px(l.spread) : ""} ${l.colour}`;
}

function levelLayers(s, e, mode, hue, chroma) {
  if (e === 0) return [];
  const dark = mode === "dark";
  const alt = (s.altitude * Math.PI) / 180;
  const az = (s.azimuth * Math.PI) / 180;
  const full = s.altitude >= 90 ? 0 : Math.min(e / Math.tan(alt), 2 * e);
  const dx = -Math.sin(az), dy = Math.cos(az);
  const tone = dark ? { L: 0.08, C: chroma * 0.6, k: 2.4 } : { L: 0.32, C: chroma, k: 1 };
  const out = [];
  if (dark) out.push({ x: 0, y: 1, blur: 0, spread: 0, inset: true,
    colour: colour(s, 1, 0, 0, 0.03 + (0.02 * Math.min(e, 12)) / 3) });
  for (let j = 0; j < s.layers; j++) {
    const frac = Math.pow(2, j - (s.layers - 1));
    const d = e * frac;
    const alpha = Math.min(0.9, (s.strength * tone.k * (0.1 + 0.12 * (1 - frac)) / Math.sqrt(s.layers)) * (1.25 - 0.5 * s.softness));
    out.push({
      x: round(dx * full * frac, 1), y: round(dy * full * frac, 1),
      blur: round(d * (0.5 + 2.2 * s.softness) + 0.5, 1), spread: 0, inset: false,
      colour: colour(s, tone.L, tone.C, hue, alpha),
    });
  }
  out.push({ x: 0, y: 0, blur: 0, spread: 1, inset: false,
    colour: colour(s, tone.L, tone.C, hue, Math.min(0.9, s.strength * (dark ? 0.25 : 0.035))) });
  return out;
}

function elevation(s) {
  const base = hexToOklch(s.surface);
  const tinted = s.tint && base.C >= 0.005;
  const chroma = tinted ? Math.min(base.C * 0.9 + 0.02, 0.09) : 0;
  const hue = tinted ? base.H : 0;
  const cardC = Math.min(base.C * 0.5, 0.015);
  const top = Math.max(base.L, 0.995);
  const lightSurfaces = s.levels.map((_, i) =>
    i === 0 ? s.surface : colour(s, Math.min(base.L + 0.02 + 0.006 * (i - 1), top), cardC, base.H));
  const dk = s.dark ? hexToOklch(s.dark) : { L: 0.19, C: Math.min(base.C, 0.02), H: base.H };
  const darkSurfaces = s.levels.map((_, i) =>
    i === 0 && s.dark ? s.dark : colour(s, dk.L + 0.026 * i, Math.min(dk.C, 0.02), dk.C ? dk.H : 0));
  const mode = (name, surfaces) => {
    const layers = s.levels.map((e) => levelLayers(s, e, name, hue, chroma));
    return { surfaces, layers, shadows: layers.map((ls) => (ls.length ? ls.map(layerCss).join(", ") : "none")) };
  };
  const note = base.L < 0.5
    ? `${s.surface} is a dark colour, so light-mode shadows will barely show. Pass a light surface and this colour as --dark.`
    : null;
  return { light: mode("light", lightSurfaces), dark: mode("dark", darkSurfaces), note };
}
function tokenLines(mode, prefix, pad) {
  const out = [];
  mode.surfaces.forEach((v, i) => out.push(`${pad}--${prefix}surface-${i}: ${v};`));
  mode.shadows.forEach((v, i) => out.push(`${pad}--${prefix}shadow-${i}: ${v.split(", ").join(`,\n${pad}  `)};`));
  return out.join("\n");
}

function variables(s, prefix, flat = "none") {
  const e = elevation(s);
  for (const m of [e.light, e.dark]) m.shadows = m.shadows.map((v) => (v === "none" ? flat : v));
  return [
    `:root {\n${tokenLines(e.light, prefix, "  ")}\n}`,
    `.dark {\n${tokenLines(e.dark, prefix, "  ")}\n}`,
    `@media (prefers-color-scheme: dark) {\n  :root:not(.light) {\n${tokenLines(e.dark, prefix, "    ")}\n  }\n}`,
  ].join("\n\n");
}

function toCss(s) {
  return variables(s, "") + "\n";
}

function toTailwind(s) {
  const n = s.levels.length;
  const map = [];
  for (let i = 0; i < n; i++) map.push(`  --color-surface-${i}: var(--ukibori-surface-${i});`);
  for (let i = 0; i < n; i++) map.push(`  --shadow-${i}: var(--ukibori-shadow-${i});`);
  return `/* After @import "tailwindcss". Gives bg-surface-N and shadow-N, which switch to dark on their own. */\n\n`
    + `@theme inline {\n${map.join("\n")}\n}\n\n${variables(s, "ukibori-", "0 0 #0000")}\n`;
}

function toJson(s) {
  const e = elevation(s);
  const pick = (m) => ({ surfaces: m.surfaces, shadows: m.shadows });
  return JSON.stringify({ settings: s, light: pick(e.light), dark: pick(e.dark) }, null, 2);
}

function commandFor(s) {
  const d = DEFAULTS, out = ["node scripts/ukibori.mjs", `"${s.surface}"`];
  if (s.azimuth !== d.azimuth || s.altitude !== d.altitude) out.push("--light", `${s.azimuth},${s.altitude}`);
  if (s.softness !== d.softness) out.push("--softness", String(s.softness));
  if (s.strength !== d.strength) out.push("--strength", String(s.strength));
  if (s.layers !== d.layers) out.push("--layers", String(s.layers));
  if (s.levels.join(",") !== d.levels.join(",")) out.push("--levels", s.levels.join(","));
  if (s.dark) out.push("--dark", `"${s.dark}"`);
  if (!s.tint) out.push("--no-tint");
  if (s.hex) out.push("--hex");
  return out.join(" ");
}
function lightFromPad(x, y, previousAzimuth) {
  const t = Math.min(1, Math.hypot(x, y));
  let az = Math.round((Math.atan2(x, -y) * 180) / Math.PI);
  if (az < 0) az += 360;
  return { azimuth: t < 0.02 ? previousAzimuth : az % 360, altitude: Math.round(90 - t * 80) };
}

function describeLight(s) {
  const where = ["top", "top right", "right", "bottom right", "bottom", "bottom left", "left", "top left"][Math.round(s.azimuth / 45) % 8];
  return s.altitude >= 90 ? "Light from straight above" : `Light from the ${where}, ${s.altitude}° up`;
}
// --- engine end ---


import { mkdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const SELF = fileURLToPath(import.meta.url);

function engineSource() {
  const src = readFileSync(SELF, "utf8");
  const start = src.indexOf("// --- engine start ---");
  const end = src.indexOf("// --- engine end ---");
  return src.slice(start, end + "// --- engine end ---".length);
}

function text(s) {
  const e = elevation(s);
  const lines = [`Surface ${s.surface}. ${describeLight(s)}. Softness ${s.softness}, strength ${s.strength}, ${s.layers} layer${s.layers === 1 ? "" : "s"}${s.tint ? "" : ", no tint"}.`];
  for (const [name, mode] of [["Light", e.light], ["Dark", e.dark]]) {
    lines.push("", `== ${name} ==`);
    s.levels.forEach((h, i) => {
      lines.push(`Level ${i} (${h} px)`, `  surface ${mode.surfaces[i]}`,
        `  shadow  ${mode.shadows[i].split(", ").join(",\n          ")}`);
    });
  }
  if (e.note) lines.push("", `Note: ${e.note}`);
  return lines.join("\n");
}

const PAGE_CSS = `
*{box-sizing:border-box;margin:0}
:root{--bg:#fafafa;--fg:#1d1d1f;--soft:#5f5f63;--line:#d4d4d8;--panel:#fff;--accent:#0a64d6;color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--fg:#f2f2f4;--soft:#a1a1a8;--line:#3a3a40;--panel:#1d1d20;--accent:#6aa8ff}}
body{font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--fg);background:var(--bg)}
main{max-width:1180px;margin:0 auto;padding:40px 24px 64px}
header{display:flex;gap:16px;align-items:center;margin-bottom:8px}
.chip{width:44px;height:44px;border-radius:12px;border:1px solid var(--line)}
h1{font-size:28px;letter-spacing:-.01em}
.lede{color:var(--soft);max-width:64ch;margin:4px 0 28px}
.controls{display:grid;grid-template-columns:200px 1fr;gap:28px;align-items:start;margin-bottom:28px}
.pad{position:relative;width:200px;height:200px;border-radius:50%;background:radial-gradient(circle,var(--panel) 0,var(--bg) 100%);border:1px solid var(--line);touch-action:none;cursor:grab}
.pad:focus-visible,button:focus-visible,input:focus-visible,pre:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.pad::after{content:"";position:absolute;left:50%;top:50%;width:6px;height:6px;margin:-3px;border-radius:50%;background:var(--soft)}
.sun{position:absolute;width:26px;height:26px;margin:-13px;border-radius:50%;background:#ffc23d;box-shadow:0 0 0 4px #ffc23d55,0 0 18px #ffb000;pointer-events:none}
.padcap{font-size:12px;color:var(--soft);margin-top:8px;width:200px;text-align:center}
.knobs{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px 28px}
.knob label,.knob .lbl{display:flex;justify-content:space-between;font-size:13px;font-weight:600}
.knob output{font-weight:400;color:var(--soft);font-variant-numeric:tabular-nums}
.knob input[type=range]{width:100%;accent-color:var(--accent)}
.presets{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:4px}
.presets button{width:30px;height:30px;border-radius:50%;border:2px solid var(--panel);box-shadow:0 0 0 1px var(--line);cursor:pointer}
.presets button[aria-pressed=true]{box-shadow:0 0 0 2px var(--fg)}
.presets input{width:44px;height:30px;border:0;background:none;cursor:pointer}
.toggle{display:flex;gap:8px;align-items:center;font-size:13px;font-weight:600}
.stages{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.stage{border-radius:18px;padding:28px 28px 36px;border:1px solid var(--line)}
.stage h2{font-size:13px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;margin-bottom:22px}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:28px 22px}
.card{border-radius:12px;padding:16px 16px 18px;min-height:104px}
.card b{display:block;font-size:15px}
.card span{font-size:12px}
.light{color:#1d1d1f}.light .card span,.light h2{color:#55555a}
.dark{color:#f2f2f4}.dark .card span,.dark h2{color:#b4b4bb}
h3{font-size:15px;margin:32px 0 10px}
.cmd{display:flex;gap:10px;align-items:center;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.cmd code{flex:1;font:13px ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}
.tabs{display:flex;gap:6px;margin-bottom:10px}
.tabs button,.copy{font:600 13px system-ui,sans-serif;padding:6px 14px;border-radius:999px;border:1px solid var(--line);background:var(--panel);color:var(--fg);cursor:pointer}
.tabs button[aria-pressed=true]{background:var(--fg);color:var(--bg);border-color:var(--fg)}
.code{position:relative}
.code pre{background:#1d1d1f;color:#e9e9e9;border-radius:12px;padding:18px;font:12px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace;overflow:auto;max-height:360px}
.code .copy{position:absolute;top:10px;right:10px}
footer{margin-top:40px;color:var(--soft);font-size:12px}
.sr{position:absolute;left:-9999px}
@media (max-width:820px){.stages{grid-template-columns:1fr}.controls{grid-template-columns:1fr}.cards{grid-template-columns:repeat(2,1fr)}}
`;

const PAGE_UI = `
const PRESETS = ["#EFE9E1", "#F2F2F2", "#E6EEF7", "#E3F1EA", "#F6E3DC", "#EFE6F6"];
const $ = (id) => document.getElementById(id);
let state = { ...START };
let tab = "css";

function current() { return settings(state); }

function render() {
  const s = current(), e = elevation(s);
  $("chip").style.background = s.surface;
  $("title").textContent = "Elevation for " + s.surface;
  document.title = "ukibori " + s.surface;
  $("softv").value = s.softness; $("strv").value = s.strength; $("layv").value = s.layers;
  $("surface").value = s.surface.toLowerCase();
  document.querySelectorAll("[data-hex]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.hex === s.surface)));
  for (const [id, mode] of [["light", e.light], ["dark", e.dark]]) {
    $(id).style.background = mode.surfaces[0];
    $(id + "Cards").innerHTML = s.levels.map((h, i) =>
      '<div class="card" style="background:' + mode.surfaces[i] + ";box-shadow:" + mode.shadows[i] + '"><b>Level ' + i +
      "</b><span>" + (h ? h + " px above the page" : "Flat on the page") + "</span></div>").join("");
  }
  const t = describeLight(s);
  $("padcap").textContent = t; $("pad").setAttribute("aria-valuetext", t); $("pad").setAttribute("aria-valuenow", String(s.azimuth));
  const r = 100 * 0.92 * (90 - s.altitude) / 80, a = s.azimuth * Math.PI / 180;
  $("sun").style.left = (100 + Math.sin(a) * r) + "px"; $("sun").style.top = (100 - Math.cos(a) * r) + "px";
  $("cmd").textContent = commandFor(s);
  $("out").textContent = tab === "css" ? toCss(s) : tab === "tailwind" ? toTailwind(s) : toJson(s);
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tab === tab)));
}

function setLight(x, y) {
  const p = lightFromPad(x, y, state.azimuth);
  state.azimuth = p.azimuth; state.altitude = p.altitude;
  render();
}

function fromPointer(ev) {
  const r = $("pad").getBoundingClientRect(), R = r.width / 2 * 0.92;
  setLight((ev.clientX - r.left - r.width / 2) / R, (ev.clientY - r.top - r.height / 2) / R);
}

$("pad").addEventListener("pointerdown", (e) => { $("pad").setPointerCapture(e.pointerId); fromPointer(e); });
$("pad").addEventListener("pointermove", (e) => { if (e.buttons) fromPointer(e); });
$("pad").addEventListener("keydown", (e) => {
  const t = (90 - state.altitude) / 80, a = state.azimuth * Math.PI / 180;
  let x = Math.sin(a) * t, y = -Math.cos(a) * t;
  const step = 0.05;
  if (e.key === "ArrowLeft") x -= step; else if (e.key === "ArrowRight") x += step;
  else if (e.key === "ArrowUp") y -= step; else if (e.key === "ArrowDown") y += step; else return;
  e.preventDefault(); setLight(x, y);
});
$("soft").addEventListener("input", (e) => { state.softness = +e.target.value; render(); });
$("str").addEventListener("input", (e) => { state.strength = +e.target.value; render(); });
$("lay").addEventListener("input", (e) => { state.layers = +e.target.value; render(); });
$("tint").addEventListener("change", (e) => { state.tint = e.target.checked; render(); });
$("surface").addEventListener("input", (e) => { state.surface = e.target.value; render(); });
for (const hex of PRESETS) {
  const b = document.createElement("button");
  b.type = "button"; b.dataset.hex = hex; b.style.background = hex; b.setAttribute("aria-label", "Surface " + hex);
  b.addEventListener("click", () => { state.surface = hex; render(); });
  $("presets").insertBefore(b, $("surface"));
}
document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { tab = b.dataset.tab; render(); }));
async function copy(text, button) {
  try { await navigator.clipboard.writeText(text); $("status").textContent = "Copied"; }
  catch { $("status").textContent = "Copy failed. Select the text and copy it by hand."; }
  const was = button.textContent; button.textContent = "Copied"; setTimeout(() => { button.textContent = was; }, 1200);
}
$("copyCmd").addEventListener("click", (e) => copy($("cmd").textContent, e.target));
$("copyOut").addEventListener("click", (e) => copy($("out").textContent, e.target));
$("soft").value = state.softness; $("str").value = state.strength; $("lay").value = state.layers; $("tint").checked = state.tint;
render();
`;

function page(s) {
  const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const start = JSON.stringify(s).replace(/</g, "\\u003c");
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ukibori ${esc(s.surface)}</title><style>${PAGE_CSS}</style></head><body><main>
<header><div class="chip" id="chip"></div><h1 id="title">Elevation for ${esc(s.surface)}</h1></header>
<p class="lede">Drag the sun to move the light. Every level's shadow follows from it, and the knobs change all levels at once. When it looks right, copy the command and give it to your agent, or copy the code below.</p>
<div class="controls">
<div><div class="pad" id="pad" tabindex="0" role="slider" aria-valuemin="0" aria-valuemax="359" aria-label="Light position. Arrow keys move the light."><div class="sun" id="sun"></div></div><p class="padcap" id="padcap"></p></div>
<div class="knobs">
<div class="knob"><label for="soft">Softness <output id="softv" for="soft"></output></label><input id="soft" type="range" min="0" max="1" step="0.05"></div>
<div class="knob"><label for="str">Strength <output id="strv" for="str"></output></label><input id="str" type="range" min="0.2" max="2" step="0.05"></div>
<div class="knob"><label for="lay">Layers per shadow <output id="layv" for="lay"></output></label><input id="lay" type="range" min="1" max="5" step="1"></div>
<div class="knob"><span class="lbl">Surface colour</span><div class="presets" id="presets"><input id="surface" type="color" aria-label="Pick any surface colour"></div></div>
<label class="toggle"><input id="tint" type="checkbox"> Tint shadows with the surface hue</label>
</div></div>
<div class="stages">
<section class="stage light" id="light" aria-label="Light mode"><h2>Light</h2><div class="cards" id="lightCards"></div></section>
<section class="stage dark" id="dark" aria-label="Dark mode"><h2>Dark</h2><div class="cards" id="darkCards"></div></section>
</div>
<h3>Command</h3>
<div class="cmd"><code id="cmd"></code><button type="button" class="copy" id="copyCmd">Copy</button></div>
<h3>Code</h3>
<div class="tabs" role="group" aria-label="Format"><button type="button" data-tab="css">CSS</button><button type="button" data-tab="tailwind">Tailwind CSS v4</button><button type="button" data-tab="json">JSON</button></div>
<div class="code"><button type="button" class="copy" id="copyOut">Copy</button><pre id="out" tabindex="0"></pre></div>
<footer>Made with ukibori. The page and the command line share one engine, so the command gives exactly what you see here.</footer>
</main><div id="status" class="sr" role="status" aria-live="polite"></div>
<script>
${engineSource()}
const START = ${start};
${PAGE_UI}
</script></body></html>
`;
}

function fail(message) {
  process.stderr.write(`ukibori: ${String(message).split("\n")[0]}\n`);
  process.exit(1);
}

const USAGE = `Usage: node ukibori.mjs SURFACE [options]

  SURFACE              the page colour in light mode, as hex (#EFE9E1)
  --light AZ,ALT       light direction (0 top, 90 right) and height in degrees (default 315,50)
  --softness N         0 to 1 (default 0.55)
  --strength N         0.2 to 2 (default 1)
  --layers N           1 to 5 shadows stacked per level (default 4)
  --levels LIST        heights in px, lowest first (default 0,1,3,6,12,24)
  --dark HEX           the dark-mode page colour (default: derived from SURFACE)
  --no-tint            neutral shadows instead of the surface hue
  --hex                hex colours instead of oklch()
  --format F           text, css, tailwind or json (default text)
  --html               also write the page and print its path last
  --out FILE           where to write the page`;

function main(argv) {
  let a;
  try {
    a = parseArgs({ args: argv, allowPositionals: true, options: {
      light: { type: "string" }, softness: { type: "string" }, strength: { type: "string" },
      layers: { type: "string" }, levels: { type: "string" }, dark: { type: "string" },
      "no-tint": { type: "boolean" }, hex: { type: "boolean" }, format: { type: "string" },
      html: { type: "boolean" }, out: { type: "string" }, help: { type: "boolean", short: "h" },
    } });
  } catch (err) {
    const opt = /ambiguous/.test(err.message) && /'(--[a-z-]+)'/.exec(err.message);
    return fail(opt ? `${opt[1]} can't take a value starting with a dash. Negative numbers aren't allowed.` : err.message);
  }
  const v = a.values;
  if (v.help) return console.log(USAGE);
  if (a.positionals.length !== 1) return fail("Give one surface colour, like #EFE9E1. Run with --help for options.");
  let s;
  try {
    const partial = { surface: a.positionals[0] };
    if (v.light !== undefined) {
      const parts = v.light.split(",");
      if (parts.length !== 2 || parts.some((x) => x.trim() === "")) throw new Error("--light takes two numbers, like 315,50.");
      [partial.azimuth, partial.altitude] = parts;
    }
    for (const k of ["softness", "strength", "layers"]) if (v[k] !== undefined) partial[k] = v[k];
    if (v.levels !== undefined) partial.levels = v.levels;
    if (v.dark !== undefined) partial.dark = v.dark;
    if (v["no-tint"]) partial.tint = false;
    if (v.hex) partial.hex = true;
    s = settings(partial);
  } catch (err) { return fail(err.message); }
  const format = v.format ?? "text";
  const fns = { text, css: toCss, tailwind: toTailwind, json: toJson };
  if (!fns[format]) return fail(`--format is text, css, tailwind or json, not ${format}.`);
  console.log(fns[format](s).replace(/\n$/, ""));
  const note = elevation(s).note;
  if (note && format !== "text") process.stderr.write(`Note: ${note}\n`);
  if (v.html || v.out) {
    const path = resolve(v.out ?? join(tmpdir(), "ukibori", `ukibori-${s.surface.slice(1)}.html`));
    try {
      mkdirSync(dirname(path), { recursive: true });
      writeFileSync(path, page(s));
    } catch (err) { return fail(`Can't write the page to ${path} (${err.code || err.message}).`); }
    console.log(`\nHTML: ${path}`);
  }
}

const invoked = process.argv[1] && (() => { try { return realpathSync(process.argv[1]) === realpathSync(SELF); } catch { return false; } })();
if (invoked) main(process.argv.slice(2));

export { normalizeHex, hexToOklch, oklchToHex, settings, elevation, toCss, toTailwind, toJson, commandFor, describeLight, lightFromPad, engineSource, page, text };
