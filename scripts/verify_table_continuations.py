"""Render a long, multi-column inspection register and audit its independent IDs."""
import argparse
import json
from pathlib import Path
import pymupdf
from zero_doc.authoring_pipeline import run_authoring_pipeline


def verify(out, fmt, header_lines,header_style='lines'):
    def entries(prefix, count):
        return [f'{prefix}{index:03d}' for index in range(1,count+1)]
    headings = [entries(prefix,header_lines) for prefix in ('서식','구역','방법')]
    columns = [entries(prefix,125) for prefix in ('문서','위치','조치')]
    values = [' / '.join(column) for column in columns]
    draft = {'document_type':'점검표','title':'시설 점검대장','blocks':[
        {'kind':'table','text':'시설별 점검 결과','source_lines':[1],
         'table':{'headers':[('\n' if header_style=='lines' else ' / ').join(h) for h in headings],
                  'rows':[{'cells':values,'source_lines':[1]}]}}]}
    report = run_authoring_pipeline(' '.join(values),out,output_format=fmt,
                                    form='notice' if fmt=='docx' else 'public_report',edited_draft=draft)
    with pymupdf.open(out/'preview/document.pdf') as pdf:
        printed=''.join(''.join(page.get_text().split()) for page in pdf)
        # A row boundary may split a word. Column-wise extraction independently
        # checks which words survive and which column they appear in.
        actual=['' for _ in columns]
        starts=None
        for page in pdf:
            # The fixture labels each left-aligned column with a distinct ID.
            # Use their text positions as an oracle independent of the product's
            # border-based grid reader (also handles Word's filled-rect borders).
            words=page.get_text('words')
            first=[next((w[0] for w in words if w[4]==h[0]),None) for h in headings]
            if all(x is not None for x in first):starts=first
            if starts:
                for i,x in enumerate(starts):
                    right=starts[i+1]-2 if i+1<len(starts) else page.rect.width
                    area=pymupdf.Rect(x-2,0,right,page.rect.height)
                    actual[i]+=''.join(page.get_text(clip=area).split())
        missing=[[word for word in h+c if word not in actual[i]]
                 for i,(h,c) in enumerate(zip(headings,columns))]
        result={'format':fmt,'pages':len(pdf),'status':report['status'],
                'review':report['output_review']['status'],'missing_in_column':missing,
                'body_ids':sum(map(len,columns)),'header_ids':sum(map(len,headings)),
                'title_in_pdf':draft['title'].replace(' ','') in printed}
    (out/'acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print({**result,'missing_in_column':[len(x) for x in missing]},flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('format',choices=['docx','hwp'])
    parser.add_argument('--header-lines',type=int,default=48)
    parser.add_argument('--header-style',choices=['lines','paragraph'],default='lines')
    args=parser.parse_args()
    outcome=verify(args.out,args.format,args.header_lines,args.header_style)
    if any(outcome['missing_in_column']) or outcome['review']!='pass' or outcome['status']=='failed':
        raise SystemExit(1)
