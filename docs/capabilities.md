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
