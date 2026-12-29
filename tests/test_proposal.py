import copy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from zero_doc.proposal import Contract, prepare_proposal, check_contract, compliance_report
from zero_doc.pipeline import run_pipeline
from zero_doc.call_intake import attachment_links, iris_url, unpack_documents
from zero_doc.package import ZeroDocError

D = Path(__file__).resolve().parents[1] / 'examples/school_event'


class ProposalTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((D/'plan.json').read_text(encoding='utf-8'))
        self.contract = {'template_sha256': self.plan['template_sha256'], 'reviewed': True,
                         'fields': [{'node_id': s['target_id'], 'expected_text': s['expected_text']}
                                    for s in self.plan['slots']]}

    def check(self):
        return check_contract(D/'original.docx', D/'reference_form.docx', self.plan, self.contract)

    def test_prepare_never_approves_guessed_slots(self):
        report = prepare_proposal(D/'reference_form.docx', [D/'original.docx'])
        self.assertFalse(report['contract']['reviewed'])
        self.assertEqual(report['contract']['fields'], [])

    def test_valid_contract_published_with_result(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)/'run'
            r = run_pipeline(D/'original.docx', self.plan, out, D/'reference_form.docx', contract=self.contract)
            self.assertEqual(r['status'], 'needs_review')
            self.assertFalse(json.loads((out/'compliance.json').read_text(encoding='utf-8'))['submission_ready'])

    def test_unreviewed_and_stale(self):
        for change in ({'reviewed': False}, {'template_sha256': '0'*64}):
            with self.subTest(change=change):
                original = copy.deepcopy(self.contract)
                self.contract.update(change)
                with self.assertRaises(ZeroDocError): self.check()
                self.contract = original

    def test_unknown_target(self):
        self.contract['fields'].pop()
        with self.assertRaisesRegex(ZeroDocError, '승인되지'): self.check()

    def test_required_mapping(self):
        self.plan['slots'].pop()
        with self.assertRaisesRegex(ZeroDocError, '누락'): self.check()

    def test_character_limit(self):
        self.contract['fields'][0]['max_chars'] = 1
        with self.assertRaisesRegex(ZeroDocError, '글자 수'): self.check()

    def test_layout_change(self):
        self.plan['hwpx_layout'] = [{'op': 'remove_guidance_table'}]
        with self.assertRaisesRegex(ZeroDocError, '레이아웃'): self.check()

    def test_page_limit_requires_render_evidence(self):
        c = Contract(**self.contract, whole_document_max_pages=2)
        self.assertEqual(compliance_report(c, [], {'pages': 1})['page_check']['status'], 'not_checked')
        for pages, expected in ((2, 'pass'), (3, 'fail')):
            r = compliance_report(c, [], {'pages': pages, 'checks': {'pdf_reopen': 'pass'}})
            self.assertEqual(r['page_check']['status'], expected)

    def test_bad_contract_publishes_nothing(self):
        self.contract['reviewed'] = False
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)/'run'
            with self.assertRaises(ZeroDocError):
                run_pipeline(D/'original.docx', self.plan, out, D/'reference_form.docx', contract=self.contract)
            self.assertFalse(out.exists())

    def test_cross_check_requires_amounts_in_reviewed_cells(self):
        self.contract['budget_sums'] = [{'total':{'node_id':'p-0001'},
                                        'parts':[{'node_id':'p-0017','won_per_unit':1000}]}]
        with self.assertRaises(ZeroDocError) as raised:
            self.check()
        self.assertEqual(raised.exception.code,'budget_amount')

    def test_section_without_unique_boundaries_is_not_checked(self):
        from unittest.mock import patch
        c = Contract(**self.contract,section_limits=[{'first':'title','last':'end','max_pages':1}])
        with patch('zero_doc.pdf_reader.open_pdf') as opened:
            from unittest.mock import Mock
            opened.return_value.__enter__.return_value=[
                Mock(get_text=lambda:'title'),Mock(get_text=lambda:'title end')]
            r=compliance_report(c,[],{'pages':2,'checks':{'pdf_reopen':'pass'}},'render.pdf')
        self.assertEqual(r['section_checks'][0]['status'],'not_checked')

    def test_unmatched_citation_rejected(self):
        self.contract['rule_sources']=[dict(rule='fields',rule_sha256='0'*64,source_sha256='0'*64,
            locator='p-0001',quote='quoted text',candidate_id='0'*64,reviewer='test')]
        with self.assertRaises(ZeroDocError) as raised:
            self.check()
        self.assertEqual(raised.exception.code,'stale_rule_source')

    def test_author_cannot_publish_an_unquoted_value(self):
        from unittest.mock import patch
        from zero_doc.proposal_author import write_proposal
        raw={'fields':[{'node_id':'p-0001','value':'invented','quote':'memo'}],'questions':[]}
        with tempfile.TemporaryDirectory() as t, patch('zero_doc.proposal_author.structured_authoring',return_value=(raw,{})):
            with self.assertRaises(ZeroDocError) as raised:
                write_proposal(D/'reference_form.docx',self.contract,'memo',Path(t)/'out')
            self.assertEqual(raised.exception.code,'ungrounded_field')
            self.assertFalse((Path(t)/'out').exists())

    def test_partial_explicit_memo_returns_missing_fields_without_calling_model(self):
        from unittest.mock import patch
        from zero_doc.proposal_author import write_proposal
        with tempfile.TemporaryDirectory() as t, patch('zero_doc.proposal_author.structured_authoring') as model:
            report=write_proposal(D/'reference_form.docx',self.contract,'p-0001 = 신청 예시',Path(t)/'out')
            self.assertEqual(report['status'],'needs_input')
            self.assertIn('p-0009',report['missing_fields'])
            model.assert_not_called()
            self.assertFalse((Path(t)/'out').exists())


class IntakeTests(unittest.TestCase):
    def test_reject_external_sources(self):
        for url in ('http://www.iris.go.kr/x', 'https://evil.test/x', 'https://www.iris.go.kr@evil.test/x'):
            with self.assertRaises(ZeroDocError): iris_url(url)

    def test_attachment_ids_are_encoded(self):
        page = b'''<a href="javascript:f_bsnsAncm_downloadAtchFile('a+b/==','c==','form.pdf' ,'12');">file</a>'''
        links = attachment_links(page)
        self.assertIn('a%2Bb%2F%3D%3D', links[0]['url'])

    def test_archive_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/'bad.zip'
            with zipfile.ZipFile(p, 'w') as z: z.writestr('../bad.txt', 'bad')
            with self.assertRaises(ZeroDocError): unpack_documents(p, Path(t)/'out')
            self.assertFalse((Path(t)/'out').exists())
