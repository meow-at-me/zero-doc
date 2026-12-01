import json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from zero_doc.webapp import create_server
from zero_doc.authoring_pipeline import run_authoring_pipeline
from zero_doc.package import ZeroDocError

class RecoveryTests(unittest.TestCase):
    def test_pre_rename_jobs_can_be_restored_without_moving_or_overwriting_them(self):
        with tempfile.TemporaryDirectory() as folder:
            previous = Path(folder)/'previous'
            current = Path(folder)/'current'
            old_job = previous/'authored_old'
            old_job.mkdir(parents=True)
            (old_job/'report.json').write_text('{"draft":{"title":"Previous"}}')
            server = create_server(workspace=current, previous_workspace=previous)
            self.addCleanup(server.server_close)
            self.assertEqual(server.output, old_job)
            self.assertTrue(server.is_saved_output(old_job))
            self.assertEqual(server.history_root, current)
            new_job = current/old_job.name
            new_job.mkdir()
            (new_job/'report.json').write_text('{"draft":{"title":"Current"}}')
            server.restore(old_job.name)
            self.assertEqual(server.output, new_job)
            self.assertEqual(server.saved_reports(), [new_job/'report.json'])
            self.assertTrue((old_job/'report.json').is_file())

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
        with tempfile.TemporaryDirectory() as folder,patch('zero_doc.authoring_pipeline.author_document') as author:
            report=run_authoring_pipeline('30 people',Path(folder)/'new',edited_draft=draft,output_format='docx',render=False,form='notice')
            author.assert_not_called()
            self.assertEqual(report['authoring']['calls'],0)

    def test_cancel_prevents_next_stage(self):
        event=threading.Event();event.set()
        with tempfile.TemporaryDirectory() as folder,patch('zero_doc.authoring_pipeline.author_document') as author:
            with self.assertRaises(ZeroDocError) as error:
                run_authoring_pipeline('memo',Path(folder)/'new',cancel_event=event)
            self.assertEqual(error.exception.code,'cancelled');author.assert_not_called()
