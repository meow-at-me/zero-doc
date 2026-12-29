# Windows 설치판과 무설치판 만들기

빌드에는 Windows x64, Python 3.11 이상과 pip, Windows에 포함된 .NET Framework 4 계열 C# 컴파일러가 필요합니다. 저장소 루트에서 실행하세요.

```powershell
python packaging/windows/build.py
```

첫 빌드는 Python 임베디드 배포본, NuGet의 Tools.InnoSetup, PyPI의 Windows용 패키지, OpenAI의 Windows x64 Codex 실행 파일과 고지 문서를 받아 `build/windows/downloads`에 보관합니다. 이 파일들이 모두 있으면 다음 빌드는 인터넷 연결 없이도 가능합니다. 버전은 `pyproject.toml`에서 읽습니다.

| `dist`에 생성되는 파일 | 용도 |
|---|---|
| `zero-doc-<버전>-windows-x64-setup.exe` | 현재 사용자 계정에 설치하고 시작 메뉴에 등록합니다. |
| `zero-doc-<버전>-windows-x64-portable.zip` | 폴더 전체를 풀고 `zero-doc.exe`를 실행합니다. |
| 각 파일의 `.sha256` | `Get-FileHash -Algorithm SHA256`으로 얻은 값과 대조합니다. |

## 실행 구조

- 설치 기본 경로는 `%LOCALAPPDATA%\Programs\zero-doc`입니다. 사용자 홈의 `.zero-doc\jobs`는 설치 파일 목록에 들어가지 않습니다. 두 버전은 저장된 작업을 공유합니다.
- 실행 창은 전용 Python을 격리 모드로 시작합니다. 서버 주소와 임시 토큰은 프로세스 사이의 파이프로 받습니다. 창을 닫으면 서버가 진행 중인 작업을 마치고 임시 파일을 정리합니다. 이미 열려 있다면 새 서버를 띄우지 않고 기존 작업 화면을 엽니다.
- Python, 설치 도구, Codex와 패키지는 빌드 전에 SHA-256을 대조합니다. 버전을 바꿀 때는 `build.py`와 `requirements.txt`의 해시, Python 버전과 ABI, `pyproject.toml`의 의존성 범위를 함께 확인하세요. zero-doc 실행 창과 설치 파일에는 코드 서명이 없습니다.
- Codex 실행 파일은 `runtime/zero_doc/bin`에 둡니다. 시스템 PATH에 등록하거나 개발자의 설정·로그인 정보를 복사하지 않습니다. 실제 로그인을 요청한 경우에만 브라우저 인증을 시작합니다.
- 설치 파일을 외부에 배포하기 전에는 [외부 라이브러리 고지](../../THIRD_PARTY_NOTICES.md)와 [프로젝트 라이선스](../../LICENSE)를 확인하세요. PDFium과 Pillow의 고지는 각 패키지에 포함합니다. 빌드 명령은 파일을 게시하지 않습니다.

## 검증

빌드 도중 전용 Python으로 한글·Word 연동 모듈과 PDF 패키지를 불러온 뒤 가정통신문, 내부 보고서, 공문 DOCX를 만들고 다시 읽습니다. 별도의 임시 설정 폴더에서 Codex 버전을 확인합니다. 모델을 호출하거나 한글·Word를 실행하지 않습니다.

실제 설치본을 브라우저에서 시험하려면 [브라우저 테스트 환경](../../docs/qa/README.md)을 준비하고 저장소 루트에서 다음 명령을 실행하세요. 무설치판에서는 첫 줄을 압축을 푼 폴더의 `runtime` 경로로 바꾸세요.

```powershell
$env:ZERO_DOC_TEST_RUNTIME = "$env:LOCALAPPDATA\Programs\zero-doc\runtime"
$env:ZERO_DOC_TEST_ARTIFACTS = "$PWD\build\windows\web-check"
$env:PYTHONPATH = "$PWD\src"
python tests/browser_smoke.py
python tests/browser_account.py
```

첫 검사는 별도의 임시 작업 폴더를 사용합니다. 설치 상태 표시, 예제 DOCX 생성, 학교 행사 서식 채우기, 다운로드와 문서 재열기, 모바일 화면 너비, 서버 종료를 확인합니다. 두 번째 검사는 소스에서 모의 계정으로 로그인 대기·취소, 메모 유지, IRIS 연결과 로그아웃 확인을 시험합니다. 실제 시작 메뉴 실행과 제거는 별도 확인 대상입니다.
