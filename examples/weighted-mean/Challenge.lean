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
