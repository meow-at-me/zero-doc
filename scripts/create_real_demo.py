from pathlib import Path
import json
from docx import Document
from zero_doc.services import Package,sha
from zero_doc.templates import fill_template,validate_template
D=Path(__file__).resolve().parents[1]/'examples'/'real_school_form'
ref=D.parents[1]/'references'/'downloads'/'syu_club_plan.docx'
# All content is fictional input data, not facts about the institution or an application.
data=[('p-0003','문서 자동화 직무 체험 — 가상 테스트용, 제출용 아님'),('p-0005','대면'),('p-0007','문서 자동화에 관심 있는 대학생'),('p-0009','10명'),('p-0011','미정'),('p-0013','미정'),('p-0017','매월 둘째 주 금요일 14:00~16:00 (2시간)'),('p-0023','미정'),('p-0026','업무 문서의 구조를 분석하고, 원문을 보존하면서 정해진 양식에 입력하는 과정을 실습한다.'),('p-0032','문서 구조와 개인정보 보호 원칙을 익힌다. 실제 개인정보는 실습에 사용하지 않는다.'),('p-0034','항목별 입력 위치를 찾고 글꼴·문단 간격·표 셀 서식을 확인한다.'),('p-0036','승인된 경우에 한해 자동 입력을 실행한다. 수치·단위·조건의 누락 여부를 확인한다.'),('p-0038','원문과 결과 문서를 대조하고 잘림·겹침·페이지 나눔을 점검한다. 오류가 있으면 수정 후 재검증한다.')]
a=Document()
for _,text in data: a.add_paragraph(text)
src=D/'original.docx'; a.save(src)
b=Package(ref)
plan={'schema_version':'1','source_sha256':sha(src),'template_sha256':sha(ref),'protected_node_ids':[k for k in b.nodes if k not in dict(data)],'slots':[{'target_id':target,'expected_text':''.join(t.text or '' for t in b.nodes[target][2]),'source_node_ids':[f'p-{i+1:04d}']} for i,(target,_) in enumerate(data)]}
(D/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
out=D/'formatted.docx'; report=fill_template(src,ref,plan,out)
report.update(validate_template(src,ref,plan,out))
report['needs_input']=['멘토명','멘토 소속/직책','멘토 경력','Profile 및 이력서 인적사항']
(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('real school form filled')
