#!/usr/bin/env python3
"""Build and validate a deformalization of a standalone Lean challenge.

A deformalization is a reading copy of a challenge file: every declaration, with its exact Lean
code, a human reading, and the verbatim passages of the paper it formalizes, each printed where it is
first cited, followed by an index of the passages and the whole challenge as one listing.

    deformalize.py start <challenge> <paper.tex> <paper.aux> <dir>   write a paper_map.json to fill in
    deformalize.py scan     <dir>   list the declarations the challenge has
    deformalize.py make     <dir>   build, validate, typeset, append the paper, check the PDF
    deformalize.py build    <dir>   only write sources/, deformalization.tex and manifest.json
    deformalize.py validate <dir>   only check the document against the frozen and the live sources

`<dir>` holds `paper_map.json`, the editorial input: titles, human readings and passage ranges.
`build` freezes the sources and writes the document from it. `validate` reads only the document,
the manifest, the sources and the records of the steps: it never trusts `paper_map.json`, and never
changes a file.

Only appending the paper needs more than the standard library (`pypdf`). The declaration scanner
handles the syntax of a challenge file (top-level declarations at column 0, bodies indented), and is
not a general Lean parser.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paper as papers  # noqa: E402
import process  # noqa: E402
from process import escape  # noqa: E402

SCHEMA = 2
KEYWORDS = ("abbrev", "def", "structure", "class", "inductive", "theorem", "lemma", "instance",
            "opaque", "axiom", "notation", "infix", "infixl", "infixr", "prefix", "postfix")
DECL = re.compile(r"^(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|noncomputable|scoped|local|"
                  r"unsafe|partial)\s+)*(" + "|".join(KEYWORDS) + r")\b\s*([^\s(:{\[]*)")
# Modifier letters that text fonts often lack, set as superscripts in listings.
SUPERSCRIPTS = {"ᵐ": "m", "ᵗ": "t", "ˢ": "s", "ˣ": "x", "ᵖ": "p", "ᵛ": "v", "ᶜ": "c", "ᵒ": "o",
                "ᵈ": "d", "ᵃ": "a", "ᵉ": "e", "ⁿ": "n", "ⁱ": "i", "ᵏ": "k", "ᵘ": "u", "ᵣ": "r"}
# Combining marks, which a monospaced font with a fallback often can't place: drawn over the
# character before them.
COMBINING = {"\u0304": r"\llap{\raisebox{0.42ex}{\textasciimacron}}",
             "\u0303": r"\llap{\raisebox{0.42ex}{\textasciitilde}}",
             "\u0302": r"\llap{\raisebox{0.42ex}{\textasciicircum}}"}
RELATIONS = ("definition", "assumption", "statement", "representation", "infrastructure")
CONVENTIONS = "Conventions that matter for a human check"


def key_of(declared: dict) -> str:
    """The key of a scanned declaration: its name, or `line N` for an unnamed one, such as an
    instance or a notation, which `paper_map.json` and the manifest use."""
    return declared["declaration"] or f"line {declared['start_line']}"


class Failure(Exception):
    pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_lines(path: Path) -> list[str]:
    return path.read_bytes().decode("utf-8").split("\n")


def excerpt(lines: list[str], start: int, end: int) -> str:
    """Lines `start` to `end`, one-based and inclusive, each ending in a newline."""
    return "".join(line + "\n" for line in lines[start - 1:end])


# --------------------------------------------------------------------------------------------
# Scanning a challenge


def scan(lines: list[str]) -> list[dict]:
    """The top-level declarations of a challenge, each with its docstring and its line range."""
    found, namespaces, in_comment = [], [], False
    comment_start = 0
    doc_start = None  # First line of a docstring that ends just above the current line.
    index = 0
    while index < len(lines):
        line = lines[index]
        number = index + 1
        if in_comment:
            if "-/" in line:
                in_comment = False
                doc_start = comment_start if is_doc else None
            index += 1
            continue
        if line.startswith("/-"):
            is_doc = line.startswith("/--")
            comment_start = number
            if "-/" in line[2:]:
                doc_start = number if is_doc else None
            else:
                in_comment = True
            index += 1
            continue
        if line.startswith("namespace "):
            namespaces.append(line.split()[1])
        elif line.startswith("end ") and namespaces and line.split()[1:] == namespaces[-1:]:
            namespaces.pop()
        match = DECL.match(line)
        if match and not line.startswith((" ", "\t")):
            last = index
            probe = index + 1
            while probe < len(lines) and (not lines[probe].strip()
                                          or lines[probe].startswith((" ", "\t"))):
                if lines[probe].strip():
                    last = probe
                probe += 1
            name = match.group(2)
            found.append({
                "kind": match.group(1),
                "name": name,
                "declaration": ".".join(namespaces + [name]) if name else "",
                "start_line": doc_start or number,
                "end_line": last + 1,
                "holes": sum(bool(re.search(r"\bsorry\b", text))
                             for text in lines[index:last + 1]),
            })
            index = last + 1
            doc_start = None
            continue
        if line.strip() and not line.startswith("@["):
            doc_start = None
        index += 1
    return found


# --------------------------------------------------------------------------------------------
# Building


# The look of every document. A paper adds only its own macros.
STYLE = r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=22mm,headheight=16pt]{geometry}
\usepackage{fontspec}
\usepackage{unicode-math}
\directlua{luaotfload.add_fallback("leanfallback", {"file:STIXTwoMath-Regular.otf:mode=harf;"})}
\setmainfont{TeX Gyre Pagella}[RawFeature={fallback=leanfallback}]
\setsansfont{TeX Gyre Heros}
\setmathfont{STIXTwoMath-Regular.otf}
\setmonofont{TeX Gyre Cursor}[RawFeature={fallback=leanfallback},Scale=0.91]
\usepackage{amsmath}
\usepackage{fvextra,newunicodechar}
\usepackage{xcolor,needspace,enumitem,booktabs,longtable,array,titlesec}
\definecolor{Ink}{HTML}{15334A}
\definecolor{Ocean}{HTML}{006D72}
\definecolor{Shade}{HTML}{50677A}
\usepackage[unicode,colorlinks=true,linkcolor=Ocean,filecolor=Ocean,urlcolor=Ocean,bookmarksnumbered=true]{hyperref}
\usepackage{bookmark,refcount}
\usepackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.45pt}
\renewcommand{\footrulewidth}{0.25pt}
\fancyhead[R]{\sffamily\small\color{Ocean}Deformalization}
\fancyfoot[R]{\sffamily\small\bfseries\color{Ink}\thepage}
\titleformat{\section}{\normalfont\sffamily\bfseries\Large\color{Ink}}{\thesection}{.7em}{}
\titleformat{\subsection}{\normalfont\sffamily\bfseries\large\color{Ink}}{\thesubsection}{.7em}{}
\titleformat{\paragraph}[runin]{\normalfont\sffamily\bfseries\small\color{Ocean}}{}{0pt}{}
\titlespacing*{\section}{0pt}{12pt}{6pt}
\titlespacing*{\subsection}{0pt}{12pt}{4pt}
\titlespacing*{\paragraph}{0pt}{4pt}{.55em}
\setlength{\parindent}{0pt}
\setlength{\parskip}{4pt plus 1pt}
\setlength{\emergencystretch}{2em}
\raggedbottom
\widowpenalty=9000
\clubpenalty=9000
\displaywidowpenalty=9000
\makeatletter
\renewcommand*\l@subsection{\@dottedtocline{2}{1.35em}{3.55em}}
\makeatother
\newfontfamily\ConclusionFont{TeX Gyre Pagella}[RawFeature={fallback=leanfallback}]
\newcommand{\codesize}{\fontsize{8.25}{10.1}\selectfont}
\renewcommand{\theFancyVerbLine}{\sffamily\scriptsize\color{Shade}\arabic{FancyVerbLine}}
\newcommand{\LeanSource}[2]{\href{sources/Challenge.lean}{\texttt{Challenge.lean}}, lines #1--#2 (inclusive).}
\newcommand{\ReadingPart}[1]{\par\medskip{\sffamily\bfseries\color{Ink}#1}\par\smallskip}
\newcommand{\PassageHeading}[4]{\par\Needspace{7\baselineskip}\medskip\phantomsection\label{paper:#1}\noindent{\sffamily\bfseries\color{Ink}#2}\hfill{\sffamily\footnotesize\color{Shade}#3}\par\nopagebreak\noindent{\sffamily\small\color{Ink}#4}\par\nopagebreak\smallskip}
\newcommand{\PaperLabelValue}[2]{\expandafter\def\csname PaperRef@#1\endcsname{#2}}
\newcommand{\OriginalRef}[1]{\ifcsname PaperRef@#1\endcsname\csname PaperRef@#1\endcsname\else\textbf{[unresolved: \detokenize{#1}]}\fi}
\newcommand{\OriginalLabel}[1]{\ifmmode\tag{\OriginalRef{#1}}\fi}
\newcommand{\QuotedCite}[2][]{[\texttt{\detokenize{#2}}]}
% `align` and `gather` become their starred forms inside a quotation. Saved at the start of the
% document, after `lineno` has wrapped them: the wrapped `\endalign*` calls `\endalign`, so
% redefining `align` as `align*` by name would call itself forever.
\AtBeginDocument{\expandafter\let\expandafter\PaperAlignStar\csname align*\endcsname\let\PaperEndAlign\endalign\expandafter\let\expandafter\PaperGatherStar\csname gather*\endcsname\let\PaperEndGather\endgather}
% Inside a quotation, references print the paper's own numbers, labelled equations carry the paper's
% tags, and unlabelled ones carry none.
\newenvironment{PaperQuotation}{\begingroup\let\ref\OriginalRef\renewcommand{\eqref}[1]{\textup{(\OriginalRef{##1})}}\let\label\OriginalLabel\expandafter\let\csname label@in@display\endcsname\OriginalLabel\let\cite\QuotedCite\renewenvironment{equation}{\csname equation*\endcsname}{\csname endequation*\endcsname}\renewenvironment{align}{\let\endalign\PaperEndAlign\PaperAlignStar}{}\renewenvironment{gather}{\let\endgather\PaperEndGather\PaperGatherStar}{}\color{black!90}{\color{Ocean!55}\hrule}\nopagebreak\medskip}{\par\nopagebreak\medskip{\color{Ocean!55}\hrule}\medskip\endgroup}
"""


def preamble(spec: dict, authors: str, labels: dict[str, dict], supers: str,
             own: list[str]) -> list[str]:
    codes = "".join(rf"\catcode`{char}=\active" for char in supers)
    out = [STYLE.rstrip("\n"),
           r"\hypersetup{pdftitle={" + spec["title"] + r"},pdfauthor={" + authors
           + r"},pdfsubject={Deformalization of the Lean challenge}}",
           rf"\fancyhead[L]{{\sffamily\small\color{{Ink}}{spec['header']}}}",
           rf"\fancyfoot[L]{{\sffamily\footnotesize\color{{Shade}}{spec['date']}}}"]
    for char in supers:
        shown = (rf"\textsuperscript{{{SUPERSCRIPTS[char]}}}" if char in SUPERSCRIPTS
                 else COMBINING[char])
        out.append(rf"\newunicodechar{{{char}}}{{{shown}}}")
    out.append(r"\DefineVerbatimEnvironment{LeanCode}{Verbatim}{fontsize=\codesize,breaklines=true,"
               r"breakanywhere=true,numbers=left,numbersep=7pt,xleftmargin=22pt,frame=single,"
               r"rulecolor=\color{Ink!22},framesep=5pt" + (rf",codes*={{{codes}}}" if codes else "")
               + "}")
    out += own + [""]
    out += [rf"\PaperLabelValue{{{name}}}{{{label['number']}}}" for name, label in labels.items()]
    return out


def modern(spec: dict) -> dict:
    """A `paper_map.json` of the first version, as the present one. Its hand-written front matter is
    dropped, except for the conventions: the rest is now written by `process.py`."""
    if "front" not in spec:
        return spec
    print("paper_map.json is of the first version. Its conventions are kept, and the rest of its "
          "front matter is replaced by the standard one.")
    front = spec.pop("front")
    return {**spec, "conventions": front[CONVENTIONS], "authors": spec.get("authors", spec["paper"])}


def conclusion_key(challenge: str, paper: str) -> str:
    """The two texts that a conclusion is about, without regard to spaces at the end."""
    return sha((challenge.rstrip() + "\0" + paper.rstrip()).encode("utf-8"))


def comparison_keys(challenge_hash: str, reading: str, note: str, passages: list[str]) -> dict:
    """What a comparison was made of. If any of it changes, the comparison no longer counts."""
    def key(*texts: str) -> str:
        return sha("\0".join(texts).encode("utf-8"))
    return {"lean": key(challenge_hash, reading), "paper": key(challenge_hash, note, *passages)}


def expander(entries: list[dict], quotes: list[dict]):
    """Replaces `\\Entry{name}` and `\\Passage{id}` in hand-written text by links with the numbers."""
    ids = {q["id"]: q["number_here"] for q in quotes}

    def entry(match: re.Match) -> str:
        name = match.group(1).replace(r"\_", "_")
        found = [e["id"] for e in entries
                 if e["declaration"] == name or e["declaration"].endswith("." + name)]
        if len(found) != 1:
            raise Failure(rf"\Entry{{{name}}} names {len(found)} declarations, not one")
        return process.link(found[0])

    def passage(match: re.Match) -> str:
        if match.group(1) not in ids:
            raise Failure(rf"\Passage{{{match.group(1)}}} names a passage that isn't defined")
        return passage_link(match.group(1), ids[match.group(1)])

    return lambda text: re.sub(r"\\Passage\{([^}]*)\}", passage,
                               re.sub(r"\\Entry\{([^}]*)\}", entry, text))


def passage_link(name: str, number: str) -> str:
    return rf"\hyperref[paper:{name}]{{\textbf{{{number}}}}}"


def collect(spec: dict, declarations: list[dict]) -> tuple[list[dict], list[dict]]:
    """The entries in the challenge's order, and the passages in the order of their first citation."""
    by_key = {key_of(d): d for d in declarations}
    quotes = {q["id"]: dict(q) for q in spec["quotes"]}
    entries, problems = [], []
    for section in spec["sections"]:
        for entry in section["entries"]:
            key = entry["declaration"]
            if key not in by_key:
                problems.append(f"paper_map.json names {key}, which the challenge doesn't declare")
                continue
            entries.append({**by_key.pop(key), **entry, "section": section["title"]})
            problems += [f"{key} has no {field}" for field in ("title", "reading", "paper_note")
                         if not entry.get(field, "").strip()]
            if entry.get("relation") not in RELATIONS:
                problems.append(f"{key}: `relation` must be one of {', '.join(RELATIONS)}")
            problems += [f"{key} links to a passage {quote} that isn't defined"
                         for quote in entry.get("quotes", []) if quote not in quotes]
    problems += [f"the challenge declares {key}, which paper_map.json doesn't describe"
                 for key in by_key]
    entries.sort(key=lambda e: e["start_line"])
    width = max(2, len(str(len(entries))))
    ordered: dict[str, dict] = {}
    for number, entry in enumerate(entries, 1):
        entry["id"] = f"D{number:0{width}d}"
        entry["quotes"] = list(dict.fromkeys(entry.get("quotes", [])))
        entry["new"] = [q for q in entry["quotes"] if q not in ordered and q in quotes]
        for name in entry["new"]:
            ordered[name] = {**quotes[name], "number_here": f"P{len(ordered) + 1}",
                             "first": entry["id"], "cited": []}
        for name in entry["quotes"]:
            if name in ordered:
                ordered[name]["cited"].append(entry["id"])
    problems += [f"no entry links to the passage {name}" for name in quotes if name not in ordered]
    if problems:
        raise Failure("\n".join(problems))
    return entries, list(ordered.values())


def describe(quotes: list[dict], text: str, lines: list[str], labels: dict[str, dict]) -> None:
    """Adds to each passage its LaTeX, and the name, page and link target the paper gives it."""
    for quote in quotes:
        quote["text"] = excerpt(lines, quote["start_line"], quote["end_line"])
        label = quote.get("label") or ""
        if label and not labels.get(label, {}).get("number"):
            raise Failure(f"passage {quote['id']} names the label {label}, which the paper's "
                          "auxiliary file doesn't have")
        quote.update(labels.get(label) or {"number": "", "page": "", "target": ""})
        quote["name"] = papers.result_name(text, label, quote["number"])


def passage_block(quote: dict, paper_name: str, front: dict) -> list[str]:
    page = process.paper_page(front, quote["page"], quote["target"])
    where = (rf"\href{{sources/{paper_name}}}{{\texttt{{{escape(paper_name)}}}}}, lines "
             f"{quote['start_line']}--{quote['end_line']}" + (f", paper page {page}" if page else ""))
    name = quote["number_here"] + (rf"\quad {quote['name']}" if quote["name"] else "")
    out = [f"% PASSAGE {quote['number_here']} {quote['id']}",
           rf"\PassageHeading{{{quote['id']}}}{{{name}}}{{{where}}}{{{quote['title']}}}"]
    if quote.get("note"):
        out.append(rf"\textbf{{Note:}} {quote['note']}\par")
    return out + [r"\begin{PaperQuotation}", f"% BEGIN-PAPER {quote['id']}",
                  quote["text"].rstrip("\n"), f"% END-PAPER {quote['id']}", r"\end{PaperQuotation}"]


def passage_index(quotes: list[dict], front: dict) -> list[str]:
    out = [r"\clearpage\section{Index of the passages}", r"\label{passages:index}",
           "Each passage is printed in full in the first entry of the last column.", "",
           r"{\small\begin{longtable}{@{}ll>{\raggedright\arraybackslash}p{.33\linewidth}rr"
           r">{\raggedright\arraybackslash}p{.17\linewidth}@{}}",
           r"\toprule &\textbf{In the paper}&\textbf{Passage}&\textbf{Paper page}&\textbf{Page here}"
           r"&\textbf{Entries}\\\midrule\endhead"]
    for quote in quotes:
        page = process.paper_page(front, quote["page"], quote["target"])
        out.append(f"{passage_link(quote['id'], quote['number_here'])}&"
                   f"{quote['name'] or '--'}&{quote['title']}&{page or '--'}&"
                   rf"\pageref{{paper:{quote['id']}}}&{process.links(quote['cited'])}\\")
    return out + [r"\bottomrule\end{longtable}}", ""]


def build(folder: Path) -> dict:
    spec = modern(json.loads((folder / "paper_map.json").read_text(encoding="utf-8")))
    sources = folder / "sources"
    sources.mkdir(exist_ok=True)
    live = {key: (folder / spec["sources"][key]).resolve() for key in spec["sources"]}
    names = {"challenge": "Challenge.lean", "paper": live["paper"].name,
             "paper_labels": "paper-labels.aux"}
    if "paper_pdf" in live:
        names["paper_pdf"] = live["paper_pdf"].name
    frozen = {}
    for key, path in live.items():
        frozen[key] = path.read_bytes()
        if path != (sources / names[key]).resolve():
            (sources / names[key]).write_bytes(frozen[key])
    lean = frozen["challenge"].decode("utf-8")
    challenge, source = lean.split("\n"), frozen["paper"].decode("utf-8")
    labels = papers.labels(frozen["paper_labels"].decode("utf-8", errors="replace"))

    entries, quotes = collect(spec, scan(challenge))
    describe(quotes, source, source.split("\n"), labels)
    by_id = {q["id"]: q for q in quotes}
    expand = expander(entries, quotes)
    for entry in entries:
        # The passage that states a theorem: the first that the paper calls a result, and not a
        # definition or an assumption.
        stated = next((by_id[q] for q in entry["quotes"] if re.match(r"[A-Z]", by_id[q]["name"])
                       and by_id[q]["name"].split()[0] not in papers.UPRIGHT | {"Section"}),
                      {"name": "", "page": "", "target": ""})
        code = excerpt(challenge, entry["start_line"], entry["end_line"])
        entry.update(code=code, sha256=sha(code.encode("utf-8")), result=stated["name"],
                     result_page=stated["page"], result_target=stated["target"],
                     keys=comparison_keys(sha(frozen["challenge"]), entry["reading"],
                                          entry["paper_note"],
                                          [by_id[q]["text"] for q in entry["quotes"]]),
                     printed=expand(entry["reading"]))
    spec["about"] = [expand(p) for p in spec.get("about", [])]
    total = len(challenge) - 1 if challenge[-1] == "" else len(challenge)
    front = process.gather(folder, spec, entries, quotes, total, sha(frozen["challenge"]),
                           live["challenge"], names["paper"],
                           conclusion_key(*(frozen[k].decode("utf-8") for k in ("challenge", "paper"))))

    supers = "".join(sorted({c for c in lean if c in SUPERSCRIPTS or c in COMBINING}))
    given = spec.get("paper_macros", [])
    quoted = "\n".join(q["text"] for q in quotes)
    written = "\n".join([e["reading"] + e["paper_note"] for e in entries] + spec["about"]
                        + spec.get("conventions", []) + [q["title"] for q in quotes])
    own = (papers.macros(source, quoted + written, given)
           + papers.theorem_environments(source, quoted, given) + given)
    out = preamble(spec, spec["authors"], labels, supers, own)
    out += [r"\begin{document}", r"\begin{center}",
            rf"{{\LARGE\bfseries\sffamily\color{{Ink}} {spec['title']}\par}}", r"\medskip",
            r"{\large\sffamily\color{Ocean} Deformalization of the Lean challenge\par}", r"\medskip",
            rf"{spec['authors']}\par", r"\smallskip", rf"{spec['date']}", r"\end{center}", "",
            "% BEGIN-FRONT", *process.front(front), "% END-FRONT", ""]
    if spec.get("conventions"):
        out.append(rf"\subsection*{{{CONVENTIONS}}}")
        out += [expand(paragraph) + "\n" for paragraph in spec["conventions"]]
    out.append(r"\subsection*{Frozen source fingerprints (SHA-256)}")
    for key in names:
        out.append(rf"\noindent\path{{sources/{names[key]}}}\\{{\scriptsize\texttt{{"
                   rf"{sha(frozen[key])}}}}}\par")
    if front["commit"]:
        out.append(r"\noindent Commit of the challenge in its repository\\{\scriptsize\texttt{"
                   + front["commit"] + r"}}\par")
    out.append(r"\clearpage{\fontsize{8.45}{9.05}\selectfont\setlength{\parskip}{0pt}"
               r"\tableofcontents}\clearpage")

    manifest_entries, manifest_quotes, current = [], [], None
    for entry in entries:
        if entry["section"] != current:
            current = entry["section"]
            out += [r"\Needspace{26\baselineskip}", rf"\section{{{current}}}"]
        span = entry["end_line"] - entry["start_line"] + 1
        earlier = sorted((q for q in entry["quotes"] if q not in entry["new"]),
                         key=lambda q: int(by_id[q]["number_here"][1:]))
        back = process.listed([rf"{passage_link(q, by_id[q]['number_here'])} "
                               rf"(page \pageref{{paper:{q}}})" for q in earlier]) if earlier else ""
        out += [
            rf"\Needspace{{{min(span + 8, 30)}\baselineskip}}",
            f"% ENTRY {entry['id']}",
            rf"\subsection{{{entry['id']}: {entry['title']}}}",
            rf"\label{{entry:{entry['id']}}}",
            rf"\noindent\textbf{{Declaration:}} {{\small\path{{{entry['declaration']}}}}}\par",
            rf"\paragraph{{(a) Exact Lean code.}} \LeanSource{{{entry['start_line']}}}"
            rf"{{{entry['end_line']}}}",
            f"% BEGIN-LEAN {entry['id']}",
            rf"\begin{{LeanCode}}[firstnumber={entry['start_line']}]",
            entry["code"].rstrip("\n"),
            r"\end{LeanCode}",
            f"% END-LEAN {entry['id']}",
            r"\paragraph{(b) Human reading.}",
            f"% BEGIN-READING {entry['id']}", entry["printed"], f"% END-READING {entry['id']}",
            rf"\paragraph{{(c) Verbatim paper text.}} {expand(entry['paper_note'])}"
            + (f" Quoted earlier: {back}." if back else ""),
        ]
        for name in entry["new"]:
            quote = by_id[name]
            out += passage_block(quote, names["paper"], front)
            manifest_quotes.append({
                "id": name, "number_here": quote["number_here"], "first": quote["first"],
                "start_line": quote["start_line"], "end_line": quote["end_line"],
                "sha256": sha(quote["text"].encode("utf-8")), "label": quote.get("label") or "",
                "number": quote["number"], "page": quote["page"], "target": quote["target"],
                "cited": quote["cited"]})
        out += [f"% END-ENTRY {entry['id']}", ""]
        manifest_entries.append({
            "id": entry["id"], "declaration": entry["declaration"], "kind": entry["kind"],
            "start_line": entry["start_line"], "end_line": entry["end_line"],
            "sha256": entry["sha256"], "paper_quotes": entry["quotes"],
            "comparison_keys": entry["keys"],
            "printed_reading_sha256": sha((entry["printed"] + "\n").encode("utf-8")),
            "relation": entry["relation"], "holes": entry["holes"]})

    if quotes:
        out += passage_index(quotes, front)
    holes = sum(e["holes"] for e in manifest_entries)
    out += [
        r"\clearpage\section{Complete standalone Lean challenge}",
        r"\label{appendix:full-challenge}",
        "This is the complete frozen challenge, including its imports, options, namespaces, "
        "comments, definitions and theorem statements. Each \\texttt{sorry} marks the place of a "
        f"proof, which the solution has ({holes} in all). Line numbers "
        "are those of the original file.", "",
        rf"\noindent\textbf{{Source:}} \LeanSource{{1}}{{{total}}}", "",
        "% BEGIN-CHALLENGE full-challenge", r"\begin{LeanCode}[firstnumber=1]",
        excerpt(challenge, 1, total).rstrip("\n"), r"\end{LeanCode}",
        "% END-CHALLENGE full-challenge", r"\label{guide:last}", "", r"\end{document}", "",
    ]
    (folder / "deformalization.tex").write_text("\n".join(out), encoding="utf-8")
    manifest = {
        "schema_version": SCHEMA, "document": "deformalization.tex", "front": front,
        "sources": {key: {"snapshot": f"sources/{names[key]}", "live": spec["sources"][key],
                          "sha256": sha(frozen[key])} for key in frozen},
        "entries": manifest_entries, "quotes": manifest_quotes,
        "theorem_names": [e["declaration"] for e in manifest_entries
                          if e["kind"] in ("theorem", "lemma")],
        "full_challenge": {"start_line": 1, "end_line": total,
                           "sha256": sha(excerpt(challenge, 1, total).encode("utf-8"))},
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n",
                                          encoding="utf-8")
    print(f"Wrote deformalization.tex: {len(entries)} declarations, {len(quotes)} passages, "
          f"a {total}-line challenge with {holes} proof holes.")
    for step in ("pitfalls", "blind", "comparison", "conclusions"):
        if not front[step]:
            print(f"The document says that this step was not done: {step}")
        elif not front[step].get("current", True):
            print(f"The document says that this step was done on an earlier version: {step}")
    for task, state in (front["comparison"] or {}).get("tasks", {}).items():
        if state["pending"]:
            print(f"Comparison `{task}`: {len(state['pending'])} entries aren't compared by every "
                  "model as they now stand.")
    if front["comparison"] and front["comparison"]["open"]:
        print(f"Claims not settled: {front['comparison']['open']}")
    return manifest


# --------------------------------------------------------------------------------------------
# Validating


def block(document: str, begin: str, end: str, wrapped: bool) -> str | None:
    """The text between two marker lines; inside a `LeanCode` environment if `wrapped`."""
    start = document.find(begin + "\n")
    stop = document.find("\n" + end + "\n")
    if start < 0 or stop < 0 or stop < start:
        return None
    body = document[start + len(begin) + 1:stop] + "\n"
    if wrapped:
        lines = body.split("\n")
        if (not re.fullmatch(r"\\begin\{LeanCode\}\[firstnumber=\d+\]", lines[0])
                or lines[-2] != r"\end{LeanCode}"):
            return None
        body = "\n".join(lines[1:-2]) + "\n"
    return body


def check_front(folder: Path, manifest: dict, document: str, scanned: list[dict],
                snapshot_only: bool) -> list[str]:
    """Whether the opening section is the one that the records of the steps give."""
    front, problems = manifest["front"], []
    printed = block(document, "% BEGIN-FRONT", "% END-FRONT", False)
    if printed != "\n".join(process.front(front)) + "\n":
        problems.append("the opening section isn't the standard one for the records in the manifest")
    kinds: dict[str, int] = {}
    for declared in scanned:
        kinds[declared["kind"]] = kinds.get(declared["kind"], 0) + 1
    if front["kinds"] != kinds:
        problems.append("the opening section counts the declarations wrongly")
    if front["passages"] != len(manifest["quotes"]):
        problems.append("the opening section counts the passages wrongly")
    if snapshot_only:
        return problems
    challenge_hash = manifest["sources"]["challenge"]["sha256"]
    ids = {e["declaration"]: e["id"] for e in manifest["entries"]}
    for step, now in (("pitfall search", process.pitfalls(folder, challenge_hash, ids)),
                      ("blind reading", process.blind(folder, challenge_hash)),
                      ("comparison", process.comparison(folder, manifest["entries"])),
                      ("conclusions", process.conclusions(folder, conclusion_key(*(
                          "\n".join(read_lines(folder / manifest["sources"][key]["snapshot"]))
                          for key in ("challenge", "paper"))), ids))):
        if now != front.get({"pitfall search": "pitfalls", "blind reading": "blind"}.get(step, step)):
            problems.append(f"the record of the {step} has changed since the document was built")
    return problems


def check_places(manifest: dict, document: str) -> list[str]:
    """Whether each passage is printed in the first entry that cites it, and the later ones link."""
    problems, order, seen = [], [], set()
    for entry in manifest["entries"]:
        name = entry["id"]
        body = document[document.find(f"% ENTRY {name}\n"):document.find(f"% END-ENTRY {name}\n")]
        here = re.findall(r"^% PASSAGE (P\d+) (\S+)$", body, re.M)
        wanted = [q for q in entry["paper_quotes"] if q not in seen]
        if [quote for _, quote in here] != wanted:
            problems.append(f"{name}: should print the passages {wanted}, which it is the first to "
                            f"cite, and prints {[quote for _, quote in here]}")
        for quote in entry["paper_quotes"]:
            if quote in seen and f"\\hyperref[paper:{quote}]" not in body:
                problems.append(f"{name}: doesn't link to the passage {quote}")
        seen.update(entry["paper_quotes"])
        order += here
    if [number for number, _ in order] != [f"P{n}" for n in range(1, len(order) + 1)]:
        problems.append("the passages aren't numbered in the order in which they appear")
    if order != [(q["number_here"], q["id"]) for q in manifest["quotes"]]:
        problems.append("the passages in the document and in the manifest are different")
    return problems


def validate(folder: Path, snapshot_only: bool) -> list[str]:
    """Every discrepancy found. An empty list is a pass."""
    problems: list[str] = []
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema_version") != SCHEMA:
        return [f"manifest.json has schema version {manifest.get('schema_version')}, not {SCHEMA}"]
    document = (folder / manifest["document"]).read_text(encoding="utf-8")
    frozen = {}
    for key, source in manifest["sources"].items():
        path = folder / source["snapshot"]
        if not path.exists():
            problems.append(f"the frozen {key} source {source['snapshot']} is missing")
            continue
        frozen[key] = path.read_bytes()
        if sha(frozen[key]) != source["sha256"]:
            problems.append(f"the frozen {key} source doesn't have the hash in the manifest")
        if source["sha256"] not in document:
            problems.append(f"the document doesn't print the fingerprint of the {key} source")
        if not snapshot_only:
            live = (folder / source["live"])
            if not live.exists():
                problems.append(f"the live {key} source {source['live']} is missing "
                                "(use --snapshot-only for a portable copy)")
            elif live.read_bytes() != frozen[key]:
                problems.append(f"the live {key} source has changed since it was frozen")
    if not {"challenge", "paper", "paper_labels"} <= set(frozen):
        return problems
    challenge = frozen["challenge"].decode("utf-8").split("\n")
    paper = frozen["paper"].decode("utf-8").split("\n")
    found = papers.labels(frozen["paper_labels"].decode("utf-8", errors="replace"))
    labels = {name: label["number"] for name, label in found.items()}
    problems += check_front(folder, manifest, document, scan(challenge), snapshot_only)

    scanned = scan(challenge)
    by_range = {(d["start_line"], d["end_line"]): d for d in scanned}
    seen_ranges, linked = set(), set()
    quote_ids = {q["id"] for q in manifest["quotes"]}
    for entry in manifest["entries"]:
        name, span = entry["id"], (entry["start_line"], entry["end_line"])
        truth = excerpt(challenge, *span)
        if sha(truth.encode("utf-8")) != entry["sha256"]:
            problems.append(f"{name}: the manifest's hash isn't that of lines {span[0]}-{span[1]}")
        printed = block(document, f"% BEGIN-LEAN {name}", f"% END-LEAN {name}", True)
        if printed != truth:
            problems.append(f"{name}: the Lean code printed isn't lines {span[0]}-{span[1]} of the "
                            "challenge, byte for byte")
        if f"\\LeanSource{{{span[0]}}}{{{span[1]}}}" not in document:
            problems.append(f"{name}: the document doesn't show the line range {span[0]}-{span[1]}")
        if f"\\begin{{LeanCode}}[firstnumber={span[0]}]" not in document:
            problems.append(f"{name}: the listing isn't numbered from line {span[0]}")
        declared = by_range.get(span)
        if declared is None:
            problems.append(f"{name}: lines {span[0]}-{span[1]} aren't one whole declaration")
        elif (key_of(declared) != entry["declaration"] or declared["kind"] != entry["kind"]):
            problems.append(f"{name}: the manifest says {entry['kind']} {entry['declaration']}, "
                            f"and the challenge has {declared['kind']} {key_of(declared)}")
        seen_ranges.add(span)
        for quote in entry["paper_quotes"]:
            linked.add(quote)
            if quote not in quote_ids:
                problems.append(f"{name}: links to a passage {quote} that the manifest lacks")
        if f"\\label{{entry:{name}}}" not in document:
            problems.append(f"{name}: the document has no entry of that number")
        reading = block(document, f"% BEGIN-READING {name}", f"% END-READING {name}", False)
        if reading is None or sha(reading.encode("utf-8")) != entry["printed_reading_sha256"]:
            problems.append(f"{name}: the human reading printed isn't the one that was built")
    for span, declared in by_range.items():
        if span not in seen_ranges:
            problems.append(f"the declaration {declared['declaration'] or declared['kind']} at "
                            f"lines {span[0]}-{span[1]} has no entry")
    if len(re.findall(r"^% ENTRY ", document, re.M)) != len(manifest["entries"]):
        problems.append("the document and the manifest have different numbers of entries")

    for quote in manifest["quotes"]:
        name, span = quote["id"], (quote["start_line"], quote["end_line"])
        truth = excerpt(paper, *span)
        if sha(truth.encode("utf-8")) != quote["sha256"]:
            problems.append(f"passage {name}: the manifest's hash isn't that of lines "
                            f"{span[0]}-{span[1]} of the paper")
        if block(document, f"% BEGIN-PAPER {name}", f"% END-PAPER {name}", False) != truth:
            problems.append(f"passage {name}: the text printed isn't lines {span[0]}-{span[1]} of "
                            "the paper, byte for byte")
        if len(re.findall(rf"\\PassageHeading\{{{re.escape(name)}\}}.*lines "
                          rf"{span[0]}--{span[1]}\b", document)) != 1:
            problems.append(f"passage {name}: the document doesn't show its line range")
        if name not in linked:
            problems.append(f"passage {name}: no entry links to it")
        if quote["label"] and labels.get(quote["label"]) != quote["number"]:
            problems.append(f"passage {name}: its number {quote['number']} isn't the paper's for "
                            f"the label {quote['label']}")
    if len(re.findall(r"^% BEGIN-PAPER ", document, re.M)) != len(manifest["quotes"]):
        problems.append("the document and the manifest have different numbers of passages")
    problems += check_places(manifest, document)
    for label, value in re.findall(r"^\\PaperLabelValue\{((?:[^{}]|\{[^{}]*\})*)\}\{(.*)\}$", document, re.M):
        if labels.get(label) != value:
            problems.append(f"the document gives the label {label} the number {value}, and the "
                            f"paper's auxiliary file gives {labels.get(label)}")

    full = manifest["full_challenge"]
    total = len(challenge) - 1 if challenge[-1] == "" else len(challenge)
    truth = excerpt(challenge, 1, total)
    if (full["start_line"], full["end_line"]) != (1, total):
        problems.append("the manifest's range for the whole challenge isn't the whole file")
    if sha(truth.encode("utf-8")) != full["sha256"]:
        problems.append("the manifest's hash for the whole challenge is wrong")
    if block(document, "% BEGIN-CHALLENGE full-challenge", "% END-CHALLENGE full-challenge",
             True) != truth:
        problems.append("the complete listing isn't the challenge, byte for byte")

    theorems = [d for d in scanned if d["kind"] in ("theorem", "lemma")]
    if [d["declaration"] for d in theorems] != manifest["theorem_names"]:
        problems.append("the manifest's theorem names aren't the challenge's theorems, in order")
    holes = len(re.findall(r"\bsorry\b", "\n".join(
        line for line in challenge if not line.lstrip().startswith("--"))))
    if holes != len(theorems) or any(d["holes"] != 1 for d in theorems):
        problems.append(f"the challenge has {holes} `sorry` terms for {len(theorems)} theorems: "
                        "each theorem should have exactly one, and nothing else any")
    return problems


# --------------------------------------------------------------------------------------------
# Making the PDF


README_MARK = "<!-- Written by deformalize.py. Changes made here are lost. -->"


def typeset(folder: Path) -> list[str]:
    """Runs LuaLaTeX until the references settle. Returns what is wrong in its log."""
    work = folder / "build"
    work.mkdir(exist_ok=True)
    if not shutil.which("lualatex"):
        raise Failure("lualatex isn't installed")
    for name in ("aux", "toc", "out"):
        (work / f"deformalization.{name}").unlink(missing_ok=True)
    before = None
    for turn in range(1, 7):
        done = subprocess.run(["lualatex", "-no-shell-escape", "-halt-on-error",
                               "-interaction=nonstopmode", "-output-directory=build",
                               "deformalization.tex"], cwd=folder, capture_output=True)
        log = (work / "deformalization.log").read_text(encoding="utf-8", errors="replace")
        if done.returncode:
            at = log.find("\n!")
            raise Failure("LuaLaTeX stopped:\n" + log[at:at + 1500].strip())
        now = [(work / f"deformalization.{name}").read_bytes()
               for name in ("aux", "toc", "out") if (work / f"deformalization.{name}").exists()]
        if now == before:
            break
        before = now
    else:
        return ["the references didn't settle after six passes of LuaLaTeX"]
    print(f"Typeset in {turn} passes.")
    flat = log.replace("\n", "")
    problems = [f"the PDF lacks a character: {found}" for found in
                sorted(set(re.findall(r"Missing character: (There is no .{1,60}? in font)", flat)))]
    problems += [f"undefined in the PDF: {found}" for found in
                 sorted(set(re.findall(r"(?:Reference|Citation) `([^']*)'[^.]{0,40}undefined", flat)))]
    if "multiply defined" in flat:
        problems.append("a label is defined twice")
    wide = [float(x) for x in re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", flat)]
    if wide and max(wide) > 10:
        print(f"Look at the PDF: {sum(w > 10 for w in wide)} lines stick out by more than 10pt, "
              f"the widest by {max(wide):.0f}pt.")
    return problems


def unresolved(document: str) -> list[str]:
    """References inside the passages to labels that the paper's auxiliary file doesn't have."""
    known = set(re.findall(r"^\\PaperLabelValue\{((?:[^{}]|\{[^{}]*\})*)\}", document, re.M))
    used = set()
    for passage in re.findall(r"^% BEGIN-PAPER \S+\n(.*?)^% END-PAPER ", document, re.M | re.S):
        used |= set(re.findall(r"\\(?:eq)?ref\{([^}]*)\}", papers.uncommented(passage)))
    return [f"a passage refers to {label}, which the paper's auxiliary file doesn't have"
            for label in sorted(used - known)]


def make(folder: Path) -> list[str]:
    """Everything after the editorial work. The PDF is replaced only if all checks pass."""
    manifest = build(folder)
    problems = validate(folder, False)
    if problems:
        return problems
    document = (folder / "deformalization.tex").read_text(encoding="utf-8")
    problems = unresolved(document) + typeset(folder)
    result, pages = folder / "build" / "deformalization.pdf", {}
    if manifest["front"]["paper_pdf"]:
        try:
            import append_paper
            link = manifest["sources"]["paper_pdf"]["snapshot"]
            there = append_paper.targets(folder / link)
        except ImportError:
            raise Failure("appending the paper needs pypdf: python3 -m pip install pypdf") from None
        problems += [f"the paper's PDF has no place {q['target']}, which its auxiliary file names: "
                     "they come from different versions"
                     for q in manifest["quotes"] if q["target"] and q["target"] not in there]
        combined = folder / "build" / "combined.pdf"
        pages = append_paper.append(result, folder / link, link, combined, "The paper")
        problems += pages.pop("problems")
        result = combined
    if not problems:
        shutil.copyfile(result, folder / "deformalization.pdf")
        print("Wrote deformalization.pdf" + (f": {pages['pages']} pages and the paper's "
                                             f"{pages['paper_pages']}." if pages else "."))
        write_readme(folder, manifest)
    report(folder / "validation.json", problems, False)
    return problems


def write_readme(folder: Path, manifest: dict) -> None:
    path = folder / "README.md"
    if path.exists() and README_MARK not in path.read_text(encoding="utf-8"):
        print("README.md was written by hand, so it was left alone.")
        return
    front = manifest["front"]
    files = [("deformalization.pdf", "the document. Its first pages say how to read it, how it was "
              "made and what was checked"),
             ("paper_map.json", "the editorial input: the human readings and the choice of passages"),
             ("statement-audit.md", "the differences between the Lean and the paper"),
             ("pitfalls/pitfalls.md", "the pitfall search, with the verdict on each claim"),
             ("readings/blind.json", "the blind readings"),
             ("comparison/comparison.md", "the comparisons with the Lean and with the paper, with the "
              "verdict on each claim"),
             ("conclusions/conclusions.md", "each model's conclusion on the whole"),
             ("manifest.json", "the lines and fingerprints that the validator checks"),
             ("sources", "the frozen copies that the document quotes")]
    lines = [README_MARK, "", "# Deformalization", "",
             f"{len(manifest['entries'])} declarations of the Lean challenge, "
             f"{len(manifest['theorem_names'])} of them theorems, with "
             f"{len(manifest['quotes'])} passages of `{front['paper']}`.", ""]
    lines += [f"- [{name}]({name}): {what}." for name, what in files if (folder / name).exists()]
    lines += ["", "This folder holds text of the paper. Keep it out of public repositories while the "
              "paper isn't public.", "", "After a change in the challenge, the paper or a reading, "
              "review what changed and run, with the script of the deformalization skill:", "",
              "```bash", "python3 deformalize.py make .", "```", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def report(path: Path, problems: list[str], snapshot_only: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"passed": not problems, "problems": problems,
                                "snapshot_only": snapshot_only}, indent=1) + "\n")


# --------------------------------------------------------------------------------------------
# Starting


def start(challenge: Path, paper: Path, aux: Path, folder: Path) -> None:
    """A `paper_map.json` with everything that can be found by program. The passages are the
    environments of the paper whose labels the challenge's comments name."""
    if (folder / "paper_map.json").exists():
        raise Failure("this folder already has a paper_map.json")
    folder.mkdir(parents=True, exist_ok=True)
    lean = read_lines(challenge)
    source = paper.read_text(encoding="utf-8")
    labels = papers.labels(aux.read_text(encoding="utf-8", errors="replace"))
    headings = [(n, m.group(1).strip()) for n, line in enumerate(lean, 1)
                if (m := re.match(r"(?:/-!\s*)?#+\s+(.+?)(?:\s*-/)?$", line))]
    sections, quotes = [], {}
    for found in scan(lean):
        title = next((t for n, t in reversed(headings) if n < found["start_line"]), "Declarations")
        if not sections or sections[-1]["title"] != title:
            sections.append({"title": title, "entries": []})
        code = excerpt(lean, found["start_line"], found["end_line"])
        cited = []
        for name in re.findall(r"[`{]([^`{}\s]+)[`}]", code.split("-/")[0]):
            around = papers.enclosing(source, name) if name in labels else []
            if around:
                cited.append(name)
                _, first, last = around[0]
                quotes.setdefault(name, {
                    "id": name, "start_line": first, "end_line": last, "label": name,
                    "title": papers.result_name(source, name, labels[name]["number"])})
        sections[-1]["entries"].append({
            "declaration": key_of(found), "title": found["name"].replace("_", " "), "reading": "",
            "paper_note": "", "relation": "statement" if found["holes"] else "definition",
            "quotes": list(dict.fromkeys(cited))})
    folder = folder.resolve()

    def relative(path: Path) -> str:
        import os
        return os.path.relpath(path.resolve(), folder)
    today = process.day(datetime.date.today().isoformat())
    spec = {"title": "", "authors": "", "header": "", "date": today,
            "sources": {"challenge": relative(challenge), "paper": relative(paper),
                        "paper_labels": relative(aux)},
            "readings": {"by": "", "drafted": "from blind"}, "about": [], "conventions": [],
            "paper_macros": [], "sections": sections, "quotes": list(quotes.values())}
    if paper.with_suffix(".pdf").exists():
        spec["sources"]["paper_pdf"] = relative(paper.with_suffix(".pdf"))
    (folder / "paper_map.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    print(f"Wrote paper_map.json: {sum(len(s['entries']) for s in sections)} declarations to "
          f"describe, {len(quotes)} passages found from the labels in the comments.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("start", "scan", "make", "build", "validate"):
        command = commands.add_parser(name)
        if name == "start":
            for source in ("challenge", "paper", "aux"):
                command.add_argument(source, type=Path)
        command.add_argument("folder", type=Path)
        if name == "validate":
            command.add_argument("--snapshot-only", action="store_true",
                                 help="don't compare the frozen sources with the live ones")
            command.add_argument("--report", type=Path, help="write the result as JSON")
    args = parser.parse_args()
    folder = args.folder.resolve()
    try:
        if args.command == "start":
            start(args.challenge, args.paper, args.aux, args.folder)
            return 0
        if args.command == "scan":
            spec = json.loads((folder / "paper_map.json").read_text(encoding="utf-8"))
            for found in scan(read_lines((folder / spec["sources"]["challenge"]).resolve())):
                print(f"{found['start_line']:4d}-{found['end_line']:<4d} {found['kind']:10s} "
                      f"{found['declaration']}" + ("  (proof hole)" if found["holes"] else ""))
            return 0
        if args.command == "build":
            build(folder)
            return 0
        snapshot_only = args.command == "validate" and args.snapshot_only
        problems = make(folder) if args.command == "make" else validate(folder, snapshot_only)
    except Failure as failure:
        print(failure, file=sys.stderr)
        return 1
    if args.command == "validate" and args.report:
        report(args.report, problems, snapshot_only)
    for problem in problems:
        print("FAIL:", problem)
    print("Validation passed." if not problems else f"{len(problems)} problems.")
    if not problems and snapshot_only:
        print("The live sources were not compared (--snapshot-only).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
