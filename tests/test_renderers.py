"""Renderer TC: inputs, expected outputs, and independent PDF oracles."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from zero_doc.services import ZeroDocError, sha
from zero_doc.renderers.service import render_document

SOURCE = Path(__file__).resolve().parents[1]/'examples/school_event/original.docx'


@unittest.skipUnless(importlib.util.find_spec('pymupdf'), 'optional render dependency')
class RendererTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)/'preview'

    @staticmethod
    def fake_worker(job, timeout):
        import pymupdf
        pdf = pymupdf.open()
        page = pdf.new_page()
        page.insert_text((72,72),'Render test: 100 units; conditional approval required.')
        pdf.save(job['pdf'])
        return {'backend':'word', 'version':'test-double', 'application_reopen':'pass'}

    def test_pdf_images_report_and_source_preserved(self):
        before = sha(SOURCE)
        with patch('zero_doc.renderers.service._execute_worker', side_effect=self.fake_worker):
            result = render_document(SOURCE, self.out, backend='word')
        self.assertEqual(result['pages'],1)
        self.assertTrue((self.out/'document.pdf').exists())
        self.assertTrue((self.out/'page-001.png').exists())
        self.assertEqual(result['checks']['layout'],'not_checked')
        self.assertEqual(result['checks']['meaning'],'not_checked')
        self.assertEqual(sha(SOURCE),before)
        self.assertEqual(json.loads((self.out/'report.json').read_text(encoding='utf-8')),result)

    def test_backend_failure_leaves_no_success_output(self):
        with patch('zero_doc.renderers.service._execute_worker', side_effect=ZeroDocError('render_failed','test',5)):
            with self.assertRaises(ZeroDocError): render_document(SOURCE,self.out,backend='word')
        self.assertFalse(self.out.exists())

    def test_existing_output_not_overwritten(self):
        self.out.mkdir()
        (self.out/'sentinel').write_text('preserve')
        with patch('zero_doc.renderers.service._execute_worker') as worker:
            with self.assertRaises(ZeroDocError) as ctx: render_document(SOURCE,self.out,backend='word')
        self.assertEqual(ctx.exception.code,'output_exists')
        worker.assert_not_called()
        self.assertEqual((self.out/'sentinel').read_text(),'preserve')

    def test_invalid_pdf_is_not_published(self):
        def bad(job, timeout):
            Path(job['pdf']).write_bytes(b'%PDF-not-a-document')
            return {'backend':'word','version':'bad','application_reopen':'pass'}
        with patch('zero_doc.renderers.service._execute_worker',side_effect=bad):
            with self.assertRaises(ZeroDocError): render_document(SOURCE,self.out,backend='word')
        self.assertFalse(self.out.exists())

    def test_wrong_backend_format_rejected(self):
        with self.assertRaises(ZeroDocError) as ctx: render_document(SOURCE,self.out,backend='hancom')
        self.assertEqual(ctx.exception.code,'unsupported_renderer_format')

    def test_invalid_timeout_rejected(self):
        for timeout in (0,-1,True,float('nan'),301):
            with self.subTest(timeout=timeout), self.assertRaises(ZeroDocError):
                render_document(SOURCE,self.out,backend='word',timeout=timeout)

    def test_partial_publish_is_rolled_back(self):
        def interrupted(src,dst):
            dst.write(b'partial')
            raise OSError('disk full')
        with patch('zero_doc.renderers.service._execute_worker',side_effect=self.fake_worker), patch('zero_doc.renderers.service.shutil.copyfileobj',side_effect=interrupted):
            with self.assertRaises(OSError): render_document(SOURCE,self.out,backend='word')
        self.assertFalse(self.out.exists())

    def test_backend_lock_rejects_concurrent_job(self):
        from zero_doc.renderers.service import backend_lock
        with backend_lock('test_only'):
            with self.assertRaises(ZeroDocError) as ctx:
                with backend_lock('test_only'): pass
            self.assertEqual(ctx.exception.code,'backend_busy')

    def test_worker_deadline_kills_worker(self):
        import subprocess
        from zero_doc.renderers.service import _execute_worker
        job={'work':self.tmp.name,'lease':str(Path(self.tmp.name)/'lease.json')}
        (Path(self.tmp.name)/'progress.json').write_text(json.dumps({'stage':'open_document'}),encoding='utf-8')
        with patch('zero_doc.renderers.service.sys.platform','win32'), patch('zero_doc.renderers.service.subprocess.Popen') as popen:
            proc=popen.return_value
            proc.wait.side_effect=[subprocess.TimeoutExpired('worker',1),0]
            with self.assertRaises(ZeroDocError) as ctx: _execute_worker(job,1)
        self.assertEqual(ctx.exception.code,'render_timeout')
        self.assertIn('open_document',ctx.exception.message)
        proc.kill.assert_called_once()
