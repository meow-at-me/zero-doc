# 정부지원 사업계획서 호환성 검사 — 2026-11-06

결론: **부분 입력 가능, 제출본 자동 완성은 실패**.

## 후속 수정: 페이지 넘침 해결

`layout_final.hwpx` / `layout_final.pdf`가 페이지 배치 수정 결과다.
명시적 계획 `layout_final_plan.json`으로 여분의 빈 본문 문단 25개만 제거했다.
첫 실험에서는 29개를 제거했으나 소제목 앞 간격을 유지하도록 4개를 되살려 다시 출력했다.
결과는 **13쪽 → 10쪽**이며 빈 쪽, 매출표 일부만 넘어간 쪽, 인력표 마지막 빈 행만
넘어간 쪽이 해소되었다. 본문·글자 크기·표 행열·강제 쪽나눔은 변경하지 않았다.

- 비어 있지 않은 XML 문단 텍스트가 수정 전과 모두 동일.
- PDF 추출 텍스트도 공백을 제외하면 수정 전과 동일.
- 영향 없는 7쪽은 수정 전 해당 페이지와 PNG가 동일.
- 변경된 구간을 한글 13.0.0.564 출력으로 확인; 매출표와 인력표가 각 페이지 안에 들어옴.
- 27개 회귀 테스트 통과. `remove_empty_paragraph`는 단순한 최상위 빈 문단에만 허용.
  보호·필수·입력 대상, 표·개체 포함 문단, 강제 쪽나눔 문단 삭제는 거절한다.
- 삭제 후 바뀐 결과 node ID도 매핑 보고서에 반영한다.

이는 이 예제의 넘침을 해결한 명시적 편집 계획이며 범용 자동 페이지 최적화는 아니다.
파란 예시 글씨·안내문·미입력 요약란은 남아 있어 제출본 전체 판정은 여전히 실패다.
아래의 13쪽 실패 기록은 수정 전 `result.pdf`에 대한 기록으로 보존한다.

재현: `python scripts/fix_grant_layout.py`, 이후 `python scripts/render_grant_layout.py`.
기존 결과는 덮어쓰지 않으므로 재실행 시 새 출력 경로를 사용해야 한다.

중소벤처기업부의 실제 「2026년 지역 첨단제조 스타트업 스케일업」 사업계획서로 검사했다.
정부 지원사업 사업계획서이며, 국가연구개발사업의 IRIS 연구개발계획서까지 검사한 것은 아니다.

- 공식 공고: https://www.mss.go.kr/site/smba/ex/bbs/View.do?bcIdx=1069575&cbIdx=310
- 기준 HWPX: `../../references/downloads/mss_startup_application.hwpx`
- 기관 제공 PDF: `../../references/downloads/mss_startup_application.pdf`
- 가상 입력 원문: `source.docx`
- 부분 입력 결과: `result.hwpx`, `result.pdf` — 제출용 아님
- 전체 페이지 축소 보기: `overview.png`

## 검사 결과

| 항목 | 결과 |
| --- | --- |
| 기업 정보·개발계획·일정·사업비 구성·인원 | 36개 텍스트 칸 입력 성공 |
| 원문 텍스트·패키지 보존 | 적용 계획과 저장 결과 일치 |
| 한글 실제 재열기 | 기준/결과 모두 성공, 한글 13.0.0.564 |
| 요약란 6곳 | 중첩 표가 들어 있어 기존 편집 정책으로 차단; blocked_slots.json에 요청 문구 보존 |
| 예산 상세 산출근거 | fwSpace 등 인라인 개체가 있어 unsupported_slot로 거절 |
| 페이지 배치 | 실패: 기준 10쪽 → 결과 13쪽. 6쪽 공백, 8쪽 매출표 일부, 12쪽 빈 표 행이 따로 넘어감 |
| 제출 지침 준수 | 실패: 안내문·목차·미입력 예시가 남고 일부 입력 문구는 파란 서식 상속 |
| 전체 상태 | failed — 제출본으로 사용하면 안 됨 |

일반 단순 슬롯 입력 능력을 시험하기 위한 부분 작성이다. 완전한 신청서를 작성하려는
데이터가 아니므로 남은 예시 문구를 가상 기업의 실적·경력으로 해석하면 안 된다.
자금조달·실적·자격 요건·증빙 진위는 검증하지 않았다.

## 발견하고 수정한 엔진 문제

HWPX 텍스트에 `<fwSpace/>` 또는 `<lineBreak/>`가 들어 있으면 그 뒤의 문구가
inspect 출력에서 빠졌다. 예산의 `부품 구입(수량×단가)` 같은 핵심 내용이 누락될 수 있어
인라인 공백·줄바꿈과 tail 텍스트를 읽도록 수정하고 회귀 테스트를 추가했다.
편집은 계속 차단한다. 분석 개선이 복합 셀 편집 지원을 뜻하지 않는다.

## 추가 개발이 필요한 부분

1. 작성 안내가 들어간 중첩 표를 입력 슬롯과 구분하고 지침에 맞게 제거/교체.
2. 파란 예시 글꼴을 검정 본문 스타일로 명시적으로 바꾸되 공유 스타일은 보존.
3. 줄바꿈 증가와 원래 빈 문단·강제 쪽나눔의 상호작용, 표 행 분할 조정.
4. 목차·안내문·미입력 필수항목·예시 데이터 잔존 검사.
5. 예산 단위·합계의 일관성 검사. 이 양식은 `(단위: 만원)`과 `총사업비(원)`이 함께
   표시되어 있으므로 임의로 단위를 정정하지 않고 확인 사항으로 남긴다.

## 재현

```powershell
$env:PYTHONPATH='src'
python -m zero_doc.cli fill-template examples/grant_application/source.docx --template references/downloads/mss_startup_application.hwpx --plan examples/grant_application/plan.json --dry-run --json
python -m zero_doc.cli validate-template examples/grant_application/source.docx examples/grant_application/result.hwpx --template references/downloads/mss_startup_application.hwpx --plan examples/grant_application/plan.json --json
python -m unittest discover -s tests -v
```

CLI의 needs_review는 XML 범위 결과다. 실제 페이지 및 제출 지침을 검토한 최종 결과는
`reviewed_validation.json`의 failed다. 외부 서식·파생 파일은 Git에서 제외하고 로컬에만 보관한다.
