"""Native HWP/HWPX conversion through a dedicated installed Hancom backend."""
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from time import perf_counter
import unicodedata
import zlib
from .atomic_io import publish_file
from .package import Package, ZeroDocError, sha, inspected_text
from .renderers.service import backend_lock, _cleanup_backend, _prepare_copy, worker_command

FORMATS={'.docx':'OOXML','.hwpx':'HWPX','.hwp':'HWP'}


def _script_data(data, compressed, limit):
    if compressed:
        decoder=zlib.decompressobj(-15)
        data=decoder.decompress(data,limit+1)
        trailer=decoder.unused_data
        if not decoder.eof or decoder.unconsumed_tail or len(data)>limit:
            return b''
        # Legacy HWP streams may retain the gzip CRC32/ISIZE trailer.
        if trailer and trailer!=struct.pack('<II',zlib.crc32(data),len(data)):
            return b''
    return data


def _empty_hwp_script(data, compressed):
    """Hancom 5.0 table 9: four empty UTF-16 strings and end flag -1."""
    data=_script_data(data,compressed,20)
    return data == b'\0'*16+b'\xff'*4


def _hwp_preflight(path):
    try:import olefile
    except ImportError:raise ZeroDocError('bridge_dependency_missing','HWP inspection requires olefile.',3)
    try:
        with olefile.OleFileIO(path) as ole:
            header=ole.openstream('FileHeader').read(256)
            if len(header)<40 or not header.startswith(b'HWP Document File'):
                raise ZeroDocError('invalid_hwp','Unsupported HWP binary header.',2)
            flags=struct.unpack_from('<I',header,36)[0]
            # Password, distribution, scripts, DRM, signature/certificate protections.
            if flags & sum(1<<bit for bit in (1,2,3,4,7,8,9)):
                raise ZeroDocError('protected_document','Protected, signed, DRM or scripted HWP is not converted.',3)
            for parts in ole.listdir():
                name='/'.join(parts).lower()
                if 'signature' in name:
                    raise ZeroDocError('unsafe_conversion_content','Signatures in HWP are unsupported.',3)
                if name.startswith('scripts/'):
                    data=ole.openstream(parts).read(65537)
                    if name=='scripts/defaultjscript' and _empty_hwp_script(data,bool(flags & 1)):
                        continue
                    if name=='scripts/jscriptversion':
                        data=_script_data(data,bool(flags & 1),8)
                        if data==struct.pack('<II',1,0):continue
                    raise ZeroDocError('unsafe_conversion_content','Nonempty or unknown scripts in HWP are unsupported.',3)
    except ZeroDocError:raise
    except Exception as exc:raise ZeroDocError('invalid_hwp','Cannot inspect HWP compound package.',2) from exc


def _texts(path):
    pkg=Package(path)
    # Walk text nodes in XML order. HWP can anchor a table before the title's
    # text in the same paragraph; parent-paragraph-first indexing reorders it.
    parts=list(dict.fromkeys(n[0] for n in pkg.nodes.values()))
    return [inspected_text(t) for part in parts
            for t in pkg.roots[part].iter('{'+pkg.ns+'}t') if inspected_text(t).strip()]


def _canonical(lines):
    # Whitespace/paragraph normalization only. Numbers, punctuation and wording remain exact.
    return ''.join(c for c in unicodedata.normalize('NFC',''.join(lines)) if not c.isspace())


def _execute_worker(job,timeout):
    job_path=Path(job['work'])/'job.json';job_path.write_text(json.dumps(job),encoding='utf-8')
    env=os.environ.copy()
    env['PYTHONPATH']=str(Path(__file__).resolve().parents[1])+os.pathsep+env.get('PYTHONPATH','')
    proc=subprocess.Popen(worker_command('zero_doc.hwp_conversion_worker', job_path),
        env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        progress=Path(job['work'])/'progress.json'
        stage=json.loads(progress.read_text(encoding='utf-8')).get('stage','startup') if progress.exists() else 'startup'
        proc.kill();proc.wait(timeout=5)
        cleanup=_cleanup_backend(job['lease'])
        raise ZeroDocError('conversion_timeout',f'Hancom conversion timed out at {stage}; cleanup: {cleanup}.',5)
    report_path=Path(job['worker_report'])
    if not report_path.exists():
        _cleanup_backend(job['lease'])
        raise ZeroDocError('conversion_failed','Hancom worker returned no report.',5)
    report=json.loads(report_path.read_text(encoding='utf-8'))
    if proc.returncode or report.get('status')!='ok':
        _cleanup_backend(job['lease'])
        raise ZeroDocError(report.get('code','conversion_failed'),report.get('message','Hancom conversion failed.'),5)
    return report


def convert_document(source, output, timeout=60, *, verification_output=None, diagnostics_dir=None, discard_scripts=False):
    """Convert HWP/DOCX/HWPX, native-reopen, compare text, then publish exclusively.

    ``verification_output`` optionally retains the actual reopened HWPX export for rendering.
    The returned report distinguishes text fidelity from unsupported visual/semantic proof.
    """
    if sys.platform!='win32':raise ZeroDocError('backend_unavailable','Hancom conversion requires Windows and installed Hancom.',3)
    if isinstance(timeout,bool) or not isinstance(timeout,(float,int)) or not math.isfinite(timeout) or not 1<=timeout<=300:
        raise ZeroDocError('invalid_timeout','Conversion timeout must be 1–300 seconds.',2)
    source=Path(source).resolve();output=Path(output).absolute()
    if source.suffix.lower() not in FORMATS or output.suffix.lower() not in FORMATS:
        raise ZeroDocError('unsupported_conversion','Use HWP/DOCX/HWPX input and output.',3)
    if not source.is_file() or source.stat().st_size>64*1024*1024:
        raise ZeroDocError('invalid_input','Input must be a file no larger than 64 MiB.',2)
    destinations=[output]+([Path(verification_output).absolute()] if verification_output else [])
    if len({p.resolve() for p in destinations})!=len(destinations):raise ZeroDocError('invalid_output','Output paths must differ.',2)
    for p in destinations:
        if os.path.lexists(p):raise ZeroDocError('output_exists','Conversion output already exists.',2)
        if not p.parent.is_dir():raise ZeroDocError('invalid_output','Output parent must exist.',2)
    if verification_output and Path(verification_output).suffix.lower()!='.hwpx':
        raise ZeroDocError('invalid_output','Verification export must use .hwpx.',2)
    before=sha(source);started=perf_counter()
    with backend_lock('hancom'),tempfile.TemporaryDirectory(prefix='zero_doc_convert_') as folder:
        work=Path(folder);incoming=work/('source'+source.suffix.lower())
        if source.suffix.lower()=='.hwp':
            shutil.copyfile(source,incoming)
            if discard_scripts:
                # Delete active content from a private compound-file copy before
                # Hancom sees it. Signature/protection flags still fail preflight.
                import olefile
                import pythoncom
                with olefile.OleFileIO(incoming) as ole:
                    has_scripts = ole.exists('Scripts')
                if has_scripts:
                    storage = pythoncom.StgOpenStorage(str(incoming), None, 0x12)
                    try:
                        storage.DestroyElement('Scripts')
                        storage.Commit(0)
                    finally:
                        del storage
            _hwp_preflight(incoming)
            source_text=None
        else:
            pkg=Package(source);_prepare_copy(pkg,incoming);source_text=_texts(source)
        converted=work/('output'+output.suffix.lower())
        job={'work':str(work),'source':str(incoming),'output':str(converted),
            'input_format':FORMATS[source.suffix.lower()],'output_format':FORMATS[output.suffix.lower()],
            'lease':str(work/'lease.json'),'worker_report':str(work/'worker.json')}
        backend=_execute_worker(job,timeout)
        if diagnostics_dir is not None:
            diagnostic=Path(diagnostics_dir)
            diagnostic.mkdir(parents=True,exist_ok=False)
            for path in (incoming,converted,work/'baseline.hwpx',work/'roundtrip.hwpx'):
                shutil.copyfile(path,diagnostic/path.name)
            (diagnostic/'UNVERIFIED.txt').write_text('Diagnostic copies only. Conversion checks may have failed. Do not submit.',encoding='utf-8')
        baseline=_texts(work/'baseline.hwpx');roundtrip=_texts(work/'roundtrip.hwpx')
        if _canonical(baseline)!=_canonical(roundtrip):
            raise ZeroDocError('conversion_text_changed','Output reopening changed text; no document published.',4)
        if source_text is not None and _canonical(source_text)!=_canonical(baseline):
            raise ZeroDocError('conversion_import_text_changed','Hancom import changed text; no document published.',4)
        if sha(source)!=before:raise ZeroDocError('source_changed','Source changed during conversion.',4)
        if output.suffix.lower()=='.hwp':_hwp_preflight(converted)
        else:Package(converted)
        published=[]
        try:
            publish_file(output,lambda temp:shutil.copyfile(converted,temp));published.append(output)
            if verification_output:
                verify=Path(verification_output).absolute()
                publish_file(verify,lambda temp:shutil.copyfile(work/'roundtrip.hwpx',temp));published.append(verify)
        except Exception:
            for p in published:p.unlink(missing_ok=True)
            raise
        return {'status':'needs_review','backend':'hancom','backend_version':backend.get('backend_version'),
            'script_storage_removed':bool(source.suffix.lower()=='.hwp' and discard_scripts and has_scripts),
            'source_sha256':before,'output_sha256':sha(output),'source_format':source.suffix[1:].lower(),
            'output_format':output.suffix[1:].lower(),'seconds':round(perf_counter()-started,3),
            'checks':{'application_reopen':'pass','package_reparse':'pass','normalized_text':'pass',
                'text_node_boundaries':'pass' if baseline==roundtrip else 'warning',
                'paragraph_boundaries':'not_checked',
                'meaning':'not_checked','layout':'not_checked','resource_fidelity':'not_checked'},
            'text_nodes':{'before':len(baseline),'after':len(roundtrip)},
            'verification_output':str(verification_output) if verification_output else None,
            'warnings':['Whitespace-only normalization is used; semantic, resource and visual fidelity still require review.']}
