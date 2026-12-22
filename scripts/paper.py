"""What the document takes from the paper's LaTeX by itself: numbers, pages, theorem names, macros.

Standard library only. This reads ordinary LaTeX, not all of TeX: a definition it can't read is left
out, and can be given by hand in `paper_macros`.
"""
from __future__ import annotations

import re

# Used when the paper takes its theorem environments from its class, and has no \newtheorem.
USUAL_THEOREMS = {"theorem": "Theorem", "lemma": "Lemma", "corollary": "Corollary",
                  "proposition": "Proposition", "definition": "Definition", "remark": "Remark",
                  "example": "Example", "problem": "Problem", "assumption": "Assumption",
                  "hyp": "Assumption", "conjecture": "Conjecture"}
UPRIGHT = {"Definition", "Remark", "Example", "Problem", "Assumption", "Setting", ""}
EQUATIONS = {"equation", "align", "gather", "multline", "eqnarray", "alignat", "flalign",
             "subequations"}
DEFINES = re.compile(r"\\(newcommand|renewcommand|providecommand|DeclareMathOperator|def)(\*?)\s*")


def braced(text: str, start: int, pair: str = "{}") -> int:
    """The index after the group that opens at `start`, or -1."""
    if start >= len(text) or text[start] != pair[0]:
        return -1
    depth, index = 0, start
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        depth += (text[index] == pair[0]) - (text[index] == pair[1])
        index += 1
        if depth == 0:
            return index
    return -1


def uncommented(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", "%", text)


def labels(aux: str) -> dict[str, dict]:
    """The number, page and link target of every label of a LaTeX auxiliary file."""
    found = {}
    for match in re.finditer(r"^\\newlabel\{", aux, re.M):
        end = braced(aux, match.end() - 1)
        close = braced(aux, end)
        if end < 0 or close < 0:
            continue
        name, inside, fields, at = aux[match.end():end - 1], aux[end + 1:close - 1], [], 0
        while (stop := braced(inside, at)) > 0:
            fields.append(inside[at + 1:stop - 1])
            at = stop
        if fields:
            fields += [""] * (5 - len(fields))
            found.setdefault(name, {"number": fields[0], "page": fields[1], "target": fields[3]})
    return found


def plain(word: str) -> str:
    """A theorem name without its formatting: `\\bf{Remark}` is `Remark`."""
    return re.sub(r"\\[A-Za-z]+\s*|[{}]", "", word).strip()


def theorem_words(source: str) -> dict[str, str]:
    """The word that each theorem-like environment prints."""
    words = dict(USUAL_THEOREMS)
    for match in re.finditer(r"\\newtheorem\*?\s*\{(\w+)\}\s*(?:\[\w+\])?\s*(?=\{)",
                             uncommented(source)):
        text = uncommented(source)
        words[match.group(1)] = plain(text[match.end() + 1:braced(text, match.end()) - 1])
    return words


def enclosing(source: str, label: str) -> list[tuple[str, int, int]]:
    """The environments around a label, from the outermost: name, first and last line."""
    spot = re.search(r"\\label\s*\{" + re.escape(label) + r"\}", source)
    if not spot:
        return []
    stack, found = [], []
    for match in re.finditer(r"\\(begin|end)\{([^}]*)\}", uncommented_same_length(source)):
        if match.group(1) == "begin":
            stack.append((match.group(2), match.start()))
        elif stack:
            name, start = stack.pop()
            if start < spot.start() < match.start() and name != "document":
                found.append((name, source.count("\n", 0, start) + 1,
                              source.count("\n", 0, match.end()) + 1))
    return found[::-1]


def uncommented_same_length(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", lambda m: " " * len(m.group()), text)


def result_name(source: str, label: str, number: str) -> str:
    """How the paper calls what a label marks: `Theorem 3.1`, `(1.1)`."""
    if not number:
        return ""
    words = theorem_words(source)
    around = [name.rstrip("*") for name, _, _ in enclosing(source, label)]
    for name in reversed(around):
        if name in EQUATIONS:
            return f"({number})"
        if name in words:
            return f"{words[name]} {number}".strip()
    line = next((ln for ln in source.split("\n") if f"\\label{{{label}}}" in ln), "")
    return f"Section {number}" if re.search(r"\\(sub)*section", line) else number


def macros(source: str, used_in: str, given: list[str]) -> list[str]:
    """The paper's own definitions of the commands in `used_in`, and of those that they use.
    What `given`, the definitions written by hand, already defines is left out."""
    preamble = uncommented(source.split(r"\begin{document}")[0])
    known: dict[str, str] = {}
    for match in DEFINES.finditer(preamble):
        kind, at = match.group(1), match.end()
        name = re.compile(r"\{\s*\\([A-Za-z]+)\s*\}|\\([A-Za-z]+)").match(preamble, at)
        if not name:
            continue
        at, options = name.end(), ""
        while (option := re.compile(r"\s*(?=\[)").match(preamble, at)) and kind != "def":
            end = braced(preamble, option.end(), "[]")
            if end < 0:
                break
            options, at = options + preamble[option.end():end], end
        at = re.compile(r"\s*").match(preamble, at).end()
        end = braced(preamble, at)
        if end < 0:  # For instance a `\def` with a parameter text.
            continue
        body = preamble[at:end]
        if kind == "DeclareMathOperator":
            body = "{\\operatorname" + match.group(2) + body + "}"
        word = name.group(1) or name.group(2)
        known[word] = (rf"\providecommand{{\{word}}}{{}}\renewcommand{{\{word}}}{options}{body}")
    by_hand = set(re.findall(r"\\(?:(?:re)?newcommand|providecommand|DeclareMathOperator|def)\*?\s*\{?\s*"
                             r"\\([A-Za-z]+)", "\n".join(given)))
    wanted, queue = [], re.findall(r"\\([A-Za-z]+)", used_in + "\n".join(given))
    while queue:
        word = queue.pop()
        if word in known and word not in wanted and word not in by_hand:
            wanted.append(word)
            queue += [w for w in re.findall(r"\\([A-Za-z]+)", known[word]) if w != word]
    return [known[word] for word in known if word in wanted]


def theorem_environments(source: str, used_in: str, given: list[str]) -> list[str]:
    """Definitions of the theorem-like environments, without numbers: a passage's heading has the
    paper's own number."""
    by_hand = set(re.findall(r"\\(?:re)?newenvironment\{(\w+)\}", "\n".join(given)))
    out = []
    for name, word in theorem_words(source).items():
        if name in by_hand or not (re.search(r"\\begin\{" + name + r"\*?\}", used_in + "".join(given))):
            continue
        style = "" if word in UPRIGHT else r"\itshape"
        head = rf"\textbf{{{word}\if\relax\detokenize{{#1}}\relax\else\ (#1)\fi.}}\ " if word else ""
        out.append(rf"\newenvironment{{{name}}}[1][]{{\par\noindent{head}{style}}}{{\par}}")
    if r"\begin{proof}" in used_in and "proof" not in by_hand:
        out.append(r"\newenvironment{proof}[1][]{\par\noindent\textit{Proof.}\ }{\par}")
    return out
