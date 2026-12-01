import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zero_doc.environment import discover_backends, office_status


class EnvironmentRoundOneTests(unittest.TestCase):
    def test_directory_named_executable_is_not_backend(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'Microsoft Office/root/Office16/WINWORD.EXE').mkdir(parents=True)
            with patch.dict(os.environ, {'ProgramFiles':d,'ProgramFiles(x86)':d}), patch('zero_doc.environment.shutil.which', return_value=None):
                self.assertIsNone(discover_backends()['word']['executable'])

    def test_non_click_to_run_word_installation(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d)/'Microsoft Office/Office16/WINWORD.EXE'
            exe.parent.mkdir(parents=True); exe.write_bytes(b'fixture')
            with patch.dict(os.environ, {'ProgramFiles':d,'ProgramFiles(x86)':d}), patch('zero_doc.environment.shutil.which', return_value=None):
                report = discover_backends()['word']
                self.assertEqual(report['executable'], str(exe))
                self.assertEqual(report['automation'], 'not_checked')


class EnvironmentRoundTwoTests(unittest.TestCase):
    def test_hwp_diagnostics_distinguish_package_and_application_discovery(self):
        with patch('zero_doc.environment.sys.platform', 'win32'), patch('zero_doc.environment.find_spec') as spec:
            spec.side_effect = lambda name: None if name == 'olefile' else object()
            hwp = office_status('hancom', 'Hwp.exe', pdf=False)
            self.assertEqual((hwp['status'], hwp['missing_packages']), ('missing_dependencies', ['olefile']))
            self.assertEqual(office_status('word', 'WINWORD.EXE', pdf=True)['status'], 'detected')
            spec.side_effect = None
            self.assertEqual(office_status('hancom', None, pdf=False)['status'], 'application_not_detected')
            self.assertEqual(office_status('hancom', 'Hwp.exe', pdf=False),
                             {'status': 'detected', 'missing_packages': [], 'automation': 'not_checked'})
        with patch('zero_doc.environment.sys.platform', 'linux'):
            self.assertEqual(office_status('hancom', None, pdf=False)['status'], 'requires_windows')

    def test_inaccessible_install_root_is_reported_without_crashing_doctor(self):
        with patch('zero_doc.environment.Path.glob', side_effect=PermissionError('fixture denied')), patch('zero_doc.environment.shutil.which', return_value=None):
            report = discover_backends()
        self.assertIsNone(report['word']['executable'])
        self.assertTrue(report['word']['discovery_warnings'])
        self.assertEqual(report['word']['automation'], 'not_checked')
