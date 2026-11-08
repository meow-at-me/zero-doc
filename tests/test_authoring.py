import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from kdoc.authoring import author_document
from kdoc.package import KdocError, Package
from kdoc.draft_document import write_draft

DRAFT={'document_type':'notice','title':'Notice','blocks':[{'kind':'bullet','text':'Bring lunch','source_lines':[1]}],'needs_input':['Date']}

class AuthoringTests(unittest.TestCase):
    def test_model_output_reaches_docx_and_real_numbering(self):
        def complete(command, **kwargs):
            self.assertEqual(kwargs['input'].count('Bring lunch'),1)
            self.assertIn('--ignore-user-config',command)
            self.assertIn('read-only',command)
            Path(command[command.index('--output-last-message')+1]).write_text(json.dumps(DRAFT),encoding='utf-8')
            return type('Result',(),{'returncode':0})()
        with patch('kdoc.authoring.codex_command',return_value=['codex']),patch('kdoc.authoring.subprocess.run',side_effect=complete):
            draft,meta=author_document('Bring lunch')
        self.assertEqual(meta['calls'],1)
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/'result.docx'
            write_draft('Bring lunch',draft.model_dump(),path)
            pkg=Package(path)
            self.assertIn('word/numbering.xml',pkg.data)
            self.assertEqual(pkg.inspect()['nodes'][1]['text'],'Bring lunch')

    def test_invalid_source_reference_rejected(self):
        bad={**DRAFT,'blocks':[{'kind':'paragraph','text':'Unknown','source_lines':[5]}]}
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaises(KdocError):write_draft('one line',bad,Path(work)/'bad.docx')

    def test_blank_and_oversized_never_call_model(self):
        with patch('kdoc.authoring.subprocess.run') as run:
            for text in ('',' '*5,'x'*12001):
                with self.assertRaises(KdocError):author_document(text)
            run.assert_not_called()
