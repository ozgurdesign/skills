---
name: polite-fog
description: Use when the user wants a warm, non-committal reply to an invitation, request, pitch, favour or "what do you honestly think?" that they don't want to accept and don't want to refuse out loud, in the British or English-Canadian register. Also use when the user pastes a message they received and asks what a polite British or Canadian phrase really means. Triggers on "polite fog", "non-committal reply", "say nothing nicely", "stall politely", "put them off nicely", "fob them off", "be politely vague", "Very British Problems", "is this a polite no", "what does this British phrase mean". Do not use when the user asks for a clear refusal, or only wants British or Canadian spelling.
license: MIT
---

# Polite fog

Polite fog is a reply in the British and English-Canadian register. It is warm, it praises, and it commits to nothing. The reader feels liked and cannot say whether the answer was yes or no. Nothing in it is a lie and nothing in it is a decision.

Left alone, a model tries to be kind *and* clear ("I'm going to pass, I'm stretched thin"). That is the failure this skill corrects. Clarity is the one thing the fog withholds.

Two modes. Both use `scripts/fogcheck.py`, which lives in this skill's own folder (the folder that holds this SKILL.md), not in the user's project. Run it by that full path. In Claude Code that is `python3 ~/.claude/skills/polite-fog/scripts/fogcheck.py check`. Other agents keep skills in their own folder.

- **Write.** The user has a message to answer. Draft the fog (below).
- **Decode.** The user received a message and wants to know what it means. Run `fogcheck.py decode` on it and explain the matches (see Decode).

## Write

### The shape

Every reply has these four parts, in this order, and nothing else.

1. **Thanks, made specific.** Name the exact thing they sent or said (the invitation, the photos, the feature). Use only details from their message. Never say you read, watched or tried something unless the user said they did.
2. **Understated praise.** Praise the idea, the effort or the person, pitched one notch below enthusiasm (register words below). Praise is never tied to a promise to join, use or attend.
3. **The hinge.** One sentence that points at an undefined future and contains no verb of commitment. This is where the answer would go, and instead it is fog. If the message asks several things (feedback *and* coffee), one hinge covers all of them.
4. **A closing well-wish that asks nothing.** It ends the thread. Any well-wish works ("All the best with it!"). No question, no "let me know", no date.

Three to six sentences in all. Short reads as busy and pleasant. Long reads as a confession.

### Hinges

| Hinge | Sounds like | Does |
|---|---|---|
| "I'll take a closer look once things settle down a bit." (Canadian) / "I'll have a proper look once things settle down." (British) | A yes, later | No date, and things never settle |
| "I'll keep it in mind." | Interest | Leaves nothing to follow up on |
| "Let me see how the next few weeks shape up." | A pending yes | Defers to a calendar that never reports back |
| "I'll be curious to see where you take it." | Engagement | Hands the next move back to them |
| "We should definitely do something soon!" (Canadian) / "Do let's try to find a date." (British) | Warmth | Nobody proposes the date |

More, with their conventional readings, are in `scripts/phrasebook.json` (role `hinge`).

### Register words

| Canadian | British | Not |
|---|---|---|
| so nice, such a great idea, really cool, no small thing | lovely, rather nice, a wonderful idea, clever, no small undertaking | amazing, love it, can't wait, count me in |
| "sounds like such a great community" | "sounds like a lovely community" | "I'll join" |
| "what a neat approach" | "a really interesting approach" | "I'd use this" / "it's not for me" |
| "so sweet of you to think of me" | "very kind of you to think of me" | "I'd be honoured" / "I'll pass" |

### Dialect

- **Canadian** (default). Earnest, warm, a little apologetic. "Sorry for the slow reply!" "That sounds like so much fun." Canadian spelling (colour, centre).
- **British.** Drier and more understated, with room for gentle irony. "Rather nice." "Not bad at all." British spelling (colour, centre, -ise allowed).

Use the dialect the user names. Otherwise follow the user's own spelling and setting. If neither settles it, use Canadian. The sender's dialect never changes this. A Canadian replying to someone in the UK still writes Canadian. Keep one dialect per reply: "proper", "rather" and "do let's" are British, and "so sweet", "neat" and "touch base" are Canadian.

### Fog breakers

Each of these answers the question. If one appears, rewrite that sentence into a hinge.

- **Refusals.** No, pass, decline, won't, can't, not for me, unfortunately, I'm afraid.
- **Reasons.** "I'm stretched thin", "I don't have time", "I'm not taking on X". A reason is a refusal with an alibi.
- **Commitments.** Yes, I'll join, count me in, see you there, any day, date or time.
- **Verdicts.** "It isn't for me", "it's mediocre", "here's my feedback", "to be honest".
- **Invitations to reply.** Questions, "let me know", "tell me more", "keep me posted".

### Hard cases

| Situation | Move |
|---|---|
| "What do you honestly think?" | Praise one specific detail from their message (or the effort, if the message gives none), then "I'll be curious to see where you take it." No verdict, good or bad. |
| An event date (panel, RSVP) | "Kind of you to think of me. Let me see how next month shapes up." Then let it lapse. An event date is not a dependency, so this is still fog. |
| They follow up | Same register, shorter. "Still meaning to! I'll take a closer look once things settle down a bit." Never add a reason, including "it's been hectic." |
| They push for a straight yes or no | The fog has run out. Tell the user, and offer a short, kind, clear answer instead. |

### When not to fog

Fog is for invitations, pitches, favours and opinions. When someone needs a real answer to act on, fog costs them, and people from direct cultures and newcomers pay most. If the message involves any of these, say so to the user in one line and offer a clear, kind reply instead of fog:

- money owed, contracts, health, safety or legal matters
- a deadline that someone else's work depends on
- feedback the user owes as a manager, teacher or reviewer

Skip `fogcheck.py` for these replies. A clear reply is meant to break the fog.

### Check, then hand over

1. Run `fogcheck.py check` on the draft (pass it on stdin or as a file). Fix every `BREAKER` and `NO KNOWN HINGE` line, then run it again until it prints `CLEAN`. For `NO KNOWN HINGE`, use a hinge from `scripts/phrasebook.json`. The hinge rule also catches refusals the breaker patterns miss, so don't work around it. If you can't run Python, check by hand, sentence by sentence, against the Fog breakers list. Any question mark counts. Then confirm one hinge is present. For example:

   > Thanks so much for the invite to Thursday's panel! I'd love to come, but things have been hectic. Let me know if anything changes?

   This draft has a commitment ("I'd love to come"), a reason ("things have been hectic"), an invitation to reply ("Let me know" and the question mark), and no hinge. Rewritten:

   > Thanks so much for the invite to Thursday's panel! It sounds like such a great lineup. Let me see how the next few weeks shape up.
2. Read it as the recipient. If you can tell whether the answer was yes or no, it failed.
3. Give the user the draft, then one line naming the hinge sentence, so they know what carries the reply.

### Examples

A neighbour invites the user to a garden party. The user would rather not go.

**Canadian**

> Hi Pat,
>
> Thanks so much for the invite to the garden party, and for the little hand-drawn map. It's so nice of you to think of us.
>
> The new patio sounds lovely, and getting half the street into one back garden is no small thing. Let me see how the next few weeks shape up on my end.
>
> Hope the weather plays along!

Hinge is "Let me see how the next few weeks shape up on my end."

**British**

> Dear Pat,
>
> Thank you for the invitation to the garden party, and for the hand-drawn map. Very kind of you to think of us.
>
> The new patio sounds lovely, and the roses must be looking splendid by now. I'll have to see how the diary looks nearer the time.
>
> Do hope the weather holds.

Hinge is "I'll have to see how the diary looks nearer the time."

## Decode

1. Run `fogcheck.py decode` on the received message.
2. For each match, give the phrase, its usual reading and its register. Readings are conventions, not certainties. Say what in the message (a date, a follow-up question, an exclamation mark) would change the reading.
3. End with a one-line overall read: likely yes, likely no, or genuinely open.
4. If nothing matches, read the message for deferral without a date, praise without action, and missing reasons. Those are fog even when the wording is new.
