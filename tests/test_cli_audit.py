import contextlib
import io
import json
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from zero_doc import cli
from zero_doc.services import W


def invoke(*args):
    out, err = io.StringIO(), io.StringIO()
    with patch('sys.argv', ['zero-doc', *args]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main()
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CliRoundOneTests(unittest.TestCase):
    def test_argument_error_is_json(self):
        code, out, err = invoke('apply', '--json')
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)['code'], 'invalid_arguments')

    def test_inspect_partial_nodes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)/'source.docx'
            with zipfile.ZipFile(source, 'w') as z:
                z.writestr('word/document.xml', f'<w:document xmlns:w="{W}"><w:body>' + ''.join(f'<w:p><w:r><w:t>text {i}</w:t></w:r></w:p>' for i in range(4)) + '</w:body></w:document>')
            code, out, _ = invoke('inspect', str(source), '--offset', '1', '--limit', '2', '--json')
            self.assertEqual(code, 0)
            report = json.loads(out)
            self.assertEqual([n['id'] for n in report['nodes']], ['p-0002', 'p-0003'])
            self.assertEqual(report['total_nodes'], 4)
            self.assertTrue(report['has_more'])


class CliRoundTwoTests(unittest.TestCase):
    def test_failed_report_serialization_does_not_publish_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            outpath = Path(directory)/'report.json'
            with patch('zero_doc.cli.run', return_value={'bad': object()}):
                code, out, _ = invoke('doctor', '--output', str(outpath), '--json')
            self.assertEqual(code, 5)
            self.assertEqual(json.loads(out)['code'], 'execution_failed')
            self.assertFalse(outpath.exists())
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_existing_report_rejected_before_service_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            outpath = Path(directory)/'report.json'; outpath.write_text('keep')
            with patch('zero_doc.cli.run', return_value={}) as run:
                code, out, _ = invoke('doctor', '--output', str(outpath), '--json')
            self.assertEqual(code, 2)
            run.assert_not_called()
            self.assertEqual(outpath.read_text(), 'keep')

    def test_render_rejects_nonfinite_timeout_before_dispatch(self):
        code, out, _ = invoke('render', 'source.hwpx', '--output-dir', 'preview', '--timeout', 'nan', '--json')
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)['code'], 'invalid_arguments')


class CliIntegrationBoundaryTests(unittest.TestCase):
    def test_renderer_dispatch_and_json_stdout(self):
        module = types.ModuleType('zero_doc.renderers.service')
        calls = []
        def render(source, output_dir, **kwargs):
            calls.append((source, output_dir, kwargs))
            return {'status':'needs_review', 'checks':{'application_reopen':'pass', 'layout':'not_checked'}}
        module.render_document = render
        with patch.dict('sys.modules', {'zero_doc.renderers.service':module}):
            code, out, err = invoke('render', 'source.hwpx', '--output-dir', 'preview', '--backend', 'hancom', '--timeout', '30', '--json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['status'], 'needs_review')
        self.assertEqual(err, '')
        self.assertEqual(calls, [('source.hwpx','preview',{'backend':'hancom','timeout':30.0})])

    def test_failed_validation_exit_four(self):
        with patch('zero_doc.cli.run', return_value={'status':'failed'}):
            code, out, _ = invoke('doctor', '--json')
        self.assertEqual(code, 4)
        self.assertEqual(json.loads(out)['status'], 'failed')

    def test_report_json_unicode_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)/'report.json'
            with patch('zero_doc.cli.run', return_value={'status':'needs_review','text':'한글 문서'}):
                code, out, _ = invoke('doctor', '--output', str(target), '--json')
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')),json.loads(out))

    def test_default_inspection_is_bounded_and_node_id_selects(self):
        nodes = [{'id':f'p-{i:04d}','text':'body'} for i in range(1,102)]
        with patch('zero_doc.cli.Package') as package:
            package.return_value.inspect.return_value = {'nodes':nodes}
            code, out, _ = invoke('inspect', 'synthetic.docx', '--json')
            self.assertEqual(code,0)
            self.assertEqual(len(json.loads(out)['nodes']),100)
            self.assertTrue(json.loads(out)['has_more'])
            package.return_value.inspect.return_value = {'nodes':nodes}
            code, out, _ = invoke('inspect','synthetic.docx','--node-id','p-0101','--json')
            self.assertEqual(json.loads(out)['nodes'],[nodes[-1]])


