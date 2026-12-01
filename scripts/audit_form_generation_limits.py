"""Synthetic boundary probes of the authored layouts, without model calls."""
import argparse
import json
from pathlib import Path
from zero_doc.draft_document import write_draft
from zero_doc.hwp_bridge import convert_document
from zero_doc.renderers.service import render_document

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    sample=json.loads((ROOT/'examples/public_form/acceptance-r1/parent_notice/draft.json').read_text(encoding='utf-8'))
    cases=[]
    for name,source,draft in [
        ('school-short',(ROOT/'examples/public_form/parent_notice.txt').read_text(encoding='utf-8'),sample),
        ('school-long','가상누리초등학교 학부모 안내. 동의서를 제출해 주세요.',
         {'document_type':'가정통신문','title':'가상 현장체험학습 장문 안내 검수','blocks':[
             {'kind':'heading','text':'운영 안내','source_lines':[1]}]+[
             {'kind':'paragraph','text':('활동 계획과 준비물은 사전 안내를 확인해 주시기 바랍니다. 일정은 기상 여건에 따라 변경될 수 있으며, 참여가 어려운 경우 담임 선생님께 알려 주시기 바랍니다. '*8)+f'검수 문단 {i+1}.','source_lines':[1]} for i in range(8)]}),
    ]:
        folder=a.output/name;folder.mkdir();row={'case':name,'synthetic_layout_probe':True,'model_calls':0,'stages':{}}
        try:
            write_draft(source,draft,folder/'result.docx',form='school_notice')
            row['stages']['convert']=convert_document(folder/'result.docx',folder/'result.hwp',60,verification_output=folder/'result.hwpx')
            row['stages']['hancom']=render_document(folder/'result.hwpx',folder/'hancom','hancom',60)
            row['stages']['word']=render_document(folder/'result.docx',folder/'word','word',60)
        except Exception as exc:row['error']={'code':getattr(exc,'code',type(exc).__name__),'message':str(exc)}
        (folder/'draft.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf-8')
        (folder/'audit.json').write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8');cases.append(row)
        (a.output/'summary.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
        print(name,json.dumps({k:v.get('pages') for k,v in row['stages'].items()}),row.get('error'),flush=True)


if __name__=='__main__':main()
