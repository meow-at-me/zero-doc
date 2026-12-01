# Local browser workflow QA

The Tkinter prototype was removed. The local browser UI uses bundled HTML/CSS/JS and the existing pipeline, with no UI framework, CDN, or model calls.

First pass: Chromium uploaded synthetic source/template files, connected and removed a mapping, imported the matching plan, ran the pipeline, downloaded the DOCX, and reparsed it. The initial acceptance script incorrectly read a collapsed report using inner_text; using text_content corrected the test. A UTF-8 BOM in pyproject.toml prevented pytest configuration loading and was removed.

Second pass improvements: multiple source paragraphs can be connected to the same slot in order; session authentication survives refresh within the tab; PDF-not-generated state is translated; temporary output retention is explained. Browser acceptance also checks 390px width for horizontal overflow and JavaScript errors. Screenshots are in screenshots/web-desktop.png and screenshots/web-mobile.png.

HTTP tests cover real pipeline/download, stale-plan refusal, authentication, cross-origin and Host rejection, traversal, payload limits, busy jobs, and stale upload cleanup. Full regression: 102 tests passed on 2026-11-08.

Known limits: manual node mapping is still demanding for long forms. A page image is not used to choose a slot. Complex run-level mapping requires an existing plan. Refresh does not restore mapping state. Security tests are scoped checks, not an independent security audit. Semantic and visual correctness still require review.

Reproduce: install the package, then run `python tests/browser_smoke.py` with Playwright and Chromium available. Set `ZERO_DOC_TEST_RENDER=word` to additionally require actual Word PDF rendering and visible PDF preview.

Actual Word browser roundtrip passed after replacing the unsupported Word.Application.Hwnd lookup with conservative new-process identification. PDF was generated and displayed inside the browser. This checks rendering and preview availability, not semantic correctness. Downloaded acceptance artifacts are retained locally under examples/school_event/web-check (ignored by Git).
