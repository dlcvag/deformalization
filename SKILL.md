---
name: deformalization
description: Write a deformalization of a paper's standalone Lean challenge — a search for Lean pitfalls by every available model, a blind reading of every declaration by every available model, separate comparisons by the same models of the readings with the Lean and of the Lean with the paper, and a PDF that prints each declaration's exact Lean code beside its human reading and the verbatim passages of the paper, with programs that check the coverage and the quotations. Use this whenever someone asks for a deformalization, a deformalization appendix or PDF, a human-readable account of what a challenge states, a blind reading of Lean statements, a check of a challenge for junk values, vacuous hypotheses or other Lean pitfalls, a declaration-by-declaration comparison of a challenge with its paper, or a document for a mathematician to check a challenge against the paper, even if they don't say "deformalization". It isn't for proving, for auditing proofs, or for exporting a formalization.
---

# Deformalization of a challenge

A deformalization lets a mathematician who doesn't read Lean check that a challenge says what the paper
says. The challenge is the standalone `Challenge.lean`: definitions and theorems, with `sorry` for each
proof. The result is a PDF with

1. **an opening section**, the same in every deformalization: what is covered, how to read it, how it was
   made, what each model concludes, what was found, what was checked and what was not. A program writes it from the records of the
   steps. **Never write or edit it by hand.** A step without a record is printed as not done;
2. **an entry for every declaration**, in the challenge's order: (a) the exact Lean code, (b) a human
   reading, (c) the passages of the paper, verbatim, with the paper's own numbers. Each passage is
   printed once, in the first entry that cites it, and later entries link back;
3. **an index of the passages, the complete challenge**, and optionally the paper's PDF.

## Rules that hold throughout

- **Ask the owner before you send the paper's text** (steps 7 and 8), for each paper. Agreement for one paper isn't
  agreement for another. If the owner calls the challenge confidential, ask before step 2 too.
- **The models work separately.** Never show one another's answers, and never give a blind reader the
  paper, the comments, the table of names or any description of the challenge.
- **What the models say are claims.** Settle each with the code and the paper, never by counting models.
- **Never change the challenge or the paper.** Report what is wrong, with an example. The owner decides.
- **Never edit a model's answer.** Put your verdicts in the merged file.
- **Git must ignore `deformalization/`**, in every repository that contains it, because it holds the paper's
  text. For an Overleaf clone, add `/deformalization/` to the paper's `.gitignore`, or to
  `.git/info/exclude` when the coauthors' project shouldn't change. Nothing from it goes into this skill's
  repository.

## Before you start

`<skill>` below is the folder of this file, and `<folder>` is `<Paper>/deformalization`. Write both out in
full, in quotes if they have spaces. Every script takes `--help`. Needed: Python 3.9 or later, LuaLaTeX, and
at least one of `codex`, `agy` and `claude`, signed in. Appending the paper needs `pypdf`.

**Scope.** By default, every declaration of `Challenge.lean`. If the owner asks for the whole paper (also the
supporting results, and what has no Lean counterpart), say that no tool does this yet, and agree on the
steps first.

The commands that ask models (`run`) take minutes on a real challenge: start them in the background. They
ask every model at once. You may run steps 2 and 4 at the same time to save time. If a confirmed pitfall then
changes the challenge, the blind reading has to be done again.

**If a `run` stops, or an answer is refused**, give the same command again: only what is missing or
refused is asked again. `check` with the same folder lists what is missing. Don't run `packet` while a `run`
is going.

## Steps

### 1. Collect the sources

- **The challenge**, `Challenge.lean`.
- **The paper's LaTeX source**, in the version that was formalized. Ask if you aren't sure which it is.
- **Its `.aux` file**, for the paper's numbers. If there isn't one, compile a copy of the source outside the
  paper's folder, twice, and keep the `.aux` and the `.pdf` in `<folder>/inputs/`. Check that the log has no
  errors: LaTeX can write an `.aux` without numbers after one. To append the paper, its PDF must be made with
  `hyperref`. If the paper doesn't load it, load it in the copy, or leave the PDF out. Otherwise `make`
  reports a link to a `manuscript.page` that doesn't exist.

### 2. Search for pitfalls

Every model looks for statements that don't say what they appear to say: a supremum that is 0 because the
set is unbounded, hypotheses that nothing satisfies, a constant that may depend on too much.
`references/pitfalls.md` has the twelve kinds.

```bash
python3 "<skill>/scripts/pitfalls.py" packet <Challenge.lean> <folder>/pitfalls
```

```bash
python3 "<skill>/scripts/pitfalls.py" run <folder>/pitfalls
```

```bash
python3 "<skill>/scripts/pitfalls.py" merge <folder>/pitfalls
```

A program marks each operation that can return a default value, and refuses an answer that skips a mark.

### 3. Verify the claims

Read `pitfalls/pitfalls.md`, and settle each claim as `references/verify.md` says, in Lean when you can. Write
its `status` and `reason` in `pitfalls/pitfalls.json`, and run `merge` again. **A confirmed pitfall that
changes what a theorem says goes to the owner, and the rest waits.**

### 4. Get the blind readings

Do this before you write any reading. Someone who knows the paper tends to describe what the paper says,
and misses the place where the Lean says something else.

```bash
python3 "<skill>/scripts/blind.py" packet <Challenge.lean> <folder>/readings
```

There are two stages: the definitions, with every name hidden, then the theorems, where each definition has
its real name and the reading that the same model gave it.

```bash
python3 "<skill>/scripts/blind.py" run <folder>/readings --stage 1
```

```bash
python3 "<skill>/scripts/blind.py" theorems <folder>/readings
```

```bash
python3 "<skill>/scripts/blind.py" run <folder>/readings --stage 2
```

```bash
python3 "<skill>/scripts/blind.py" merge <folder>/readings
```

`merge` writes `blind.json`, with the real names and the readings side by side. The check establishes that the
model's pieces, joined, are the whole declaration. It doesn't establish that an explanation is right.

### 5. Audit the statements

Compare the blind readings with the Lean and with the paper, declaration by declaration, and write
`<folder>/statement-audit.md`, as sections 1 to 3 of `references/compare.md` say. A difference that changes what a
theorem says goes to the owner at once.

### 6. Write the readings and choose the passages

This finds the declarations and proposes the passages whose labels the challenge's comments name:

```bash
python3 "<skill>/scripts/deformalize.py" start <Challenge.lean> <paper.tex> <paper.aux> <folder>
```

Then fill in `<folder>/paper_map.json`. Its format is in `references/paper-map.md`, and how to write a reading
is below. A passage is a range of whole lines of the source: a complete environment, or an equation with
the sentence that introduces it, never a fragment that doesn't compile on its own.

### 7. Have every model compare

Each model compares every human reading with the Lean and with its own blind reading, and every declaration
with the whole paper. **This sends the readings and the paper's text. `--send-paper` says that the owner
agreed, for this paper.** If the owner refuses, skip the step, and the document says that it wasn't done.

```bash
python3 "<skill>/scripts/compare.py" packet <folder>
```

```bash
python3 "<skill>/scripts/compare.py" run <folder> --send-paper
```

```bash
python3 "<skill>/scripts/compare.py" merge <folder> --by "<who settles>"
```

Settle every claim in `comparison/comparison.json`, as section 4 of `references/compare.md` says. If you
correct a reading or a note, give the three commands again: only what changed is asked again, and earlier
claims stay on record. Repeat until `merge` reports nothing to verify, then run `merge` once more after the
last status that you write.

### 8. Get each model's conclusion

Each model writes a conclusion on the whole, on the template of `references/conclusion.md`: is the
formalization faithful, are the definitions, are the theorems, what is restricted or generalized, what isn't
formalized, other comments, and what to check by hand first. Do this after the claims of step 7 are settled.
It sends the paper's text again, so it needs the same agreement.

```bash
python3 "<skill>/scripts/conclude.py" packet <folder>
```

```bash
python3 "<skill>/scripts/conclude.py" run <folder> --send-paper
```

```bash
python3 "<skill>/scripts/conclude.py" merge <folder> --by "<who checks>"
```

Read `conclusions/conclusions.md`, and check each statement of fact with the code and the paper: the
numbers of the results, the hypotheses, what is said to follow. **The document prints the conclusions as the
models wrote them, so never edit one.** Where one is wrong or could mislead, add a sentence to that model's
`notes` in `conclusions/conclusions.json`, in plain text, and run `merge` again: the note is printed under it,
with the name given to `--by`. Don't add a note only because you would judge differently. Something new and
real that a conclusion finds goes back to step 7, or to the owner.

### 9. Make the document

```bash
python3 "<skill>/scripts/deformalize.py" make <folder>
```

This builds, validates, typesets, appends the paper, checks the log and the links, and writes
`deformalization.pdf`, `validation.json` and `README.md`. The PDF is replaced only if every check passes.
Then look at it: render some pages (`pdftoppm -r 80 -png`), the opening pages among them, and read them.

### 10. Report

- Lead with the confirmed pitfalls and the differences between the Lean and the paper, if there are any.
- Each model's conclusion in a line, and where they disagree.
- Which models took part, how many of their claims were right, how many readings were corrected.
- Where the PDF is, how many declarations and passages it covers, whether validation passed.
- What a human still has to judge, and any declaration without a passage.

## Writing a human reading

This is the substance of the document. Start from the blind readings. Change them for the paper's
notation and for clarity; change their mathematics only when the Lean shows that they are wrong, never to
bring them closer to the paper. For each declaration:

- **Say the mathematics, in the paper's notation**, as you would to an analyst: what the object
  is, every hypothesis and field, every quantifier and where it ranges. A structure with five
  fields gets five conditions.
- **Say where Lean differs from the paper**, plainly: a function on a closed set that is really
  a function on the whole space, a derivative taken within a set, a condition the paper leaves
  implicit and the challenge fixes, a constant the paper reuses and the challenge keeps apart.
- **Say every default value that could intervene, and why it doesn't.** Lean's operations are
  total: a derivative is 0 where it doesn't exist, an integral is 0 when the integrand isn't
  integrable, a real supremum is 0 when the set isn't bounded above, a quotient by 0 is 0. If a
  definition has its paper meaning only under an assumption, name the assumption.
- **For a theorem, restate it whole**: all hypotheses, the conclusion, and the constants the
  conclusion may depend on.
- **Don't quote the paper here, and don't praise or judge.** The `paper_note` says in a line
  what the declaration is to the paper: "The paper's Assumption 1", "Standard notation made
  explicit; the paper writes it without a definition", "Infrastructure with no statement in the
  paper". A Lean implementation detail is never presented as a quotation.
- If a statement looks wrong, stop and report it with a counterexample; a deformalization never
  repairs a challenge.

## The models

- By default every model that is installed and signed in takes part. `--readers codex,claude`, given to
  `packet`, chooses. To add one later, run `packet` with `--readers <name>`: the others are left as they are.
- Effort is `high`. The model is the one in the owner's Codex configuration, the first Gemini model that
  Antigravity lists, and Claude Code's default. `--model codex=<name>`, given to `run`, changes one.
- Each runs in an empty folder and gets the prompt alone, with its own instructions and memory off where it
  allows that. The check refuses an answer whose log shows a tool call that went through.
- Antigravity also offers Claude models, and the tool refuses them there.
- Without a command line, give a model the file `<reader>/prompts/<name>.md` in a new conversation, save
  its answer as `<reader>/answers/<name>.json`, and write `<reader>/readers/<name>.json` with `reader`,
  `model` and `date`. Never use a fork of this conversation: it knows what you know.

## What the validator establishes, and what it doesn't

`make` validates, and `deformalize.py validate <folder>` does it again. It reads the document, the manifest and the sources, never `paper_map.json`. It checks
the frozen sources' hashes and their equality with the live files (omit with `--snapshot-only`),
the exact bytes of every Lean excerpt and every passage, that the opening section is the one the
records give, that each passage is in the first entry that cites it, the complete listing, that every
declaration has an entry and each entry is one whole declaration, the line ranges shown, the
links, the paper's numbers, and that the challenge has exactly one `sorry` for each theorem. It
exits 1 on any discrepancy, and never changes a file.

It establishes **textual fidelity and coverage**. It does not check the human readings, the
conventions, or the correspondence with the paper, and it does not run Lean or the comparator.
The opening section says so. Say it in your report too, and never describe a passing validation as a check
that the challenge is faithful.

## Keeping it current

After the challenge or the paper changes, `validate` fails until the record is reviewed. Read what changed.
If the challenge changed, move `pitfalls/` and `readings/` to a backup, because `packet` leaves a model that has
already answered as it is, and do steps 2 to 4 again. Revise the readings and the passage ranges, do steps 7
and 8 again, and only then step 9, which refreshes the frozen copies and the hashes. Refreshing the hashes is
not a review.
