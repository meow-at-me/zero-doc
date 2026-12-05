"""Compile a reviewed authoring draft into an original DOCX notice form."""
import zipfile
from lxml import etree as E
from .drafting import check_draft

def write_draft(source, raw_draft, path, form='auto'):
    from .webapp import check_source_text, write_source_paragraphs
    draft = check_draft(raw_draft, source)
    from .public_form import select_form, fill_public_form
    if select_form(draft,form)=='public_report':
        fill_public_form(draft,path)
        return draft
    selected=select_form(draft,form)
    if selected=='official_letter':
        from .official_letter import write_official_letter
        return write_official_letter(source,draft,path)
    paragraphs = [draft.title, *(block.text for block in draft.blocks)]
    check_source_text('\n'.join(paragraphs))
    write_source_paragraphs(path, paragraphs)
    ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    q=lambda name:'{'+ns+'}'+name
    with zipfile.ZipFile(path) as z:
        parts={name:z.read(name) for name in z.namelist()}
    root=E.fromstring(parts['word/document.xml']); body=root.find(q('body'))
    for index,p in enumerate(body):
        kind='title' if index==0 else draft.blocks[index-1].kind
        pp=E.Element(q('pPr'));p.insert(0,pp)
        spacing=E.SubElement(pp,q('spacing'))
        spacing.set(q('line'),'360');spacing.set(q('after'),'180')
        if kind=='title':
            E.SubElement(pp,q('jc')).set(q('val'),'center')
            spacing.set(q('after'),'600');spacing.set(q('before'),'160')
        if kind in ('title','heading'):
            E.SubElement(pp,q('keepNext'))
        if kind=='heading':
            E.SubElement(pp,q('outlineLvl')).set(q('val'),'0')
            spacing.set(q('before'),'280')
        if kind=='bullet':
            num=E.SubElement(pp,q('numPr'))
            E.SubElement(num,q('ilvl')).set(q('val'),'0')
            E.SubElement(num,q('numId')).set(q('val'),'1')
        E.SubElement(pp,q('widowControl'))
        rp=E.Element(q('rPr'));p.find(q('r')).insert(0,rp)
        fonts=E.SubElement(rp,q('rFonts'))
        for key in ('ascii','hAnsi','eastAsia'):fonts.set(q(key),'Malgun Gothic')
        E.SubElement(rp,q('sz')).set(q('val'),'38' if kind=='title' else '23')
        if kind in ('title','heading'):E.SubElement(rp,q('b'))
    section=E.SubElement(body,q('sectPr'));size=E.SubElement(section,q('pgSz'))
    size.set(q('w'),'11906');size.set(q('h'),'16838')
    margins=E.SubElement(section,q('pgMar'))
    for key in ('top','bottom','left','right'):margins.set(q(key),'1417')
    if selected!='school_notice' and any(b.table for b in draft.blocks):
        from .draft_tables import replace_table_blocks
        replace_table_blocks(root,draft,9000)
    parts['word/document.xml']=E.tostring(root,encoding='UTF-8',xml_declaration=True)
    parts['word/numbering.xml']=f'''<w:numbering xmlns:w="{ns}"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:pPr><w:tabs><w:tab w:val="num" w:pos="360"/></w:tabs><w:ind w:left="360" w:hanging="240"/></w:pPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>'''.encode()
    parts['word/_rels/document.xml.rels']=b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rIdNumbering" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/></Relationships>'
    ct=E.fromstring(parts['[Content_Types].xml'])
    entry=E.SubElement(ct,'{http://schemas.openxmlformats.org/package/2006/content-types}Override')
    entry.set('PartName','/word/numbering.xml');entry.set('ContentType','application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml')
    parts['[Content_Types].xml']=E.tostring(ct,encoding='UTF-8',xml_declaration=True)
    if selected!='school_notice' and any(b.table for b in draft.blocks):
        from .draft_tables import ensure_styles
        ensure_styles(parts)
    with zipfile.ZipFile(path,'w') as z:
        for name,data in parts.items():z.writestr(name,data)
    if selected=='school_notice':
        from .school_notice import frame_school_notice
        frame_school_notice(path,source,draft)
    return draft
