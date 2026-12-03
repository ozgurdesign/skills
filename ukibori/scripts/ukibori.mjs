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

function variables(s, prefix) {
  const e = elevation(s);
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
    + `@theme inline {\n${map.join("\n")}\n}\n\n${variables(s, "ukibori-")}\n`;
}

function toJson(s) {
  const e = elevation(s);
  const pick = (m) => ({ surfaces: m.surfaces, shadows: m.shadows });
  return JSON.stringify({ settings: s, light: pick(e.light), dark: pick(e.dark) }, null, 2);
}

function commandFor(s) {
  const d = DEFAULTS, out = ["node scripts/ukibori.mjs", s.surface];
  if (s.azimuth !== d.azimuth || s.altitude !== d.altitude) out.push("--light", `${s.azimuth},${s.altitude}`);
  if (s.softness !== d.softness) out.push("--softness", String(s.softness));
  if (s.strength !== d.strength) out.push("--strength", String(s.strength));
  if (s.layers !== d.layers) out.push("--layers", String(s.layers));
  if (s.levels.join(",") !== d.levels.join(",")) out.push("--levels", s.levels.join(","));
  if (s.dark) out.push("--dark", s.dark);
  if (!s.tint) out.push("--no-tint");
  if (s.hex) out.push("--hex");
  return out.join(" ");
}
// --- engine end ---

export { normalizeHex, hexToOklch, oklchToHex, settings, elevation, toCss, toTailwind, toJson, commandFor };
