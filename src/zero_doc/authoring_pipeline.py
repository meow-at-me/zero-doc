"""Memo -> authored draft -> native files -> roundtrip -> render, with stage results."""
import json
from pathlib import Path
import tempfile
import shutil
from time import perf_counter
from .package import Package, ZeroDocError, sha
from .authoring import author_document
from .draft_document import write_draft
from .drafting import report_draft_risks

def run_authoring_pipeline(text, output, profile='auto', output_format='hwp', render=True, progress=None, form='auto', diagnostics_dir=None, image_data=None, edited_draft=None, cancel_event=None):
    output=Path(output)
    if output.exists(): raise ZeroDocError('output_exists','결과 폴더가 이미 있습니다.',2)
    if output_format not in ('hwp','docx'):raise ZeroDocError('invalid_format','HWP 또는 DOCX를 선택하세요.',2)
    stages=[]
    if image_data is not None:
        from .document_media import validate_image
        validate_image(image_data)
    def stage(name, fn):
        if cancel_event is not None and cancel_event.is_set():raise ZeroDocError('cancelled','작업을 취소했습니다. 이전 결과는 저장된 작업에서 열 수 있습니다.',2)
        record={'name':name,'status':'running'};stages.append(record)
        if progress:progress(stages)
        start=perf_counter()
        try:
            value=fn();record['status']='pass';return value
        except Exception:
            record['status']='fail';raise
        finally:
            record['seconds']=round(perf_counter()-start,3)
            if progress:progress(stages)
    with tempfile.TemporaryDirectory(prefix='zero_doc_authored_') as temp:
        work=Path(temp)
        if edited_draft is None:
            draft,metadata=stage('초안 작성·문체 윤문',lambda:author_document(text,profile=profile,form=form))
        else:
            from .drafting import check_draft
            draft=stage('수정 초안 확인',lambda:check_draft(edited_draft,text))
            metadata={'provider':'user_edit','calls':0,'external_processing':False,'meaning':'not_checked'}
        from .public_form import select_form, FORM_PATH, form_info
        selected_form=select_form(draft,form)
        content_review=stage('원문 대조',lambda:report_draft_risks(text,draft,form=selected_form))
        if content_review['status']=='warning':
            stages[-1]['status']='warning'
            if progress:progress(stages)
        (work/'source.txt').write_text(text,encoding='utf-8')
        (work/'draft.json').write_text(draft.model_dump_json(indent=2),encoding='utf-8')
        if image_data is not None:(work/'attachment.bin').write_bytes(image_data)
        stage('서식 적용',lambda:write_draft(text,draft.model_dump(),work/'result.docx',form=selected_form))
        if image_data is not None:
            from .document_media import embed_image
            stage('첨부 이미지 배치',lambda:embed_image(work/'result.docx',image_data))
        stage('문서 구조 검사',lambda:Package(work/'result.docx').inspect())
        conversions=[];result=work/'result.docx';render_input=result;backend='word'
        if output_format=='hwp':
            from .hwp_bridge import convert_document
            conversions.append(stage('HWP 저장·재열기·원문 대조',lambda:convert_document(result,work/'result.hwp',verification_output=work/'result.hwpx',diagnostics_dir=diagnostics_dir)))
            result=work/'result.hwp'
            render_input=work/'result.hwpx';backend='hancom'
        rendering={'status':'not_checked'}
        if render:
            from .renderers.service import render_document
            try:rendering=stage('한글 페이지 출력' if backend=='hancom' else 'Word 페이지 출력',lambda:render_document(render_input,work/'preview',backend,90))
            except ZeroDocError as exc:rendering={'status':'failed','code':exc.code,'message':exc.message}
        output_review={'status':'not_checked'}
        if (work/'preview/document.pdf').is_file():
            from .output_checks import check_pdf
            output_review=stage('출력 내용 누락 검사',lambda:check_pdf(work/'preview/document.pdf',draft))
            if rendering.get('checks',{}).get('page_geometry')=='warning':
                output_review.update(status='warning',page_geometry='warning')
            if output_review['status']=='warning':stages[-1]['status']='warning'
        report={'status':'needs_review','result':result.name,'draft':draft.model_dump(),
            'output_review':output_review,
            'form_template_sha256':sha(FORM_PATH) if selected_form=='public_report' else None,
            'form':form_info(selected_form),
            'needs_input':draft.needs_input,'authoring':metadata,'content_review':content_review,'rendering':rendering,'conversions':conversions,
            'stages':stages,'source_sha256':sha(work/'source.txt'),'output_sha256':sha(result),
            'checks':{'package_parse':'pass','application_reopen':'pass' if conversions else 'not_checked',
                      'meaning':'not_checked','visual_review':'not_checked'}}
        if output_review.get('missing_text'):
            report['status']='failed'
        (work/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        # Exclusive publish; only a fully prepared native document is exposed as result.
        try:output.mkdir()
        except FileExistsError:raise ZeroDocError('output_exists','결과 폴더가 이미 있습니다.',2)
        try:
            for item in work.iterdir():
                if item.is_dir():shutil.copytree(item,output/item.name)
                else:shutil.copyfile(item,output/item.name)
        except Exception:
            shutil.rmtree(output);raise
        return report
