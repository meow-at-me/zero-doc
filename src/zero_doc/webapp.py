"""Loopback UI; optional Codex authoring transmits entered memo to its model."""
import argparse
import base64
import binascii
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path, PurePosixPath
import secrets
import shutil
import sys
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit
import webbrowser

from .package import Package, ZeroDocError
from .pipeline import run_pipeline
from .environment import discover_backends, office_requirements, office_status

MAX_BODY = 30 * 1024 * 1024

def check_source_text(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 100000:
        raise ZeroDocError('invalid_text', 'Enter 1–100000 characters of source text.', 2)


def typed_source(path, text):
    """Map each line of user-entered plain text to a separate paragraph."""
    check_source_text(text)
    write_source_paragraphs(path, text.replace('\r\n', '\n').replace('\r', '\n').split('\n'))


def write_source_paragraphs(path, paragraphs):
    """Write each supplied paragraph as one unit, including any internal breaks."""
    import zipfile
    from lxml import etree as E
    from .draft_tables import set_text_lines
    ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    root = E.Element('{'+ns+'}document', nsmap={'w': ns})
    body = E.SubElement(root, '{'+ns+'}body')
    for value in paragraphs:
        paragraph = E.SubElement(body, '{'+ns+'}p')
        run = E.SubElement(paragraph, '{'+ns+'}r')
        set_text_lines(E.SubElement(run, '{'+ns+'}t'), value)
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        archive.writestr('_rels/.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr('word/document.xml', E.tostring(root, encoding='UTF-8', xml_declaration=True))
ASSETS = Path(__file__).with_name('web')


def installation_status():
    """Report local availability without exposing paths or invoking external tools."""
    from .authoring import codex_command
    try:
        codex = bool(codex_command())
    except ZeroDocError:
        codex = False
    apps = discover_backends()
    def check(name, pdf):
        return office_status(name, apps[name]['executable'], pdf=pdf)['status']
    return {'codex': codex, 'hwp': check('hancom', False),
            'hancom_pdf': check('hancom', True), 'word_pdf': check('word', True)}


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=0, workspace=None, previous_workspace=None):
        from .account import Account
        super().__init__(('127.0.0.1', port), Handler)
        self.token = secrets.token_urlsafe(32)
        self.work = tempfile.TemporaryDirectory(prefix='zero_doc_web_')
        self.account = Account(self.work.name)
        self.history_root=Path(workspace) if workspace else Path(self.work.name)/'history'
        self.history_root.mkdir(parents=True,exist_ok=True)
        self.history_roots = [self.history_root]
        if previous_workspace is not None and Path(previous_workspace).is_dir():
            self.history_roots.append(Path(previous_workspace))
        self.previous=None
        self.cancel_event=threading.Event()
        self.lock = threading.Lock()
        self.documents = None
        self.job = None
        self.output = None
        self.state = {'state': 'idle', 'artifacts': []}
        self.origin = f'http://127.0.0.1:{self.server_port}'
        reports = self.saved_reports()
        if reports:
            self.restore(reports[0].parent.name)

    def saved_reports(self):
        by_job = {}
        for root in self.history_roots:
            for path in root.glob('*/report.json'):
                by_job.setdefault(path.parent.name, path)
        return sorted(by_job.values(), key=lambda path: path.stat().st_mtime, reverse=True)

    def is_saved_output(self, path):
        return any(path.is_relative_to(root) for root in self.history_roots)

    def restore(self, job_id):
        if not job_id or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_' for c in job_id):
            raise ZeroDocError('invalid_job','작업을 찾을 수 없습니다.',2)
        output = next((root/job_id for root in self.history_roots if (root/job_id/'report.json').is_file()), None)
        if output is None:
            raise ZeroDocError('invalid_job', '작업을 찾을 수 없습니다.', 2)
        report=json.loads((output/'report.json').read_text(encoding='utf-8'))
        self.output=output
        self.state={'state':'complete','report':report,'artifacts':sorted(p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()),'job_id':job_id}

    def server_close(self):
        super().server_close()
        self.account.close()
        if self.job is not None:
            self.job.join()
        self.work.cleanup()

    def execute(self, plan, backend, output, documents, contract=None):
        try:
            report = run_pipeline(documents[0], plan, output,
                                  template=documents[1], backend=backend, timeout=60, contract=contract)
            artifacts = sorted(p.relative_to(output).as_posix()
                               for p in output.rglob('*') if p.is_file() and not p.is_symlink())
            with self.lock:
                self.output = output
                self.state = {'state': 'complete', 'report': report, 'artifacts': artifacts}
        except Exception as exc:
            with self.lock:
                self.state = {'state': 'failed', 'artifacts': [], 'error': error_info(exc)}

    def execute_authoring(self, text, output, backend, profile='auto', output_format='docx', form='auto', image_data=None, edited_draft=None):
        from .authoring_pipeline import run_authoring_pipeline
        def progress(stages):
            with self.lock:
                self.state['stages']=json.loads(json.dumps(stages))
        try:
            report=run_authoring_pipeline(text,output,profile=profile,output_format=output_format,render=backend is not None,progress=progress,form=form,image_data=image_data,edited_draft=edited_draft,cancel_event=self.cancel_event)
            artifacts=sorted(p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file())
            with self.lock:
                self.output=output
                self.state={'state':'complete','report':report,'artifacts':artifacts,'stages':report['stages'],'job_id':output.name}
        except Exception as exc:
            if output.exists():shutil.rmtree(output)
            with self.lock:
                self.state={'state':'failed','artifacts':[],'stages':self.state.get('stages',[]),'error':error_info(exc)}


def error_info(exc):
    if isinstance(exc, ZeroDocError):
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
        if api and not secrets.compare_digest(self.headers.get('X-Zero-Doc-Token', '').encode('utf-8'), self.server.token.encode('ascii')):
            self.close_connection = True
            self.respond({'error': {'code': 'unauthorized', 'message': 'Open the original launch URL.'}}, 403)
            return False
        return True

    def do_GET(self):
        route = urlsplit(self.path)
        if not self.allowed(route.path.startswith('/api/')):
            return
        if route.path == '/api/setup':
            self.respond(installation_status())
            return
        if route.path == '/api/account':
            self.respond({'state': self.server.account.request()})
            return
        if route.path == '/api/history':
            self.respond({'jobs':[{'id':p.parent.name,'title':json.loads(p.read_text(encoding='utf-8')).get('draft',{}).get('title',p.parent.name)} for p in self.server.saved_reports()]})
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
        assets = {'/': 'index.html', '/app.js': 'app.js', '/style.css': 'style.css',
                  '/account.js': 'account.js',
                  '/iris':'iris.html','/iris.js':'iris.js'}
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
                raise ZeroDocError('invalid_request', 'Chunked uploads are not supported.', 2)
            size = int(self.headers.get('Content-Length', '-1'))
            if size < 0 or size > MAX_BODY:
                raise ZeroDocError('upload_limit', 'Upload must be at most 30 MB including encoding.', 2)
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                raise ZeroDocError('invalid_request', 'JSON is required.', 2)
            self.connection.settimeout(15)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError('object required')
            if self.path == '/api/account':
                action = data.get('action')
                if action not in ('login', 'cancel', 'logout') or set(data) != {'action'}:
                    raise ZeroDocError('invalid_request', '로그인 요청을 확인하세요.', 2)
                if action == 'logout' and self.server.state.get('state') == 'running':
                    raise ZeroDocError('busy', '문서 작성이 끝난 뒤 로그아웃하세요.', 2)
                self.respond({'state': self.server.account.request(action)})
            elif self.path.startswith('/api/iris/'):
                from .iris_web import dispatch
                dispatch(self,self.path.rsplit('/',1)[-1],data)
            elif self.path == '/api/example':
                # A fresh DOCX, independent of the current inputs, history, and AI.
                from .draft_document import write_draft
                sample = json.loads((ASSETS.parent/'assets/example_notice.json').read_text(encoding='utf-8'))
                with tempfile.TemporaryDirectory(prefix='zero_doc_example_') as folder:
                    path = Path(folder)/'zero-doc-example.docx'
                    write_draft(sample['source'], sample['draft'], path, form='school_notice')
                    Package(path).inspect()
                    self.send_file(path, download=True)
            elif self.path == '/api/inspect':
                self.inspect(data)
            elif self.path == '/api/cancel':
                self.server.cancel_event.set()
                self.respond({'status':'requested'})
            elif self.path == '/api/restore':
                with self.server.lock:
                    if self.server.state['state']=='running':raise ZeroDocError('busy','문서 작성 중입니다.',2)
                    self.server.restore(data['job_id'])
                    self.respond(self.server.state)
            elif self.path == '/api/recompile':
                with self.server.lock:
                    if self.server.state['state']=='running':raise ZeroDocError('busy','문서 작성 중입니다.',2)
                    if self.server.output is None:raise ZeroDocError('no_document','먼저 작성할 문서를 선택하세요.',2)
                    source=(self.server.output/'source.txt').read_text(encoding='utf-8')
                    image_path=self.server.output/'attachment.bin'
                    data.update(default_template=True,text=source)
                    if image_path.is_file():data['image']={'data':base64.b64encode(image_path.read_bytes()).decode('ascii')}
                    else:
                        import zipfile
                        with zipfile.ZipFile(self.server.output/'result.docx') as archive:
                            for name in ('word/media/user-figure.png','word/media/user-figure.jpeg'):
                                if name in archive.namelist():
                                    data['image']={'data':base64.b64encode(archive.read(name)).decode('ascii')}
                                    break
                self.run(data)
            elif self.path == '/api/run':
                self.run(data)
            else:
                self.respond({'error': {'code': 'not_found', 'message': 'Not found.'}}, 404)
        except (ValueError, TypeError, KeyError, binascii.Error):
            self.close_connection = True
            self.respond({'error': {'code': 'invalid_request', 'message': 'Invalid JSON or uploaded file.'}}, 400)
        except Exception as exc:
            self.close_connection = True
            self.respond({'error': error_info(exc)}, 400 if isinstance(exc, ZeroDocError) else 500)

    def inspect(self, data):
        with self.server.lock:
            if self.server.state['state'] == 'running':
                raise ZeroDocError('busy', 'Wait for the current document to finish.', 2)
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
                    if suffix not in ('.docx', '.hwpx', '.hwp'):
                        raise ZeroDocError('unsupported_format', 'Choose DOCX or HWPX documents.', 3)
                    path = folder / (role + suffix)
                    path.write_bytes(base64.b64decode(entry['data'], validate=True))
                    if suffix=='.hwp':
                        from .hwp_bridge import convert_document
                        converted=path.with_suffix('.hwpx')
                        convert_document(path,converted,discard_scripts=True)
                        path=converted
                    inspections[role] = Package(path).inspect()
                    paths.append(path)
                old_documents = self.server.documents
                old_output = self.server.output
                self.server.documents = tuple(paths)
                self.server.output = None
                self.server.state = {'state': 'idle', 'artifacts': []}
                if old_documents:
                    shutil.rmtree(old_documents[0].parent, ignore_errors=True)
                if old_output and not self.server.is_saved_output(old_output):
                    shutil.rmtree(old_output, ignore_errors=True)
            except Exception:
                shutil.rmtree(folder)
                raise
            self.respond(inspections)

    def run(self, data):
        if data.get('default_template'):
            text=data.get('text')
            if not isinstance(text,str) or not text.strip() or len(text)>12000:
                raise ZeroDocError('invalid_text','메모를 1~12,000자로 입력하세요.',2)
            backend=data.get('backend')
            if backend not in (None,'word','hancom'):
                raise ZeroDocError('unsupported_backend','PDF 출력에는 Word 또는 한글을 선택하세요.',2)
            profile=data.get('profile','auto')
            form=data.get('form','auto')
            output_format=data.get('output_format','docx')
            if profile not in ('auto','official','parent_notice','grant_proposal') or output_format not in ('hwp','docx'):
                raise ZeroDocError('invalid_profile','문서 유형·저장 형식을 확인하세요.',2)
            if output_format == 'hwp':
                if sys.platform != 'win32':
                    raise ZeroDocError('backend_unavailable', 'HWP 저장에는 Windows와 한글이 필요합니다. DOCX를 선택하세요.', 3)
                if office_requirements('hancom', pdf=False):
                    raise ZeroDocError('bridge_dependency_missing', 'HWP 저장에는 추가 설치가 필요합니다. README의 HWP·PDF 설치 안내를 따르거나 DOCX를 선택하세요.', 3)
            from .public_form import FORM_CHOICES
            if form not in FORM_CHOICES:
                raise ZeroDocError('invalid_form','기본 서식을 확인하세요.',2)
            image_data=None
            if data.get('image'):
                image_data=base64.b64decode(data['image']['data'],validate=True)
                from .document_media import validate_image
                validate_image(image_data)
            with self.server.lock:
                if self.server.state['state']=='running':
                    raise ZeroDocError('busy','문서 작성 중입니다.',2)
                output=self.server.history_root/('authored_'+secrets.token_hex(8))
                self.server.previous=self.server.output
                self.server.output=None
                self.server.cancel_event.clear()
                self.server.state={'state':'running','artifacts':[]}
                self.server.job=threading.Thread(target=self.server.execute_authoring,args=(text,output,backend,profile,output_format,form,image_data,data.get('edited_draft')),daemon=False)
                self.server.job.start()
                self.respond(self.server.state,202)
            return
        backend = data.get('backend')
        if backend not in (None, 'hancom', 'word') or not isinstance(data.get('plan'), dict):
            raise ZeroDocError('invalid_request', 'A plan and supported renderer are required.', 2)
        with self.server.lock:
            if self.server.documents is None:
                raise ZeroDocError('no_documents', 'Choose and inspect documents first.', 2)
            if self.server.state['state'] == 'running':
                raise ZeroDocError('busy', 'Wait for the current document to finish.', 2)
            output = Path(self.server.work.name) / ('result_' + secrets.token_hex(8))
            if self.server.output and not self.server.is_saved_output(self.server.output):
                shutil.rmtree(self.server.output)
            self.server.state = {'state': 'running', 'artifacts': []}
            self.server.output = None
            self.server.job = threading.Thread(target=self.server.execute,
                args=(data['plan'], backend, output, self.server.documents, data.get('contract')), daemon=False)
            self.server.job.start()
            self.respond(self.server.state, 202)


def create_server(port=0, workspace=None, previous_workspace=None):
    return LocalServer(port,workspace,previous_workspace)


def serve_desktop(server):
    """The launcher owns both pipes. Its exit closes stdin even after a crash."""
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        print(server.origin + '/#' + server.token, flush=True)
        sys.stdin.readline()
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description='Open the local document workspace.')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--desktop', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--workspace', type=Path)
    args = parser.parse_args()
    workspace = args.workspace or Path.home()/'.zero-doc'/'jobs'
    previous_workspace = Path.home()/'.kdoc'/'jobs' if args.workspace is None else None
    server = create_server(args.port, workspace, previous_workspace)
    if args.desktop:
        return serve_desktop(server)
    url = server.origin + '/#' + server.token
    print('Local workspace: ' + url)
    print('Keep this terminal open. Completed authoring jobs are retained in the workspace. Ctrl+C to stop.')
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
