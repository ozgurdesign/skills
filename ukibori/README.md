# ukibori

An agent skill that builds an elevation system from one light.

Tell your agent "shadows for my cards, the page is #EFE9E1" and get a shadow and a surface for every level, in light and dark mode, as CSS, Tailwind CSS v4 or JSON. Ukibori (浮き彫り) is Japanese for relief carving, forms raised from a surface.

Shadows written one at a time don't agree with each other. One card is lit from above, a menu from the left, the shadows are grey on a warm page, and in dark mode they vanish. This skill hands the maths to a small script. Every level casts its shadow from the same light, the shadows take the page's hue, and dark mode gets lighter surfaces as levels rise, the way raised things catch more light.

## What it makes

| Part | What you get |
|---|---|
| Shadows | Six levels by default (0, 1, 3, 6, 12 and 24 px above the page), each a stack of soft layers that grow longer and blurrier with height |
| Light | One direction and height for every level, plus softness and strength |
| Colour | Shadows tinted with the surface hue in OKLCH, or neutral if you prefer |
| Dark mode | Lighter surfaces per level, a faint top edge, and deeper shadows, under `.dark` and the system dark setting |
| Exports | CSS custom properties, Tailwind CSS v4 (`shadow-N` and `bg-surface-N` that switch to dark on their own) and JSON |

Every answer comes with a page, one self-contained HTML file with light and dark previews. Drag the sun to move the light and every shadow moves with it. The page shows the command for what you see, so your agent can rebuild it exactly, and it loads nothing from the network. The page runs the same engine as the script, so the two always agree.

## Install

ukibori follows the open [Agent Skills](https://agentskills.io) format, so it works in Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot and the [rest of the list](https://agentskills.io/clients).

**Any agent, one command.** The [`skills` CLI](https://github.com/vercel-labs/skills) finds the agents you have installed and asks where to put it. It needs Node.js 22.20 or later. Add `-g` to install it for every project.

```bash
npx skills add ozgurdesign/skills --skill ukibori
```

**Claude Code**, as a plugin:

```bash
/plugin install ukibori --marketplace ozgurdesign/skills
```

If your version of Claude Code doesn't accept `--marketplace`, add the marketplace first:

```bash
/plugin marketplace add ozgurdesign/skills
/plugin install ukibori@ozgur-skills
```

**Gemini CLI:**

```bash
gemini skills install https://github.com/ozgurdesign/skills.git --path ukibori
```

**By hand.** Clone the repo and copy the folder into your agent's skills folder:

```bash
git clone https://github.com/ozgurdesign/skills.git
cp -R skills/ukibori ~/.agents/skills/
```

That folder suits Codex, Cline, Gemini CLI, Pi, Warp and Zed. Claude Code reads `~/.claude/skills/`, Cursor `~/.cursor/skills/` and GitHub Copilot `~/.copilot/skills/`. Every other agent is in the [full list of agents and folders](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

The script needs Node.js 18 or later, with no packages to install. Without Node the skill says so instead of guessing shadows.

## Use

- "Shadows for my cards. The page is #EFE9E1."
- "An elevation scale for #E6EEF7, light from the top right."
- "Softer shadows, Tailwind v4, page #FFFFFF, dark mode #141416."
- "Neutral shadows in hex for #F2F2F2."

The script also runs on its own:

```bash
node scripts/ukibori.mjs "#EFE9E1" --html
node scripts/ukibori.mjs "#E6EEF7" --light 45,40 --format tailwind
node scripts/ukibori.mjs "#FFFFFF" --dark "#141416" --softness 0.8 --format css
node scripts/ukibori.mjs "#F2F2F2" --no-tint --hex --format json
node scripts/ukibori.mjs --help
```

`--html` also writes the page (to your temp folder, or wherever `--out FILE` says) and prints its path last.

## What's inside

| File | What it does |
|---|---|
| `SKILL.md` | How the agent reads a request, which options to pass, and how to present the result |
| `scripts/ukibori.mjs` | The engine, the command line and the page, in one file with no dependencies. The engine is copied into the page as is |
| `tests/ukibori.test.mjs` | Tests for the engine, the exports, the command line and the match between page and command line. Run `node --test tests/` |

## Safety

- No network access, no hooks, no MCP server, no dependencies.
- `ukibori.mjs` reads the options you pass it and prints to stdout. With `--html` it writes one page, to your temp folder or the `--out` path, and nothing else. The page runs one script, for the light, the knobs and copying.

## Licence

MIT.
