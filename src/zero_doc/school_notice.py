"""Native table-based school newsletter layout based on the user's reference.

No image, school seal, issue number or publication date is fabricated. The
reference's header/title/body framing is reproduced with editable Word tables.
"""
from copy import deepcopy
import re
import zipfile
from lxml import etree as E

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
def q(n):return f'{{{W}}}{n}'


def cell(width, paragraphs, *, span=None, vertical='center'):
    tc=E.Element(q('tc'));pr=E.SubElement(tc,q('tcPr'))
    E.SubElement(pr,q('tcW'),{q('w'):str(width),q('type'):'dxa'})
    if span:E.SubElement(pr,q('gridSpan')).set(q('val'),str(span))
    E.SubElement(pr,q('vAlign')).set(q('val'),vertical)
    for p in paragraphs:tc.append(p)
    return tc


def text_paragraph(text, size=21, bold=False, align=None, after=80):
    p=E.Element(q('p'));pp=E.SubElement(p,q('pPr'))
    E.SubElement(pp,q('spacing'),{q('line'):'300',q('lineRule'):'auto',q('after'):str(after)})
    E.SubElement(pp,q('widowControl'))
    if align:E.SubElement(pp,q('jc')).set(q('val'),align)
    r=E.SubElement(p,q('r'));rp=E.SubElement(r,q('rPr'))
    E.SubElement(rp,q('rFonts'),{q('ascii'):'Malgun Gothic',q('hAnsi'):'Malgun Gothic',q('eastAsia'):'Malgun Gothic'})
    E.SubElement(rp,q('sz')).set(q('val'),str(size));E.SubElement(rp,q('color')).set(q('val'),'000000')
    if bold:E.SubElement(rp,q('b'))
    E.SubElement(r,q('t')).text=text
    return p


def frame_school_notice(path, source, draft):
    """Transform the notice compiler's paragraphs, preserving their actual list definitions."""
    with zipfile.ZipFile(path) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['word/document.xml']);body=root.find(q('body'))
    old=body.findall(q('p'));section=deepcopy(body.find(q('sectPr')))
    for item in list(body):body.remove(item)
    school=re.search(r'[가-힣A-Za-z0-9·]+(?:초등학교|중학교|고등학교)',source)
    school_name=school.group() if school else ''
    from .draft_tables import section_box
    margins=section.find(q('pgMar'))
    for edge in ('top','bottom','left','right'):margins.set(q(edge),'1134')
    width,body_height=section_box(section)
    columns=[round(width*2268/9638),round(width*4536/9638)]
    columns.append(width-sum(columns))
    table=E.SubElement(body,q('tbl'));pr=E.SubElement(table,q('tblPr'))
    E.SubElement(pr,q('tblW'),{q('w'):str(width),q('type'):'dxa'})
    E.SubElement(pr,q('tblLayout')).set(q('type'),'fixed')
    borders=E.SubElement(pr,q('tblBorders'))
    for edge in ('top','left','bottom','right','insideH','insideV'):
        E.SubElement(borders,q(edge),{q('val'):'single',q('sz'):'6',q('color'):'555555'})
    margins=E.SubElement(pr,q('tblCellMar'))
    for edge,value in [('top','60'),('bottom','60'),('left','180'),('right','180')]:
        E.SubElement(margins,q(edge),{q('w'):value,q('type'):'dxa'})
    grid=E.SubElement(table,q('tblGrid'))
    for col in columns:E.SubElement(grid,q('gridCol')).set(q('w'),str(col))
    header=E.SubElement(table,q('tr'));trpr=E.SubElement(header,q('trPr'));E.SubElement(trpr,q('cantSplit'))
    header.append(cell(columns[0],[text_paragraph(school_name,21,True,'center')]))
    header.append(cell(columns[1],[text_paragraph('가 정 통 신 문',36,True,'center')]))
    header.append(cell(columns[2],[text_paragraph('문서번호:',18),text_paragraph('발행일:',18)]))
    title=E.SubElement(table,q('tr'));tp=text_paragraph(draft.title,25,True,'center',60)
    tp.find(q('pPr')).insert(0,E.Element(q('pStyle'),{q('val'):'Title'}))
    E.SubElement(tp.find(q('pPr')),q('keepNext'))
    title.append(cell(width,[tp],span=3))
    # Each paragraph is a separate borderless internal row. This permits long
    # letters to paginate without trapping the whole body in one unsplittable cell.
    for index,(block,p) in enumerate(zip(draft.blocks,old[1:])):
        row=E.SubElement(table,q('tr'));p=deepcopy(p);pp=p.find(q('pPr'))
        spacing=pp.find(q('spacing'))
        for key,val in [('before','100' if block.kind in ('heading','table') else '0'),('after','75'),('line','300')]:spacing.set(q(key),val)
        for size in p.iter(q('sz')):size.set(q('val'),'22' if block.kind in ('heading','table') else '21')
        if block.table:
            E.SubElement(pp,q('keepNext'))
            run=p.find(q('r'));E.SubElement(run.find(q('rPr')),q('b'))
        tc=cell(width,[p],span=3,vertical='top')
        if block.table:
            from .draft_tables import make_table
            tc.append(make_table(block,width-360,21,body_height=body_height))
            tc.append(text_paragraph('',2,after=0))
        borders=E.Element(q('tcBorders'));tc.find(q('tcPr')).insert(2,borders)
        # Keep continuous outer rules without horizontal lines between paragraphs.
        for edge in ('top','bottom'):
            if edge=='bottom' and index==len(draft.blocks)-1:continue
            E.SubElement(borders,q(edge)).set(q('val'),'nil')
        row.append(tc)
    has_reply_table = any(block.table and block.text.rstrip().endswith(('회신서', '동의서'))
                          for block in draft.blocks)
    if '동의서' in source and '제출' in source and not has_reply_table:
        # Blank, editable response fields only; never preselect a decision.
        fields=E.SubElement(table,q('tr'));rp=E.SubElement(fields,q('trPr'));E.SubElement(rp,q('cantSplit'))
        reply=[text_paragraph('회 신 란',22,True,'center'),
               text_paragraph('학년:          반:          번호:          학생 성명:',20),
                                  text_paragraph('참가 여부:  □ 동의     □ 미동의',20),
                                  text_paragraph('보호자 성명:                         서명:',20)]
        for p in reply[:-1]:E.SubElement(p.find(q('pPr')),q('keepNext'))
        fields.append(cell(width,reply,span=3))
    # An issued signature is intentionally absent; the source provides no school
    # principal's name, publication date or seal. Contact/consent details remain in
    # the authored body and needs_input rather than guessed form fields.
    tail=E.SubElement(body,q('p'));pp=E.SubElement(tail,q('pPr'))
    E.SubElement(pp,q('spacing'),{q('line'):'20',q('lineRule'):'exact',q('after'):'0'})
    body.append(section)
    orders={
        'tblPr':['tblStyle','tblpPr','tblOverlap','bidiVisual','tblStyleRowBandSize','tblStyleColBandSize','tblW','jc','tblCellSpacing','tblInd','tblBorders','shd','tblLayout','tblCellMar','tblLook'],
        'tblCellMar':['top','left','bottom','right'],
        'pPr':['pStyle','keepNext','keepLines','pageBreakBefore','framePr','widowControl','numPr','pBdr','tabs','spacing','ind','contextualSpacing','jc','outlineLvl','rPr'],
        'rPr':['rStyle','rFonts','b','bCs','i','iCs','caps','smallCaps','strike','dstrike','color','spacing','w','kern','position','sz','szCs','highlight','u','vertAlign','lang'],
        'tcPr':['cnfStyle','tcW','gridSpan','hMerge','vMerge','tcBorders','shd','noWrap','tcMar','textDirection','tcFitText','vAlign'],
    }
    for element in root.iter():
        names=orders.get(E.QName(element).localname)
        if names:
            children=sorted(list(element),key=lambda c:names.index(E.QName(c).localname) if E.QName(c).localname in names else len(names))
            element[:]=children
    parts['word/document.xml']=E.tostring(root,encoding='UTF-8',xml_declaration=True)
    # Word tolerates an absent styles part; Hancom's table importer requires a
    # real style table, including the title style referenced by the title row.
    from .public_form import FORM_PATH
    with zipfile.ZipFile(FORM_PATH) as z:styles=E.fromstring(z.read('word/styles.xml'))
    title_style=E.SubElement(styles,q('style'),{q('type'):'paragraph',q('styleId'):'Title'})
    E.SubElement(title_style,q('name')).set(q('val'),'Title')
    E.SubElement(title_style,q('basedOn')).set(q('val'),'0')
    parts['word/styles.xml']=E.tostring(styles,encoding='UTF-8',xml_declaration=True)
    relationship_ns='http://schemas.openxmlformats.org/package/2006/relationships'
    relations=E.fromstring(parts['word/_rels/document.xml.rels'])
    E.SubElement(relations,'{'+relationship_ns+'}Relationship',
        Id='rIdStyles',Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles',Target='styles.xml')
    parts['word/_rels/document.xml.rels']=E.tostring(relations,encoding='UTF-8',xml_declaration=True)
    types=E.fromstring(parts['[Content_Types].xml'])
    E.SubElement(types,'{http://schemas.openxmlformats.org/package/2006/content-types}Override',
                 PartName='/word/styles.xml',ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml')
    parts['[Content_Types].xml']=E.tostring(types,encoding='UTF-8',xml_declaration=True)
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
