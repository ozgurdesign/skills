---
name: irodori
description: Use when the user gives one colour (a hex such as #0A84FF) and wants a palette built from it. That covers shades, tints, tones and lightness scales, harmony sets (complementary, split complementary, triadic, tetradic, rectangle, analogous, monochrome, tinted neutrals), data palettes (sequential, diverging, categorical), a blend or gradient to a second colour, a 12-step design-system theme with light and dark tokens for Tailwind CSS v4, Tailwind v3, shadcn/ui or plain CSS variables, a WCAG 2 or APCA contrast check, or a fix for a pair that fails contrast. Triggers on "my primary colour is", "palette from", "colour scale", "colour ramp", "shades of", "tints of", "colour harmony", "complementary colour", "mix colours", "gradient between", "12-step theme", "design tokens", "Tailwind colours", "contrast check", "does this pass WCAG", "APCA", "fix the contrast".
license: MIT
---

# irodori

Builds palettes from one colour with `scripts/irodori.py`. The script does all of the colour maths. Every hex in your answer comes from its output, copied exactly. A model working out colours in its head produces hexes that look plausible and are wrong (off-gamut, uneven steps, made-up contrast ratios), so do not write a single hex the script did not print.

The script lives in this skill's own folder (the folder that holds this SKILL.md), not in the user's project. Run it by that full path, for example `python3 ~/.claude/skills/irodori/scripts/irodori.py` in Claude Code. It needs Python 3 and nothing else. If Python is not available, tell the user the skill needs it and stop. Do not estimate.

## Read the request

Always put `--html` before the command. The script then writes one self-contained page of swatches (copy on click, light and dark, no network) and prints `HTML: PATH` as its last line. Colours are visual, so the page is the answer and the chat text is the summary. `--out FILE` saves the page somewhere else, for example in the user's project when they ask to keep it.

Colours are `#RGB` or `#RRGGBB`, with or without the `#`. An `rgb()` with whole numbers converts to hex exactly, so convert it and say which hex you used. For a colour named in words ("brand blue"), `hsl()` or `oklch()`, ask for the hex.

| The user asks for | Run |
|---|---|
| everything, "all" | `all HEX` (add `--with OTHER` if they gave a second colour). It adds a contrast fix when the colour fails AA on white |
| scales, shades, tints, tones, a ramp | `scale HEX` (or `--kind shades`, `tints`, `tones`, `lightness`, `hueshift`) |
| pairs, harmonies, matching colours, data colours | `pair HEX` (or `--kind complementary` and so on) |
| a mix, blend or gradient to another colour | `mix HEX OTHER` (`--via MIDDLE` to pass through a third) |
| a theme, design tokens, Tailwind or shadcn colours | `theme HEX --format FORMAT` |
| does X on Y pass, contrast of a pair | `contrast TEXT BACKGROUND` |
| fix this pair, make it pass | `adjust TEXT BACKGROUND` |

Options that apply to several commands:

- `--steps N` sets the step count for `scale` and for the `pair` sets that take one (analogous, monochrome, neutrals and the three data palettes). Default 8, at most 16. `mix` takes 3 to 12, default 12.
- `--space oklch|hsl|rgb` for `scale` and `pair`. OKLCH (the default) keeps steps perceptually even. Use HSL or RGB only when the user asks.
- `--blend straight|short|long` for `mix`. Straight goes through OKLab and stays clean. Short and long go round the hue wheel the short or long way, which passes through other hues. Default shows all three.
- `--json` (before the command) prints JSON instead, for when the user wants the data in code. It writes no page.

### Theme formats

`theme HEX` builds eight roles (primary, secondary, accent, neutral, success, warning, danger, info), each in twelve steps from background (1) to text (12). The user's colour sits untouched at the step nearest its lightness, or at `--anchor N`.

| User says | `--format` | Gives |
|---|---|---|
| nothing, or "show me" | `table` | Hex grid plus contrast checks of the main text-on-surface tokens |
| Tailwind, Tailwind v4, shadcn, "Tailwind CSS" | `tailwind` | `@theme` ramps in OKLCH, `:root` and `.dark` shadcn/ui tokens, `@theme inline` |
| Tailwind v3, `tailwind.config.js` | `tailwind3` | `theme.extend.colors` with hex, steps 1 to 12 |
| CSS variables, no framework | `css` | `:root` hex ramps and tokens, dark tokens under `prefers-color-scheme` |
| JSON, design tokens | `json` | Ramps and both token sets |

The `table` format, `json` and the page name the step the user's colour sits at. The code formats don't. With `--html`, the page also has the light and dark tokens in use, their contrast checks, and all three code exports with copy buttons.

If they say only "Tailwind", use `tailwind` (v4) and mention `tailwind3` exists. Steps are numbered 1 to 12, not 50 to 950. If the user needs 50 to 950 names, say the script does not produce them rather than renaming steps yourself.

## Present the result

1. Open the page for the user. If your client can show a local HTML file itself, use that. Otherwise run `open PATH` on macOS, `xdg-open PATH` on Linux or `start "" PATH` on Windows. If you can't open anything, give the full path.
2. In chat, write a short summary of what the page shows. Don't paste whole rows or grids into chat, since the page shows them as colour. Quote a hex only when it carries the point (the step the colour sits at, a fix, a failing token).
3. When the user asked for code (Tailwind, CSS, JSON), put that output in a fenced code block, unchanged, in addition to the page.

- `[#HEX]` in text output marks the user's own colour in a row, and `*` marks it in the theme table.
- In a contrast answer, give the score and say which pass marks it meets. WCAG 2 needs 4.5:1 for body text (AA), 3:1 for large text and UI parts, 7:1 for AAA. APCA wants Lc 75 for body text and Lc 60 for other text.
- When `adjust` reports "no lightness passes every mark", say so plainly and offer the other side's fix, which usually works.
- After a theme table, point out any token check marked FAIL.
- Keep commentary short. One line on how to use a set (for example "Tetradic works best when one colour leads") is enough.

## Common mistakes

- Writing a hex, a ratio or an Lc score that the script did not print. Run it again instead.
- Rounding a contrast score up. The script cuts scores, so 4.49 stays 4.49 and fails AA.
- Running `mix` with one colour. `mix` needs two; `all` adds a mix only with `--with`.
- Expecting `hueshift` to follow `--space`. It always works in OKLCH.
- Passing a grey to `pair`. Greys have no hue, so harmony sets come back grey. Say so and suggest `scale` or a tinted colour instead.
