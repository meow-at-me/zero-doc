"""Input/expected-output regression cases for template engine review rounds."""
from pathlib import Path
import tempfile
import unittest
import zipfile
from lxml import etree as E
from zero_doc.services import Package, ZeroDocError, W, HP, sha
from zero_doc.templates import fill_template


class TemplateAudit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def package(self, name, part, xml, extra=None):
        path = self.d/name
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr(part, xml)
            z.writestr('unknown.bin', b'opaque')
            for n, data in (extra or {}).items(): z.writestr(n,data)
        return path

    def docx(self, name, body):
        return self.package(name, 'word/document.xml', f'<w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>')

    def hwpx(self, body, extra=None):
        return self.package('template.hwpx', 'Contents/section0.xml', f'<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" xmlns:hp="{HP}">{body}</s:sec>',extra)

    def plan(self, src, ref, slots=None, **kw):
        return dict(schema_version='1',source_sha256=sha(src),template_sha256=sha(ref),slots=slots or [],**kw)

    def test_r1_docx_protected_row_height_rejected(self):
        src=self.docx('source.docx','<w:p/>')
        ref=self.docx('template.docx','<w:tbl><w:tr><w:tc><w:p><w:r><w:t>APPROVAL</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
        plan=self.plan(src,ref,protected_node_ids=['p-0001'],table_layout=[{'op':'inline_table','table_index':0,'row_min_heights_twips':{0:480}}])
        with self.assertRaises(ZeroDocError) as ctx:fill_template(src,ref,plan,dry_run=True)
        self.assertEqual(ctx.exception.code,'conflict')

    def test_r1_docx_expansion_reports_actual_ids(self):
        src=self.docx('source.docx',''.join(f'<w:p><w:r><w:t>{s}</w:t></w:r></w:p>' for s in ('A','B','C')))
        ref=self.docx('template.docx','<w:p><w:r><w:t>X</w:t></w:r></w:p><w:p><w:r><w:t>Y</w:t></w:r></w:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'X','source_node_ids':['p-0001','p-0002']},{'target_id':'p-0002','expected_text':'Y','source_node_ids':['p-0003']}])
        report=fill_template(src,ref,plan,self.d/'result.docx')
        self.assertEqual([m.get('result_node_id') for m in report['mappings']],['p-0001','p-0002','p-0003'])

    def test_r1_hwpx_required_empty_mapping_needs_input(self):
        src=self.docx('source.docx','<w:p><w:r><w:t/></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run><hp:t>placeholder</hp:t></hp:run></hp:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'placeholder','source_node_ids':['p-0001']}],required_node_ids=['p-0001'])
        report=fill_template(src,ref,plan,dry_run=True)
        self.assertEqual(report['needs_input'],['p-0001'])

    def test_r1_docx_required_empty_mapping_needs_input(self):
        src=self.docx('source.docx','<w:p><w:r><w:t/></w:r></w:p>')
        ref=self.docx('template.docx','<w:p><w:r><w:t>placeholder</w:t></w:r></w:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'placeholder','source_node_ids':['p-0001']}],required_node_ids=['p-0001'])
        self.assertEqual(fill_template(src,ref,plan,dry_run=True)['needs_input'],['p-0001'])

    def test_r2_hwpx_native_cell_protection(self):
        src=self.docx('source.docx','<w:p><w:r><w:t>NEW</w:t></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run><hp:tbl><hp:tr><hp:tc protect="1"><hp:subList><hp:p><hp:run><hp:t>OLD</hp:t></hp:run></hp:p></hp:subList></hp:tc></hp:tr></hp:tbl></hp:run></hp:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0002','expected_text':'OLD','source_node_ids':['p-0001']}])
        with self.assertRaises(ZeroDocError) as ctx:fill_template(src,ref,plan,dry_run=True)
        self.assertEqual(ctx.exception.code,'protected_slot')

    def test_r2_docx_unsupported_source_body_is_not_discarded(self):
        src=self.docx('source.docx','<w:p><w:r><w:t>A</w:t></w:r></w:p><w:altChunk/>')
        ref=self.docx('template.docx','<w:p><w:r><w:t>X</w:t></w:r></w:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'X','source_node_ids':['p-0001']}])
        with self.assertRaises(ZeroDocError) as ctx:fill_template(src,ref,plan,dry_run=True)
        self.assertEqual(ctx.exception.code,'unsupported_source')

    def test_r2_hwpx_new_text_node_satisfies_required_field(self):
        src=self.docx('source.docx','<w:p><w:r><w:t>A</w:t></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run/></hp:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'','source_node_ids':['p-0001']}],required_node_ids=['p-0001'])
        self.assertEqual(fill_template(src,ref,plan,dry_run=True)['needs_input'],[])

    def test_r2_hwpx_black_text_clones_shared_property(self):
        head='http://www.hancom.co.kr/hwpml/2011/head'
        header=f'<hh:head xmlns:hh="{head}"><hh:refList><hh:charProperties itemCnt="1"><hh:charPr id="7" textColor="#0000FF" height="1100"><hh:bold/></hh:charPr></hh:charProperties></hh:refList></hh:head>'
        src=self.docx('source.docx','<w:p><w:r><w:t>NEW</w:t></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run charPrIDRef="7"><hp:t>OLD</hp:t></hp:run></hp:p><hp:p><hp:run charPrIDRef="7"><hp:t>PROTECTED</hp:t></hp:run></hp:p>',{'Contents/header.xml':header})
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'OLD','source_node_ids':['p-0001'],'text_color':'#000000'}],protected_node_ids=['p-0002'])
        out=self.d/'out.hwpx';fill_template(src,ref,plan,out)
        pkg=Package(out);props=pkg.roots['Contents/header.xml'].find(f'.//{{{head}}}charProperties')
        self.assertEqual(props.get('itemCnt'),'2')
        self.assertEqual(props[0].get('textColor'),'#0000FF')
        self.assertEqual(props[1].get('textColor'),'#000000')
        self.assertEqual(props[1].get('height'),'1100')
        self.assertIsNotNone(props[1].find(f'{{{head}}}bold'))
        self.assertEqual(pkg.nodes['p-0002'][1].find(f'{{{HP}}}run').get('charPrIDRef'),'7')
        self.assertEqual(pkg.nodes['p-0001'][1].find(f'{{{HP}}}run').get('charPrIDRef'),props[1].get('id'))

    def test_r2_hwpx_missing_style_fails_without_output(self):
        src=self.docx('source.docx','<w:p><w:r><w:t>NEW</w:t></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run charPrIDRef="7"><hp:t>OLD</hp:t></hp:run></hp:p>')
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'OLD','source_node_ids':['p-0001'],'text_color':'#000000'}])
        with self.assertRaises(ZeroDocError) as ctx:fill_template(src,ref,plan,self.d/'out.hwpx')
        self.assertEqual(ctx.exception.code,'missing_style_definition')
        self.assertFalse((self.d/'out.hwpx').exists())

    def test_r2_black_style_reused_and_repeat_does_not_grow(self):
        head='http://www.hancom.co.kr/hwpml/2011/head'
        header=f'<hh:head xmlns:hh="{head}"><hh:refList><hh:charProperties itemCnt="1"><hh:charPr id="0" textColor="#0000FF" height="1000"/></hh:charProperties></hh:refList></hh:head>'
        src=self.docx('source.docx','<w:p><w:r><w:t>A</w:t></w:r></w:p><w:p><w:r><w:t>B</w:t></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run charPrIDRef="0"><hp:t>X</hp:t></hp:run></hp:p><hp:p><hp:run charPrIDRef="0"><hp:t>Y</hp:t></hp:run></hp:p>',{'Contents/header.xml':header})
        slots=[{'target_id':f'p-{i:04d}','expected_text':old,'source_node_ids':[f'p-{i:04d}'],'text_color':'#000000'} for i,old in enumerate(('X','Y'),1)]
        plan=self.plan(src,ref,slots)
        out=self.d/'out.hwpx';fill_template(src,ref,plan,out)
        pkg=Package(out);props=pkg.roots['Contents/header.xml'].find(f'.//{{{head}}}charProperties')
        self.assertEqual(len(props),2)
        self.assertEqual([v[1].find(f'{{{HP}}}run').get('charPrIDRef') for v in pkg.nodes.values()],['1','1'])
        plan['template_sha256']=sha(out)
        for slot,value in zip(plan['slots'],('A','B')):slot['expected_text']=value
        repeated=self.d/'repeat.hwpx';report=fill_template(src,out,plan,repeated)
        self.assertEqual(Package(out).data,Package(repeated).data)
        self.assertEqual(report['style_changes'],[])

    def test_r2_malformed_style_count_rejected(self):
        head='http://www.hancom.co.kr/hwpml/2011/head'
        src=self.docx('source.docx','<w:p><w:r><w:t>A</w:t></w:r></w:p>')
        ref=self.hwpx('<hp:p><hp:run charPrIDRef="0"><hp:t>X</hp:t></hp:run></hp:p>',{'Contents/header.xml':f'<hh:head xmlns:hh="{head}"><hh:charProperties itemCnt="9"><hh:charPr id="0" textColor="#0000FF"/></hh:charProperties></hh:head>'})
        plan=self.plan(src,ref,[{'target_id':'p-0001','expected_text':'X','source_node_ids':['p-0001'],'text_color':'#000000'}])
        with self.assertRaises(ZeroDocError) as ctx:fill_template(src,ref,plan,dry_run=True)
        self.assertEqual(ctx.exception.code,'invalid_style_definitions')
