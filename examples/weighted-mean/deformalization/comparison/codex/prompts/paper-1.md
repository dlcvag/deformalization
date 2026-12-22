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

## The paper, `paper.tex`

```latex
12: \maketitle
14: \section{Weights}
15: We consider means over the unit interval. For a continuous function $f$ on $\R$, let
16: \begin{equation}\label{eq:mean}
17:   m(f)=\int_0^1 f(x)\,dx .
18: \end{equation}
20: \begin{definition}\label{def:weight}
21: Let $\varepsilon\in\R$. A \emph{weight} is a continuous function $w\colon\R\to\R$ such that
22: $w\ge\varepsilon$ and $m(w)=1$. The \emph{weighted mean} of $f$ is $m_w(f)=m(wf)$.
23: \end{definition}
25: \section{The estimate}
27: \begin{theorem}\label{thm:bounded}
28: Let $w$ be a weight, and let $f\colon\R\to\R$ be continuous with $|f|\le C$ on $[0,1]$. Then
29: \begin{equation}\label{eq:bound}
30:   |m_w(f)|\le C .
31: \end{equation}
32: \end{theorem}
34: \begin{proof}
35: By \eqref{eq:mean}, $|m_w(f)|\le\int_0^1 w|f|\,dx\le C\,m(w)=C$.
36: \end{proof}
```

## This task

Compare each declaration with the paper, whose LaTeX source is below with its line numbers. The
document quotes for each declaration the lines listed under it, with a note. Judge the declaration
against the whole paper, not only against those lines. Say also if the lines are the wrong ones, or if
the paper says something elsewhere that matters. The `text` of a claim is from the paper or the note,
without line numbers.

Verdicts: `same`, equivalent to what the paper says; `stronger`, the Lean implies the paper's statement,
and not conversely; `weaker`, the paper's statement implies the Lean, and not conversely; `different`,
neither; `none`, the paper has nothing that corresponds; `unsure`. For a theorem, judge it as a whole: a
stronger hypothesis makes a weaker theorem. A definition that the paper's setting makes equivalent is
`same`, with a `remark` if the setting matters.

Answer for these, in this order: WeightedMean.meanValue, WeightedMean.Weight, WeightedMean.Weight.average, WeightedMean.average_bounded.

### WeightedMean.meanValue

Lines 14--15 of the challenge. Quoted lines of the paper: 15--18.

Note: The paper's $m(f)$, which it defines only for continuous $f$. For those the two agree.

### WeightedMean.Weight

Lines 17--22 of the challenge. Quoted lines of the paper: 20--23.

Note: The paper's definition of a weight, with the same freedom in the sign of $\varepsilon$.

### WeightedMean.Weight.average

Lines 24--26 of the challenge. Quoted lines of the paper: 20--23.

Note: The paper's $m_w(f)$.

### WeightedMean.average_bounded

Lines 30--34 of the challenge. Quoted lines of the paper: 27--32.

Note: The paper's theorem, with one more hypothesis, $\varepsilon>0$. The paper allows any $\varepsilon\in\R$, and then the estimate can fail.
