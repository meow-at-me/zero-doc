"""Browser usability probes using previously generated real artifacts; no model call."""
import json
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from zero_doc.webapp import create_server

root=Path(__file__).resolve().parents[1]
output=root/'examples/public_form/usability-audit'
output.mkdir(exist_ok=True)
server=create_server();threading.Thread(target=server.serve_forever,daemon=True).start()
findings={}
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.goto(server.origin+'/#'+server.token)
        page.locator('#source-mode').select_option('file')
        page.locator('#quick-create').click()
        findings['file_auto_error']=page.locator('#status').inner_text()
        page.locator('#template-mode').select_option('custom')
        findings['irrelevant_image_input_visible']=page.locator('#figure-image').is_visible()
        page.locator('#template-mode').select_option('default')
        page.locator('#source-mode').select_option('text')
        page.locator('#source-text').fill('Draft to retain across refresh')
        source=root/'examples/public_form/acceptance-pipeline-r1'
        report=json.loads((source/'report.json').read_text(encoding='utf-8'))
        server.output=source
        server.state={'state':'complete','report':report,'artifacts':[f.relative_to(source).as_posix() for f in source.rglob('*') if f.is_file()]}
        page.evaluate('poll()')
        page.locator('#result').wait_for(state='visible')
        findings['draft_edit_controls']=page.locator('#draft-preview input, #draft-preview textarea, #draft-preview [contenteditable=true]').count()
        findings['download_buttons']=page.locator('#downloads button').all_text_contents()
        page.screenshot(path=str(output/'result-desktop.png'),full_page=True)
        page.reload()
        findings['memo_after_refresh']=page.locator('#source-text').input_value()
        findings['result_visible_after_refresh']=page.locator('#result').is_visible()
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(output/'entry-mobile.png'),full_page=True)
        findings['mobile_horizontal_overflow']=page.evaluate('document.documentElement.scrollWidth > innerWidth')
        browser.close()
finally:
    server.shutdown();server.server_close()
(output/'findings.json').write_text(json.dumps(findings,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(findings,ensure_ascii=False,indent=2))
