# The format of `paper_map.json`

The editorial input of the document: the readings, and the choice of passages. `deformalize.py start`
writes a first version, with every declaration and empty readings.

```json
{
  "title": "The paper's title",
  "authors": "A. Author and B. Author",
  "header": "Short running head",
  "date": "28 November 2026",
  "sources": {
    "challenge": "../palomar/Challenge.lean",
    "paper": "<path to the paper's .tex>",
    "paper_labels": "inputs/main.aux",
    "paper_pdf": "inputs/main.pdf"
  },
  "readings": {"by": "Claude (claude-opus-5-6)", "drafted": "from blind"},
  "about": ["paragraph"],
  "conventions": ["paragraph"],
  "paper_macros": [],
  "sections": [
    {"title": "Section title", "entries": [
      {"declaration": "Namespace.name", "title": "Entry title",
       "reading": "LaTeX", "paper_note": "LaTeX",
       "relation": "definition", "quotes": ["passage_id"]}
    ]}
  ],
  "quotes": [
    {"id": "passage_id", "start_line": 282, "end_line": 300,
     "title": "Passage title", "label": "the paper's label, or empty", "note": "optional"}
  ]
}
```

- Paths in `sources` are relative to the folder. Text fields are LaTeX.
- `relation` is one of `definition`, `assumption`, `statement`, `representation` (a choice of
  the challenge for something the paper has) or `infrastructure` (nothing in the paper).
- `paper_pdf` is optional: leave it out, and the paper isn't appended. It must come from the same run of
  LaTeX as `paper_labels`. **`start` proposes the PDF beside the `.tex`.** If you compiled a copy, give
  the PDF of that copy instead. Appending needs `pypdf`.
- Every entry needs `title`, `reading` and `paper_note`. `about`, `conventions`, `paper_macros` and a
  passage's `note` are optional. `about` has what is particular to this paper: which version is
  formalized, what has no Lean counterpart. `conventions` has the choices and default values that run
  through the whole challenge. The rest of the opening pages is standard.
- `readings.drafted` is `from blind`, or `separately` for readings drafted before the blind reading.
  Give `by` only if it is known.
- Refer to entries and passages by name, with `\Entry{Namespace.name}` (the end of the name is enough)
  and `\Passage{passage_id}`. The build puts in the numbers. `\ReadingPart{Title}` divides a long reading.
- The style, the macros of the paper's preamble and its theorem names are taken care of. Put a
  definition in `paper_macros` only when the program can't read the paper's, and don't put any
  styling there: all deformalizations look the same.
- A map of the first version (with `front`) still builds. Its conventions are kept, and the rest of
  its front matter is replaced.
- For a theorem, list the passage that states it before the other results it cites: the opening table
  takes its name and page from the first result in the list.
- Every declaration needs an entry and every passage needs an entry that links to it: `build`
  refuses otherwise. An entry with no passage has an empty `quotes` list and says why in its
  `paper_note`.
- A JSON file with LaTeX in it is easier to write from a short Python script with raw strings
  than by hand. Keep such a script out of the repository.
