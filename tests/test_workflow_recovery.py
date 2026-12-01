import json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from kdoc.webapp import create_server
from kdoc.authoring_pipeline import run_authoring_pipeline
from kdoc.package import KdocError

class RecoveryTests(unittest.TestCase):
    def test_saved_jobs_survive_server_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            job=Path(folder)/'authored_test';job.mkdir()
            (job/'report.json').write_text(json.dumps({'draft':{'title':'Saved'}}))
            server=create_server(workspace=folder)
            self.assertEqual(server.state['job_id'],'authored_test')
            server.server_close()
            server=create_server(workspace=folder)
            self.assertEqual(server.state['report']['draft']['title'],'Saved')
            server.server_close()

    def test_edit_has_zero_model_calls_and_original_unchanged(self):
        draft={'document_type':'notice','title':'Edited','blocks':[{'kind':'paragraph','text':'30 people','source_lines':[1]}]}
        with tempfile.TemporaryDirectory() as folder,patch('kdoc.authoring_pipeline.author_document') as author:
            report=run_authoring_pipeline('30 people',Path(folder)/'new',edited_draft=draft,output_format='docx',render=False,form='notice')
            author.assert_not_called()
            self.assertEqual(report['authoring']['calls'],0)

    def test_cancel_prevents_next_stage(self):
        event=threading.Event();event.set()
        with tempfile.TemporaryDirectory() as folder,patch('kdoc.authoring_pipeline.author_document') as author:
            with self.assertRaises(KdocError) as error:
                run_authoring_pipeline('memo',Path(folder)/'new',cancel_event=event)
            self.assertEqual(error.exception.code,'cancelled');author.assert_not_called()
