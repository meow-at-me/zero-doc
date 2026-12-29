import base64
from io import BytesIO
from http.client import HTTPConnection
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from zero_doc.webapp import create_server, MAX_BODY

D = Path(__file__).resolve().parents[1] / 'examples/school_event'


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, data=None, headers=None):
        conn = HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        self.addCleanup(conn.close)
        h = {'X-Zero-Doc-Token': self.server.token, 'Content-Type': 'application/json'}
        h.update(headers or {})
        conn.request(method, path, json.dumps(data) if data is not None else None, h)
        response = conn.getresponse()
        body = response.read()
        return response.status, body

    def inputs(self):
        return {role: {'name': path.name, 'data': base64.b64encode(path.read_bytes()).decode()}
                for role, path in [('source', D/'original.docx'), ('template', D/'reference_form.docx')]}

    def test_offline_example_keeps_the_current_job_and_does_not_call_codex(self):
        self.assertEqual(self.request('POST', '/api/inspect', self.inputs())[0], 200)
        old = self.server.documents
        with patch('zero_doc.authoring.subprocess.run') as run:
            status, body = self.request('POST', '/api/example', {})
            run.assert_not_called()
        self.assertEqual(status, 200)
        with ZipFile(BytesIO(body)) as document:
            self.assertIn('3학년 현장체험학습 안내', document.read('word/document.xml').decode())
        self.assertIs(self.server.documents, old)
        self.assertEqual(self.server.saved_reports(), [])
        self.assertEqual(self.request('POST', '/api/example', {}, {'X-Zero-Doc-Token': ''})[0], 403)

    def test_setup_is_passive_and_private(self):
        apps = {'word': {'executable': 'private/file'}, 'hancom': {'executable': None}}
        with patch('zero_doc.webapp.discover_backends', return_value=apps), \
             patch('zero_doc.authoring.codex_command', return_value=['private/codex']), \
             patch('zero_doc.authoring.subprocess.run') as run:
            status, body = self.request('GET', '/api/setup')
            run.assert_not_called()
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)['codex'])
        self.assertNotIn(b'private', body)
        self.assertEqual(self.request('GET', '/api/setup', headers={'X-Zero-Doc-Token': ''})[0], 403)

    def test_account_actions_require_session_and_accept_no_arguments(self):
        with patch.object(self.server.account, 'request', return_value='pending') as action:
            for body in ({'action': 'exec'}, {'action': 'login', 'text': 'private'}, {}):
                self.assertEqual(self.request('POST', '/api/account', body)[0], 400)
            self.assertEqual(self.request('GET', '/api/account', headers={'X-Zero-Doc-Token': ''})[0], 403)
            self.assertEqual(self.request('POST', '/api/account', {'action': 'login'},
                                          {'Origin': 'https://example.com'})[0], 403)
            self.server.state['state'] = 'running'
            self.assertEqual(self.request('POST', '/api/account', {'action': 'logout'})[0], 400)
            action.assert_not_called()
            self.server.state['state'] = 'idle'
            status, response = self.request('POST', '/api/account', {'action': 'login'})
            self.assertEqual((status, json.loads(response)), (200, {'state': 'pending'}))
            action.assert_called_once_with('login')

    def test_pipeline_download(self):
        status, body = self.request('POST', '/api/inspect', self.inputs())
        self.assertEqual(status, 200, body)
        self.assertIn('nodes', json.loads(body)['source'])
        plan = json.loads((D/'plan.json').read_text(encoding='utf-8'))
        status, body = self.request('POST', '/api/run', {'plan': plan})
        self.assertEqual(status, 202, body)
        self.server.job.join(10)
        status, body = self.request('GET', '/api/status')
        report = json.loads(body)
        self.assertEqual(report['state'], 'complete', report)
        self.assertIn('result.docx', report['artifacts'])
        status, body = self.request('GET', '/api/download?name=result.docx')
        self.assertEqual(status, 200)
        self.assertTrue(body.startswith(b'PK'))
        self.assertEqual(self.request('GET', '/api/download?name=../source.docx')[0], 404)

    def test_auth_origin_and_host(self):
        for headers in [{'X-Zero-Doc-Token': ''}, {'Origin': 'https://evil.test'},
                        {'Host': 'evil.test'}, {'Sec-Fetch-Site': 'cross-site'}]:
            self.assertEqual(self.request('GET', '/api/status', headers=headers)[0], 403)

    def test_upload_rejections(self):
        bad = self.inputs()
        bad['source']['data'] = 'not-base64'
        self.assertEqual(self.request('POST', '/api/inspect', bad)[0], 400)
        self.assertIsNone(self.server.documents)
        self.assertEqual(list(Path(self.server.work.name).iterdir()), [self.server.history_root])
        self.assertEqual(list(self.server.history_root.iterdir()), [])
        self.assertEqual(self.request('POST', '/api/inspect', {}, {'Content-Length': str(MAX_BODY+1)})[0], 400)

    def test_failed_job_no_artifact_and_cleanup(self):
        self.request('POST', '/api/inspect', self.inputs())
        plan = json.loads((D/'plan.json').read_text(encoding='utf-8'))
        plan['source_sha256'] = '0'*64
        self.request('POST', '/api/run', {'plan': plan})
        self.server.job.join(10)
        _, body = self.request('GET', '/api/status')
        self.assertEqual(json.loads(body)['state'], 'failed')
        self.assertEqual(json.loads(body)['artifacts'], [])

    def test_filename_cannot_select_local_path(self):
        data = self.inputs()
        data['source']['name'] = '../../outside.docx'
        self.assertEqual(self.request('POST', '/api/inspect', data)[0], 200)
        self.assertEqual(self.server.documents[0].name, 'source.docx')
        self.assertTrue(self.server.documents[0].is_relative_to(Path(self.server.work.name)))

    def test_busy_job_blocks_upload_and_second_job(self):
        self.request('POST', '/api/inspect', self.inputs())
        release = threading.Event()
        def slow(*args, **kwargs):
            release.wait(5)
            raise RuntimeError('private path should not escape')
        with patch('zero_doc.webapp.run_pipeline', side_effect=slow):
            self.request('POST', '/api/run', {'plan': {}})
            try:
                for path, body in [('/api/run', {'plan': {}}), ('/api/inspect', self.inputs())]:
                    status, response = self.request('POST', path, body)
                    self.assertEqual(status, 400)
                    self.assertEqual(json.loads(response)['error']['code'], 'busy')
            finally:
                release.set()
                self.server.job.join(10)
        _, response = self.request('GET', '/api/status')
        self.assertNotIn(b'private path', response)

    def test_reinspection_discards_previous_input_copy(self):
        self.request('POST', '/api/inspect', self.inputs())
        previous = self.server.documents[0].parent
        self.request('POST', '/api/inspect', self.inputs())
        self.assertFalse(previous.exists())
