"""Exercise unrelated templates, page sizes and overflow modes on native output."""
from pathlib import Path
import argparse
import json
import pymupdf
from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.shared import Cm,Pt
from zero_doc.package import Package,sha
from zero_doc.webapp import typed_source
from zero_doc.pipeline import run_pipeline
from zero_doc.layout_review import compare_layout,page_geometry,table_border_crossings
from zero_doc.pdf_reader import open_pdf


def verify(root,iris):
    root.mkdir(parents=True,exist_ok=False)
    results=[]
    def record(case,actual):
        results.append({'case':case,**actual})
        (root/'cases.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    for name,expected in [('example',True),('sample-proposal',False),('cycle-6/document',True),('cycle-7/document',False)]:
        observed=compare_layout(iris/'layout-baseline/document.pdf',iris/name/'preview/document.pdf')
        record(name,observed)
        assert bool(observed['new_breaks'])==expected
    for name,w,h,policy in [('민원 회신',16,22,False),('민원 회신 재출력',16,22,True),('현장 점검',21,29.7,True)]:
        case=root/name
        case.mkdir()
        doc=Document()
        doc.sections[0].page_width=Cm(w)
        doc.sections[0].page_height=Cm(h)
        doc.add_heading(name,level=1)
        t=doc.add_table(rows=1,cols=2)
        t.style='Table Grid'
        t.cell(0,0).text='처리 내용'
        t.cell(0,1).text='입력'
        t.rows[0].height=Pt(16)
        t.rows[0].height_rule=WD_ROW_HEIGHT_RULE.EXACTLY
        doc.add_paragraph('확인자 서명란')
        template=case/'template.docx'
        doc.save(template)
        key=next(n['id'] for n in Package(template).inspect()['nodes'] if n['text']=='입력')
        source=case/'source.docx'
        value=' '.join(f'확인 항목 {i} 처리 완료.' for i in range(1,18))
        typed_source(source,value)
        plan={'schema_version':'1','source_sha256':sha(source),'template_sha256':sha(template),
              'grow_mapped_rows':policy,'slots':[{'target_id':key,'expected_text':'입력','source_node_ids':['p-0001']}]}
        report=run_pipeline(source,plan,case/'run',template,'word')
        assert report['rendering'].get('checks',{}).get('pdf_reopen')=='pass',report['rendering']
        changes=json.loads((case/'run/changes.json').read_text(encoding='utf-8'))
        layout=report['layout_review']
        record(name,{'expanded_rows':changes['expanded_rows'],'layout':layout,'checks':report['rendering']['checks']})
        if policy:
            assert changes['expanded_rows'] and not layout['missing_mapped_text']
        else:
            assert layout['missing_mapped_text'], 'Expected fixed row to clip text in Word'
    with pymupdf.open() as pdf:
        p=pdf.new_page(width=200,height=150)
        p.draw_rect(pymupdf.Rect(20,20,120,60))
        p.insert_text((100,42),'AAAAA',fontsize=12)
        p.insert_text((187,90),'outside',fontsize=14)
        with open_pdf(pdf.tobytes()) as pages:
            for page in pages:
                hits=table_border_crossings(page)
                outside=page_geometry(page)
        record('합성 페이지 경계와 표 테두리',{'border_crossings':hits,'outside':outside})
        assert hits and outside
    from zero_doc.authoring_pipeline import run_authoring_pipeline
    lines=[f'점검기록 {i:03}호' for i in range(1,81)]
    references=list(range(1,len(lines)+1))
    body='\n'.join(lines)
    draft={'document_type':'안내','title':'시설 점검 기록','blocks':[
        {'kind':'table','text':'시설 점검 현황','source_lines':references,'table':{'headers':['구분','확인 내역'],
         'rows':[{'cells':['정기 점검',body],'source_lines':references}]}}]}
    for form,fmt in [('notice','docx'),('public_report','hwp')]:
        out=root/(form+'-flow')
        report=run_authoring_pipeline(body,out,output_format=fmt,form=form,edited_draft=draft)
        with pymupdf.open(out/'preview/document.pdf') as pdf:
            printed=''.join(''.join(p.get_text().split()) for p in pdf)
            missing=[s for s in lines if ''.join(s.split()) not in printed]
            record(form,{'format':fmt,'pages':len(pdf),'missing':missing,'coverage':report['output_review']['status']})
            assert not missing and report['output_review']['status']=='pass'


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--iris',type=Path,default=Path('output/iris-review'))
    args=parser.parse_args()
    verify(args.output,args.iris)
