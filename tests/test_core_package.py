"""Small synthetic packages exercise reader behavior, not application compliance."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from zero_doc.services import Package, ZeroDocError, W, HP

HS = 'http://www.hancom.co.kr/hwpml/2011/section'
OPF = 'http://www.idpf.org/2007/opf/'


def section(text):
    return f'<s:sec xmlns:s="{HS}" xmlns:p="{HP}"><p:p><p:run><p:t>{text}</p:t></p:run></p:p></s:sec>'


def archive(path, entries):
    with zipfile.ZipFile(path, 'w') as z:
        for name, value in entries.items(): z.writestr(name, value)


class PackageContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def assert_code(self, path, code):
        with self.assertRaises(ZeroDocError) as ctx: Package(path)
        self.assertEqual(ctx.exception.code, code)

    def test_invalid_zip_is_structured_input_error(self):
        p = self.d/'bad.docx'; p.write_bytes(b'not a zip')
        self.assert_code(p, 'invalid_package')

    def test_invalid_xml_is_structured_input_error(self):
        p = self.d/'bad.docx'; archive(p, {'word/document.xml':'<unclosed>'})
        self.assert_code(p, 'invalid_xml')

    def test_wrong_document_root_is_rejected(self):
        p = self.d/'bad.docx'; archive(p, {'word/document.xml':'<unrelated/>'})
        self.assert_code(p, 'invalid_package')

    def test_hwpx_numeric_section_fallback(self):
        p = self.d/'numbers.hwpx'
        archive(p, {'Contents/section10.xml':section('ten'), 'Contents/section2.xml':section('two')})
        self.assertEqual([n['text'] for n in Package(p).inspect()['nodes']], ['two','ten'])

    def test_hwpx_spine_controls_order(self):
        p = self.d/'spine.hwpx'
        manifest = f'<opf:package xmlns:opf="{OPF}"><opf:manifest><opf:item id="a" href="Contents/section0.xml"/><opf:item id="b" href="Contents/section1.xml"/></opf:manifest><opf:spine><opf:itemref idref="b"/><opf:itemref idref="a"/></opf:spine></opf:package>'
        archive(p, {'Contents/section0.xml':section('first filename'), 'Contents/section1.xml':section('first spine'), 'Contents/content.hpf':manifest})
        self.assertEqual([n['text'] for n in Package(p).inspect()['nodes']], ['first spine','first filename'])

    def test_hwpx_dangling_spine_is_rejected(self):
        p = self.d/'dangling.hwpx'
        manifest = f'<opf:package xmlns:opf="{OPF}"><opf:manifest/><opf:spine><opf:itemref idref="missing"/></opf:spine></opf:package>'
        archive(p, {'Contents/section0.xml':section('text'), 'Contents/content.hpf':manifest})
        self.assert_code(p, 'invalid_spine')

    def test_doctype_rejected_without_resolving_entities(self):
        p = self.d/'entity.docx'
        archive(p, {'word/document.xml':f'<!DOCTYPE document [<!ENTITY x SYSTEM "file:///must-not-open">]><w:document xmlns:w="{W}"><w:body/></w:document>'})
        self.assert_code(p, 'unsafe_xml')
