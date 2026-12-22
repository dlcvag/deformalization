# Deformalization

A paper's theorems have been formalized in Lean. Does the Lean say what the paper says? This skill for
Claude Code makes a PDF that lets a mathematician who doesn't read Lean check it. For every definition
and theorem, the PDF shows side by side:

- the exact Lean code;
- a reading of it in ordinary mathematics;
- the passage of the paper that it corresponds to, word for word.

**See an example:** [the PDF](examples/weighted-mean/deformalization/deformalization.pdf) for
[an invented paper of one page](examples/weighted-mean), with a mistake in it that the models find.

It covers the **challenge**: the standalone file `Challenge.lean` that states the definitions and the main
theorems, with `sorry` in place of each proof. It doesn't look at the proofs, which Lean checks.

## Where it stands

This is an early version. It has been used in full on one real paper, with a challenge of 84 declarations, and
only on macOS. The commands that ask models use your own accounts with Codex, Google and Anthropic, and count
against their limits. **A document that passes every check is not a proof that the formalization is faithful**:
that judgement stays with a mathematician.

## How it works

| Step | Who does it | What comes out |
|---|---|---|
| 1. Look for Lean pitfalls: default values, hypotheses that nothing satisfies, quantifiers in the wrong order | every model, separately | `pitfalls/pitfalls.md` |
| 2. Describe each declaration from its code alone, without the paper or the comments, and with names hidden | every model, separately | `readings/blind.json` |
| 3. Write the readings and choose the passages | Claude Code, with you | `paper_map.json` |
| 4. Compare the readings with the Lean, and the Lean with the paper | every model, separately | `comparison/comparison.md` |
| 5. Conclude on a fixed template: is it faithful, what is restricted or generalized, what is missing | every model, separately | `conclusions/conclusions.md` |
| 6. Make the PDF and check it | a program | `deformalization.pdf` |
| 7. Judge whether the Lean says what the paper says | a mathematician | |

The models are Codex, Gemini (through Antigravity) and Claude, or those of them that you have. None sees
another's answers. What they object to is settled with the texts, never by a vote.

**Programs check** that the code and the passages in the PDF are exact, that nothing is left out, and that
every model answered every question. **They can't check** that a reading is right. The models make an
error less likely, and the judgement stays with the reader.

## Install

You need:

- Claude Code and Python 3.9 or later;
- LuaLaTeX, for the PDF;
- `pypdf`, only to append the paper to the PDF: `python3 -m pip install pypdf`;
- at least one of the command-line programs `codex`, `agy` (Antigravity) and `claude`, signed in. All
  three are better.

Clone the repository, then link it into Claude Code's skills, from inside the clone:

```bash
ln -s "$PWD" ~/.claude/skills/deformalization
```

Sessions of Claude Code that start after this find the skill. Without the link, tell Claude Code to
follow the `SKILL.md` of this folder.

## Use

In the paper's folder, ask Claude Code, for example:

> Make a deformalization of `palomar/Challenge.lean` for the paper `main.tex`.

It needs the challenge, the LaTeX source that was formalized, and the paper's `.aux` file, which it can
make by compiling a copy. To append the paper, its PDF must be made with `hyperref`. It will ask you

- **whether it may send the paper's text to the models**, for steps 4 and 5. If you refuse, those steps are
  skipped, and the PDF says so;
- what to do about any pitfall or difference that changes what a theorem says.

Everything goes to `<Paper>/deformalization/`. Start with the first pages of `deformalization.pdf`: they
say how to read it, how it was made, and what the models found.

## What leaves your computer

| Step | Sent to the models |
|---|---|
| Pitfall search | the challenge, with its comments, which may quote the paper |
| Blind reading | the Lean code, without comments. The definitions have all their names hidden. The theorems have their own names hidden, and use the definitions' real names |
| Comparisons | the challenge, the readings, and the paper's text without its LaTeX comments, only if you agree |
| Conclusions | the challenge, the same text of the paper, and that model's own findings, only if you agree |

Claude Code itself reads the paper and the challenge in every step. The folder `deformalization/` holds
text of the paper, so keep it out of public repositories until the paper is public.

## What is in this repository

- [`SKILL.md`](SKILL.md): the instructions that Claude Code follows, with every command.
- [`references/`](references): [the kinds of pitfall](references/pitfalls.md),
  [how to verify a pitfall](references/verify.md), [how to compare and settle claims](references/compare.md),
  [the format of `paper_map.json`](references/paper-map.md), and what the models are told in
  [the blind reading](references/blind-reader.md), [the comparisons](references/compare-reader.md) and
  [the conclusions](references/conclusion.md).
- [`DESIGN.md`](DESIGN.md): why it is built this way, how it was tested, and what isn't built.
- `scripts/`: `pitfalls.py`, `blind.py`, `compare.py` and `conclude.py` ask the models, through `models.py`.
  `deformalize.py` makes and validates the document, with `process.py` (its opening section), `paper.py`
  (what it takes from the paper's LaTeX) and `append_paper.py`.
- `tests/`: the tests, on an invented challenge and paper. They ask no model:

  ```bash
  python3 -m unittest discover tests
  ```

- [`examples/`](examples/weighted-mean): a complete example.

The repository holds no text from any real paper.

## Acknowledgements

Several ideas come from readback, though none of its code:

> B. Naskręcki, *Readback: reading compiled Lean developments back into mathematics*, version 0.11.2, 2026,
> <https://github.com/nasqret/readback>

They are the check that a reader's pieces cover the whole Lean text, the account of every argument and
hypothesis in Lean's order, the tests of the checker on copies broken on purpose, and the round trip, which
is planned. [`DESIGN.md`](DESIGN.md) says how each is used. The first version of the tool was written
for Lean4MFG, the author's Lean library, which isn't public.

## Citing and licence

To cite this skill, use [`CITATION.cff`](CITATION.cff). It is released under the
[Apache License 2.0](LICENSE). Copyright 2026 Diogo Gomes.
