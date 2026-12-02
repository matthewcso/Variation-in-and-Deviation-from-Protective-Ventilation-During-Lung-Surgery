# Blue-Edit & Word Manuscript Synchronization Toolkit (`#0066CC`)

This document specifies the exact OOXML mechanics used by `09_sync_manuscript_word.py` (and blue-edit copy builders) so AI edits to Word manuscripts are **100% visible, reversible, and non-destructive**.

---

## 1. The `#0066CC` Blue-Edit Contract
- **Color constant**: `BLUE_RGB = RGBColor(0x00, 0x66, 0xCC)` (`w:val="0066CC"`).
- **Original file**: Opened read-only; never overwritten. Always verify MD5 before and after saving the copy (`* - BLUE EDITS.docx` or `*_V2_proposed_edits.docx`).
- **Four edit primitives**:
  1. **Insertion (`insert_after` / `insert_before` / `append`)**: Split the boundary `<w:r>` at the character offset, clone its `<w:rPr>` (preserving Times New Roman / size / bold / italic, stripping `w:strike`/`w:vertAlign`/`w:highlight`), set `w:color` to `0066CC`, and insert the new run.
  2. **Replacement (`replace`)**: Isolate the exact character span `[start, end)` across runs, apply `0066CC` + `<w:strike/>` to the old runs, and insert the new `0066CC` (non-struck) run immediately after `rs[-1]`.
  3. **Deletion (`replace(p, old, "")`)**: Same as replacement with empty `new`—leaves the deleted text visible as blue strikethrough.
  4. **Paragraph / Table Insertion (`new_para_like`, `sync_table`)**: Clone `<w:pPr>` and first run's `<w:rPr>` from an adjacent paragraph of the same role; populate with `0066CC` runs. In `sync_table`, compare each cell's trimmed text against `results/final/*.md` and only color changed or newly added cells `0066CC`.

---

## 2. Seamless Transition Between `results/final/` and Word
- **Zero-label `.docx` tables in `results/final/`**: Formatters (`02b_`, `03b_`, `04b_`, `05b_`) write `.docx` tables with `include_title=False, include_caption=False` so `doc.tables[0]` can be cloned or synced directly into the manuscript without stripping extra title paragraphs.
- **CLI Modes in `09_sync_manuscript_word.py`**:
  - `--all`: Export `.docx` → `.md`, build the blue-edited V2 manuscript, and draft `# TODO` reviewer responses in blue.
  - `--tables-figures-only --input <edited.docx> --output <synced.docx>`: Refresh all tables, embedded figures (`.png`), and harmonized inline + end-of-manuscript legends on **any** human-edited manuscript copy without touching prose.
- **XML-Aware Track-Change Export**: When exporting `.docx` → `.md`, walk `word/document.xml` directly: include `<w:ins>` text, skip `<w:del>` text (or render `[-...-]` in audit mode), and ignore `~$*.docx` Word lock files.

---

## 3. Verification Checklist Before Finishing Any Word Edit
1. Original `.docx` MD5 hash is identical before and after.
2. Every changed prose span appears as `[-deleted-]{+inserted+}` in `#0066CC` when inspected via XML.
3. Every table cell in the manuscript matches `results/final/*.md` (and any changed/new cell is `#0066CC`).
4. Both inline captions (in `Tables` / `Appendix` / `Methods` / `Results`) and end-of-manuscript `Figure legend` entries match in numbering and wording.
5. Unused supplemental tables/figures in `results/final/` carry `_unused` and temporary numbers so there is zero numbering ambiguity.
6. Standalone journal-submission bundle `results/final/manuscript_included/` is regenerated via `09b_build_manuscript_included.py` so every submission table and figure sheet imports the user's exact column headers, column order, and table/figure legends from the manual Word manuscript (read-only) while top-level `results/final/*.docx` remain label-free.
