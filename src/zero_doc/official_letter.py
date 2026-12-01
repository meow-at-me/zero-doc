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


def labeled(source,label):
    match=re.search(r'^'+re.escape(label)+r'\s*[:：]\s*(.+?)\s*$',source,re.M)
    return match.group(1) if match else ''


def write_official_letter(source,draft,path):
    with zipfile.ZipFile(REFERENCE) as z:parts={n:z.read(n) for n in z.namelist()}
    with zipfile.ZipFile(FORM_PATH) as z:
        parts['word/styles.xml']=z.read('word/styles.xml')
        parts['word/numbering.xml']=z.read('word/numbering.xml')
    root=E.fromstring(parts['word/document.xml']);body=root.find(q('body'))
    original=body.find(q('tbl'));rows=original.findall(q('tr'))
    footer=deepcopy(original)
    for index,row in enumerate(footer.findall(q('tr'))):
        if index not in range(4,9):footer.remove(row)
    # Original blank signature/registration/contact fields remain editable cells;
    # instructions and placeholder values are removed, rather than issued as facts.
    for p in footer.iter(q('p')):
        text=''.join(p.itertext())
        keep=text.strip() in ('협조자','시행','접수','우','전화번호(   )','팩스번호(   )','/')
        for item in list(p):
            if item.tag!=q('pPr'):p.remove(item)
        if keep:
            r=deepcopy(text_paragraph(text.strip(),18).find(q('r')));p.append(r)
    # Restore concise role headers in the actual original signature row cells.
    for tc,label in zip(footer.findall(q('tr'))[0].findall(q('tc')),['기안','검토','결재']):
        tc.find(q('p')).append(text_paragraph(label,18).find(q('r')))
    for row in footer.findall(q('tr')):
        pr=row.find(q('trPr'))
        if pr is not None:
            for height in pr.findall(q('trHeight')):height.set(q('hRule'),'atLeast')
    section=deepcopy(body.find(q('sectPr')))
    for item in list(body):body.remove(item)
    institution=labeled(source,'발신기관')
    heading=text_paragraph(institution,36,True,'center',240)
    body.append(heading)
    body.append(text_paragraph('수신  '+labeled(source,'수신'),23,after=40))
    body.append(text_paragraph('(경유)  '+labeled(source,'경유'),23,after=40))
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
    sender=text_paragraph(labeled(source,'발신 명의'),32,True,'center',240)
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
