import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zero_doc.pipeline import run_pipeline
from zero_doc.services import ZeroDocError

D=Path(__file__).resolve().parents[1]/'examples/school_event'

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name)/'run'
        self.plan=json.loads((D/'plan.json').read_text(encoding='utf-8'))
    def run_plan(self,**kw):
        return run_pipeline(D/'original.docx',self.plan,self.out,D/'reference_form.docx',**kw)
    def test_end_to_end(self):
        report=self.run_plan()
        self.assertEqual(report['checks']['integrity'],'pass')
        self.assertEqual(report['rendering']['status'],'not_checked')
        self.assertTrue((self.out/'result.docx').exists())
        self.assertEqual(json.loads((self.out/'report.json').read_text(encoding='utf-8')),report)
    def test_stale_plan_publishes_nothing(self):
        self.plan['source_sha256']='0'*64
        with self.assertRaises(ZeroDocError):self.run_plan()
        self.assertFalse(self.out.exists())
    def test_integrity_failure_publishes_nothing(self):
        with patch('zero_doc.pipeline.validate_template',return_value={'status':'failed'}):
            with self.assertRaises(ZeroDocError):self.run_plan()
        self.assertFalse(self.out.exists())
    def test_render_failure_retains_valid_document_with_failure_report(self):
        with patch('zero_doc.renderers.service.render_document',side_effect=ZeroDocError('render_timeout','timeout',5)):
            report=self.run_plan(backend='word')
        self.assertEqual(report['status'],'needs_review')
        self.assertEqual(report['rendering']['status'],'failed')
        self.assertTrue((self.out/'result.docx').exists())
    def test_existing_directory_unchanged(self):
        self.out.mkdir();(self.out/'keep').write_text('original')
        with self.assertRaises(ZeroDocError):self.run_plan()
        self.assertEqual((self.out/'keep').read_text(),'original')
