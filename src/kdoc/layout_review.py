"""Page-flow regression checks shared by template types and document profiles."""
from collections import Counter
from collections import defaultdict
from bisect import bisect_right
from difflib import SequenceMatcher
import unicodedata


def compact(text):
    return ''.join(unicodedata.normalize('NFC',text).split())


def missing_content(doc,expected):
    pages=[page.get_text().splitlines() for page in doc]
    text=compact(''.join(line for page in pages for line in page))
    # A repeated table header or running footer may intervene at a page
    # boundary. Remove only repeated edge lines in the fallback comparison.
    counts=Counter(s for page in pages for s in {compact(v) for v in page[:5]+page[-3:]})
    flowing=''.join(compact(line) for page in pages for i,line in enumerate(page)
                    if not ((i<5 or i>=len(page)-3) and counts[compact(line)]>=2))
    missing=[]
    for value in expected:
        target=compact(value)
        if target in text or target in flowing:continue
        # A multiline cell can continue under a repeated heading. All its
        # supplied lines must still occur in order, including duplicate lines.
        lines=[compact(s) for s in value.splitlines() if compact(s)]
        at=0
        for line in lines:
            pos=text.find(line,at)
            if pos<0:break
            at=pos+len(line)
        else:
            continue
        missing.append(value)
    return missing


def _lines(doc):
    lines = []
    for page in doc:
        # Omit repeated running folios. Preserve reading order within tables.
        for block in page.get_text('dict',flags=0)['blocks']:
            for line in block.get('lines',[]):
                text=''.join(span['text'] for span in line['spans']).strip()
                if len(compact(text))>=3:
                    lines.append((compact(text),page.number+1))
    return lines


def compare_layout(template_pdf,result_pdf,expected=()):
    import pymupdf
    with pymupdf.open(template_pdf) as original,pymupdf.open(result_pdf) as result:
        before,after=_lines(original),_lines(result)
        missing=missing_content(result,expected)
        a,b=[s for s,_ in before],[s for s,_ in after]
        counts=Counter(a)
        matches=SequenceMatcher(None,a,b,autojunk=True).get_matching_blocks()
        matched={}
        for block in matches:
            for offset in range(block.size):
                if block.size>=3 or counts[a[block.a+offset]]==1:
                    matched[block.b+offset]=block.a+offset
        findings=[]
        pairs=sorted(matched)
        for l,r in zip(pairs,pairs[1:]):
            i,j=matched[l],matched[r]
            if after[l][1]==after[r][1] or before[i][1]!=before[j][1] or j-i>5:
                continue
            findings.append({'kind':'new_page_break_between_template_lines','original_page':before[i][1],
                             'result_pages':[after[l][1],after[r][1]],'before':a[i], 'after':a[j]})
        return {'status':'failed' if missing else 'warning' if findings else 'needs_review',
                'original_pages':len(original),'result_pages':len(result),'matched_lines':len(matched),
                'missing_mapped_text':missing,'new_breaks':findings,
                'scope':'Matched template text and mapped content. New breaks require visual review.'}


def page_geometry(page):
    """Text traces include glyphs outside the crop that ordinary extraction can omit."""
    import pymupdf
    frame=page.rect * page.derotation_matrix
    frame=frame + pymupdf.Rect(-1,-1,1,1)
    outside=[]
    for span in page.get_texttrace():
        if span.get('type')==3 or not span.get('opacity',1):
            continue
        box=pymupdf.Rect(span['bbox'])
        if frame.contains(box):
            continue
        for code,_,_,bounds in span['chars']:
            if chr(code).strip() and not frame.contains(pymupdf.Rect(bounds)):
                outside.append({'text':chr(code),'bbox':[round(v,1) for v in bounds]})
                if len(outside)>=16:
                    return outside
    return outside


def table_rules(page):
    """Axis-aligned rules, including thin filled rectangles emitted by Word."""
    horizontal,vertical=set(),set()
    def edge(x,y,u,v):
        if abs(y-v)<.4 and abs(x-u)>8:horizontal.add((round(y),round(min(x,u)),round(max(x,u))))
        if abs(x-u)<.4 and abs(y-v)>8:vertical.add((round(x),round(min(y,v)),round(max(y,v))))
    for path in page.get_drawings():
        for item in path['items']:
            if 's' in path['type'] and item[0]=='l':
                a,b=item[1:3];edge(a.x,a.y,b.x,b.y)
            elif item[0]=='re':
                r=item[1]
                if 's' in path['type']:
                    edge(r.x0,r.y0,r.x1,r.y0);edge(r.x0,r.y1,r.x1,r.y1)
                    edge(r.x0,r.y0,r.x0,r.y1);edge(r.x1,r.y0,r.x1,r.y1)
                elif 0<r.width<=1.5:
                    x=(r.x0+r.x1)/2
                    edge(x,r.y0,x,r.y1)
                elif 0<r.height<=1.5:
                    y=(r.y0+r.y1)/2
                    edge(r.x0,y,r.x1,y)
    return horizontal,vertical


def table_border_crossings(page):
    """Find visible glyph interiors crossing a ruled table edge (review signal)."""
    horizontal,vertical=table_rules(page)
    if not horizontal or not vertical:return []
    def grid_lines(lines,orthogonal):
        cross=defaultdict(list)
        for pos,low,high in orthogonal:cross[pos].append((low,high))
        grid=defaultdict(list)
        for pos,left,right in lines:
            if all(any(a-1<=pos<=b+1 for key in (end-1,end,end+1) for a,b in cross.get(key,()))
                   for end in (left,right)):
                grid[pos].append((left,right))
        return grid
    rows,cols=grid_lines(horizontal,vertical),grid_lines(vertical,horizontal)
    row_positions,col_positions=sorted(rows),sorted(cols)
    found=[]
    for span in page.get_texttrace():
        if span.get('type')==3 or not span.get('opacity',1):continue
        for code,_,_,(x,y,u,v) in span['chars']:
            if not chr(code).strip():continue
            for start,end,mid,grid,positions,axis in ((y,v,(x+u)/2,rows,row_positions,'horizontal'),
                                                      (x,u,(y+v)/2,cols,col_positions,'vertical')):
                inset=(end-start)*.25
                # Only test the central half of the glyph, away from font ascenders/descenders.
                for pos in positions[bisect_right(positions,start+inset):bisect_right(positions,end-inset)]:
                    if any(a+1<mid<b-1 for a,b in grid.get(pos,())):
                        found.append({'axis':axis,'position':pos,'text':chr(code),'bbox':[round(n,1) for n in (x,y,u,v)]})
                        break
            if len(found)>=16:return found
    return found
