import copy
import json
from pathlib import Path
import tempfile
import unittest
from lxml import etree as E
from zero_doc.templates import fill_template,validate_template
from zero_doc.services import Package,ZeroDocError,W

D=Path(__file__).resolve().parents[1]/'examples'/'school_event'
class TemplateTests(unittest.TestCase):
    def setUp(self):
        self.plan=json.loads((D/'plan.json').read_text(encoding='utf-8'))
        self.src=D/'original.docx'; self.ref=D/'reference_form.docx'
    def test_fill_and_preservation(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'output.docx'
            result=fill_template(self.src,self.ref,self.plan,out)
            self.assertEqual(validate_template(self.src,self.ref,self.plan,out)['checks']['exact_planned_package'],'pass')
            a,b=Package(self.ref),Package(out)
            for n in a.data:
                if n!='word/document.xml': self.assertEqual(a.data[n],b.data[n])
            self.assertEqual(E.tostring(a.roots['word/document.xml'].find('.//{'+W+'}tbl')),E.tostring(b.roots['word/document.xml'].find('.//{'+W+'}tbl')))
            self.assertNotIn('{{', ''.join(t.text or '' for t in b.roots['word/document.xml'].iter('{'+W+'}t')))
            # Every output slot inherits template properties, never source defaults.
            title=b.roots['word/document.xml'].find('.//{'+W+'}p')
            self.assertEqual(title.find('{'+W+'}pPr/{'+W+'}pStyle').get('{'+W+'}val'),'Title')
            with self.assertRaises(ZeroDocError): fill_template(self.src,self.ref,self.plan,out)
    def test_dry_run(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'output.docx'
            self.assertTrue(fill_template(self.src,self.ref,self.plan,out,True)['dry_run'])
            self.assertFalse(out.exists())
    def test_stale_template(self):
        self.plan['template_sha256']='0'*64
        with self.assertRaises(ZeroDocError): fill_template(self.src,self.ref,self.plan,dry_run=True)
    def test_unmapped(self):
        self.plan['slots'].pop()
        with self.assertRaisesRegex(ZeroDocError,'모두 매핑'): fill_template(self.src,self.ref,self.plan,dry_run=True)
    def test_duplicate(self):
        self.plan['slots'][1]['source_node_ids']=['p-0001']
        with self.assertRaises(ZeroDocError): fill_template(self.src,self.ref,self.plan,dry_run=True)
    def test_protected(self):
        self.plan['protected_node_ids'].append(self.plan['slots'][0]['target_id'])
        with self.assertRaises(ZeroDocError): fill_template(self.src,self.ref,self.plan,dry_run=True)
    def test_expected_text(self):
        self.plan['slots'][0]['expected_text']='wrong'
        with self.assertRaises(ZeroDocError): fill_template(self.src,self.ref,self.plan,dry_run=True)
    def test_tamper(self):
        self.assertEqual(validate_template(self.src,self.ref,self.plan,self.ref)['status'],'failed')

class RealSchoolTemplateTests(unittest.TestCase):
    def setUp(self):
        self.d=D.parent/'real_school_form'
        self.ref=D.parents[1]/'references'/'downloads'/'syu_club_plan.docx'
        if not self.ref.exists(): self.skipTest('External reference intentionally not bundled')
        self.plan=json.loads((self.d/'plan.json').read_text(encoding='utf-8'))
    def test_empty_cells_and_fixed_properties(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'filled.docx'
            fill_template(self.d/'original.docx',self.ref,self.plan,out)
            a,b=Package(self.ref),Package(out)
            for k in self.plan['protected_node_ids']:
                self.assertEqual(E.tostring(a.nodes[k][1]),E.tostring(b.nodes[k][1]))
            for slot in self.plan['slots']:
                before=a.nodes[slot['target_id']][1]; after=b.nodes[slot['target_id']][1]
                self.assertEqual(E.tostring(before.find('{'+W+'}pPr')),E.tostring(after.find('{'+W+'}pPr')))
            self.assertEqual(validate_template(self.d/'original.docx',self.ref,self.plan,out)['status'],'needs_review')
    def test_missing_required_field(self):
        self.plan['required_node_ids']=['p-0050']
        report=fill_template(self.d/'original.docx',self.ref,self.plan,dry_run=True)
        self.assertEqual(report['needs_input'],['p-0050'])
    def test_inline_table_layout(self):
        # Layout changes require explicit removal of paragraph protection in this test.
        self.plan['protected_node_ids']=[]
        self.plan['table_layout']=[{'table_index':0,'op':'inline_table'}]
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out.docx'
            fill_template(self.d/'original.docx',self.ref,self.plan,out)
            a,b=Package(self.ref),Package(out)
            self.assertIsNone(b.roots['word/document.xml'].find('.//{'+W+'}tbl').find('{'+W+'}tblPr/{'+W+'}tblpPr'))
            self.assertEqual(len(list(a.roots['word/document.xml'].iter('{'+W+'}tr'))),len(list(b.roots['word/document.xml'].iter('{'+W+'}tr'))))
            for k in self.plan['protected_node_ids']: self.assertEqual(E.tostring(a.nodes[k][1]),E.tostring(b.nodes[k][1]))
