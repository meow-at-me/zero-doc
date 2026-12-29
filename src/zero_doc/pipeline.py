"""End-to-end execution using existing adapters; plans are supplied by the caller."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from time import perf_counter
from .services import Package, ZeroDocError, apply, validate, sha
from .templates import fill_template, validate_template


def run_pipeline(source, plan, output_dir, template=None, backend=None, timeout=60, contract=None, authoring_record=None, intake_record=None):
    output = Path(output_dir).absolute()
    if os.path.lexists(output):
        raise ZeroDocError('output_exists','Pipeline output directory must be new.',2)
    if not output.parent.is_dir():
        raise ZeroDocError('invalid_output','Output parent must exist.',2)
    if backend not in (None,'word','hancom'):
        raise ZeroDocError('unsupported_backend','Use word or hancom.',3)
    # Freeze caller-owned plan and input files before running dependent stages.
    plan = json.loads(json.dumps(plan))
    timings = {}
    def stage(name, fn):
        start = perf_counter()
        try: return fn()
        finally: timings[name] = round(perf_counter()-start,6)
    started = perf_counter()
    with tempfile.TemporaryDirectory(prefix='zero_doc_pipeline_') as work:
        work = Path(work)
        src = work/('source'+Path(source).suffix.lower())
        shutil.copyfile(source,src)
        ref = None
        if template:
            ref = work/('template'+Path(template).suffix.lower())
            shutil.copyfile(template,ref)
        inspection = stage('inspect',lambda: Package(src).inspect())
        if ref: stage('inspect_template',lambda: Package(ref).inspect())
        approved = None
        if contract is not None:
            from .proposal import check_contract
            if ref is None:
                raise ZeroDocError('contract_requires_template', 'Contract requires a template.', 2)
            approved, field_checks = stage('contract', lambda: check_contract(src, ref, plan, contract))
        stage('dry_run',lambda: fill_template(src,ref,plan,dry_run=True) if ref else apply(src,plan,dry_run=True))
        artifacts = work/'artifacts'; artifacts.mkdir()
        result = artifacts/('result'+(ref or src).suffix)
        edits = stage('apply',lambda: fill_template(src,ref,plan,result) if ref else apply(src,plan,result))
        validation = stage('validate',lambda: validate_template(src,ref,plan,result) if ref else validate(src,result,plan))
        if validation['status']=='failed':
            raise ZeroDocError('pipeline_validation_failed','Generated result failed integrity validation; nothing published.',4)
        rendering = {'status':'not_checked','reason':'No renderer requested.'}
        if backend:
            from .renderers.service import render_document
            try:
                rendering = stage('render',lambda: render_document(result,artifacts/'preview',backend,timeout))
            except ZeroDocError as exc:
                rendering = {'status':'failed','code':exc.code,'message':exc.message}
        layout_review={'status':'not_checked'}
        if rendering.get('checks',{}).get('pdf_reopen')=='pass':
            from .layout_review import compare_layout,missing_content
            from .templates import text_of
            if ref:
                source_nodes=Package(src).nodes
                expected=[text_of(source_nodes[m['source_node_id']]) for m in edits['mappings']]
            else:
                expected=[op['text'] for op in plan['operations']]
            try:
                stage('render_original_layout',lambda: render_document(ref or src,work/'original-preview',backend,timeout))
                layout_review=stage('compare_page_flow',lambda: compare_layout(work/'original-preview/document.pdf',
                                        artifacts/'preview/document.pdf',expected))
            except ZeroDocError as exc:
                from .pdf_reader import open_pdf
                with open_pdf(artifacts/'preview/document.pdf') as pdf:
                    missing=missing_content(pdf,expected)
                layout_review={'status':'failed' if missing else 'not_checked','reason':exc.code,'missing_mapped_text':missing}
        if rendering.get('checks',{}).get('page_geometry')=='warning':
            layout_review['page_geometry']='warning'
            if layout_review['status']!='failed':
                layout_review['status']='warning'
        if layout_review['status'] in ('warning','failed') and (work/'original-preview/document.pdf').is_file():
            shutil.copyfile(work/'original-preview/document.pdf',artifacts/'layout-original.pdf')
            layout_review['original_pdf']='layout-original.pdf'
        report = {
            'schema_version':'1','status':'needs_review',
            'source_sha256':sha(src),'template_sha256':sha(ref) if ref else None,
            'output_sha256':sha(result),'source_nodes':len(inspection['nodes']),
            'result':result.name,'timings_seconds':timings,
            'checks':{'integrity':'pass','meaning':'not_checked','visual_review':'not_checked'},
            'needs_input':validation.get('needs_input',[]),'rendering':rendering,
            'layout_review':layout_review,
            'reports':{'changes':'changes.json','validation':'validation.json'},
        }
        for name,data in [('changes.json',edits),('validation.json',validation),('plan.json',plan)]:
            (artifacts/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        if approved is not None:
            from .proposal import compliance_report
            compliance = compliance_report(approved, field_checks, rendering, artifacts/'preview/document.pdf')
            import re
            residue = []
            for node in Package(result).inspect()['nodes']:
                value = node['text']
                if re.search(r'YYYY|\{\{[^}]+\}\}|기술할 것|작성 후 삭제|제출 시 삭제',value):
                    residue.append({'node':node['id'],'text':value})
            compliance['remaining_template_prompts']=residue
            report['checks']['template_prompts']='needs_review' if residue else 'no_match'
            report['status'] = compliance['status']
            report['reports']['compliance'] = 'compliance.json'
            if rendering.get('checks',{}).get('pdf_reopen')=='pass' and rendering.get('artifacts',{}).get('images'):
                from .preview_html import create_viewer
                create_viewer(artifacts,result,rendering,layout_review)
                report['reports']['viewer']='index.html'
            for name, data in [('contract.json', approved.model_dump()), ('compliance.json', compliance)]:
                (artifacts/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        if authoring_record is not None:
            shutil.copyfile(src,artifacts/'source.docx')
            (artifacts/'authoring.json').write_text(json.dumps(authoring_record,ensure_ascii=False,indent=2),encoding='utf-8')
            report['reports']['authoring']='authoring.json'
        if layout_review['status']=='failed':
            report['status']='failed'
        report['checks']['page_flow']=layout_review['status']
        if intake_record is not None:
            shutil.copyfile(ref, artifacts/('template'+ref.suffix))
            (artifacts/'intake.json').write_text(json.dumps(intake_record,ensure_ascii=False,indent=2),encoding='utf-8')
            report['reports']['intake']='intake.json'
        report['timings_seconds']['total_before_publish'] = round(perf_counter()-started,6)
        (artifacts/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        # Reserve exclusively, then publish prepared artifacts. Roll back only our directory.
        try: output.mkdir()
        except FileExistsError: raise ZeroDocError('output_exists','Another writer created the output directory.',2)
        try:
            for item in artifacts.iterdir():
                if item.is_dir(): shutil.copytree(item,output/item.name)
                else: shutil.copyfile(item,output/item.name)
        except Exception:
            shutil.rmtree(output)
            raise
        return report
