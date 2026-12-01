# Module TC and two review cycles

## 브라우저에서 첫 문서 생성 확인

저장소 루트에서 기본 설치를 마친 뒤 다음 명령으로 테스트용 Chromium을 설치하고 예제를 실행합니다.
학교 행사 원문·서식 업로드, 문단 연결, 작업 계획 불러오기, DOCX 다운로드와 재열기를 검사합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests/browser_smoke.py
```

테스트 결과와 화면 캡처는 `examples/school_event/web-check/`에 저장합니다.

## 2026-11-08 기준 검수 기록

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
