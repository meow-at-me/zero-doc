import hashlib
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import zipfile
from lxml import etree as E

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HS = "http://www.hancom.co.kr/hwpml/2011/section"
OPF = "http://www.idpf.org/2007/opf/"

def simple_docx_paragraph(p):
    """Preserve rich properties, but reject hyperlinks, fields, objects and controls."""
    for child in p:
        if child.tag == f'{{{W}}}pPr':
            continue
        if child.tag != f'{{{W}}}r':
            return False
        if any(c.tag not in (f'{{{W}}}rPr', f'{{{W}}}t') or
               (c.tag == f'{{{W}}}t' and len(c)) for c in child):
            return False
    return True

def inspected_text(t):
    """Include inline HWPX whitespace and tails without descending into other paragraphs."""
    result = t.text or ''
    for child in t:
        name = E.QName(child).localname
        result += {'fwSpace': '\u3000', 'nbSpace': '\u00a0', 'tab': '\t', 'lineBreak': '\n'}.get(name, ''.join(child.itertext()))
        result += child.tail or ''
    return result

class ZeroDocError(Exception):
    def __init__(self, code, message, exit_code=4):
        self.code, self.message, self.exit_code = code, message, exit_code
        super().__init__(message)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class Package:
    def __init__(self, path):
        self.path = Path(path)
        self.kind = self.path.suffix.lower()[1:]
        if self.kind not in ("docx", "hwpx"):
            raise ZeroDocError("unsupported_format", "DOCX/HWPX만 지원합니다. HWP backend는 미구현입니다.", 3)
        if self.path.stat().st_size > 64*1024*1024:
            raise ZeroDocError("package_limit", "압축 파일 크기 제한 초과")
        with self.path.open('rb') as stream:
            snapshot = stream.read(64*1024*1024 + 1)
        if len(snapshot) > 64*1024*1024:
            raise ZeroDocError('package_limit', 'Compressed package exceeds size limit.', 2)
        self.source_sha256 = hashlib.sha256(snapshot).hexdigest()
        self.data, self.roots, self.infos = {}, {}, []
        self.reader_warnings = []
        try:
            self._read_archive(snapshot)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
            raise ZeroDocError('invalid_package', 'Invalid or unsupported ZIP package.', 2) from exc
        self.blocked = any('signature' in n.lower() or '_xmlsignatures' in n.lower() for n in self.data)
        for root in self.roots.values():
            self.blocked |= any(E.QName(e).localname in ('documentProtection', 'encryption-data', 'encryption') for e in root.iter() if isinstance(e.tag, str))
        self.ns = W if self.kind == 'docx' else HP
        parts = ['word/document.xml'] if self.kind == 'docx' else self._section_order()
        if not parts or any(n not in self.roots for n in parts):
            raise ZeroDocError('invalid_package', 'Main document part is missing.', 2)
        if self.kind == 'docx':
            main = self.roots['word/document.xml']
            if main.tag != f'{{{W}}}document' or main.find(f'{{{W}}}body') is None:
                raise ZeroDocError('invalid_package', 'Expected a WordprocessingML document/body.', 2)
        elif any(self.roots[n].tag != f'{{{HS}}}sec' for n in parts):
            raise ZeroDocError('invalid_package', 'Expected HWPX section roots.', 2)
        self.nodes = {}
        for part in parts:
            for p in self.roots[part].iter('{'+self.ns+'}p'):
                ident = f'p-{len(self.nodes)+1:04d}'
                ts = [t for t in p.iter('{'+self.ns+'}t')
                      if next(t.iterancestors('{'+self.ns+'}p'), None) is p]
                allowed = {'p','r','t','pPr','rPr'} if self.kind == 'docx' else {'p','run','t'}
                simple = len(ts) == 1 and not len(ts[0]) and all(isinstance(e.tag,str) and E.QName(e).namespace == self.ns and E.QName(e).localname in allowed for e in p.iter())
                if self.kind == 'docx':
                    simple = len(ts) == 1 and not len(ts[0]) and simple_docx_paragraph(p)
                parent_tag = f'{{{W}}}body' if self.kind == 'docx' else f'{{{HS}}}sec'
                simple &= p.getparent() is not None and p.getparent().tag == parent_tag
                self.nodes[ident] = (part,p,ts,simple)

    def _read_archive(self, snapshot):
        with zipfile.ZipFile(BytesIO(snapshot)) as z:
            self.zip_comment = z.comment
            infos = z.infolist()
            if len(infos) > 4096 or sum(i.file_size for i in infos) > 128*1024*1024:
                raise ZeroDocError("package_limit", "패키지 크기 제한 초과")
            for i in infos:
                n = i.filename
                if n in self.data or '\\' in n or ':' in n or PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or i.flag_bits & 1:
                    raise ZeroDocError("unsafe_package", "위험하거나 중복된 ZIP 항목")
                b = z.read(i)
                self.data[n] = b
                self.infos.append(i)
                if n.endswith(('.xml', '.rels', '.hpf')):
                    try:
                        root = E.fromstring(b, E.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
                    except E.XMLSyntaxError as exc:
                        raise ZeroDocError('invalid_xml', 'A package XML part is malformed.', 2) from exc
                    if root.getroottree().docinfo.doctype:
                        raise ZeroDocError("unsafe_xml", "DOCTYPE은 허용하지 않습니다.")
                    self.roots[n] = root

    def _section_order(self):
        sections = {n for n in self.roots if re.fullmatch(r'Contents/section\d+\.xml', n)}
        content = self.roots.get('Contents/content.hpf')
        if content is None:
            self.reader_warnings.append('HWPX manifest missing; numeric section order used, spine integrity not checked.')
            return sorted(sections, key=lambda n: int(re.search(r'(\d+)\.xml$', n).group(1)))
        items = {}
        for item in content.findall(f'{{{OPF}}}manifest/{{{OPF}}}item'):
            ident, href = item.get('id'), item.get('href', '')
            if not ident or ident in items or '\\' in href or ':' in href or '..' in PurePosixPath(href).parts or PurePosixPath(href).is_absolute():
                raise ZeroDocError('invalid_spine', 'Invalid HWPX manifest item.', 2)
            items[ident] = href if href in self.data else str(PurePosixPath('Contents') / href)
        ordered = []
        for ref in content.findall(f'{{{OPF}}}spine/{{{OPF}}}itemref'):
            ident = ref.get('idref')
            if ident not in items:
                raise ZeroDocError('invalid_spine', 'Dangling HWPX spine reference.', 2)
            part = items[ident]
            if re.fullmatch(r'Contents/section\d+\.xml', part):
                if part not in sections or part in ordered:
                    raise ZeroDocError('invalid_spine', 'Missing or duplicate HWPX section.', 2)
                ordered.append(part)
        if set(ordered) != sections or not ordered:
            raise ZeroDocError('invalid_spine', 'HWPX spine does not cover every section.', 2)
        return ordered

    def inspect(self):
        return {'source_sha256': self.source_sha256, 'format': self.kind, 'edit_blocked': self.blocked,
                'warnings': ['의미·페이지·실제 프로그램 재열기·전체 참조 무결성 미검사'] + self.reader_warnings + (['HWPX 편집 후 Preview 캐시는 갱신되지 않습니다.'] if self.kind == 'hwpx' else []),
                'nodes': [{'id': k, 'locator': part+':'+p.getroottree().getpath(p), 'text': ''.join(inspected_text(t) for t in ts), 'editable': bool(simple and not self.blocked)} for k,(part,p,ts,simple) in self.nodes.items()]}

