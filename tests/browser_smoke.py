"""Optional real browser acceptance: python tests/browser_smoke.py (Playwright)."""
import json
import os
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect
from zero_doc.webapp import create_server

root = Path(__file__).resolve().parents[1]
artifacts = Path(os.environ.get('ZERO_DOC_TEST_ARTIFACTS', root/'examples/school_event/web-check'))


@contextmanager
def workspace():
    runtime = os.environ.get('ZERO_DOC_TEST_RUNTIME')
    if runtime:
        with tempfile.TemporaryDirectory() as jobs:
            with subprocess.Popen([Path(runtime)/'python.exe', '-I', '-B', '-X', 'utf8',
                    '-m', 'zero_doc.webapp', '--desktop', '--workspace', jobs],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as host:
                url = host.stdout.readline().strip()
                assert url.startswith('http://127.0.0.1:')
                try:
                    yield url
                finally:
                    host.stdin.close()
                    assert host.wait(timeout=20) == 0
        return
    server = create_server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.origin + '/#' + server.token
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


with workspace() as url:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_load_state('networkidle')
        if os.environ.get('ZERO_DOC_EXPECT_ACCOUNT'):
            expect(page.locator('#account')).to_have_attribute('data-state', os.environ['ZERO_DOC_EXPECT_ACCOUNT'])
        assert 'CLI' not in page.locator('body').inner_text()
        artifacts.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(artifacts/'first-run.png'), full_page=True)
        page.get_by_text('설치 상태 확인', exact=True).click()
        expect(page.locator('#setup-list')).to_contain_text('DOCX 서식 채우기')
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(artifacts/'first-run-mobile.png'), full_page=True)
        with page.expect_download() as example:
            page.locator('#example-docx').click()
        example.value.save_as(artifacts/'example.docx')
        from zero_doc.package import Package
        assert Package(artifacts/'example.docx').inspect()['nodes']
        page.get_by_text('설치 상태 확인', exact=True).click()
        page.set_viewport_size({'width':1440,'height':1000})
        expect(page.locator('#output-format')).to_have_value('docx')
        expect(page.locator('#quick-backend')).to_have_value('')
        page.locator('#template-mode').select_option('custom')
        page.locator('#source-mode').select_option('file')
        page.locator('#source').set_input_files(root/'examples/school_event/original.docx')
        page.locator('#template').set_input_files(root/'examples/school_event/reference_form.docx')
        page.locator('#inspect').click()
        page.locator('#workspace').wait_for(state='visible')
        page.locator('#source-nodes button').first.click()
        page.locator('#template-nodes button').first.click()
        page.locator('#connect').click()
        assert page.locator('#mappings > div').count() == 1
        page.locator('#mappings button').click()
        page.get_by_text('기존 작업 계획 사용', exact=True).click()
        page.locator('#plan').set_input_files(root/'examples/school_event/plan.json')
        expect(page.locator('#status')).to_contain_text('불러왔습니다')
        if os.environ.get('ZERO_DOC_TEST_RENDER'):
            page.locator('#backend').select_option(os.environ['ZERO_DOC_TEST_RENDER'])
        page.locator('#run').click()
        page.locator('#result').wait_for(state='visible', timeout=90000)
        report = json.loads(page.locator('#report').text_content())
        assert report['checks']['integrity'] == 'pass'
        if os.environ.get('ZERO_DOC_TEST_RENDER'):
            assert report['rendering']['status'] not in ('failed', 'not_checked'), report['rendering']
            page.locator('#preview').wait_for(state='visible', timeout=10000)
        with page.expect_download() as pending:
            page.get_by_role('button', name='검토용 문서 내려받기', exact=True).click()
        with tempfile.TemporaryDirectory() as work:
            output = Path(work)/'result.docx'
            pending.value.save_as(output)
            assert Package(output).inspect()['nodes']
            shutil.copyfile(output, artifacts/'result.docx')
            (artifacts/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if os.environ.get('ZERO_DOC_TEST_RENDER'):
            with page.expect_download() as pdf_download:
                page.locator('#downloads button').filter(has_text='PDF 내려받기').click()
            pdf_download.value.save_as(artifacts/'result.pdf')
        shots = artifacts
        page.screenshot(path=str(shots/'web-desktop.png'), full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(shots/'web-mobile.png'), full_page=True)
        assert not errors, errors
        browser.close()
        print('PASS browser: setup, example, upload, mapping, plan import, pipeline, download, mobile overflow, no JS errors')
