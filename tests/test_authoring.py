import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zero_doc.authoring import author_document
from zero_doc.package import ZeroDocError, Package
from zero_doc.draft_document import write_draft

DRAFT={'document_type':'notice','title':'Notice','blocks':[{'kind':'bullet','text':'Bring lunch','source_lines':[1]}],'needs_input':['Date']}

class AuthoringTests(unittest.TestCase):
    def test_multiline_intro_keeps_its_table_and_closing_in_order(self):
        intro = ['학부모님께 안내드립니다.', '봄 현장체험학습을 실시합니다.']
        closing = '참가 여부를 알려 주시기 바랍니다.'
        draft = {'document_type':'안내문', 'title':'현장체험학습 안내', 'blocks':[
            {'kind':'paragraph', 'text':'\r\n'.join(intro), 'source_lines':[1]},
            {'kind':'table', 'text':'준비 안내', 'source_lines':[2], 'table':{
                'headers':['항목','내용'], 'rows':[{'cells':['준비물','도시락\n물'], 'source_lines':[2]}]}},
            {'kind':'paragraph', 'text':closing, 'source_lines':[3]}]}
        source = '봄 현장체험학습 안내\n도시락과 물 지참\n참가 여부 회신'
        ns = {'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        with tempfile.TemporaryDirectory() as folder:
            for form in ('notice', 'school_notice', 'public_report', 'official_letter'):
                with self.subTest(form=form):
                    path = Path(folder)/(form+'.docx')
                    write_draft(source, draft, path, form=form)
                    doc = Package(path).roots['word/document.xml']
                    opening, = doc.xpath('//w:p[w:r/w:t=$first]', namespaces=ns, first=intro[0])
                    self.assertEqual(opening.xpath('w:r/w:t/text()', namespaces=ns), intro)
                    self.assertEqual(len(opening.xpath('w:r/w:br', namespaces=ns)), 1)
                    cell, = doc.xpath('//w:tc[w:p/w:r/w:t="도시락"]', namespaces=ns)
                    self.assertEqual(cell.xpath('w:p/w:r/w:t/text()', namespaces=ns), ['도시락', '물'])
                    printed = doc.xpath('//w:t/text()', namespaces=ns)
                    positions = [printed.index(text) for text in [*intro, '준비 안내', '도시락', '물', closing]]
                    self.assertEqual(positions, sorted(positions))

    def test_plain_text_input_keeps_separate_mappable_paragraphs(self):
        from zero_doc.webapp import typed_source
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'source.docx'
            typed_source(path, '첫째 줄\r\n둘째 줄')
            self.assertEqual([n['text'] for n in Package(path).inspect()['nodes']], ['첫째 줄','둘째 줄'])

    def test_model_output_reaches_docx_and_real_numbering(self):
        def complete(command, **kwargs):
            self.assertEqual(kwargs['input'].count('Bring lunch'),1)
            self.assertIn('--ignore-user-config',command)
            self.assertIn('read-only',command)
            Path(command[command.index('--output-last-message')+1]).write_text(json.dumps(DRAFT),encoding='utf-8')
            return type('Result',(),{'returncode':0})()
        with patch('zero_doc.authoring.codex_command',return_value=['codex']),patch('zero_doc.authoring.subprocess.run',side_effect=complete):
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
            with self.assertRaises(ZeroDocError):write_draft('one line',bad,Path(work)/'bad.docx')

    def test_invalid_model_reply_identifies_schema_path_without_returning_input(self):
        secret = '공개하지 않을 내부 검토 메모'
        invalid_table = {'kind':'table','text':'예산','source_lines':[1], 'table':{
            'headers':['항목','추정액'], 'rows':[{'cells':['인력비','480,000원',secret],'source_lines':[1]}]}}
        for block, path, error_type in [
            (invalid_table, 'draft.blocks[0].table', 'value_error'),
            ({**DRAFT['blocks'][0], 'source_lines':[secret]}, 'draft.blocks[0].source_lines[0]', 'int_type'),
            ({**DRAFT['blocks'][0], secret:secret}, 'draft.blocks[0][추가 필드]', 'extra_forbidden'),
        ]:
            with self.subTest(path=path), patch('zero_doc.authoring.structured_authoring',
                    return_value=({**DRAFT, 'blocks':[block]}, {})) as model:
                with self.assertRaises(ZeroDocError) as raised:
                    author_document(secret)
                self.assertEqual(raised.exception.code, 'invalid_draft')
                self.assertIn(path, raised.exception.message)
                self.assertIn(error_type, raised.exception.message)
                self.assertNotIn(secret, raised.exception.message)
                self.assertNotIn('480,000원', raised.exception.message)
                model.assert_called_once()

    def test_blank_and_oversized_never_call_model(self):
        with patch('zero_doc.authoring.subprocess.run') as run:
            for text in ('',' '*5,'x'*12001):
                with self.assertRaises(ZeroDocError):author_document(text)
            run.assert_not_called()
