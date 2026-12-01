"""Bridge contracts: publication, fidelity rejection, timeout and binary protections."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from zero_doc.hwp_bridge import convert_document, _hwp_preflight, _execute_worker, _empty_hwp_script, _texts
from zero_doc.package import ZeroDocError, sha

SOURCE=Path(__file__).resolve().parents[1]/'examples/school_event/original.docx'


class HwpBridgeTests(unittest.TestCase):
    def test_anchored_table_precedes_its_parent_paragraph_text(self):
        import zipfile
        path=self.folder/'anchored.hwpx'
        hp='http://www.hancom.co.kr/hwpml/2011/paragraph'
        xml=f'''<hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" xmlns:hp="{hp}">
        <hp:p><hp:run><hp:tbl><hp:tr><hp:tc><hp:subList><hp:p><hp:run><hp:t>결재란</hp:t></hp:run></hp:p>
        </hp:subList></hp:tc></hp:tr></hp:tbl><hp:t>제목</hp:t></hp:run></hp:p></hs:sec>'''
        with zipfile.ZipFile(path,'w') as z:z.writestr('Contents/section0.xml',xml)
        self.assertEqual(_texts(path),['결재란','제목'])

    def test_only_empty_script_structure_accepted_with_valid_deflate_trailer(self):
        import zlib
        empty=b'\0'*16+b'\xff'*4
        def compressed(data):
            encoder=zlib.compressobj(wbits=-15)
            return encoder.compress(data)+encoder.flush()+struct.pack('<II',zlib.crc32(data),len(data))
        self.assertTrue(_empty_hwp_script(empty,False))
        self.assertTrue(_empty_hwp_script(compressed(empty),True))
        for data in [empty+b'x',b'x'+empty[1:],b'\0'*20]:
            self.assertFalse(_empty_hwp_script(data,False))
            self.assertFalse(_empty_hwp_script(compressed(data),True))
        self.assertFalse(_empty_hwp_script(compressed(empty)[:-1]+b'x',True))
        self.assertFalse(_empty_hwp_script(compressed(b'x'*100000),True))

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name);self.out=self.folder/'result.hwpx'

    def fake_worker(self,job,timeout):
        # A minimal genuine HWPX-like fixture exercises package/text checks, not Hancom.
        import zipfile
        from lxml import etree as E
        from zero_doc.package import Package
        ns='http://www.hancom.co.kr/hwpml/2011/section'
        hp='http://www.hancom.co.kr/hwpml/2011/paragraph'
        root=E.Element('{'+ns+'}sec')
        for n in Package(SOURCE).inspect()['nodes']:
            p=E.SubElement(root,'{'+hp+'}p');r=E.SubElement(p,'{'+hp+'}run')
            E.SubElement(r,'{'+hp+'}t').text=n['text']
        for target in ['baseline.hwpx','roundtrip.hwpx']:
            with zipfile.ZipFile(Path(job['work'])/target,'w') as z:
                z.writestr('Contents/section0.xml',E.tostring(root))
        shutil.copyfile(Path(job['work'])/'roundtrip.hwpx',job['output'])
        return {'status':'ok','backend_version':'test-double'}

    def test_reopen_verified_output_and_source_unchanged(self):
        before=sha(SOURCE)
        with patch('zero_doc.hwp_bridge.sys.platform','win32'),patch('zero_doc.hwp_bridge._execute_worker',side_effect=self.fake_worker):
            report=convert_document(SOURCE,self.out,verification_output=self.folder/'reopened.hwpx')
        self.assertTrue(self.out.exists())
        self.assertEqual(sha(SOURCE),before)
        self.assertEqual(report['checks']['normalized_text'],'pass')
        self.assertEqual(report['checks']['layout'],'not_checked')

    def test_changed_text_never_published(self):
        def altered(job,timeout):
            report=self.fake_worker(job,timeout)
            import zipfile
            from lxml import etree as E
            path=Path(job['work'])/'roundtrip.hwpx'
            with zipfile.ZipFile(path) as z:root=E.fromstring(z.read('Contents/section0.xml'))
            next(e for e in root.iter() if e.tag.endswith('}t')).text='wrong fact'
            with zipfile.ZipFile(path,'w') as z:z.writestr('Contents/section0.xml',E.tostring(root))
            return report
        with patch('zero_doc.hwp_bridge.sys.platform','win32'),patch('zero_doc.hwp_bridge._execute_worker',side_effect=altered):
            with self.assertRaises(ZeroDocError) as ctx:convert_document(SOURCE,self.out)
        self.assertEqual(ctx.exception.code,'conversion_text_changed')
        self.assertFalse(self.out.exists())

    def test_existing_output_and_invalid_deadline_refused(self):
        self.out.write_bytes(b'preserve')
        with patch('zero_doc.hwp_bridge.sys.platform','win32'),patch('zero_doc.hwp_bridge._execute_worker') as worker:
            with self.assertRaises(ZeroDocError):convert_document(SOURCE,self.out)
            for invalid in (0,True,301,float('nan')):
                with self.assertRaises(ZeroDocError):convert_document(SOURCE,self.folder/'other.hwpx',invalid)
            worker.assert_not_called()
        self.assertEqual(self.out.read_bytes(),b'preserve')

    def test_password_signature_and_script_flags_refused(self):
        for bit in (1,2,3,4,7,8,9):
            header=bytearray(256);header[:17]=b'HWP Document File';struct.pack_into('<I',header,36,1<<bit)
            context=MagicMock();context.__enter__.return_value.openstream.return_value.read.return_value=bytes(header)
            with patch('olefile.OleFileIO',return_value=context),self.assertRaises(ZeroDocError) as ctx:_hwp_preflight('fake.hwp')
            self.assertEqual(ctx.exception.code,'protected_document')

    def test_worker_timeout_cleans_only_recorded_backend(self):
        job={'work':str(self.folder),'lease':str(self.folder/'lease.json')}
        (self.folder/'progress.json').write_text(json.dumps({'stage':'reopen_output'}),encoding='utf-8')
        with patch('zero_doc.hwp_bridge.subprocess.Popen') as popen,patch('zero_doc.hwp_bridge._cleanup_backend',return_value='owned') as cleanup:
            popen.return_value.wait.side_effect=[subprocess.TimeoutExpired('worker',1),0]
            with self.assertRaises(ZeroDocError) as ctx:_execute_worker(job,1)
            self.assertEqual(ctx.exception.code,'conversion_timeout')
            self.assertIn('reopen_output',ctx.exception.message)
            popen.return_value.kill.assert_called_once();cleanup.assert_called_once_with(job['lease'])
