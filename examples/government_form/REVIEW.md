# 공공기관 실제 HWPX 서식 적용 검증

검토일: 2026-11-06. 이전 대학 양식은 이번 검증의 기준으로 사용하지 않았다.

## 기준 서식

경기지방중소벤처기업청의 2025년 「우리동네 1사-1시장 협력 프로젝트 2.0」 추진계획(안).
지방자치단체 문서가 아니라 중앙부처 지방청 문서다. 1~2쪽은 실제 추진계획, 3쪽은 참여 신청서다.

- 게시물: https://www.mss.go.kr/site/gyeonggi/ex/bbs/View.do?bcIdx=1056426&cbIdx=247
- HWPX: `../../references/downloads/mss_market_plan.hwpx`
- 기관이 제공한 PDF: `../../references/downloads/mss_market_plan.pdf`
- 외부 파일 및 파생 문서는 로컬 실험용으로만 보관하고 Git에서 제외했다. 변경·재배포 허락을 확인했다는 의미가 아니다.

## 실행 결과

1. `application_source.docx`: 직접 만든 가상 기관의 입력 문구 16개. 실제 개인정보가 아니다.
2. `application_result.hwpx`: 기준 양식의 3쪽 빈 셀과 선택 항목에 입력. 1~2쪽 공고 설명과 3쪽 고정 항목은 보존.
3. `application_result.pdf`: 한글 13.0.0.564로 실제 재열기·출력한 3쪽 PDF. 세 페이지 모두 시각 검토했다.
4. `plan_roundtrip_source.docx`: 기관 추진계획 65개 텍스트 문단을 기본 DOCX 서식으로 추출한 회귀검사용 입력. 새로운 사업계획이나 독립적인 사용자 원문이 아니다.
5. `plan_roundtrip_result.hwpx` / `.pdf`: 같은 내용을 원래 서식에 매핑한 보존성 검사. 3쪽 모두 기준 문서를 같은 환경에서 출력한 PNG와 일치했다. 다른 길이의 새 계획을 자동 배치하는 기능의 검증으로 해석하면 안 된다.

## 이상했던 점과 수정

- 표를 포함한 상위 HWPX 문단에 모든 셀 문구가 중복 집계됨: 가장 가까운 문단에 속한 텍스트만 추출하도록 수정. node ID 순서는 유지.
- 기존 엔진은 HWPX 양식 입력 자체를 거절함: 단순 DOCX 원문 → HWPX 텍스트 문단/표 셀 일대일 매핑을 추가.
- 빈 셀에는 텍스트 노드가 없음: 기존 run의 글꼴 참조를 그대로 사용해 텍스트 노드만 추가.
- 여러 run을 한 문구로 덮으면 굵은 글씨·글꼴 구간이 사라질 수 있음: `run_texts` 명시 매핑을 검증하고 기존 run 속성을 보존. 합친 문구가 원문과 다르면 거절.
- 변경 문단의 기존 linesegarray에는 옛 글자 위치가 남음: 변경 문단에서만 제거하여 한글이 다시 계산하도록 함.
- 실제 첫 PDF는 2장으로 출력됨: 원본 `settings.xml`의 `PrintMethod=4`가 두 쪽 모아찍기였음. 렌더링용 임시 복사본만 0으로 바꿔 PDF 3쪽으로 재출력. 결과 HWPX의 원래 인쇄 설정은 보존했으므로 직접 PDF 저장 시 모아찍기가 다시 적용될 수 있음.

## 검증과 한계

- CLI dry-run → apply → validate 통과. 원문 16개 문단 누락 없음.
- 계획된 XML 변경과 패키지 내용이 일치. 다른 패키지 part는 원본과 동일.
- 입력 결과의 1~2쪽 PNG는 기준 문서와 동일. 3쪽에서 이름·주소·이메일·횟수·금액·희망지역·서명란을 시각 확인; 보이는 잘림·겹침을 발견하지 못함.
- 정부 서식에 원래 포함된 기호식 목록·빈 문단·고정 안내문은 유지. 이번 기능이 실제 numbering 생성이나 제목 계층 개선을 구현했다는 뜻은 아님.
- 한글 실제 재열기는 성공했지만 전체 ID/참조 검증, 글꼴 대체 조사, 자동 의미 검증, 범용 넘침 탐지는 미구현. 전체 상태는 `needs_review` 유지.
- Preview 캐시 갱신 미지원. 탐색기 미리보기에는 원래 빈 양식이 보일 수 있음.
- 렌더러는 `scripts/render_hwpx_demo.py` 실험 스크립트다. CLI render 통합, timeout/동시실행 제어는 후속 개발 대상.

## 재현

PowerShell, 저장소 루트에서:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests -v
python -m zero_doc.cli fill-template examples/government_form/application_source.docx --template references/downloads/mss_market_plan.hwpx --plan examples/government_form/application_plan.json --dry-run --json
python -m zero_doc.cli fill-template examples/government_form/application_source.docx --template references/downloads/mss_market_plan.hwpx --plan examples/government_form/application_plan.json --output examples/government_form/application_new.hwpx --json
python -m zero_doc.cli validate-template examples/government_form/application_source.docx examples/government_form/application_new.hwpx --template references/downloads/mss_market_plan.hwpx --plan examples/government_form/application_plan.json --json
```

`scripts/demo_government.py`는 예제 입력과 계획을 생성한다. 기존 결과가 있으면 덮어쓰지 않고 중단한다. 개발용 생성/렌더링에는 python-docx, pywin32, PyMuPDF와 설치된 한글이 추가로 필요하다.
