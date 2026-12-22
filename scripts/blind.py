#!/usr/bin/env python3
"""Blind reading of a standalone Lean challenge.

A reader who has not seen the paper describes every declaration from its code alone. Comments are
removed and the challenge's own names are replaced by neutral ones, so that the description comes
from the code and not from what its author meant.

    blind.py packet <challenge> <dir>   write the packets and the table of names
    blind.py run    <dir> --stage 1     read the definitions
    blind.py theorems <dir>             write the theorem packets, once the definitions are read
    blind.py run    <dir> --stage 2     read the theorems
    blind.py check  <dir>               check the answers against the challenge
    blind.py merge  <dir>               write blind.json, with the real names restored

The readers are Codex, Gemini (through Antigravity) and Claude, those that are available. Each has its own subfolder of <dir>, and none sees another's answers.

Stage 1 hides the names of all declarations and structure fields. Stage 2 hides the names of the
theorems, and shows each definition by its real name with the reading that this reader gave it.

A reader without a command line gets the same prompts: `<reader>/prompts/<batch>.md`, and its answer
goes in `<reader>/answers/<batch>.json`.

A reader cuts each declaration into consecutive parts and explains each part. `check` verifies that
the parts, joined, are the whole declaration, that no part is too long, and that no part holds two
fields of a structure. It can't tell whether an explanation is right.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deformalize import Failure, excerpt, key_of, read_lines, scan, sha  # noqa: E402
from models import (add_run_options, ask_all, available, chosen_readers, load,  # noqa: E402
                    models_from, refuse, save, tool_use)

PART_LIMIT = 240  # Characters of code in one part, white space aside.
BATCH_CODE = 3500  # Characters of code that one reader is asked to describe at a time.
THEOREMS = ("theorem", "lemma")
REFERENCES = Path(__file__).resolve().parent.parent / "references"
FIELD = re.compile(r"^  ([^\W\d][\w'!?]*(?: [^\W\d][\w'!?]*)*)(?=\s*(?:[({\[⦃][^=]*)?:(?!=))", re.M)


# --------------------------------------------------------------------------------------------
# Code without comments and names


def strip_comments(text: str) -> str:
    """Lean source without comments, docstrings and blank lines."""
    out, index, depth = [], 0, 0
    while index < len(text):
        pair = text[index:index + 2]
        if pair == "/-":
            depth += 1
            index += 2
        elif depth and pair == "-/":
            depth -= 1
            index += 2
        elif depth:
            index += 1
        elif pair == "--":
            while index < len(text) and text[index] != "\n":
                index += 1
        elif text[index] == '"':
            stop = index + 1
            while stop < len(text) and text[stop] != '"':
                stop += 2 if text[stop] == "\\" else 1
            out.append(text[index:stop + 1])
            index = stop + 1
        else:
            out.append(text[index])
            index += 1
    if depth:
        raise Failure("a block comment in the challenge isn't closed")
    return "\n".join(line.rstrip() for line in "".join(out).split("\n") if line.strip())


def whole(name: str) -> str:
    """A pattern for a name that isn't part of a longer one."""
    return r"(?<![\w.'!?])" + re.escape(name) + r"(?![\w'!?])"


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def declarations(challenge: Path) -> list[dict]:
    lines = read_lines(challenge)
    found = scan(lines)
    width = max(2, len(str(len(found))))
    for number, item in enumerate(found, 1):
        item["id"] = f"D{number:0{width}d}"
        item["key"] = key_of(item)
        item["code"] = strip_comments(excerpt(lines, item["start_line"], item["end_line"]))
        item["fields"] = []
        if item["kind"] in ("structure", "class") and re.search(r"\bwhere\b", item["code"]):
            body = item["code"][re.search(r"\bwhere\b", item["code"]).end():]
            item["fields"] = [name for group in FIELD.findall(body) for name in group.split()]
    return found


def opening(challenge: Path) -> str:
    """The `open` lines, which say how short Mathlib names are to be read."""
    text = strip_comments("\n".join(read_lines(challenge)))
    return "\n".join(line for line in text.split("\n") if re.match(r"(open|variable|universe)\b", line))


def hide(items: list[dict]) -> dict[str, str]:
    """Add `hidden`, the code with neutral names, to every declaration. Returns the table."""
    table = {}
    names = sorted((d for d in items if d["name"]), key=lambda d: -len(d["name"]))
    for item in names:
        table[item["id"]] = item["name"]
        for number, field in enumerate(item["fields"], 1):
            table[f"{item['id']}_{number}"] = field
    owners: dict[str, list[str]] = {}
    for item in items:
        for number, field in enumerate(item["fields"], 1):
            owners.setdefault(field, []).append(f"{item['id']}_{number}")
    for item in items:
        code = item["code"]
        # A structure's own fields first: a later field may use an earlier one.
        head = re.search(r"\bwhere\b", code) if item["fields"] else None
        if head:
            body = code[head.end():]
            for number, field in enumerate(item["fields"], 1):
                body = re.sub(whole(field), f"{item['id']}_{number}", body)
            code = code[:head.end()] + body
        for other in names:
            code = re.sub(whole(other["name"]), other["id"], code)
            if "." in other["name"]:  # `α.degree` for `MultiIndex.degree α`
                last = other["name"].rsplit(".", 1)[1]
                code = re.sub(r"(?<=[\w)])\." + re.escape(last) + r"(?![\w'!?])",
                              "." + other["id"], code)
        # A projection such as `K.fn`, when only one structure has that field.
        for field, owned in owners.items():
            if len(owned) == 1:
                code = re.sub(r"(?<=[\w)])\." + re.escape(field) + r"(?![\w'!?])",
                              "." + owned[0], code)
        item["hidden"] = code
    return table


def show(text: str, table: dict[str, str]) -> str:
    """Put the real names back, in code or in prose."""
    def real(match: re.Match) -> str:
        name = table.get(match.group(2).replace("\\", ""))
        if name is None:
            return match.group(0)
        return match.group(1) + (name.rsplit(".", 1)[-1] if match.group(1) == "." else name)
    return re.sub(r"((?<=[\w)])\.|)(?<![A-Za-z])(D\d+(?:\\?_\d+)?)(?!\w)", real, text)


# --------------------------------------------------------------------------------------------
# Packets


def batches(items: list[dict], field: str) -> list[list[dict]]:
    out, size = [[]], 0
    for item in items:
        length = len(compact(item[field]))
        if out[-1] and size + length > BATCH_CODE:
            out.append([])
            size = 0
        out[-1].append(item)
        size += length
    return [batch for batch in out if batch]


def prompt(kind: str, context: str, asked: list[str]) -> str:
    rules = (REFERENCES / "blind-reader.md").read_text(encoding="utf-8")
    return "\n\n".join([rules.rstrip(), f"## This task\n\n{kind}",
                        "Read these, in this order, one item for each: " + ", ".join(asked) + ".",
                        context]) + "\n"


def listing(items: list[tuple[str, str]]) -> str:
    return "\n\n".join(f"### {name}\n\n```lean\n{code}\n```" for name, code in items)


def reader_folders(folder: Path) -> dict[str, Path]:
    found = {p.parent.name: p.parent for p in sorted(folder.glob("*/plan.json"))}
    if not found:
        raise Failure(f"{folder} has no packet")
    return found


def packets(challenge: Path, folder: Path, readers: list[str]) -> None:
    for reader in readers:
        if (folder / reader / "answers").exists():
            print(f"{reader}: already has answers, left as it is.")
        else:
            packet(challenge, folder / reader)


def packet(challenge: Path, folder: Path) -> None:
    items = declarations(challenge)
    table = hide(items)
    definitions = [d for d in items if d["kind"] not in THEOREMS]
    theorems = [d for d in items if d["kind"] in THEOREMS]
    for item in items:
        if compact(show(item["hidden"], table)) != compact(item["code"]):
            raise Failure(f"{item['key']}: putting the names back doesn't give the original code")
    everything = "\n".join(d["hidden"] for d in definitions)
    leaks = [d["name"] for d in items if d["name"] and re.search(whole(d["name"]), everything)]
    if leaks:
        raise Failure("names still visible in the packet: " + ", ".join(leaks))

    context = ("The file opens:\n\n```lean\n" + opening(challenge) + "\n```\n\n"
               "All the definitions of the file:\n\n"
               + listing([(d["id"], d["hidden"]) for d in definitions]))
    plan = {}
    for number, batch in enumerate(batches(definitions, "hidden"), 1):
        name = f"definitions-{number}"
        ids = [d["id"] for d in batch]
        plan[name] = {"stage": 1, "asked": ids}
        save(folder, f"prompts/{name}.md", prompt(
            "The names of the file's own definitions and fields were replaced: `D07` is a "
            "definition, `D07_2` its second field, and `x.D07` is `D07` applied to `x`.",
            context, ids))
    save(folder, "names.json", table)
    save(folder, "plan.json", {
        "challenge": challenge.name, "sha256": sha(challenge.read_bytes()),
        "opening": opening(challenge), "batches": plan,
        "declarations": [{k: d[k] for k in ("id", "key", "name", "kind", "start_line", "end_line",
                                            "code", "hidden", "fields")} for d in items]})
    print(f"{len(definitions)} definitions in {len(plan)} batches, {len(theorems)} theorems.")


def theorem_packet(folder: Path) -> None:
    plan, table = load(folder, "plan.json"), load(folder, "names.json")
    problems = check(folder, 1)
    if problems:
        raise Failure("the definitions aren't read yet:\n" + "\n".join(problems))
    read = answers(folder, plan, 1)
    glossary = []
    for item in plan["declarations"]:
        if item["kind"] in THEOREMS:
            continue
        head = re.split(r":=|\bwhere\b|\n  \| ", item["code"], maxsplit=1)[0].strip()
        glossary.append(f"### {item['name'] or item['id']}\n\n```lean\n{head}\n```\n\n"
                        + show(read[item["id"]]["reading"], table))
    plan["batches"] = {k: v for k, v in plan["batches"].items() if v["stage"] == 1}
    theorems = [d for d in plan["declarations"] if d["kind"] in THEOREMS]
    for item in theorems:
        item["shown"] = re.sub(whole(item["name"]), item["id"], item["code"])
    for number, batch in enumerate(batches(theorems, "shown"), 1):
        name = f"theorems-{number}"
        ids = [d["id"] for d in batch]
        plan["batches"][name] = {"stage": 2, "asked": ids}
        save(folder, f"prompts/{name}.md", prompt(
            "These are theorems. Their names were replaced. The definitions they use have their "
            "real names, each with a description that another reader made from its code. A name "
            "is not evidence: use the description.",
            "The file opens:\n\n```lean\n" + plan["opening"] + "\n```\n\nThe theorems:\n\n"
            + listing([(d["id"], d["shown"]) for d in batch])
            + "\n\nThe definitions:\n\n" + "\n\n".join(glossary), ids))
    save(folder, "plan.json", plan)
    print(f"{len(theorems)} theorems, {len(glossary)} definitions in the glossary.")


# --------------------------------------------------------------------------------------------
# Asking the readers


SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["items"],
    "properties": {"items": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["id", "parts", "reading", "defaults", "doubts"],
        "properties": {
            "id": {"type": "string"},
            "parts": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["lean", "says"],
                "properties": {"lean": {"type": "string"}, "says": {"type": "string"}}}},
            "reading": {"type": "string"},
            "defaults": {"type": "array", "items": {"type": "string"}},
            "doubts": {"type": "array", "items": {"type": "string"}}}}}}}


def run(folder: Path, stage: int, options) -> None:
    """Ask for every answer that is missing or refused."""
    tasks = []
    for reader, own in reader_folders(folder).items():
        plan = load(own, "plan.json")
        names = [n for n, batch in plan["batches"].items() if batch["stage"] == stage]
        if not names:
            raise Failure(f"{reader} has no packet for stage {stage}"
                          + ("; run `theorems` first" if stage == 2 else ""))
        for name in names:
            problems = batch_problems(own, plan, name)
            if problems:
                if (own / "answers" / f"{name}.json").exists():
                    refuse(own, name, problems)
                tasks.append((own, name, reader))
    if not tasks:
        print("Nothing to run: every answer of this stage passes.")
        return
    ask_all(tasks, SCHEMA, models_from(options.model), options.effort, options.jobs,
            options.timeout)


# --------------------------------------------------------------------------------------------
# Checking


def batch_problems(folder: Path, plan: dict, name: str) -> list[str]:
    batch = plan["batches"][name]
    path = folder / "answers" / f"{name}.json"
    if not path.exists():
        return [f"{name}: no answer yet"]
    try:
        given = json.loads(path.read_text(encoding="utf-8"))["items"]
        ids = [item["id"] for item in given]
    except (ValueError, KeyError, TypeError) as error:
        return [f"{name}: the answer can't be read ({error!r})"]
    problems = []
    if ids != batch["asked"]:
        problems.append(f"{name}: asked for {batch['asked']}, answered {ids}")
    known = {d["id"]: d for d in plan["declarations"]}
    for item in given:
        source = known.get(item["id"])
        if source is None:
            continue
        code = source["hidden"] if batch["stage"] == 1 else source["shown"]
        parts = [compact(part["lean"]) for part in item["parts"]]
        joined, wanted = "".join(parts), compact(code)
        if joined != wanted:
            at = next((i for i, (a, b) in enumerate(zip(joined, wanted)) if a != b),
                      min(len(joined), len(wanted)))
            problems.append(f"{item['id']}: the parts aren't the whole code; they part from it at "
                            f"`{wanted[max(0, at - 20):at + 30]}`, where the answer has "
                            f"`{joined[max(0, at - 20):at + 30]}`")
        for part, short in zip(item["parts"], parts):
            if len(short) > PART_LIMIT:
                problems.append(f"{item['id']}: a part has {len(short)} characters, more than "
                                f"{PART_LIMIT}: `{short[:40]}...`")
            if not part["says"].strip():
                problems.append(f"{item['id']}: the part `{short[:40]}` has no explanation")
            if batch["stage"] == 1:
                held = [f for f in range(1, len(source["fields"]) + 1)
                        if re.search(rf"(?m)^\s*{item['id']}_{f}(?!\d)", part["lean"])]
                if len(held) > 1:
                    problems.append(f"{item['id']}: one part holds {len(held)} fields")
        if not item["reading"].strip():
            problems.append(f"{item['id']}: no reading")
    log = folder / "logs" / f"{name}.jsonl"
    used = tool_use(log.read_text(encoding="utf-8")) if log.exists() else []
    if used:
        problems.append(f"{name}: the reader used tools: {', '.join(used)}")
    return problems


def check(folder: Path, stage: int | None = None) -> list[str]:
    plan = load(folder, "plan.json")
    return [p for name, batch in plan["batches"].items() if stage in (None, batch["stage"])
            for p in batch_problems(folder, plan, name)]


def answers(folder: Path, plan: dict, stage: int | None = None) -> dict[str, dict]:
    return {item["id"]: {**item, "batch": name} for name, batch in plan["batches"].items()
            if stage in (None, batch["stage"])
            for item in load(folder, f"answers/{name}.json")["items"]}


def read_back(folder: Path) -> dict[str, dict]:
    """One reader's answers, by declaration, with the real names."""
    plan, table = load(folder, "plan.json"), load(folder, "names.json")
    problems = check(folder)
    if problems:
        raise Failure("\n".join(f"{folder.name}: {p}" for p in problems))
    read, out = answers(folder, plan), {}
    missing = [d["key"] for d in plan["declarations"] if d["id"] not in read]
    if missing:
        raise Failure(f"{folder.name}: not read: " + ", ".join(missing))
    for item in plan["declarations"]:
        answer = read[item["id"]]
        who = folder / "readers" / f"{answer['batch']}.json"
        out[item["id"]] = {
            "reader": json.loads(who.read_text(encoding="utf-8")) if who.exists() else None,
            "parts": [{"lean": show(p["lean"], table), "says": show(p["says"], table)}
                      for p in answer["parts"]],
            "reading": show(answer["reading"], table),
            "defaults": [show(t, table) for t in answer["defaults"]],
            "doubts": [show(t, table) for t in answer["doubts"]]}
    return out


def merge(folder: Path) -> None:
    folders = reader_folders(folder)
    plans = [load(own, "plan.json") for own in folders.values()]
    if len({plan["sha256"] for plan in plans}) > 1:
        raise Failure("the readers read different versions of the challenge")
    read = {reader: read_back(own) for reader, own in folders.items()}
    entries = [{"id": d["id"], "declaration": d["key"], "kind": d["kind"],
                "start_line": d["start_line"], "end_line": d["end_line"],
                "readings": {reader: found[d["id"]] for reader, found in read.items()}}
               for d in plans[0]["declarations"]]
    save(folder, "blind.json", {"challenge": plans[0]["challenge"], "sha256": plans[0]["sha256"],
                                "entries": entries})
    print(f"Wrote blind.json: {len(entries)} declarations, read by {', '.join(read)}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("packet", "theorems", "run", "check", "merge"):
        command = commands.add_parser(name)
        if name == "packet":
            command.add_argument("challenge", type=Path)
            command.add_argument("--readers", help="for example codex,claude")
        command.add_argument("folder", type=Path)
        if name == "run":
            command.add_argument("--stage", type=int, choices=(1, 2), required=True)
            add_run_options(command)
    args = parser.parse_args()
    folder = args.folder.resolve()
    try:
        if args.command == "packet":
            packets(args.challenge.resolve(), folder, chosen_readers(args.readers, available))
        elif args.command == "theorems":
            for own in reader_folders(folder).values():
                theorem_packet(own)
        elif args.command == "run":
            run(folder, args.stage, args)
        elif args.command == "merge":
            merge(folder)
        else:
            problems = [f"{r}: {p}" for r, own in reader_folders(folder).items()
                        for p in check(own)]
            print("\n".join("FAIL: " + p for p in problems) or "The answers pass.")
            return 1 if problems else 0
    except Failure as failure:
        print(failure, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
