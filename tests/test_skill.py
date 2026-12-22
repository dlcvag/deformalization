"""Tests on an invented challenge and paper. Run: python3 -m unittest discover tests"""
import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import blind  # noqa: E402
import compare  # noqa: E402
import conclude  # noqa: E402
import deformalize  # noqa: E402
import models  # noqa: E402
import paper as papers  # noqa: E402
import pitfalls  # noqa: E402
import process  # noqa: E402


def quiet(function, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args)


def pieces(code: str) -> list[dict]:
    """A cut that passes: one part for each line, and short enough."""
    return [{"lean": line, "says": "words"} for line in code.split("\n")]


def answer(folder: Path, stage: int) -> None:
    plan = blind.load(folder, "plan.json")
    known = {d["id"]: d for d in plan["declarations"]}
    for name, batch in plan["batches"].items():
        if batch["stage"] == stage:
            blind.save(folder, f"answers/{name}.json", {"items": [
                {"id": i, "parts": pieces(known[i]["hidden" if stage == 1 else "shown"]),
                 "reading": f"{i} in words", "defaults": [], "doubts": []}
                for i in batch["asked"]]})


class Blind(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        quiet(blind.packet, HERE / "Challenge.lean", self.folder)

    def change(self, edit) -> list[str]:
        """The problems found after `edit` changes the first answer."""
        answer(self.folder, 1)
        path = self.folder / "answers" / "definitions-1.json"
        data = json.loads(path.read_text())
        edit(data["items"])
        path.write_text(json.dumps(data))
        return blind.check(self.folder, 1)

    def test_packet_shows_no_name_and_no_comment(self):
        text = (self.folder / "prompts" / "definitions-1.md").read_text()
        for word in ("meanValue", "Weight", "average", "mean_one", "lower", "weight", "theorem_1",
                     "everywhere", "nested"):
            self.assertNotIn(word, text)
        self.assertIn("D02_1 x * f x", text.replace("w.", ""))

    def test_good_answers_go_through(self):
        answer(self.folder, 1)
        self.assertEqual(blind.check(self.folder, 1), [])
        quiet(blind.theorem_packet, self.folder)
        text = (self.folder / "prompts" / "theorems-1.md").read_text()
        self.assertNotIn("theorem_1_bounded", text)
        self.assertIn("Weight.average", text)
        self.assertIn("Weight in words", text)
        answer(self.folder, 2)
        merged = blind.read_back(self.folder)
        self.assertNotRegex(json.dumps(merged["D02"]["parts"]), r"D0\d")

    def test_two_readers_are_merged(self):
        both = self.folder / "both"
        quiet(blind.packets, HERE / "Challenge.lean", both, ["codex", "antigravity"])
        for stage in (1, 2):
            for own in blind.reader_folders(both).values():
                answer(own, stage)
                if stage == 1:
                    quiet(blind.theorem_packet, own)
        quiet(blind.merge, both)
        merged = json.loads((both / "blind.json").read_text())["entries"]
        self.assertEqual([e["declaration"] for e in merged],
                         ["Toy.meanValue", "Toy.Weight", "Toy.Weight.average",
                          "Toy.theorem_1_bounded"])
        self.assertEqual(set(merged[3]["readings"]), {"codex", "antigravity"})

    def test_broken_answers_are_refused(self):
        def drop_field(items): del items[1]["parts"][3]
        def alter(items): items[1]["parts"][3]["lean"] = items[1]["parts"][3]["lean"].replace("≤", "<")
        def swap(items): items[1]["parts"][2:4] = items[1]["parts"][3:1:-1]
        def silent(items): items[0]["parts"][0]["says"] = " "
        def no_reading(items): items[0]["reading"] = ""
        def missing(items): del items[2]
        def two_fields(items):
            a, b = items[1]["parts"][2:4]
            items[1]["parts"][2:4] = [{"lean": a["lean"] + "\n" + b["lean"], "says": "words"}]
        for edit in (drop_field, alter, swap, silent, no_reading, missing, two_fields):
            with self.subTest(edit.__name__):
                self.assertTrue(self.change(edit))

    def test_tool_use_is_refused(self):
        answer(self.folder, 1)
        event = {"type": "item.completed", "item": {"type": "agent_message"}}
        blind.save(self.folder, "logs/definitions-1.jsonl", json.dumps(event) + "\n")
        self.assertEqual(blind.check(self.folder, 1), [])
        event["item"]["type"] = "command_execution"
        blind.save(self.folder, "logs/definitions-1.jsonl", json.dumps(event) + "\n")
        self.assertTrue(blind.check(self.folder, 1))


class Logs(unittest.TestCase):
    """The three programs write different logs."""

    def test_answers_and_tools_are_found(self):
        def step(**fields): return {"event": "step_update", "step_update": fields}
        def refused(message): return step(step_type="tool", tool_name="run_command", state="ERROR",
                                          tool_info={"error": {"message": message}})
        reply = json.dumps({"items": []})
        def claude(tool): return {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": tool}]}}
        end = {"type": "result", "result": "", "structured_output": {"items": []}}
        gemini = {"event": "result", "result": {"response": reply}}
        for log, tools in (
                ([{"item": {"type": "agent_message", "text": reply}}], []),
                ([step(step_type="agent_response"), gemini], []),
                ([refused("Permission denied for command(ls)."), gemini], []),
                ([refused("No such file"), gemini], ["run_command"]),
                ([step(step_type="tool", tool_name="search_web", state="DONE"), gemini],
                 ["search_web"]),
                ([claude("StructuredOutput"), end], []),
                ([claude("Bash"), end], ["Bash"])):
            text = "\n".join(json.dumps(event) for event in log)
            with self.subTest(text):
                self.assertEqual(models.answer_in(text), {"items": []})
                self.assertEqual(models.tool_use(text), tools)

    def test_antigravity_never_runs_claude(self):
        with self.assertRaises(models.Failure):
            models.commands("antigravity", "claude-opus-5-5-high", "high", "/tmp", "x", {})


class Pitfalls(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        quiet(pitfalls.packet, HERE / "Challenge.lean", self.folder, ["codex", "claude"])
        for reader in ("codex", "claude"):
            self.answer(reader)

    def answer(self, reader, edit=lambda items: None):
        own = self.folder / reader
        plan = blind.load(own, "plan.json")
        def said(verdict="safe"): return {"verdict": verdict, "why": "words"}
        items = [{"id": d["key"], "marks": [{"mark": m["mark"], **said()} for m in d["marks"]],
                  "checks": [{"kind": k, **said()} for k in pitfalls.KINDS]
                  if d["kind"] == "theorem" else [], "findings": []}
                 for d in plan["declarations"]]
        edit(items)
        blind.save(own, "answers/part-1.json", {"items": items})

    @staticmethod
    def finding(lean):
        return {"kind": "default", "lean": lean, "severity": "claim", "problem": "words",
                "example": "words", "theorems": ["Toy.theorem_1_bounded"]}

    def test_complete_answers_pass_and_merge(self):
        def report(items):
            items[0]["marks"][0]["verdict"] = "problem"
            items[0]["findings"] = [self.finding("∫ x in (0 : ℝ)..1, f x")]
            items[3]["findings"] = [self.finding("mean_one : meanValue fn = 1")]
        self.answer("claude", report)
        self.assertEqual(pitfalls.check(self.folder), [])
        quiet(pitfalls.merge, self.folder)
        merged = json.loads((self.folder / "pitfalls.json").read_text())
        self.assertEqual([f["reader"] for f in merged["findings"]], ["claude"] * 2)
        self.assertEqual(merged["doubtful"][0]["verdicts"]["codex"]["verdict"], "safe")
        merged["findings"][0].update(status="refuted", reason="f is continuous")
        blind.save(self.folder, "pitfalls.json", merged)
        quiet(pitfalls.merge, self.folder)
        self.assertIn("Status: refuted. f is continuous",
                      (self.folder / "pitfalls.md").read_text())

    def test_incomplete_answers_are_refused(self):
        def no_mark(items): items[0]["marks"] = []
        def no_kind(items): del items[3]["checks"][4]
        def no_reason(items): items[3]["checks"][0]["why"] = ""
        def no_finding(items): items[3]["checks"][0]["verdict"] = "problem"
        def invented(items): items[1]["findings"] = [self.finding("ε < fn x")]
        def missing(items): del items[2]
        for edit in (no_mark, no_kind, no_reason, no_finding, invented, missing):
            with self.subTest(edit.__name__):
                self.answer("codex", edit)
                self.assertTrue(pitfalls.check(self.folder))

    def test_marks(self):
        code = "x = sSup s / 2 ^ (k - 1) + √a\n  ∑' i, fderiv ℝ f x + b ^ 2"
        found = [m["what"] for m in pitfalls.marks({"id": "D01", "code": code})]
        self.assertEqual(found, ["supremum", "division", "variable power", "root or logarithm",
                                 "infinite sum", "derivative"])


class Paper(unittest.TestCase):
    SOURCE = (r"\newcommand{\eps}{\varepsilon}\newcommand{\ball}[1]{B_{\eps}(#1)}" "\n"
              r"\newcommand{\unused}{x}\DeclareMathOperator{\argmin}{argmin}" "\n"
              r"\newtheorem{thm}{Theorem}[section]\newtheorem{rem}{\bf{Remark}}" "\n"
              r"\begin{document}" "\n" r"\begin{thm}\label{a}" "\n"
              r"\begin{equation}\label{b}x\end{equation}\end{thm}" "\n" r"\end{document}")

    def test_macros_are_taken_with_those_they_use(self):
        found = "\n".join(papers.macros(self.SOURCE, r"$\ball{x}$", []))
        self.assertIn(r"\renewcommand{\ball}[1]{B_{\eps}(#1)}", found)
        self.assertIn(r"\renewcommand{\eps}", found)
        self.assertNotIn("unused", found)
        self.assertEqual(papers.macros(self.SOURCE, r"\eps", [r"\newcommand{\eps}{e}"]), [])

    def test_macros_given_by_hand_are_not_defined_twice(self):
        source = "\\DeclareMathOperator{\\tr}{tr}\n\\begin{document}"
        for given in (r"\DeclareMathOperator{\tr}{tr}", r"\newcommand{\tr}{t}", r"\def\tr{t}",
                      r"\providecommand\tr{t}"):
            with self.subTest(given):
                self.assertEqual(papers.macros(source, r"\tr", [given]), [])
        self.assertEqual(len(papers.macros(source, r"\tr", [])), 1)

    def test_results_have_the_names_of_the_paper(self):
        self.assertEqual(papers.theorem_words(self.SOURCE)["rem"], "Remark")
        self.assertEqual(papers.result_name(self.SOURCE, "a", "3.1"), "Theorem 3.1")
        self.assertEqual(papers.result_name(self.SOURCE, "b", "1.2"), "(1.2)")

    def test_labels(self):
        found = papers.labels(r"\newlabel{a}{{3.1}{4}{Global \(L^{p}\) bound}{thm.3.1}{}}")
        self.assertEqual(found, {"a": {"number": "3.1", "page": "4", "target": "thm.3.1"}})


class Document(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        for name in ("Challenge.lean", "paper.tex", "paper.aux"):
            shutil.copy(HERE / name, self.folder)
        def entry(name, quotes, relation="definition"):
            return {"declaration": f"Toy.{name}", "title": "T", "reading": "words",
                    "paper_note": "note", "relation": relation, "quotes": quotes}
        self.spec = {
            "title": "T", "authors": "P", "header": "H", "date": "today",
            "sources": {"challenge": "Challenge.lean", "paper": "paper.tex",
                        "paper_labels": "paper.aux"},
            "conventions": [r"See \Entry{meanValue} and \Passage{main}."],
            "sections": [{"title": "All", "entries": [
                entry("meanValue", []), entry("Weight", ["weight"]),
                entry("Weight.average", ["weight"]),
                entry("theorem_1_bounded", ["weight", "main"], "statement")]}],
            # Listed in the wrong order on purpose: the numbers follow the first citation.
            "quotes": [{"id": "main", "start_line": 6, "end_line": 8, "title": "M",
                        "label": "thm:bounded"},
                       {"id": "weight", "start_line": 3, "end_line": 5, "title": "W",
                        "label": "def:weight"}]}
        self.build()

    def build(self) -> str:
        (self.folder / "paper_map.json").write_text(json.dumps(self.spec))
        quiet(deformalize.build, self.folder)
        return (self.folder / "deformalization.tex").read_text()

    def test_document_validates(self):
        self.assertEqual(deformalize.validate(self.folder, False), [])

    def test_a_passage_is_printed_once_where_it_is_first_cited(self):
        text = (self.folder / "deformalization.tex").read_text()
        for name, first in (("P1 weight", "D02"), ("P2 main", "D04")):
            self.assertEqual(text.count(f"% PASSAGE {name}\n"), 1)
            start = text.index(f"% ENTRY {first}\n")
            self.assertLess(start, text.index(f"% PASSAGE {name}\n"))
            self.assertLess(text.index(f"% PASSAGE {name}\n"), text.index(f"% END-ENTRY {first}\n"))
        third = text[text.index("% ENTRY D03"):text.index("% END-ENTRY D03")]
        self.assertIn(r"Quoted earlier: \hyperref[paper:weight]{\textbf{P1}}", third)
        self.assertIn(r"See \hyperref[entry:D01]{\textbf{D01}} and \hyperref[paper:main]", text)

    def test_broken_documents_are_refused(self):
        document = self.folder / "deformalization.tex"
        good = document.read_text()
        entry = good.index("% ENTRY D03")
        for old, new, start in (
                (r"ε ≤ fn x", r"ε < fn x", 0), (r"w\ge\varepsilon", r"w>\varepsilon", 0),
                (r"\hyperref[paper:weight]", r"\hyperref[paper:main]", entry),
                ("% PASSAGE P1 weight", "% PASSAGE P2 weight", 0), ("% ENTRY D02", "%", 0),
                ("\nwords\n", "\nother words\n", 0), (r"\textit{Not done.}", "Done.", 0)):
            with self.subTest(old):
                self.assertIn(old, good[start:])
                document.write_text(good[:start] + good[start:].replace(old, new, 1))
                self.assertTrue(deformalize.validate(self.folder, False))
        document.write_text(good)

    def test_a_changed_source_is_noticed(self):
        with (self.folder / "paper.tex").open("a") as paper:
            paper.write("% later\n")
        self.assertTrue(deformalize.validate(self.folder, False))
        self.assertEqual(deformalize.validate(self.folder, True), [])

    def test_the_document_claims_only_what_is_on_record(self):
        text = (self.folder / "deformalization.tex").read_text()
        self.assertIn(r"\textbf{D04}}&Theorem 1&", text)
        for step in ("Pitfall search", "Blind reading", "The human readings against",
                     "The Lean against"):
            line = next(ln for ln in text.split("\n") if ln.startswith(rf"\item \textbf{{{step}"))
            self.assertIn("Not done", line)
        self.compare({"lean": [], "paper": []})
        self.assertTrue(deformalize.validate(self.folder, False))  # A record that isn't printed.
        text = self.build()
        self.assertIn("for 4 of 4 declarations. They made no claims.", text)
        self.spec["sections"][0]["entries"][0]["reading"] = "changed"
        text = self.build()
        self.assertIn("for 3 of 4", text)
        self.assertIn(r"as they now stand: \hyperref[entry:D01]", text)
        self.assertEqual(deformalize.validate(self.folder, False), [])

    def compare(self, claims: dict, readers=("codex", "claude")) -> None:
        """Answers every prompt that is waiting. `claims` goes with the first declaration."""
        quiet(compare.packet, self.folder, list(readers))
        for reader in readers:
            own = self.folder / "comparison" / reader
            plan = compare.load(own, "plan.json")
            for name, batch in plan["batches"].items():
                if (own / "answers" / f"{name}.json").exists():
                    continue
                task, good = batch["task"], compare.GOOD[batch["task"]][0]
                compare.save(own, f"answers/{name}.json", {"items": [
                    {"id": i, "verdict": good, "why": "w", "claims": claims[task] if n == 0 else []}
                    for n, i in enumerate(batch["asked"])]})
                compare.save(own, f"readers/{name}.json", {
                    "reader": reader.title(), "model": "m", "date": "2026-12-22T00:00:00"})
        self.assertEqual(compare.check(self.folder), [])
        quiet(compare.merge, self.folder, "A")

    def test_a_correction_is_compared_again_and_the_claim_stays(self):
        claim = {"severity": "error", "lean": "∫ x in (0 : ℝ)..1, f x", "text": "words",
                 "problem": "p", "correction": "c"}
        self.compare({"lean": [claim], "paper": []})
        path = self.folder / "comparison" / "comparison.json"
        data = json.loads(path.read_text())
        self.assertEqual([c["reader"] for c in data["claims"]], ["claude", "codex"])
        for found in data["claims"]:
            found.update(status="corrected", reason="R")
        path.write_text(json.dumps(data))
        self.spec["sections"][0]["entries"][0]["reading"] = "better words"
        self.build()
        self.compare({"lean": [], "paper": []})
        plan = compare.load(self.folder / "comparison" / "codex", "plan.json")
        self.assertEqual(list(plan["batches"]["lean-2"]["asked"]), ["Toy.meanValue"])
        text = self.build()
        self.assertIn("They made 2 claims: 2 confirmed, and corrected in the document. Settled by A.",
                      text)
        self.assertEqual(deformalize.validate(self.folder, False), [])

    def test_bad_comparisons_are_refused(self):
        self.compare({"lean": [], "paper": []}, ("codex",))
        own = self.folder / "comparison" / "codex"
        good = compare.load(own, "answers/lean-1.json")
        claim = {"severity": "error", "lean": "fabricated", "text": "words", "problem": "p",
                 "correction": "c"}
        for change in ({"verdict": "differs"}, {"why": " "}, {"claims": [claim]},
                       {"claims": [{**claim, "lean": "f x", "text": "invented"}]}, {"id": "other"}):
            with self.subTest(change):
                compare.save(own, "answers/lean-1.json",
                             {"items": [{**good["items"][0], **change}, *good["items"][1:]]})
                self.assertTrue(compare.check(self.folder))

    def test_the_prompts_hold_what_they_should(self):
        with (self.folder / "paper.tex").open() as paper:
            text = paper.read().replace("A weight", "% private remark\nA weight")
        (self.folder / "paper.tex").write_text(text)
        quiet(compare.packet, self.folder, ["codex"])
        prompts = self.folder / "comparison" / "codex" / "prompts"
        self.assertNotIn("private remark", (prompts / "paper-1.md").read_text())
        self.assertNotIn("If $f$ is continuous", (prompts / "lean-1.md").read_text())

    def test_the_paper_is_sent_only_with_consent(self):
        quiet(compare.packet, self.folder, ["codex"])
        with self.assertRaises(deformalize.Failure):
            compare.run(self.folder, argparse.Namespace(send_paper=False))

    def conclude(self, readers=("codex", "claude")) -> dict:
        quiet(conclude.packet, self.folder, list(readers))
        name = "Toy.theorem_1_bounded"
        said = {"overall": {"verdict": "faithful", "text": "It says `Weight` with ∀ x, w ≥ ε & 100 %."},
                "definitions": {"verdict": "faithful", "text": "t", "differences": []},
                "theorems": {"verdict": "faithful", "text": "t",
                             "items": [{"id": name, "verdict": "same", "text": "t"}]},
                "restrictions": [], "generalizations": [], "not_formalized": [], "comments": [],
                "check_by_hand": ["the mean"]}
        for reader in readers:
            own = self.folder / "conclusions" / reader
            last = conclude.load(own, "plan.json")["rounds"][-1]["name"]
            conclude.save(own, f"answers/{last}.json", said)
            conclude.save(own, f"readers/{last}.json", {
                "reader": reader.title(), "model": "m", "date": "2026-12-22T00:00:00"})
        self.assertEqual(conclude.check(self.folder), [])
        quiet(conclude.merge, self.folder, "A")
        return said

    def test_conclusions_are_printed_with_the_notes(self):
        self.assertIn(r"\textbf{The models' conclusions.}", self.build())
        self.conclude()
        self.assertTrue(deformalize.validate(self.folder, False))  # A record that isn't printed.
        path = self.folder / "conclusions" / "conclusions.json"
        data = json.loads(path.read_text())
        data["conclusions"]["codex"]["notes"] = ["This is wrong."]
        path.write_text(json.dumps(data))
        quiet(conclude.merge, self.folder, None)
        text = self.build()
        self.assertIn(r"\texttt{Weight} (\hyperref[entry:D02]", text)
        self.assertEqual(text.count(r"\textbf{Note by A.} This is wrong."), 1)
        self.assertEqual(deformalize.validate(self.folder, False), [])
        if shutil.which("lualatex"):
            self.assertEqual(quiet(deformalize.make, self.folder), [])

    def test_simple_formulas_are_typeset(self):
        for given, wanted in (("X_T", r"X\textsubscript{T}"), ("D_ppH", r"D\textsubscript{pp}H"),
                              ("C^{2,1}", r"C\textsuperscript{2,1}"),
                              ("D²ₚ", r"D\textsuperscript{2}\textsubscript{p}"),
                              ("a^{x^k}", r"a\textsuperscript{x\textsuperscript{k}}"),
                              ("theorem_a", r"theorem\_a"), ("50 %", r"50 \%")):
            with self.subTest(given):
                self.assertEqual(process.formulas(given), wanted)

    def test_a_conclusion_on_earlier_texts_is_marked_and_asked_again(self):
        self.conclude()
        with (self.folder / "paper.tex").open("a") as paper:
            paper.write("later\n")
        self.assertIn("done on an earlier version of the texts", self.build())
        quiet(conclude.packet, self.folder, ["codex"])
        self.assertEqual(conclude.check(self.folder), ["codex: conclusion-2: no answer yet"])

    def test_bad_conclusions_are_refused(self):
        said, own = self.conclude(("codex",)), self.folder / "conclusions" / "codex"
        name = said["theorems"]["items"][0]["id"]
        point = {"declarations": [name], "lean": "f x", "text": "t"}
        def theorem(**change):
            return {**said["theorems"], "items": [{**said["theorems"]["items"][0], **change}]}
        for change in ({"theorems": {**said["theorems"], "items": []}},
                       {"theorems": theorem(verdict="stronger")},
                       {"theorems": theorem(verdict="weaker"), "restrictions": [point]},
                       {"restrictions": [{**point, "lean": "fabricated"}]},
                       {"restrictions": [{**point, "declarations": ["Toy.none"]}]},
                       {"comments": ["$x$"]}, {"comments": ["x" * 501]}, {"comments": ["x"] * 7},
                       {"check_by_hand": []}):
            with self.subTest(change):
                conclude.save(own, "answers/conclusion-1.json", {**said, **change})
                self.assertTrue(conclude.check(self.folder))

    def test_a_conclusion_is_independent(self):
        claim = {"severity": "remark", "lean": "f x", "text": "note", "problem": "own problem",
                 "correction": "c"}
        self.compare({"lean": [], "paper": [claim]}, ("codex",))
        quiet(conclude.packet, self.folder, ["codex", "claude"])
        prompts = [(self.folder / "conclusions" / r / "prompts" / "conclusion-1.md").read_text()
                   for r in ("codex", "claude")]
        self.assertIn("own problem", prompts[0])
        self.assertNotIn("own problem", prompts[1])
        with self.assertRaises(deformalize.Failure):
            conclude.run(self.folder, argparse.Namespace(send_paper=False))

    def test_a_map_of_the_first_version_still_builds(self):
        self.spec["front"] = {"Scope and how to read this document": ["old scope"],
                              "Conventions that matter for a human check": ["kept"],
                              "What is checked automatically": ["old checks"]}
        self.spec["paper"] = self.spec.pop("authors")
        text = self.build()
        self.assertIn("kept", text)
        self.assertNotIn("old scope", text)
        self.assertEqual(deformalize.validate(self.folder, False), [])

    def test_empty_readings_are_refused(self):
        self.spec["sections"][0]["entries"][0]["reading"] = " "
        with self.assertRaises(deformalize.Failure):
            self.build()

    def test_start_describes_every_declaration(self):
        new = self.folder / "new"
        quiet(deformalize.start, self.folder / "Challenge.lean", self.folder / "paper.tex",
              self.folder / "paper.aux", new)
        spec = json.loads((new / "paper_map.json").read_text())
        self.assertEqual(sum(len(s["entries"]) for s in spec["sections"]), 4)

    @unittest.skipUnless(shutil.which("lualatex"), "needs lualatex")
    def test_make_writes_the_pdf(self):
        self.assertEqual(quiet(deformalize.make, self.folder), [])
        self.assertTrue((self.folder / "deformalization.pdf").exists())
        self.assertTrue((self.folder / "README.md").exists())


if __name__ == "__main__":
    unittest.main()
