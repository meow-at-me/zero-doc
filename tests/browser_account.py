"""Exercise the login controls without opening a real sign-in or changing an account."""
import threading
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from zero_doc.webapp import create_server


def main():
    server = create_server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    states = {'login': 'pending', 'cancel': 'signed_out', 'logout': 'signed_out'}
    current = 'signed_out'

    def account(action='status'):
        nonlocal current
        current = states.get(action, current)
        return current

    try:
        with patch.object(server.account, 'request', side_effect=account) as calls, \
             patch('zero_doc.authoring.structured_authoring') as client, sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={'width': 390, 'height': 844})
            errors = []
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(server.origin + '/#' + server.token)
            page.wait_for_load_state('networkidle')
            button = page.locator('#account-action')
            submit = page.locator('#quick-create')
            expect(button).to_have_text('ChatGPT로 로그인')
            expect(submit).to_be_disabled()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#source-text').fill('로그인 중 유지할 메모')
            button.click()
            expect(button).to_have_text('로그인 취소')
            expect(submit).to_be_disabled()
            button.click()
            expect(button).to_have_text('ChatGPT로 로그인')
            button.click()
            expect(button).to_have_text('로그인 취소')
            current = 'connected'
            expect(button).to_have_text('로그아웃')
            expect(submit).to_be_enabled()
            expect(page.locator('#source-text')).to_have_value('로그인 중 유지할 메모')
            assert server.job is None
            page.once('dialog', lambda dialog: dialog.dismiss())
            button.click()
            assert all(call.args != ('logout',) for call in calls.call_args_list)
            page.locator('a[href="/iris"]').click()
            expect(page.locator('#account')).to_have_attribute('data-state', 'connected')
            page.locator('a[href="/"]').click()
            page.wait_for_load_state('networkidle')
            expect(button).to_have_text('로그아웃')
            page.once('dialog', lambda dialog: dialog.accept())
            button.click()
            expect(button).to_have_text('ChatGPT로 로그인')
            expect(submit).to_be_disabled()
            assert not errors, errors
            client.assert_not_called()
            browser.close()
            print('PASS simulated account: login, cancel, connected, unsent memo, IRIS, confirm logout')
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__ == '__main__':
    main()
