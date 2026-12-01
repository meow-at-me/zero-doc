import copy
from pathlib import Path
import tempfile
import unittest
import zipfile
from lxml import etree as E
from zero_doc.services import Package, ZeroDocError, HP, W, sha, inspected_text
from zero_doc.templates import fill_template, validate_template


class HwpxTemplateTests(unittest.TestCase):
    def test_compact_only_repeated_spacers_between_filled_sections(self):
        from zero_doc.hwpx_templates import redundant_body_spacers
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'form.hwpx'
            paragraphs = [
                ('', '채운 문단'), ('', ''), ('', ''), ('', '다음 제목'), ('', '채운 문단'),
                ('', ''), ('pageBreak="1"', ''), ('', '별도 페이지'), ('', '채운 문단'),
                ('', ''), ('', ''), ('', '서명'), ('', ''),
            ]
            contents = ''.join(f'<hp:p {attrs}><hp:run><hp:t>{text}</hp:t></hp:run></hp:p>'
                               for attrs, text in paragraphs)
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('Contents/section0.xml',
                    f'<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" xmlns:hp="{HP}">{contents}</s:sec>')
            package = Package(path)
            fields = {'p-0001', 'p-0005', 'p-0009'}
            self.assertEqual(list(redundant_body_spacers(package, fields, fields)), ['p-0003'])
            self.assertEqual(list(redundant_body_spacers(package, fields, fields | {'p-0003'})), [])

    def test_inline_space_and_break_tails_are_not_lost(self):
        t = E.fromstring(f'<hp:t xmlns:hp="{HP}">산출근거<hp:fwSpace/>부품 10개<hp:lineBreak/>100원</hp:t>')
        self.assertEqual(inspected_text(t), '산출근거\u3000부품 10개\n100원')

    def add_spacer(self, text='', page_break='0'):
        pkg = Package(self.template)
        root = pkg.roots['Contents/section0.xml']
        p = E.Element(f'{{{HP}}}p', pageBreak=page_break)
        r = E.SubElement(p, f'{{{HP}}}run')
        E.SubElement(r, f'{{{HP}}}t').text = text
        root.insert(0,p)
        with zipfile.ZipFile(self.template,'w') as z:
            z.writestr('Contents/section0.xml',E.tostring(root))
            z.writestr('unknown.bin',b'keep')
        self.plan['template_sha256'] = sha(self.template)
        self.plan['slots'][0]['target_id'] = 'p-0003'
        self.plan['hwpx_layout'] = [{'op':'remove_empty_paragraph','target_id':'p-0001','expected_text':text}]

    def test_remove_spacer_and_update_mapping(self):
        self.add_spacer('  ')
        report = fill_template(self.source,self.template,self.plan,self.out)
        self.assertEqual(report['mappings'][0]['result_node_id'],'p-0002')
        self.assertEqual(len(Package(self.out).nodes),2)
        self.assertEqual(validate_template(self.source,self.template,self.plan,self.out)['checks']['exact_planned_package'],'pass')

    def test_layout_preserves_explicit_page_break(self):
        self.add_spacer(page_break='1')
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source,self.template,self.plan,self.out)
        self.assertEqual(ctx.exception.code,'unsafe_layout_target')
        self.assertFalse(self.out.exists())

    def test_layout_cannot_delete_nonempty_or_protected(self):
        self.add_spacer('important')
        with self.assertRaises(ZeroDocError): fill_template(self.source,self.template,self.plan,self.out)
        self.plan['protected_node_ids'] = ['p-0001']
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source,self.template,self.plan,self.out)
        self.assertEqual(ctx.exception.code,'conflict')

    def test_layout_rejects_table_container(self):
        self.plan['hwpx_layout'] = [{'op':'remove_empty_paragraph','target_id':'p-0001','expected_text':''}]
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source,self.template,self.plan,self.out)
        self.assertEqual(ctx.exception.code,'unsafe_layout_target')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.source, self.template, self.out = d/'source.docx', d/'template.hwpx', d/'output.hwpx'
        with zipfile.ZipFile(self.source, 'w') as z:
            z.writestr('word/document.xml', f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>조건 유지 100원</w:t></w:r></w:p></w:body></w:document>')
        with zipfile.ZipFile(self.template, 'w') as z:
            z.writestr('Contents/section0.xml', f'<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" xmlns:hp="{HP}"><hp:p><hp:run><hp:tbl><hp:tr><hp:tc><hp:subList><hp:p paraPrIDRef="2"><hp:run charPrIDRef="3"><hp:t>예시 </hp:t></hp:run><hp:run charPrIDRef="4"><hp:t>50원</hp:t></hp:run><hp:linesegarray/></hp:p></hp:subList></hp:tc></hp:tr></hp:tbl></hp:run></hp:p></s:sec>')
            z.writestr('unknown.bin', b'keep')
        self.plan = {'schema_version':'1', 'source_sha256':sha(self.source), 'template_sha256':sha(self.template),
                     'slots':[{'target_id':'p-0002','expected_text':'예시 50원','source_node_ids':['p-0001'], 'run_texts':['조건 유지 ', '100원']}]}

    def test_preserves_styles_and_removes_stale_layout(self):
        fill_template(self.source, self.template, self.plan, self.out)
        p = Package(self.out)
        self.assertEqual(p.data['unknown.bin'], b'keep')
        n = p.nodes['p-0002'][1]
        self.assertEqual([r.get('charPrIDRef') for r in n.findall(f'{{{HP}}}run')], ['3','4'])
        self.assertEqual(n.get('paraPrIDRef'), '2')
        self.assertIsNone(n.find(f'{{{HP}}}linesegarray'))
        self.assertEqual(validate_template(self.source, self.template, self.plan, self.out)['checks']['exact_planned_package'],'pass')
        self.assertEqual(Package(self.template).inspect()['nodes'][0]['text'], '')

    def test_ancestor_protection(self):
        self.plan['protected_node_ids'] = ['p-0001']
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source, self.template, self.plan, self.out)
        self.assertEqual(ctx.exception.code, 'conflict')
        self.assertFalse(self.out.exists())

    def test_rejects_lossy_run_mapping(self):
        self.plan['slots'][0]['run_texts'] = ['조건 삭제 ', '100원']
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source, self.template, self.plan, self.out)
        self.assertEqual(ctx.exception.code, 'run_mapping_mismatch')

    def test_requires_explicit_mixed_run_mapping(self):
        del self.plan['slots'][0]['run_texts']
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source, self.template, self.plan, self.out)
        self.assertEqual(ctx.exception.code, 'run_mapping_required')

    def test_stale_template(self):
        self.plan['template_sha256'] = '0'*64
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source, self.template, self.plan, self.out)
        self.assertEqual(ctx.exception.code, 'stale_plan')

    def test_unmapped_source(self):
        self.plan['slots'] = []
        with self.assertRaises(ZeroDocError) as ctx: fill_template(self.source, self.template, self.plan, self.out)
        self.assertEqual(ctx.exception.code, 'unmapped_content')

    def test_dry_run_no_output(self):
        fill_template(self.source, self.template, self.plan, self.out, dry_run=True)
        self.assertFalse(self.out.exists())

    def test_tampered_result(self):
        self.assertEqual(validate_template(self.source, self.template, self.plan, self.template)['status'], 'failed')

    def test_empty_cell_inherits_run_style(self):
        a = Package(self.template)
        p = a.nodes['p-0002'][1]
        for c in list(p): p.remove(c)
        E.SubElement(p, f'{{{HP}}}run', charPrIDRef='9')
        with zipfile.ZipFile(self.template, 'w') as z:
            z.writestr('Contents/section0.xml', E.tostring(a.roots['Contents/section0.xml']))
            z.writestr('unknown.bin', b'keep')
        self.plan['template_sha256'] = sha(self.template)
        self.plan['slots'][0].update(expected_text='', run_texts=['조건 유지 100원'])
        fill_template(self.source, self.template, self.plan, self.out)
        result = Package(self.out).nodes['p-0002'][1]
        self.assertEqual(result.find(f'{{{HP}}}run').get('charPrIDRef'), '9')
        self.assertEqual(result.find(f'{{{HP}}}run/{{{HP}}}t').text, '조건 유지 100원')
