"""Native table-based school newsletter layout based on the user's reference.

No image, school seal, issue number or publication date is fabricated. The
reference's header/title/body framing is reproduced with editable Word tables.
"""
from copy import deepcopy
import re
import zipfile
from lxml import etree as E
from .draft_tables import set_text_lines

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
    set_text_lines(E.SubElement(r,q('t')), text)
    return p


def _school_hosts_event(tail):
    action = re.fullmatch(r'(?:에서(?:는)?|은|는|이|가)\s+(.+?)\s+(엽니다|(?:개최|주최|운영|실시|안내)합니다)', tail)
    if not action:
        return False
    event, verb = action.groups()
    # "학교에서 도서관이 낭독회를 엽니다" names the venue and a separate host.
    if re.search(r'(?:^|\s)\S+(?:이|가|은|는|께서|에서(?:는)?)\s|(?:주최|주관)', event):
        return False
    if verb == '엽니다':
        # Opening a gate or a building does not identify an issuing school.
        return bool(re.search(r'(?:회|수업|행사|강좌|교실|축제|캠프|공연|프로그램|연수|세미나)[을를]$', event))
    return True


def school_issuer(source):
    """Return (explicit source label or None, issuing school name or '')."""
    named = []
    organizers = set()
    for line in source.splitlines():
        label = re.fullmatch(r'\s*(발신\s*학교(?:명)?|발행\s*학교|학교명|발신\s*기관|발신)\s*[:：]\s*(.*?)\s*', line)
        if label:
            named.append((label[1].strip(), label[2]))
        organizer = re.fullmatch(r'\s*(?:행사\s*)?(?:주최|주관)(?:\s*기관)?\s*[:：]\s*(.+?)\s*', line)
        if organizer:
            organizers.add(organizer[1])
    if named:
        names = {name for _, name in named}
        if len(names) == 1 and re.fullmatch(r'[\w·(). -]+(?:학교|유치원)', named[0][1]):
            return named[0]
        return None, ''

    name_pattern = r'([가-힣A-Za-z0-9·-]+(?:초등학교|중학교|고등학교))'
    candidates = set()
    for sentence in re.split(r'[.!?\n]', source):
        opening = re.sub(r'^\s*(?:학부모님[ ,]*|안녕하세요[ ,]*|안녕하십니까[ ,]*)*', '', sentence)
        match = re.match(name_pattern, opening)
        if not match:
            continue
        tail = opening[match.end():].strip()
        # A self-introduction, a school byline, or a school taking the issuing
        # action is evidence of authorship. A venue or an addressed school is not.
        if (tail in ('입니다', '안내', '가정통신문')
                or (re.match(r'\d+학년\s', tail) and '대상' not in tail and tail.endswith('안내'))
                or ((not organizers or organizers == {match[1]}) and _school_hosts_event(tail))):
            candidates.add(match[1])
    return (None, candidates.pop()) if len(candidates) == 1 else (None, '')


def requests_paper_reply(text):
    """Recognize an affirmative instruction to return a physical reply sheet.

    A reviewed draft table handles specific questions and choices. This fallback
    only supplies writing space for a plain-text instruction.
    """
    sheet = r'(?:동의서|회신서)'
    physical_sheet = (rf'(?:종이|서면)\s*(?:(?:참가|참여)\s*)?{sheet}(?:를|는)?'
                      rf'|{sheet}(?:를|는)?\s*(?:종이로|서면으로)')
    # Only an instruction governing this sheet can trigger a reply area. Do
    # not connect separate sentences, a different object, or a quoted past form.
    deadline = r'(?:\d[\d\s./:()년월일시분화수목금토-]*|[월화수목금토일]요일|오늘|내일)까지'
    delivery = rf'(?:작성(?:하여|해|한\s*(?:후|뒤)|\s*후)|[가-힣]+(?:에게|께|으로|에)|직접|{deadline})'
    request = (rf'(?:{physical_sheet})\s*(?:{delivery}\s*)*'
               r'(?:제출|회신)(?:해\s*(?:주세요|주십시오|주시기\s*바랍니다)'
               r'|하여\s*주시기\s*바랍니다|하시기\s*바랍니다|해야\s*합니다|\s*바랍니다)\s*$')
    return any(re.search(request, clause) for clause in re.split(r'[.!?](?=\s|$)|[\r\n]+', text))


def frame_school_notice(path, source, draft):
    """Transform the notice compiler's paragraphs, preserving their actual list definitions."""
    with zipfile.ZipFile(path) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['word/document.xml']);body=root.find(q('body'))
    old=body.findall(q('p'));section=deepcopy(body.find(q('sectPr')))
    for item in list(body):body.remove(item)
    _, school_name = school_issuer(source)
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
    has_reply_table = any(block.table and block.text.rstrip().endswith(('회신서', '동의서', '회신란'))
                          for block in draft.blocks)
    if (not has_reply_table and requests_paper_reply(source)
            and any(requests_paper_reply(block.text) for block in draft.blocks)):
        fields=E.SubElement(table,q('tr'))
        rp=E.SubElement(fields,q('trPr'))
        E.SubElement(rp,q('cantSplit'))
        E.SubElement(rp,q('trHeight'),{q('val'):'800',q('hRule'):'atLeast'})
        fields.append(cell(width,[text_paragraph('회 신 란',22,True,'center'),
                                  text_paragraph('')],span=3,vertical='top'))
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
