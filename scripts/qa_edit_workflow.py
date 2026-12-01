"""Native recompile and browser recovery using an existing real model draft."""
from pathlib import Path
import shutil,json,threading,tempfile
from playwright.sync_api import sync_playwright,expect
from zero_doc.webapp import create_server

root=Path(__file__).resolve().parents[1]
destination=root/'examples/public_form/acceptance-edit-r2'
if destination.exists():raise SystemExit('Choose fresh output')
with tempfile.TemporaryDirectory() as folder:
    jobs=Path(folder)
    shutil.copytree(root/'examples/public_form/acceptance-pipeline-r1',jobs/'authored_original')
    server=create_server(workspace=jobs);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True);page=browser.new_page(viewport={'width':1440,'height':1000})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(server.origin+'/#'+server.token)
            page.locator('#result').wait_for(state='visible')
            page.locator('#edit-panel summary').click()
            page.locator('#draft-editor textarea').first.fill('수정 검수: 현장체험학습 안내')
            page.locator('#recompile').click()
            expect(page.locator('#report')).to_contain_text('user_edit',timeout=150000)
            assert server.state['report']['authoring']['calls']==0
            assert server.state['report']['output_review']['status']=='pass',server.state
            assert (server.output/'attachment.bin').is_file()
            assert (jobs/'authored_original/result.hwp').exists()
            page.reload();page.locator('#result').wait_for(state='visible')
            expect(page.locator('#draft-preview')).to_contain_text('수정 검수')
            assert page.locator('#job-history option').count()==2
            shutil.copytree(server.output,destination)
            page.screenshot(path=str(destination/'browser.png'),full_page=True)
            assert not errors,errors
            browser.close()
    finally:server.shutdown();server.server_close()
    reopened=create_server(workspace=jobs)
    assert reopened.state['report']['authoring']['calls']==0
    reopened.server_close()
print('PASS browser edit -> zero model calls -> native HWP/PDF -> text coverage -> refresh -> retained original -> restart recovery')
