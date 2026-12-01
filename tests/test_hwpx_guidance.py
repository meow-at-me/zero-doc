import tempfile
import unittest
import zipfile
from pathlib import Path
from lxml import etree as E
from zero_doc.package import HP, W, Package, ZeroDocError, sha
from zero_doc.templates import fill_template, validate_template


class GuidanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source, self.template, self.output = [Path(self.tmp.name)/name for name in
                                                  ('source.docx', 'template.hwpx', 'out.hwpx')]
        with zipfile.ZipFile(self.source, 'w') as z:
            z.writestr('word/document.xml', f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Actual 100</w:t></w:r></w:p></w:body></w:document>')
        self.xml = f'<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" xmlns:hp="{HP}"><hp:p><hp:run><hp:tbl><hp:tr><hp:tc protect="0"><hp:subList><hp:p><hp:run><hp:t>Example<hp:lineBreak/>only</hp:t></hp:run></hp:p></hp:subList></hp:tc></hp:tr></hp:tbl><hp:t/></hp:run></hp:p><hp:p><hp:run><hp:t>Old<hp:fwSpace/>50</hp:t></hp:run><hp:linesegarray/></hp:p></s:sec>'
        self.write_template()
        self.plan = {'schema_version': '1', 'source_sha256': sha(self.source),
                     'template_sha256': sha(self.template), 'slots': [
                         {'target_id': 'p-0003', 'expected_text': 'Old\u300050', 'source_node_ids': ['p-0001']}],
                     'hwpx_layout': [{'op': 'remove_guidance_table', 'target_id': 'p-0001',
                                      'expected_text': 'Example\nonly', 'reason': 'Explicit example guidance removal'}]}

    def write_template(self):
        with zipfile.ZipFile(self.template, 'w') as z:
            z.writestr('Contents/section0.xml', self.xml)
            z.writestr('unknown.bin', b'preserve')

    def change(self, old, new):
        self.xml = self.xml.replace(old, new)
        self.write_template()
        self.plan['template_sha256'] = sha(self.template)

    def reject(self, code):
        with self.assertRaises(ZeroDocError) as ctx:
            fill_template(self.source, self.template, self.plan, self.output)
        self.assertEqual(ctx.exception.code, code)
        self.assertFalse(self.output.exists())

    def test_remove_and_inline_replace_remap_validate(self):
        report = fill_template(self.source, self.template, self.plan, self.output)
        result = Package(self.output)
        self.assertEqual(result.inspect()['nodes'][1]['text'], 'Actual 100')
        self.assertEqual(report['mappings'][0]['result_node_id'], 'p-0002')
        self.assertEqual(report['removed_guidance_tables'][0]['removed_node_ids'], ['p-0002'])
        self.assertEqual(report['retained_template_text_nodes'], [])
        self.assertEqual(result.data['unknown.bin'], b'preserve')
        self.assertEqual(validate_template(self.source, self.template, self.plan, self.output)['checks']['exact_planned_package'], 'pass')

    def test_caller_descendant_protection(self):
        self.plan['protected_node_ids'] = ['p-0002']
        self.reject('conflict')

    def test_native_cell_protection(self):
        self.change('protect="0"', 'protect="1"')
        self.reject('protected_slot')

    def test_required_descendant(self):
        self.plan['required_node_ids'] = ['p-0002']
        self.reject('conflict')

    def test_mapped_descendant_is_not_deleted(self):
        self.plan['slots'][0].update(target_id='p-0002', expected_text='Example\nonly')
        self.reject('conflict')

    def test_original_and_dry_run_preserved(self):
        original = self.template.read_bytes()
        fill_template(self.source, self.template, self.plan, self.output, dry_run=True)
        self.assertEqual(self.template.read_bytes(), original)
        self.assertFalse(self.output.exists())

    def test_inline_writer_keeps_all_tails_and_controls(self):
        from zero_doc.hwpx_inline import write_text
        from zero_doc.package import inspected_text
        t = E.fromstring(f'<hp:t xmlns:hp="{HP}">Old<hp:fwSpace/>tail</hp:t>')
        value = 'A\u3000B\u00a0C\nD\nE'
        write_text(t, value)
        self.assertEqual(inspected_text(t), value)
        self.assertEqual([E.QName(c).localname for c in t], ['fwSpace', 'nbSpace', 'lineBreak', 'lineBreak'])
        original = E.tostring(t)
        write_text(t, value)
        self.assertEqual(E.tostring(t), original)

    def test_nested_data_blocked(self):
        self.change('<hp:t>Example', '<hp:tbl/><hp:t>Example')
        self.reject('unsafe_layout_target')

    def test_unknown_object_blocked(self):
        self.change('<hp:t>Example', '<hp:pic/><hp:t>Example')
        self.reject('unsafe_layout_target')

    def test_full_expected_text_required(self):
        self.plan['hwpx_layout'][0]['expected_text'] = 'Example'
        self.reject('expected_text_mismatch')

    def test_duplicate_removal(self):
        self.plan['hwpx_layout'].append(dict(self.plan['hwpx_layout'][0]))
        self.reject('conflict')

    def test_unknown_inline_control_blocked(self):
        self.change('<hp:fwSpace/>', '<hp:unknown/>')
        self.reject('unsupported_slot')

    def test_noop_preserves_inline_xml(self):
        self.plan['hwpx_layout'] = []
        with zipfile.ZipFile(self.source, 'w') as z:
            z.writestr('word/document.xml', f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Old\u300050</w:t></w:r></w:p></w:body></w:document>')
        self.plan['source_sha256'] = sha(self.source)
        fill_template(self.source, self.template, self.plan, self.output)
        self.assertEqual(Package(self.output).data, Package(self.template).data)
