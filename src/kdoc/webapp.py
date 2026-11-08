"""Private loopback web UI; document processing stays in this process/machine."""
import argparse
import base64
import binascii
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path, PurePosixPath
import secrets
import shutil
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit
import webbrowser

from .package import Package, KdocError
from .pipeline import run_pipeline

MAX_BODY = 30 * 1024 * 1024

def typed_source(path, text):
    """Create a source package from user-entered plain text, never template XML."""
    import zipfile
    from lxml import etree as E
    if not isinstance(text, str) or not text.strip() or len(text) > 100000:
        raise KdocError('invalid_text', 'Enter 1–100000 characters of source text.', 2)
    ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    root = E.Element('{'+ns+'}document', nsmap={'w': ns})
    body = E.SubElement(root, '{'+ns+'}body')
    for line in text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        paragraph = E.SubElement(body, '{'+ns+'}p')
        run = E.SubElement(paragraph, '{'+ns+'}r')
        item = E.SubElement(run, '{'+ns+'}t')
        item.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
        item.text = line
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        archive.writestr('_rels/.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr('word/document.xml', E.tostring(root, encoding='UTF-8', xml_declaration=True))
ASSETS = Path(__file__).with_name('web')


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=0):
        super().__init__(('127.0.0.1', port), Handler)
        self.token = secrets.token_urlsafe(32)
        self.work = tempfile.TemporaryDirectory(prefix='kdoc_web_')
        self.lock = threading.Lock()
        self.documents = None
        self.job = None
        self.output = None
        self.state = {'state': 'idle', 'artifacts': []}
        self.origin = f'http://127.0.0.1:{self.server_port}'

    def server_close(self):
        super().server_close()
        if self.job is not None:
            self.job.join()
        self.work.cleanup()

    def execute(self, plan, backend, output, documents):
        try:
            report = run_pipeline(documents[0], plan, output,
                                  template=documents[1], backend=backend, timeout=60)
            artifacts = sorted(p.relative_to(output).as_posix()
                               for p in output.rglob('*') if p.is_file() and not p.is_symlink())
            with self.lock:
                self.output = output
                self.state = {'state': 'complete', 'report': report, 'artifacts': artifacts}
        except Exception as exc:
            with self.lock:
                self.state = {'state': 'failed', 'artifacts': [], 'error': error_info(exc)}

    def execute_authoring(self, text, output, backend):
        from .authoring import author_document
        from .draft_document import write_draft
        from .package import sha
        try:
            draft, metadata = author_document(text)
            output.mkdir()
            (output/'source.txt').write_text(text,encoding='utf-8')
            (output/'draft.json').write_text(draft.model_dump_json(indent=2),encoding='utf-8')
            write_draft(text,draft.model_dump(),output/'result.docx')
            Package(output/'result.docx').inspect()
            rendering={'status':'not_checked'}
            if backend:
                from .renderers.service import render_document
                try: rendering=render_document(output/'result.docx',output/'preview',backend,60)
                except KdocError as exc: rendering={'status':'failed','code':exc.code,'message':exc.message}
            report={'status':'needs_review','result':'result.docx','draft':draft.model_dump(),
                'needs_input':draft.needs_input,'authoring':metadata,'rendering':rendering,
                'source_sha256':sha(output/'source.txt'),'output_sha256':sha(output/'result.docx'),
                'checks':{'package_parse':'pass','meaning':'not_checked','visual_review':'not_checked'}}
            (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            artifacts=sorted(p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file())
            with self.lock:
                self.output=output
                self.state={'state':'complete','report':report,'artifacts':artifacts}
        except Exception as exc:
            if output.exists(): shutil.rmtree(output)
            with self.lock:
                self.state={'state':'failed','artifacts':[],'error':error_info(exc)}


def error_info(exc):
    if isinstance(exc, KdocError):
        return {'code': exc.code, 'message': exc.message}
    # Do not expose local paths or document text from arbitrary exception messages.
    return {'code': 'execution_failed', 'message': 'The operation failed. Check the document and try again.'}


class Handler(BaseHTTPRequestHandler):
    # One request per connection avoids ambiguous unread bodies after rejection.
    protocol_version = 'HTTP/1.0'

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *_args):
        pass  # No filenames, document text, or session tokens in access logs.

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; frame-src blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; connect-src 'self'")
        super().end_headers()

    def respond(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, api=False):
        if (len(self.headers.get_all('Host', [])) != 1
                or len(self.headers.get_all('Origin', [])) > 1
                or self.headers.get('Host') != self.server.origin.removeprefix('http://')
                or self.headers.get('Origin', self.server.origin) != self.server.origin
                or self.headers.get('Sec-Fetch-Site') == 'cross-site'):
            self.close_connection = True
            self.respond({'error': {'code': 'forbidden', 'message': 'Local origin required.'}}, 403)
            return False
        if api and not secrets.compare_digest(self.headers.get('X-Kdoc-Token', '').encode('utf-8'), self.server.token.encode('ascii')):
            self.close_connection = True
            self.respond({'error': {'code': 'unauthorized', 'message': 'Open the original launch URL.'}}, 403)
            return False
        return True

    def do_GET(self):
        route = urlsplit(self.path)
        if not self.allowed(route.path.startswith('/api/')):
            return
        if route.path == '/api/status':
            with self.server.lock:
                self.respond(self.server.state)
            return
        if route.path == '/api/download':
            name = parse_qs(route.query).get('name', [''])[0]
            with self.server.lock:
                if (self.server.output is None or name not in self.server.state.get('artifacts', [])
                        or '\\' in name or '..' in PurePosixPath(name).parts):
                    self.respond({'error': {'code': 'not_found', 'message': 'Artifact not available.'}}, 404)
                    return
                path = self.server.output / name
                if path.is_symlink() or not path.resolve().is_relative_to(self.server.output.resolve()):
                    self.respond({'error': {'code': 'forbidden', 'message': 'Invalid artifact.'}}, 403)
                    return
                self.send_file(path, download=True)
            return
        assets = {'/': 'index.html', '/app.js': 'app.js', '/style.css': 'style.css'}
        if route.path in assets and (ASSETS / assets[route.path]).is_file():
            self.send_file(ASSETS / assets[route.path])
        else:
            self.respond({'error': {'code': 'not_found', 'message': 'Not found.'}}, 404)

    def send_file(self, path, download=False):
        with path.open('rb') as stream:
            self.send_response(200)
            self.send_header('Content-Type', mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(path.stat().st_size))
            if download:
                # Generated artifact names are ASCII and never user-selected filenames.
                self.send_header('Content-Disposition', f'attachment; filename="{path.name}"')
            self.end_headers()
            shutil.copyfileobj(stream, self.wfile)

    def do_POST(self):
        if not self.allowed(api=True):
            return
        try:
            if self.headers.get('Transfer-Encoding'):
                raise KdocError('invalid_request', 'Chunked uploads are not supported.', 2)
            size = int(self.headers.get('Content-Length', '-1'))
            if size < 0 or size > MAX_BODY:
                raise KdocError('upload_limit', 'Upload must be at most 30 MB including encoding.', 2)
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                raise KdocError('invalid_request', 'JSON is required.', 2)
            self.connection.settimeout(15)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError('object required')
            if self.path == '/api/inspect':
                self.inspect(data)
            elif self.path == '/api/run':
                self.run(data)
            else:
                self.respond({'error': {'code': 'not_found', 'message': 'Not found.'}}, 404)
        except (ValueError, TypeError, KeyError, binascii.Error):
            self.close_connection = True
            self.respond({'error': {'code': 'invalid_request', 'message': 'Invalid JSON or uploaded file.'}}, 400)
        except Exception as exc:
            self.close_connection = True
            self.respond({'error': error_info(exc)}, 400 if isinstance(exc, KdocError) else 500)

    def inspect(self, data):
        with self.server.lock:
            if self.server.state['state'] == 'running':
                raise KdocError('busy', 'Wait for the current document to finish.', 2)
            folder = Path(tempfile.mkdtemp(prefix='inputs_', dir=self.server.work.name))
            try:
                paths, inspections = [], {}
                for role in ('source', 'template'):
                    entry = data[role]
                    if role == 'source' and 'text' in entry:
                        path = folder / 'source.docx'
                        typed_source(path, entry['text'])
                        inspections[role] = Package(path).inspect()
                        paths.append(path)
                        continue
                    suffix = Path(entry['name']).suffix.lower()
                    if suffix not in ('.docx', '.hwpx'):
                        raise KdocError('unsupported_format', 'Choose DOCX or HWPX documents.', 3)
                    path = folder / (role + suffix)
                    path.write_bytes(base64.b64decode(entry['data'], validate=True))
                    inspections[role] = Package(path).inspect()
                    paths.append(path)
                old_documents = self.server.documents
                old_output = self.server.output
                self.server.documents = tuple(paths)
                self.server.output = None
                self.server.state = {'state': 'idle', 'artifacts': []}
                if old_documents:
                    shutil.rmtree(old_documents[0].parent, ignore_errors=True)
                if old_output:
                    shutil.rmtree(old_output, ignore_errors=True)
            except Exception:
                shutil.rmtree(folder)
                raise
            self.respond(inspections)

    def run(self, data):
        if data.get('default_template'):
            text=data.get('text')
            if not isinstance(text,str) or not text.strip() or len(text)>12000:
                raise KdocError('invalid_text','메모를 1~12,000자로 입력하세요.',2)
            backend=data.get('backend')
            if backend not in (None,'word'):
                raise KdocError('unsupported_backend','자동 작성 결과는 DOCX입니다. PDF는 Word를 선택하세요.',2)
            with self.server.lock:
                if self.server.state['state']=='running':
                    raise KdocError('busy','문서 작성 중입니다.',2)
                output=Path(self.server.work.name)/('authored_'+secrets.token_hex(8))
                if self.server.output: shutil.rmtree(self.server.output)
                self.server.output=None
                self.server.state={'state':'running','artifacts':[]}
                self.server.job=threading.Thread(target=self.server.execute_authoring,args=(text,output,backend),daemon=False)
                self.server.job.start()
                self.respond(self.server.state,202)
            return
        backend = data.get('backend')
        if backend not in (None, 'hancom', 'word') or not isinstance(data.get('plan'), dict):
            raise KdocError('invalid_request', 'A plan and supported renderer are required.', 2)
        with self.server.lock:
            if self.server.documents is None:
                raise KdocError('no_documents', 'Choose and inspect documents first.', 2)
            if self.server.state['state'] == 'running':
                raise KdocError('busy', 'Wait for the current document to finish.', 2)
            output = Path(self.server.work.name) / ('result_' + secrets.token_hex(8))
            if self.server.output:
                shutil.rmtree(self.server.output)
            self.server.state = {'state': 'running', 'artifacts': []}
            self.server.output = None
            self.server.job = threading.Thread(target=self.server.execute,
                args=(data['plan'], backend, output, self.server.documents), daemon=False)
            self.server.job.start()
            self.respond(self.server.state, 202)


def create_server(port=0):
    return LocalServer(port)


def main():
    parser = argparse.ArgumentParser(description='Open the local document workspace.')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    server = create_server(args.port)
    url = server.origin + '/#' + server.token
    print('Local workspace: ' + url)
    print('Keep this terminal open. Save downloaded results before closing. Ctrl+C to stop.')
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
