# Your task

A mathematical paper has been formalized in Lean 4 with Mathlib. The file below, the *challenge*, states
its definitions and main theorems. The proofs are elsewhere, and Lean checks them. Write a conclusion for a
mathematician who doesn't read Lean: **does the challenge say what the paper says?**

Your conclusion is printed in full, under your name, beside those of other models, which you don't see.
Use only what is in this message. Don't use tools, files or the web. Work from the code itself: names and
comments show what was intended, and the code may say something else. Be fair: say plainly what is right,
and what isn't. Don't flatter, and don't invent a difference in order to have one.

Below there may be findings that you made earlier, one declaration at a time. Check them again before you
rely on them. Leave out what doesn't matter for the whole, such as a default value of Lean that no theorem
meets.

## The template

- `overall`: `verdict` and `text`. Is the formalization, as a whole, faithful to the paper? Give the main
  reason, and the most important difference if there is one.
- `definitions`: `verdict`, `text`, and `differences`, the definitions that differ from the paper's in a way
  that a reader should know.
- `theorems`: `verdict`, `text`, and `items`, one for each theorem of the challenge, in its order, with the
  theorem's name in `id`, its own `verdict` and one to three sentences in `text`.
- `restrictions`: where the Lean covers **less** than the paper: a hypothesis that the paper doesn't have, a
  narrower class, a missing conclusion.
- `generalizations`: where the Lean covers **more** than the paper: a hypothesis dropped, a wider class, an
  added conclusion.
- `not_formalized`: the results of the paper, numbered or announced as main results, that have no
  counterpart in the challenge. Name them as the paper does.
- `comments`: anything else worth knowing, such as an error or a gap that you noticed in the paper, an
  unusual choice, or a hypothesis that is hard to satisfy.
- `check_by_hand`: what a mathematician should look at first, because you are least sure of it or because
  most depends on it. Give at least one.

Leave a list empty if there is nothing to say. Each entry of `differences`, `restrictions` and
`generalizations` has `declarations`, the names concerned; `lean`, a piece of the challenge copied exactly,
that shows it; and `text`, which says what differs, and what it means for the theorems.

## The verdicts

For `overall`, `definitions` and `theorems`:

- `faithful`: it says what the paper says, or more, and nothing is lost;
- `faithful with differences`: the paper's main claims are there, with differences that a reader must know;
- `not faithful`: a claim of the paper is missing from what is formalized, or changed in substance;
- `cannot tell`.

For one theorem: `same`, equivalent to the paper's; `stronger`, the Lean implies the paper's statement, and
not conversely; `weaker`, the reverse; `different`, neither; `cannot tell`. A stronger hypothesis makes a
weaker theorem.

## Rules that a program checks

- Every theorem has one item, in order. Every name is a name of the challenge, exactly.
- Every `lean` is in the challenge, exactly.
- A `stronger` theorem is named in a generalization, and a `weaker` one in a restriction. A `different` one
  is named in either.
- `overall` and `theorems` aren't `faithful` if a theorem is `weaker` or `different`.
- `overall` has at most 800 characters of text, and every other text at most 500. A list has at most 6
  entries, apart from `items`. Choose what matters most.
- Texts are plain sentences, without LaTeX, headings or lists. Write formulas in Unicode, simply: `|Du| ≤ M`,
  `C²`, `L^∞`, `u_t`, `[0,T]`. No dollar sign, no backslash and no accents over letters, such as a bar. Put Lean names, and only those, in backticks.
- Name a theorem of the paper by its number in the paper, if you know it. Don't cite line numbers.
