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

For any function $f:\mathbb{R}\to\mathbb{R}$, $meanValue(f) = \int_0^1 f(x)\,dx$, the Lebesgue integral of $f$ over the interval from $0$ to $1$. $f$ is given on all of $\mathbb{R}$, but only its values on $[0,1]$ matter. Lean takes the interval $(0,1]$, but since a single point has measure zero this is the same as $[0,1]$. No hypothesis is placed on $f$. If $f$ is not Lebesgue integrable on $[0,1]$ (including when it is not measurable), the value is $0$ by convention.
- If $f$ is not integrable on $[0,1]$, Lean's integral gives $0$ instead of being undefined. This changes the meaning whenever $meanValue$ is applied to such an $f$.
- The interval integral `∫ x in a..b` is taken over $(a,b]$ with the default measure, which is Lebesgue measure. Since $0\le 1$ there is no sign flip, and leaving out the endpoint makes no difference.

### WeightedMean.Weight

Lines 17--22 of the challenge.

**Human reading**

Let $\varepsilon$ be any real number. A weight is a function $w\colon\R\to\R$ such that (1) $w$ is continuous on $\R$; (2) $w(x)\ge\varepsilon$ for every $x\in\R$, not only in $[0,1]$; (3) $m(w)=1$. The sign of $\varepsilon$ is free, so a weight may take negative values when $\varepsilon<0$. If $\varepsilon>1$ there is no weight.

**Your earlier reading, from the code alone**

Let $\varepsilon$ be any real number. An element of $Weight(\varepsilon)$ is a function $w:\mathbb{R}\to\mathbb{R}$ such that (1) $w$ is continuous on the whole real line; (2) $w(x)\ge\varepsilon$ for every $x\in\mathbb{R}$, not only for $x\in[0,1]$; and (3) $\int_0^1 w(x)\,dx = 1$. Because $w$ is continuous, it is integrable on $[0,1]$, so condition (3) is a real integral and not the default value $0$.
- Condition (3) uses $meanValue$, which would give $0$ for a function that is not integrable. Here $w$ is continuous and so integrable on $[0,1]$, so this default never applies.
- Nothing restricts $\varepsilon$. If $\varepsilon>1$, then $\int_0^1 w \ge \varepsilon > 1$, so $Weight(\varepsilon)$ is empty. If $\varepsilon\le 0$, the lower bound does not make $w$ positive, and $w$ may vanish or be negative.
- The lower bound $w\ge\varepsilon$ is required on all of $\mathbb{R}$, but only the values on $[0,1]$ enter the integral. Outside $[0,1]$ the condition is an extra constraint. It is harmless, since a $w$ that works on $[0,1]$ can always be extended continuously while keeping the bound.

### WeightedMean.Weight.average

Lines 24--26 of the challenge.

**Human reading**

For a weight $w$, with any $\varepsilon$, and any function $f\colon\R\to\R$, the number $m_w(f)=m(wf)=\int_0^1 w(x)f(x)\,dx$. If $wf$ is not integrable on $[0,1]$, Lean gives $m_w(f)=0$.

**Your earlier reading, from the code alone**

Let $\varepsilon\in\mathbb{R}$. Let $w\in Weight(\varepsilon)$: a continuous function on $\mathbb{R}$ with $w\ge\varepsilon$ everywhere and $\int_0^1 w = 1$. Let $f:\mathbb{R}\to\mathbb{R}$ be arbitrary. Then $Weight.average(w,f) = \int_0^1 w(x)\,f(x)\,dx$. Only the values of $w$ and $f$ on $[0,1]$ matter. No integrability or measurability is assumed for $f$. If the product $w\cdot f$ is not integrable on $[0,1]$, the value is $0$ by convention.
- If $w f$ is not integrable on $[0,1]$, the result is $0$. When $\varepsilon>0$, $w$ is continuous and bounded between $\varepsilon$ and a maximum on $[0,1]$, so $wf$ is integrable exactly when $f$ is, and the value is $0$ exactly for non-integrable $f$. When $\varepsilon\le 0$, $w$ may vanish, and $wf$ can be integrable even though $f$ is not.
- $f$ is completely arbitrary, so the convention of returning $0$ for non-integrable $f$ is part of what the definition means.

### WeightedMean.average_bounded

Lines 30--34 of the challenge.

**Human reading**

Let $\varepsilon>0$, let $w$ be a weight for $\varepsilon$, let $f\colon\R\to\R$ be continuous on $\R$, and let $C\in\R$ be such that $|f(x)|\le C$ for every $x\in[0,1]$. Then $|m_w(f)|\le C$. Both $w$ and $f$ are continuous, so the integral is a true one. The hypothesis $\varepsilon>0$ makes $w$ positive.

**Your earlier reading, from the code alone**

Let $\varepsilon>0$. Let $w:\mathbb{R}\to\mathbb{R}$ be continuous on all of $\mathbb{R}$, with $w(x)\ge\varepsilon$ for every $x\in\mathbb{R}$ and $\int_0^1 w(x)\,dx=1$. Let $f:\mathbb{R}\to\mathbb{R}$ be continuous on all of $\mathbb{R}$. Let $C\in\mathbb{R}$ be such that $|f(x)|\le C$ for all $x\in[0,1]$ (closed interval). Then $$\left|\int_0^1 w(x)\,f(x)\,dx\right|\le C.$$ Only the values of $w$ and $f$ on $[0,1]$ affect the conclusion and the bound hypothesis. However, $f$ is required to be continuous on all of $\mathbb{R}$, and $w$ is required to be continuous and at least $\varepsilon$ on all of $\mathbb{R}$. $C$ is not assumed to be nonnegative. But the hypothesis at $x=0$ gives $C\ge|f(0)|\ge0$, so in effect $C\ge 0$.
- Weight.average is defined as the integral of $w\cdot f$ over $(0,1]$, and it would be $0$ if $w\cdot f$ were not integrable there. Here $w$ and $f$ are both continuous, so $w\cdot f$ is continuous and therefore integrable on the bounded interval. The default never applies, and the left side is the real integral. Using $(0,1]$ instead of $[0,1]$ makes no difference, because a single point has measure zero.
- The integral $\int_0^1 w = 1$ in the definition of Weight is a real integral, because $w$ is continuous. So that condition is not met vacuously through the default value $0$.
- The definition meanValue is listed but average_bounded does not use it.
- The hypothesis $\varepsilon>0$ matters only because it makes $w$ positive. Nonnegativity of $w$ on $[0,1]$ would be enough for the bound, so the strict lower bound $\varepsilon$ is stronger than needed. Without $\varepsilon>0$, $w$ could be negative somewhere and the statement could fail.
- Continuity of $f$ is assumed on all of $\mathbb{R}$ although only its values on $[0,1]$ matter. This is stronger than needed but harmless.
