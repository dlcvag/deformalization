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

Answer for these, in this order: WeightedMean.meanValue, WeightedMean.Weight, WeightedMean.Weight.average, WeightedMean.average_bounded.

### WeightedMean.meanValue

Lines 14--15 of the challenge.

**Human reading**

For any function $f\colon\R\to\R$, the number $m(f)=\int_0^1 f(x)\,dx$, with Lebesgue measure. No regularity is asked of $f$. If $f$ is not integrable on $[0,1]$, Lean gives $m(f)=0$.

**Your earlier reading, from the code alone**

Given a function $f : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$, $D_{01}(f)$ is the real number defined as the Lebesgue integral $\int_0^1 f(x)\,dx$ over the half-open interval $(0, 1]$ (equivalently over $[0, 1]$ or $(0, 1)$, since endpoints have Lebesgue measure $0$) with respect to Lebesgue measure. Although $f$ is given on all of $\mathbb{R}$, only its values on $(0, 1]$ (up to sets of Lebesgue measure $0$) affect $D_{01}(f)$. Because Lean's integral is total, if $f$ is not Lebesgue integrable on $(0, 1]$ (i.e., not almost everywhere measurable on $(0, 1]$, or $\int_0^1 |f(x)|\,dx = \infty$), then $D_{01}(f) = 0$.
- The interval integral `∫ x in (0 : ℝ)..1, f x` is total in Lean: whenever $f$ is not Lebesgue integrable on $(0, 1]$ (equivalently on $[0, 1]$)—that is, $f$ is not almost everywhere measurable on $(0, 1]$ or $\int_0^1 |f(x)|\,dx = \infty$—`meanValue f` evaluates to $0$ instead of being undefined.

### WeightedMean.Weight

Lines 17--22 of the challenge.

**Human reading**

Let $\varepsilon$ be any real number. A weight is a function $w\colon\R\to\R$ such that (1) $w$ is continuous on $\R$; (2) $w(x)\ge\varepsilon$ for every $x\in\R$, not only in $[0,1]$; (3) $m(w)=1$. The sign of $\varepsilon$ is free, so a weight may take negative values when $\varepsilon<0$. If $\varepsilon>1$ there is no weight.

**Your earlier reading, from the code alone**

For any real number $\varepsilon \in \mathbb{R}$, $D_{02}(\varepsilon)$ is a structure with four fields: (1) a function $D_{02,1} : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$; (2) the property $D_{02,2}$ that $D_{02,1}$ is continuous everywhere on $\mathbb{R}$; (3) the property $D_{02,3}$ that for every $x \in \mathbb{R}$, $\varepsilon \le D_{02,1}(x)$; and (4) the property $D_{02,4}$ that $D_{01}(D_{02,1}) = 1$, i.e., $\int_0^1 D_{02,1}(x)\,dx = 1$ with respect to Lebesgue measure. Although $D_{02,4}$ depends only on the values of $D_{02,1}$ on $(0, 1]$ (equivalently $[0, 1]$), $D_{02,1}$ is given on all of $\mathbb{R}$, and both continuity ($D_{02,2}$) and the lower bound $\varepsilon \le D_{02,1}(x)$ ($D_{02,3}$) are required at every $x \in \mathbb{R}$. Because $D_{02,1}$ is continuous everywhere on $\mathbb{R}$, it is automatically Lebesgue integrable on $[0, 1]$, so Lean's default value $0$ for `meanValue` cannot arise in $D_{02,4}$.
- The parameter $\varepsilon \in \mathbb{R}$ is unconstrained: $\varepsilon \le 0$ is permitted (in which case $D_{02,1}$ need not be positive or nonnegative), and for $\varepsilon > 1$ the type $D_{02}(\varepsilon)$ is empty because any continuous function with $D_{02,1}(x) \ge \varepsilon$ on $[0, 1]$ has $\int_0^1 D_{02,1}(x)\,dx \ge \varepsilon > 1$.
- Both continuity ($D_{02,2}$) and the lower bound $\varepsilon \le D_{02,1}(x)$ ($D_{02,3}$) are imposed for all $x \in \mathbb{R}$ rather than only for $x \in [0, 1]$, even though the integral condition $D_{02,4}$ depends only on $[0, 1]$. For example, $x \mapsto 2x$ is continuous, has $\int_0^1 2x\,dx = 1$, and is $\ge 0$ on $[0, 1]$, yet fails $D_{02,3}$ for $\varepsilon = 0$ at $x < 0$.

### WeightedMean.Weight.average

Lines 24--26 of the challenge.

**Human reading**

For a weight $w$, with any $\varepsilon$, and any function $f\colon\R\to\R$, the number $m_w(f)=m(wf)=\int_0^1 w(x)f(x)\,dx$. If $wf$ is not integrable on $[0,1]$, Lean gives $m_w(f)=0$.

**Your earlier reading, from the code alone**

Given an implicit real number $\varepsilon \in \mathbb{R}$, an element $w$ of $D_{02}(\varepsilon)$ (providing a continuous function $w.D_{02,1} : \mathbb{R} \to \mathbb{R}$ satisfying $\varepsilon \le w.D_{02,1}(x)$ for all $x \in \mathbb{R}$ and $\int_0^1 w.D_{02,1}(x)\,dx = 1$), and a function $f : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$, $D_{03}(w, f)$ is the real number $D_{01}(x \mapsto w.D_{02,1}(x)\,f(x))$, namely the Lebesgue integral $\int_0^1 w.D_{02,1}(x)\,f(x)\,dx$ over $(0, 1]$ (equivalently $[0, 1]$ or $(0, 1)$) with respect to Lebesgue measure. Although both $w.D_{02,1}$ and $f$ are given on all of $\mathbb{R}$, only their values on $(0, 1]$ (up to sets of Lebesgue measure $0$) matter for $D_{03}(w, f)$. No measurability or integrability hypothesis is imposed on $f$: because $D_{01}$ is total, if the product $x \mapsto w.D_{02,1}(x)\,f(x)$ is not Lebesgue integrable on $(0, 1]$ (equivalently $[0, 1]$), then $D_{03}(w, f) = 0$.
- `Weight.average` applies `meanValue` to $x \mapsto w.D_{02,1}(x)\,f(x)$ with no measurability or integrability hypothesis on $f$. Whenever $x \mapsto w.D_{02,1}(x)\,f(x)$ is not Lebesgue integrable on $(0, 1]$ (equivalently on $[0, 1]$)—which for $\varepsilon > 0$ is equivalent to $f$ not being Lebesgue integrable on $[0, 1]$, and for $\varepsilon \le 0$ occurs whenever the product is not almost everywhere measurable on $(0, 1]$ or $\int_0^1 |w.D_{02,1}(x)\,f(x)|\,dx = \infty$—`Weight.average w f` evaluates to Lean's default value $0$ instead of being undefined.

### WeightedMean.average_bounded

Lines 30--34 of the challenge.

**Human reading**

Let $\varepsilon>0$, let $w$ be a weight for $\varepsilon$, let $f\colon\R\to\R$ be continuous on $\R$, and let $C\in\R$ be such that $|f(x)|\le C$ for every $x\in[0,1]$. Then $|m_w(f)|\le C$. Both $w$ and $f$ are continuous, so the integral is a true one. The hypothesis $\varepsilon>0$ makes $w$ positive.

**Your earlier reading, from the code alone**

For every real number $\varepsilon \in \mathbb{R}$ with $0 < \varepsilon$, every element $w$ of `Weight ε`—that is, every function $g : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$ that is continuous everywhere on $\mathbb{R}$, satisfies $\varepsilon \le g(x)$ for every $x \in \mathbb{R}$, and satisfies the Lebesgue integral condition $\int_0^1 g(x)\,dx = 1$ over $(0, 1]$ (equivalently $[0, 1]$ or $(0, 1)$) with respect to Lebesgue measure—every function $f : \mathbb{R} \to \mathbb{R}$ defined on the entire real line $\mathbb{R}$, and every real number $C \in \mathbb{R}$, if $f$ is continuous everywhere on $\mathbb{R}$ and $|f(x)| \le C$ for every $x$ in the closed interval $[0, 1]$, then $\left|\int_0^1 g(x)\,f(x)\,dx\right| \le C$, where $\int_0^1 g(x)\,f(x)\,dx$ is `w.average f`, the Lebesgue integral of $x \mapsto g(x)\,f(x)$ over $(0, 1]$ (equivalently $[0, 1]$ or $(0, 1)$) with respect to Lebesgue measure. Both $g$ and $f$ are given on all of $\mathbb{R}$—and continuity of both $g$ and $f$, as well as the lower bound $\varepsilon \le g(x)$, is assumed at every $x \in \mathbb{R}$—even though the integrals depend only on their values on $(0, 1]$ (up to sets of Lebesgue measure $0$) and the bound $|f(x)| \le C$ is assumed only on the closed interval $[0, 1]$. Although Lean's Lebesgue integral defaults to $0$ for non-integrable functions, the continuity of $g$ and $f$ on $\mathbb{R}$ guarantees that both $g$ and $x \mapsto g(x)\,f(x)$ are continuous on $[0, 1]$ and hence Lebesgue integrable on $(0, 1]$, so that default cannot arise here.
