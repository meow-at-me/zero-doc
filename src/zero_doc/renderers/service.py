"""Bounded rendering transaction, separate from desktop automation and PDF audit."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import monotonic
import zipfile
from lxml import etree as E
from ..services import Package, ZeroDocError, sha


@contextmanager
def backend_lock(backend):
    path = Path(tempfile.gettempdir())/f'zero-doc-render-{backend}.lock'
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ZeroDocError('backend_busy', 'Renderer is already running or has a stale lock; inspect the lock before retrying.', 5)
    try:
        with os.fdopen(fd,'w') as f: f.write(str(os.getpid()))
        yield
    finally:
        path.unlink(missing_ok=True)


def _cleanup_backend(lease):
    """Only terminate the exact newly-created COM process recorded by our worker."""
    if not Path(lease).exists(): return 'not_confirmed'
    try:
        import psutil
        data = json.loads(Path(lease).read_text(encoding='utf-8'))
        proc = psutil.Process(data['pid'])
        if proc.create_time() != data['created'] or proc.name().lower() != data['name']:
            return 'identity_mismatch'
        proc.terminate()
        try: proc.wait(3)
        except psutil.TimeoutExpired: proc.kill(); proc.wait(3)
        return 'terminated_owned_process'
    except psutil.NoSuchProcess:
        return 'already_exited'
    except Exception:
        return 'not_confirmed'


def worker_command(module, job_path):
    # The desktop runtime uses its own packages and must not create caches on disk.
    flags = ['-I', '-B'] if sys.flags.isolated else []
    return [sys.executable, *flags, '-m', module, str(job_path)]


def _execute_worker(job, timeout):
    if sys.platform != 'win32':
        raise ZeroDocError('backend_unavailable','Desktop Word/Hancom rendering requires Windows.',3)
    job_path = Path(job['work'])/'job.json'
    job_path.write_text(json.dumps(job),encoding='utf-8')
    command = worker_command('zero_doc.renderers.worker', job_path)
    env = os.environ.copy()
    env['PYTHONPATH'] = str(Path(__file__).resolve().parents[2]) + os.pathsep + env.get('PYTHONPATH','')
    proc = subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        progress = Path(job['work'])/'progress.json'
        stage = json.loads(progress.read_text(encoding='utf-8')).get('stage','unknown') if progress.exists() else 'startup'
        proc.kill(); proc.wait(timeout=5)
        cleanup = _cleanup_backend(job['lease'])
        raise ZeroDocError('render_timeout',f'Renderer deadline exceeded at {stage}; backend cleanup: {cleanup}.',5)
    report_path = Path(job['worker_report'])
    if not report_path.exists():
        _cleanup_backend(job['lease'])
        raise ZeroDocError('render_failed','Renderer exited without a completion report.',5)
    report = json.loads(report_path.read_text(encoding='utf-8'))
    if proc.returncode or report.get('status') != 'ok':
        _cleanup_backend(job['lease'])
        raise ZeroDocError(report.get('code','render_failed'),report.get('message','Renderer failed.'),report.get('exit_code',5))
    return report


def _prepare_copy(pkg, target):
    changes = []
    if pkg.blocked:
        raise ZeroDocError('protected_document','Restricted or signed documents are not opened by the renderer.',3)
    for name in pkg.data:
        if any(token in name.lower() for token in ('vbaproject','scripts/','embeddings/')):
            raise ZeroDocError('unsafe_render_content','Scripts or embedded executable objects are not supported for rendering.',3)
    for root in pkg.roots.values():
        for node in root.iter():
            if not isinstance(node.tag,str): continue
            if E.QName(node).localname.lower() in ('ole','object') or node.get('TargetMode') == 'External':
                raise ZeroDocError('unsafe_render_content','Embedded objects or external relationships require a different rendering policy.',3)
    with zipfile.ZipFile(target,'w') as z:
        for info in pkg.infos:
            data = pkg.data[info.filename]
            if pkg.kind == 'hwpx' and info.filename == 'settings.xml':
                root = E.fromstring(data)
                for item in root.iter():
                    if item.get('name') == 'PrintMethod' and item.text != '0':
                        changes.append({'part':'settings.xml','setting':'PrintMethod','before':item.text,'after':'0'})
                        item.text = '0'
                if changes: data = E.tostring(root,encoding='UTF-8',xml_declaration=True)
            z.writestr(info,data)
    return changes


def render_document(source, output_dir, backend='hancom', timeout=60):
    if backend not in ('hancom','word'):
        raise ZeroDocError('unsupported_backend','Choose hancom or word.',3)
    if isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not math.isfinite(timeout) or not 1 <= timeout <= 300:
        raise ZeroDocError('invalid_timeout','Timeout must be between 1 and 300 seconds.',2)
    source = Path(source).resolve()
    output = Path(output_dir).absolute()
    if output.exists(): raise ZeroDocError('output_exists','Output directory must not already exist.',2)
    if not output.parent.is_dir(): raise ZeroDocError('invalid_output','Output parent directory does not exist.',2)
    pkg = Package(source)
    if pkg.kind != {'word':'docx','hancom':'hwpx'}[backend]:
        raise ZeroDocError('unsupported_renderer_format','Use Word for DOCX and Hancom for HWPX.',3)
    before = sha(source)
    with backend_lock(backend), tempfile.TemporaryDirectory(prefix='zero_doc_render_') as work:
        work = Path(work)
        incoming = work/f'input.{pkg.kind}'
        changes = _prepare_copy(pkg,incoming)
        job = {'backend':backend,'source':str(incoming),'pdf':str(work/'document.pdf'),
               'work':str(work),'lease':str(work/'lease.json'),'worker_report':str(work/'worker.json')}
        render_start=monotonic()
        try:
            backend_report = _execute_worker(job,timeout)
        except ZeroDocError as exc:
            # CO_E_SERVER_EXEC_FAILURE at launch, before the file is opened.
            if exc.code != 'render_failed' or 'create_application (com_error:-2146959355)' not in exc.message:
                raise
            remaining=timeout-(monotonic()-render_start)
            if remaining<1:
                raise
            Path(job['worker_report']).unlink(missing_ok=True)
            backend_report = _execute_worker(job,remaining)
        from .pdf_audit import inspect_pdf
        audit = inspect_pdf(Path(job['pdf']),work)
        if sha(source) != before: raise ZeroDocError('source_changed','Source changed during rendering.',4)
        report = {'status':'needs_review','source_sha256':before,'backend':backend,
                  'backend_version':backend_report.get('version'),'pages':audit['pages'],
                  'pdf_sha256':sha(job['pdf']),'render_copy_changes':changes,
                  'checks':{'application_reopen':'pass','pdf_reopen':'pass','meaning':'not_checked',
                            'layout':'not_checked','visual_review':'not_checked','font_substitution':'not_checked'},
                  'page_signals':audit['page_signals'],'artifacts':{'pdf':'document.pdf','images':audit['images']},
                  'warnings':['Page signals are heuristics; rendering success does not prove layout or meaning preservation.']}
        report['checks']['page_geometry']='warning' if any(p.get('outside_page_glyphs') or p.get('table_border_crossings')
                                                            for p in report['page_signals']) else 'no_overflow_found'
        (work/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        # Exclusive directory creation. A failed publish removes only files owned by this transaction.
        try: output.mkdir()
        except FileExistsError: raise ZeroDocError('output_exists','Output was created by another writer.',2)
        published = []
        try:
            for name in ['document.pdf','report.json'] + audit['images']:
                with (work/name).open('rb') as src, (output/name).open('xb') as dst:
                    published.append(output/name)
                    shutil.copyfileobj(src,dst)
        except Exception:
            for path in published: path.unlink(missing_ok=True)
            try: output.rmdir()
            except OSError: pass
            raise
        return report
