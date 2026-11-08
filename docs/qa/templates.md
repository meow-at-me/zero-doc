# Template review: input, expected output, result

Two cycles were executed against explicit generated packages.

| Cycle | Input | Expected | Initial observation | Final |
|---|---|---|---|---|
| 1 | Protected DOCX table plus row-height operation | conflict | Protected row changed | pass |
| 1 | Two template paragraphs expanded to three | Actual result node IDs | IDs absent | pass |
| 1 | Required DOCX/HWPX slot mapped to empty source | needs_input | Missing field hidden | pass |
| 2 | Native HWPX protect=1 cell | protected_slot | Cell edited | pass |
| 2 | DOCX source with altChunk | unsupported_source | Unmapped content discarded | pass |
| 2 | Empty HWPX run filled with new text node | Required field satisfied | Stale node list reported missing | pass |
| 2 | Shared blue charPr, selected black-text slot | Clone style, preserve original | Feature absent | pass |

See tests/test_template_audit.py for exact input XML and output assertions, including
style reuse, repeat stability and missing-style failures. The black text override is
explicit (`text_color: "#000000"`) and HWPX-only. It does not delete guidance.

The real grant sample black_result.hwpx was produced. New CLI Hancom rendering exceeded
60 seconds on 2026-11-08. It returned render_timeout and terminated the owned backend
process; no successful preview was published. Actual visual validation of this new
color result is therefore pending. Prior layout_final.pdf remains the last successful
10-page visually reviewed output.

## Follow-up on 2026-11-08

After adding worker stage diagnostics, another real CLI run completed within a
30-second deadline: `examples/grant_application/qa_render/document.pdf`, 10 pages,
Hancom 13.0.0.564. Whitespace-normalized PDF text matches layout_final.pdf.
Pages 2 and 6 were visually inspected: filled company/budget/schedule values are
black and the schedule and sales tables remain on page 6. The amount 7,000만원
has PDF text color 0 (black). Unfilled examples and guidance remain blue.
The earlier timeout was not reproduced; its cause is not established.
Timeout errors now include the last worker stage (startup/open/export/close).
This is a partial application, still requiring guidance removal and missing data.
The general-information heading is close to/overlaps the guidance boundary and
needs a separate layout adjustment; a clean submission layout is not claimed.
