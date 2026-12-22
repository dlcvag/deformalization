"""The opening section of every document: what it covers, how it was made, what was checked.

`gather` reads the records that the other programs left, and `front` turns them into LaTeX. Nothing
here is written by hand for one paper, so a document can't describe a step that wasn't done: a step
without a record is printed as not done. `front` uses only what `gather` returned, which the manifest
keeps, so that `validate` can print it again and compare.
"""
from __future__ import annotations

import datetime
import json
import re
import subprocess
import unicodedata
from pathlib import Path

TITLES = {"Antigravity": "Gemini through Antigravity"}
STATUSES = {"confirmed": "confirmed", "refuted": "refuted", "known": "true but harmless or already "
            "stated", "open": "not settled", "corrected": "confirmed, and corrected in the "
            "document", "to verify": "not yet verified"}
THEOREMS = ("theorem", "lemma")
ORDER = {"confirmed": 0, "corrected": 1, "open": 1, "to verify": 2, "known": 3, "refuted": 4}
PARTS = ("overall", "definitions", "theorems")  # Each has a verdict in a model's conclusion.
SHORT = {"Antigravity": "Gemini"}
SCOPE = "Scope and how to read this document"
PLURALS = {"abbrev": ("abbreviation", "abbreviations"), "def": ("definition", "definitions"),
           "structure": ("structure", "structures"), "class": ("class", "classes"),
           "inductive": ("inductive type", "inductive types"),
           "instance": ("instance", "instances"), "notation": ("notation", "notations")}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def day(text: str) -> str:
    """`2026-12-22T07:02:20` as `22 December 2026`."""
    date = datetime.date.fromisoformat(text[:10])
    return f"{date.day} {date:%B %Y}"


def readers(folder: Path) -> list[dict]:
    """The models that answered in the folder of a step, with the days on which they did."""
    found: dict[tuple, set] = {}
    for path in sorted(folder.glob("*/readers/*.json")):
        said = load(path)
        found.setdefault((said["reader"], said["model"]), set()).add(said["date"][:10])
    return [{"reader": r, "model": m, "last": max(days)} for (r, m), days in sorted(found.items())]


def pitfalls(folder: Path, challenge_hash: str, ids: dict[str, str]) -> dict | None:
    report = folder / "pitfalls" / "pitfalls.json"
    if not report.exists():
        return None
    data = load(report)
    statuses: dict[str, int] = {}
    for finding in data["findings"]:
        statuses[finding["status"]] = statuses.get(finding["status"], 0) + 1
    return {"readers": readers(folder / "pitfalls"), "claims": len(data["findings"]),
            "current": data["sha256"] == challenge_hash, "statuses": statuses,
            "points": grouped(data["findings"], ids)}


def blind(folder: Path, challenge_hash: str) -> dict | None:
    report = folder / "readings" / "blind.json"
    if not report.exists():
        return None
    data = load(report)
    return {"readers": readers(folder / "readings"), "declarations": len(data["entries"]),
            "current": data["sha256"] == challenge_hash}


def grouped(claims: list[dict], ids: dict[str, str]) -> list[dict]:
    """Claims with the same status and reason, as one point."""
    points: dict[tuple, dict] = {}
    for claim in claims:
        reason = claim.get("reason") or claim["problem"]
        point = points.setdefault((claim["status"], reason), {
            "status": claim["status"], "text": reason, "entries": set(), "claims": 0})
        point["claims"] += 1
        point["entries"].update(ids[name] for name in [claim["declaration"],
                                                       *claim.get("theorems", [])] if name in ids)
    return [{**p, "entries": sorted(p["entries"])} for p in
            sorted(points.values(), key=lambda p: ORDER.get(p["status"], 0))]


def comparison(folder: Path, entries: list[dict]) -> dict | None:
    """The models' verdicts on the entries as they now stand, and what became of their claims."""
    path = folder / "comparison" / "comparison.json"
    if not path.exists():
        return None
    data, ids = load(path), {e["declaration"]: e["id"] for e in entries}
    tasks = {}
    for task, verdicts in data["verdicts"].items():
        current, models = {}, {}
        for entry in entries:
            for name, said in verdicts.get(entry["declaration"], {}).items():
                if said["key"] == (entry.get("comparison_keys") or entry["keys"])[task]:
                    current.setdefault(entry["id"], {})[name] = said["verdict"]
                    known = models.setdefault(name, {"reader": said["reader"], "model": said["model"],
                                                     "last": said["date"][:10]})
                    known["last"] = max(known["last"], said["date"][:10])
        claims = [c for c in data["claims"] if c["task"] == task and c["declaration"] in ids]
        statuses: dict[str, int] = {}
        for claim in claims:
            statuses[claim["status"]] = statuses.get(claim["status"], 0) + 1
        tasks[task] = {
            "models": [models[name] for name in sorted(models)], "verdicts": current,
            "pending": [e["id"] for e in entries if len(current.get(e["id"], {})) < len(models)
                        or not models],
            "claims": len(claims), "statuses": statuses, "points": grouped(claims, ids)}
    return {"settled_by": data["settled_by"], "tasks": tasks,
            "open": sum(c["status"] in ("open", "to verify") for c in data["claims"])}


def conclusions(folder: Path, key: str, ids: dict[str, str]) -> dict | None:
    """What each model concluded, in its own words. `key` stands for the present texts."""
    path = folder / "conclusions" / "conclusions.json"
    if not path.exists():
        return None
    data = load(path)
    return {"checked_by": data["checked_by"], "ids": ids,
            "current": all(c["key"] == key for c in data["conclusions"].values()),
            "models": [{"reader": c["reader"], "model": c["model"], "last": c["date"][:10],
                        "said": c["said"], "notes": c["notes"]}
                       for _, c in sorted(data["conclusions"].items())]}


def commit(challenge: Path) -> str:
    """The commit that last changed the challenge, if the file is as that commit left it."""
    def git(*words):
        done = subprocess.run(["git", "-C", str(challenge.parent), *words], capture_output=True,
                              text=True)
        return done.stdout.strip() if done.returncode == 0 else None
    try:
        if git("status", "--porcelain", "--ignored", "--", challenge.name) != "":
            return ""
        return git("log", "-1", "--format=%H", "--", challenge.name) or ""
    except OSError:
        return ""


def gather(folder: Path, spec: dict, entries: list[dict], quotes: list[dict], lines: int,
           challenge_hash: str, challenge: Path, paper_name: str, key: str) -> dict:
    kinds: dict[str, int] = {}
    for entry in entries:
        kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
    ids = {entry["declaration"]: entry["id"] for entry in entries}
    drafted = spec.get("readings", {})
    pdf = spec["sources"].get("paper_pdf")
    return {
        "kinds": kinds, "lines": lines, "passages": len(quotes), "paper": paper_name,
        "paper_pdf": Path(pdf).name if pdf else "",
        "first": entries[0]["id"], "last": entries[-1]["id"],
        "results": [{"id": e["id"], "title": e["title"], "paper": e["result"],
                     "page": e["result_page"], "target": e["result_target"]}
                    for e in entries if e["kind"] in THEOREMS],
        "pitfalls": pitfalls(folder, challenge_hash, ids), "blind": blind(folder, challenge_hash),
        "readings": {"by": drafted.get("by", ""), "drafted": drafted.get("drafted", "")},
        "comparison": comparison(folder, entries),
        "conclusions": conclusions(folder, key, ids), "commit": commit(challenge),
        "about": spec.get("about", []),
    }


# --------------------------------------------------------------------------------------------
# Printing


def escape(text: str) -> str:
    table = {"\\": r"\textbackslash{}", "^": r"\^{}", "~": r"\~{}"}
    table.update({c: "\\" + c for c in "_&%#${}"})
    return "".join(table.get(c, c) for c in text)


def listed(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def count(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def link(entry: str) -> str:
    return rf"\hyperref[entry:{entry}]{{\textbf{{{entry}}}}}"


def links(entries: list[str]) -> str:
    """Links to entries, with a run of three or more shortened to its ends."""
    numbers, runs = [int(e[1:]) for e in entries], []
    for number, entry in zip(numbers, entries):
        if runs and number == runs[-1][-1][0] + 1:
            runs[-1].append((number, entry))
        else:
            runs.append([(number, entry)])
    words = []
    for run in runs:
        names = [link(entry) for _, entry in run]
        words += [f"{names[0]}--{names[-1]}"] if len(run) > 2 else names
    return listed(words)


def who(models: list[dict]) -> str:
    return listed([f"{escape(TITLES.get(m['reader'], m['reader']))} "
                   rf"(\texttt{{{escape(m['model'])}}})" for m in models])


def when(models: list[dict]) -> str:
    return day(max(m["last"] for m in models))


def paper_page(data: dict, page: str, target: str) -> str:
    """A page of the paper, linked to the place itself if the paper's PDF is there."""
    if page and target and data["paper_pdf"]:
        return rf"\href{{sources/{data['paper_pdf']}\#{target}}}{{{page}}}"
    return page


EARLIER = " This was done on an earlier version of the challenge."


# The version whose ideas were used, as its CITATION.cff asks.
READBACK = (r"B. Naskręcki, \emph{Readback: reading compiled Lean developments back into mathematics}, "
            r"version 0.11.2, 2026, \url{https://github.com/nasqret/readback}")


def steps(data: dict) -> list[tuple[str, str]]:
    """The steps, each with what was done in this document."""
    out = []
    found = data["pitfalls"]
    text = ("Models look in the challenge for statements that don't say what they appear to say: "
            "default values, hypotheses that nothing satisfies, constants that depend on too much. "
            "They must rule on every operation that can return a default value. Each claim is then "
            "verified. ")
    if found:
        text += rf"\textit{{Done by}} {who(found['readers'])}, on {when(found['readers'])}. "
        if found["claims"]:
            text += (f"They made {count(found['claims'], 'claim', 'claims')}: " + listed(
                [f"{n} {STATUSES.get(s, s)}" for s, n in found["statuses"].items()]) + ".")
        else:
            text += "They made no claims."
        text += "" if found["current"] else EARLIER
    out.append(("Pitfall search", text if found else text + r"\textit{Not done.}"))

    read = data["blind"]
    text = ("Models that aren't shown the paper or the comments explain every piece of every "
            "declaration. They read the definitions with all their names hidden, and then the theorems "
            "with only the theorems' own names hidden. A program checks that the pieces make up the "
            "whole code, an idea adapted from " + READBACK + ". ")
    if read:
        text += (rf"\textit{{Done by}} {who(read['readers'])}, on {when(read['readers'])}, "
                 f"for {count(read['declarations'], 'declaration', 'declarations')}"
                 + (", separately." if len(read["readers"]) > 1 else "."))
        text += "" if read["current"] else EARLIER
    out.append(("Blind reading", text if read else text + r"\textit{Not done.}"))

    own = data["readings"]
    text = "Part (b) of each entry states the declaration in the paper's notation. "
    text += {"from blind": "The readings started from the blind readings.",
             "separately": "The readings were drafted before the blind reading, and separately "
                           "from it."}.get(own["drafted"], "How they were drafted isn't recorded.")
    if own["by"]:
        text += rf" \textit{{Drafted by}} {escape(own['by'])}."
    out.append(("Human readings", text))

    texts = {
        "lean": ("The human readings against the Lean", "Each model, separately, compares every "
                 "human reading with the Lean code and with its own blind reading. "),
        "paper": ("The Lean against the paper", "Each model, separately, compares every declaration "
                  "with the text of the whole paper. ")}
    check = data["comparison"] or {"tasks": {}, "settled_by": ""}
    for task, (name, text) in texts.items():
        state = check["tasks"].get(task)
        text += "Each claim is settled with the texts, never by a vote. "
        if not state or not state["models"]:
            out.append((name, text + r"\textit{Not done.}"))
            continue
        total, left = sum(data["kinds"].values()), state["pending"]
        text += (rf"\textit{{Done by}} {who(state['models'])}, on {when(state['models'])}, "
                 f"for {total - len(left)} of {total} declarations. ")
        if left:
            text += f"Not compared by all of them as they now stand: {links(left)}. "
        if state["claims"]:
            text += f"They made {count(state['claims'], 'claim', 'claims')}: " + listed(
                [f"{n} {STATUSES.get(s, s)}" for s, n in state["statuses"].items()]) + "."
            if check["settled_by"]:
                text += f" Settled by {escape(check['settled_by'])}."
        else:
            text += "They made no claims."
        out.append((name, text))
    ended = data.get("conclusions")
    text = ("Each model, separately, writes a conclusion on the whole, on the same template, from the "
            "challenge, the paper and its own findings in the step before. The conclusions are printed below "
            "as the models wrote them. ")
    if ended:
        text += rf"\textit{{Done by}} {who(ended['models'])}, on {when(ended['models'])}."
        if ended["checked_by"]:
            text += (f" Checked against the texts by {escape(ended['checked_by'])}, whose notes, if any, "
                     "follow each conclusion.")
        text += "" if ended["current"] else " This was done on an earlier version of the texts."
    out.append(("The models' conclusions", text if ended else text + r"\textit{Not done.}"))
    out.append(("Assembly", "A program copies the Lean code and the passages from the source files, "
                "numbers and links them, writes this section from the records of the steps above, "
                r"and checks the result. \textit{Done by} \texttt{deformalize.py}."))
    return out


def points(title: str, found: list[dict]) -> list[str]:
    if not found:
        return []
    out = [rf"\subsection*{{{title}}}", r"\begin{itemize}[leftmargin=*,itemsep=2pt]"]
    for point in found:
        about = f"{links(point['entries'])}, " if point["entries"] else ""
        status = STATUSES.get(point["status"], point["status"])
        out.append(rf"\item {escape(point['text'])} ({about}"
                   f"{count(point['claims'], 'claim', 'claims')}; {status}.)")
    return out + [r"\end{itemize}", ""]


def main_verdicts(data: dict) -> list[str]:
    """What each model said of each main result, before its claims were settled."""
    state = ((data["comparison"] or {}).get("tasks") or {}).get("paper")
    if not state or not state["models"] or not data["results"]:
        return []
    models = sorted({m for r in data["results"] for m in state["verdicts"].get(r["id"], {})})
    names = {"antigravity": "Gemini", "codex": "Codex", "claude": "Claude"}
    out = [r"\subsection*{The main results, as each model compared them with the paper}",
           "\\emph{Stronger} means that the Lean implies the paper's statement, and not conversely.", "",
           r"\begin{center}\small\begin{tabular}{@{}ll" + "l" * len(models) + "@{}}",
           r"\toprule \textbf{Entry}&\textbf{In the paper}" + "".join(
               rf"&\textbf{{{names.get(m, m)}}}" for m in models) + r"\\\midrule"]
    for result in data["results"]:
        said = state["verdicts"].get(result["id"], {})
        out.append(f"{link(result['id'])}&{result['paper'] or '--'}"
                   + "".join(f"&{said.get(m, '--')}" for m in models) + r"\\")
    return out + [r"\bottomrule\end{tabular}\end{center}", ""]


def raised(text: str) -> str:
    """Escaped, with Unicode's superscripts and subscripts set as such: no text font has them all."""
    out = []
    for c in text:
        kind, _, base = unicodedata.decomposition(c).partition("> ")
        if c == "\u02d2":  # The comma in a superscript such as C²˒¹.
            out.append(r"\textsuperscript{,}")
        elif kind in ("<super", "<sub"):
            out.append(rf"\text{kind[1:]}script{{{escape(unicodedata.normalize('NFKC', c))}}}")
        else:
            out.append(escape(c))
    return "".join(out)


# `C^{2,1}`, `X_T`, `D_ppH`: braces, or one character, or the same small letter repeated. Not inside a
# longer word, which is a name.
INDEX = re.compile(r"(?<![A-Za-z]{3})([_^])(?:\{([^{}]*)\}|(op\b|([a-zα-ω])\4*|[A-Z0-9∞*]))")


def formulas(text: str) -> str:
    """Plain text with its simple formulas typeset."""
    out, last = [], 0
    text = text.replace("--", "–").replace("'", "’")
    for found in INDEX.finditer(text):
        script = "subscript" if found[1] == "_" else "superscript"
        out += [raised(text[last:found.start()]),
                rf"\text{script}{{{formulas(found[2] if found[2] is not None else found[3])}}}"]
        last = found.end()
    return "".join(out) + raised(text[last:])


def prose(text: str, ids: dict[str, str]) -> str:
    """A model's words, with the Lean names in backticks set as code and linked to their entries."""
    pieces = " ".join(text.split()).split("`")
    out = []
    for n, piece in enumerate(pieces):
        if n % 2 == 0:
            out.append(formulas(piece))
            continue
        full = [i for name, i in ids.items() if name == piece or name.endswith("." + piece)]
        shown = piece.split(".", 1)[-1] if piece in ids else piece  # Without the namespace.
        code = rf"\texttt{{{escape(shown)}}}".replace(r"\_", r"\_\allowbreak{}").replace(
            ".", r".\allowbreak{}")
        out.append(code + (f" ({link(full[0])})" if len(full) == 1 else ""))
    return "".join(out)


def conclusion(model: dict, ids: dict[str, str], results: dict[str, str], checked_by: str) -> list[str]:
    """One model's conclusion, on the template."""
    said = model["said"]
    out = [rf"\ReadingPart{{{escape(SHORT.get(model['reader'], model['reader']))} "
           rf"(\texttt{{{escape(model['model'])}}})}}", r"\begingroup\ConclusionFont"]

    def listing(title: str, items: list[str]) -> list[str]:
        if not items:
            return [rf"\textbf{{{title}.}} None named.", ""]
        return [rf"\Needspace{{4\baselineskip}}\textbf{{{title}.}}",
                r"\begin{itemize}[leftmargin=*,nosep]",
                *(rf"\item {item}" for item in items), r"\end{itemize}", ""]

    def pointed(points: list[dict]) -> list[str]:
        return [links(sorted({ids[d] for d in p["declarations"] if d in ids})) + ": "
                + prose(p["text"], ids) for p in points]
    for part, title in zip(PARTS, ("Is the formalization faithful?", "The definitions:",
                                   "The theorems:")):
        out += [rf"\textbf{{{title} {said[part]['verdict'].capitalize()}.}} "
                + prose(said[part]["text"], ids), ""]
        if part == "definitions" and said[part]["differences"]:
            out += listing("Definitions that differ", pointed(said[part]["differences"]))
    out += [r"\begin{itemize}[leftmargin=*,nosep]", *(
        rf"\item {link(ids[i['id']])}"
        + (f", {results[ids[i['id']]]}" if results.get(ids[i["id"]]) else "")
        + rf": \emph{{{i['verdict']}}}. {prose(i['text'], ids)}"
        for i in said["theorems"]["items"] if i["id"] in ids), r"\end{itemize}", ""]
    out += listing("Restrictions, where the Lean covers less", pointed(said["restrictions"]))
    out += listing("Generalizations, where the Lean covers more", pointed(said["generalizations"]))
    for part, title in (("not_formalized", "Results of the paper that aren't in the challenge"),
                        ("comments", "Other comments"), ("check_by_hand", "To check by hand first")):
        out += listing(title, [prose(text, ids) for text in said[part]])
    out += [rf"\textbf{{Note{' by ' + escape(checked_by) if checked_by else ''}.}} {prose(note, ids)}" + "\n"
            for note in model["notes"]]
    return out + [r"\endgroup", ""]


def concluded(data: dict) -> list[str]:
    found = data.get("conclusions")
    if not found:
        return []
    models = found["models"]
    out = [r"\subsection*{What each model concludes}",
           "Each model wrote its conclusion without seeing the others'. The words are the model's own, and "
           "they can be wrong. Only the links and the typesetting of formulas are added, "
           "and the namespace of the Lean names is left out. Agreement between models proves nothing.", "",
           r"\begin{center}\small\begin{tabular}{@{}l" + "l" * len(models) + "@{}}",
           r"\toprule " + "".join(rf"&\textbf{{{escape(SHORT.get(m['reader'], m['reader']))}}}"
                                  for m in models) + r"\\\midrule"]
    for part, title in zip(PARTS, ("The formalization", "The definitions", "The theorems")):
        out.append(title + "".join(f"&{m['said'][part]['verdict']}" for m in models) + r"\\")
    out += [r"\bottomrule\end{tabular}\end{center}", ""]
    results = {r["id"]: r["paper"] for r in data["results"]}
    for model in models:
        out += conclusion(model, found["ids"], results, found["checked_by"])
    return out


def front(data: dict) -> list[str]:
    kinds = data["kinds"]
    others = [count(n, *PLURALS.get(k, (k, k))) for k, n in kinds.items() if k not in THEOREMS]
    theorems = sum(kinds.get(k, 0) for k in THEOREMS)
    stated = count(theorems, "theorem statement", "theorem statements")
    out = [rf"\section*{{{SCOPE}}}",
           "This document lets a mathematician who doesn't read Lean check that a formalization "
           "states what the paper states. It covers every declaration of the standalone Lean "
           f"challenge ({data['lines']} lines): {listed(others + [stated])}. The proofs are in a "
           "separate Lean solution and aren't checked here.", ""]
    if data["results"]:
        out += [r"\begin{center}\small\renewcommand{\arraystretch}{1.15}",
                r"\begin{longtable}{@{}ll>{\raggedright\arraybackslash}p{.48\linewidth}rr@{}}",
                r"\toprule \textbf{Entry}&\textbf{In the paper}&\textbf{Main result}&"
                r"\textbf{Page here}&\textbf{Paper page}\\\midrule\endhead"]
        out += [rf"{link(r['id'])}&{r['paper'] or '--'}&{r['title']}&\pageref{{entry:{r['id']}}}&"
                rf"{paper_page(data, r['page'], r['target']) or '--'}\\" for r in data["results"]]
        out += [r"\bottomrule\end{longtable}\end{center}", ""]
    out += [r"\subsection*{How to read an entry}",
            f"The entries {data['first']}--{data['last']} follow the order of the challenge. "
            "Each has three parts: (a) the exact Lean code, with its comment and line numbers; "
            "(b) a human reading, which states the same mathematics in the paper's notation; and (c) "
            "the paper's own text, set from its source with the paper's own numbers.", "",
            f"The {count(data['passages'], 'passage', 'passages')} of the paper "
            r"are numbered \textbf{P1}, \textbf{P2}, \ldots\ in the order in "
            "which they are first cited. \\textbf{Each is printed once, in the first entry that cites "
            "it.} Later entries link back to it. After the entries come an "
            r"\hyperref[passages:index]{index of the passages}, on page \pageref{passages:index}, and "
            r"the \hyperref[appendix:full-challenge]{complete challenge}, on page "
            r"\pageref{appendix:full-challenge}."
            + (rf" The \href{{sources/{data['paper_pdf']}\#page.1}}{{full paper}} is appended, "
               r"from page \the\numexpr\getpagerefnumber{guide:last}+1\relax, and keeps its own "
               "page numbers." if data["paper_pdf"] else ""), ""]
    if data["about"]:
        out += [r"\subsection*{About this paper and its formalization}"]
        for paragraph in data["about"]:
            out += [paragraph, ""]
    out += [r"\subsection*{How this document was made}", r"\begin{enumerate}[leftmargin=*,itemsep=2pt]"]
    out += [rf"\item \textbf{{{name}.}} {text}" for name, text in steps(data)]
    out += [r"\end{enumerate}", ""]
    out += concluded(data)
    out += main_verdicts(data)
    if data["pitfalls"]:
        out += points("What the pitfall search found", data["pitfalls"]["points"])
    if data["comparison"]:
        found = [p for task in data["comparison"]["tasks"].values() for p in task["points"]]
        results = {r["id"] for r in data["results"]}
        shown = [p for p in found if p["status"] not in ("refuted", "known")
                 or p["status"] == "known" and results & set(p["entries"])]
        out += points("What the comparisons found", shown)
        rest = sum(p["claims"] for p in found if p["status"] == "known" and p not in shown)
        if rest:
            out += [f"The other {count(rest, 'claim that is', 'claims that are')} true but harmless or "
                    "already stated " + ("concerns" if rest == 1 else "concern")
                    + " definitions only.", ""]
    out += [r"\subsection*{What was checked, and what was not}",
            r"\textbf{Checked by program.} Every declaration has an entry. The Lean code and the "
            "passages are identical, byte for byte, to the frozen source files, whose fingerprints are "
            "below. Line numbers, links and the paper's own numbers are right. Each passage is "
            "printed once, where it is first cited. Each theorem of the challenge has exactly one "
            r"\texttt{sorry}, the place of its proof, and nothing else has any.", "",
            r"\textbf{Not checked by program.} That a human reading is right, that the right passage "
            "was chosen, and that the challenge says what the paper says. The models' work makes an "
            "error less likely, and proves nothing. This document doesn't run Lean. "
            r"\textbf{The judgement is the reader's.}", ""]
    return out
