---
name: ukibori
description: Use when the user wants shadows or an elevation system for a UI, such as box-shadow values for cards, menus and dialogs, a shadow scale, elevation tokens, dark mode shadows or Tailwind shadow utilities, usually from a page or background colour. Triggers on "elevation", "shadow scale", "drop shadows", "box-shadow tokens", "shadow tokens", "dark mode shadows", "Tailwind shadows", "make the cards float", "consistent shadows", "light source".
license: MIT
---

# ukibori

Builds an elevation system with `scripts/ukibori.mjs`. Every level's shadow comes from one light (its direction, its height and its softness), shadows take the surface's hue, and dark mode gets lighter surfaces per level plus a faint top edge. The script does all of the maths. Every value in your answer comes from its output, copied exactly. Shadows written by hand look plausible and fall apart as a set (levels lit from different directions, grey shadows on coloured surfaces, dark mode where nothing shows), so do not write a single shadow, colour or token the script did not print.

The script lives in this skill's own folder (the folder that holds this SKILL.md), not in the user's project. Run it by that full path, for example `node ~/.claude/skills/ukibori/scripts/ukibori.mjs` in Claude Code. It needs Node.js 18 or later and nothing else. If Node is not available, tell the user the skill needs it and stop. Do not estimate.

## Read the request

Always add `--html`. The script then writes one self-contained page (light and dark previews, a light the user can drag, copy buttons, no network) and prints `HTML: PATH` as its last line. Shadows are visual, so the page is the answer and the chat text is the summary. `--out FILE` saves the page somewhere else, for example in the user's project when they ask to keep it.

The one required input is `SURFACE`, the page colour in light mode, as hex (`#RGB` or `#RRGGBB`, with or without the `#`). If the user gives none, use their site's background if you can see it in their code, otherwise ask. For a colour in words or another format, ask for the hex.

| The user says | Add |
|---|---|
| light from the top right, from above, from the left | `--light AZ,ALT`. Direction in degrees, 0 top, 90 right, 180 bottom, 270 left. Height in degrees, 10 low to 90 straight above. Default `315,50` (top left) |
| softer, sharper, more diffuse | `--softness 0` to `1` (default 0.55) |
| subtler, stronger, heavier | `--strength 0.2` to `2` (default 1) |
| their own heights, more or fewer levels | `--levels 0,2,4,8,16` (px, lowest first; default `0,1,3,6,12,24`) |
| their dark background | `--dark HEX` |
| grey or neutral shadows | `--no-tint` |
| hex colours, older browsers | `--hex` (hex with alpha instead of `oklch()`) |
| a command the page gave them | run that command with `scripts/ukibori.mjs` replaced by the full path, adding `--html` |

### Formats

| User says | `--format` | Gives |
|---|---|---|
| nothing, or "show me" | `text` (default) | Each level's surface and shadow, light and dark |
| CSS, custom properties | `css` | `--surface-N` and `--shadow-N` under `:root`, dark values under `.dark` and the system dark setting |
| Tailwind, Tailwind v4 | `tailwind` | An `@theme inline` block giving `shadow-N` and `bg-surface-N`, which switch to dark on their own, plus the variables they read |
| JSON, design tokens | `json` | Settings, then surfaces and shadows for both modes |

The page has all three code formats whichever one you ask for. Dark values apply under a `.dark` class and under the system dark setting unless the page has a `.light` class, so a manual light and dark switch works both ways.

## Present the result

1. Open the page for the user. If your client can show a local HTML file itself, use that. Otherwise run `open PATH` on macOS, `xdg-open PATH` on Linux or `start "" PATH` on Windows. If you can't open anything, give the full path.
2. In chat, write a short summary of the light, the number of levels and how to use the tokens. Don't paste every shadow into chat, since the page shows them.
3. When the user asked for code, put that output in a fenced code block, unchanged, in addition to the page.
4. Tell the user they can drag the light on the page and give you the command it shows. When they do, run it with the full script path and `--html`, changing nothing else.

- When the script prints a note about a dark surface (in the text output, or on stderr with the code formats), pass it on. It means the user gave their dark background as `SURFACE`; suggest a light surface plus `--dark`.
- Keep commentary short. One line on use is enough, for example "Level 1 suits cards, level 4 menus, level 5 dialogs".

## Common mistakes

- Writing a shadow, colour or token the script did not print, or editing one by hand to make it "a bit softer". Run it again with a different `--softness` or `--strength` instead.
- Copying values off the page by hand. Use the command the page shows.
- Passing the dark background as `SURFACE`. `SURFACE` is the light-mode page; the dark one goes in `--dark`.
- Mixing in Tailwind's built-in `shadow-sm` or `shadow-lg`. Those come from a different light. Use `shadow-0` to `shadow-5`.
- Expecting the shadows to carry meaning. Shadows are decoration; a control that must be seen needs a visible border or fill as well.
