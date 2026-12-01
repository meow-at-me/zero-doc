# End-to-end pipeline

`zero-doc pipeline SOURCE --plan PLAN --output-dir NEW_DIR [--template TEMPLATE] [--backend hancom|word] [--timeout 60] --json`

The caller supplies the edit plan; semantic planning remains the agent's job.
Without a template the pipeline runs patch apply/validate. With a template it runs
template fill/validate. There is no internal LLM call or automatic content invention.

Stages: snapshot inputs and plan → inspect → dry-run → apply → reparse/validate →
optional renderer → publish document, changes.json, validation.json, plan.json and
report.json. Successful rendering additionally produces preview/PDF and page PNGs.
Reports include hashes and per-stage wall-clock durations.

Stale plans and integrity failures publish nothing. Existing output directories
are rejected. Rendering failure retains the integrity-checked document and records
the renderer failure; the overall result remains needs_review, never verified.
Meaning and visual review remain not_checked. CLI needs_review returns exit 0;
callers must examine rendering.status for an optional renderer failure.

## Module boundary and measured cost

One orchestration module, pipeline.py, calls existing package, template/patch,
validation and renderer services. Stage timing is a small local function. We did
not create a module for every stage or add parallel document mutation.
Five pipeline tests cover successful publication, stale plans, failed validation,
renderer failure and existing outputs using synthetic documents.

On the local 36-input-paragraph / 10-page government grant fixture, three runs:
direct fill+validate median 1.105s; pipeline without rendering median 1.924s.
The additional 0.819s includes input snapshots, inspection, dry-run and reports;
it is not a pure Python function-call overhead benchmark. Raw results are in
qa/pipeline_benchmark.json. This measurement does not establish large-document
scaling or a general performance SLA. Repeated parsing is currently retained to
keep validation boundaries independent; parse caching can follow large-file data.

The actual pipeline with Hancom reached PDF export and exceeded its 30-second
deadline. It published the valid HWPX plus an explicit render_timeout report and
terminated the owned Hancom process. Rendering remains intermittently unreliable:
a previous direct render of the same output succeeded with 10 pages.

Example:

```powershell
$env:PYTHONPATH='src'
python -m zero_doc.cli pipeline examples/grant_application/source.docx --template references/downloads/mss_startup_application.hwpx --plan examples/grant_application/black_plan.json --output-dir new-result --backend hancom --timeout 60 --json
```

Still outside the implemented scope: arbitrary nested-table editing, guidance
removal, missing-content authoring, automatic visual repair, MCP and HWP conversion.
This pipeline connects supported capabilities; it does not claim the entire PRD.
