# Module TC and two review cycles

Date: 2026-11-08. Integrated suite: 76 tests passed (previous baseline: 27).
Each test contains executable input construction and expected-output assertions.

| Module | Cycle 1: observed issue and fix | Cycle 2: observed issue and fix | Evidence |
|---|---|---|---|
| Package | Broken ZIP/XML and section filename order: structured errors and manifest/spine order | Snapshot hashes and archive metadata: preserve snapshot/comment | test_core_package.py, test_core_patch.py |
| Patch/schema/transaction | Styled paragraphs and protected targets: preserve styles and enforce IDs | Invalid XML controls, publication failure and tampered parts: reject/rollback/validate | test_core_patch.py |
| DOCX template | Protected table resized, missing expanded node IDs, empty required values: reject/report correctly | altChunk source discarded: reject unsupported source body | test_template_audit.py |
| HWPX template/style/layout | Empty required value and output mappings: accurate needs_input and IDs | Native protected cell bypass and newly-created t not counted: reject protection and inspect current tree; cloned black charPr added | test_template_audit.py, test_hwpx_templates.py |
| CLI/environment | JSON argument errors, partial queries, executable directories: JSON boundary/bounded queries/file discovery | Failed report writes, existing outputs, NaN deadline, inaccessible roots: atomic publication and validation | cli_environment.md, test_cli_audit.py, test_environment_audit.py |
| Rendering | Missing CLI backend implemented; malformed PDF retained Windows handle: memory-stream analysis | Disk-full during publish left partial PDF: track owned files before copy; concurrency/deadline tests | renderers.md, test_renderers.py |

## Useful boundaries

package.py: ZIP/XML and document order. services.py: patch and validation.
atomic_io.py: exclusive file publication. template_models.py: typed plans.
hwpx_styles.py: isolated character style cloning.
renderers/service.py: deadline and transaction; worker.py: COM; pdf_audit.py: PDF and page signals.
CLI uses smaller functions; no file-per-function split.

Three independent agents found distinct protection/content-loss/CLI defects and left regression tests.
Two unfinished template cases were reproduced and fixed by the parent after agent interruption.
No additional agents were spawned for repeated inspection.

Run: PYTHONPATH=src python -m unittest discover -s tests -v
Inputs are generated synthetic packages or local fictional sample data.
Still pending: MCP, HWP conversion, nested-table slots, guidance deletion, general layout optimization.
