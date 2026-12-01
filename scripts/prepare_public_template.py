"""Prepare the bundled internal-report form from the retained Hancom DOCX export.

Run only when deliberately updating the downloaded legal form; normal users do not
need Hancom to use the bundled DOCX. See docs/qa/public-form-artifact.md.
"""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import zipfile
from lxml import etree as E

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
def q(name):return f'{{{W}}}{name}'


def paragraph(text, style):
    p=E.Element(q('p'));props=E.SubElement(p,q('pPr'))
    E.SubElement(props,q('pStyle')).set(q('val'),style)
    run=E.SubElement(p,q('r'));E.SubElement(run,q('t')).text=text
    return p


def prepare(reference, output):
    with zipfile.ZipFile(reference) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['word/document.xml']);body=root.find(q('body'))
    table=deepcopy(body.find(q('tbl')));rows=table.findall(q('tr'))
    # Keep the original registration/approval geometry, including vertical merges.
    for index,row in enumerate(rows):
        if index not in range(2,7):table.remove(row)
    for row in table.findall(q('tr')):
        trpr=row.find(q('trPr'))
        # Preserve the native HWP row dimensions; DOCX's at-least default expands
        # empty merged signing cells because of inherited paragraph metrics.
        for height in trpr.findall(q('trHeight')):height.set(q('hRule'),'exact')
        for old in trpr.findall(q('tblHeader')):trpr.remove(old)
        E.SubElement(trpr,q('cantSplit'))
        for p in row.iter(q('p')):
            pp=p.find(q('pPr'))
            if pp is None:pp=E.SubElement(p,q('pPr'))
            spacing=pp.find(q('spacing'))
            if spacing is None:spacing=E.SubElement(pp,q('spacing'))
            for key,value in [('before','0'),('after','0'),('line','240'),('lineRule','auto')]:spacing.set(q(key),value)
            for rp in p.iter(q('rPr')):
                fonts=rp.find(q('rFonts'))
                if fonts is None:fonts=E.SubElement(rp,q('rFonts'))
                for key in ('ascii','hAnsi','eastAsia'):fonts.set(q(key),'Malgun Gothic')
    first=table.findall(q('tr'))[0].findall(q('tc'))
    for cell,label in zip(first[3:],['기안','검토','검토','결재']):
        p=cell.find(q('p'));p.append(paragraph(label,'ZeroDocMetadata').find(q('r')))
    section=deepcopy(body.find(q('sectPr')))
    for e in list(body):body.remove(e)
    body.append(table)
    body.append(paragraph('{{title}}','ZeroDocTitle'))
    body.append(paragraph('{{body}}','ZeroDocBody'))
    body.append(section)
    styles=E.fromstring(parts['word/styles.xml'])
    for ident,size,bold in [('ZeroDocTitle','32',True),('ZeroDocHeading','26',True),
                             ('ZeroDocBody','23',False),('ZeroDocMetadata','19',False)]:
        s=E.SubElement(styles,q('style'),{q('type'):'paragraph',q('styleId'):ident})
        E.SubElement(s,q('name')).set(q('val'),'Title' if ident=='ZeroDocTitle' else ident)
        pp=E.SubElement(s,q('pPr'))
        E.SubElement(pp,q('widowControl'))
        spacing=E.SubElement(pp,q('spacing'),{q('line'):'320',q('lineRule'):'auto',q('after'):'100'})
        if bold:
            E.SubElement(pp,q('keepNext'));E.SubElement(pp,q('keepLines'))
            spacing.set(q('before'),'260' if ident=='ZeroDocTitle' else '160')
        if ident=='ZeroDocTitle':
            E.SubElement(pp,q('jc')).set(q('val'),'center');spacing.set(q('after'),'240')
        rp=E.SubElement(s,q('rPr'))
        E.SubElement(rp,q('rFonts'),{q('ascii'):'Malgun Gothic',q('hAnsi'):'Malgun Gothic',q('eastAsia'):'Malgun Gothic'})
        E.SubElement(rp,q('color')).set(q('val'),'000000')
        E.SubElement(rp,q('sz')).set(q('val'),size)
        if bold:E.SubElement(rp,q('b'))
    numbering=E.fromstring(parts['word/numbering.xml'])
    abstract=E.SubElement(numbering,q('abstractNum'),{q('abstractNumId'):'9001'})
    level=E.SubElement(abstract,q('lvl'),{q('ilvl'):'0'})
    for name,value in [('start','1'),('numFmt','bullet'),('lvlText','○'),('lvlJc','left')]:
        E.SubElement(level,q(name)).set(q('val'),value)
    pp=E.SubElement(level,q('pPr'))
    E.SubElement(pp,q('tabs'));E.SubElement(pp.find(q('tabs')),q('tab'),{q('val'):'num',q('pos'):'340'})
    E.SubElement(pp,q('ind'),{q('left'):'340',q('hanging'):'300'})
    num=E.SubElement(numbering,q('num'),{q('numId'):'9001'})
    E.SubElement(num,q('abstractNumId')).set(q('val'),'9001')
    for name,tree in [('word/document.xml',root),('word/styles.xml',styles),('word/numbering.xml',numbering)]:
        parts[name]=E.tostring(tree,encoding='UTF-8',xml_declaration=True)
    # Remove the original export's personal metadata from the reusable derivative.
    parts['docProps/core.xml']=b'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"/>'
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
    manifest=Path(output).parent/'public_form_source.json'
    if manifest.exists():
        data=json.loads(manifest.read_text(encoding='utf-8'))
        data['derived_template_sha256']=hashlib.sha256(Path(output).read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    assets=Path(__file__).resolve().parents[1]/'src/zero_doc/assets'
    prepare(assets/'simple_draft_reference.docx',assets/'simple_draft.docx')
