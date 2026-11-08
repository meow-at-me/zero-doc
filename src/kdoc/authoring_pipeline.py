"""Memo -> authored draft -> native files -> roundtrip -> render, with stage results."""
import json
from pathlib import Path
import tempfile
import shutil
from time import perf_counter
from .package import Package, KdocError, sha
from .authoring import author_document
from .draft_document import write_draft

def run_authoring_pipeline(text, output, profile='auto', output_format='hwp', render=True, progress=None):
    output=Path(output)
    if output.exists(): raise KdocError('output_exists','결과 폴더가 이미 있습니다.',2)
    if output_format not in ('hwp','docx'):raise KdocError('invalid_format','HWP 또는 DOCX를 선택하세요.',2)
    stages=[]
    def stage(name, fn):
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
    with tempfile.TemporaryDirectory(prefix='kdoc_authored_') as temp:
        work=Path(temp)
        draft,metadata=stage('문장 작성',lambda:author_document(text,profile=profile))
        (work/'source.txt').write_text(text,encoding='utf-8')
        (work/'draft.json').write_text(draft.model_dump_json(indent=2),encoding='utf-8')
        stage('서식 적용',lambda:write_draft(text,draft.model_dump(),work/'result.docx'))
        stage('문서 구조 검사',lambda:Package(work/'result.docx').inspect())
        conversions=[];result=work/'result.docx';render_input=result;backend='word'
        if output_format=='hwp':
            from .hwp_bridge import convert_document
            conversions.append(stage('HWP 저장·재열기',lambda:convert_document(result,work/'result.hwp')))
            result=work/'result.hwp'
            conversions.append(stage('HWP 왕복 대조',lambda:convert_document(result,work/'result.hwpx')))
            render_input=work/'result.hwpx';backend='hancom'
        rendering={'status':'not_checked'}
        if render:
            from .renderers.service import render_document
            try:rendering=stage('한글 페이지 출력' if backend=='hancom' else 'Word 페이지 출력',lambda:render_document(render_input,work/'preview',backend,90))
            except KdocError as exc:rendering={'status':'failed','code':exc.code,'message':exc.message}
        report={'status':'needs_review','result':result.name,'draft':draft.model_dump(),
            'needs_input':draft.needs_input,'authoring':metadata,'rendering':rendering,'conversions':conversions,
            'stages':stages,'source_sha256':sha(work/'source.txt'),'output_sha256':sha(result),
            'checks':{'package_parse':'pass','application_reopen':'pass' if conversions else 'not_checked',
                      'meaning':'not_checked','visual_review':'not_checked'}}
        (work/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        # Exclusive publish; only a fully prepared native document is exposed as result.
        try:output.mkdir()
        except FileExistsError:raise KdocError('output_exists','결과 폴더가 이미 있습니다.',2)
        try:
            for item in work.iterdir():
                if item.is_dir():shutil.copytree(item,output/item.name)
                else:shutil.copyfile(item,output/item.name)
        except Exception:
            shutil.rmtree(output);raise
        return report
