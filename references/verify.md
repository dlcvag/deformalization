# Verifying what the pitfall search found

`pitfalls.md` holds claims made by models. Settle each one before you write any reading, since a real
pitfall means that the challenge has to change, and every later step would be done again.

Take the findings first, then the verdicts other than `safe`. Only the `findings` take a `status`: `merge`
drops anything that you add to the other verdicts, so settle those in `statement-audit.md`. Two models that say the same thing are
not a proof of it, and a finding that only one model made is not weaker for that.

1. **Read the code**, and follow the definitions to where the hypotheses of each theorem enter.
2. **Settle it in Lean when you can.** Work in a scratch file that imports the challenge, in the
   challenge's own project, and never edit the challenge:
   - a default value that intervenes: prove that the definition gives the wrong value on an example;
   - contradictory hypotheses: prove `False` from them;
   - a trivial conclusion: prove the theorem with a useless witness, or without a hypothesis;
   - a default value that is excluded: prove, from the theorem's hypotheses, the existence,
     integrability or boundedness that is needed.
3. **Give it a `status`** in `pitfalls.json` and a `reason` in one line, in plain text
   with Unicode symbols (ε ≤ 1), not LaTeX, then run `merge` again to
   refresh `pitfalls.md`:
   - `confirmed`: with the example, and whether Lean checked it;
   - `refuted`: with the hypothesis that excludes it;
   - `known`: right, and harmless or intended; the document must say it;
   - `open`: not settled.

**A confirmed finding that changes what a theorem says goes to the owner at once.** Say which theorem,
the example, and a possible repair. Don't change the challenge yourself, and don't go on until
the owner decides. A blind reading that is already running may finish.

The `known` ones go into the readings of the declarations and into the conventions of the document.
Report how many claims each model made, and how many of them were right.
