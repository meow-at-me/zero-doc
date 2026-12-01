"""Government grant form compatibility sample, not a submission-ready application."""
from pathlib import Path
import json
from docx import Document
from zero_doc.services import Package, sha, ZeroDocError
from zero_doc.templates import fill_template, validate_template
from zero_doc.hwpx_templates import leaf_texts, simple_slot

root = Path(__file__).resolve().parents[1]
d = root/'examples/grant_application'
d.mkdir(exist_ok=True)
ref = root/'references/downloads/mss_startup_application.hwpx'
p = Package(ref)
values = {
    46:'가상제조기업(테스트)', 51:'2023.01.10', 55:'법인사업자', 58:'단독대표',
    61:'미입력(테스트)', 62:'미입력(테스트)', 65:'경기도 가상시',
    68:'소형 제조설비용 진동 모니터링 센서 모듈(가상 과제)',
    87:'7,000만원', 88:'778만원', 89:'7,778만원',
    119:'진동 모니터링 센서 모듈',122:'제조설비 상태감시 장치',
    126:'소형 제조설비에 부착하여 진동을 수집하고 이상 징후를 표시하는 센서 모듈이다. 이번 과제에서는 시제품 10개를 제작하고 수집 안정성을 검증할 계획이다.',
    139:'협약기간에는 시제품 제작과 성능 검증을 추진한다. 양산은 검증 결과와 추가 자금 확보 여부를 확인한 뒤 결정한다.',
    144:'1개월 차 요구사항 정리, 2~3개월 차 회로·외장 제작, 4개월 차 시험과 개선을 추진할 예정이다.',
    148:'센서 시제품 10개, 회로·외장 설계자료 각 1식, 성능시험 결과서 1부를 목표로 한다.',
    166:' ◦ 본 가상 과제는 소형 제조설비의 상태를 지속적으로 확인하기 어려운 문제를 해결하기 위해 기획했다.',
    168:'   - 고객 수요와 기존 제품의 한계는 아직 확인되지 않았다. 인터뷰와 비교시험을 통해 검증할 예정이다.',
    187:' ◦ 진동 센서와 데이터 수집 회로를 결합한 부착형 모듈을 개발할 계획이다. 현재는 개념 설계 단계이다.',
    203:' ◦ 초기 고객은 소형 제조설비를 운영하는 사업장으로 가정한다. 시장 규모와 구매 의향은 추가 조사가 필요하다.',
    221:' ◦ 요구사항 정리 → 회로·외장 설계 → 시제품 10개 제작 → 시험과 개선 순으로 추진한다.',
    233:' ◦ 시험 결과가 목표 성능에 도달한 경우에 한해 현장 실증을 협의한다. 구매 계약은 확정되지 않았다.',
    245:'요구사항·설계',246:'협약 1개월 차',247:'회로·외장 설계자료 작성',
    249:'시제품 제작',250:'협약 2~3개월 차',251:'센서 모듈 10개 제작',
    253:'시험 및 개선',254:'협약 4개월 차',255:'수집 안정성 시험 및 결과서 작성',
    307:'7,778만원',308:'7,000만원',309:'778만원',311:'90.0%',312:'10.0%',
    380:' ◦ 추가 자금은 확보되지 않았다. 시험 결과와 고객 수요를 확인한 후 조달 방안을 검토할 예정이다.',
    398:' ◦ 대표자 역량과 수행 이력은 미입력 상태이며, 확인 자료를 받은 뒤 작성해야 한다.',
    413:'0',417:'0',485:' ◦ 보유 장비·시설은 확인되지 않았다. 외부 제작·시험 시설 이용을 검토할 예정이다.',
}
source=Document(); slots=[]; blocked=[]
for index,value in values.items():
    key=f'p-{index:04d}'; ts=leaf_texts(p.nodes[key][1],p.ns)
    if not simple_slot(p.nodes[key][1]):
        blocked.append({'target_id':key,'requested_text':value,'reason':'nested table or inline control; not filled'})
        continue
    source.add_paragraph(value)
    slots.append({'target_id':key,'expected_text':''.join(t.text or '' for t in ts),
                  'source_node_ids':[f'p-{len(slots)+1:04d}'],
                  'run_texts':[value]+['']*(max(1,len(ts))-1)})
src=d/'source.docx';source.save(src)
plan={'schema_version':'1','source_sha256':sha(src),'template_sha256':sha(ref),'slots':slots}
def save(name,value): (d/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
save('plan.json',plan)
save('blocked_slots.json',blocked)
save('dry_run.json',fill_template(src,ref,plan,dry_run=True))
out=d/'result.hwpx';fill_template(src,ref,plan,out)
save('validation.json',validate_template(src,ref,plan,out))
# Deliberately probe the complex budget-description cell: must reject, not destroy fwSpace.
probe=dict(plan);probe['slots']=[dict(slots[0],target_id='p-0328',expected_text=' •')]
try:
    fill_template(src,ref,probe,dry_run=True)
    raise AssertionError('Complex cell should have been rejected')
except ZeroDocError as e: save('unsupported_probe.json',{'code':e.code,'message':e.message})
save('source_manifest.json',{'source_url':'https://www.mss.go.kr/site/smba/ex/bbs/View.do?bcIdx=1069575&cbIdx=310',
    'title':'2026년 지역 첨단제조 스타트업 스케일업 창업기업 사업계획서 양식','publisher':'중소벤처기업부',
    'published_or_updated_at':'2026-07-03','accessed_at':'2026-11-06','file_name':ref.name,'format':'hwpx',
    'sha256':sha(ref),'license_label':'미확인','allowed_uses':'확인되지 않음; 로컬 호환성 검사만 수행',
    'redistribution_verified':False,'modification_verified':False})
print('filled',len(slots),'slots; complex cell rejected')
