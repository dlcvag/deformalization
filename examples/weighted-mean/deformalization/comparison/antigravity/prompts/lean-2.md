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

## The challenge

```lean
/-
The challenge of an invented paper, "Weighted means of bounded functions".
-/
import Mathlib

/-! # Weighted means of bounded functions -/

namespace WeightedMean

open Set

/-! ## Weights -/

/-- The mean of a function over `[0, 1]` (`eq:mean`). -/
noncomputable def meanValue (f : ℝ → ℝ) : ℝ := ∫ x in (0 : ℝ)..1, f x

/-- A weight: a continuous function, bounded below by `ε`, of mean one (`def:weight`). -/
structure Weight (ε : ℝ) where
  fn : ℝ → ℝ
  cont : Continuous fn
  lower : ∀ x, ε ≤ fn x
  mean_one : meanValue fn = 1

/-- The weighted mean of a function (`def:weight`). -/
noncomputable def Weight.average {ε : ℝ} (w : Weight ε) (f : ℝ → ℝ) : ℝ :=
  meanValue (fun x ↦ w.fn x * f x)

/-! ## The estimate -/

/-- **Theorem 2.1** (`thm:bounded`). A weighted mean of a bounded function has the same bound. -/
theorem average_bounded {ε : ℝ} (hε : 0 < ε) (w : Weight ε) (f : ℝ → ℝ) (C : ℝ)
    (hf : Continuous f) (hC : ∀ x ∈ Icc (0 : ℝ) 1, |f x| ≤ C) :
    |w.average f| ≤ C := by
  sorry

end WeightedMean
```

## What the document already says

These conventions are printed on its first pages. Don't make a claim that only repeats them.

In Lean an integral is $0$ when the integrand is not integrable. A weight is continuous, and so is $f$ in the theorem, so no integral in the theorem is of this kind.

## This task

Each declaration has a *human reading*, which should state in mathematical language exactly
what the Lean code says. In it, `\Entry{X}` is a link to the declaration `X`, whose own reading is
elsewhere, and relying on it is fine. For most declarations there is also the reading that you made
earlier from the code alone, without the paper. Where the two readings differ in mathematics, settle it
with the code: either can be wrong. A reading of a theorem may go on to outline the proof, which should
only be free of contradiction with the statement. The `text` of a claim is from the human reading.

Verdicts: `agrees`, the human reading says what the code says; `differs`; `unsure`.

Answer for these, in this order: WeightedMean.average_bounded.

### WeightedMean.average_bounded

Lines 30--34 of the challenge.

**Human reading**

Let $\varepsilon>0$, let $w$ be a weight for $\varepsilon$, let $f\colon\R\to\R$ be continuous on $\R$, and let $C\in\R$ be such that $|f(x)|\le C$ for every $x\in[0,1]$. Then $|m_w(f)|\le C$. Both $w$ and $f$ are continuous, so the integral is a true one. The hypothesis $\varepsilon>0$ makes $w$ positive. For the estimate, $\varepsilon\ge0$ would be enough, and the Lean leaves out the case $\varepsilon=0$.

**Your earlier reading, from the code alone**

For every real number $\varepsilon \in \mathbb{R}$ with $0 < \varepsilon$, every element $w$ of `Weight ε`—that is, every function $g : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$ that is continuous everywhere on $\mathbb{R}$, satisfies $\varepsilon \le g(x)$ for every $x \in \mathbb{R}$, and satisfies the Lebesgue integral condition $\int_0^1 g(x)\,dx = 1$ over $(0, 1]$ (equivalently $[0, 1]$ or $(0, 1)$) with respect to Lebesgue measure—every function $f : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$, and every real number $C \in \mathbb{R}$, if $f$ is continuous everywhere on $\mathbb{R}$ and $|f(x)| \le C$ for every $x$ in the closed interval $[0, 1]$, then $\left|\int_0^1 g(x)\,f(x)\,dx\right| \le C$, where $\int_0^1 g(x)\,f(x)\,dx$ is `w.average f`, the Lebesgue integral of $x \mapsto g(x)\,f(x)$ over $(0, 1]$ (equivalently $[0, 1]$ or $(0, 1)$) with respect to Lebesgue measure. Both $g$ and $f$ are given on all of $\mathbb{R}$—and continuity of both $g$ and $f$, as well as the lower bound $\varepsilon \le g(x)$, is assumed at every $x \in \mathbb{R}$—even though the integrals depend only on their values on $(0, 1]$ (up to sets of Lebesgue measure $0$) and the bound $|f(x)| \le C$ is assumed only on the closed interval $[0, 1]$. Although Lean's Lebesgue integral defaults to $0$ for non-integrable functions, the continuity of $g$ and $f$ on $\mathbb{R}$ guarantees that both $g$ and $x \mapsto g(x)\,f(x)$ are continuous on $[0, 1]$ and hence Lebesgue integrable on $(0, 1]$, so that default cannot arise here.
