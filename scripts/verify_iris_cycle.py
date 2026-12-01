"""Replay a pinned IRIS attachment set through the real Hancom renderer."""
import argparse
import html
import json
from pathlib import Path
import pymupdf
from zero_doc.package import Package, sha
from zero_doc.proposal import prepare_proposal
from zero_doc.pipeline import run_pipeline
from zero_doc.webapp import typed_source


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def run(bundle, root, cycle):
    run_dir = root / cycle
    run_dir.mkdir()
    trace = {}
    try:
        manifest = json.loads((bundle/'manifest.json').read_text(encoding='utf-8'))
        assert sha(bundle/'announcement.html') == manifest['announcement_sha256']
        files = [x for a in manifest['attachments'] for x in [a, *a['members']]]
        for f in files:
            assert sha(bundle/f['file']) == f['sha256'], f['file']
        trace['intake'] = {'input': manifest['source_url'], 'output': [f['file'] for f in files]}
        template = root/'template.hwpx'
        conversion = json.loads((root/'conversion.json').read_text(encoding='utf-8'))
        assert conversion['source_sha256'] in {f['sha256'] for f in files}
        assert sha(template) == conversion['output_sha256']
        trace['conversion_snapshot'] = conversion
        materials = [next(bundle.glob('08_*.hwpx')), next(bundle.glob('01_*.pdf')), template]
        preparation = prepare_proposal(template, materials, bundle)
        save(run_dir/'preparation.json', preparation)
        trace['prepare'] = {'input': [sha(p) for p in materials], 'output': len(preparation['requirement_candidates'])}
        values = {22:'공공 연구과제 신청 절차 개선 연구 (작성 예시)',24:'Improving Public Research Application Procedures',
                  27:'행정연구실 (가상 기관)',44:'50,000,000',158:'신청자가 웹과 첨부 양식에 같은 정보를 반복 입력하는 구간을 조사한다.',
                  162:'입력 중복과 보완 요청의 원인을 확인하고 신청 단계별 개선안을 마련한다.',
                  170:'공개 공고와 서식을 대조하고 신청자와 담당자의 업무 순서를 기록한다.',
                  176:'같은 과제를 두 방식으로 모의 접수하여 소요 시간과 누락 항목을 비교한다.',
                  184:'연구지원 부서에서 재사용할 수 있는 접수 점검표와 서식 개정안을 제공한다.'}
        values.update({632:'35,000',716:'15,000'})
        source = run_dir/'source.docx'
        typed_source(source, '\n'.join(values.values()))
        nodes = {n['id']: n['text'] for n in preparation['template_nodes']}
        slots = [{'target_id': f'p-{n:04}', 'expected_text': nodes[f'p-{n:04}'],
                  'source_node_ids':[sid]} for n,sid in zip(values, Package(source).nodes, strict=True)]
        contract = preparation['contract']
        contract.update(reviewed=True, fields=[{'node_id': s['target_id'],'expected_text': s['expected_text']} for s in slots])
        plan = dict(schema_version='1', source_sha256=sha(source), template_sha256=sha(template), slots=slots)
        contract['budget_sums'] = [{'total':{'node_id':'p-0044'}, 'parts':[
            {'node_id':'p-0632','won_per_unit':1000},{'node_id':'p-0716','won_per_unit':1000}]}]
        contract['section_limits'] = [{'first':values[158], 'last':values[184], 'max_pages':2}]
        cover = {'op':'remove_guidance_table','target_id':'p-0001',
                 'expected_text':'\n'.join(nodes[f'p-{i:04}'] for i in range(2,14)),
                 'join_following_page':True,'reason':nodes['p-0008']}
        contract['guidance_removals'] = [cover]
        plan['hwpx_layout'] = [cover]
        from zero_doc.package import HP
        formulas = {}
        for key,(_,para,_,_) in Package(template).nodes.items():
            formula = para.find(f'./{{{HP}}}run/{{{HP}}}ctrl/{{{HP}}}fieldBegin/{{{HP}}}parameters/{{{HP}}}stringParam[@name="Formula"]')
            if formula is not None:
                formulas[key]=formula.text
        plan['formula_cells']=contract['formula_cells']=formulas
        from zero_doc.proposal import bind_rules
        candidate=next(r for r in preparation['requirement_candidates'] if r['sha256']==sha(template) and r['locator']=='p-0008')
        contract=bind_rules(template,contract,materials,{'guidance_removals':[candidate['id']]},'가상 사례 검증')
        trace['draft'] = {'input': values, 'output': plan}
        out = run_dir/'document'
        report = run_pipeline(source, plan, out, template, 'hancom', contract=contract)
        trace['generation'] = report
        assert report['checks']['integrity']=='pass'
        compliance=json.loads((out/'compliance.json').read_text(encoding='utf-8'))
        assert compliance['section_checks'][0]['status']=='pass'
        assert report['rendering']['checks']['pdf_reopen']=='pass', report['rendering']
        with pymupdf.open(out/'preview/document.pdf') as pdf:
            printed = ''.join(''.join(page.get_text().split()) for page in pdf)
            assert '연구기획과제지원신청서' in ''.join(pdf[0].get_text().split())
            assert ''.join(values[22].split()) in ''.join(pdf[0].get_text().split())
            assert ''.join(nodes['p-0008'].split()) not in printed
            budget = next(page.get_text() for page in pdf if '총액(M=K+L)' in page.get_text())
            assert budget.split('총액(M=K+L)')[1].count('50,000')>=2
        missing = [value for value in values.values() if ''.join(value.split()) not in printed]
        trace['printed'] = {'input': sha(out/'preview/document.pdf'), 'missing': missing}
        assert not missing, missing
        images = sorted((out/'preview').glob('page-*.png'))
        assert len(images)==report['rendering']['pages']
        markup = ''.join(f'<img alt="{i}쪽" src="{html.escape(p.relative_to(run_dir).as_posix())}">' for i,p in enumerate(images,1))
        (run_dir/'index.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>연구개발계획서 작성 예시</title><style>body{background:#e8eaec;font-family:sans-serif;margin:0}header{padding:1rem;background:white}img{display:block;width:min(96%,860px);margin:1rem auto;box-shadow:0 1px 5px #aaa}</style><header>연구개발계획서 · 가상 사례 부분 작성본　<a href="document/preview/document.pdf">PDF</a>　<a href="document/result.hwpx">한글 파일</a></header>'+markup+'</html>',encoding='utf-8')
        trace['viewer'] = {'input_pages': len(images), 'output': 'index.html'}
    finally:
        save(run_dir/'trace.json',trace)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cycle')
    parser.add_argument('--bundle',type=Path,default=Path('references/downloads/iris-024799'))
    parser.add_argument('--root',type=Path,default=Path('output/iris-review'))
    args=parser.parse_args()
    run(args.bundle,args.root,args.cycle)
