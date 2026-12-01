# Korean Document Refiner · 한국어 업무 문서 서식 도구

원문을 기관 서식에 넣고 변경 내역·검사 결과를 함께 만드는 **개발 중인 로컬 도구**입니다.
브라우저 화면에서 원문과 서식을 선택하고 내용을 연결할 수 있습니다. 복잡한 기관 서식은 아직 기술 담당자의 도움이 필요합니다.
처음에는 개인정보 없는 복사본으로 시험하세요. 정부과제 제출본 자동 완성을 보장하지 않습니다.

## 할 수 있는 일

| 작업 | 상태 |
|---|---|
| DOCX/HWPX 분석·부분 조회 | 지원 |
| 단순 DOCX 원문 → DOCX/HWPX 서식 입력 | 제한 지원 |
| 보호 대상·원문 hash·계획대로 변경됐는지 검사 | 지원 범위 내 제공 |
| HWPX 입력 글씨 검정으로 변경 | 명시적 계획으로 지원 |
| PDF 미리보기 | Windows Word/한글 필요. 한글 출력 간헐적 시간 초과 |
| HWP 저장 및 재열기 | Windows 한글 설치 시 자동 작성에서 지원 |
| 임의 중첩 표 입력·안내문 자동 제거·자동 의미 판정 | 미지원 |

## 다운로드와 설치 — Windows

1. GitHub에서 **Code → Download ZIP**으로 내려받아 압축을 풉니다.
2. Python 3.11 이상이 필요합니다. `python --version`으로 확인하세요.
3. `pyproject.toml`이 있는 폴더에서 탐색기 주소 표시줄에 `powershell`을 입력합니다.
4. 다음을 한 줄씩 실행합니다. 관리자 권한·PowerShell 실행 정책 변경은 필요 없습니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m kdoc.cli doctor --json
```

Python을 찾지 못하면 설치와 PATH를 확인하거나 첫 명령의 `python` 대신 `py -3`을 사용하세요.
설치 과정에는 의존성 다운로드를 위한 인터넷 연결이 필요합니다. 기관 PC의 설치 규정을 따르세요.
기본 설치로 DOCX를 만들 수 있습니다. 첫 실행의 저장 형식은 **DOCX**, PDF 미리보기는 **생략**입니다.
HWP 저장·이미지 첨부·PDF 생성을 사용하려면 같은 가상환경에 추가 패키지를 설치하세요.

```powershell
.\.venv\Scripts\python.exe -m pip install ".[render]"
.\.venv\Scripts\python.exe -m kdoc.cli doctor --json
```

HWP 저장과 HWP의 PDF 출력에는 Windows용 한글이, DOCX의 PDF 출력에는 Windows용 Word가 필요합니다.
`doctor`의 `hwp`와 `backends.word.pdf` 또는 `backends.hancom.pdf`에서 설치 상태를 확인하세요.
`missing_dependencies`이면 해당 항목의 `missing_packages`를, `application_not_detected`이면 프로그램 설치 경로를 확인하세요.
`detected`는 프로그램과 필요한 Python 패키지를 찾았다는 뜻입니다. 실제 변환은 문서를 만들 때 실행합니다.

## 가상 문서로 먼저 연습하기

### 화면으로 사용하기

**메모로 바로 작성:** Codex CLI를 설치·로그인한 뒤 화면의 직접 입력 칸에 메모를 쓰고 **문서 만들기**를 누릅니다. 문서 종류·독자에 맞게 문장을 정리하고 DOCX를 만듭니다. PDF는 설치된 Word로 출력합니다. 자동 작성은 최대 12,000자이며 빠진 정보는 결과의 확인 항목에 표시합니다.

**공공기관 기본 서식:** 내부 보고서·사업계획서는 국가법령정보센터의 행안부 별지 제2호서식을
바탕으로 만든 작성용 사본을 기본으로 사용합니다. 화면에서 **공공기관 내부 보고서**를 직접 선택할 수도 있습니다.
가정통신문은 일반 안내문 서식을 사용합니다. 결재자·등록번호·결재일은 만들어 넣지 않습니다.
HWP를 선택하면 설치된 한글에서 저장·재열기·텍스트 대조 후 결과를 제공하며 DOCX도 함께 내려받을 수 있습니다.
PDF 미리보기에서 이전·다음 쪽을 이동할 수 있습니다.
[서식 출처·변경 내역](docs/qa/public-form-artifact.md) · [실제 출력 검수](docs/qa/public-form-acceptance.md)

Codex 연결 실패 시 원문을 그대로 출력하고 성공으로 표시하지 않습니다. 기관 서식 직접 선택은 아래의 수동 연결 방식을 사용합니다.

설치 후 다음 명령을 실행하면 기본 브라우저가 열립니다. Tkinter는 사용하지 않습니다.

```powershell
.\.venv\Scripts\python.exe -m kdoc.webapp
```

1. Codex 로그인 없이 연습하려면 **기준 서식 → 직접 선택**, **원문 입력 방식 → 파일**을 차례로 고릅니다. 원문에서 `examples/school_event/original.docx`, 기준 서식에서 `examples/school_event/reference_form.docx`를 선택합니다.
2. **문단 불러오기**를 누르고 원문과 넣을 위치를 선택해 연결합니다. 여러 원문을 같은 위치에 순서대로 연결할 수도 있습니다.
3. 예제를 빠르게 실행하려면 **기존 작업 계획 사용**에서 `examples/school_event/plan.json`을 선택하세요.
4. **문서 생성**을 누른 뒤 **검토용 문서 내려받기**를 선택합니다. PDF가 필요하면 문서 생성 전에 설치된 Word 또는 한글을 선택하세요.

명령 창은 작업 중 열어 두세요. 수동 연결 결과는 다음 작업이나 종료 전에 내려받으세요.
기본 실행에서 자동 작성한 원문·초안·결과 파일은 사용자 홈의 `.kdoc/jobs`에 보관합니다. 다시 실행하면 **저장된 작업**에서 열 수 있습니다.
서버는 `127.0.0.1`에서 접속합니다. **자동 작성은 로그인된 Codex CLI를 호출하며 입력 메모가 외부 모델로 전송됩니다.** 외부 CDN·폰트는 사용하지 않습니다.
파일은 화면에서 각 12MB까지 선택할 수 있습니다. 문서별 지원 범위 검사는 실행 시 수행합니다.

### 명령으로 사용하기

외부 자료 없이 저장소에 포함된 합성 문서로 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m kdoc.cli pipeline examples/school_event/original.docx --template examples/school_event/reference_form.docx --plan examples/school_event/plan.json --output-dir my-first-result --json
```

`my-first-result/result.docx`를 열어 보세요. `changes.json`은 변경 내역,
`validation.json`은 검사, `report.json`은 전체 결과입니다.
재실행할 때는 `my-second-result`처럼 새 폴더명을 사용하세요. 기존 결과는 덮어쓰지 않습니다.

## 내 문서를 쓰려면

현재 가장 큰 장벽은 문서별 `plan.json` 작성입니다. 예제 계획을 다른 문서에 재사용하면 안 됩니다.
**비개발 사용자가 JSON을 직접 작성하는 방식은 권장하지 않습니다.** 승인된 CLI 에이전트나 기술 담당자에게
원문·기준 서식과 함께 아래 요청을 전달하세요.

> kdoc로 원문을 기준 서식에 맞춰 주세요. 필요한 문단만 부분 조회하고, 결재란·고정 항목·수치·조건을 보호하세요. 없는 내용은 만들지 말고 미입력으로 남기세요. 수정 계획을 만든 뒤 dry-run과 pipeline을 실행하세요. 결과 문서·변경 내역·실패 및 미검사 항목을 알려 주세요. 렌더링은 최종 수정본에서 수행하세요.

클라우드 에이전트에 문서나 분석 결과를 제공하면 해당 서비스로 내용이 전달될 수 있습니다.
학생·민원인 정보와 내부 자료는 기관 승인 환경에서만 처리하세요.
파일 선택·수동 연결·결과 다운로드 화면을 제공합니다. 자동 슬롯 추천과 자동 의미 판단은 제공하지 않습니다.

## 결과를 읽는 법

- `needs_review`: 실행됐지만 사람이 확인해야 합니다. 제출 가능이라는 뜻이 아닙니다.
- `not_checked`: 검사하지 않았습니다.
- `failed`: 해당 단계 실패입니다. `report.json`의 `rendering.status`도 확인하세요.
- 렌더링만 실패하면 검증된 편집 문서는 남을 수 있지만 PDF 배치는 미확인입니다.

원문과 결과를 나란히 열어 수치·일정·조건·빈 필수 항목·안내문 잔존·표 잘림을 확인하세요.
HWPX 탐색기 미리보기는 옛 캐시일 수 있으니 한글에서 직접 여세요.

## HWP·PDF 추가 설치와 출력 예제

```powershell
.\.venv\Scripts\python.exe -m pip install ".[render]"
.\.venv\Scripts\python.exe -m kdoc.cli render my-first-result/result.docx --backend word --output-dir my-preview --timeout 60 --json
```

HWPX는 `--backend hancom`을 사용합니다. 해당 프로그램이 설치된 Windows에서만 실행됩니다.
실패하면 `render_timeout`의 마지막 단계를 확인하세요. 무한 재시도는 권장하지 않습니다.
프로그램·글꼴은 번들하지 않습니다.

## 비용과 보안

파일 편집은 모델 호출 없이 수행합니다. 자동 작성은 문서당 Codex 1회 호출하며 계정 사용량이 발생합니다. 실제 사용량·요금은 계정에 따릅니다.
에이전트가 분석·계획을 만들면 모델 사용량이 발생합니다. 전체 문서·XML·페이지 이미지를 매번
전송하지 말고 `inspect --limit 20`, `--node-id`로 필요한 부분을 조회하세요.
실제 비용은 모델과 대화 방식에 따라 달라져 고정 금액을 약속할 수 없습니다.

[보안 범위](SECURITY.md) · [사용성·비용·품질 검토](docs/usability_review.md)

## 공개 상태와 개발 문서

[파이프라인](docs/pipeline.md) · [모듈 TC](docs/qa/README.md)

코드의 오픈소스 라이선스는 아직 지정하지 않았습니다. [코드 이용 안내](LICENSE)

기안문 서식 두 종의 출처와 변경 내역, 외부 라이브러리 이용 조건은 [외부 자료 고지](THIRD_PARTY_NOTICES.md)에 정리했습니다.
