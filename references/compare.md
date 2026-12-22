# Comparing, and settling claims

Sections 1 to 3 are your own audit (step 5 of `SKILL.md`). Section 4 is for the claims that the models make
in the comparisons (step 7).

Do the audit after `blind.json` exists and before writing the readings of the document. Go declaration by
declaration, with three things open: the Lean code, the blind reading and the paper.

## 1. Is the blind reading right about the Lean?

Compare the readers with each other first. Where they say different things, at least one is
wrong or incomplete: settle it with the code. Then check what they agree on, because models can
make the same mistake.

Check against the code, not against the paper. If a reading is wrong, record the error in one line,
with the reader's name, and use the corrected reading. Look at the `doubts` and `defaults` first.

## 2. Does it say what the paper says?

Give each declaration one verdict:

| Verdict | Meaning |
|---|---|
| same | equivalent to the paper's statement or definition |
| stronger | the Lean implies the paper's statement, and not conversely |
| weaker | the paper's statement implies the Lean, and not conversely |
| different | neither, or not settled; say which |
| none | nothing in the paper corresponds to it |

For a hypothesis the effect is reversed: a stronger hypothesis makes a weaker theorem. Judge the
theorem as a whole.

Look for these in particular:

- a hypothesis that one of the two has and the other lacks;
- the order of the quantifiers, and what each constant may depend on;
- open or closed intervals, and what is asked at the endpoints;
- a norm, seminorm or space that agrees with the paper's only up to a constant;
- a default value that makes a statement true, or a norm small, for the wrong reason;
- hypotheses that nothing satisfies, or a conclusion that holds trivially;
- dimension zero, an empty set, a zero parameter.

## 3. Write `statement-audit.md`

- One table with a row for each target theorem: its Lean lines, its lines in the paper, the verdict.
- Below it, every difference, with the lines on both sides and its effect on the theorems. Say
  whether it is harmless, and why.
- The errors found in the blind readings, by reader, and where the readers disagreed.
- The pitfalls that were confirmed or are known, from `pitfalls.json`.
- What was not settled.

A difference that changes what a target theorem claims goes to the owner at once, before the document
is built.

## 4. Settle what the models claim

After `compare.py merge`, `comparison/comparison.md` lists the claims, and `comparison.json` holds them.
Take every claim, also those that one model alone made, and settle it with the code and the paper. **The
number of models that agree settles nothing.** Give each a `status` in `comparison.json`, and a `reason`
in a line or two that a reader of the document can follow, because the document prints it. Write it in plain text with Unicode
symbols (ε ≤ 1), not LaTeX:

- `corrected`: the document was wrong, and you corrected the reading, the note or the passage;
- `known`: right, and harmless or intended. If a reader could be misled, say it in the reading too;
- `refuted`: wrong, with what refutes it. The document gives only their number;
- `confirmed`: right, and not corrected, because the Lean or the paper would have to change. A
  hypothesis that the paper needs and doesn't state is `confirmed`, even if the Lean has it;
- `open`: not settled.

Use the same words of `reason` for claims about the same point: the document prints them as one. A
`confirmed` claim that changes what a theorem says goes to the owner at once. Then run `merge` again.
