from io import StringIO
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from zero_doc.renderers.service import worker_command
from zero_doc.webapp import create_server, installation_status, serve_desktop


class DesktopTests(unittest.TestCase):
    def test_launcher_pipe_eof_closes_server(self):
        server = create_server()
        output = StringIO()
        with patch('sys.stdin', StringIO()), patch('sys.stdout', output):
            serve_desktop(server)
        self.assertEqual(output.getvalue().strip(), server.origin + '/#' + server.token)
        self.assertEqual(server.fileno(), -1)
        self.assertFalse(Path(server.work.name).exists())

    def test_missing_programs_do_not_prevent_local_use(self):
        with patch('zero_doc.authoring.BUNDLED_CODEX', Path('missing-codex.exe')), \
             patch('zero_doc.authoring.shutil.which', return_value=None), \
             patch('zero_doc.environment.sys.platform', 'win32'), \
             patch('zero_doc.environment.office_requirements', return_value=[]), \
             patch('zero_doc.webapp.discover_backends', return_value={
                 'word': {'executable': None}, 'hancom': {'executable': None}}):
            info = installation_status()
        self.assertFalse(info['codex'])
        self.assertEqual(info['hwp'], 'application_not_detected')
        self.assertEqual(info['word_pdf'], 'application_not_detected')

    def test_embedded_workers_are_isolated_but_source_installs_keep_pythonpath(self):
        for isolated, flags in [(True, ['-I', '-B']), (False, [])]:
            with patch('sys.flags', SimpleNamespace(isolated=isolated)):
                self.assertEqual(worker_command('worker', Path('job.json'))[1:],
                                 [*flags, '-m', 'worker', 'job.json'])
