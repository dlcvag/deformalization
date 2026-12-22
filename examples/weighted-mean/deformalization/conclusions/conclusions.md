# The models' conclusions

Each is as the model wrote it.

## Antigravity (gemini-4-neon-high)

**Overall: faithful with differences.** The formalization captures the definitions of the paper faithfully and formalizes its main estimate, Theorem 2.1, with one important difference: `WeightedMean.average_bounded` adds the extra hypothesis 0 < ε that is absent from the paper. Because the paper allows any real ε, its stated theorem is actually false when weights can be negative, so a nonnegativity assumption is needed to make the result true. However, Lean's strict condition 0 < ε is stronger than the minimal repair 0 ≤ ε and unnecessarily excludes nonnegative weights that attain or approach zero.

**Definitions: faithful.** All three definitions match the paper accurately. `WeightedMean.meanValue` defines the integral over [0, 1], `WeightedMean.Weight` defines a continuous function on ℝ bounded below by an arbitrary real ε with mean 1, and `WeightedMean.Weight.average` defines the weighted mean of a function. Lean accepts arbitrary functions in the mean definitions, which does not affect the theorem since continuity is assumed.

**Theorems: faithful with differences.** The paper's sole theorem, Theorem 2.1, is formalized as `WeightedMean.average_bounded`, but with the added hypothesis 0 < ε. This makes the Lean statement strictly weaker than the paper's literal claim. While the paper's unrestricted claim is false for negative ε, Lean's strict inequality also excludes the valid ε = 0 case of nonnegative weights with infimum zero.

- `WeightedMean.average_bounded`: weaker. Matches Theorem 2.1 in its continuity, bound, and conclusion, but adds the hypothesis 0 < ε absent from the paper. That addition repairs the paper's false negative-weight cases, yet it is stricter than 0 ≤ ε and excludes valid nonnegative weights that reach or approach zero.

**Differences**

None.

**Restrictions**

- WeightedMean.average_bounded: Theorem 2.1 in the paper imposes no sign condition on ε, whereas `WeightedMean.average_bounded` requires 0 < ε. Although some nonnegativity assumption is needed because the paper's unrestricted statement is false for ε < 0, the strict inequality 0 < ε also excludes the valid ε = 0 case, such as w(x) = 1 + cos(2πx) or any nonnegative weight that vanishes anywhere on ℝ or decays to zero at infinity.

  ```lean
  theorem average_bounded {ε : ℝ} (hε : 0 < ε) (w : Weight ε) (f : ℝ → ℝ) (C : ℝ)
      (hf : Continuous f) (hC : ∀ x ∈ Icc (0 : ℝ) 1, |f x| ≤ C) :
      |w.average f| ≤ C
  ```

**Generalizations**

None.

**Not formalized**

None.

**Comments**

- The paper contains a mathematical error: its definition allows any real ε, so a weight can take negative values, which falsifies Theorem 2.1 and the first inequality in its proof. For example, with ε = -2, w(x) = 1 + 3 cos(2πx), f(x) = cos(2πx), and C = 1, we have w ≥ -2, mean 1, and |f| ≤ 1 on [0, 1], yet the weighted mean is 3/2 > 1.
- The paper's proof actually uses only w(x) ≥ 0 on [0, 1], which is guaranteed by 0 ≤ ε. Relaxing the hypothesis of `WeightedMean.average_bounded` from 0 < ε to 0 ≤ ε (or directly assuming w ≥ 0 on [0, 1]) would recover all valid nonnegative weights, including those attaining or approaching zero.

**Check by hand**

- Decide whether the intended theorem of the paper is for strictly positive weights (0 < ε), all nonnegative weights (0 ≤ ε), or weights nonnegative on [0, 1], since `WeightedMean.average_bounded` currently proves only the first of these.

## Claude (claude-opus-5-5)

**Overall: faithful with differences.** The definitions of the mean, of a weight and of the weighted mean match the paper exactly, and the theorem has the paper's hypotheses and conclusion, with one more hypothesis, 0 < ε. With that hypothesis the Lean theorem is weaker than the paper's Theorem 2.1 as written. But the paper's statement, which allows any real ε, is false for ε < 0, and the hypothesis turns it into a correct statement. The cost is that the true case ε = 0, where w ≥ 0, is no longer covered.

**Definitions: faithful.** `meanValue` is the integral of f over [0,1], as in eq:mean. `Weight` has exactly the paper's three conditions: w continuous on ℝ, w ≥ ε everywhere, m(w) = 1, for any real ε. `Weight.average` is m(wf). The Lean also gives a value of the mean for functions that are not continuous, but no theorem uses it.

**Theorems: faithful with differences.** There is one theorem, Theorem 2.1. It is weaker than the paper's statement because of the added hypothesis 0 < ε, and that hypothesis is what makes it true.

- `WeightedMean.average_bounded`: weaker. This is Theorem 2.1 with the extra hypothesis 0 < ε, so the paper's statement implies the Lean one but not the other way round. The paper's version is false for ε < 0. The Lean version is correct, but it leaves out ε = 0, a case that is also true.

**Differences**

None.

**Restrictions**

- WeightedMean.average_bounded: The paper's Theorem 2.1 lets ε be any real number, and the Lean assumes ε > 0. This repairs a false statement, but it asks for more than the proof needs: ε ≥ 0, that is w ≥ 0, is enough. So weights that touch zero are not covered.

  ```lean
  (hε : 0 < ε)
  ```

**Generalizations**

None.

**Not formalized**

None.

**Comments**

- The paper's Theorem 2.1 is false as stated, because Definition 2.1 allows any real ε. Take w(x) = 6x − 2 on [0,1], constant outside it. It is continuous, w ≥ −2 and m(w) = 1, and ∫₀¹ |w| = 5/3. A continuous f with |f| ≤ 1 that is close to the sign of w gives m_w(f) close to 5/3, which is more than 1. The step that fails is |m(wf)| ≤ ∫ w|f|, which needs w ≥ 0.

**Check by hand**

- Decide whether the paper meant ε ≥ 0 or ε > 0. If it meant ε ≥ 0, the Lean hypothesis 0 < ε is stricter than the intended theorem, and it could be relaxed to 0 ≤ ε.
- Check the counterexample for ε < 0: w(x) = 6x − 2 on [0,1] has mean 1 and ∫₀¹ |w| = 5/3, which is more than 1.

> Note: The paper's definition of a weight is Definition 1.1, not 2.1.

## Codex (gpt-6.3-astra)

**Overall: faithful with differences.** The definitions agree on the paper's domain, and Lean proves the stated estimate with one important additional hypothesis, ε > 0. This repairs a genuine error in the paper. Its definition allows sign-changing weights, for which the estimate can fail. The formal theorem is therefore a correct but narrower version of Theorem 2.1.

**Definitions: faithful.** The mean, the weight conditions and the weighted mean agree with the paper. In particular, both definitions of a weight allow arbitrary real ε. Lean defines both means for arbitrary real-valued functions, but the theorem retains the paper's continuity hypothesis.

**Theorems: faithful with differences.** The sole theorem has the same conclusion as Theorem 2.1, with a stricter hypothesis on the weight.

- `WeightedMean.average_bounded`: weaker. Lean requires ε > 0, whereas Theorem 2.1 allows any real ε. All other hypotheses and the conclusion agree.

**Differences**

None.

**Restrictions**

- WeightedMean.average_bounded: The weight must have a strictly positive global lower bound. This excludes sign-changing weights and also excludes weights that vanish, even though nonnegativity on [0,1] suffices for the estimate.

  ```lean
  (hε : 0 < ε)
  ```

**Generalizations**

None.

**Not formalized**

None.

**Comments**

- The first inequality in the paper's proof implicitly assumes that w is nonnegative. Take ε = −2, w(x) = 1 + 3 cos(2πx), f(x) = cos(2πx) and C = 1. Then w ≥ −2 globally and m(w) = 1, but the weighted mean is 3/2. This disproves Theorem 2.1 as printed.

**Check by hand**

- Check the unrestricted choice of ε in the paper's definition against the positivity hypothesis in `WeightedMean.average_bounded`. The cosine example shows why this changes the validity of the theorem.
