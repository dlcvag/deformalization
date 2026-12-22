#!/usr/bin/env python3
"""Comparison of a deformalization by every available model: its human readings with the Lean code, and
the Lean code with the paper.

    compare.py packet <dir>                 write the prompts, for what isn't compared yet
    compare.py run    <dir> --send-paper    ask every model
    compare.py check  <dir>                 check that the answers are complete
    compare.py merge  <dir> [--by NAME]     write comparison/comparison.json and comparison.md, keeping
                                            any `status` and `reason` already written in the first

`<dir>` is the folder with `paper_map.json`. There are two tasks. In `lean`, a model compares each human
reading with the code and with its own blind reading. In `paper`, it compares each declaration with the
paper's text. Each model has its own subfolder of `<dir>/comparison`, and none sees another's answers.

The prompts hold the human readings and the paper's text, so `run` refuses to send them without
`--send-paper`: the owner of the paper must have agreed.

After a reading, a passage or the challenge changes, `packet` asks again about what changed, and the
earlier answers are kept. `check` finds missing answers and invented quotations. It can't tell whether a
verdict is right: each claim is to be settled with the code, never by counting the models.

Standard library only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blind import REFERENCES, compact, reader_folders  # noqa: E402
from deformalize import (Failure, collect, comparison_keys, excerpt, modern, read_lines,  # noqa: E402
                         scan, sha)
from models import (TITLES, add_run_options, ask_all, available, chosen_readers,  # noqa: E402
                    load, models_from, refuse, save, tool_use)
from paper import uncommented_same_length  # noqa: E402
from pitfalls import TEXT, text_object  # noqa: E402

GOOD = {"lean": ("agrees",), "paper": ("same", "stronger", "none")}
VERDICTS = {"lean": ("agrees", "differs", "unsure"),
            "paper": ("same", "stronger", "weaker", "different", "none", "unsure")}
SEVERITIES = ("error", "omission", "remark")
BATCH = {"lean": 40000, "paper": 9000}  # Characters that one prompt asks about.
TASKS = {
    "lean": """Each declaration has a *human reading*, which should state in mathematical language exactly
what the Lean code says. In it, `\\Entry{X}` is a link to the declaration `X`, whose own reading is
elsewhere, and relying on it is fine. For most declarations there is also the reading that you made
earlier from the code alone, without the paper. Where the two readings differ in mathematics, settle it
with the code: either can be wrong. A reading of a theorem may go on to outline the proof, which should
only be free of contradiction with the statement. The `text` of a claim is from the human reading.

Verdicts: `agrees`, the human reading says what the code says; `differs`; `unsure`.""",
    "paper": """Compare each declaration with the paper, whose LaTeX source is below with its line numbers. The
document quotes for each declaration the lines listed under it, with a note. Judge the declaration
against the whole paper, not only against those lines. Say also if the lines are the wrong ones, or if
the paper says something elsewhere that matters. The `text` of a claim is from the paper or the note,
without line numbers.

Verdicts: `same`, equivalent to what the paper says; `stronger`, the Lean implies the paper's statement,
and not conversely; `weaker`, the paper's statement implies the Lean, and not conversely; `different`,
neither; `none`, the paper has nothing that corresponds; `unsure`. For a theorem, judge it as a whole: a
stronger hypothesis makes a weaker theorem. A definition that the paper's setting makes equivalent is
`same`, with a `remark` if the setting matters.""",
}


def schema(task: str) -> dict:
    return text_object(items={"type": "array", "items": text_object(
        id=TEXT, verdict={"type": "string", "enum": list(VERDICTS[task])}, why=TEXT,
        claims={"type": "array", "items": text_object(
            severity={"type": "string", "enum": list(SEVERITIES)}, lean=TEXT, text=TEXT,
            problem=TEXT, correction=TEXT)})})


class Subject:
    """The document as it now stands: its entries, and the texts that they are compared with."""

    def __init__(self, folder: Path):
        spec = modern(json.loads((folder / "paper_map.json").read_text(encoding="utf-8")))
        places = {key: (folder / path).resolve() for key, path in spec["sources"].items()}
        self.lean = read_lines(places["challenge"])
        self.paper = read_lines(places["paper"])
        self.name = places["paper"].name
        self.entries, _ = collect(spec, scan(self.lean))
        self.ranges = {q["id"]: (q["start_line"], q["end_line"]) for q in spec["quotes"]}
        self.conventions = spec.get("conventions", [])
        self.ids = {e["declaration"]: e["id"] for e in self.entries}
        challenge = sha(places["challenge"].read_bytes())
        for entry in self.entries:
            entry["code"] = excerpt(self.lean, entry["start_line"], entry["end_line"])
            passages = [excerpt(self.paper, *self.ranges[q]) for q in entry["quotes"]]
            entry["keys"] = comparison_keys(challenge, entry["reading"], entry["paper_note"], passages)
        blind = folder / "readings" / "blind.json"
        self.blind = {e["declaration"]: e["readings"] for e in json.loads(
            blind.read_text(encoding="utf-8"))["entries"]} if blind.exists() else {}

    def paper_text(self) -> str:
        """The body of the paper with line numbers, without comments, which may be private."""
        text = uncommented_same_length("\n".join(self.paper)).split("\n")
        first = next((n for n, t in enumerate(text) if r"\begin{document}" in t), -1) + 1
        last = next((n for n, t in enumerate(text) if r"\end{document}" in t), len(text))
        return "\n".join(f"{n + 1}: {text[n].rstrip()}" for n in range(first, last)
                         if text[n].strip())

    def asked(self, task: str, reader: str, entry: dict) -> str:
        out = f"### {entry['declaration']}\n\nLines {entry['start_line']}--{entry['end_line']} of the challenge."
        if task == "paper":
            lines = ", ".join(f"{a}--{b}" for a, b in (self.ranges[q] for q in entry["quotes"]))
            return out + f" Quoted lines of the paper: {lines or 'none'}.\n\nNote: {entry['paper_note']}"
        out += f"\n\n**Human reading**\n\n{entry['reading']}"
        own = self.blind.get(entry["declaration"], {}).get(reader)
        if own:
            notes = "".join(f"\n- {t}" for t in own["defaults"] + own["doubts"])
            out += f"\n\n**Your earlier reading, from the code alone**\n\n{own['reading']}{notes}"
        return out


def answered(own: Path, plan: dict) -> dict[tuple[str, str], tuple[str, dict]]:
    """For each task and declaration, the batches that answered it: the last one is the present one."""
    found: dict = {}
    for name, batch in plan["batches"].items():
        path = own / "answers" / f"{name}.json"
        if path.exists() and not batch_problems(own, plan, name):
            for item in load(own, f"answers/{name}.json")["items"]:
                found.setdefault((batch["task"], item["id"]), []).append(
                    (batch["asked"][item["id"]]["key"], name, item))
    return found


def packet(folder: Path, readers: list[str]) -> None:
    subject = Subject(folder)
    rules = (REFERENCES / "compare-reader.md").read_text(encoding="utf-8").rstrip()
    challenge = "## The challenge\n\n```lean\n" + "\n".join(subject.lean).rstrip() + "\n```"
    paper = f"## The paper, `{subject.name}`\n\n```latex\n{subject.paper_text()}\n```"
    for reader in readers:
        own = folder / "comparison" / reader
        plan = load(own, "plan.json") if (own / "plan.json").exists() else {"batches": {}}
        # A batch that wasn't answered is written again, with the texts as they now stand.
        plan["batches"] = {n: b for n, b in plan["batches"].items()
                           if (own / "answers" / f"{n}.json").exists()}
        done, new = answered(own, plan), 0
        for task in TASKS:
            groups, size = [[]], 0
            for entry in subject.entries:
                if any(key == entry["keys"][task] for key, _, _ in
                       done.get((task, entry["declaration"]), [])):
                    continue
                text = subject.asked(task, reader, entry)
                length = len(text) if task == "lean" else len(entry["code"])
                if groups[-1] and size + length > BATCH[task]:
                    groups.append([])
                    size = 0
                groups[-1].append((entry, text))
                size += length
            for group in filter(None, groups):
                number = 1 + sum(b["task"] == task for b in plan["batches"].values())
                name = f"{task}-{number}"
                asked = [entry["declaration"] for entry, _ in group]
                save(own, f"prompts/{name}.md", "\n\n".join([
                    rules, challenge, *([
                        "## What the document already says\n\nThese conventions are printed on its first "
                        "pages. Don't make a claim that only repeats them.\n\n"
                        + "\n\n".join(subject.conventions)] if subject.conventions else []), *([paper] if task == "paper" else []),
                    "## This task\n\n" + TASKS[task],
                    "Answer for these, in this order: " + ", ".join(asked) + ".",
                    *(text for _, text in group)]) + "\n")
                plan["batches"][name] = {"task": task, "asked": {
                    entry["declaration"]: {"key": entry["keys"][task], "text": entry[
                        "reading" if task == "lean" else "paper_note"]} for entry, _ in group}}
                new += 1
        plan["challenge"] = "\n".join(subject.lean)
        plan["paper"] = uncommented_same_length("\n".join(subject.paper))
        save(own, "plan.json", plan)
        print(f"{reader}: {new} prompts to send.")


def batch_problems(own: Path, plan: dict, name: str) -> list[str]:
    path, batch = own / "answers" / f"{name}.json", plan["batches"][name]
    if not path.exists():
        return [f"{name}: no answer yet"]
    task, problems = batch["task"], []
    lean = compact(plan["challenge"])
    try:
        given = json.loads(path.read_text(encoding="utf-8"))["items"]
        if [i["id"] for i in given] != list(batch["asked"]):
            return [f"{name}: asked for {list(batch['asked'])}, answered {[i['id'] for i in given]}"]
        for item in given:
            texts = [compact(batch["asked"][item["id"]]["text"])]
            texts += [compact(plan["paper"])] if task == "paper" else []
            if item["verdict"] not in VERDICTS[task] or not item["why"].strip():
                problems.append(f"{item['id']}: no verdict, or no reason")
            if item["verdict"] not in GOOD[task] and not item["claims"]:
                problems.append(f"{item['id']}: the verdict is {item['verdict']}, without a claim")
            for claim in item["claims"]:
                if not compact(claim["lean"]) or compact(claim["lean"]) not in lean:
                    problems.append(f"{item['id']}: this isn't in the challenge: `{claim['lean']}`")
                # An omission may have no text to point to.
                if compact(claim["text"]) and not any(compact(claim["text"]) in t for t in texts):
                    problems.append(f"{item['id']}: this isn't in the text: `{claim['text']}`")
    except (ValueError, KeyError, TypeError) as error:
        return [f"{name}: the answer can't be read ({error!r})"]
    log = own / "logs" / f"{name}.jsonl"
    used = tool_use(log.read_text(encoding="utf-8")) if log.exists() else []
    return problems + ([f"{name}: the reader used tools: {', '.join(used)}"] if used else [])


def check(folder: Path) -> list[str]:
    return [f"{reader}: {p}" for reader, own in reader_folders(folder / "comparison").items()
            for plan in [load(own, "plan.json")] for name in plan["batches"]
            for p in batch_problems(own, plan, name)]


def run(folder: Path, options) -> None:
    if not options.send_paper:
        raise Failure("the prompts hold the human readings and the paper's text. If the paper's owner "
                      "agrees to send them to the models, add --send-paper")
    waiting: dict[str, list] = {task: [] for task in TASKS}
    for reader, own in reader_folders(folder / "comparison").items():
        if options.readers and reader not in options.readers.split(","):
            continue
        plan = load(own, "plan.json")
        for name, batch in plan["batches"].items():
            problems = batch_problems(own, plan, name)
            if problems:
                if (own / "answers" / f"{name}.json").exists():
                    refuse(own, name, problems)
                waiting[batch["task"]].append((own, name, reader))
    waiting = {task: tasks for task, tasks in waiting.items() if tasks}
    if not waiting:
        print("Nothing to run: every answer passes.")
        return
    jobs = max(1, options.jobs // len(waiting))
    with concurrent.futures.ThreadPoolExecutor(len(waiting)) as pool:  # Both tasks at once.
        for done in [pool.submit(ask_all, tasks, schema(task), models_from(options.model),
                                 options.effort, jobs, options.timeout)
                     for task, tasks in waiting.items()]:
            done.result()


def merge(folder: Path, by: str | None) -> None:
    problems = check(folder)
    if problems:
        raise Failure("\n".join(problems))
    subject, place = Subject(folder), folder / "comparison"
    verdicts = {task: {e["declaration"]: {} for e in subject.entries} for task in TASKS}
    claims = []
    for reader, own in reader_folders(place).items():
        plan = load(own, "plan.json")
        for (task, name), rounds in answered(own, plan).items():
            if name not in subject.ids:
                continue
            for key, batch, item in rounds:
                claims += [{"task": task, "declaration": name, "reader": reader, "key": key, **claim,
                            "status": "to verify"} for claim in item["claims"]]
            key, batch, item = rounds[-1]
            who = load(own, f"readers/{batch}.json")
            verdicts[task][name][reader] = {
                "verdict": item["verdict"], "why": item["why"], "key": key,
                "reader": who["reader"], "model": who["model"], "date": who["date"]}
    same = lambda c: tuple(c[k] for k in ("task", "declaration", "reader", "lean",  # noqa: E731
                                          "problem"))
    old = load(place, "comparison.json") if (place / "comparison.json").exists() else {}
    settled = {same(c): c for c in old.get("claims", [])}
    for claim in claims:
        claim.update({k: v for k, v in settled.get(same(claim), {}).items()
                      if k in ("status", "reason")})
    order = {name: n for n, name in enumerate(subject.ids)}
    claims.sort(key=lambda c: (list(TASKS).index(c["task"]), SEVERITIES.index(c["severity"]),
                               order[c["declaration"]], c["reader"]))
    for number, claim in enumerate(claims, 1):
        claim["id"] = f"C{number:03d}"
    save(place, "comparison.json", {"settled_by": by or old.get("settled_by", ""),
                                    "verdicts": verdicts, "claims": claims})
    out = ["# The models' comparisons", "", "A claim is only a claim until its status says otherwise.", ""]
    heads = {"lean": "The human readings against the Lean", "paper": "The Lean against the paper"}
    for task in TASKS:
        out += [f"## {heads[task]}", ""]
        for claim in (c for c in claims if c["task"] == task):
            out += [f"### {claim['id']}. {subject.ids[claim['declaration']]} {claim['declaration']}: "
                    f"{claim['severity']}", "", f"{TITLES[claim['reader']]}. Status: {claim['status']}. "
                    f"{claim.get('reason', '')}".rstrip(), "", "```lean", claim["lean"], "```", "",
                    f"> {' '.join(claim['text'].split())}", "", claim["problem"], "",
                    f"Correction: {claim['correction']}", ""]
        out += ["### Verdicts", ""]
        for name, said in verdicts[task].items():
            out.append(f"- **{subject.ids[name]}** {name}: "
                       + "; ".join(f"{TITLES[r]}, {v['verdict']}" for r, v in said.items()))
        out.append("")
    save(place, "comparison.md", "\n".join(out))
    print(f"{len(claims)} claims, {sum(c['status'] == 'to verify' for c in claims)} to verify.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("packet", "run", "check", "merge"):
        command = commands.add_parser(name)
        command.add_argument("folder", type=Path)
        if name in ("packet", "run"):
            command.add_argument("--readers", help="for example codex,claude; default: all available")
        if name == "run":
            command.add_argument("--send-paper", action="store_true",
                                 help="the owner agrees to send the readings and the paper's text")
            add_run_options(command)
        if name == "merge":
            command.add_argument("--by", help="who settled the claims")
    args = parser.parse_args()
    folder = args.folder.resolve()
    try:
        if args.command == "packet":
            packet(folder, chosen_readers(args.readers, available))
        elif args.command == "run":
            run(folder, args)
        elif args.command == "merge":
            merge(folder, args.by)
        else:
            problems = check(folder)
            print("\n".join("FAIL: " + p for p in problems) or "The answers pass.")
            return 1 if problems else 0
    except Failure as failure:
        print(failure, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
