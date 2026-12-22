# Deformalization skill: design

22 December 2026. Built: the pitfall search, the blind reading, the comparisons, the conclusions, their checks, and the
document. Not built: the round trip (step 5) and the whole-paper scope.

## Purpose

Let a mathematician who does not read Lean check that a formalization says what the paper says.
The first version, written for the author's library Lean4MFG, tied each Lean declaration to the paper's
text, byte for byte. It did not check the human readings. This one adds that check.

To use it, read `README.md` and `SKILL.md`. This file has the reasons.

## Decisions taken

| Question | Decision |
|---|---|
| Scope | The challenge by default. The whole paper is optional. |
| Blind reading and comparisons | Every available model, separately: Codex, Gemini and Claude. |
| The paper's text | Sent to the models only for the comparisons, and only if the owner agreed for that paper. |
| Pitfall search | The first step. Every available model, Claude included. |

## Scope

- **Challenge (default):** every declaration of `Challenge.lean`: definitions, structures and target theorems.
- **Whole paper (optional):** also the supporting results proved in the solution that correspond to
  statements in the paper, and a list of the paper's results that have no Lean counterpart.
- **Proof reading (optional, separate switch):** structured proofs of chosen theorems, made with
  readback. "Whole paper" does not turn this on: the proofs of one paper can take tens of thousands of
  lines of Lean.

## Procedure

| Step | Who | Sees | Produces |
|---|---|---|---|
| 0. Pitfall search | every model, then Claude to verify | the challenge, with its comments | `pitfalls/pitfalls.json` |
| 1. Packet | program | challenge | the Lean code without comments and with names hidden |
| 2. Blind reading | every model, separately | the packet only | `readings/blind.json` |
| 3. Readings | Claude | blind readings, Lean, paper | `paper_map.json`, `statement-audit.md` |
| 3b. Comparisons | every model, separately, then Claude to settle | its own blind reading, the human readings, Lean, paper | `comparison/comparison.json` |
| 3c. Conclusions | every model, separately, then Claude to add notes | the challenge, the paper, its own comparison | `conclusions/conclusions.json` |
| 4. Document | program | all of the above | `deformalization.tex`, PDF, `manifest.json` |
| 5. Round trip | a fresh agent, then Lean | readings only, then the challenge | `roundtrip.json` |
| 6. Judgement | a mathematician | the PDF and the audit | the verdict |

### 0. Pitfall search

Checking a statement against the paper and checking it for Lean's own traps are different tasks, so
they have different prompts. A trap found late means changing the challenge and starting again, so
this step comes first.

A program marks the operations that can return a default value. Each model gives a verdict on every
mark, on each of twelve kinds of pitfall for every theorem, and reports findings with the exact code
and an example. A program refuses an incomplete answer. The findings are claims: Claude verifies
each, in Lean when possible.

The models see names and comments here. In a test with ten errors planted in the definitions of a real
challenge, Codex read all ten correctly with names and comments and without them, and only with them could it
say that the code contradicts its comment.

**Tests, 22 December 2026.** Codex, Gemini and Claude each found all eight traps planted in a copy of
a real challenge, which compiles: a missing derivative condition, contradictory hypotheses, division
and subtraction of natural numbers, a radius chosen after the sequence, a radius that may be negative,
a supremum over too many times, and an assumed conclusion. On the real challenge they made ten claims,
about three points, all harmless and nine of them about the same theorem. These traps were single
changes that contradict the comments around them, so a trap that the comments share is untested.

### 1. Packet

Comments and docstrings are removed, because they often state the intended meaning. The reading has
two stages, because a name says what the author meant, not what the code says:

1. **Definitions:** the names of all the file's definitions and structure fields are hidden.
2. **Theorems:** the theorem's name is hidden. The definitions it uses have their real names, each
   with the reading that stage 1 gave it.

The table of names is kept outside the prompts. Mathlib names and the names of variables stay. The
PDF shows only the real names.

### 2. Blind reading

The reader cuts each declaration into consecutive pieces of at most 240 characters and explains each
one. A program checks that the pieces, joined, are the whole declaration. So no argument, hypothesis
or quantifier can be left out unnoticed. The reader also describes the declaration as a whole, with:

- every argument, hypothesis and structure field, in Lean's order;
- what each constant may depend on, from the order of the quantifiers;
- every default value that could matter (derivative, integral, supremum, division by zero).

The readers work separately, and the second stage of each rests on its own definitions. Where they
disagree, at least one is wrong or incomplete, and the comparison settles it with the code. Agreement
proves nothing, but makes a slip less likely.

The document records which models were used. The prompt holds all the reader needs, so each runs in an
empty folder. Codex and Claude have no tools. Antigravity can't remove its own: rules refuse commands,
files and pages, a web search would go through, and the check refuses an answer whose log shows one. With any of
them, the Lean statements leave this machine; in this step the paper's text does not.

### 3. Readings and comparisons

Claude compares each blind reading with the paper and classifies it: same, stronger, weaker,
different, or no counterpart. Each difference goes into `statement-audit.md` with line numbers on
both sides. A blind reading is corrected only against the Lean, never to agree with the paper, and
the original is kept.

Then every model compares, separately: each human reading with the Lean and with its own blind reading,
and each declaration with the whole paper. One model alone would be the weakest step, the more so when
it is the one that runs the process. A program checks that every declaration has a verdict and that the
quotations exist. Each claim is settled with the texts, and never by counting models, because models can
share a mistake. A corrected reading is compared again.

**Test, 22 December 2026.** On an invented challenge of four declarations, with three wrong readings and
two changes in the paper, each of the three models found all five errors, and none objected to the
reading that was right.

**First use, 22 December 2026.** On a paper's challenge of 84 declarations, Claude alone had found nothing
to correct. The three models, separately, led to corrections in 11 readings, all about default values, and in three
notes. Codex made 11 of the 15 claims about the readings, and Claude none.

### 3c. Conclusions

The comparisons go declaration by declaration, and give no judgement of the whole. So each model also
writes one, on a template: faithful or not, the definitions, each theorem, restrictions, generalizations,
what isn't formalized, comments, and what to check by hand.

- A model sees the challenge, the paper and its own earlier findings. It doesn't see another's, the
  settlement of the claims, or the document's readings: otherwise the conclusions would not be independent.
- A program checks the form, the names, the quotations, and that the verdicts agree with each other.
- The words are printed as written. A correction is a separate, signed note, so that a reader can tell
  the model's judgement from ours.

**Tests, 22 December 2026.** On the invented challenge with two changes in the paper, and no earlier
findings, all three models found both, and that one of them makes the paper's theorem false. On the paper of the
first use, two concluded `faithful` and one `faithful with differences`. Two notes correct slips, a wrong number and a
uniqueness that the Lean doesn't state, and one explains the different verdict.

### 4. Document

Every document has the same form, and `deformalize.py make` writes all but the readings:

- an opening section generated from the records of the steps (`scripts/process.py`), so that it can't
  describe a step that wasn't done: the main results with their place in both texts, how to read an
  entry, how the document was made and by which models, what the pitfall search found, and what was
  checked and what was not. `validate` generates it again and compares;
- the entries, with each passage printed in the first entry that cites it, and links back from the others;
- an index of the passages, the full listing, and optionally the paper, appended with working links.

The style, the paper's macros and its theorem names come from the program, not from each paper's map.

### 5. Round trip, target theorems only

The idea is readback's (see "What is reused").

A fresh agent gets the readings and the names and types of the challenge's definitions, and writes
each target theorem in Lean. Lean then compares it with the original:

| Outcome | Meaning |
|---|---|
| identical by definition, or proved equivalent | the reading carried the statement |
| one direction proved | look for a lost or added hypothesis |
| unresolved | says nothing about the reading |
| refuted | the reading, or the rewriting, is wrong |

This tests the readings of the theorems. It does not test the readings of the definitions, which
the agent uses by name.

## What is checked, and what is not

| Checked by program | Not checked by program |
|---|---|
| Lean excerpts and paper passages, byte for byte | that the words of a reading are right |
| every declaration has an entry | that the right passage was chosen |
| every piece of every declaration has an explanation | that the explanation is correct |
| links and paper numbers | that the challenge is faithful to the paper |
| the checker itself, on copies broken on purpose | proof sketches |

The document says this on its first pages. A passing validation is never reported as fidelity.

## What is reused

- **From the author's earlier work:** the first `deformalize.py` and the format of `paper_map.json`, written for
  Lean4MFG, and the front table, the audit and `append_paper.py`, written for one paper and made general.
- **From readback:** ideas, not code. B. Naskręcki, *Readback: reading compiled Lean developments back
  into mathematics*, version 0.11.2 (commit `d6037a4`, 0BSD), 2026, <https://github.com/nasqret/readback>.
  - *Coverage:* the pieces must make up the whole Lean text. Readback asks it of proofs, and this tool of
    statements.
  - *The signature rule:* every argument and hypothesis is accounted for, in Lean's order. Here the
    reader is asked for it, and coverage takes the place of a separate check.
  - *Testing the checker* on copies broken on purpose.
  - *The round trip* (step 5): Lean written again from the reading alone and compared in Lean, with
    much the same outcomes. Not built here.
  - Proof reading would call readback itself.

## Folders

In each paper:

```
<Paper>/
├── palomar/             the Palomar submission, a repository of its own
└── deformalization/
    ├── deformalization.pdf, .tex, manifest.json, validation.json, README.md
    ├── paper_map.json, statement-audit.md
    ├── pitfalls/        the pitfall search: pitfalls.json, pitfalls.md
    ├── readings/        the blind readings: blind.json
    ├── comparison/      the comparisons: comparison.json, comparison.md
    ├── conclusions/     each model's conclusion: conclusions.json, conclusions.md
    ├── inputs/          the paper's .aux and .pdf, when a copy was compiled
    ├── sources/         frozen copies of the challenge and the paper
    └── build/           what LaTeX leaves
```

- `pitfalls/`, `readings/`, `comparison/` and `conclusions/` have one subfolder for each model, with the prompts, the
  unedited answers, the logs, and the model's name and date.
- `/palomar/` and `/deformalization/` are ignored, in the paper's `.gitignore` or `.git/info/exclude`.
- `deformalization/` holds manuscript text. It stays private until the paper is public.

## State

Done: the tool, the pitfall search, the blind reading, the comparisons, the conclusions, the standard document,
the invented example, and the first use on a real paper.

Not done:

- the round trip (step 5), for the target theorems;
- a second real paper;
- a test on a system other than macOS.

## Open point

**Whole paper:** is the meaning above right, that is, all the paper's formalized statements but not their proofs?
