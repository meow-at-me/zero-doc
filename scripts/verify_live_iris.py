"""Live acceptance for the public IRIS/agent UI using a synthetic memo."""
import json
import argparse
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect
from zero_doc.webapp import create_server
from zero_doc.proposal import bind_rules
from zero_doc.submission import check_submission
import pymupdf


def main(scenario):
    base=Path('output/iris-review')
    prior=base/'cycle-10/document'
    contract=json.loads((prior/'contract.json').read_text(encoding='utf-8'))
    server=create_server(workspace=base/'live-jobs')
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            page=browser.new_page()
            page.goto(server.origin+'/#'+server.token)
            page.locator('a[href="/iris"]').click()
            page.fill('#query','연구기획과제')
            page.click('#search')
            expect(page.locator('#url')).to_have_value(__import__('re').compile('.*ancmId=024799.*'),timeout=60000)
            page.click('#collect')
            page.locator('#forms').wait_for(timeout=180000)
            page.click('#prepare')
            page.locator('#draft').wait_for(timeout=120000)
            if page.locator('#field-search').count():
                page.fill('#field-search','p-0022')
                page.click('#add-field')
                page.click('#review')
                assert json.loads(page.locator('#contract').input_value())['reviewed']
            prepared=json.loads(page.locator('#contract').input_value())
            # The native exporter can write new package metadata on every run.
            # Validate slots and bind rules against this run's actual template.
            template=next(Path(server.work.name).glob('iris_*/converted/*.hwpx'))
            contract['template_sha256']=prepared['template_sha256']
            contract['rule_sources']=[]
            from zero_doc.proposal import prepare_proposal
            candidate=next(c for c in prepare_proposal(template)['requirement_candidates'] if c['locator']=='p-0008' and '삭제' in c['quote'])
            contract=bind_rules(template,contract,[],{'guidance_removals':[candidate['id']]},'합성 메모 브라우저 검증')
            if not page.locator('#contract').is_visible():
                page.locator('#draft summary').click()
            page.fill('#contract',json.dumps(contract,ensure_ascii=False))
            case_facts=(base/'facts.txt').read_text(encoding='utf-8')
            total, salary, activity = {
                'baseline':('50,000,000','35,000','15,000'),
                'revised':('48,000,000','30,000','18,000'),
                'equal':('40,000,000','20,000','20,000'),
                'zero':('35,000,000','35,000','0')}[scenario]
            case_facts=case_facts.replace('50,000,000',total).replace('35,000\n',salary+'\n').replace('15,000',activity)
            page.fill('#facts',case_facts)
            page.click('#write')
            page.locator('#output').wait_for(timeout=240000)
            out=server.output
            assert out and json.loads((out/'report.json').read_text(encoding='utf-8'))['rendering']['pages']==10
            with page.expect_download() as doc:
                page.click('#doc')
            assert doc.value.suggested_filename=='result.hwpx'
            with pymupdf.open(out/'preview/document.pdf') as pdf:
                assert total in pdf[0].get_text()
                budget=next(p.get_text() for p in pdf if '총액(M=K+L)' in p.get_text())
                thousand=f'{int(total.replace(",",""))//1000:,}'
                assert budget.split('총액(M=K+L)')[1].count(thousand)>=2
            packet=out/'packet.json'
            data=json.loads((base/'agent-output/packet.json').read_text(encoding='utf-8'))
            data['web_values']['p-0044']=total
            packet.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
            submission=check_submission(out,packet)
            assert all(c['status']=='pass' for c in submission['checks'])
            (out/'submission-check.json').write_text(json.dumps(submission,indent=2,ensure_ascii=False),encoding='utf-8')
            page.goto((out/'index.html').resolve().as_uri())
            assert page.locator('main img').count()==10
            expect(page.locator('img').first).to_have_js_property('complete',True)
            (out/'acceptance.json').write_text(json.dumps({'scenario':scenario,'web_values':data['web_values'],
                'pdf_pages':10,'pdf_budget_total_thousands':thousand,'download':'result.hwpx',
                'input_slots':len(contract['fields']),'viewer_images':page.locator('main img').count()},ensure_ascii=False,indent=2),encoding='utf-8')
            print(out,flush=True)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--scenario',choices=['baseline','revised','equal','zero'],default='baseline')
    main(parser.parse_args().scenario)
