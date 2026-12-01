"""Check the public custom-template UI against a completed proposal replay."""
import argparse
import json
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect
from zero_doc.webapp import create_server


def verify(cycle):
    server = create_server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.goto(server.origin+'/#'+server.token)
            page.select_option('#template-mode','custom')
            page.select_option('#source-mode','file')
            page.set_input_files('#source',cycle/'source.docx')
            page.set_input_files('#template',cycle.parent/'template.hwpx')
            page.click('#inspect')
            page.locator('#workspace').wait_for()
            page.set_input_files('#proposal-contract',cycle/'document/contract.json')
            page.set_input_files('#plan',cycle/'document/plan.json')
            expect(page.locator('#coverage')).to_contain_text('11 / 11')
            page.select_option('#backend','hancom')
            page.click('#run')
            page.locator('#result').wait_for(timeout=160000)
            report = json.loads(page.locator('#report').text_content())
            assert report['reports']['compliance']=='compliance.json'
            assert report['rendering']['pages']==10,report['rendering']
            expect(page.locator('#preview img')).to_have_js_property('complete',True)
            with page.expect_download() as download:
                page.get_by_role('button',name='검토용 문서 내려받기').click()
            assert download.value.suggested_filename=='result.hwpx'
            page.click('#preview-next')
            expect(page.locator('#preview-page')).to_contain_text('2 / 10')
            (cycle/'browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cycle',type=Path)
    verify(parser.parse_args().cycle)
