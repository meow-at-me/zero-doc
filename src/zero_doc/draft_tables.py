"""Editable, bounded native Word tables shared by authored document layouts."""
from copy import deepcopy
from lxml import etree as E
import math
import unicodedata
from itertools import zip_longest

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
def q(n):return f'{{{W}}}{n}'


def set_text_lines(node, value):
    """Keep a logical paragraph in one run, using Word line breaks for newlines."""
    lines = value.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    space = '{http://www.w3.org/XML/1998/namespace}space'
    node.set(space, 'preserve')
    node.text = lines[0]
    for line in lines[1:]:
        br = E.Element(q('br'))
        node.addnext(br)
        node = E.Element(q('t'), {space: 'preserve'})
        br.addnext(node)
        node.text = line


def paragraph(text,size=21,bold=False,keep_next=False,keep_lines=True):
    p=E.Element(q('p'));pp=E.SubElement(p,q('pPr'))
    if keep_next:E.SubElement(pp,q('keepNext'))
    if keep_lines:E.SubElement(pp,q('keepLines'))
    E.SubElement(pp,q('widowControl'))
    E.SubElement(pp,q('spacing'),{q('before'):'0',q('after'):'35',q('line'):'280',q('lineRule'):'auto'})
    r=E.SubElement(p,q('r'));rp=E.SubElement(r,q('rPr'))
    E.SubElement(rp,q('rFonts'),{q('ascii'):'Malgun Gothic',q('hAnsi'):'Malgun Gothic',q('eastAsia'):'Malgun Gothic'})
    if bold:E.SubElement(rp,q('b'))
    E.SubElement(rp,q('color')).set(q('val'),'000000');E.SubElement(rp,q('sz')).set(q('val'),str(size))
    set_text_lines(E.SubElement(r,q('t')), text)
    return p


def section_box(section):
    """Available column width and body height in Word twips."""
    page=section.find(q('pgSz')) if section is not None else None
    margins=section.find(q('pgMar')) if section is not None else None
    def dimension(node,name,default):
        return int(node.get(q(name),default)) if node is not None else default
    width=dimension(page,'w',12240)-sum(dimension(margins,n,1440) for n in ('left','right'))-dimension(margins,'gutter',0)
    height=dimension(page,'h',15840)-sum(dimension(margins,n,1440) for n in ('top','bottom'))
    cols=section.find(q('cols')) if section is not None else None
    if cols is not None:
        explicit=[dimension(col,'w',width) for col in cols.findall(q('col'))]
        count=max(1,dimension(cols,'num',1))
        width=min(explicit) if explicit else (width-(count-1)*dimension(cols,'space',720))//count
    if min(width,height)<=0:
        from .package import ZeroDocError
        raise ZeroDocError('invalid_page_geometry','페이지 여백과 단 너비를 확인하세요.',2)
    return width,height


def make_table(block,width=9000,size=21,body_height=12960):
    data=block.table
    table=E.Element(q('tbl'));pr=E.SubElement(table,q('tblPr'))
    E.SubElement(pr,q('tblW'),{q('w'):str(width),q('type'):'dxa'})
    borders=E.SubElement(pr,q('tblBorders'))
    for side in ('top','left','bottom','right','insideH','insideV'):
        E.SubElement(borders,q(side),{q('val'):'single',q('sz'):'4',q('color'):'888888'})
    E.SubElement(pr,q('tblLayout')).set(q('type'),'fixed')
    margins=E.SubElement(pr,q('tblCellMar'))
    for side,value in [('top','70'),('left','130'),('bottom','70'),('right','130')]:
        E.SubElement(margins,q(side),{q('w'):value,q('type'):'dxa'})
    cols=len(data.headers)
    widths=[int(width*.2),width-int(width*.2)] if cols==2 else [width//cols]*cols
    widths[-1]+=width-sum(widths)
    grid=E.SubElement(table,q('tblGrid'))
    for value in widths:E.SubElement(grid,q('gridCol')).set(q('w'),str(value))
    # Use physical cell width and explicit line breaks. A short string with
    # many newlines can take more space than a long string in a wide column.
    def cell_lines(value,cell_width):
        available=max(1,cell_width-260)
        lines=0
        for line in value.split('\n'):
            units=sum(2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in line)
            lines+=max(1,math.ceil(units*size*5/available))
        return lines
    # Hancom import can clip a single cell taller than the page even when
    # Word permits row splitting. Emit bounded continuation rows in authored
    # tables. Only the supplied characters are carried into the new cells.
    def chunks(value,cell_width):
        max_lines=max(2,int(body_height*.26/(size*14)))
        if cell_lines(value,cell_width)<=max_lines:
            return [value]
        cap=max(1,(cell_width-260)//(size*5))
        parts=[]
        start=0
        while start<len(value):
            occupied=0
            line=1
            boundary=start
            for i in range(start,len(value)):
                char=value[i]
                units=2 if unicodedata.east_asian_width(char) in ('W','F') else 1
                if char=='\n':
                    line+=1
                    occupied=0
                else:
                    if occupied and occupied+units>cap:
                        line+=1
                        occupied=0
                    occupied+=units
                if line>max_lines:
                    cut=i+1 if char=='\n' else boundary if boundary>start else i
                    break
                if char.isspace():boundary=i+1
            else:
                cut=len(value)
            parts.append(value[start:cut])
            start=cut
        return parts

    def continuation_rows(values):
        return zip_longest(*(chunks(v,w) for v,w in zip(values,widths)),fillvalue='')

    # A repeated row must fit alongside data on *every* page. Retain short
    # complete labels verbatim. Never repeat a truncated fragment of a label.
    headers=data.headers
    split_header=any(len(chunks(v,w))>1 for v,w in zip(headers,widths))
    repeat=True
    header_rows=[headers]
    if split_header:
        labels=[v.partition('\n')[0] for v in headers]
        repeat=all(v.strip() and cell_lines(v,w)<=2 for v,w in zip(labels,widths))
        if repeat:
            header_rows=[labels,*continuation_rows([v.partition('\n')[2] for v in headers])]
        else:
            header_rows=list(continuation_rows(headers))
    physical_rows=list(header_rows)
    for row in data.rows:
        physical_rows.extend(continuation_rows(row.cells))
    for index,values in enumerate(physical_rows):
        is_header=index<len(header_rows)
        repeating=repeat and index==0
        tr=E.SubElement(table,q('tr'));trpr=E.SubElement(tr,q('trPr'))
        estimate=max(cell_lines(v,w) for v,w in zip(values,widths))*size*14+175
        # Large rows must be able to flow onto the next page. Compact rows can
        # move intact. Do not chain independent data rows into one large block.
        keep=estimate<=body_height//3
        if keep:E.SubElement(trpr,q('cantSplit'))
        if repeating:E.SubElement(trpr,q('tblHeader'))
        for column,(value,width_) in enumerate(zip(values,widths)):
            tc=E.SubElement(tr,q('tc'));tcpr=E.SubElement(tc,q('tcPr'))
            E.SubElement(tcpr,q('tcW'),{q('w'):str(width_),q('type'):'dxa'})
            if is_header or column==0:
                E.SubElement(tcpr,q('shd'),{q('val'):'clear',q('color'):'auto',q('fill'):'E8E8E8' if is_header else 'F4F4F4'})
            E.SubElement(tcpr,q('vAlign')).set(q('val'),'center')
            tc.append(paragraph(value,size,is_header or column==0,
                                keep_next=repeating and keep,keep_lines=keep))
    return table


def replace_table_blocks(root,draft,width=9000):
    """Replace only the compiler-created caption paragraphs with caption+table."""
    body=root.find(q('body'))
    paragraphs=body.findall(q('p'))
    # The ordinary notice writer creates title plus one paragraph per block.
    for block,p in zip(draft.blocks,paragraphs[1:]):
        if not block.table:continue
        pp=p.find(q('pPr'))
        if pp is not None:E.SubElement(pp,q('keepNext'))
        available,height=section_box(body.find(q('sectPr')))
        body.insert(body.index(p)+1,make_table(block,min(width,available),body_height=height))


def ensure_styles(parts):
    if 'word/styles.xml' in parts:return
    import zipfile
    from .public_form import FORM_PATH
    with zipfile.ZipFile(FORM_PATH) as z:parts['word/styles.xml']=z.read('word/styles.xml')
    relns='http://schemas.openxmlformats.org/package/2006/relationships'
    relations=E.fromstring(parts['word/_rels/document.xml.rels'])
    E.SubElement(relations,'{'+relns+'}Relationship',Id='rIdStyles',
                 Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles',Target='styles.xml')
    parts['word/_rels/document.xml.rels']=E.tostring(relations,encoding='UTF-8',xml_declaration=True)
    types=E.fromstring(parts['[Content_Types].xml'])
    E.SubElement(types,'{http://schemas.openxmlformats.org/package/2006/content-types}Override',
                 PartName='/word/styles.xml',ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml')
    parts['[Content_Types].xml']=E.tostring(types,encoding='UTF-8',xml_declaration=True)
