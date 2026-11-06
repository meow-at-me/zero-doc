# Phase 0 실험 기록 — 2026-11-06

- Windows 10.0.26200, Python 3.11.5, lxml 6.1.2, Pydantic 2.13.4.
- PATH에서 winword/Hwp/soffice 없음. Word.Application 및 HWPFrame.HwpObject COM 등록 조회 결과 없음. 모든 설치 위치를 조사한 것은 아님.
- C:/Windows/Fonts에서 malgun.ttf, malgunbd.ttf, malgunsl.ttf 확인. 폰트 파일 미포함.
- unittest 2개 테스트 통과. matrix 안에서 DOCX XML 6개/HWPX XML 6개로 무수정 part bytes 보존, 텍스트 편집, 계획 검증, stale plan, 보호 영역, format_only 거절 검사.
- fixture는 테스트 중 임시 생성하는 최소 XML 패키지이며 완전한 응용프로그램 적합성 fixture가 아님. 실제 재열기·렌더링·OWPML/OOXML 전체 schema 적합성은 미검사.
- Phase 0 실제 재열기 완료 기준과 Phase 1 전체 요구는 미달성.

공식 구조 자료 확인:
- https://tech.hancom.com/hwpxformat/ — section/header/manifest/preview 구조. 문서 bytes 재배포 없음.
- https://learn.microsoft.com/en-us/office/open-xml/word/structure-of-a-wordprocessingml-document — p/r/t 구조.

## 후속 확인
초기 PATH/COM 조회 결론을 정정합니다. Word 16.0과 한글 2024 실행 파일이 실제 설치되어 있습니다. Word는 Python COM으로 DOCX 실제 재열기·PDF 출력에 성공했습니다. 한글은 실행 파일 발견만 확인했고 변환·재열기 실증은 아직 없습니다. doctor 탐지를 보완했습니다. DOCX 실제 양식 입력·페이지 검증 내용은 examples/real_school_form/REVIEW.md를 참조하세요.

## 공공기관 HWPX 서식 실증 — 2026-11-06 추가

위 한글 미실증 상태를 갱신한다. 경기지방중소벤처기업청 실제 추진계획 HWPX와
입력 결과를 한글 COM 13.0.0.564로 열고 PDF 출력했다.

| 기능 | 현재 범위 |
| --- | --- |
| DOCX → HWPX 서식 입력 | 일반 본문 문단을 HWPX 문단/표 셀에 일대일 매핑 |
| 혼합 글꼴·강조 | 명시적 run_texts를 검증해 기존 run 속성 보존 |
| 빈 셀 | 기존 run의 글꼴 참조 사용, 텍스트만 추가 |
| 보호 | 지정 문단과 그 하위 셀의 편집 거절 |
| 한글 실제 재열기 | 기준/결과 3개 파일 성공 |
| 한글 PDF | 실험 스크립트로 출력; CLI render는 여전히 미구현 |
| 페이지 검토 | 이번 결과 3쪽 시각 확인; 일반 자동 배치 검증 미지원 |
| 새 계획 자동 재구성 | 미구현; 본문 테스트는 같은 내용의 서식 복원 |
| HWP 변환 | 미구현 |

HWPX의 모아찍기 설정 때문에 첫 출력이 2장이 되었고, 임시 렌더링 복사본에서만
PrintMethod를 0으로 바꾸어 3쪽으로 재검증했다. 출력 HWPX 원본 설정은 보존한다.
외부 참조·전체 schema·글꼴 대체 확인은 미완료라 전체 상태는 needs_review다.
상세: `examples/government_form/REVIEW.md`.
