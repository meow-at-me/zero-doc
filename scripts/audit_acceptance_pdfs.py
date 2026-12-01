"""Measure final sample PDF text coverage and page bounds, alongside visual review."""
import json
from pathlib import Path
import sys
import unicodedata
import pymupdf
from zero_doc.package import sha

def normalized(text):return ''.join(unicodedata.normalize('NFC',text).split())

root=Path(sys.argv[1]);reports=[]
for name in ('short_report','parent_notice','grant_proposal','official_letter'):
    directory=root/name
    if not directory.is_dir():continue
    draft=json.loads((directory/'draft.json').read_text(encoding='utf-8'))
    expected=[draft['title']]+[b['text'] for b in draft['blocks']]
    for block in draft['blocks']:
        if block.get('table'):
            expected.extend(block['table']['headers'])
            expected.extend(cell for row in block['table']['rows'] for cell in row['cells'])
    for backend,folder in [('hancom','preview'),('word','word-preview')]:
        path=directory/folder/'document.pdf'
        with pymupdf.open(path) as pdf:
            text=normalized(''.join(page.get_text() for page in pdf))
            missing=[block for block in expected if normalized(block) not in text]
            outside=[];fonts=set();replacements=[];pages=[]
            for number,page in enumerate(pdf,1):
                spans=[span for block in page.get_text('dict')['blocks'] if 'lines' in block for line in block['lines'] for span in line['spans']]
                for span in spans:
                    fonts.add(span['font']);box=pymupdf.Rect(span['bbox'])
                    if not (page.rect+pymupdf.Rect(-1,-1,1,1)).contains(box):outside.append({'page':number,'bbox':list(box),'text':span['text']})
                    if '\ufffd' in span['text']:replacements.append({'page':number,'text':span['text']})
                pages.append({'page':number,'width_pt':page.rect.width,'height_pt':page.rect.height,
                              'text_chars':len(page.get_text()),'bottommost_text_pt':round(max((s['bbox'][3] for s in spans),default=0),2)})
        row={'case':name,'backend':backend,'pdf_sha256':sha(path),'pages':pages,
             'draft_blocks':len(expected),'missing_draft_blocks':missing,'out_of_page_spans':outside,
             'replacement_glyphs':replacements,'pdf_fonts':sorted(fonts)}
        reports.append(row)
(root/'pdf-audit.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(reports,ensure_ascii=False,indent=2))
if any(row['missing_draft_blocks'] or row['out_of_page_spans'] or row['replacement_glyphs'] for row in reports):raise SystemExit(1)
