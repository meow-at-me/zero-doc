import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from lxml import etree as E
from pydantic import ValidationError
from zero_doc.services import Package, ZeroDocError, W, sha, apply, validate
from zero_doc.models import Plan


class PatchContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name); self.src = self.d/'source.docx'; self.out = self.d/'result.docx'
        self.write_source()

    def write_source(self, styled=False):
        props = '<w:pPr><w:pStyle w:val="Body"/><w:spacing w:after="120"/></w:pPr>' if styled else ''
        runprops = '<w:rPr><w:b/><w:color w:val="000000"/></w:rPr>' if styled else ''
        xml = f'<w:document xmlns:w="{W}"><w:body><w:p>{props}<w:r>{runprops}<w:t>Before 100</w:t></w:r></w:p></w:body></w:document>'
        with zipfile.ZipFile(self.src,'w') as z:
            z.comment = b'original package comment'
            z.writestr('word/document.xml',xml)
            z.writestr('opaque.bin',b'opaque data')
        self.plan = {'schema_version':'1','source_sha256':sha(self.src),'operations':[
            {'op':'replace_text','target_id':'p-0001','expected_text':'Before 100','text':'After 100','reason':'test'}]}

    def test_plain_text_edit_preserves_style_properties(self):
        self.write_source(styled=True)
        apply(self.src,self.plan,self.out)
        before,after = Package(self.src),Package(self.out)
        for name in ('pPr','rPr'):
            self.assertEqual(E.tostring(before.nodes['p-0001'][1].find('.//{'+W+'}'+name)),E.tostring(after.nodes['p-0001'][1].find('.//{'+W+'}'+name)))
        self.assertEqual(validate(self.src,self.out,self.plan)['status'],'needs_review')

    def test_unknown_protected_id_is_not_silently_ignored(self):
        self.plan['protected_node_ids'] = ['p-9999']
        with self.assertRaises(ZeroDocError) as ctx: apply(self.src,self.plan,self.out)
        self.assertEqual(ctx.exception.code,'target_missing')
        self.assertFalse(self.out.exists())

    def test_invalid_xml_control_rejected_by_schema(self):
        self.plan['operations'][0]['text'] = 'invalid\x00text'
        with self.assertRaises(ValidationError): Plan.model_validate(self.plan)

    def test_package_comment_is_preserved(self):
        apply(self.src,self.plan,self.out)
        with zipfile.ZipFile(self.out) as z: self.assertEqual(z.comment,b'original package comment')

    def test_publish_failure_cleans_temporary_files(self):
        before = set(self.d.iterdir())
        with patch('os.link',side_effect=OSError('injected publication failure')):
            with self.assertRaises(OSError): apply(self.src,self.plan,self.out)
        self.assertEqual(set(self.d.iterdir()),before)

    def test_tampering_in_untouched_part_fails_validation(self):
        apply(self.src,self.plan,self.out)
        parts=Package(self.out).data
        parts['opaque.bin'] = b'tampered'
        with zipfile.ZipFile(self.out,'w') as z:
            for name,data in parts.items(): z.writestr(name,data)
        self.assertEqual(validate(self.src,self.out,self.plan)['status'],'failed')

    def test_inspection_hash_describes_snapshot(self):
        pkg = Package(self.src); expected=sha(self.src)
        self.src.write_bytes(b'changed after reading')
        self.assertEqual(pkg.inspect()['source_sha256'],expected)

    def test_format_only_change_rejected(self):
        self.plan['mode']='format_only'
        with self.assertRaises(ZeroDocError) as ctx: apply(self.src,self.plan,self.out)
        self.assertEqual(ctx.exception.code,'mode_violation')

    def test_expected_text_mismatch_is_transactional(self):
        self.plan['operations'][0]['expected_text']='wrong'
        with self.assertRaises(ZeroDocError) as ctx: apply(self.src,self.plan,self.out)
        self.assertEqual(ctx.exception.code,'expected_text_mismatch')
        self.assertFalse(self.out.exists())

    def test_stale_plan_cannot_double_apply(self):
        apply(self.src,self.plan,self.out)
        with self.assertRaises(ZeroDocError) as ctx: apply(self.out,self.plan,self.d/'twice.docx')
        self.assertEqual(ctx.exception.code,'stale_plan')
