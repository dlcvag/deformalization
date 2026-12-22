# Statement audit

| Theorem | Lean | Paper | Verdict |
|---|---|---|---|
| `average_bounded` | Challenge.lean, lines 30-34 | Theorem 2.1 | weaker: it assumes 0 < ε |

- **The hypothesis 0 < ε.** The paper lets ε be any real number, in the definition of a weight and in Theorem 2.1.
  The theorem is then false. Take w(x) = 12x - 5 on [0,1], extended by constants, f(x) = 2x - 1 and C = 1: the mean
  of w is 1, |f| ≤ 1 on [0,1], and the weighted mean of f is 2. The two integrals were checked in Lean. The proof in
  the paper uses w ≥ 0 without saying so. The Lean statement is right, and the paper needs the hypothesis.
- **`meanValue` and `Weight.average`** are defined for every function, and are 0 when the integrand isn't integrable.
  Harmless: in the theorem every integrand is continuous.
- **Blind readings:** no error found, and the three agree.
- **Pitfalls:** three claims, all known and harmless.
- **Not settled:** nothing.
