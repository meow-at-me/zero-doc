# IRIS 연구개발계획서 작성과 검증

2026-11-18 기준. 로컬 문서 작업 화면에서 **IRIS 공고로 연구개발계획서 작성**을 연다. 검색 결과에서 공고를 선택하고 첨부파일을 수집한다. 본문 작성 양식을 고르면 입력칸과 지침을 확인할 수 있다. 입력칸과 제한을 검토하고 근거 메모를 넣으면, 에이전트가 원문 인용과 함께 값을 배정한다. 웹 화면은 편집 파일과 PDF를 제공한다. 저장된 작업 폴더에는 HTML 뷰어도 있다.

| 단계 | 입력 | 출력과 대조 기준 |
|---|---|---|
| 찾기·수집 | 공고명, 접수 상태, IRIS 상세 URL | 공고 HTML, 첨부 원본, 압축 구성원, SHA-256. 공고에 기재된 바이트 수와 수신 크기를 대조한다. |
| 변경 확인 | 동일 공고의 이전·신규 수집본 | HTML 변경 여부와 달라진 첨부 목록. 별도 번호로 게시한 정정공고는 별도 검색 대상이다. |
| 양식 준비 | PART2 HWP | 작업 사본의 스크립트 저장소 제거, 기존 보호 검사, 한글 변환·재개방, 텍스트 대조, HWPX 생성. 보호나 서명이 있는 문서는 기존 제한을 적용한다. |
| 지침 검토 | 공고문·RFP·양식·규정 | 파일 해시, PDF 쪽 또는 문단, 원문 인용과 후보 ID. 웹 입력용 HWP의 미리보기 텍스트에는 부분 추출 표시. 문자가 없는 PDF 쪽은 로컬 Tesseract와 한국어·영어 데이터가 있으면 OCR을 시도한다. 추출할 수 없으면 미확인으로 남긴다. |
| 규칙 확정 | 후보 ID, 허용 문단과 기본 문구, 검토자 | 양식 해시에 고정한 규칙. 근거를 연결한 규칙 그룹의 내용이 변하면 다시 검토한다. 일반 지침과 해당 공고의 예외를 적용할 순서는 검토자가 결정한다. |
| 작성 | 확인된 입력칸, 신청자 메모 | 모델이 선택한 값과 메모 원문. 필수값이 없으면 질문을 반환한다. 배정한 값이 인용문에 있고 인용문이 메모에 있는지 검사한다. |
| 편집 | 작성 값, 원본 양식, 규칙 | 계획·편집 파일·변경 내역. 원본에 있는 특정 안내표 삭제와 특정 계산식의 결과 갱신은 명시한 규칙으로만 허용한다. |
| 수치·페이지 | 금액 단위와 합산 관계, 장의 시작·종료 문구, 렌더링 PDF | 원 단위 환산 합계, 계산 필드 표시값, 구간별 실측 쪽수. 중복되는 경계·OCR 판독 불가·미렌더링은 미확인으로 남는다. |
| 제출 대조 | 검토용 파일, 사용자가 제공한 웹 입력값·첨부 목록·일정 | 텍스트 일치, 첨부 존재·크기·해시, ISO 날짜 순서, 수동 확인 사항. 기관 승인은 IRIS에서 처리한다. |
| 열람 | 한글에서 출력한 PDF·쪽별 이미지 | 실제 인쇄 페이지를 담은 HTML, PDF 및 편집 파일 다운로드. HTML은 같은 폴더의 preview 디렉터리를 사용한다. |

공개 공고 검색과 수집은 로그인 없이 실행한다. 에이전트 작성 버튼을 누르면 입력 메모와 해당 양식의 항목 정보가 Codex로 전송된다. 제출·서명·기관 승인 권한은 사용하지 않는다. 검토자 이름은 기록용이며 전자서명 인증은 제공하지 않는다.

## CLI

```powershell
zero-doc search-calls 연구기획과제
zero-doc collect-call $callUrl --output-dir references/downloads/new-snapshot
zero-doc compare-calls references/downloads/previous-snapshot references/downloads/new-snapshot
zero-doc convert-form $part2Hwp --destination template.hwpx --output conversion.json
zero-doc prepare-proposal template.hwpx --bundle references/downloads/new-snapshot --output preparation.json
zero-doc bind-rules template.hwpx --contract reviewed.json --bindings bindings.json --material $announcement --reviewer 조사담당 --output contract.json
zero-doc write-proposal template.hwpx --facts facts.txt --contract contract.json --backend hancom --output-dir output/new-proposal
zero-doc check-submission output/new-proposal --packet packet.json
```

bindings.json의 키는 규칙 그룹, 값은 해당 그룹의 근거 후보 ID 목록이다. 작성할 입력칸, 숫자 단위, 장의 범위는 해당 공고에 맞춰 지정한다. 이미 원문 DOCX와 매핑 계획이 있으면 기존 pipeline 명령과 --contract 옵션을 사용할 수 있다.

packet.json의 web_values에는 양식 문단 ID와 웹 값, attachments에는 별첨명과 packet.json 기준 상대경로, required_attachments에는 필수 별첨명, timeline에는 날짜 문단 ID를 시간순으로 적는다. 첨부 존재 검사는 서명이나 기재 내용의 적정성을 판정하지 않는다.

## 실제 검증

기준 자료는 [IRIS 공고 024799](https://www.iris.go.kr/contents/retrieveBsnsAncmView.do?ancmId=024799)이다. 시험용 과제와 기관은 가상이다. 서명·개인 식별번호는 제공하지 않았다. 쪽수·금액 검사는 예시 계약에 설정한 값이고 이 공고의 공식 제한으로 해석하지 않는다.

로컬 검수에서 만든 회차별 입력·출력 및 인쇄물은 `output/iris-review/iterations.html`에서 연다. 실제 네트워크·모델·한글까지 연결하는 브라우저 검증은 scripts/verify_live_iris.py, 저장한 수집본을 재생하는 검증은 scripts/verify_iris_cycle.py에서 실행한다. PDF의 문구와 금액을 직접 읽어 화면의 성공 표시와 별도로 확인한다.
