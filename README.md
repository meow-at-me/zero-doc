# zero-doc

[Windows 설치판 다운로드](https://github.com/meow-at-me/zero-doc/releases/download/v0.1.1/zero-doc-0.1.1-windows-x64-setup.exe) · [무설치판 ZIP](https://github.com/meow-at-me/zero-doc/releases/download/v0.1.1/zero-doc-0.1.1-windows-x64-portable.zip) · [v0.1.1 변경 사항과 SHA-256](https://github.com/meow-at-me/zero-doc/releases/tag/v0.1.1)

메모를 가정통신문·공문·내부 보고서 초안으로 만들거나, 기존 문서의 내용을 기관 서식에 옮겨 담는 Windows용 도구입니다. 내 PC에서 실행하고 브라우저로 사용합니다. 기본 출력은 DOCX이고, 한글이 설치된 PC에서는 HWP로도 저장할 수 있습니다.

![올림픽공원 현장체험학습과 도시락 준비를 메모로 입력한 뒤 한글에서 출력한 가정통신문이 나타나는 과정](docs/images/field-trip-demo.gif)

왼쪽은 실제 메모 입력 과정, 오른쪽은 같은 메모로 만든 가정통신문의 인쇄 미리보기입니다. 입력칸과 결과를 비교하기 쉽게 나란히 편집하고 대기 시간을 줄였습니다. 앱에서는 메모를 입력한 뒤 같은 화면 아래에서 결과를 확인합니다. [실제 첫 화면 보기](docs/images/workspace.png)

## 현장체험학습 예시

가상 학교의 봄 체험학습 메모로 만든 가정통신문입니다. PDF는 설치 없이 볼 수 있고, HWP는 한글에서 열어 준비물이나 회신 기한을 직접 고칠 수 있습니다. [입력 메모](examples/public_form/spring_field_trip.txt) · [PDF 미리보기](docs/demo/spring-field-trip.pdf) · [HWP 내려받기](docs/demo/spring-field-trip.hwp?raw=1)

세로 영상에는 실제 인쇄 화면과 한글에서 준비물 칸에 ‘모자’를 추가하기 전후의 모습이 담겨 있습니다. [시연 영상 보기](https://raw.githubusercontent.com/meow-at-me/zero-doc/main/docs/demo/spring-field-trip.mp4)

## 어떤 일을 할 수 있나요?

| 하고 싶은 일 | 사용 방법 |
|---|---|
| 메모로 초안 쓰기 | 독자와 문서 종류를 고르면 Codex가 제목과 본문을 정리합니다. 화면에서 문장이나 표의 값을 고치고 모델을 다시 호출하지 않고 출력할 수 있습니다. |
| 기존 서식 채우기 | 단순 DOCX 원문의 문단을 DOCX·HWPX 서식의 입력 위치에 연결합니다. 결재란처럼 유지할 위치는 보호하고 변경 내역을 확인할 수 있습니다. |
| 한글에서 편집하기 | HWP로 저장하고 한글에서 다시 열어 텍스트를 대조합니다. PDF 미리보기에서는 쪽 나눔과 표 배치를 확인할 수 있습니다. |
| IRIS 연구개발계획서 준비하기 | 공고와 첨부 양식을 찾고, 검토자가 확정한 입력칸에 근거 메모를 배정해 초안을 만듭니다. [IRIS 사용 안내](docs/qa/iris-end-to-end.md) |

## Windows에서 시작하기

**Windows 10·11 64비트용 설치판과 무설치판**에는 Python과 문서 처리 패키지가 들어 있습니다. 인터넷 연결, 관리자 권한, PowerShell 명령 없이 설치하고 예제 문서를 만들 수 있습니다. 이번 버전의 설치 파일과 zero-doc 실행 파일에는 코드 서명이 없습니다.

| 가지고 있는 파일 | 실행 방법 |
|---|---|
| `zero-doc-…-windows-x64-setup.exe` | 파일을 두 번 클릭해 설치합니다. 다음부터 시작 메뉴에서 **zero-doc**을 실행하세요. 바탕 화면 바로가기는 설치할 때 선택합니다. |
| `zero-doc-…-windows-x64-portable.zip` | **압축 풀기**로 폴더 전체를 꺼내고 그 안의 **zero-doc.exe**를 실행하세요. 실행 파일과 `runtime` 폴더는 함께 두세요. |
| GitHub의 **Code → Download ZIP**으로 받은 소스 | 아래 [소스에서 실행하기](#소스에서-실행하기)를 따르세요. 설치 파일을 만들려면 [Windows 빌드 안내](packaging/windows/README.md)를 참고하세요. |

시작하면 기본 브라우저가 열립니다. **예제 DOCX 만들기**를 누르면 가상의 학교에서 보낸 현장체험학습 안내를 `zero-doc-example.docx`로 내려받을 수 있습니다. 이 과정에는 로그인이나 한글·Word 설치가 필요 없고, 작업 중인 문서도 바뀌지 않습니다.

### 메모로 자동 작성하기

1. 첫 화면의 **AI 자동 작성**에서 **ChatGPT로 로그인**을 선택하세요. **AI 자동 작성 연결됨**이 보이면 이 단계는 건너뛰세요. Windows 설치판과 무설치판에는 연결 프로그램이 포함되어 있습니다.
2. 브라우저에서 로그인을 마치고 문서 화면으로 돌아오세요. 비밀번호는 zero-doc에 입력하지 않습니다. 로그인을 취소해도 입력한 메모는 남습니다.
3. **원문 내용**에 메모를 적고 **문서 만들기**를 누르세요. 이때 메모가 OpenAI Codex로 전송되며 계정 사용량이 발생합니다. 인터넷 연결과 Codex를 사용할 수 있는 계정이 필요합니다.

**로그아웃**은 이 PC의 다른 Codex 앱과 공유하는 로그인에도 영향을 줍니다. [OpenAI 로그인 안내](https://learn.chatgpt.com/docs/auth)

예제와 수동 서식 채우기는 로그인 없이 쓸 수 있습니다. HWP 저장과 HWP 미리보기에는 한글, DOCX 미리보기에는 Word가 필요합니다. **설치 상태 확인**에서 필요한 프로그램을 찾았는지 확인하세요.

### 종료와 업데이트

작업 중에는 작은 **zero-doc** 창을 열어 두세요. 브라우저를 닫았다면 **브라우저에서 열기**를 누르세요. 수동으로 연결한 결과를 내려받은 뒤 **종료**를 누르면 서버도 닫힙니다.

업데이트할 때는 먼저 zero-doc을 종료한 뒤 새 설치 파일을 실행하세요. 설치판은 Windows 설정의 **앱**에서 제거할 수 있습니다. 무설치판은 실행 폴더를 지우면 됩니다. 두 버전 모두 사용자 홈의 `.zero-doc/jobs`에 자동 작성 자료를 보관하며, 제거 후에도 이 폴더는 남습니다.

## 소스에서 실행하기

소스에서 실행할 때는 **Python 3.11 이상**이 필요합니다. 이 방식으로 자동 작성을 사용하려면 Codex CLI도 별도로 설치하세요. 압축을 푼 뒤 `pyproject.toml`이 있는 폴더에서 PowerShell을 열어 실행하세요.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\zero-doc-web.exe
```

기본 브라우저에 **서식 기반 문서 작성** 화면이 열립니다. 작업하는 동안 PowerShell 창은 열어 두세요. 다음부터는 마지막 명령만 실행하면 됩니다. 기본값은 **DOCX 저장**, **PDF 미리보기 생략**입니다.

### 학교 행사 예제로 원문과 서식 연결하기

학교 행사 예제는 **Codex 로그인이나 Word·한글 설치 없이** 실행할 수 있습니다.

1. **기준 서식 → 직접 선택**, **원문 입력 방식 → 파일**을 차례로 고릅니다.
2. `examples/school_event` 폴더에서 원문에는 `original.docx`, 기준 서식에는 `reference_form.docx`를 넣고 **문단 불러오기**를 누릅니다.
3. **기존 작업 계획 사용**에서 같은 폴더의 `plan.json`을 선택합니다. 어떤 문단이 어느 칸에 들어가는지 화면에서 확인할 수 있습니다.
4. **문서 생성 → 검토용 문서 내려받기**를 누르고 결과 DOCX를 엽니다.

내 문서로 작업할 때는 화면에서 문단과 입력 위치를 직접 연결하세요. 예제 계획은 예제 원문과 서식에 맞춰져 있습니다. 수동 연결 결과는 새 작업을 시작하거나 서버를 종료하기 전에 내려받으세요.

### 내 메모로 가정통신문 쓰기

로그인한 뒤 첫 화면의 **원문 내용**에 메모를 적으세요. **기본 서식 → 학교 가정통신문**을 고르고 **문서 만들기**를 누릅니다. 메모는 12,000자까지 입력할 수 있습니다.

자동 작성은 같은 문서 안에서도 구역에 맞춰 문체를 고릅니다. 가정통신문은 도입에서 활동 취지를 줄글로 설명하고, 표에는 일시·장소·준비물을 간결하게 적습니다. 보호자에게 부탁할 일은 정중한 문장으로 전합니다. 대외 공문에서는 수신 기관에 요청할 일을, 내부 보고서에서는 검토할 사항을 앞에 둡니다. 메모에 ‘다음 주’라고만 적었다면 초안에도 그대로 두고, 정확한 날짜는 확인할 사항으로 표시합니다. [프로젝트 윤문 스킬](.agents/skills/polish-official-korean/SKILL.md)

**자동 작성 시 입력 메모가 Codex로 전송되고 계정 사용량이 발생합니다.** 수동으로 원문 문단을 연결하는 작업은 PC 안에서 처리합니다. 자동 작성한 원문·초안·출력 파일은 사용자 홈의 `.zero-doc/jobs`에 보관되며 **저장된 작업**에서 다시 열 수 있습니다.

### HWP 저장과 PDF 미리보기

설치판과 무설치판에는 출력 패키지가 들어 있습니다. **소스에서 실행하는 경우에만** HWP 저장, PDF 출력, 이미지 첨부를 위해 다음 명령을 실행하세요.

```powershell
.\.venv\Scripts\python.exe -m pip install ".[render]"
.\.venv\Scripts\zero-doc.exe doctor --json
```

HWP 저장과 한글 PDF 출력에는 **Windows용 한글**, DOCX의 PDF 출력에는 **Windows용 Word**가 필요합니다. 진단 결과의 `missing_packages`는 빠진 Python 패키지이고, `detected`는 필요한 패키지와 프로그램을 찾았다는 뜻입니다.

### 명령줄에서 같은 예제 실행하기

```powershell
.\.venv\Scripts\zero-doc.exe pipeline examples/school_event/original.docx --template examples/school_event/reference_form.docx --plan examples/school_event/plan.json --output-dir my-first-result --json
```

`my-first-result`에 편집 문서(`result.docx`), 변경 내역(`changes.json`), 검사 결과(`validation.json`, `report.json`)가 생깁니다. 다시 실행할 때는 새 출력 폴더명을 사용하세요.

## 결과 검토

`needs_review`는 사람이 확인할 항목이 남았다는 뜻이고, `not_checked`는 해당 검사를 수행하지 않았다는 뜻입니다. 제출 전에는 원문과 결과를 나란히 열어 날짜·금액·인원·승인 조건을 대조하세요. 복잡한 병합 표나 긴 본문은 최종 출력에 쓸 한글이나 Word에서 표 잘림과 쪽 나눔을 확인하세요. [실제 출력 검수 기록](docs/qa/public-form-acceptance.md) · [보안 범위](SECURITY.md)

## 라이선스와 서식 출처

프로젝트 코드의 오픈소스 라이선스는 아직 지정하지 않았습니다. 기본 공문과 내부 보고서는 국가법령정보센터에서 제공하는 행정안전부 기안문 서식을 바탕으로 만들었습니다. [코드 이용 안내](LICENSE) · [서식 출처와 외부 라이브러리 고지](THIRD_PARTY_NOTICES.md)
