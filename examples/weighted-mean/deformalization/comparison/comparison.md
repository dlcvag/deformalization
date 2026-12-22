# The models' comparisons

A claim is only a claim until its status says otherwise.

## The human readings against the Lean

### Verdicts

- **D01** WeightedMean.meanValue: Antigravity, agrees; Claude, agrees; Codex, agrees
- **D02** WeightedMean.Weight: Antigravity, agrees; Claude, agrees; Codex, agrees
- **D03** WeightedMean.Weight.average: Antigravity, agrees; Claude, agrees; Codex, agrees
- **D04** WeightedMean.average_bounded: Antigravity, agrees; Claude, agrees; Codex, agrees

## The Lean against the paper

### C001. D04 WeightedMean.average_bounded: error

Antigravity. Status: confirmed. The paper's Theorem 2.1 is false as stated: for ε < 0 a weight can be negative. With w(x) = 12x − 5 on [0,1], extended by constants, f(x) = 2x − 1 and C = 1, the mean of w is 1 and the weighted mean of f is 2. The paper needs a hypothesis: ε > 0, as in the Lean, or only ε ≥ 0.

```lean
theorem average_bounded {ε : ℝ} (hε : 0 < ε) (w : Weight ε) (f : ℝ → ℝ) (C : ℝ)
    (hf : Continuous f) (hC : ∀ x ∈ Icc (0 : ℝ) 1, |f x| ≤ C) :
    |w.average f| ≤ C
```

> \begin{theorem}\label{thm:bounded} Let $w$ be a weight, and let $f\colon\R\to\R$ be continuous with $|f|\le C$ on $[0,1]$. Then \begin{equation}\label{eq:bound} |m_w(f)|\le C . \end{equation} \end{theorem}

Lean adds the extra hypothesis `0 < ε`, which is missing from both Definition `def:weight` and Theorem `thm:bounded` in the paper. Consequently, Lean's statement is strictly weaker than the paper's stated theorem. In fact, without a nonnegativity hypothesis the paper's theorem (and the step $|m_w(f)|\le\int_0^1 w|f|\,dx$ in its proof) is false: taking $\varepsilon=-2$, $w(x)=1+3\cos(2\pi x)$ (continuous on $\mathbb{R}$, $w\ge -2$, $m(w)=1$), $f(x)=\cos(2\pi x)$, and $C=1$ satisfies $|f|\le 1$ on $[0,1]$ but gives $m_w(f)=\frac{3}{2}>1$. Moreover, Lean's strict condition $\varepsilon>0$ also excludes the $\varepsilon=0$ case where the paper's theorem and proof do hold (for example, $w(x)=1+\cos(2\pi x)$ has $\inf w = 0$ and $m(w)=1$).

Correction: Add the hypothesis $\varepsilon > 0$ to Theorem `thm:bounded`: "Let $\varepsilon>0$, let $w$ be a weight, and let $f\colon\R\to\R$ be continuous with $|f|\le C$ on $[0,1]$. Then $|m_w(f)|\le C$." (Note that the paper's proof only requires $\varepsilon\ge 0$, whereas matching Lean requires $\varepsilon>0$.)

### C002. D04 WeightedMean.average_bounded: error

Claude. Status: confirmed. The paper's Theorem 2.1 is false as stated: for ε < 0 a weight can be negative. With w(x) = 12x − 5 on [0,1], extended by constants, f(x) = 2x − 1 and C = 1, the mean of w is 1 and the weighted mean of f is 2. The paper needs a hypothesis: ε > 0, as in the Lean, or only ε ≥ 0.

```lean
(hε : 0 < ε)
```

> Let $w$ be a weight, and let $f\colon\R\to\R$ be continuous with $|f|\le C$ on $[0,1]$. Then

The paper's theorem puts no condition on ε (def:weight says 'Let ε∈ℝ'), and the Lean assumes ε > 0. For ε < 0 the paper's claim is false. Take w equal to 1+3(2x−1) on [0,1] and constant outside it. Then w is continuous, w ≥ −2 and m(w) = 1, but w < 0 on part of [0,1]. A continuous f with |f| ≤ 1 that is close to sign(w) gives m_w(f) close to ∫₀¹|w| = 5/3 > 1. The step in the paper's proof that fails is $|m(wf)| \le \int_0^1 w|f|$, which needs w ≥ 0. The Lean hypothesis fixes this, but it asks for more than the proof needs: ε ≥ 0 is enough, and with 0 < ε the case ε = 0 is left out.

Correction: The theorem should assume that the weight is nonnegative, i.e. ε ≥ 0, for example by writing 'Let w be a weight with ε ≥ 0' (or with ε > 0, as in the Lean). Without this the statement is false.

### C003. D04 WeightedMean.average_bounded: error

Codex. Status: confirmed. The paper's Theorem 2.1 is false as stated: for ε < 0 a weight can be negative. With w(x) = 12x − 5 on [0,1], extended by constants, f(x) = 2x − 1 and C = 1, the mean of w is 1 and the weighted mean of f is 2. The paper needs a hypothesis: ε > 0, as in the Lean, or only ε ≥ 0.

```lean
(hε : 0 < ε)
```

> Let $w$ be a weight, and let $f\colon\R\to\R$ be continuous with $|f|\le C$ on $[0,1]$. Then

The definition in lines 20–23 permits negative weights, and the proof in line 35 implicitly assumes nonnegativity. For example, take ε = −2, w(x) = 1 + 3 cos(2πx), f(x) = cos(2πx) and C = 1. Then w ≥ −2 globally and m(w) = 1, but m_w(f) = 3/2 > 1.

Correction: Add ε > 0 to the paper's theorem to match Lean. The weaker condition w ≥ 0 on [0,1] would also suffice for the paper's proof.

### C004. D01 WeightedMean.meanValue: remark

Codex. Status: known. The Lean defines the mean for every function, and the two agree for continuous ones. The note says so.

```lean
noncomputable def meanValue (f : ℝ → ℝ) : ℝ := ∫ x in (0 : ℝ)..1, f x
```

> For a continuous function $f$ on $\R$, let

Lean defines the mean for arbitrary functions, whereas the paper introduces it only for continuous functions. This does not affect agreement on the paper's domain.

Correction: The existing note correctly states the qualification.

### C005. D03 WeightedMean.Weight.average: remark

Codex. Status: corrected. The note now says that the two weighted means agree for continuous f.

```lean
noncomputable def Weight.average {ε : ℝ} (w : Weight ε) (f : ℝ → ℝ) : ℝ :=
```

> The \emph{weighted mean} of $f$ is $m_w(f)=m(wf)$.

Lean accepts arbitrary f. The paper's definition uses m, which lines 15–18 introduce only for continuous functions. The definitions agree in the paper's setting.

Correction: Qualify the note by saying that the weighted means agree for continuous f.

### C006. D03 WeightedMean.Weight.average: remark

Codex. Status: known. The Lean defines the weighted mean for every function, and the two agree for continuous ones. The note says so.

```lean
(w : Weight ε) (f : ℝ → ℝ) : ℝ :=
  meanValue (fun x ↦ w.fn x * f x)
```

> For a continuous function $f$ on $\R$, let

Lean defines the weighted mean for arbitrary real-valued functions, while the paper introduces m for continuous functions. The definitions agree throughout the paper's stated setting.

Correction: No change is needed. The note already explains the scope of the agreement.

### Verdicts

- **D01** WeightedMean.meanValue: Antigravity, same; Claude, same; Codex, same
- **D02** WeightedMean.Weight: Antigravity, same; Claude, same; Codex, same
- **D03** WeightedMean.Weight.average: Antigravity, same; Claude, same; Codex, same
- **D04** WeightedMean.average_bounded: Antigravity, weaker; Claude, weaker; Codex, weaker
