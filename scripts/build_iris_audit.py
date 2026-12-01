"""Index real artifacts from the replay and full browser acceptance runs."""
from html import escape
import json
from pathlib import Path
from urllib.parse import quote


ROOT=Path('output/iris-review')


def link(path,title):
    if not path.is_file():
        return ''
    return f'<a href="{quote(path.relative_to(ROOT).as_posix())}">{escape(title)}</a>'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    findings={'cycle-1':'HWP 사본 변환과 실제 양식의 9개 값 인쇄 확인',
        'cycle-2':'지침의 위치·식별자 추가, PDF 판독 상태 보존',
        'cycle-3':'원·천원 환산 및 구간 쪽수 대조',
        'cycle-4':'한글 실행 실패로 페이지 확인 불가', 'cycle-4-retry':'동일 입력 재시도 후 PDF 확인',
        'cycle-5':'안내표 제거. 신청서 제목과 표가 분리됨',
        'cycle-6':'수집본 연결 확인. 제목과 표 분리 재현',
        'cycle-7':'구역 속성 보존 후 안내 페이지 제거. 첫 쪽 제목과 과제명 동시 확인',
        'cycle-8':'보호된 계산 필드 처리 전 중단', 'cycle-8-retry':'서식 run이 나뉜 계산 필드에서 중단',
        'cycle-9':'합산식 37개 표시값 갱신. PDF 총액 행의 연차·합계 확인',
        'cycle-10':'재수집본으로 재실행. 안내표 삭제 지침과 원문 인용 연결'}
    rows=[]
    for name,note in findings.items():
        p=ROOT/name
        trace=load(p/'trace.json')
        report=trace.get('generation',{})
        rows.append(f'<tr><td>{name}</td><td>{note}</td><td>{report.get("rendering",{}).get("pages","—")}</td><td>'+
            ' '.join([link(p/'trace.json','단계별 입출력'),link(p/'preparation.json','원문·규칙 후보'),link(p/'index.html','인쇄물')])+'</td></tr>')
    live=[]
    for p in sorted((ROOT/'live-jobs').glob('iris_*'),key=lambda x:x.stat().st_ctime):
        if not (p/'submission-check.json').exists():
            continue
        packet=load(p/'packet.json')
        pages=load(p/'report.json')['rendering']['pages']
        live.append(f'<tr><td>{len(live)+1}회</td><td>{escape(packet["web_values"]["p-0044"])}원</td><td>{pages}쪽</td><td>'+
            ' '.join(link(p/file,title) for file,title in [('intake.json','공고·변환'),('authoring.json','메모·배정'),('contract.json','규칙'),('changes.json','변경'),('compliance.json','검사'),('submission-check.json','제출 대조'),('index.html','출력물')])+'</td></tr>')
    body='<h1>IRIS 제안서 작성 검증</h1><p>공고 024799 · 가상 연구과제와 기관 자료</p><h2>공고 검색부터 다운로드까지</h2><table><tr><th>브라우저</th><th>신청액</th><th>PDF</th><th>실행 기록</th></tr>'+''.join(live)+'</table><h2>고정한 원본으로 결함 재현 및 개선</h2><table><tr><th>실행</th><th>확인 결과</th><th>쪽수</th><th>근거</th></tr>'+''.join(rows)+'</table>'
    body+='<h2>32개 항목 작성 시 요약문 배치</h2><p>표 밖에 들어간 요약문으로 목차가 밀렸다. 양식 안의 연구내용 셀로 옮긴 뒤 11쪽에서 10쪽으로 복구했고 32개 값을 PDF에서 대조했다. '+link(ROOT/'example/index.html','수정 전')+' '+link(ROOT/'sample-proposal/index.html','최종 출력물')+'</p>'
    (ROOT/'iterations.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>IRIS 작성 검증</title><style>body{font:16px/1.65 system-ui;color:#18283a;max-width:76rem;margin:auto;padding:2rem}table{border-collapse:collapse;width:100%}th,td{padding:.6rem;text-align:left;border-bottom:1px solid #bbc8cd}th{background:#ecf2f5}a{margin-right:.6rem;color:#134d79}</style>'+body+'</html>',encoding='utf-8')


if __name__=='__main__':
    main()
