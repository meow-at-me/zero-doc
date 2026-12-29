# Third-party notices

## 패키지에 포함된 기안문 서식

행정안전부 「행정업무의 운영 및 혁신에 관한 규정 시행규칙」의 두 별지 서식을 법제처 국가법령정보센터에서 받았습니다. 법령정보의 이용 조건은 법제처의 정책에서 확인할 수 있습니다. [법적 효력 및 저작권](https://www.law.go.kr/LSW/legalCopyright.do?menuId=803&subMenuId=79)

| 서식 | 패키지에 포함된 파일 | 작성용 변경 |
|---|---|---|
| 별지 제1호서식 기안문 | `official_letter_original.hwp`, `official_letter_reference.docx` | 원본 HWP와 한글에서 변환한 DOCX입니다. 공문을 만들 때 안내와 예시를 빼고 본문과 시행정보 표를 배치합니다. [원본 다운로드](https://www.law.go.kr/LSW/flDownload.do?gubun=&flSeq=137303605&bylClsCd=110202) |
| 별지 제2호서식 기안문 | `simple_draft_original.hwp`, `simple_draft_reference.docx`, `simple_draft.docx` | 원본 HWP와 DOCX 변환본입니다. 내부 보고용 사본에는 결재표를 유지하고 제목과 본문을 넣을 자리를 만들었습니다. [원본 다운로드](https://www.law.go.kr/LSW/flDownload.do?gubun=&flSeq=137303609&bylClsCd=110202) |

설치 패키지의 `zero_doc/assets/public_form_source.json`에 원본·변환본의 SHA-256과 변경 내역이 들어 있습니다.

## 설치할 때 받는 라이브러리

기본 설치는 lxml과 Pydantic을 사용합니다. lxml에는 BSD 계열 조건이 적용되며 libxml2와 libxslt에는 각각의 고지가 있습니다. Pydantic은 MIT 라이선스로 제공합니다. [lxml 고지](https://lxml.de/copyright.html) · [Pydantic 라이선스](https://github.com/pydantic/pydantic/blob/main/LICENSE)

`render` 옵션은 olefile, psutil, pypdfium2와 Pillow를 추가하고 Windows에서는 pywin32도 설치합니다. PDF를 읽을 때는 [pypdfium2와 PDFium](https://pypi.org/project/pypdfium2/), 이미지를 읽고 저장할 때는 [Pillow](https://pillow.readthedocs.io/en/stable/about.html)를 사용합니다. PyMuPDF는 개발자가 테스트용 PDF를 만드는 데 쓰며 Windows 배포판에는 포함하지 않습니다.

한컴오피스 한글, Microsoft Word와 글꼴은 사용자 환경에 설치된 사본을 사용합니다. 소스에서 실행할 때는 사용자가 설치한 Codex를 사용합니다.

## Windows 설치판과 무설치판

두 버전은 CPython 3.14 임베디드 배포본과 기본·출력 패키지를 함께 제공합니다. Python의 고지는 설치 폴더의 `runtime/LICENSE.txt`에, 라이브러리별 고지는 `runtime/Lib/site-packages` 아래 각 패키지의 `*.dist-info` 폴더에 있습니다. PDFium 및 함께 제공되는 라이브러리의 고지는 `pypdfium2-*.dist-info/licenses`에 있습니다.

설치 프로그램은 [Inno Setup](https://jrsoftware.org/isinfo.php)으로 만듭니다. 빌드에 쓰는 라이브러리 버전과 SHA-256은 저장소의 `packaging/windows/requirements.txt`에 기록합니다.

Windows 두 버전에는 OpenAI의 [Codex 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0) Windows x64 실행 파일을 변경 없이 포함합니다. 해당 프로그램의 Apache 2.0 라이선스와 저작권 고지는 설치 폴더의 `runtime/zero_doc/bin/LICENSE`와 `runtime/zero_doc/bin/NOTICE`에 있습니다.
