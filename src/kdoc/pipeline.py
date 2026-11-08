"""End-to-end execution using existing adapters; plans are supplied by the caller."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from time import perf_counter
from .services import Package, KdocError, apply, validate, sha
from .templates import fill_template, validate_template


def run_pipeline(source, plan, output_dir, template=None, backend=None, timeout=60):
    output = Path(output_dir).absolute()
    if os.path.lexists(output):
        raise KdocError('output_exists','Pipeline output directory must be new.',2)
    if not output.parent.is_dir():
        raise KdocError('invalid_output','Output parent must exist.',2)
    if backend not in (None,'word','hancom'):
        raise KdocError('unsupported_backend','Use word or hancom.',3)
    # Freeze caller-owned plan and input files before running dependent stages.
    plan = json.loads(json.dumps(plan))
    timings = {}
    def stage(name, fn):
        start = perf_counter()
        try: return fn()
        finally: timings[name] = round(perf_counter()-start,6)
    started = perf_counter()
    with tempfile.TemporaryDirectory(prefix='kdoc_pipeline_') as work:
        work = Path(work)
        src = work/('source'+Path(source).suffix.lower())
        shutil.copyfile(source,src)
        ref = None
        if template:
            ref = work/('template'+Path(template).suffix.lower())
            shutil.copyfile(template,ref)
        inspection = stage('inspect',lambda: Package(src).inspect())
        if ref: stage('inspect_template',lambda: Package(ref).inspect())
        stage('dry_run',lambda: fill_template(src,ref,plan,dry_run=True) if ref else apply(src,plan,dry_run=True))
        artifacts = work/'artifacts'; artifacts.mkdir()
        result = artifacts/('result'+(ref or src).suffix)
        edits = stage('apply',lambda: fill_template(src,ref,plan,result) if ref else apply(src,plan,result))
        validation = stage('validate',lambda: validate_template(src,ref,plan,result) if ref else validate(src,result,plan))
        if validation['status']=='failed':
            raise KdocError('pipeline_validation_failed','Generated result failed integrity validation; nothing published.',4)
        rendering = {'status':'not_checked','reason':'No renderer requested.'}
        if backend:
            from .renderers.service import render_document
            try:
                rendering = stage('render',lambda: render_document(result,artifacts/'preview',backend,timeout))
            except KdocError as exc:
                rendering = {'status':'failed','code':exc.code,'message':exc.message}
        report = {
            'schema_version':'1','status':'needs_review',
            'source_sha256':sha(src),'template_sha256':sha(ref) if ref else None,
            'output_sha256':sha(result),'source_nodes':len(inspection['nodes']),
            'result':result.name,'timings_seconds':timings,
            'checks':{'integrity':'pass','meaning':'not_checked','visual_review':'not_checked'},
            'needs_input':validation.get('needs_input',[]),'rendering':rendering,
            'reports':{'changes':'changes.json','validation':'validation.json'},
        }
        for name,data in [('changes.json',edits),('validation.json',validation),('plan.json',plan)]:
            (artifacts/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        report['timings_seconds']['total_before_publish'] = round(perf_counter()-started,6)
        (artifacts/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        # Reserve exclusively, then publish prepared artifacts. Roll back only our directory.
        try: output.mkdir()
        except FileExistsError: raise KdocError('output_exists','Another writer created the output directory.',2)
        try:
            for item in artifacts.iterdir():
                if item.is_dir(): shutil.copytree(item,output/item.name)
                else: shutil.copyfile(item,output/item.name)
        except Exception:
            shutil.rmtree(output)
            raise
        return report
