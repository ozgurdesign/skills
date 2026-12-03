import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import { normalizeHex, settings, elevation, toCss, toTailwind, toJson, commandFor, engineSource, page, lightFromPad } from "../scripts/ukibori.mjs";

const SCRIPT = fileURLToPath(new URL("../scripts/ukibori.mjs", import.meta.url));
const run = (...a) => spawnSync(process.execPath, [SCRIPT, ...a], { encoding: "utf8" });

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
  assert.equal(commandFor(settings({ surface: "#efe9e1" })), 'node scripts/ukibori.mjs "#EFE9E1"');
  assert.equal(commandFor(settings({ surface: "#efe9e1", altitude: 30, tint: false })),
    'node scripts/ukibori.mjs "#EFE9E1" --light 315,30 --no-tint');
  assert.equal(commandFor(settings({ surface: "#efe9e1", layers: 3, levels: "0,2,8", dark: "#1d1d1f", hex: true })),
    'node scripts/ukibori.mjs "#EFE9E1" --layers 3 --levels 0,2,8 --dark "#1D1D1F" --hex');
});

test("cli css equals engine css", () => {
  assert.equal(run("#efe9e1", "--format", "css").stdout.trim(), toCss(settings({ surface: "#efe9e1" })).trim());
});

test("cli flags reach the engine", () => {
  const out = run("e6eef7", "--light", "200,30", "--softness", "0.2", "--layers", "3", "--no-tint", "--format", "json").stdout;
  const want = toJson(settings({ surface: "#e6eef7", azimuth: 200, altitude: 30, softness: 0.2, layers: 3, tint: false }));
  assert.equal(out.trim(), want.trim());
});

test("page engine equals cli", () => {
  const ctx = vm.createContext({});
  vm.runInContext(engineSource(), ctx);
  const opts = { surface: "#e6eef7", azimuth: 200, altitude: 30, softness: 0.2, layers: 3, tint: false };
  assert.equal(vm.runInContext(`toTailwind(settings(${JSON.stringify(opts)}))`, ctx), toTailwind(settings(opts)));
  assert.equal(vm.runInContext(`commandFor(settings(${JSON.stringify(opts)}))`, ctx), commandFor(settings(opts)));
});

test("page carries the engine and is offline", () => {
  const h = page(settings({ surface: "#efe9e1" }));
  assert.ok(h.includes(engineSource()));
  assert.ok(!/(src|href)=["']?https?:/.test(h));
  assert.ok(!/@import\s+(url\(|["']https?:)|url\(\s*["']?https?:/.test(h));
});

test("bad input exits 1 with one line", () => {
  for (const a of [["#efe9e1", "--layers", "0"], ["#efe9e1", "--levels", "3,1"], ["#efe9e1", "--levels", "-2"],
    ["#efe9e1", "--light", "400,50"], ["#efe9e1", "--light", "315,5"], ["red"], [], ["#efe9e1", "--bogus"]]) {
    const r = run(...a);
    assert.equal(r.status, 1, a.join(" "));
    assert.equal(r.stderr.trim().split("\n").length, 1, a.join(" "));
    assert.match(r.stderr, /^ukibori: /);
  }
});

test("dark surface prints the note", () => assert.match(run("#1d1d1f").stdout, /--dark/));

test("--html prints the path last", () => {
  const out = join(mkdtempSync(join(tmpdir(), "ukibori-")), "p.html");
  const lines = run("#efe9e1", "--html", "--out", out).stdout.trim().split("\n");
  assert.equal(lines.at(-1), `HTML: ${out}`);
  assert.ok(existsSync(out));
});

test("the page's command runs as is in a shell", () => {
  const s = settings({ surface: "#a1b2c3", azimuth: 330, altitude: 57, strength: 0.35, levels: "0,2,4,8", dark: "#141416", hex: true });
  const cmd = commandFor(s).replace("node scripts/ukibori.mjs", `"${process.execPath}" "${SCRIPT}"`) + " --format json";
  const r = spawnSync("sh", ["-c", cmd], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
  assert.equal(r.stdout.trim(), toJson(s).trim());
});

test("the dark-surface note reaches stderr in code formats, keeping stdout clean", () => {
  for (const f of ["css", "tailwind", "json"]) {
    const r = run("#000000", "--format", f);
    assert.match(r.stderr, /--dark/, f);
    assert.doesNotMatch(r.stdout, /Note/, f);
  }
});

test("an unwritable --out fails with one line", () => {
  const r = run("#efe9e1", "--out", mkdtempSync(join(tmpdir(), "ukibori-dir-")));
  assert.equal(r.status, 1);
  assert.equal(r.stderr.trim().split("\n").length, 1);
  assert.match(r.stderr, /^ukibori: /);
});

test("tailwind level 0 keeps rings working", () => {
  const tw = toTailwind(settings({ surface: "#efe9e1" }));
  assert.match(tw, /--ukibori-shadow-0: 0 0 #0000;/);
  assert.doesNotMatch(tw, /--ukibori-shadow-\d+: none/);
});

test("a dash value names its own option", () => {
  for (const [opt, val] of [["--softness", "-1"], ["--light", "-10,50"], ["--strength", "-0.5"]]) {
    const r = run("#efe9e1", opt, val);
    assert.equal(r.status, 1);
    assert.ok(r.stderr.includes(opt), r.stderr);
    assert.doesNotMatch(r.stderr, /Levels look like/);
  }
});

test("errors echo what was typed, not NaN", () => {
  const r = run("#efe9e1", "--softness", "abc");
  assert.match(r.stderr, /not abc\./);
  assert.doesNotMatch(r.stderr, /NaN/);
});

test("empty values are rejected", () => {
  for (const a of [["--softness", ""], ["--levels", ""], ["--layers", " "], ["--light", ","]]) {
    const r = run("#efe9e1", ...a);
    assert.equal(r.status, 1, a.join(" "));
    assert.equal(r.stderr.trim().split("\n").length, 1);
  }
  assert.throws(() => settings({ surface: "#efe9e1", strength: "" }));
});

test("the light pad maps positions to whole degrees", () => {
  assert.deepEqual(lightFromPad(0, -1, 315), { azimuth: 0, altitude: 10 });
  assert.deepEqual(lightFromPad(1, 0, 315), { azimuth: 90, altitude: 10 });
  assert.deepEqual(lightFromPad(-3, 0, 315), { azimuth: 270, altitude: 10 });
  assert.deepEqual(lightFromPad(0, 0, 123), { azimuth: 123, altitude: 90 });
  assert.deepEqual(lightFromPad(-0.3, -0.3, 0), { azimuth: 315, altitude: 56 });
  const p = lightFromPad(0.123, 0.456, 0);
  assert.ok(Number.isInteger(p.azimuth) && Number.isInteger(p.altitude));
});

test("page uses the engine's pad mapping and keeps its title in step", () => {
  const h = page(settings({ surface: "#efe9e1" }));
  assert.match(h, /lightFromPad\(x, y, state\.azimuth\)/);
  assert.match(h, /document\.title = /);
});
