"""Create the fuller civilian sample from the reviewed IRIS replay."""
import json
from pathlib import Path
from zero_doc.package import Package
from zero_doc.proposal_author import write_proposal


def main():
    root=Path('output/iris-review')
    template=root/'template.hwpx'
    previous=root/'cycle-10'
    facts=json.loads((previous/'trace.json').read_text(encoding='utf-8'))['draft']['input']
    contract=json.loads((previous/'document/contract.json').read_text(encoding='utf-8'))
    title=facts['22']
    organization=facts['27']
    dates='2027.01.01 ~ 2027.06.30 (6개월)'
    additions={31:'김예시 (가상)',33:'책임연구원',47:dates,52:'1',54:'0',56:'1',
               84:'과제명 : '+title,116:'국문 : '+title,117:'영문 : '+facts['24'],
               120:organization,123:'김예시 (가상)',126:dates,128:'50,000 (천원)',
               130:'연구내용 · 공개 공고의 중복 입력 항목을 조사하고 모의 접수에서 개선 전후의 작성 시간과 보완 요청을 비교한다.',
               163:'측정 지표는 신청서 한 건당 작성 시간, 반복 입력 건수, 보완 요청 건수로 정한다.',
               177:'1~2월에는 서식과 접수 절차를 조사하고, 3~4월에는 신청자와 담당자가 모의 접수를 진행한다. 5~6월에는 결과 검증과 점검표 수정을 마친다.',
               185:'산출물은 중복 입력 목록, 신청자용 접수 점검표, 기관 담당자용 개정 서식안이다.',
               248:'김예시 (가상)',448:'김예시 (가상)',449:organization,450:'책임연구원'}
    nodes={n['id']:n['text'] for n in Package(template).inspect()['nodes']}
    for number,value in additions.items():
        key=f'p-{number:04}'
        contract['fields'].append({'node_id':key,'expected_text':nodes[key]})
        facts[str(number)]=value
    memo='\n'.join(f'p-{int(n):04} = {value}' for n,value in facts.items())
    out=root/'sample-proposal'
    result=write_proposal(template,contract,memo,out,'hancom')
    if result['status']=='needs_input':
        raise RuntimeError(result)
    import pymupdf
    with pymupdf.open(out/'preview/document.pdf') as pdf:
        printed=''.join(''.join(p.get_text().split()) for p in pdf)
        missing=[n for n,v in facts.items() if ''.join(v.split()) not in printed]
        assert not missing,missing
        print(len(pdf),len(facts),out)


if __name__=='__main__':
    main()
