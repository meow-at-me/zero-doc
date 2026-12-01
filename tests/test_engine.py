import tempfile
import unittest
from pathlib import Path
import zipfile
from zero_doc.services import Package, apply, validate, sha, ZeroDocError, W, HP

class EngineTests(unittest.TestCase):
    def test_matrix(self):
        with tempfile.TemporaryDirectory() as d:
            for kind,ns in [('docx',W),('hwpx',HP)]:
                for i,text in enumerate(['학교 행사 운영 계획','승인된 경우에 한해 추진 예정','예산 100,000원','2026. 11. 6.','참여하지 않을 수 있다','Korean 교육 30명']):
                    src=Path(d)/f'{kind}{i}.{kind}'
                    part='word/document.xml' if kind=='docx' else 'Contents/section0.xml'
                    xml=f'<w:document xmlns:w="{ns}"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>' if kind=='docx' else f'<s:sec xmlns:s="http://www.hancom.co.kr/hwpml/2011/section" xmlns:w="{ns}"><w:p><w:run><w:t>{text}</w:t></w:run></w:p></s:sec>'
                    with zipfile.ZipFile(src,'w') as z:
                        z.writestr(part,xml)
                        z.writestr('opaque.bin',b'preserve me')
                    plan={'schema_version':'1','source_sha256':sha(src),'operations':[]}
                    out=Path(d)/f'roundtrip{kind}{i}.{kind}'
                    apply(src,plan,out)
                    self.assertEqual(Package(src).data,Package(out).data)
                    plan['operations']=[{'op':'replace_text','target_id':'p-0001','expected_text':text,'text':text+' 안내','reason':'test'}]
                    self.assertTrue(apply(src,plan,dry_run=True)['dry_run'])
                    out=Path(d)/f'edit{kind}{i}.{kind}'
                    apply(src,plan,out)
                    self.assertEqual(validate(src,out,plan)['status'],'needs_review')
                    with self.assertRaises(ZeroDocError): apply(out,plan,dry_run=True)
                    plan['protected_node_ids']=['p-0001']
                    with self.assertRaises(ZeroDocError): apply(src,plan,dry_run=True)
                    plan['protected_node_ids']=[]
                    plan['mode']='format_only'
                    with self.assertRaises(ZeroDocError): apply(src,plan,dry_run=True)
    def test_zip_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.docx'
            with zipfile.ZipFile(p,'w') as z: z.writestr('../evil.xml','<x/>')
            with self.assertRaises(ZeroDocError): Package(p)

if __name__=='__main__': unittest.main()
