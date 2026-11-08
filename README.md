# Korean Document Refiner — 초기 엔진

PRD 전체의 완성품이 아니라 Phase 0/1의 제한된 시작 구현입니다. 외부 LLM 호출, 원격 공개 및 배포는 없습니다.

## 실행

```powershell
cd kdoc
python -m pip install -e .
kdoc doctor --json
kdoc inspect input.docx --output inspection.json
kdoc apply input.docx --plan edits.json --dry-run --json
kdoc apply input.docx --plan edits.json --output output.docx
kdoc validate input.docx output.docx --plan edits.json --output validation.json
python -m unittest discover -s tests -v
```

계획 예시 (hash와 원문은 inspect 결과로 교체):

```json
{"schema_version":"1","source_sha256":"<64자리 hash>","mode":"readability","protected_node_ids":[],"operations":[{"op":"replace_text","target_id":"p-0001","expected_text":"학교 행사 계획","text":"학교 행사 운영 계획","reason":"표현 명확화"}]}
```

## 지원 범위

| 기능 | DOCX | HWPX | HWP |
|---|---|---|---|
| 본문 문단 분석·hash·locator | 제한 지원 | 제한 지원 | 미지원 |
| 최상위 단일 텍스트 run 교체 | 지원 | 실험적 | 미지원 |
| 무수정 저장의 항목별 bytes 보존 | 합성 사례 통과 | 합성 사례 통과 | 미검사 |
| 실제 프로그램 재열기 | 미검사 | 미검사 | 미검사 |
| 목록·스타일·표·그림 편집 | 미구현 | 미구현 | 미구현 |
| 페이지 렌더링·MCP·양식 분석 | 미구현 | 미구현 | 미구현 |

복합 문단·표 내부 문단은 편집 차단. 미지의 package part는 원본 bytes 보존. 수정한 XML part는 lxml 재직렬화하므로 바이트 동일성을 보장하지 않습니다. HWPX section 순서는 파일명 정렬이며 spine 기반 읽기 순서는 아직 미구현입니다. HWPX Preview는 원본 그대로여서 편집 후 오래된 내용이 표시될 수 있습니다.

기관 양식 자동 보호는 미구현입니다. 호출자가 protected_node_ids를 제공해야 합니다. 공유 스타일은 수정하지 않습니다. 암호화 ZIP·DOCTYPE·경로 탈출·중복 항목·대형 패키지는 거절합니다. 감지된 서명·편집 제한은 편집 차단하지만 모든 제한 형식을 식별한다고 보장하지 않습니다.

검증은 계획대로 문구가 바뀌었는지와 나머지 XML/part 보존을 대조합니다. 의미·배치·전체 참조·실제 프로그램 재열기는 not_checked이며 정상 결과도 needs_review입니다. validate에는 원래 계획이 필요합니다. 숫자·조건 의미 검사는 미구현입니다.

stdout은 JSON입니다 (argparse 사용법 오류는 stderr). exit 0은 선언 범위 실행 성공으로 needs_review도 포함합니다. 2 입력 오류, 3 미지원, 4 무결성·계획 충돌, 5 실행 실패입니다. 기존 출력은 덮어쓰지 않으며 같은 디렉터리 임시파일을 재파싱 후 hard link로 원자적으로 게시합니다. hard link 미지원 파일시스템은 실패합니다.

문서는 로컬에서 처리합니다. 호출 에이전트에 inspect 결과를 전달하면 본문이 클라우드 모델에 전달될 수 있습니다.

## 다음 단계

1. 실제 응용프로그램에서 생성한 비식별 fixture와 HWPX spine·manifest·ID 참조 검증.
2. 기관 보호 정책, run별 편집 및 실제 numbering과 직접 서식 typed operation.
3. 표·그림 크기 처리, renderer 재열기 및 시각 검사.
4. 공통 서비스 MCP, 부분 조회, compare와 template inspect.
5. HWP bridge 실증 및 오픈소스 라이선스 확정.

## 실제 공개 서식 입력 기능 (추가)

`fill-template`은 실제 DOCX 서식의 빈 문단/표 셀에 원문을 매핑합니다. 슬롯의 글꼴·문단 속성, 원본 표의 셀·병합 구조 및 고정 문구를 유지합니다. 한 슬롯에 여러 문단을 넣을 수도 있습니다. 참고 서식 hash, 원문 hash, expected_text, 중복·누락·보호 영역을 검사합니다.

```powershell
kdoc fill-template examples/real_school_form/original.docx --template references/downloads/syu_club_plan.docx --plan examples/real_school_form/plan_final.json --dry-run --json
kdoc fill-template examples/real_school_form/original.docx --template references/downloads/syu_club_plan.docx --plan examples/real_school_form/plan_final.json --output result.docx
kdoc validate-template examples/real_school_form/original.docx result.docx --template references/downloads/syu_club_plan.docx --plan examples/real_school_form/plan_final.json
```

실제 참고 서식 및 검증 결과: [점검 기록](examples/real_school_form/REVIEW.md), [자료 manifest](docs/source_manifest.json).
`table_layout`에서 지정한 표의 부동 배치 해제·행 최소 높이·표 앞 쪽나눔을 적용할 수 있습니다. 보호 문단의 XML은 유지하지만 상위 표 레이아웃은 이 명시적 계획에 따라 바뀝니다. 기관이 표의 높이까지 고정한 경우 해당 옵션을 사용하지 않아야 합니다. 빈 필수 항목은 계획의 required_node_ids로 지정합니다.

이 추가 기능은 DOCX 한정입니다. HWPX/HWP는 서식 입력 미지원. CLI renderer는 미구현이고 이번 실제 Word 검증은 Windows용 scripts/render_final_demo.py에서 수행했습니다. 개발용 fixture 생성은 python-docx, 렌더링은 pywin32·PyMuPDF가 필요하며 엔진 runtime 의존성에는 포함하지 않았습니다. PyMuPDF는 배포 시 별도 라이선스 검토가 필요합니다.
# 실제 공공기관 HWPX 양식 입력 추가

모듈별 TC와 두 차례 개선 기록: [docs/qa/README.md](docs/qa/README.md).
선택 설치 `pip install -e ".[render]"` 후 `kdoc render input.hwpx --backend hancom --output-dir preview --timeout 60 --json`을 사용할 수 있습니다.
Word는 DOCX, 한글은 HWPX를 처리합니다. 출력 폴더는 새 경로여야 합니다.
렌더링 성공과 페이지·의미 검증은 별도이며 자동 보고서는 해당 항목을 not_checked로 유지합니다.

`fill-template`에서 단순 DOCX 원문을 HWPX 문단/표 셀에 매핑할 수 있습니다.
혼합 서식 문단은 `run_texts`로 각 구간의 문구를 지정하며, 합친 문구는 원문과
완전히 같아야 합니다. 글꼴·강조·표 구조를 보존하고 서식 자체를 새로 만들지 않습니다.

경기지방중소벤처기업청 실제 추진계획 및 붙임 신청서로 테스트했습니다.
입력 원문, 결과, 기준 서식 경로와 발견·수정한 문제는
[검토 기록](examples/government_form/REVIEW.md)에 있습니다.
신청서 가상 입력 16문단과 추진계획 동일 내용 65문단의 보존 시험을 구분합니다.
범용 자동 재구성·배치 검증 기능은 아직 아닙니다.
