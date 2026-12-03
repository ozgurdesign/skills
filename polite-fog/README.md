# polite-fog

An agent skill for answering emails without answering them.

Someone has invited you to their garden party, pitched you their side project, or asked "what do you honestly think?" You don't want to say yes. You can't say no, because you'll see them over the fence tomorrow. polite-fog writes the reply the British and the English Canadians have been sending each other for generations. It is warm and grateful, and it commits to nothing whatsoever.

> Thanks so much for the invite to the garden party, and for the little hand-drawn map. It's so nice of you to think of us.
>
> The new patio sounds lovely, and getting half the street into one back garden is no small thing. Let me see how the next few weeks shape up on my end.
>
> Hope the weather plays along!

Was that a yes? Read it again. Was it a no? Also no. The whole reply hangs on "let me see how the next few weeks shape up," a review of the calendar that never reports back.

## Why this exists

Ask a model for a kind reply to something you'd rather not do, and it writes a kind *refusal*, like a Dutch uncle. "I'm going to pass, I'm stretched thin." That passes for polite in the Netherlands. In Canada or the UK it is a door shut in someone's face, with a note taped to it explaining why.

Models are trained to be helpful, and helpful usually means clear. This skill keeps the warmth and confiscates the clarity.

## How a reply is built

1. Thanks that names the exact thing they sent, so they feel seen.
2. Praise pitched one notch below enthusiasm. "Such a great idea," never "count me in."
3. The hinge. One sentence pointing at a future with no date in it. "I'll keep it in mind."
4. A well-wish that asks nothing back, so the thread dies of natural causes.

Replies come in Canadian by default (earnest, a little apologetic) or British on request (drier, with room for irony). The skill never mixes the two, so nobody gets "so sweet" and "rather" in one breath.

## It reads fog too

Paste a message you received and ask what it means. Your manager's "With the greatest respect, it's a brave proposal. I'll bear it in mind." comes back translated, gently.

## What's inside

| File | What it does |
|---|---|
| `SKILL.md` | The reply shape, hinge phrases, register words, both dialects, the awkward cases, and when to stop fogging |
| `scripts/fogcheck.py` | A standard-library Python checker. `check` catches anything that would give the game away (refusals, reasons, commitments, verdicts, invitations to reply), and fails any draft without a recognized hinge (`--lenient` downgrades that to a warning for hand-written replies). `decode` explains a message you received. |
| `scripts/phrasebook.json` | 44 phrases with what they usually mean, how they work, and which side of the Atlantic says them |

## Install

polite-fog follows the open [Agent Skills](https://agentskills.io) format, so it works in Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot and the [rest of the list](https://agentskills.io/clients). Pick whichever is the least effort.

**Any agent, one command.** The [`skills` CLI](https://github.com/vercel-labs/skills) finds the agents you have installed and asks where to put it. It needs Node.js 22.20 or later. Add `-g` to install it for every project.

```bash
npx skills add ozgurdesign/skills --skill polite-fog
```

**Claude Code**, as a plugin:

```bash
/plugin install polite-fog --marketplace ozgurdesign/skills
```

If your version of Claude Code doesn't accept `--marketplace`, add the marketplace first:

```bash
/plugin marketplace add ozgurdesign/skills
/plugin install polite-fog@ozgur-skills
```

**Gemini CLI:**

```bash
gemini skills install https://github.com/ozgurdesign/skills.git --path polite-fog
```

**By hand.** Clone the repo and copy the folder into your agent's skills folder:

```bash
git clone https://github.com/ozgurdesign/skills.git
cp -R skills/polite-fog ~/.agents/skills/
```

That folder suits Codex, Cline, Pi, Warp and Zed. For other agents, swap in their folder:

| Agent | Global skills folder |
|---|---|
| Codex, Cline, Pi, Warp, Zed | `~/.agents/skills/` |
| Claude Code | `~/.claude/skills/` |
| Cursor | `~/.cursor/skills/` |
| Gemini CLI | `~/.gemini/skills/` |
| GitHub Copilot | `~/.copilot/skills/` |
| Goose | `~/.config/goose/skills/` |
| Kiro CLI | `~/.kiro/skills/` |
| OpenCode | `~/.config/opencode/skills/` |
| Windsurf | `~/.codeium/windsurf/skills/` |

Everyone else is in the [full list of agents and folders](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

The checker needs Python 3. An agent that can't run it checks the draft by hand, as `SKILL.md` describes, and the fog comes out the same.

## Use

- "Write a polite fog reply to this," then paste the message.
- "Draft a non-committal reply to this panel invite, British."
- "My manager wrote 'with the greatest respect, it's a brave proposal.' Is this a no?" (Yeah, no, for sure, hell yeah it is.)

The checker also runs on its own, for drafts you wrote yourself:

```bash
python3 scripts/fogcheck.py check draft.txt
python3 scripts/fogcheck.py decode received.txt
python3 scripts/fogcheck.py phrasebook
```

## When it won't fog

Fog is for invitations, pitches, favours and opinions. When someone needs a real answer to act on, fog costs them, and people from more direct cultures pay the most. Nobody has fogged their way out of a tax bill. So for money, contracts, health, safety, legal matters, deadlines other people depend on, or feedback you owe as a manager, the skill tells you so and writes a clear, kind reply instead.

## Safety

- No network access, no hooks, no MCP server, no dependencies.
- `fogcheck.py` reads the text you give it on stdin or as a file and prints to stdout. It has no other hobbies.

## Licence

MIT. Use it, fork it, or keep it in mind until you see how your week shapes up.
