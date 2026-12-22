#!/usr/bin/env python3
"""The conclusion of every available model, on one template: is the formalization faithful to the paper?

    conclude.py packet <dir>                 write the prompts
    conclude.py run    <dir> --send-paper    ask every model
    conclude.py check  <dir>                 check that the answers follow the template
    conclude.py merge  <dir> [--by NAME]     write conclusions/conclusions.json and conclusions.md, keeping
                                             any `notes` already written in the first

`<dir>` is the folder with `paper_map.json`. Each model has its own subfolder of `<dir>/conclusions`. It
gets the challenge, the paper, and what it found itself in `compare.py`. It gets nothing from another model,
no verdict on its claims, and none of the document's readings.

The document prints a conclusion as the model wrote it. Never edit one: whoever checks them can add to
`notes`, which is a list of sentences, and `--by` says who that is.

After the challenge or the paper changes, `packet` asks again. `check` can't tell whether a conclusion is
right. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blind import REFERENCES, compact, reader_folders  # noqa: E402
from compare import Subject, answered  # noqa: E402
from deformalize import Failure, conclusion_key  # noqa: E402
from models import (TITLES, add_run_options, ask_all, available, chosen_readers,  # noqa: E402
                    load, models_from, refuse, save, tool_use)
from pitfalls import TEXT, text_object  # noqa: E402
from process import PARTS, THEOREMS  # noqa: E402

OVERALL = ("faithful", "faithful with differences", "not faithful", "cannot tell")
VERDICTS = ("same", "stronger", "weaker", "different", "cannot tell")
LONGEST = {"overall": 800, "other": 500}
MOST = 6  # Entries of a list.


def one_of(words) -> dict:
    return {"type": "string", "enum": list(words)}


def array(items: dict) -> dict:
    return {"type": "array", "items": items}


POINT = text_object(declarations=array(TEXT), lean=TEXT, text=TEXT)
SCHEMA = text_object(
    overall=text_object(verdict=one_of(OVERALL), text=TEXT),
    definitions=text_object(verdict=one_of(OVERALL), text=TEXT, differences=array(POINT)),
    theorems=text_object(verdict=one_of(OVERALL), text=TEXT, items=array(text_object(
        id=TEXT, verdict=one_of(VERDICTS), text=TEXT))),
    restrictions=array(POINT), generalizations=array(POINT),
    not_formalized=array(TEXT), comments=array(TEXT), check_by_hand=array(TEXT))


def key(subject: Subject) -> str:
    return conclusion_key("\n".join(subject.lean), "\n".join(subject.paper))


def earlier(folder: Path, reader: str, subject: Subject) -> str:
    """What this model found itself when it compared the declarations with the paper."""
    own = folder / "comparison" / reader
    if not (own / "plan.json").exists():
        return ""
    found, lines = answered(own, load(own, "plan.json")), []
    for entry in subject.entries:
        for _, _, item in found.get(("paper", entry["declaration"]), [])[-1:]:
            lines.append(f"- `{entry['declaration']}`: {item['verdict']}. {item['why']}")
            lines += [f"  - {c['severity']}: {' '.join(c['problem'].split())}" for c in item["claims"]]
    return ("## What you found earlier, one declaration at a time\n\nSome of it was about a note that "
            "went with the declaration, and that you don't see here.\n\n" + "\n".join(lines)
            if lines else "")


def packet(folder: Path, readers: list[str]) -> None:
    subject = Subject(folder)
    rules = (REFERENCES / "conclusion.md").read_text(encoding="utf-8").rstrip()
    now = key(subject)
    theorems = [e["declaration"] for e in subject.entries if e["kind"] in THEOREMS]
    for reader in readers:
        own = folder / "conclusions" / reader
        plan = load(own, "plan.json") if (own / "plan.json").exists() else {"rounds": []}
        rounds = [r for r in plan["rounds"] if (own / "answers" / f"{r['name']}.json").exists()]
        if rounds and rounds[-1]["key"] == now:
            print(f"{reader}: already has a conclusion on these texts.")
            continue
        name = f"conclusion-{len(rounds) + 1}"
        save(own, f"prompts/{name}.md", "\n\n".join(filter(None, [
            rules, "## The challenge\n\n```lean\n" + "\n".join(subject.lean).rstrip() + "\n```",
            f"## The paper, `{subject.name}`\n\n```latex\n{subject.paper_text()}\n```",
            earlier(folder, reader, subject),
            "## The theorems of the challenge, in order\n\n" + "\n".join(f"- `{t}`" for t in theorems)]))
             + "\n")
        save(own, "plan.json", {"rounds": rounds + [{"name": name, "key": now}],
                                "challenge": "\n".join(subject.lean), "theorems": theorems,
                                "names": list(subject.ids)})
        print(f"{reader}: 1 prompt to send.")


def answer_problems(own: Path, plan: dict) -> list[str]:
    """What is wrong with the answer to the last prompt."""
    name = plan["rounds"][-1]["name"]
    path = own / "answers" / f"{name}.json"
    if not path.exists():
        return [f"{name}: no answer yet"]
    lean, problems = compact(plan["challenge"]), []
    try:
        said = json.loads(path.read_text(encoding="utf-8"))
        given = [item["id"] for item in said["theorems"]["items"]]
        if given != plan["theorems"]:
            problems.append(f"theorems: asked for {plan['theorems']}, answered {given}")
        points = {"definitions": said["definitions"]["differences"],
                  "restrictions": said["restrictions"], "generalizations": said["generalizations"]}
        texts = [("overall", said["overall"]["text"], LONGEST["overall"])]
        texts += [(part, said[part]["text"], LONGEST["other"]) for part in ("definitions", "theorems")]
        texts += [(item["id"], item["text"], LONGEST["other"]) for item in said["theorems"]["items"]]
        for part, found in points.items():
            for point in found:
                texts.append((part, point["text"], LONGEST["other"]))
                unknown = [d for d in point["declarations"] if d not in plan["names"]]
                if unknown or not point["declarations"]:
                    problems.append(f"{part}: not names of the challenge: {unknown or 'none given'}")
                if not compact(point["lean"]) or compact(point["lean"]) not in lean:
                    problems.append(f"{part}: this isn't in the challenge: `{point['lean']}`")
        for part in ("not_formalized", "comments", "check_by_hand"):
            texts += [(part, text, LONGEST["other"]) for text in said[part]]
        for part, found in [*points.items(), *((p, said[p]) for p in (
                "not_formalized", "comments", "check_by_hand"))]:
            if len(found) > MOST:
                problems.append(f"{part}: {len(found)} entries, and at most {MOST} are printed")
        if not said["check_by_hand"]:
            problems.append("check_by_hand: give at least one")
        for part, text, longest in texts:
            if not text.strip():
                problems.append(f"{part}: an empty text")
            if len(text) > longest:
                problems.append(f"{part}: a text of {len(text)} characters, and {longest} are allowed: "
                                f"\"{text[:60]}...\"")
            if re.search(r"[$\\\u0300-\u036f]", text) or text.count("`") % 2:
                problems.append(f"{part}: a dollar sign, a backslash, a combining accent or an "
                                f"unmatched backtick: \"{text[:60]}...\"")
        named = {part: {d for point in points[part] for d in point["declarations"]}
                 for part in ("restrictions", "generalizations")}
        either = named["restrictions"] | named["generalizations"]
        for item in said["theorems"]["items"]:
            where = {"stronger": named["generalizations"], "weaker": named["restrictions"],
                     "different": either}.get(item["verdict"])
            if where is not None and item["id"] not in where:
                problems.append(f"{item['id']} is {item['verdict']}, and no restriction or "
                                "generalization of that kind names it")
            if item["verdict"] in ("weaker", "different"):
                problems += [f"{part}: `faithful`, although {item['id']} is {item['verdict']}"
                             for part in ("overall", "theorems") if said[part]["verdict"] == "faithful"]
        for verdict, allowed in [(said[p]["verdict"], OVERALL) for p in PARTS] + [
                (item["verdict"], VERDICTS) for item in said["theorems"]["items"]]:
            if verdict not in allowed:
                problems.append(f"no such verdict: {verdict}")
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        return [f"{name}: the answer can't be read ({error!r})"]
    log = own / "logs" / f"{name}.jsonl"
    used = tool_use(log.read_text(encoding="utf-8")) if log.exists() else []
    return problems + ([f"{name}: the model used tools: {', '.join(used)}"] if used else [])


def check(folder: Path) -> list[str]:
    return [f"{reader}: {p}" for reader, own in reader_folders(folder / "conclusions").items()
            for p in answer_problems(own, load(own, "plan.json"))]


def run(folder: Path, options) -> None:
    if not options.send_paper:
        raise Failure("the prompts hold the paper's text. If the paper's owner agrees to send it to "
                      "the models, add --send-paper")
    waiting = []
    for reader, own in reader_folders(folder / "conclusions").items():
        if options.readers and reader not in options.readers.split(","):
            continue
        plan = load(own, "plan.json")
        name, problems = plan["rounds"][-1]["name"], answer_problems(own, plan)
        if problems:
            if (own / "answers" / f"{name}.json").exists():
                refuse(own, name, problems)
            waiting.append((own, name, reader))
    if not waiting:
        print("Nothing to run: every answer passes.")
        return
    ask_all(waiting, SCHEMA, models_from(options.model), options.effort, options.jobs, options.timeout)


def merge(folder: Path, by: str | None) -> None:
    problems = check(folder)
    if problems:
        raise Failure("\n".join(problems))
    place = folder / "conclusions"
    old = load(place, "conclusions.json") if (place / "conclusions.json").exists() else {}
    found, out = {}, ["# The models' conclusions", "", "Each is as the model wrote it.", ""]
    for reader, own in reader_folders(place).items():
        last = load(own, "plan.json")["rounds"][-1]
        said, who = load(own, f"answers/{last['name']}.json"), load(own, f"readers/{last['name']}.json")
        before = old.get("conclusions", {}).get(reader, {})
        found[reader] = {"reader": who["reader"], "model": who["model"], "date": who["date"],
                         "key": last["key"], "said": said,
                         "notes": before.get("notes", []) if before.get("said") == said else []}
        out += [f"## {TITLES[reader]} ({who['model']})", ""]
        for part in PARTS:
            out += [f"**{part.capitalize()}: {said[part]['verdict']}.** {said[part]['text']}", ""]
            out += [f"- `{i['id']}`: {i['verdict']}. {i['text']}" for i in said[part].get("items", [])]
            out += [""] if said[part].get("items") else []
        for part, points in (("differences", said["definitions"]["differences"]),
                             *((p, said[p]) for p in ("restrictions", "generalizations"))):
            out += [f"**{part.capitalize()}**", ""]
            for p in points:
                out += [f"- {', '.join(p['declarations'])}: {p['text']}", "", "  ```lean",
                        *("  " + line for line in p["lean"].split("\n")), "  ```", ""]
            out += [] if points else ["None.", ""]
        for part in ("not_formalized", "comments", "check_by_hand"):
            out += [f"**{part.replace('_', ' ').capitalize()}**", "",
                    *([f"- {text}" for text in said[part]] or ["None."]), ""]
        out += [f"> Note: {note}\n" for note in found[reader]["notes"]]
    save(place, "conclusions.json", {"checked_by": by or old.get("checked_by", ""), "conclusions": found})
    save(place, "conclusions.md", "\n".join(out))
    print(f"{len(found)} conclusions: " + "; ".join(
        f"{TITLES[r]}, {f['said']['overall']['verdict']}" for r, f in found.items()) + ".")


def main() -> int:
    parser = argparse.ArgumentParser(description=" ".join(__doc__.split("\n\n")[0].split()))
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("packet", "run", "check", "merge"):
        command = commands.add_parser(name)
        command.add_argument("folder", type=Path)
        if name in ("packet", "run"):
            command.add_argument("--readers", help="for example codex,claude; default: all available")
        if name == "run":
            command.add_argument("--send-paper", action="store_true",
                                 help="the owner agrees to send the paper's text")
            add_run_options(command)
        if name == "merge":
            command.add_argument("--by", help="who checked the conclusions and wrote the notes")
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
