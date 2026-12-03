#!/usr/bin/env python3
"""fogcheck: lint a polite-fog draft, or decode fog in a message you received.

  python3 fogcheck.py check  [FILE]   # default; reads stdin when FILE is omitted
  python3 fogcheck.py check --lenient [FILE]   # a missing known hinge only warns
  python3 fogcheck.py decode [FILE]   # explain warm/indirect phrases in a received message
  python3 fogcheck.py phrasebook      # print the phrasebook as a Markdown table

check exits 1 when the draft contains a "fog breaker" (a refusal, a reason, a
commitment, a verdict or an invitation to reply), or has no recognized hinge.
The hinge rule catches refusals the patterns miss; with --lenient it only warns,
for checking hand-written replies that use an idiom the phrasebook doesn't list.
Exit 2 means the input could not be read.
Standard library only. Reads local text, writes to stdout, no network.
"""

import json
import re
import sys
from pathlib import Path

PHRASEBOOK = Path(__file__).with_name("phrasebook.json")
MAX_BYTES = 256 * 1024
MAX_SENTENCES = 6  # SKILL.md asks for three to six

DAYS = r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"

# Each breaker answers the question the fog is meant to leave open.
BREAKERS = {
    "refusal": [
        r"\b(I'?ll|I will|I'?m going to|going to|I have to|I'?ll have to|I must|I'?d better) (have to |need to )?(pass|bow out|sit (this|it) out|skip|give (it|this|that) a miss|leave it)\b",
        r"\bpass on (this|that|it|the)\b", r"\bbow(ing)? out\b", r"\bsit this one out\b", r"\bgive (it|this|that) a miss\b",
        r"\b(say|saying) no\b", r"\bdecline\b", r"\bdecided (not to|against)\b", r"\b(I'?m|we'?re|count me) out\b",
        r"\bwon'?t be (able|joining|coming|attending|taking)\b", r"\b(can'?t|cannot) (make it|join|come|attend|do it|commit|take)\b",
        r"\bsit(ting)? out\b", r"\bunavailable\b", r"\bstep(ping)? (back|away|aside) from\b", r"\bturn(ing)? (it |this |that |you )?down\b",
        r"\bopt(ing)? out\b", r"\bnot able to\b",
        r"\b(unfortunately|regrettably|sadly)\b", r"\bI'?m afraid\b", r"\bI regret\b", r"\bunable to\b",
        r"\bnot (really |quite )?(interested|for me|my (thing|scene|cup of tea))\b",
        r"\b(isn'?t|is not|not) (realistic|feasible|doable|possible|on the cards)\b",
    ],
    "reason": [
        r"\b(because|due to)\b",
        r"\b(don'?t|do not) have (the )?(time|bandwidth|capacity|budget)\b", r"\bno (time|bandwidth|capacity)\b",
        r"\b(too busy|swamped|slammed|snowed under|flat out|overloaded|run off my feet|stretched( too)? thin)\b",
        r"\b(swallowed|eaten) (me|up)\b", r"\bnot taking on\b", r"\bat capacity\b",
        r"\b(my plate is|plate'?s) (full|overflowing)\b", r"\btoo much on my plate\b",
        r"\b(isn'?t|not) in the budget\b", r"\bcan'?t afford\b",
        r"\b(things have been|it'?s been|I'?ve been) (rather |a bit |so |pretty )?(hectic|mad|crazy|slammed|busy|manic)\b",
    ],
    "commitment": [
        r"\bcount me in\b", r"\bsign me up\b", r"\bI'?ll be there\b", r"\bsee you (there|then|on|at)\b",
        r"\byes to\b", r"\b(yes|absolutely|definitely),? (I'?ll|I would|I'?d|please)\b",
        r"\bI'?m (so )?in([.!,]| for (sure|it|this|that)\b)", r"\bI'?ll (join|come|attend|use it|sign up|speak|do it)\b",
        r"\bI'?d love to (join|come|speak|attend|help)\b(?![^.!?]{0,40}\b(once|when|if|some ?time|at some point)\b)",
        r"\b(happy|glad|delighted) to (take|do|help|join|come|speak|review|read|chat|meet)\b",
        r"\b(works|suits) (for )?(me|us)\b", r"\b(thrilled|excited|keen) to (join|come|speak|attend|help|be there)\b",
        r"\b(I'?m|I am|count me) on ?board\b", r"\bcount on me\b", r"\bI (will|shall) (attend|join|come|speak|do it|be there)\b", r"\bI'?m free\b", r"\bexpect (something|it|notes|a draft)\b",
        rf"\b(free|available|meet|catch up|join|come|speak|by|see you|do|going on|be there on|read it|send) (on |this |next )?{DAYS}\b(?!'s\b)",
        rf"\b{DAYS} (morning|afternoon|evening|night)\b",
        r"\b(tomorrow|tonight|this weekend)\b", r"\b\d{1,2}(:\d{2})? ?(am|pm)\b", r"\bat (ten|eleven|noon|midday|\d{1,2})\b",
        rf"\b{MONTHS} \d{{1,2}}(st|nd|rd|th)?\b", rf"\b\d{{1,2}}(st|nd|rd|th)? (of )?{MONTHS}\b", r"\bweek of the \d",
        r"\bby (noon|midday|tonight|tomorrow|(the )?end of (the |this |next )?(week|month|day))\b",
    ],
    "verdict": [
        r"\bisn'?t (really )?for me\b", r"\bmediocre\b", r"\b(honestly|frankly|candidly)\b", r"\bto be (honest|frank|blunt)\b",
        r"\bmy (honest )?(feedback|opinion|verdict|take) (is|would be)\b",
        r"\bI (didn'?t|don'?t) (like|love|get)\b", r"\bI (love|loved|adore|adored) (it|this|that)\b",
        r"\bhere'?s what I'?d change\b", r"\b(needs|need) (a lot of |some )?work\b", r"\btoo (cluttered|stiff|long|busy)\b",
        r"\b(drags|didn'?t land|lost me|falls flat|doesn'?t work)\b", r"\bbest thing I'?ve\b",
        r"\bwould(n'?t| never| not) use\b", r"\bI'?d (happily |gladly )?(use|buy|pay for)\b",
    ],
    "reply-invitation": [
        r"\blet me know\b", r"\bkeep me (posted|in the loop|updated)\b", r"\btell me (more|about)\b", r"\bget back to me\b",
        r"\bdrop me a (line|note)\b", r"\bwhat do you think\b", r"\bany time (this|next) week\b",
        r"\bshout if\b", r"\bgive me a (shout|call|ring|bell)\b", r"\bping me\b", r"\breach out (if|when|anytime)\b",
        r"\bsend me (the )?(dates|details|times|link|info)\b",
    ],
}
BREAKERS = {kind: [re.compile(p, re.I) for p in pats] for kind, pats in BREAKERS.items()}

# General deferral language. A hinge points at an undefined future, so any of these
# counts alongside the phrasebook's hinge entries.
DEFERRAL_CUES = re.compile(
    r"\b(at some (point|stage)|some ?day|one of these days|down the (road|line)|in due course|"
    r"in time\b|eventually|another (time|season|day|year)|when the time is right|the right (moment|time)|"
    r"(see|wait and see) (how|what|where|if)|cross that bridge|paths (will |might |may )?cross|stars align|"
    r"keep (it|this|that|the idea) (in mind|warm|on the back burner)|mull (it|this|that) over|"
    r"sit with (it|this|that)|turn (it|this|that) over|let (it|this|that) percolate|"
    r"shake out|unfolds?|(weeks|months|season) (ahead|bring)|when things (calm|quiet|settle|clear up)|"
    r"once the dust (settles|clears)|when I get a (free |spare )?(moment|minute|chance)|"
    r"when the (calendar|diary|schedule) (clears|frees up|opens up)|look at (my|the) (calendar|diary)|"
    r"digest (it|this|that)|circle (back|around) (after|once|when|later|in)|"
    r"(look|circle) back (to|on) (it|this|that) (later|sometime|at some point))",
    re.I,
)


def normalize(text):
    """Straighten typographic apostrophes and quotes so the patterns match text pasted from mail or docs."""
    return (text.replace("’", "'").replace("‘", "'")
                .replace("“", '"').replace("”", '"'))


def load_phrasebook():
    with PHRASEBOOK.open(encoding="utf-8") as fh:
        entries = json.load(fh)["entries"]
    for e in entries:
        e["rx"] = re.compile(e["pattern"], re.I)
    return entries


def read_text(path):
    try:
        if path and path != "-":
            p = Path(path)
            if p.stat().st_size > MAX_BYTES:
                raise ValueError(f"input is over {MAX_BYTES // 1024} KB")
            data = p.read_bytes()
        else:
            data = sys.stdin.buffer.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError(f"input is over {MAX_BYTES // 1024} KB")
        return normalize(data.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as err:
        print(f"fogcheck: cannot read input ({err})", file=sys.stderr)
        sys.exit(2)


def body_lines(text):
    """Yield (line number, line) for non-empty lines, with quote markers removed."""
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip().lstrip(">").strip()
        if s:
            yield n, s


def check(text, strict=True):
    text = normalize(text)
    hinges = [e["rx"] for e in load_phrasebook() if e["role"] == "hinge"]
    problems = []
    for n, line in body_lines(text):
        for kind, patterns in BREAKERS.items():
            for rx in patterns:
                m = rx.search(line)
                if m:
                    problems.append((n, kind, m.group(0), line))
        if "?" in re.sub(r"https?://\S+", "", line):
            problems.append((n, "reply-invitation", "contains a question", line))
    has_hinge = any(h.search(text) for h in hinges) or bool(DEFERRAL_CUES.search(text))
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) > 2]

    for n, kind, hit, line in problems:
        print(f"BREAKER  line {n}  [{kind}]  \"{hit}\"\n         {line}")
    if not has_hinge:
        label = "NO KNOWN HINGE" if strict else "NO KNOWN HINGE  (warning)"
        print(f"{label}  No recognized deferral found. Use a hinge from phrasebook.json, or check by reading.")
    if len(sentences) > MAX_SENTENCES:
        print(f"LONG     {len(sentences)} sentences, counting greeting and sign-off. Aim for three to six. (Warning only.)")
    if not problems and (has_hinge or not strict):
        print("CLEAN    No fog breakers found." + ("" if has_hinge else " Hinge not recognized, check it by reading."))
    return 1 if problems or (strict and not has_hinge) else 0


def decode(text):
    text = normalize(text)
    entries = load_phrasebook()
    found = 0
    for n, line in body_lines(text):
        for e in entries:
            m = e["rx"].search(line)
            if m:
                found += 1
                print(f"line {n}  \"{m.group(0)}\"\n  usually means: {e['usually_means']}\n"
                      f"  mechanism: {e['mechanism']}  register: {e['register']}")
    if not found:
        print("No phrasebook matches. The message may still be indirect; read it for deferral without a date.")
    return 0


def phrasebook_md():
    print("| Phrase | Usually means | Mechanism | Register | Role |\n|---|---|---|---|---|")
    for e in load_phrasebook():
        print(f"| {e['phrase']} | {e['usually_means']} | {e['mechanism']} | {e['register']} | {e['role']} |")
    return 0


def main(argv):
    lenient = "--lenient" in argv
    argv = [a for a in argv if a != "--lenient"]
    cmd = argv[1] if len(argv) > 1 and argv[1] in {"check", "decode", "phrasebook"} else "check"
    rest = argv[2:] if len(argv) > 1 and argv[1] == cmd else argv[1:]
    if cmd == "phrasebook":
        return phrasebook_md()
    text = read_text(rest[0] if rest else None)
    return check(text, strict=not lenient) if cmd == "check" else decode(text)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
