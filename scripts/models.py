"""Asking a model outside this conversation, with no tools and an answer in a fixed form.

Three models can be asked: `codex`, `antigravity` (Gemini) and `claude`. Each one gets a prompt and
nothing else, in an empty folder. A prompt `prompts/<name>.md` in a folder gives `answers/<name>.json`,
`logs/<name>.jsonl` and `readers/<name>.json`. `tool_use` says whether the log shows a tool call.

Standard library only.
"""
from __future__ import annotations

import concurrent.futures
import datetime
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from deformalize import Failure

MODELS = ("codex", "antigravity", "claude")
TITLES = {"codex": "Codex", "antigravity": "Antigravity", "claude": "Claude"}
PROGRAMS = {"codex": "codex", "antigravity": "agy", "claude": "claude"}
# Antigravity has no switch that removes its tools. These rules refuse commands, files, pages and
# MCP servers. A web search still goes through, and `tool_use` finds it in the log.
DENY = {"permissions": {"allow": [], "deny": [
    "command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "mcp(*)"]}}


def save(folder: Path, name: str, data) -> None:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def load(folder: Path, name: str):
    path = folder / name
    if not path.exists():
        raise Failure(f"{path} is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def output(command: list[str]) -> str:
    """What a short command prints, or nothing if it fails."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout + done.stderr if done.returncode == 0 else ""


def gemini_models() -> list[str]:
    return re.findall(r"^(gemini-\S+)", output(["agy", "models"]), re.M)


def available() -> list[str]:
    """The models that are installed and signed in, in the order of MODELS."""
    ready = {"codex": lambda: "Logged in" in output(["codex", "login", "status"]),
             "antigravity": lambda: bool(gemini_models()),
             "claude": lambda: '"loggedIn": true' in output(["claude", "auth", "status"])}
    return [m for m in MODELS if shutil.which(PROGRAMS[m]) and ready[m]()]


def default_model(reader: str, effort: str) -> str | None:
    if reader == "codex":
        config = Path.home() / ".codex" / "config.toml"
        match = config.exists() and re.search(r'^model\s*=\s*"([^"]+)"', config.read_text(), re.M)
        return match.group(1) if match else None
    if reader == "antigravity":  # Its list has one name for each effort, the newest model first.
        return next((m for m in gemini_models() if m.endswith("-" + effort)), None)
    return None


def commands(reader: str, model: str | None, effort: str, folder: str, text: str,
             schema: dict) -> tuple[list[str], str | None]:
    """The command that asks `reader`, and its standard input."""
    if reader == "codex":
        command = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
                   "--json", "-s", "read-only", "-C", folder, "--disable", "shell_tool",
                   "--disable", "apps", "--disable", "plugins", "-c", 'web_search="disabled"',
                   "-c", f'model_reasoning_effort="{effort}"',
                   "--output-schema", f"{folder}/schema.json"]
        return command + (["-m", model] if model else []) + ["-"], text
    if reader == "antigravity":
        if not (model or "").startswith("gemini"):  # It also offers Claude models.
            raise Failure(f"Antigravity needs a Gemini model, not {model}")
        return ["agy", f"--print={text}", "--output-format", "stream-json", "--json-schema",
                f"{folder}/schema.json", "--model", model, "--disable-slash-commands",
                "--new-project", "--sandbox", "--settings", f"{folder}/settings.json"], None
    command = ["claude", "--print", "--safe-mode", "--tools", "", "--strict-mcp-config",
               "--no-session-persistence", "--effort", effort, "--output-format", "stream-json",
               "--verbose", "--json-schema", json.dumps(schema)]
    return command + (["--model", model] if model else []), text


def events(log: str) -> list[dict]:
    out = []
    for line in log.split("\n"):
        if line.startswith("{"):
            out.append(json.loads(line))
    return out


def answer_in(log: str) -> dict:
    """The answer, from the log of any of the three. Raises ValueError if there is none."""
    found = None
    for event in events(log):
        item = event.get("item") or {}
        result = event.get("result")
        if item.get("type") == "agent_message":
            found = item["text"]
        elif isinstance(result, dict) and "response" in result:  # Antigravity
            found = result["response"]
        elif event.get("type") == "result":  # Claude
            found = event.get("structured_output") or result
    if found is None:
        raise ValueError("the log has no answer")
    return found if isinstance(found, dict) else json.loads(found)


def tool_use(log: str) -> list[str]:
    """The tools that a log shows. Left out: calls that were refused, which told the reader nothing,
    and the tool with which Claude gives its answer."""
    tools = set()
    for event in events(log):
        kind = (event.get("item") or {}).get("type")
        if kind and kind not in ("agent_message", "reasoning"):
            tools.add(kind)
        step = event.get("step_update") or {}
        refused = "Permission denied" in json.dumps((step.get("tool_info") or {}).get("error", ""))
        if step.get("step_type") == "tool" and step.get("state") != "ACTIVE" and not refused:
            tools.add(step.get("tool_name") or "tool")
        if event.get("type") == "assistant":
            for block in event["message"].get("content", []):
                if block.get("type", "").endswith("tool_use") and block["name"] != "StructuredOutput":
                    tools.add(block["name"])
    return sorted(tools)


def used_model(log: str) -> str | None:
    for event in events(log):
        if event.get("subtype") == "init" and event.get("model"):
            return event["model"]
    return None


def ask(folder: Path, name: str, reader: str, schema: dict, model: str | None, effort: str,
        timeout: int) -> str:
    """Send one prompt. Returns a line that says how it went."""
    label = f"{TITLES[reader]}, {name}"
    text = (folder / "prompts" / f"{name}.md").read_text(encoding="utf-8")
    complaint = folder / "retry" / f"{name}.md"
    if complaint.exists():
        text += "\n" + complaint.read_text(encoding="utf-8")
    started = datetime.datetime.now()
    environment = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    with tempfile.TemporaryDirectory(prefix="reader-") as empty:
        save(Path(empty), "schema.json", schema)
        save(Path(empty), "settings.json", DENY)
        command, given = commands(reader, model, effort, empty, text, schema)
        try:
            done = subprocess.run(command, input=given, capture_output=True, text=True, cwd=empty,
                                  timeout=timeout, env=environment,
                                  **({"stdin": subprocess.DEVNULL} if given is None else {}))
        except subprocess.TimeoutExpired:
            return f"{label}: no answer after {timeout} s"
    save(folder, f"logs/{name}.jsonl", done.stdout)
    try:
        answer = answer_in(done.stdout)
    except (ValueError, KeyError, TypeError) as error:
        return f"{label}: failed ({error}): {(done.stderr or done.stdout)[-600:]}"
    save(folder, f"answers/{name}.json", answer)
    seconds = round((datetime.datetime.now() - started).total_seconds())
    save(folder, f"readers/{name}.json", {
        "reader": TITLES[reader], "model": used_model(done.stdout) or model or "default",
        "effort": effort, "date": started.isoformat(timespec="seconds"), "seconds": seconds})
    return f"{label}: answered in {seconds} s"


def ask_all(tasks: list[tuple[Path, str, str]], schema: dict, chosen: dict[str, str], effort: str,
            jobs: int, timeout: int) -> None:
    """`tasks` holds (folder, name of the prompt, reader). `chosen` gives a model to a reader."""
    names = {r: chosen.get(r) or default_model(r, effort) for r in {t[2] for t in tasks}}
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        waiting = [pool.submit(ask, folder, name, reader, schema, names[reader], effort, timeout)
                   for folder, name, reader in tasks]
        for done in concurrent.futures.as_completed(waiting):
            print(done.result(), flush=True)


def refuse(folder: Path, name: str, problems: list[str]) -> None:
    """Tell the reader, on its next try, why its answer was refused."""
    save(folder, f"retry/{name}.md", "## An earlier answer was refused\n\n"
         + "\n".join("- " + p for p in problems) + "\n\nAnswer the whole task again.\n")


def chosen_readers(text: str | None, default) -> list[str]:
    readers = [r.strip() for r in text.split(",")] if text else default()
    unknown = [r for r in readers if r not in MODELS]
    if unknown or not readers:
        raise Failure(f"no such reader: {', '.join(unknown)}" if unknown
                      else "no model is installed and signed in")
    return readers


def add_run_options(command) -> None:
    command.add_argument("--model", action="append", default=[], metavar="READER=MODEL",
                         help="default: Codex's configured model, the first Gemini model that "
                              "Antigravity lists, Claude Code's default")
    command.add_argument("--effort", default="high")
    command.add_argument("--jobs", type=int, default=9)
    command.add_argument("--timeout", type=int, default=3000)


def models_from(options: list[str]) -> dict[str, str]:
    if any("=" not in o for o in options):
        raise Failure("--model takes READER=MODEL")
    return dict(o.split("=", 1) for o in options)
