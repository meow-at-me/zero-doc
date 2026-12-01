"""Measured compatibility audit of all eight collected source-page cases.

No model calls. Real native applications render the original and edited native
templates. PDF-only cases are explicitly blocked, never recreated and passed off
as a successful edit of the source form.
"""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
from time import perf_counter
from lxml import etree as E
import pymupdf
from zero_doc.package import Package,ZeroDocError,sha,HP
from zero_doc.hwp_bridge import convert_document,_texts,_canonical
from zero_doc.renderers.service import render_document
from zero_doc.pipeline import run_pipeline
from zero_doc.templates import fill_template
from zero_doc.hwpx_templates import simple_slot,leaf_texts
from zero_doc.analysis import analyze_template

ROOT=Path(__file__).resolve().parents[1]
COLLECTION=ROOT/'references/downloads/collection-20261112/collection.json'
NATIVE={
 '04-official-form1':'src/zero_doc/assets/official_letter_original.hwp',
 '05-official-form2':'src/zero_doc/assets/simple_draft_original.hwp',
 '06-government-plan':'references/downloads/mss_market_plan.hwpx',
 '07-grant-form':'references/downloads/mss_startup_application.hwpx',
}


def save(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def source_doc(path,lines):
    # Reuse the application's paragraph-input format, not a recreated template.
    from zero_doc.webapp import typed_source
    typed_source(path,'\n'.join(lines))


def call(case,name,fn):
    started=perf_counter();print(case['id'],name,'running',flush=True)
    try:
        result=fn();row={'status':'completed','seconds':round(perf_counter()-started,3),'result':result}
    except Exception as exc:
        row={'status':'rejected','seconds':round(perf_counter()-started,3),
             'code':getattr(exc,'code',type(exc).__name__),'message':str(exc)}
    case['stages'][name]=row
    print(case['id'],name,row['status'],row.get('code',''),flush=True)
    return row


def pdf_metrics(path):
    with pymupdf.open(path) as doc:
        pages=[]
        for index,page in enumerate(doc):
            spans=[s for b in page.get_text('dict')['blocks'] if 'lines' in b for l in b['lines'] for s in l['spans']]
            outside=[s['text'] for s in spans if not (page.rect+pymupdf.Rect(-1,-1,1,1)).contains(pymupdf.Rect(s['bbox']))]
            pages.append({'page':index+1,'characters':len(page.get_text()),'outside_page':outside,
                          'image_count':len(page.get_images()),'fonts':sorted({s['font'] for s in spans}),
                          'replacement_characters':page.get_text().count('\ufffd')})
        return {'pages':len(doc),'blank_text_pages':[p['page'] for p in pages if not p['characters']],
                'page_details':pages}


def plan_for(source,template,target,value):
    pkg=Package(template);texts=leaf_texts(pkg.nodes[target][1],HP)
    return {'schema_version':'1','source_sha256':sha(source),'template_sha256':sha(template),
            'slots':[{'target_id':target,'expected_text':''.join(_text(t) for t in texts),
                      'source_node_ids':['p-0001'],'run_texts':[value]+['']*(max(1,len(texts))-1)}]}


def _text(t):
    from zero_doc.package import inspected_text
    return inspected_text(t)


def native_inventory(path):
    pkg=Package(path);tables=[t for r in pkg.roots.values() for t in r.iter(f'{{{HP}}}tbl')]
    text_nodes=[(key,n) for key,n in pkg.nodes.items() if simple_slot(n[1])]
    return {'paragraphs':len(pkg.nodes),'tables':len(tables),
            'nested_tables':sum(any(a.tag==f'{{{HP}}}tbl' for a in t.iterancestors()) for t in tables),
            'simple_slot_paragraphs':len(text_nodes),
            'mixed_run_slots':sum(len(leaf_texts(n[1],HP))>1 for _,n in text_nodes),
            'compound_paragraphs':len(pkg.nodes)-len(text_nodes),
            'parts':len(pkg.data),'binary_parts':[name for name in pkg.data if name.startswith('BinData/')],
            'template_candidates':analyze_template(path)}


def choose_target(pkg,case_id):
    if case_id=='07-grant-form':return 'p-0046','가상제조연구소(검수)'
    if case_id=='06-government-plan':
        return next((k,'가상협력기관(검수)') for k,v in pkg.nodes.items()
                    if simple_slot(v[1]) and not ''.join(_text(t) for t in leaf_texts(v[1],HP)).strip()
                    and any(a.tag==f'{{{HP}}}tc' for a in v[1].iterancestors()))
    for key,node in pkg.nodes.items():
        value=''.join(_text(t) for t in leaf_texts(node[1],HP))
        if simple_slot(node[1]) and ('제목' in value.replace(' ', '') or '제목' in value):
            return key,'가상 주민 디지털 교육 운영 계획(검수)'
    raise ValueError('No verified title slot')


def audit_native(case,folder):
    src=ROOT/NATIVE[case['id']];before=sha(src)
    template=src
    if src.suffix=='.hwp':
        template=folder/'native.hwpx'
        row=call(case,'hwp_to_hwpx',lambda:convert_document(src,template,60))
        if row['status']!='completed':return
    save(folder/'inventory.json',native_inventory(template))
    case['inventory']=native_inventory(template)
    baseline=call(case,'native_baseline_render',lambda:render_document(template,folder/'baseline','hancom',60))
    row=call(case,'native_to_docx',lambda:convert_document(src,folder/'roundtrip.docx',60,
             verification_output=folder/'roundtrip-verification.hwpx',diagnostics_dir=folder/'conversion-diagnostics'))
    if row['status']=='completed':
        word=call(case,'docx_word_render',lambda:render_document(folder/'roundtrip.docx',folder/'word','word',60))
        if word['status']=='completed':case['word_pdf_metrics']=pdf_metrics(folder/'word/document.pdf')
    pkg=Package(template);target,value=choose_target(pkg,case['id'])
    source=folder/'short-source.docx';source_doc(source,[value]);plan=plan_for(source,template,target,value)
    save(folder/'single-slot-plan.json',plan)
    case['probe_target']={'node_id':target,'before':plan['slots'][0]['expected_text'],'after':value}
    call(case,'single_slot_pipeline',lambda:run_pipeline(source,plan,folder/'single-slot',template,'hancom',60))
    protected=deepcopy(plan);protected['protected_node_ids']=[target]
    call(case,'protection_probe',lambda:fill_template(source,template,protected,dry_run=True))
    multi_source=folder/'multi-source.docx';source_doc(multi_source,[value,'예산 승인 시에 한해 추진하며 미승인 시 실시하지 않음.'])
    multi=deepcopy(plan);multi['source_sha256']=sha(multi_source)
    multi['slots'][0]['source_node_ids']=['p-0001','p-0002'];multi['slots'][0].pop('run_texts',None)
    call(case,'multiple_paragraphs_one_slot',lambda:fill_template(multi_source,template,multi,dry_run=True))
    compound=next((key for key,n in pkg.nodes.items() if not simple_slot(n[1])),None)
    if compound:
        bad=deepcopy(plan);bad['slots'][0]['target_id']=compound
        bad['slots'][0]['expected_text']=''.join(_text(t) for t in leaf_texts(pkg.nodes[compound][1],HP))
        call(case,'compound_slot_probe',lambda:fill_template(source,template,bad,dry_run=True))
    # Cross-run replacements require explicit segmentation; measure rejection too.
    mixed=next((k for k,n in pkg.nodes.items() if simple_slot(n[1]) and len(leaf_texts(n[1],HP))>1),None)
    if mixed:
        rich=deepcopy(plan);rich['slots'][0]['target_id']=mixed
        rich['slots'][0]['expected_text']=''.join(_text(t) for t in leaf_texts(pkg.nodes[mixed][1],HP));rich['slots'][0].pop('run_texts',None)
        call(case,'mixed_style_without_mapping',lambda:fill_template(source,template,rich,dry_run=True))
    if case['id'] in ('06-government-plan','07-grant-form'):
        directory=ROOT/('examples/government_form' if case['id']=='06-government-plan' else 'examples/grant_application')
        full_source=directory/('application_source.docx' if case['id']=='06-government-plan' else 'source.docx')
        full_plan=json.loads((directory/('application_plan.json' if case['id']=='06-government-plan' else 'black_plan.json')).read_text(encoding='utf-8'))
        full=call(case,'multi_field_pipeline',lambda:run_pipeline(full_source,full_plan,folder/'multi-field',template,'hancom',60))
        if full['status']=='completed':
            result=folder/'multi-field/result.hwpx'
            changed=Package(result)
            before_target=Package(template)
            modified=[n for n in changed.data if changed.data[n]!=before_target.data.get(n)]
            case['multi_field_changed_parts']=modified
            call(case,'filled_to_hwp',lambda:convert_document(result,folder/'filled.hwp',60,verification_output=folder/'filled-reopened.hwpx'))
            call(case,'filled_to_docx',lambda:convert_document(result,folder/'filled.docx',60,diagnostics_dir=folder/'filled-conversion-diagnostics'))
    # Long input in the actual same field: tests capacity, not a promise to fit.
    long_value=('가상 검수용 장문 제목으로 예산 승인 시에만 실시하는 교육 운영 계획 및 참여기관별 역할을 확인함. '*6).strip()
    long_source=folder/'long-source.docx';source_doc(long_source,[long_value])
    long_plan=plan_for(long_source,template,target,long_value)
    long=call(case,'long_slot_pipeline',lambda:run_pipeline(long_source,long_plan,folder/'long-slot',template,'hancom',60))
    for name in ('baseline','single-slot/preview','long-slot/preview','multi-field/preview'):
        pdf=folder/name/'document.pdf'
        if pdf.exists():case.setdefault('pdf_metrics',{})[name]=pdf_metrics(pdf)
    case['source_hash_preserved']=sha(src)==before


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--case');args=parser.parse_args();out=args.output
    out.mkdir(parents=True,exist_ok=False)
    cases=json.loads(COLLECTION.read_text(encoding='utf-8'));results=[]
    for item in cases:
        if args.case and args.case!=item['id']:continue
        case={**item,'stages':{}};folder=out/item['id'];folder.mkdir()
        src=ROOT/item['source_file']
        call(case,'direct_package_inspection',lambda:Package(src).inspect())
        if item['id'] not in NATIVE:
            # Exercise the actual edit boundary, not only a filename classifier.
            source=folder/'source.docx';source_doc(source,['가상 검수용 입력'])
            dummy={'schema_version':'1','source_sha256':sha(source),'template_sha256':sha(src),'slots':[]}
            call(case,'direct_pdf_template_fill',lambda:fill_template(source,src,dummy,dry_run=True))
            with pymupdf.open(src) as pdf:
                page=pdf[item['source_page']-1]
                case['selected_pdf_page']={'document_pages':len(pdf),'text_characters':len(page.get_text()),
                    'embedded_images':len(page.get_images()),'vector_drawings':len(page.get_drawings()),
                    'fonts':[x[3] for x in page.get_fonts()]}
            case['finding']='PDF source cannot currently be used as an editable template; no source-faithful generation claimed.'
        else:
            try:audit_native(case,folder)
            except Exception as exc:case['audit_error']={'type':type(exc).__name__,'message':str(exc)}
        save(folder/'audit.json',case);results.append(case);save(out/'summary.json',results)
    print('Audit records saved to',out/'summary.json',flush=True)


if __name__=='__main__':main()
