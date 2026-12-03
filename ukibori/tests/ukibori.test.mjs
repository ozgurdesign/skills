import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizeHex, settings, elevation, toCss, toTailwind, toJson, commandFor } from "../scripts/ukibori.mjs";

const lightness = (css) => [...css.matchAll(/oklch\(([\d.]+) /g)].map((m) => +m[1]);
const biggest = (layers) => layers.filter((l) => !l.inset).reduce((a, b) => (b.blur > a.blur ? b : a));

test("hex forms normalize", () => {
  for (const h of ["abc", "#ABC", "#aabbcc"]) assert.equal(normalizeHex(h), "#AABBCC");
  assert.throws(() => normalizeHex("rgb(1,2,3)"), /hex/);
});

test("level 0 is flat and surface-0 is the input", () => {
  const e = elevation(settings({ surface: "#efe9e1" }));
  assert.equal(e.light.shadows[0], "none");
  assert.equal(e.light.surfaces[0], "#EFE9E1");
});

test("shadows fall away from a top-left light", () => {
  const top = elevation(settings({ surface: "#efe9e1" })).light.layers[5].filter((l) => !l.inset && l.blur > 1);
  assert.ok(top.length > 0);
  for (const l of top) {
    assert.ok(l.x > 0);
    assert.ok(l.y > 0);
  }
});

test("overhead light gives zero offset", () => {
  const e = elevation(settings({ surface: "#efe9e1", altitude: 90 }));
  for (const lv of e.light.layers) for (const l of lv) {
    assert.equal(Math.abs(l.x), 0);
    assert.equal(Math.abs(l.y), 0);
  }
});

test("low light offset is capped at twice the height", () => {
  const s = settings({ surface: "#efe9e1", altitude: 10 });
  elevation(s).light.layers.forEach((lv, i) =>
    lv.forEach((l) => assert.ok(Math.hypot(l.x, l.y) <= 2 * s.levels[i] + 0.15)));
});

test("offset and blur grow with level", () => {
  const e = elevation(settings({ surface: "#efe9e1" }));
  const tops = e.light.layers.slice(1).map(biggest);
  for (let i = 1; i < tops.length; i++) {
    assert.ok(tops[i].blur >= tops[i - 1].blur);
    assert.ok(Math.hypot(tops[i].x, tops[i].y) >= Math.hypot(tops[i - 1].x, tops[i - 1].y));
  }
});

test("no tint means neutral shadows", () => {
  const e = elevation(settings({ surface: "#e6eef7", tint: false }));
  for (const mode of [e.light, e.dark]) for (const lv of mode.layers) for (const l of lv)
    assert.match(l.colour, /^oklch\([\d.]+ 0 0 \//);
});

test("tint follows the surface hue", () => {
  const e = elevation(settings({ surface: "#e6eef7" }));
  assert.ok(e.light.layers[3].some((l) => / 0\.0[1-9]\d* 2[45]\d(\.\d)? \//.test(l.colour)));
});

test("grey, white and black never produce NaN", () => {
  for (const c of ["#808080", "#FFFFFF", "#000000"])
    assert.ok(!JSON.stringify(elevation(settings({ surface: c }))).includes("NaN"), c);
});

test("dark surfaces rise with level", () => {
  const dark = elevation(settings({ surface: "#ffffff" })).dark.surfaces.map((s) => lightness(s)[0]);
  for (let i = 1; i < dark.length; i++) assert.ok(dark[i] > dark[i - 1]);
});

test("light cards sit at or above the page, capped at L 0.995 unless the page is lighter", () => {
  for (const [hex, pageL] of [["#efe9e1", 0.934], ["#ffffff", 1]]) {
    const cards = elevation(settings({ surface: hex })).light.surfaces.slice(1).map((s) => lightness(s)[0]);
    for (const L of cards) { assert.ok(L >= pageL - 0.001); assert.ok(L <= Math.max(pageL, 0.995)); }
  }
});

test("same settings, same output", () => {
  const s = { surface: "#f6e3dc", azimuth: 40, altitude: 35, softness: 0.3, layers: 3 };
  assert.deepEqual(elevation(settings(s)), elevation(settings(s)));
});

test("hex output gives rrggbbaa colours", () => {
  const e = elevation(settings({ surface: "#efe9e1", hex: true }));
  assert.match(e.light.shadows[3], /#[0-9A-F]{8}/);
  assert.match(e.dark.surfaces[2], /^#[0-9A-F]{6}$/);
});

test("css has light, dark class and guarded media query", () => {
  const css = toCss(settings({ surface: "#efe9e1" }));
  assert.match(css, /:root \{[\s\S]*--surface-0: #EFE9E1;/);
  assert.match(css, /\.dark \{[\s\S]*--shadow-5:/);
  assert.match(css, /@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\.light\) \{/);
});

test("tailwind maps theme tokens inline onto runtime variables", () => {
  const tw = toTailwind(settings({ surface: "#efe9e1" }));
  assert.match(tw, /@theme inline \{/);
  assert.match(tw, /--shadow-3: var\(--ukibori-shadow-3\);/);
  assert.match(tw, /--color-surface-3: var\(--ukibori-surface-3\);/);
  assert.match(tw, /\.dark \{[\s\S]*--ukibori-shadow-5:/);
  assert.doesNotMatch(tw, /--shadow-\d+: var\(--shadow-/);
});

test("json round-trips and carries both modes", () => {
  const j = JSON.parse(toJson(settings({ surface: "#efe9e1" })));
  assert.equal(j.light.shadows.length, 6);
  assert.equal(j.dark.surfaces.length, 6);
  assert.equal(j.settings.surface, "#EFE9E1");
});

test("command lists only changed flags", () => {
  assert.equal(commandFor(settings({ surface: "#efe9e1" })), "node scripts/ukibori.mjs #EFE9E1");
  assert.equal(commandFor(settings({ surface: "#efe9e1", altitude: 30, tint: false })),
    "node scripts/ukibori.mjs #EFE9E1 --light 315,30 --no-tint");
  assert.equal(commandFor(settings({ surface: "#efe9e1", layers: 3, levels: "0,2,8", dark: "#1d1d1f", hex: true })),
    "node scripts/ukibori.mjs #EFE9E1 --layers 3 --levels 0,2,8 --dark #1D1D1F --hex");
});
