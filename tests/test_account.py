import json
import subprocess
import sys
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from zero_doc.account import Account
from zero_doc.authoring import author_document, codex_command


@unittest.skipUnless(sys.platform == 'win32', 'Windows GUI launch')
class ConsoleTests(unittest.TestCase):
    def test_signin_and_authoring_children_have_no_visible_console(self):
        # Use a local stand-in rather than touching the user's OpenAI account.
        with tempfile.TemporaryDirectory() as folder:
            helper = Path(folder)/'window_test.py'
            helper.write_text("""
import ctypes, json, sys
from pathlib import Path
kernel = ctypes.windll.kernel32
kernel.GetConsoleWindow.restype = ctypes.c_void_p
window = kernel.GetConsoleWindow()
visible = bool(window and ctypes.windll.user32.IsWindowVisible(ctypes.c_void_p(window)))
root = Path(__file__).parent
stage = 'status' if 'status' in sys.argv else sys.argv[1]
(root / (stage+'.json')).write_text(json.dumps(visible))
if sys.argv[1] == 'login':
    if 'status' in sys.argv:
        sys.exit(0 if (root/'connected').exists() else 1)
    (root/'connected').touch()
elif sys.argv[1] == 'exec':
    output = Path(sys.argv[sys.argv.index('--output-last-message')+1])
    sys.stdin.buffer.read()
    output.write_text(json.dumps({'document_type':'notice','title':'Lunch',
        'blocks':[{'kind':'paragraph','text':'Lunch','source_lines':[1]}],'needs_input':[]}))
""", encoding='utf-8')
            account = Account(folder)
            command = [sys.executable, '-B', str(helper)]
            with patch('zero_doc.account.codex_command', return_value=command), \
                 patch('zero_doc.authoring.codex_command', return_value=command):
                try:
                    self.assertEqual(account.request('login'), 'pending')
                    deadline = time.monotonic() + 15
                    while account.request() == 'pending' and time.monotonic() < deadline:
                        time.sleep(.05)
                    self.assertEqual(account.request(), 'connected')
                    draft, _ = author_document('Lunch')
                    self.assertEqual(draft.title, 'Lunch')
                    for stage in ('status', 'login', 'exec'):
                        self.assertFalse(json.loads((Path(folder)/(stage+'.json')).read_text()))
                finally:
                    account.close()


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.work = self.enterContext(tempfile.TemporaryDirectory())
        self.account = Account(self.work)
        self.enterContext(patch('zero_doc.account.codex_command', return_value=['codex.exe']))
        self.execute = self.enterContext(patch('zero_doc.account.subprocess.run'))
        self.popen = self.enterContext(patch('zero_doc.account.subprocess.Popen'))
        self.child = self.popen.return_value
        self.child.poll.return_value = None
        self.execute.return_value.returncode = 1
        self.addCleanup(self.account.close)

    def test_bundled_client_takes_precedence_over_path(self):
        program = Path(self.work) / 'codex.exe'
        program.touch()
        with patch('zero_doc.authoring.sys.platform', 'win32'), \
             patch('zero_doc.authoring.BUNDLED_CODEX', program), \
             patch('zero_doc.authoring.shutil.which') as which:
            self.assertEqual(codex_command(), [str(program)])
            which.assert_not_called()

    def test_browser_opens_only_on_request_and_one_login_is_shared(self):
        self.assertEqual(self.account.request(), 'signed_out')
        self.popen.assert_not_called()
        self.assertEqual(self.account.request('login'), 'pending')
        self.assertEqual(self.account.request('login'), 'pending')
        self.assertEqual(self.account.request(), 'pending')
        self.popen.assert_called_once()
        self.assertEqual(self.popen.call_args.args[0], ['codex.exe', 'login'])
        self.assertEqual(self.execute.call_args.args[0], ['codex.exe', 'login', 'status'])
        for call in (self.execute.call_args, self.popen.call_args):
            self.assertEqual(call.kwargs['creationflags'], getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.assertNotIn('shell', call.kwargs)
            for stream in ('stdin', 'stdout', 'stderr'):
                self.assertEqual(call.kwargs[stream], subprocess.DEVNULL)
        self.child.poll.return_value = 0
        self.execute.return_value.returncode = 0
        self.assertEqual(self.account.request(), 'connected')
        self.assertEqual(self.account.request('login'), 'connected')
        self.popen.assert_called_once()

    def test_cancel_timeout_and_shutdown_stop_owned_login(self):
        self.account.request('login')
        self.assertEqual(self.account.request('cancel'), 'signed_out')
        self.child.kill.assert_called_once()
        self.account.request('login')
        self.account._expire(self.child)
        self.assertEqual(self.account.request(), 'timeout')
        self.account.request('login')
        self.account.close()
        self.assertEqual(self.child.kill.call_count, 3)
        self.assertEqual(self.account.request('login'), 'unavailable')

    def test_failed_login_does_not_reveal_error_output_or_open_again(self):
        self.account.request('login')
        self.child.poll.return_value = 1
        self.assertEqual(self.account.request(), 'failed')
        self.execute.side_effect = subprocess.TimeoutExpired('private command', 15)
        self.assertEqual(self.account.request(), 'error')
        self.popen.assert_called_once()

    def test_logout_is_explicit_and_rechecks_status(self):
        self.execute.side_effect = [subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 1)]
        self.assertEqual(self.account.request('logout'), 'signed_out')
        self.assertEqual([call.args[0] for call in self.execute.call_args_list],
                         [['codex.exe', 'logout'], ['codex.exe', 'login', 'status']])
        self.popen.assert_not_called()
