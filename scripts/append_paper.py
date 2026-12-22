"""Append the paper's PDF to the document, without losing links, targets or bookmarks.

Both PDFs come from hyperref and use the same names, such as `section.1`, so the paper's get a prefix.
Links from the document to `sources/<paper>.pdf` become links inside the combined file. The result is
compared with the two parts before it is returned. Needs `pypdf`.
"""
from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

PREFIX = "manuscript."


def get(holder, key: str):
    """The value of a key, following a reference to another object. None if it isn't there."""
    value = holder.get(key)
    return value.get_object() if hasattr(value, "get_object") else value


def annotations(page):
    for item in get(page, "/Annots") or []:
        item = item.get_object()
        if get(item, "/Subtype") == "/Link":
            yield item


def rename(tree, text) -> None:
    """Prefixes the names of a name tree. One prefix for all keeps their order."""
    for field, step in (("/Limits", 1), ("/Names", 2)):
        values = get(tree, field)
        for index in range(0, len(values) if values else 0, step):
            values[index] = text(PREFIX + values[index])
    for kid in get(tree, "/Kids") or []:
        rename(kid.get_object(), text)


def prefix_paper(reader, text, name) -> None:
    def prefix(holder) -> None:
        action = get(holder, "/A")
        if action and action.get("/S") == "/GoTo" and isinstance(action.get("/D"), str):
            action[name("/D")] = text(PREFIX + action["/D"])
        elif isinstance(get(holder, "/Dest"), str):
            holder[name("/Dest")] = text(PREFIX + holder["/Dest"])

    def walk(node) -> None:
        while node is not None:
            node = node.get_object()
            prefix(node)
            if "/First" in node:
                walk(node["/First"])
            node = node.get("/Next")

    root = reader.root_object
    if "/Names" in root and "/Dests" in root["/Names"]:
        rename(root["/Names"]["/Dests"], text)
    for page in reader.pages:
        for item in annotations(page):
            prefix(item)
    if "/Outlines" in root and "/First" in root["/Outlines"]:
        walk(root["/Outlines"]["/First"])


def links(page, prefix: str, paper: str) -> Counter:
    """The links of a page, as they should be in the combined file."""
    found = []
    for item in annotations(page):
        action = get(item, "/A") or {"/S": "/GoTo", "/D": get(item, "/Dest")}
        kind, target = action.get("/S"), action.get("/D")
        if kind == "/URI":
            found.append(("web", str(action["/URI"])))
        elif kind == "/GoToR" and str(action["/F"]) == paper:
            found.append(("inside", PREFIX + str(target)))
        elif kind == "/GoTo" and isinstance(target, str):
            found.append(("inside", prefix + target))
        else:
            found.append(("other", str(kind)))
    return Counter(found)


def places(reader, offset: int, prefix: str) -> dict:
    return {prefix + name: (reader.get_destination_page_number(place) + offset,
                            tuple(str(x) for x in place.dest_array[1:]))
            for name, place in reader.named_destinations.items()}


def targets(paper: Path) -> set[str]:
    from pypdf import PdfReader
    return set(PdfReader(paper).named_destinations)


def append(document: Path, paper: Path, link: str, output: Path, heading: str) -> dict:
    """Writes `output`. `link` is how the document's links name the paper's file. Returns the numbers
    of pages and the problems found."""
    from pypdf import PdfReader, PdfWriter
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    from pypdf.generic import NameObject, TextStringObject
    first, original, second = PdfReader(document), PdfReader(paper), PdfReader(paper)
    prefix_paper(second, TextStringObject, NameObject)
    n, m = len(first.pages), len(original.pages)
    writer = PdfWriter()
    writer.append(first)
    writer.append(second, outline_item=heading)
    if first.metadata:
        writer.add_metadata({k: str(v) for k, v in first.metadata.items()
                             if k in ("/Title", "/Author", "/Subject")})
    for page in writer.pages[:n]:
        for item in annotations(page):
            action = get(item, "/A")
            if action and action.get("/S") == "/GoToR" and str(action["/F"]) == link:
                del action["/F"]
                action[NameObject("/S")] = NameObject("/GoTo")
                action[NameObject("/D")] = TextStringObject(PREFIX + str(action["/D"]))
    writer.write(output)

    problems, merged = [], PdfReader(output)
    if len(merged.pages) != n + m:
        problems.append(f"the combined PDF has {len(merged.pages)} pages, not {n + m}")
        return {"pages": n, "paper_pages": m, "problems": problems}
    wanted, actual = places(first, 0, "") | places(original, n, PREFIX), places(merged, 0, "")
    if actual != wanted:
        problems.append("a link target moved or was lost when the paper was appended")
    for source, start, prefix in ((first, 0, ""), (original, n, PREFIX)):
        for index, page in enumerate(source.pages):
            final = merged.pages[index + start]
            if page.get_contents().get_data() != final.get_contents().get_data():
                problems.append(f"page {index + start + 1} changed when the paper was appended")
            expected, there = links(page, prefix, link), links(final, "", link)
            if expected != there:
                problems.append(f"the links of page {index + start + 1} changed")
            problems += [f"page {index + start + 1} links to {target}, which doesn't exist"
                         for kind, target in there if kind == "inside" and target not in actual]
    return {"pages": n, "paper_pages": m, "problems": problems}
