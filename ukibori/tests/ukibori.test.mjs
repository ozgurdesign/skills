import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizeHex, settings, elevation } from "../scripts/ukibori.mjs";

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
