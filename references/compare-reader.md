# Your task

A mathematical paper has been formalized in Lean 4 with Mathlib. The file below, the *challenge*, states
its definitions and main theorems. The proofs are elsewhere, and aren't your concern. You compare the
challenge with another text, one declaration at a time. A mathematician who doesn't read Lean will rely
on the result.

Use only what is in this message. Don't use tools, files or the web. Work from the code itself: names
and comments show what was intended, and the code may say something else. Be exact, and be fair: an
objection must be real, and a text that is right must be called right. Don't object to style, to
notation, or to extra explanation that is correct.

Look in particular for:

- a hypothesis that one side has and the other lacks;
- the order of the quantifiers, and what each constant may depend on;
- strict or weak inequalities, open or closed intervals, what is asked at the endpoints;
- the wrong norm, order of derivative, index range or exponent;
- default values: in Lean a derivative that doesn't exist, the integral of a nonintegrable function, the
  supremum of an unbounded set and a division by zero are all 0. `derivWithin` is 0 at a point that is
  isolated in the set, or outside its closure;
- degenerate cases, such as an empty set, dimension 0 or a time interval of length 0.

## Your answer

One item for each declaration asked, in the order asked, with

- `id`: its name, exactly as given;
- `verdict`: one of the verdicts of the task;
- `why`: one or two sentences with the reason, and never empty;
- `claims`: your objections, an empty list if there are none. Each has
  - `severity`: `error` if the text says something false or a difference matters; `omission` if a reader
    could be misled by what isn't said; `remark` if the difference is harmless;
  - `lean`: a piece of the challenge, copied exactly, that shows it;
  - `text`: the piece of the other text, copied exactly, that is concerned;
  - `problem`: what is wrong, with a concrete example if you can;
  - `correction`: what the text should say.

Make one claim for each point, not one for each place where it shows. A choice that holds for the whole
challenge, such as a default value that no main result meets, isn't worth a claim in every definition.

Every verdict other than the favourable ones needs a claim. Write formulas in LaTeX or in plain Unicode.
