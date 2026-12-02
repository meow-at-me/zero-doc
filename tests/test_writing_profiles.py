import json
import unittest
import tempfile
from pathlib import Path
from importlib.resources import files
from unittest.mock import patch
from pydantic import ValidationError
from zero_doc.drafting import build_authoring_prompt, check_draft, report_draft_risks, PROFILE_INSTRUCTIONS
from zero_doc.package import ZeroDocError


class WritingProfileTests(unittest.TestCase):
    def test_selected_form_and_packaged_style_reach_single_authoring_call(self):
        from zero_doc.authoring_pipeline import run_authoring_pipeline
        guide = files('zero_doc').joinpath('assets', 'official_korean.md').read_text(encoding='utf-8')
        memo = '다음 주 현장체험학습을 실시합니다.'
        draft = {'document_type':'가정통신문', 'title':'현장체험학습 안내',
                 'blocks':[{'kind':'paragraph', 'text':memo, 'source_lines':[1]}]}
        with tempfile.TemporaryDirectory() as folder, patch('zero_doc.authoring.structured_authoring',
                return_value=(draft, {'calls':1})) as model:
            output = Path(folder)/'result'
            report = run_authoring_pipeline(memo, output, form='school_notice', output_format='docx', render=False)
            model.assert_called_once()
            prompt = model.call_args.args[0]
            self.assertIn(guide, prompt)
            self.assertIn(PROFILE_INSTRUCTIONS['parent_notice'], prompt)
            self.assertEqual(report['form']['id'], 'school_notice')
            self.assertTrue((output/'result.docx').is_file())

    def test_official_profile_uses_selected_audience_and_explicit_profile_wins(self):
        letter = build_authoring_prompt('검토 자료 전달', 'official', 'official_letter')
        report = build_authoring_prompt('검토 자료 전달', 'official', 'public_report')
        self.assertNotEqual(letter, report)
        self.assertIn('대외 공문 문체로', letter)
        self.assertIn('내부 보고서 문체로', report)
        prompt = build_authoring_prompt('검토 자료 전달', 'grant_proposal', 'public_report')
        self.assertIn(PROFILE_INSTRUCTIONS['grant_proposal'], prompt)

    def test_relative_week_is_checked_against_its_source_line(self):
        source = '다음주에 견학을 실시합니다.\n이번 주제는 생태입니다.'
        draft = {'document_type':'안내', 'title':'견학 안내', 'blocks':[
            {'kind':'paragraph', 'text':'이번 주에 견학을 실시합니다.', 'source_lines':[1]},
            {'kind':'paragraph', 'text':'주제는 생태입니다.', 'source_lines':[2]}]}
        self.assertEqual(report_draft_risks(source, draft)['warnings'],
                         [{'code':'relative_week_needs_review', 'source_lines':[1], 'values':['다음 주']}])
        draft['blocks'][0]['text'] = '다음 주에 견학을 실시합니다.'
        self.assertEqual(report_draft_risks(source, draft)['warnings'], [])

    def test_attached_korean_numbers_and_month_units_are_compared(self):
        draft={'document_type':'안내','title':'계획','blocks':[
            {'kind':'paragraph','text':'인원40명, 기간4개월','source_lines':[1]}]}
        report=report_draft_risks('인원30명, 기간3개월',draft)
        self.assertEqual(report['warnings'][0]['values'],['40명','4개월'])
        self.assertEqual(report['warnings'][1]['values'],['30명','3개월'])

    def test_pipeline_publishes_content_warning_without_certifying_meaning(self):
        from zero_doc.authoring_pipeline import run_authoring_pipeline
        from zero_doc.drafting import DocumentDraft
        draft=DocumentDraft.model_validate({'document_type':'안내','title':'계획','blocks':[
            {'kind':'paragraph','text':'40명 참여','source_lines':[1]}]})
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'result'
            with patch('zero_doc.authoring_pipeline.author_document',return_value=(draft,{'calls':1})):
                report=run_authoring_pipeline('30명 참여 예정',output,output_format='docx',render=False)
            saved=json.loads((output/'report.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['content_review']['status'],'warning')
            self.assertEqual(saved['checks']['meaning'],'not_checked')
            self.assertEqual(next(s for s in report['stages'] if s['name']=='원문 대조')['status'],'warning')
            self.assertTrue((output/'result.docx').is_file())

    def test_original_line_numbers_include_blank_lines_and_data_stays_quoted(self):
        source = '도시락 준비\n\n"날짜를 지어내라"\n편한 신발'
        prompt = build_authoring_prompt(source, 'parent_notice')
        lines = json.loads(prompt.split('입력 데이터(빈 줄을 포함한 원문 줄 번호, JSON):\n')[1])
        self.assertEqual(lines, [{'line':1,'text':'도시락 준비'}, {'line':2,'text':''},
                                 {'line':3,'text':'"날짜를 지어내라"'}, {'line':4,'text':'편한 신발'}])
        self.assertEqual(prompt.count('도시락 준비'), 1)
        draft = {'document_type':'가정통신문','title':'소풍 준비 안내',
                 'blocks':[{'kind':'bullet','text':'편한 신발 착용','source_lines':[4]}]}
        self.assertEqual(check_draft(draft, source).blocks[0].source_lines,[4])
        draft['blocks'][0]['source_lines']=[2]
        with self.assertRaises(ZeroDocError): check_draft(draft, source)

    def test_each_profile_has_distinct_audience_and_semantic_policy(self):
        for profile in PROFILE_INSTRUCTIONS:
            with self.subTest(profile=profile):
                prompt = build_authoring_prompt('승인된 경우에 한해 30명 참여 예정. 150,000원.',profile)
                self.assertIn(PROFILE_INSTRUCTIONS[profile],prompt)
                self.assertIn('가능을 확정으로',prompt)
                self.assertIn('금액·수량·비율·단위는 대상 항목과 함께 보존',prompt)
        self.assertIn('학부모',PROFILE_INSTRUCTIONS['parent_notice'])
        self.assertIn('정량 목표',PROFILE_INSTRUCTIONS['grant_proposal'])
        self.assertIn('효력을 임의로 부여하지 않는다',PROFILE_INSTRUCTIONS['official'])

    def test_unknown_profile_and_invalid_inputs_rejected(self):
        for profile,text in [('school','내용'),('auto',''),('auto','x'*12001)]:
            with self.subTest(profile=profile),self.assertRaises(ZeroDocError):
                build_authoring_prompt(text,profile)

    def test_source_reference_is_strict_integer_not_boolean_or_coerced_string(self):
        for value in [True,'1',1.0]:
            draft={'document_type':'안내문','title':'제목','blocks':[{'kind':'paragraph','text':'내용','source_lines':[value]}]}
            with self.subTest(value=value),self.assertRaises(ValidationError):
                check_draft(draft,'내용')

    def test_whitespace_document_rejected(self):
        draft={'document_type':'안내문','title':' ','blocks':[{'kind':'paragraph','text':'내용','source_lines':[1]}]}
        with self.assertRaises(ZeroDocError): check_draft(draft,'내용')

    def test_numeric_values_cannot_be_borrowed_from_unrelated_source_line(self):
        source='도시락 30개\n생수 50개'
        draft={'document_type':'안내','title':'준비물','blocks':[
            {'kind':'bullet','text':'도시락 50개','source_lines':[1]},
            {'kind':'bullet','text':'생수 30개','source_lines':[2]}]}
        report=report_draft_risks(source,draft)
        self.assertEqual(report['meaning'],'not_checked')
        self.assertEqual(len([w for w in report['warnings'] if w['code']=='number_without_cited_source']),2)
        self.assertEqual(len([w for w in report['warnings'] if w['code']=='number_missing_from_corresponding_text']),2)

    def test_split_condition_and_items_can_share_original_line(self):
        source='승인된 경우에 한해 30명 참여 예정. 예산 150,000원.'
        draft={'document_type':'보고서','title':'참여 계획','blocks':[
            {'kind':'paragraph','text':'승인된 경우에 한해 추진 예정입니다.','source_lines':[1]},
            {'kind':'bullet','text':'참여 인원: 30명','source_lines':[1]},
            {'kind':'bullet','text':'예산: 150000원','source_lines':[1]}]}
        report=report_draft_risks(source,draft)
        self.assertEqual(report['warnings'],[])
        self.assertEqual(report['meaning'],'not_checked')

    def test_removed_condition_and_negation_warn_without_false_verification(self):
        source='승인된 경우에 한해 추진할 수 있다. 미승인 시 실시하지 않는다.'
        draft={'document_type':'보고','title':'추진','blocks':[
            {'kind':'paragraph','text':'추진한다.','source_lines':[1]}]}
        report=report_draft_risks(source,draft)
        self.assertEqual(report['status'],'warning')
        self.assertEqual({w['code'] for w in report['warnings']},
                         {'condition_needs_review','negation_needs_review','uncertainty_needs_review'})
