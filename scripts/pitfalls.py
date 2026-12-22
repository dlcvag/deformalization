#!/usr/bin/env python3
"""Search of a standalone Lean challenge for statements that don't say what they appear to say.

    pitfalls.py marks  <challenge>          list the operations that can return a default value
    pitfalls.py packet <challenge> <dir>    write the prompts
    pitfalls.py run    <dir>                ask every model that is available
    pitfalls.py check  <dir>                check that the answers are complete
    pitfalls.py merge  <dir>                write pitfalls.json and pitfalls.md, keeping any `status`
                                            and `reason` already written in pitfalls.json

The models are Codex, Gemini (through Antigravity) and Claude. Each has its own subfolder of <dir>,
and none sees another's answers. Unlike the blind reading, they see names and comments, because code
that contradicts its comment is one of the things to find.

`check` verifies that each model gave a verdict on every mark, on every kind of pitfall for every
theorem, and quoted code that exists. It can't tell whether a verdict is right: each finding is a
claim to verify, as references/verify.md says.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blind import (REFERENCES, THEOREMS, compact, declarations, reader_folders,  # noqa: E402
                   strip_comments)
from deformalize import Failure, excerpt, read_lines, sha  # noqa: E402
from models import (TITLES, add_run_options, ask_all, available, chosen_readers,  # noqa: E402
                    load, models_from, refuse, save, tool_use)

KINDS = ("default", "vacuous", "trivial", "quantifiers", "degenerate", "arithmetic", "precedence",
         "types", "domain", "assumed", "names", "comment")
VERDICTS = ("safe", "problem", "unsure")
SEVERITIES = ("claim", "reading", "minor")
BATCH_CODE = 6000  # Characters of code that one prompt asks about.
# Operations with a default value, as they look in the text. Subtraction of natural numbers looks like
# any other, so it isn't marked: the readers look for it under `arithmetic`.
RISKY = {
    "derivative": r"\b(?:iterated)?[fF]?[dD]eriv(?:Within)?\b|\bgradient(?:Within)?\b|∇|\blineDeriv\b",
    "integral": r"∫⁻?|⨍|\bintegral\b|\bcondExp\w*",
    "supremum": r"\bs(?:Sup|Inf)\b|⨆|⨅|\bi(?:Sup|Inf)\b|\bess(?:Sup|Inf)\b|\blim(?:sup|inf)\b",
    "division": r"(?<=\s)/(?=\s)|⁻¹",
    "root or logarithm": r"√|\b(?:Real\.)?sqrt\b|\b(?:Real\.)?log\b|\barc(?:sin|cos)\b",
    "variable power": r"\^(?!\s*\d)",
    "infinite sum": r"∑'|∏'|\btsum\b|\btprod\b",
    "conversion": r"\bto(?:Real|NNReal|Nat)\b|\bfloor\b|\bceil\b|⌊|⌈",
    "choice": r"\bchoose\b|\blimUnder\b|\bdefault\b|\bNat\.find\b|\bfinrank\b|\bncard\b",
}


def marks(item: dict) -> list[dict]:
    """The risky operations in one declaration, in the order of the code."""
    found = sorted((row, match.start(), what, match.group(0), line)
                   for row, line in enumerate(item["code"].split("\n"))
                   for what, pattern in RISKY.items() for match in re.finditer(pattern, line))
    return [{"mark": f"{item['id']}.{n}", "what": what, "token": token, "line": line.strip()}
            for n, (_, _, what, token, line) in enumerate(found, 1)]


def packet(challenge: Path, folder: Path, readers: list[str]) -> None:
    lines, items = read_lines(challenge), declarations(challenge)
    rules = (REFERENCES / "pitfalls.md").read_text(encoding="utf-8").rstrip()
    text = "\n".join(lines).rstrip()
    groups, size = [[]], 0
    for item in items:
        length = len(compact(item["code"]))
        if groups[-1] and size + length > BATCH_CODE:
            groups.append([])
            size = 0
        groups[-1].append(item)
        size += length
    plan = {"challenge": challenge.name, "sha256": sha(challenge.read_bytes()), "batches": {},
            "declarations": [{**{k: d[k] for k in ("id", "key", "kind", "start_line", "end_line")},
                              "source": excerpt(lines, d["start_line"], d["end_line"]),
                              "marks": marks(d)} for d in items]}
    known = {d["id"]: d for d in plan["declarations"]}
    prompts = {}
    for number, group in enumerate(groups, 1):
        asked = []
        for item in group:
            listed = [f"  - `{m['mark']}` {m['what']}, `{m['token']}` in `{m['line']}`"
                      for m in known[item["id"]]["marks"]]
            kind = "theorem" if item["kind"] in THEOREMS else "definition"
            asked.append(f"- **{item['key']}** ({kind}, line {item['start_line']})"
                         + ("\n" + "\n".join(listed) if listed else ""))
        prompts[f"part-{number}"] = "\n\n".join([
            rules, "## The file\n\n```lean\n" + text + "\n```",
            "## This task\n\nAnswer for these declarations, in this order. The marks are listed "
            "under each.\n\n" + "\n".join(asked)]) + "\n"
        plan["batches"][f"part-{number}"] = [d["id"] for d in group]
    for reader in readers:
        own = folder / reader
        if (own / "answers").exists():
            print(f"{reader}: already has answers, left as it is.")
            continue
        save(own, "plan.json", plan)
        for name, prompt in prompts.items():
            save(own, f"prompts/{name}.md", prompt)
    print(f"{len(items)} declarations, {sum(len(d['marks']) for d in known.values())} marks, "
          f"{len(prompts)} parts, for {', '.join(readers)}.")


def text_object(**fields) -> dict:
    return {"type": "object", "additionalProperties": False, "required": list(fields),
            "properties": fields}


TEXT = {"type": "string"}
VERDICT = {"type": "string", "enum": list(VERDICTS)}
SCHEMA = text_object(items={"type": "array", "items": text_object(
    id=TEXT,
    marks={"type": "array", "items": text_object(mark=TEXT, verdict=VERDICT, why=TEXT)},
    checks={"type": "array", "items": text_object(
        kind={"type": "string", "enum": list(KINDS)}, verdict=VERDICT, why=TEXT)},
    findings={"type": "array", "items": text_object(
        kind={"type": "string", "enum": list(KINDS)}, lean=TEXT,
        severity={"type": "string", "enum": list(SEVERITIES)}, problem=TEXT, example=TEXT,
        theorems={"type": "array", "items": TEXT})})})


def part_problems(folder: Path, plan: dict, name: str) -> list[str]:
    path = folder / "answers" / f"{name}.json"
    if not path.exists():
        return [f"{name}: no answer yet"]
    known = {d["key"]: d for d in plan["declarations"]}
    asked = [d["key"] for d in plan["declarations"] if d["id"] in plan["batches"][name]]
    problems = []
    # A quotation may be of a comment, or of a definition that a theorem uses.
    texts = [compact(t) for d in plan["declarations"]
             for t in (d["source"], strip_comments(d["source"]))]
    try:
        given = json.loads(path.read_text(encoding="utf-8"))["items"]
        if [i["id"] for i in given] != asked:
            return [f"{name}: asked for {asked}, answered {[i['id'] for i in given]}"]
        for item in given:
            source, key = known[item["id"]], item["id"]
            wanted = [m["mark"] for m in source["marks"]]
            if [m["mark"] for m in item["marks"]] != wanted:
                problems.append(f"{key}: the marks are {wanted}, and the answer has "
                                f"{[m['mark'] for m in item['marks']]}")
            kinds = list(KINDS) if source["kind"] in THEOREMS else []
            if [c["kind"] for c in item["checks"]] != kinds:
                problems.append(f"{key}: `checks` must have the kinds {kinds}")
            for verdict in item["marks"] + item["checks"]:
                if not verdict["why"].strip():
                    problems.append(f"{key}: a verdict has no reason")
            for finding in item["findings"]:
                quoted = compact(finding["lean"])
                if not quoted or not any(quoted in t for t in texts):
                    problems.append(f"{key}: this isn't in the challenge: `{finding['lean']}`")
            if not item["findings"] and any(v["verdict"] == "problem"
                                            for v in item["marks"] + item["checks"]):
                problems.append(f"{key}: a verdict is `problem`, and there is no finding")
    except (ValueError, KeyError, TypeError) as error:
        return [f"{name}: the answer can't be read ({error!r})"]
    log = folder / "logs" / f"{name}.jsonl"
    used = tool_use(log.read_text(encoding="utf-8")) if log.exists() else []
    if used:
        problems.append(f"{name}: the reader used tools: {', '.join(used)}")
    return problems


def check(folder: Path) -> list[str]:
    return [f"{reader}: {p}" for reader, own in reader_folders(folder).items()
            for plan in [load(own, "plan.json")] for name in plan["batches"]
            for p in part_problems(own, plan, name)]


def run(folder: Path, options) -> None:
    tasks = []
    for reader, own in reader_folders(folder).items():
        plan = load(own, "plan.json")
        for name in plan["batches"]:
            problems = part_problems(own, plan, name)
            if problems:
                if (own / "answers" / f"{name}.json").exists():
                    refuse(own, name, problems)
                tasks.append((own, name, reader))
    if not tasks:
        print("Nothing to run: every answer passes.")
        return
    ask_all(tasks, SCHEMA, models_from(options.model), options.effort, options.jobs,
            options.timeout)


def merge(folder: Path) -> None:
    problems = check(folder)
    if problems:
        raise Failure("\n".join(problems))
    folders = reader_folders(folder)
    plans = [load(own, "plan.json") for own in folders.values()]
    if len({plan["sha256"] for plan in plans}) > 1:
        raise Failure("the models read different versions of the challenge")
    plan, given = plans[0], {}
    for reader, own in folders.items():
        for name in plan["batches"]:
            for item in load(own, f"answers/{name}.json")["items"]:
                given.setdefault(item["id"], {})[reader] = item
    findings, doubtful = [], []
    for source in plan["declarations"]:
        answers = given[source["key"]]
        for reader, item in answers.items():
            for finding in item["findings"]:
                findings.append({"declaration": source["key"], "start_line": source["start_line"],
                                 "reader": reader, **finding, "status": "to verify"})
        rows = [(m["mark"], f"{m['what']}, `{m['line']}`") for m in source["marks"]]
        if source["kind"] in THEOREMS:
            rows += [(kind, "whole theorem") for kind in KINDS]
        for name, where in rows:
            said = {reader: next(v for v in item["marks"] + item["checks"]
                                 if v.get("mark", v.get("kind")) == name)
                    for reader, item in answers.items()}
            if any(v["verdict"] != "safe" for v in said.values()):
                doubtful.append({"declaration": source["key"], "about": name, "where": where,
                                 "verdicts": {r: {"verdict": v["verdict"], "why": v["why"]}
                                              for r, v in said.items()}})
    # Statuses already given are kept, so that `merge` can be run again to refresh pitfalls.md.
    same = lambda f: (f["reader"], f["declaration"], f["lean"], f["problem"])  # noqa: E731
    if (folder / "pitfalls.json").exists():
        settled = {same(f): f for f in load(folder, "pitfalls.json")["findings"]}
        for finding in findings:
            old = settled.get(same(finding), finding)
            finding.update({k: old[k] for k in ("status", "reason") if k in old})
    findings.sort(key=lambda f: (SEVERITIES.index(f["severity"]), f["start_line"], f["kind"]))
    for number, finding in enumerate(findings, 1):
        finding["id"] = f"F{number:02d}"
    save(folder, "pitfalls.json", {"challenge": plan["challenge"], "sha256": plan["sha256"],
                                   "findings": findings, "doubtful": doubtful})
    lines = [f"# Pitfall search of {plan['challenge']}", "",
             "Claims made by the models. None is verified until its status says so.", ""]
    for finding in findings:
        lines += [f"## {finding['id']}. {finding['declaration']} (line {finding['start_line']}): "
                  f"{finding['kind']}, {finding['severity']}", "",
                  f"{TITLES[finding['reader']]}. Status: {finding['status']}. "
                  f"{finding.get('reason', '')}".rstrip(), "",
                  "```lean", finding["lean"], "```", "", finding["problem"], "",
                  f"Example: {finding['example']}", "",
                  f"Theorems: {', '.join(finding['theorems']) or 'none'}", ""]
    lines += ["## Verdicts other than safe", ""]
    for row in doubtful:
        lines += [f"- **{row['declaration']}**, {row['about']} ({row['where']})"]
        lines += [f"  - {TITLES[r]}: {v['verdict']}. {v['why']}" for r, v in row["verdicts"].items()]
    save(folder, "pitfalls.md", "\n".join(lines) + "\n")
    print(f"{len(findings)} findings, {len(doubtful)} verdicts other than safe, "
          f"from {', '.join(folders)}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("marks", "packet", "run", "check", "merge"):
        command = commands.add_parser(name)
        if name in ("marks", "packet"):
            command.add_argument("challenge", type=Path)
        if name == "packet":
            command.add_argument("--readers", help="for example codex,claude; default: all available")
        if name != "marks":
            command.add_argument("folder", type=Path)
        if name == "run":
            add_run_options(command)
    args = parser.parse_args()
    try:
        if args.command == "marks":
            for item in declarations(args.challenge.resolve()):
                for m in marks(item):
                    print(f"{m['mark']}\t{item['key']}\t{m['what']}\t{m['line']}")
            return 0
        folder = args.folder.resolve()
        if args.command == "packet":
            packet(args.challenge.resolve(), folder, chosen_readers(args.readers, available))
        elif args.command == "run":
            run(folder, args)
        elif args.command == "merge":
            merge(folder)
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
