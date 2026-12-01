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

`render` 옵션은 olefile, psutil, PyMuPDF를 추가하고 Windows에서는 pywin32도 설치합니다. 각 패키지의 배포본에 해당 이용 조건이 들어 있습니다. PyMuPDF는 AGPLv3 또는 Artifex 상용 라이선스로 제공합니다. [PyMuPDF 라이선스](https://pymupdf.io/licensing)

한컴오피스 한글, Microsoft Word, Codex CLI와 글꼴은 사용자 환경에 설치된 사본을 사용합니다.
