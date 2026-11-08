# HWPX template text and explicit guidance removal

Template filling preserves the ZIP package and changes only selected XML parts.
The plan requires both the original DOCX SHA-256 and template SHA-256. Template
slots match the complete inspected text, including full-width spaces and text
after inline line-break elements. Supported inline elements are `fwSpace`,
`nbSpace`, and `lineBreak`, without additional attributes or child content.
An unchanged slot retains its original XML; changed text rebuilds these known
whitespace elements and removes stale paragraph layout caches. Mixed style runs
still require explicit `run_texts`; unknown controls are rejected.

Guidance is never deleted automatically. An explicitly reviewed plan may include:

```json
{
  "op": "remove_guidance_table",
  "target_id": "p-0001",
  "table_index": 0,
  "expected_text": "Example\nonly",
  "reason": "Remove the explicitly identified example guidance table"
}
```

Put this operation in `hwpx_layout`. The target is the paragraph containing the
table directly inside a run. `table_index` counts only its direct tables, from
zero. `expected_text` is every paragraph in that table in document order, joined
with newline; inline line breaks also remain newline characters. The owner
paragraph and its other text are preserved. The report lists removed paragraph
IDs and maps filled paragraphs to their resulting IDs.

Native protected cells, caller-protected ancestors or descendants, mapped or
required paragraphs, nested tables, and non-text objects block removal. Only one
table removal per owner is supported in a plan, avoiding index shifts. A table
can still contain ordinary multiple rows, cells, or merged cells. Source content
must remain completely mapped, and no output is published when a check fails.

This operation does not infer which text is guidance or prove semantic safety.
The calling agent must identify it and review the exact expected text. Removal
may affect page layout; a successful XML/package validation does not claim that
Hancom has reopened or rendered the result. Render and inspect pages separately.
DOCX source text still excludes explicit tabs/newlines and non-text source
objects. Editing nested table structures and unknown inline controls remains
unsupported; filling supported text paragraphs inside tables is supported.

Regression coverage: `tests/test_hwpx_guidance.py` exercises successful removal,
result-ID remapping, full text matching, both protection mechanisms, required
content, duplicate removal, nested/unknown objects, and byte-preserving no-op
inline text. `tests/test_hwpx_templates.py` retains mixed-style, transaction,
stale-plan, layout and source-coverage checks.
