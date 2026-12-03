from pathlib import Path
import tempfile
import unittest
import zipfile
import hashlib
import json
from lxml import etree as E
from zero_doc.draft_document import write_draft
from zero_doc.public_form import FORM_PATH, select_form
from zero_doc.drafting import DocumentDraft

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W}


class PublicFormTests(unittest.TestCase):
    def test_bundled_form_matches_recorded_provenance(self):
        manifest=json.loads((FORM_PATH.parent/'public_form_source.json').read_text(encoding='utf-8'))
        for file_key,hash_key in [('original_file','original_sha256'),('docx_reference_file','docx_reference_sha256'),('derived_template_file','derived_template_sha256')]:
            self.assertEqual(hashlib.sha256((FORM_PATH.parent/manifest[file_key]).read_bytes()).hexdigest(),manifest[hash_key])
        letter = manifest['official_letter']
        for key in ('original', 'docx_reference'):
            path = FORM_PATH.parent / letter[key + '_file']
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), letter[key + '_sha256'])

    def test_fill_preserves_approval_geometry_and_every_opaque_part(self):
        raw={'document_type':'행정 보고서','title':'가상 교육 운영 계획','blocks':[
            {'kind':'heading','text':'운영 조건','source_lines':[1]},
            {'kind':'bullet','text':'승인 시에 한해 30명 참여 예정 & 미승인 시 미실시','source_lines':[1]}]}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'result.docx'
            write_draft('승인 시에 한해 30명 참여 예정 & 미승인 시 미실시',raw,path)
            with zipfile.ZipFile(FORM_PATH) as z:before={n:z.read(n) for n in z.namelist()}
            with zipfile.ZipFile(path) as z:after={n:z.read(n) for n in z.namelist()}
        self.assertEqual(before.keys(),after.keys())
        for name in before:
            if name!='word/document.xml':self.assertEqual(before[name],after[name],name)
        a=E.fromstring(before['word/document.xml']);b=E.fromstring(after['word/document.xml'])
        self.assertEqual(E.tostring(a.find('w:body/w:tbl',NS)),E.tostring(b.find('w:body/w:tbl',NS)))
        self.assertEqual(E.tostring(a.find('w:body/w:sectPr',NS)),E.tostring(b.find('w:body/w:sectPr',NS)))
        paragraphs=b.findall('w:body/w:p',NS)
        self.assertEqual([''.join(p.itertext()) for p in paragraphs],[raw['title']]+[x['text'] for x in raw['blocks']])
        self.assertIsNotNone(paragraphs[-1].find('w:pPr/w:numPr',NS))
        self.assertNotIn(b'{{',after['word/document.xml'])

    def test_auto_keeps_parent_notice_out_of_internal_approval_form(self):
        for kind,expected in [('가정통신문','school_notice'),('공문','official_letter'),('사업계획서','public_report'),('행정 보고서','public_report')]:
            draft=DocumentDraft(document_type=kind,title='제목',blocks=[{'kind':'paragraph','text':'내용','source_lines':[1]}])
            self.assertEqual(select_form(draft),expected)

    def test_template_has_no_guidance_and_body_can_flow_across_pages(self):
        with zipfile.ZipFile(FORM_PATH) as z:root=E.fromstring(z.read('word/document.xml'))
        text=''.join(root.itertext())
        for guidance in ['비고','필요한 경우','○○○○','처ㆍ청']:self.assertNotIn(guidance,text)
        self.assertEqual(len(root.findall('w:body/w:tbl',NS)),1)
        self.assertIsNotNone(root.find('w:body/w:p',NS))
        self.assertEqual(len(root.findall('.//w:tbl',NS)),1)

    def test_school_notice_has_real_frame_and_unselected_response_fields(self):
        source='가상누리초등학교 안내. 동의서를 제출해 주세요.'
        draft={'document_type':'가정통신문','title':'가상 행사 안내','blocks':[
            {'kind':'paragraph','text':source,'source_lines':[1]}]}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'notice.docx';write_draft(source,draft,path)
            with zipfile.ZipFile(path) as z:
                root=E.fromstring(z.read('word/document.xml'));self.assertIn('word/styles.xml',z.namelist())
                relations=z.read('word/_rels/document.xml.rels')
                self.assertIn(b'styles.xml',relations)
        text=''.join(root.itertext())
        for value in ['가상누리초등학교','가 정 통 신 문','문서번호:','발행일:','회 신 란','□ 동의','□ 미동의']:
            self.assertIn(value,text)
        self.assertNotIn('☑',text)
        self.assertEqual(len(root.findall('w:body/w:tbl/w:tblGrid/w:gridCol',NS)),3)

    def test_school_notice_does_not_invent_school_or_response_requirement(self):
        draft={'document_type':'가정통신문','title':'안내','blocks':[
            {'kind':'paragraph','text':'준비물은 물입니다.','source_lines':[1]}]}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'notice.docx';write_draft('준비물은 물입니다.',draft,path)
            with zipfile.ZipFile(path) as z:text=''.join(E.fromstring(z.read('word/document.xml')).itertext())
        self.assertNotIn('초등학교',text);self.assertNotIn('회 신 란',text)

    def test_school_notice_keeps_the_specified_reply_table_only(self):
        source = '종이 동의서를 제출합니다. 귀가 방법은 개별 귀가 또는 학교 복귀 중 선택합니다.'
        draft = {'document_type':'가정통신문', 'title':'현장체험학습 안내', 'blocks':[
            {'kind':'table', 'text':'현장체험학습 회신서', 'source_lines':[1],
             'table':{'headers':['항목','선택'], 'rows':[
                 {'cells':['귀가 방법','□ 개별 귀가   □ 학교 복귀'], 'source_lines':[1]}]}}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'notice.docx'
            write_draft(source, draft, path)
            with zipfile.ZipFile(path) as z:
                root = E.fromstring(z.read('word/document.xml'))
        text = ''.join(root.itertext())
        self.assertEqual(text.count('현장체험학습 회신서'), 1)
        self.assertIn('□ 개별 귀가', text)
        self.assertNotIn('회 신 란', text)
        self.assertNotIn('□ 동의', text)

    def test_official_letter_uses_only_explicit_sender_and_recipient(self):
        source='발신기관: 가상누리시청\n수신: 가상누리교육지원청 교육장\n발신 명의: 가상누리시장\n강사 2명 추천 요청'
        draft={'document_type':'공문','title':'강사 추천 협조 요청','blocks':[
            {'kind':'paragraph','text':'강사 2명을 추천해 주시기 바랍니다.','source_lines':[4]}]}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'letter.docx';write_draft(source,draft,path)
            with zipfile.ZipFile(path) as z:text=''.join(E.fromstring(z.read('word/document.xml')).itertext())
        for value in ['가상누리시청','수신  가상누리교육지원청 교육장','가상누리시장','제목  강사 추천 협조 요청','시행','접수']:
            self.assertIn(value,text)
        for placeholder in ['행 정 기 관 명','발신명의','직인','비고','처리과명-연도별']:
            self.assertNotIn(placeholder,text)


if __name__=='__main__':unittest.main()
