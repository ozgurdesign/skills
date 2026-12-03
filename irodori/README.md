# irodori

An agent skill that builds a colour palette from one colour.

Tell your agent "my primary colour is #E4572E" and ask for scales, matching colours, a blend to a second colour, a twelve-step theme for Tailwind CSS, or a contrast check. Irodori (彩り) is Japanese for colouring, or a touch of colour added to something.

Ask a model for "ten shades of #E4572E" and it writes ten hexes that look right and aren't. The steps are uneven, some fall outside what a screen can show, and the contrast ratios are guesses. This skill hands every calculation to a small Python script and has the agent pass on what it prints. The maths is the colour engine of [Irogasane](https://irogasane.com), a Mac app for building palettes, ported line by line and checked against the app's own test fixtures.

## What it makes

| Ask for | You get |
|---|---|
| Scale | Shades (toward black), tones (toward grey), tints (toward white), a lightness ladder, and hue-shifted steps where highlights lean warm and shadows lean cool |
| Pair | Complementary, split complementary, triadic, rectangle, tetradic, accented analogous, analogous, monochrome and tinted neutrals, plus sequential, diverging and categorical palettes for charts |
| Mix | Up to 12 steps from your colour to another, straight through OKLab or round the hue wheel either way, with an optional middle colour |
| Theme | Primary, secondary, accent, neutral, success, warning, danger and info, each in twelve steps from background to text, with light and dark tokens |
| Contrast | WCAG 2 ratio and APCA Lc for any pair, with every pass mark |
| Adjust | A failing pair fixed by moving the text or the background in lightness only, keeping its hue |

Every answer comes with a page, one self-contained HTML file of real swatches, light and dark, where clicking a swatch copies its hex. The theme section shows the tokens in use on a sample card in both modes, with their contrast checks and the code exports. The script builds the page, so it looks the same whichever agent you use, and it loads nothing from the network.

Scales and pairs work in OKLCH by default, so steps look evenly spaced. HSL and RGB are there if you want them.

Themes export as Tailwind CSS v4 (`@theme` ramps in OKLCH plus shadcn/ui tokens), a Tailwind v3 `tailwind.config.js` block, plain CSS custom properties, JSON or a hex table. The Tailwind v4 output is the same CSS the app exports. The v3, plain CSS and JSON outputs are additions for this skill.

## Install

irodori follows the open [Agent Skills](https://agentskills.io) format, so it works in Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot and the [rest of the list](https://agentskills.io/clients).

**Any agent, one command.** The [`skills` CLI](https://github.com/vercel-labs/skills) finds the agents you have installed and asks where to put it. It needs Node.js 22.20 or later. Add `-g` to install it for every project.

```bash
npx skills add ozgurdesign/skills --skill irodori
```

**Claude Code**, as a plugin:

```bash
/plugin install irodori --marketplace ozgurdesign/skills
```

If your version of Claude Code doesn't accept `--marketplace`, add the marketplace first:

```bash
/plugin marketplace add ozgurdesign/skills
/plugin install irodori@ozgur-skills
```

**Gemini CLI:**

```bash
gemini skills install https://github.com/ozgurdesign/skills.git --path irodori
```

**By hand.** Clone the repo and copy the folder into your agent's skills folder:

```bash
git clone https://github.com/ozgurdesign/skills.git
cp -R skills/irodori ~/.agents/skills/
```

That folder suits Codex, Cline, Gemini CLI, Pi, Warp and Zed. Claude Code reads `~/.claude/skills/`, Cursor `~/.cursor/skills/` and GitHub Copilot `~/.copilot/skills/`. Every other agent is in the [full list of agents and folders](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

The script needs Python 3, with no packages to install. Without Python the skill says so instead of guessing colours.

## Use

- "My primary colour is #E4572E. Give me everything."
- "Shades and tints of #0A84FF, 12 steps."
- "Pairs for #33AA77."
- "Mix #E4572E to #2E86AB through #F6F5AE."
- "A 12-step theme from #0A84FF for Tailwind CSS." (or Tailwind v3, CSS variables, JSON)
- "Does #777777 on #EEEEEE pass? Fix it."

The script also runs on its own:

```bash
python3 scripts/irodori.py --html all "#E4572E" --with "#2E86AB"
python3 scripts/irodori.py scale "#0A84FF" --kind tints --steps 12
python3 scripts/irodori.py pair "#33AA77" --kind triadic
python3 scripts/irodori.py mix "#E4572E" "#2E86AB" --blend straight --via "#F6F5AE"
python3 scripts/irodori.py theme "#0A84FF" --format tailwind
python3 scripts/irodori.py adjust "#777777" "#EEEEEE"
python3 scripts/irodori.py --help
```

Put `--html` before the command to also write the page (to your temp folder, or wherever `--out FILE` says). Put `--json` there instead for machine-readable output.

## What's inside

| File | What it does |
|---|---|
| `SKILL.md` | How the agent reads a request, which command and options to run, and how to present the result |
| `scripts/irodori.py` | The colour engine, the command line and the page, standard-library Python. OKLab and OKLCH follow chroma.js 3.2, and colours outside sRGB lose chroma until they fit, keeping lightness and hue |

## Safety

- No network access, no hooks, no MCP server, no dependencies.
- `irodori.py` reads the colours you pass it and prints to stdout. With `--html` it writes one page, to your temp folder or the `--out` path, and nothing else. The page runs one small script, for copying hexes.

## Licence

MIT.
