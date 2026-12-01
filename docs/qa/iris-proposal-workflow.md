# IRIS 양식 기반 작성 고도화

아래는 2026-11-16 시점의 기록이다. 11월 18일에 실제 HWP 변환과 웹 작성을 연결했다. 현재 사용법과 검증 범위는 [IRIS 작성·검증 기록](iris-end-to-end.md)을 참고한다.

2026-11-16 구현·실행 기록. 기존 문서 생성 및 변환 기능에 추가한 CLI 경로이며 웹 화면에는 아직 연결하지 않았다.

## 실제 수집

[2026년도 제5차 과학기술분야 연구기획과제 공모](https://www.iris.go.kr/contents/retrieveBsnsAncmView.do?ancmId=024799&ancmPrg=)의 공고 HTML과 첨부 9건을 `references/downloads/iris-024799`에 내려받았다. `manifest.json`은 다운로드 URL, 원본 SHA-256, 수집 시각, ZIP 구성원의 SHA-256을 기록한다. 원본은 변경하지 않는다.

연구개발계획서 ZIP에는 PART1 표지(웹 입력), PART2 본문1(작성 서식), PART3 본문2(웹 입력)가 있다. 한 파일을 만들어 모든 제출 요구를 충족했다고 판단하면 안 된다. 공고문은 신청자의 온라인 입력·연구계획서 탑재 후 주관기관 확인·승인을 요구한다.

PART2 HWP의 HWPX 변환은 `unsafe_conversion_content`로 차단되었다. 변환기의 허용 범위를 벗어난 스크립트 스트림이 발견됐다는 의미이며 악성 파일이라는 판정은 아니다. 보안 검사를 완화하거나 다른 양식을 실제 양식으로 대체하지 않았다. 지원 가능한 HWPX 원본 확보 또는 해당 HWP 스트림 구조의 별도 검증이 필요하다.

`requirements-demo.json`은 실제 공고문·RFP에서 요구사항 후보 10건을 추출한 기록이다. HWP 3건은 미추출로 표시한다. 이 데모의 template_nodes는 기존 회귀시험 DOCX이므로 IRIS 제출용이 아니다.

## 추가한 단계

1. `collect-call`: 공개 IRIS 공고·첨부 수집. 공식 HTTPS 호스트와 리디렉션 제한, 용량·파일 형식 검증, ZIP 경로 이탈·암호화·심볼릭 링크 거부, 새 디렉터리로만 저장한다.
2. `prepare-proposal`: DOCX/HWPX 입력칸 목록과 PDF/DOCX/HWPX 자료의 요구사항 후보를 추출한다. 후보마다 원문 인용·위치·파일 해시를 남긴다. HWP와 텍스트 없는 PDF는 미처리로 보고한다.
3. 규칙 확정: 후보를 검토하여 `contract.fields`에 실제 입력칸을 지정한다. 기본값은 미승인이다. 기관 정보·실적·인력·예산 등 사실은 별도로 확보하고, 없는 값을 창작하지 않는다.
4. 기존 작성·매핑: 근거가 확보된 문단을 source DOCX에 작성하고 기존 TemplatePlan으로 입력칸에 매핑한다. 공고와 양식이 충돌하면 해소 전 진행하지 않는다.
5. `pipeline --contract`: 템플릿 해시, 입력 허용 영역, 필수값, 기본 문구 잔존, 글자 수, 선택값을 검사한다. 규칙 위반은 결과물 생성 전에 차단한다. 이 모드는 레이아웃 변경·색상 변경·안내문 삭제도 차단한다.
6. 원본 보존 검증·렌더링: 기존 exact-package 검증을 유지한다. 실제 PDF 렌더링 증거가 있을 때만 전체 쪽수 제한을 검사한다. 초과 결과는 검토용으로 보존하되 실패 상태를 반환한다.
7. 제출 전 검수: 공고 정정, 자격, 장별 분량, 서명·별첨, 웹 입력 일치, 기관 승인, 내용 및 시각 검수를 미확인 항목으로 남긴다. 자동으로 제출 가능 판정을 내리지 않는다.

## 실행

```powershell
zero-doc collect-call 'https://www.iris.go.kr/contents/retrieveBsnsAncmView.do?ancmId=024799&ancmPrg=' --output-dir references/downloads/new-call
zero-doc prepare-proposal template.hwpx --material announcement.hwpx --material rfp.pdf --output preparation.json
# preparation.json의 contract를 검토·수정해 별도 contract.json으로 저장
zero-doc pipeline source.docx --template template.hwpx --plan plan.json --contract contract.json --backend hancom --output-dir output/proposal-run
```

상위 출력 폴더는 존재해야 하고 출력 폴더·보고서 파일은 새 경로여야 한다. PDF 분석에는 render 선택 의존성의 PyMuPDF가 필요하다.

규칙 예시(해시·노드·기본 문구는 실제 양식 값으로 교체):

```json
{
  "schema_version": "1",
  "template_sha256": "실제 SHA-256 64자리",
  "reviewed": true,
  "fields": [
    {"node_id": "p-0012", "expected_text": "작성 안내 문구", "required": true, "max_chars": 1200}
  ],
  "whole_document_max_pages": null
}
```

글자 수는 공백·줄바꿈을 포함한 Python 문자열 길이다. `max_chars`는 공식 제한이 있을 때만 지정한다. 장별 제한을 전체 쪽수 제한으로 대체하지 않는다. 입력칸 밖은 기본적으로 보호한다. 규칙과 작성 계획을 함께 생성하는 모델이 임의로 `reviewed=true`를 설정하지 않도록 호출 측의 검토 단계가 필요하다. 이 플래그는 인증·전자결재가 아니다.

결과 폴더에 `contract.json`, `compliance.json`을 추가 보존한다. 기존 결과·변경 내역·무결성 보고서도 그대로 남는다.

## 남은 고도화

- 요구사항 추출은 키워드 후보 탐색이다. 표·각주·이미지와 문맥을 포함한 완전한 의미 분석은 아직 아니다. PDF에서 텍스트가 일부만 빠지는 경우도 사람이 확인해야 한다.
- HWP 변환 호환성은 스트림 구조 검증 및 회귀 샘플을 추가한 후 넓혀야 한다. 현 단계에서 해당 실제 HWP 제안서의 생성 성공을 주장하지 않는다.
- 규칙의 출처 증거는 preparation에 기록되지만 승인된 contract의 각 제한과 기계적으로 연결·검증되지는 않는다. 요구사항 ID와 검토 이력의 서명/버전 관리가 후속 과제다.
- 장별 페이지 계수, 금액 합계·인건비·일정 교차 검증, 별첨 완결성, OCR, 웹 입력 대조는 후속 검사기로 추가해야 한다.
- 사이트 검색 자동화·정정공고 추적·로그인 제출은 없다. 수집은 사용자가 정한 공개 IRIS 상세 URL을 입력받는다. 웹 UI와 기존 모델 작성 호출의 자동 연결도 후속 작업이다.
- 레이아웃을 반드시 조정해야 하는 양식은 현재 규칙 모드에서 차단된다. 향후 근거와 변경 범위를 명시한 제한적 예외 스키마를 별도로 설계한다.

## 검증 범위

추가 테스트는 미승인/오래된 규칙, 비허용 영역, 필수 매핑 누락, 글자 수 초과, 레이아웃 변경, 렌더링 없는 쪽수 판정, 결과 미발행, 외부 URL·ZIP 경로 이탈을 검사한다. 실제 다운로드 및 공고문 요구사항 추출은 로컬 수집 자료로 확인했다. 전체 단위 테스트 결과는 작업 완료 메시지에 기록한다.
