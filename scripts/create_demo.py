from pathlib import Path
import json
from docx import Document
from docx.shared import Pt, Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from zero_doc.services import Package,sha
from zero_doc.templates import fill_template,validate_template

D=Path(__file__).resolve().parents[1]/'examples'/'school_event'
def font(style,size,bold=False):
    style.font.name='맑은 고딕'; style.font.size=Pt(size); style.font.bold=bold
    style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'맑은 고딕')

def make():
    D.mkdir(parents=True,exist_ok=True)
    source=D/'original.docx'; template=D/'reference_form.docx'; output=D/'formatted.docx'
    a=Document(); font(a.styles['Normal'],10)
    texts=['2026 가상학교 독서 행사 운영 계획','학생의 독서 경험을 나누고 학급 간 교류를 돕기 위해 독서 행사를 운영한다.','2026. 11. 20. 13:00~15:00 / 학교 도서관','대상은 5학년 학생 30명이며 참여는 희망자에 한한다.','승인된 경우에 한해 모둠별 독서 발표와 책 소개 활동을 시행한다.','13:00~13:20 행사 안내 및 모둠 구성','13:20~14:30 독서 발표 및 책 소개','14:30~15:00 활동 정리','재료비 100,000원, 인쇄비 50,000원으로 총 150,000원을 편성한다.','예산은 승인 후 집행하며, 참여 인원이 변경되면 운영 내용을 재검토할 수 있다.','담당 교사는 활동 전 안전 수칙을 안내한다. 도서관 이용이 어려운 경우 일정과 장소를 별도로 안내할 예정이다.']
    for t in texts: a.add_paragraph(t)
    a.save(source)
    b=Document(); sec=b.sections[0]; sec.page_width=Cm(21); sec.page_height=Cm(29.7)
    sec.top_margin=Cm(1.8); sec.bottom_margin=Cm(1.8); sec.left_margin=Cm(2); sec.right_margin=Cm(2)
    for name,size,bold in [('Normal',11,False),('Title',18,True),('Heading 1',12,True)]: font(b.styles[name],size,bold)
    normal=b.styles['Normal'].paragraph_format; normal.space_after=Pt(5); normal.line_spacing=1.2
    b.styles['Heading 1'].paragraph_format.space_before=Pt(9)
    b.styles['Heading 1'].paragraph_format.space_after=Pt(4)
    b.styles['Heading 1'].paragraph_format.keep_with_next=True
    b.add_paragraph('{{제목}}','Title')
    approval=b.add_table(rows=2,cols=3); approval.style='Table Grid'
    for c,t in zip(approval.rows[0].cells,['담당','부장','교장']): c.text=t
    for c in approval.rows[1].cells: c.text=''
    slots=[('1 목적','{{목적}}',[1]),('2 일시 및 대상','{{일시대상}}',[2,3]),('3 운영 내용','{{운영}}',[4]),('4 세부 일정','{{일정}}',[5,6,7]),('5 예산','{{예산}}',[8,9]),('6 안전 및 변경 안내','{{안전}}',[10])]
    for heading,token,_ in slots:
        b.add_paragraph(heading,'Heading 1'); b.add_paragraph(token)
    b.save(template)
    nodes=Package(template).inspect()['nodes']; ids={n['text']:n['id'] for n in nodes}
    mappings=[{'target_id':ids['{{제목}}'],'expected_text':'{{제목}}','source_node_ids':['p-0001']}]
    for _,token,indexes in slots: mappings.append({'target_id':ids[token],'expected_text':token,'source_node_ids':[f'p-{i+1:04d}' for i in indexes]})
    plan={'schema_version':'1','source_sha256':sha(source),'template_sha256':sha(template),'protected_node_ids':[n['id'] for n in nodes if '{{' not in n['text']],'slots':mappings}
    (D/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
    report=fill_template(source,template,plan,output)
    report.update(validate_template(source,template,plan,output))
    (D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(output)
if __name__=='__main__': make()
