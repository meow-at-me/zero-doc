"""Live Codex + Word acceptance; explicitly run to send synthetic memo to Codex."""
import json
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect
from zero_doc.webapp import create_server

root=Path(__file__).resolve().parents[1]
server=create_server();threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(server.origin+'/#'+server.token)
        page.wait_for_load_state('networkidle')
        source=(root/'examples/parent_notice/source.txt').read_text(encoding='utf-8')
        page.locator('#source-text').fill(source)
        page.locator('#output-format').select_option('docx')
        page.locator('#quick-backend').select_option('word')
        page.locator('#quick-create').click()
        page.locator('#result').wait_for(state='visible',timeout=180000)
        report=json.loads(page.locator('#report').text_content())
        assert report['authoring']['calls']==1
        assert report['draft']['needs_input']
        assert '도시락' in page.locator('#draft-preview').inner_text()
        assert '학부모들아' not in page.locator('#draft-preview').inner_text()
        assert report['rendering']['status']!='failed',report['rendering']
        page.locator('#preview img').wait_for(state='visible',timeout=10000)
        expect(page.locator('#preview img')).to_have_js_property('complete',True)
        folder=root/'examples/parent_notice/automatic';folder.mkdir(exist_ok=True)
        for label,name in [('검토용 문서 내려받기','result.docx'),('PDF 내려받기','result.pdf')]:
            with page.expect_download() as pending:
                page.locator('#downloads button').filter(has_text=label).click()
            pending.value.save_as(folder/name)
        (folder/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        page.screenshot(path=str(folder/'browser.png'),full_page=True)
        assert not errors,errors
        print('PASS live browser -> Codex -> authored DOCX -> Word PDF -> preview/download')
        print(json.dumps(report['authoring']))
        browser.close()
finally:
    server.shutdown();server.server_close()
