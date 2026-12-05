"""Opt-in live review memo -> Codex -> DOCX/HWP -> native PDFs acceptance.

Live mode makes one real model call per case. Reflow mode uses a prior live
draft. Both open the actual files in Word and Hancom.
Run with PYTHONPATH=src; use a new --output directory for each review iteration.
"""
import argparse
import json
from pathlib import Path
import re
from time import perf_counter
from zero_doc.authoring_pipeline import run_authoring_pipeline
from zero_doc.renderers.service import render_document
from zero_doc.hwp_bridge import _texts,_canonical
from zero_doc.drafting import DocumentDraft
from zero_doc.output_checks import check_pdf
from zero_doc.package import sha

ROOT=Path(__file__).resolve().parents[1]
CASES={'short_report':('official','public_report'),
       'parent_notice':('parent_notice','school_notice'),
       'grant_proposal':('grant_proposal','public_report'),
       'official_letter':('official','official_letter'),
       'school_library':('parent_notice','school_notice'),
       'library_letter':('official','official_letter'),
       'budget_review':('official','public_report'),
       'archive_notice':('auto','notice'),
       'reading_first':('parent_notice','school_notice'),
       'financial_settlement':('parent_notice','school_notice'),
       'spring_field_trip':('auto','auto'),
       'urgent_venue_change':('auto','auto')}


def reflow(source, prior, output, form, profile):
    """Reflow an already generated and source-hash-verified live model draft."""
    prior_report=json.loads((prior/'report.json').read_text(encoding='utf-8'))
    if sha(prior/'source.txt')!=prior_report['source_sha256']:
        raise ValueError('Cached source does not match its authoring report')
    if (prior/'source.txt').read_text(encoding='utf-8')!=source:
        raise ValueError('Cached source differs from the committed case')
    draft=json.loads((prior/'draft.json').read_text(encoding='utf-8'))
    if draft!=prior_report['draft']:
        raise ValueError('Cached draft differs from the prior report')
    report=run_authoring_pipeline(source,output,profile=profile,output_format='hwp',form=form,edited_draft=draft)
    report['reflow']={'prior_report':str(prior/'report.json'),'new_model_calls':0,
                      'prior_authoring':prior_report['authoring'],
                      'prior_docx_sha256':sha(prior/'result.docx')}
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report


def check_reading_notice(name, draft):
    """Editorial acceptance for the two supplied reading events only."""
    if name not in ('school_library', 'reading_first'):
        return {}
    prose = ' '.join(block.text for block in draft.blocks if block.kind == 'paragraph')
    rows = [' '.join(row.cells) for block in draft.blocks if block.table for row in block.table.rows]
    selection = ('추첨',) if name == 'school_library' else ('선착순', '접수순', '신청 순서', '접수 순서')
    opposite = ('선착순', '접수순') if name == 'school_library' else ('추첨',)
    return {
        'event_announced': '개최' in prose,
        'no_redundant_participation_sentence': not re.search(r'희망하는 학생이 참가(?:하고|합니다)|참가는 희망자만', prose),
        'capacity_in_table': any(re.search(r'(?<!\d)24\s*명', row) and any(key in row for key in ('정원', '인원', '규모')) for row in rows),
        'selection_in_table': any(term in row for term in selection for row in rows),
        'distinct_selection_methods': not any(term in ' '.join([prose, *rows]) for term in opposite),
        'fee_in_table': any(re.search(r'참가비|참여비|비용', row) and re.search(r'무료|없|면제|(?<![\d,])0\s*원', row) for row in rows),
    }


def check_notice_sections(name, draft):
    """Editorial expectations for these two memos, including the order of the copy."""
    if name not in ('spring_field_trip', 'urgent_venue_change'):
        return {}
    first = draft.blocks[0]
    if name == 'urgent_venue_change':
        first_sentence = re.split(r'[.!?]', first.text, maxsplit=1)[0]
        return {
            'changed_venue_leads': first.kind == 'paragraph' and '강당' in first_sentence and '배드민턴' in first_sentence,
            'no_greeting_before_urgent_change': not re.search(r'안녕|봄|여름|가을|겨울', first_sentence),
            'change_day_not_repeated': first_sentence.count('오늘') <= 1,
        }
    table_indices = [i for i, block in enumerate(draft.blocks) if block.table]
    if not table_indices:
        return {'event_details_table': False}
    intro = ' '.join(b.text for b in draft.blocks[:table_indices[0]] if b.kind == 'paragraph')
    closing = ' '.join(b.text for b in draft.blocks[table_indices[-1]+1:] if b.kind == 'paragraph')
    cells = [cell for i in table_indices for row in draft.blocks[i].table.rows for cell in row.cells]
    details = ' '.join(cells)
    polite = r'(?:니다|세요|시오)[.!?]?(?:\s|$)'
    return {
        'spring_and_activity_in_intro': '봄' in intro and '관찰' in intro and bool(re.search(polite, intro)),
        'event_details_in_table': all(term in details for term in ('올림픽공원', '도시락', '필기도구')),
        'compact_lookup_cells': not any(re.search(polite, cell) for cell in cells),
        'guardian_request_after_table': bool(re.search(r'참[가여석]\s*여부', closing) and re.search(polite, closing)),
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--case',nargs='+',choices=list(CASES)+['all'],default=['all'])
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--live-model',action='store_true',
                        help='Send the selected example memos to the logged-in Codex model.')
    mode.add_argument('--reuse-drafts',type=Path,help='Reflow drafts previously generated by this live acceptance script; no model call.')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    summary=[]
    for name,(profile,form) in CASES.items():
        if 'all' not in args.case and name not in args.case:continue
        start=perf_counter();source=(ROOT/f'examples/public_form/{name}.txt').read_text(encoding='utf-8')
        print(name,'starting',flush=True)
        def progress(stages):
            last=stages[-1];print(name,last['name'],last['status'],flush=True)
        try:
            output=args.output/name
            if args.reuse_drafts:
                report=reflow(source,args.reuse_drafts/name,output,form,profile)
            else:report=run_authoring_pipeline(source,output,profile=profile,form=form,
                                          output_format='hwp',render=True,progress=progress,
                                          diagnostics_dir=args.output/(name+'-diagnostics'))
            word=render_document(output/'result.docx',output/'word-preview','word',60)
            (output/'word-render.json').write_text(json.dumps(word,ensure_ascii=False,indent=2),encoding='utf-8')
            draft=DocumentDraft.model_validate(report['draft'])
            word_review=check_pdf(output/'word-preview/document.pdf',draft)
            hancom_review=report['output_review']
            exact=_canonical(_texts(output/'result.docx'))==_canonical(_texts(output/'result.hwpx'))
            row={'case':name,'status':'needs_review','form':report['form'],
                 'native_hwp_pages':report['rendering'].get('pages'),
                 'native_docx_pages':word['pages'],'docx_to_reopened_hwp_text_equal':exact,
                 'hancom_output':hancom_review,'word_output':word_review,
                 'content_risks':report['content_review'],'reading_notice_checks':check_reading_notice(name,draft),
                 'notice_section_checks':check_notice_sections(name,draft),
                 'seconds':round(perf_counter()-start,3)}
            if not exact:raise AssertionError('DOCX and reopened HWP text differ')
            if (any(review['status']!='pass' for review in (word_review,hancom_review))
                    or word['checks']['page_geometry']=='warning'):
                row['status']='output_review_required'
            if not all(row['reading_notice_checks'].values()) or not all(row['notice_section_checks'].values()):
                row['status']='editorial_review_required'
        except Exception as exc:
            row={'case':name,'status':'failed','error_type':type(exc).__name__,'error':str(exc)}
        summary.append(row)
        (args.output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(row,ensure_ascii=False),flush=True)
    if any(row['status'] in ('failed','output_review_required','editorial_review_required') for row in summary):
        raise SystemExit(1)


if __name__=='__main__':main()
