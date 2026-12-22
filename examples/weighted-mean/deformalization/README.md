<!-- Written by deformalize.py. Changes made here are lost. -->

# Deformalization

4 declarations of the Lean challenge, 1 of them theorems, with 3 passages of `paper.tex`.

- [deformalization.pdf](deformalization.pdf): the document. Its first pages say how to read it, how it was made and what was checked.
- [paper_map.json](paper_map.json): the editorial input: the human readings and the choice of passages.
- [statement-audit.md](statement-audit.md): the differences between the Lean and the paper.
- [pitfalls/pitfalls.md](pitfalls/pitfalls.md): the pitfall search, with the verdict on each claim.
- [readings/blind.json](readings/blind.json): the blind readings.
- [comparison/comparison.md](comparison/comparison.md): the comparisons with the Lean and with the paper, with the verdict on each claim.
- [conclusions/conclusions.md](conclusions/conclusions.md): each model's conclusion on the whole.
- [manifest.json](manifest.json): the lines and fingerprints that the validator checks.
- [sources](sources): the frozen copies that the document quotes.

This folder holds text of the paper. Keep it out of public repositories while the paper isn't public.

After a change in the challenge, the paper or a reading, review what changed and run, with the script of the deformalization skill:

```bash
python3 deformalize.py make .
```
