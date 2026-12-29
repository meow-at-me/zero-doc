"""Embed a user-supplied PNG/JPEG as a bounded inline document figure."""
import zipfile
from lxml import etree as E
from .package import ZeroDocError

def validate_image(data):
    if not isinstance(data,bytes) or len(data)>5*1024*1024:
        raise ZeroDocError('invalid_image','이미지는 5MB 이하 PNG/JPEG를 사용하세요.',2)
    if data.startswith(b'\x89PNG\r\n\x1a\n'):ext='png'
    elif data.startswith(b'\xff\xd8\xff'):ext='jpeg'
    else:raise ZeroDocError('invalid_image','PNG/JPEG 이미지를 선택하세요.',2)
    try:
        from io import BytesIO
        from PIL import Image
    except ImportError as exc:
        raise ZeroDocError('image_dependency_missing', '이미지 첨부에 필요한 Pillow가 없습니다. 설치 상태를 확인하세요.', 3) from exc
    try:
        with Image.open(BytesIO(data),formats=[ext.upper()]) as image:
            width,height=image.size
            if width<=0 or height<=0 or width*height>40000000:raise ValueError()
            image.verify()
    except Exception as exc:raise ZeroDocError('invalid_image','이미지를 읽을 수 없습니다.',2) from exc
    return ext,width,height

def embed_image(path,data):
    ext,width,height=validate_image(data)
    with zipfile.ZipFile(path) as z:parts={n:z.read(n) for n in z.namelist()}
    w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    rel='http://schemas.openxmlformats.org/package/2006/relationships'
    root=E.fromstring(parts['word/document.xml']);body=root.find('{'+w+'}body')
    from .draft_tables import section_box
    available,body_height=section_box(body.find('{'+w+'}sectPr'))
    scale=min(min(5400000,available*635)/width,min(3300000,body_height*635*.90)/height)
    cx=int(width*scale);cy=int(height*scale)
    relationships=E.fromstring(parts['word/_rels/document.xml.rels'])
    rid='rIdUserFigure'
    E.SubElement(relationships,'{'+rel+'}Relationship',Id=rid,Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/image',Target='media/user-figure.'+ext)
    p=E.fromstring(f'''<w:p xmlns:w="{w}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="9001" name="User supplied figure"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="9001" name="User supplied figure"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>''')
    section=body.find('{'+w+'}sectPr');body.insert(body.index(section) if section is not None else len(body),p)
    ct=E.fromstring(parts['[Content_Types].xml']);ns='http://schemas.openxmlformats.org/package/2006/content-types'
    if not any(n.get('Extension')==ext for n in ct):E.SubElement(ct,'{'+ns+'}Default',Extension=ext,ContentType='image/'+ext)
    parts['word/media/user-figure.'+ext]=data
    for name,node in [('word/document.xml',root),('word/_rels/document.xml.rels',relationships),('[Content_Types].xml',ct)]:parts[name]=E.tostring(node,encoding='UTF-8',xml_declaration=True)
    with zipfile.ZipFile(path,'w') as z:
        for name,value in parts.items():z.writestr(name,value)
