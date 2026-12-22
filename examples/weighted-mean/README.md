# Example: weighted means

An invented paper of one page and its challenge. **Start with
[`deformalization/deformalization.pdf`](deformalization/deformalization.pdf)**, the document that the skill makes.

| File | What it is |
|---|---|
| [`paper.tex`](paper.tex), [`paper.pdf`](paper.pdf) | the paper |
| [`Challenge.lean`](Challenge.lean) | its challenge: three definitions and one theorem |
| [`deformalization/`](deformalization) | what the skill made of them, with each model's prompts and answers |

**The paper has a mistake, left there on purpose.** It allows a weight to be negative, and its theorem is then
false. The Lean theorem has the hypothesis that the paper needs, `0 < ε`. Codex, Gemini and Claude each found the
difference, separately, and each gave a reason why the paper's statement fails. The difference is easy to see, so
the example shows what the document looks like, and not how hard an error the models can find.

The challenge compiles with Mathlib. Its theorem and the two integrals of the counterexample were proved in Lean,
outside this repository. The programs' logs are left out, because they name folders of the computer that ran them.

To check the document, from the top of the repository:

```bash
python3 scripts/deformalize.py validate examples/weighted-mean/deformalization
```
