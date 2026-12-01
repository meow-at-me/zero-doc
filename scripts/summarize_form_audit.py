"""Postprocess audit evidence; additional dry-run probes do not call a model or COM."""
from copy import deepcopy
from pathlib import Path
import json
import re
import zipfile
import pymupdf
from lxml import etree as E
from zero_doc.package import Package,sha,HP
from zero_doc.templates import fill_template
from zero_doc.hwp_bridge import _texts,_canonical
from zero_doc.hwpx_templates import simple_slot,leaf_texts
from zero_doc.package import inspected_text
from zero_doc.webapp import typed_source

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'examples/collection_audit/run1'
summary=json.loads((OUT/'summary.json').read_text(encoding='utf-8'))
evidence=[]


def attempt(fn):
    try:
        r=fn();return {'status':'accepted','needs_input':r.get('needs_input',[]),'checks':r.get('checks',{})}
    except Exception as exc:return {'status':'rejected','code':getattr(exc,'code',type(exc).__name__),'message':str(exc)}


for case in summary:
    folder=OUT/case['id'];row={'id':case['id'],'source_hash_unchanged':sha(ROOT/case['source_file'])==case['source_sha256']}
    if 'inventory' not in case:
        row['status']='pdf_only_blocked';evidence.append(row);continue
    template=folder/'native.hwpx'
    if not template.exists():template=ROOT/('references/downloads/mss_market_plan.hwpx' if case['id']=='06-government-plan' else 'references/downloads/mss_startup_application.hwpx')
    pkg=Package(template)
    row['source_template']=str(template.relative_to(ROOT))
    row['page_counts']={name:metrics['pages'] for name,metrics in case.get('pdf_metrics',{}).items()}
    row['word_pages']=case.get('word_pdf_metrics',{}).get('pages')
    row['source_coverage']={}
    for variant,source in [('single-slot',folder/'short-source.docx'),('long-slot',folder/'long-source.docx'),
                           ('multi-field',ROOT/('examples/government_form/application_source.docx' if case['id']=='06-government-plan' else 'examples/grant_application/source.docx'))]:
        pdf=folder/variant/'preview/document.pdf';result=folder/variant/'result.hwpx'
        if not pdf.exists():continue
        with pymupdf.open(pdf) as doc:
            text=_canonical([p.get_text() for p in doc])
            missing=[v for v in _texts(source) if _canonical([v]) not in text]
        changed=Package(result)
        preview_parts=[n for n in pkg.data if n.lower().startswith('preview/')]
        same=[n for n in preview_parts if pkg.data[n]==changed.data.get(n)]
        row['source_coverage'][variant]={'source_text_nodes':len(_texts(source)),
            'missing_from_pdf':missing,'preview_cache_parts':preview_parts,'unchanged_preview_parts':same,
            'retained_placeholder_paragraphs':sum(bool(re.search(r'OOOO|OOO|○○|※',n['text'])) for n in changed.inspect()['nodes'])}
        plan=json.loads((folder/variant/'plan.json').read_text(encoding='utf-8'))
        # Explicit source->result mapping permits a trustworthy PDF coverage check;
        # template text itself must not be treated as newly generated content.
        row['source_coverage'][variant]['mapped_fields']=len(plan['slots'])
        report=json.loads((folder/variant/'report.json').read_text(encoding='utf-8'))
        row['source_coverage'][variant]['reported_needs_input']=report['needs_input']
        if variant=='multi-field':
            pairs=[]
            for page in range(1,min(case['pdf_metrics']['baseline']['pages'],report['rendering']['pages'])+1):
                a=folder/'baseline'/f'page-{page:03d}.png';b=folder/variant/'preview'/f'page-{page:03d}.png'
                with pymupdf.open(folder/'baseline/document.pdf') as d:old=d[page-1].get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).samples
                with pymupdf.open(pdf) as d:new=d[page-1].get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).samples
                pairs.append({'page':page,'pixel_equal':old==new})
            row['unchanged_page_pixels']=pairs
    plan=json.loads((folder/'single-slot-plan.json').read_text(encoding='utf-8'))
    wrong=folder/'wrong-field-type.docx';typed_source(wrong,'1,000만원')
    wrong_plan=deepcopy(plan);wrong_plan['source_sha256']=sha(wrong)
    wrong_plan['slots'][0]['run_texts']=['1,000만원']+['']*(len(wrong_plan['slots'][0]['run_texts'])-1)
    row['wrong_semantic_field_type']=attempt(lambda:fill_template(wrong,template,wrong_plan,dry_run=True))
    row['required_field_policy']={'declared_required_fields':plan.get('required_node_ids',[]),
        'candidate_empty_cell_paragraphs':len(case['inventory']['template_candidates']['empty_cell_candidates']),
        'note':'No semantic required-field inference is provided. Zero needs_input does not mean all actual mandatory fields were filled.'}
    if case['id']=='07-grant-form':
        node=pkg.nodes['p-0328'];value=' • 시제품 제작비 1,000만원(검수용)'
        src=folder/'inline-budget.docx';typed_source(src,value)
        texts=leaf_texts(node[1],HP)
        probe={'schema_version':'1','source_sha256':sha(src),'template_sha256':sha(template),'slots':[
            {'target_id':'p-0328','expected_text':''.join(inspected_text(t) for t in texts),
             'source_node_ids':['p-0001'],'run_texts':[value]+['']*(max(1,len(texts))-1)}]}
        row['inline_budget_cell_current_behavior']=attempt(lambda:fill_template(src,template,probe,dry_run=True))
    with zipfile.ZipFile(folder/'roundtrip.docx') as z:
        external=[]
        for part in z.namelist():
            if part.endswith('.rels'):
                for rel in E.fromstring(z.read(part)):
                    if rel.get('TargetMode')=='External':external.append({'part':part,**dict(rel.attrib)})
        row['docx_external_relationships']=external
    evidence.append(row)

(OUT/'findings.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(evidence,ensure_ascii=False,indent=2))
