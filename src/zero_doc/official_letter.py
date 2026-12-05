"""Editable outgoing-letter form based on the retained statutory form 1 export."""
from copy import deepcopy
from pathlib import Path
import re
import zipfile
from lxml import etree as E
from .public_form import FORM_PATH
from .school_notice import text_paragraph,q
from .atomic_io import publish_file

REFERENCE=Path(__file__).parent/'assets/official_letter_reference.docx'

# Only line-leading metadata labels may populate the sender's template.
# A recipient's deadline, an address in the body, or a reference number is
# not an issue date, sender address, or outgoing registration number.
FIELD_NAMES = {
    '발신기관', '수신', '경유', '발신명의', '시행번호', '시행일', '접수번호', '접수일',
    '우편번호', '주소', '홈페이지', '전화번호', '팩스번호', '전자우편', '공개구분',
}
FIELD_ALIASES = {
    '문서번호':'시행번호', '시행':'시행번호', '시행일자':'시행일', '접수일자':'접수일',
    '도로명주소':'주소', '홈페이지주소':'홈페이지', '전화':'전화번호', '대표전화':'전화번호',
    '팩스':'팩스번호', '이메일':'전자우편', '전자우편주소':'전자우편',
}


def _labeled_lines(source):
    for line in source.splitlines():
        parts = re.split('[:：]', line, maxsplit=1)
        if len(parts) == 2:
            yield parts[0].strip(), parts[1].strip()


def labeled(source,label):
    key = ''.join(label.split())
    for name, value in _labeled_lines(source):
        if ''.join(name.split()) == key:
            return value
    return ''


def _letter_fields(source):
    fields = {}
    for label, value in _labeled_lines(source):
        key = ''.join(label.split())
        if key == '연락처' and re.fullmatch(r'(?=.*\d)[+\d\s().-]+', value):
            key = '전화번호'
        field = FIELD_ALIASES.get(key, key)
        if field in FIELD_NAMES and field not in fields and value not in ('', '미정', '미확정'):
            fields[field] = (label, value)
    return fields


def rendered_letter_fields(source):
    """Exactly the original labels and values used in the printed header/footer."""
    return dict(_letter_fields(source).values())


def _registration(number, date):
    if number and date:
        return f'{number} ({date})'
    return number or date


def write_official_letter(source,draft,path):
    with zipfile.ZipFile(REFERENCE) as z:parts={n:z.read(n) for n in z.namelist()}
    with zipfile.ZipFile(FORM_PATH) as z:
        parts['word/styles.xml']=z.read('word/styles.xml')
        parts['word/numbering.xml']=z.read('word/numbering.xml')
    root=E.fromstring(parts['word/document.xml']);body=root.find(q('body'))
    original=body.find(q('tbl'))
    footer=deepcopy(original)
    for index,row in enumerate(footer.findall(q('tr'))):
        if index not in range(4,9):footer.remove(row)
    fields = {key:value for key, (_,value) in _letter_fields(source).items()}
    def value(key):
        return fields.get(key, '')
    def caption(label, key):
        return f'{label} {fields[key]}' if key in fields else ''
    footer_content = [
        ['기안', '검토', '결재'],
        ['협조자'],
        ['시행', _registration(value('시행번호'), value('시행일')),
         '접수', _registration(value('접수번호'), value('접수일'))],
        [caption('우', '우편번호'), value('주소'), '', value('홈페이지')],
        [caption('전화', '전화번호'), caption('팩스', '팩스번호'), '', value('전자우편'), '', value('공개구분')],
    ]
    for row, values in zip(footer.findall(q('tr')), footer_content):
        for i, tc in enumerate(row.findall(q('tc'))):
            for p in tc.findall(q('p')):
                for child in list(p):
                    if child.tag != q('pPr'):
                        p.remove(child)
            if i < len(values) and values[i]:
                tc.find(q('p')).append(text_paragraph(values[i],18).find(q('r')))
        pr=row.find(q('trPr'))
        if pr is not None:
            for height in pr.findall(q('trHeight')):height.set(q('hRule'),'atLeast')
    section=deepcopy(body.find(q('sectPr')))
    for item in list(body):body.remove(item)
    institution=value('발신기관')
    heading=text_paragraph(institution,36,True,'center',240)
    body.append(heading)
    body.append(text_paragraph('수신  '+value('수신'),23,after=40))
    body.append(text_paragraph('(경유)  '+value('경유'),23,after=40))
    title=text_paragraph('제목  '+draft.title,25,True,after=180)
    titlepr=title.find(q('pPr'));E.SubElement(titlepr,q('keepNext'))
    borders=E.SubElement(titlepr,q('pBdr'))
    E.SubElement(borders,q('bottom'),{q('val'):'single',q('sz'):'8',q('color'):'000000',q('space'):'6'})
    body.append(title)
    for block in draft.blocks:
        p=text_paragraph(block.text,23,block.kind=='heading',after=120)
        if block.kind=='heading':E.SubElement(p.find(q('pPr')),q('keepNext'))
        if block.kind=='bullet':
            num=E.SubElement(p.find(q('pPr')),q('numPr'))
            E.SubElement(num,q('ilvl')).set(q('val'),'0');E.SubElement(num,q('numId')).set(q('val'),'9001')
        body.append(p)
        if block.table:
            from .draft_tables import make_table,section_box
            E.SubElement(p.find(q('pPr')),q('keepNext'))
            width,height=section_box(section)
            body.append(make_table(block,min(9000,width),body_height=height))
    sender=text_paragraph(value('발신명의'),32,True,'center',240)
    sender.find(q('pPr')).find(q('spacing')).set(q('before'),'240');body.append(sender)
    body.append(footer)
    body.append(text_paragraph('',2,after=0));body.append(section)
    parts['word/document.xml']=E.tostring(root,encoding='UTF-8',xml_declaration=True)
    parts['docProps/core.xml']=b'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"/>'
    def write(target):
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in parts.items():z.writestr(name,data)
    publish_file(Path(path),write)
    return draft
