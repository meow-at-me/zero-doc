# CLI / environment TC와 두 차례 개선

검사일: 2026-11-06. 테스트 입력은 임시 ZIP 또는 mock이며 실제 사용자 문서를 로그에 쓰지 않는다.
두 모듈은 같은 프로세스 경계에서 쓰이지만, CLI 입출력과 수동 backend 탐지를 각각 검사했다.

## 1차: 입력 계약·부분 조회·탐지 정확성

| TC | 입력 | 기대 출력 | 개선 전 실제 결과 | 수정 후 |
| --- | --- | --- | --- | --- |
| CLI-01 | `apply --json` (필수 인수 없음) | exit 2, stdout JSON `invalid_arguments` | argparse가 stderr 텍스트로 종료, stdout 비어 있음 | 통과 |
| CLI-02 | 4문단 DOCX, `inspect --offset 1 --limit 2 --json` | p-0002/0003만 반환, total_nodes=4, has_more=true | 옵션 미지원 exit 2 | 통과 |
| ENV-01 | 설치 경로에 WINWORD.EXE라는 **디렉터리** | executable=null, automation=not_checked | 디렉터리를 실행 파일로 오탐 | 통과 |
| ENV-02 | `Microsoft Office/Office16/WINWORD.EXE` 파일 | 해당 경로 발견, 실행 여부는 not_checked | Click-to-Run 경로만 찾아 미탐 | 통과 |

1차 신규 4 TC: 개선 전 3 fail + 1 error → 개선 후 4 pass.

수정: parser 오류를 공통 JSON 경계로 이동. inspect는 기본 100개, 최대 1000개이며
`--node-id` 반복 지정 / offset / limit을 지원. 실제 파일만 backend 후보로 인정하고
전통 Office 설치 경로를 추가했다. 실행 파일 발견을 실제 COM 재열기 성공으로 표시하지 않는다.

## 2차: 실패 시 산출물·부작용·환경 오류

| TC | 입력 | 기대 출력 | 개선 전 실제 결과 | 수정 후 |
| --- | --- | --- | --- | --- |
| CLI-03 | JSON 직렬화 불가 서비스 반환값 + `--output report.json` | exit 5, 결과/임시 파일 없음 | 일부 JSON이 파일에 남음 | 통과 |
| CLI-04 | 기존 report.json을 output으로 지정 | exit 2, 서비스 호출 0회, 원래 파일 보존 | 서비스가 먼저 실행됨 | 통과 |
| CLI-05 | `render ... --timeout nan` | 실행 전 exit 2, invalid_arguments | 서비스 import/실행 오류 exit 5 | 통과 |
| ENV-03 | 설치 경로 탐색이 PermissionError 발생 | 탐지를 계속하고 discovery_warnings, automation=not_checked | doctor 전체가 예외로 중단 | 통과 |

2차 신규 4 TC: 개선 전 3 fail + 1 error → 개선 후 기존 포함 8 pass.

수정: JSON은 먼저 직렬화한 뒤 임시 파일을 배타적으로 게시하며 실패 시 정리한다.
보고서 경로는 서비스 실행 전에 존재 여부를 확인하고 publication 시 경합도 차단한다.
timeout은 finite, 0 초과, 3600 초 이하만 허용한다. 디렉터리별 탐지 실패는 경고로 분리한다.

## 통합 경계 추가 검사

- renderer에 source/output_dir/backend/timeout이 정확히 전달되고 stdout은 JSON만 출력되는지 mock으로 검사.
- needs_review는 exit 0, failed는 exit 4임을 검사.
- 한글 JSON의 stdout/보고서 내용 일치 검사.
- 기본 inspect 101문단 중 100개 제한과 node ID 직접 선택 검사.

기능별 함수 `build_parser`, `inspect_selection`, `run`, `write_report`로 책임을 구분했다.
현재 규모에서는 함수마다 별도 파일을 만들지 않았다. renderer는 parent 작업의 별도 서비스로
위임하며 이 문서의 mock 테스트는 실제 Word/한글 실행 성공을 주장하지 않는다.

실행:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests -p 'test_cli_audit.py' -v
python -m unittest discover -s tests -p 'test_environment_audit.py' -v
```

지원 한계: inspect 출력량만 제한하며 전체 ZIP/XML 파싱 메모리 사용량을 줄이는 streaming은 아니다.
doctor는 수동 경로 탐지이며 COM 등록·동작·글꼴·프로그램 라이선스를 검증하지 않는다.
`--help`는 argparse의 일반 도움말이고 JSON 응답은 명령 실행 및 오류에 적용한다.
