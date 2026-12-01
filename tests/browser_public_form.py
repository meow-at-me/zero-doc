"""Opt-in LIVE browser acceptance: sends the committed synthetic memo to Codex."""
import json
from pathlib import Path
import shutil
import threading
from playwright.sync_api import sync_playwright,expect
from zero_doc.webapp import create_server

ROOT=Path(__file__).resolve().parents[1]
server=create_server();threading.Thread(target=server.serve_forever,daemon=True).start()
destination=ROOT/'examples/public_form/acceptance-browser'
if destination.exists():raise SystemExit('Use a fresh browser acceptance destination.')
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1080})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(server.origin+'/#'+server.token)
        page.locator('#source-text').fill((ROOT/'examples/public_form/short_report.txt').read_text(encoding='utf-8'))
        page.locator('#writing-profile').select_option('official')
        page.locator('#default-form').select_option('public_report')
        page.locator('#output-format').select_option('hwp')
        page.locator('#quick-backend').select_option('hancom')
        page.locator('#quick-create').click()
        page.locator('#result').wait_for(state='visible',timeout=180000)
        report=json.loads(page.locator('#report').text_content())
        assert report['form']['id']=='public_report'
        assert report['authoring']['calls']==1
        assert report['rendering']['status']=='needs_review',report['rendering']
        expect(page.locator('#draft-preview')).to_contain_text('등록번호')
        expect(page.locator('#preview img')).to_have_js_property('complete',True)
        pages=report['rendering']['pages']
        if pages>1:
            page.locator('#preview-next').click()
            expect(page.locator('#preview-page')).to_have_text(f'2 / {pages} 쪽')
            expect(page.locator('#preview img')).to_have_js_property('complete',True)
        shutil.copytree(server.output,destination)
        for label,name in [('검토용 문서 내려받기','downloaded.hwp'),('result.docx 내려받기','downloaded.docx')]:
            with page.expect_download() as pending:
                page.get_by_role('button',name=label,exact=True).click()
            pending.value.save_as(destination/name)
        assert (destination/'downloaded.hwp').read_bytes()[:8]==bytes.fromhex('d0cf11e0a1b11ae1')
        assert (destination/'downloaded.docx').read_bytes().startswith(b'PK')
        page.screenshot(path=str(destination/'browser.png'),full_page=True)
        assert not errors,errors
        browser.close()
        print('PASS live browser -> public form -> real model -> DOCX/HWP -> Hancom PDF -> page navigation -> both downloads')
        print(json.dumps({'pages':pages,'authoring':report['authoring']},ensure_ascii=False))
finally:
    server.shutdown();server.server_close()
