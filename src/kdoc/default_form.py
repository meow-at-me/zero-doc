"""Built-in original A4 report form."""
import zipfile
from lxml import etree as E

def create_default_form(path, has_body=True):
    from .webapp import typed_source
    typed_source(path, '{{title}}\n{{body}}' if has_body else '{{title}}')
    with zipfile.ZipFile(path) as z:
        parts = {name:z.read(name) for name in z.namelist()}
    ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    q=lambda name:'{'+ns+'}'+name
    root=E.fromstring(parts['word/document.xml']); body=root.find(q('body'))
    for index,p in enumerate(body):
        props=E.Element(q('pPr')); p.insert(0,props)
        spacing=E.SubElement(props,q('spacing'))
        spacing.set(q('after'),'280' if index==0 else '160'); spacing.set(q('line'),'360')
        if index==0: E.SubElement(props,q('keepNext'))
        run=p.find(q('r')); rp=E.Element(q('rPr')); run.insert(0,rp)
        fonts=E.SubElement(rp,q('rFonts'))
        for key in ('ascii','hAnsi','eastAsia'): fonts.set(q(key),'Malgun Gothic')
        E.SubElement(rp,q('sz')).set(q('val'),'36' if index==0 else '22')
        if index==0: E.SubElement(rp,q('b'))
    section=E.SubElement(body,q('sectPr')); size=E.SubElement(section,q('pgSz'))
    size.set(q('w'),'11906'); size.set(q('h'),'16838')
    margins=E.SubElement(section,q('pgMar'))
    for key in ('top','bottom','left','right'): margins.set(q(key),'1417')
    parts['word/document.xml']=E.tostring(root,encoding='UTF-8',xml_declaration=True)
    with zipfile.ZipFile(path,'w') as z:
        for name,value in parts.items(): z.writestr(name,value)
