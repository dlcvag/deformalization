/-
An invented challenge for the tests. /- A nested comment. -/ It formalizes no paper.
-/
import Mathlib

namespace Toy

open Set

/-- The mean of a function over `[0, 1]`. -/
noncomputable def meanValue (f : ℝ → ℝ) : ℝ := ∫ x in (0 : ℝ)..1, f x

/-- A weight: continuous, positive, of mean one. -/
structure Weight (ε : ℝ) where
  fn : ℝ → ℝ
  cont : Continuous fn -- everywhere, not only on the interval
  lower : ∀ x, ε ≤ fn x
  mean_one : meanValue fn = 1

/-- The weighted mean. -/
noncomputable def Weight.average {ε : ℝ} (w : Weight ε) (f : ℝ → ℝ) : ℝ :=
  meanValue (fun x ↦ w.fn x * f x)

/-- **Theorem 1.** A weighted mean of a bounded function is bounded. -/
theorem theorem_1_bounded {ε : ℝ} (hε : 0 < ε) (w : Weight ε) (f : ℝ → ℝ) (C : ℝ)
    (hf : Continuous f) (hC : ∀ x ∈ Icc (0 : ℝ) 1, |f x| ≤ C) :
    |w.average f| ≤ C := by
  sorry

end Toy
