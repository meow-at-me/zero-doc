import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
import zipfile
from lxml import etree as E
from .models import Plan

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"

def inspected_text(t):
    """Include inline HWPX whitespace and tails without descending into other paragraphs."""
    result = t.text or ''
    for child in t:
        name = E.QName(child).localname
        result += {'fwSpace': '\u3000', 'nbSpace': '\u00a0', 'tab': '\t', 'lineBreak': '\n'}.get(name, ''.join(child.itertext()))
        result += child.tail or ''
    return result

class KdocError(Exception):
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
            raise KdocError("unsupported_format", "DOCX/HWPX만 지원합니다. HWP backend는 미구현입니다.", 3)
        if self.path.stat().st_size > 64*1024*1024:
            raise KdocError("package_limit", "압축 파일 크기 제한 초과")
        self.data, self.roots, self.infos = {}, {}, []
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            if len(infos) > 4096 or sum(i.file_size for i in infos) > 128*1024*1024:
                raise KdocError("package_limit", "패키지 크기 제한 초과")
            for i in infos:
                n = i.filename
                if n in self.data or '\\' in n or ':' in n or PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or i.flag_bits & 1:
                    raise KdocError("unsafe_package", "위험하거나 중복된 ZIP 항목")
                b = z.read(i)
                self.data[n] = b
                self.infos.append(i)
                if n.endswith(('.xml', '.rels', '.hpf')):
                    root = E.fromstring(b, E.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
                    if root.getroottree().docinfo.doctype:
                        raise KdocError("unsafe_xml", "DOCTYPE은 허용하지 않습니다.")
                    self.roots[n] = root
        self.blocked = any('signature' in n.lower() or '_xmlsignatures' in n.lower() for n in self.data)
        for root in self.roots.values():
            self.blocked |= any(E.QName(e).localname in ('documentProtection', 'encryption-data', 'encryption') for e in root.iter() if isinstance(e.tag, str))
        self.ns = W if self.kind == 'docx' else HP
        parts = ['word/document.xml'] if self.kind == 'docx' else sorted(n for n in self.roots if re.fullmatch(r'Contents/section\d+\.xml', n))
        if not parts or any(n not in self.roots for n in parts):
            raise KdocError("invalid_package", "본문 part가 없습니다.")
        self.nodes = {}
        for part in parts:
            for p in self.roots[part].iter('{'+self.ns+'}p'):
                ident = f'p-{len(self.nodes)+1:04d}'
                # A table-containing paragraph must not repeat all cell text.
                ts = [t for t in p.iter('{'+self.ns+'}t')
                      if next(t.iterancestors('{'+self.ns+'}p'), None) is p]
                allowed = {('p','r','t','pPr','rPr')[i] for i in range(5)} if self.kind == 'docx' else {'p','run','t'}
                simple = len(ts) == 1 and not len(ts[0]) and all(isinstance(e.tag,str) and E.QName(e).namespace == self.ns and E.QName(e).localname in allowed for e in p.iter())
                simple &= p.getparent() is not None and E.QName(p.getparent()).localname in ('body','sec')
                self.nodes[ident] = (part,p,ts,simple)

    def inspect(self):
        return {'source_sha256': sha(self.path), 'format': self.kind, 'edit_blocked': self.blocked,
                'warnings': ['의미·페이지·실제 프로그램 재열기·전체 참조 무결성 미검사', 'HWPX 편집 후 Preview 캐시는 갱신되지 않습니다.'],
                'nodes': [{'id': k, 'locator': part+':'+p.getroottree().getpath(p), 'text': ''.join(inspected_text(t) for t in ts), 'editable': bool(simple and not self.blocked)} for k,(part,p,ts,simple) in self.nodes.items()]}

def apply(source, plan, output=None, dry_run=False):
    plan = Plan.model_validate(plan)
    pkg = Package(source)
    if sha(source) != plan.source_sha256:
        raise KdocError('stale_plan', '원본 hash가 변경되었습니다.')
    if pkg.blocked:
        raise KdocError('protected_document', '서명 또는 편집 제한 문서는 편집하지 않습니다.')
    seen, changed, changes = set(), set(), []
    for op in plan.operations:
        if op.target_id in seen or op.target_id in plan.protected_node_ids:
            raise KdocError('conflict', '중복 수정 또는 보호 영역 충돌')
        seen.add(op.target_id)
        if op.target_id not in pkg.nodes:
            raise KdocError('target_missing', '대상 문단이 없습니다.')
        part,p,ts,simple = pkg.nodes[op.target_id]
        if not simple:
            raise KdocError('unsupported_node', '단일 텍스트 run의 최상위 단순 문단만 편집합니다.',3)
        if (ts[0].text or '') != op.expected_text:
            raise KdocError('expected_text_mismatch', '원문이 계획과 다릅니다.')
        if plan.mode == 'format_only' and op.text != op.expected_text:
            raise KdocError('mode_violation','format_only에서 문구 변경 불가')
        if any(c in op.text for c in '\n\r\t'):
            raise KdocError('unsupported_text','줄바꿈과 탭은 별도 구조 편집이 필요합니다.',3)
        if op.text != op.expected_text:
            ts[0].text = op.text
            if pkg.kind == 'docx':
                ts[0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
            changed.add(part)
            changes.append({'source_node_id':op.target_id,'result_node_id':op.target_id,'reason':op.reason})
    report = {'status':'needs_review','dry_run':dry_run,'changes':changes,'checks':{'xml_reparse':'pass','meaning':'not_checked','layout':'not_checked','application_reopen':'not_checked','references':'not_checked'}}
    for part in changed:
        pkg.data[part] = E.tostring(pkg.roots[part],xml_declaration=True,encoding='UTF-8')
        E.fromstring(pkg.data[part])
    if dry_run:
        return report
    if not output or Path(output).suffix.lower() != Path(source).suffix.lower():
        raise KdocError('invalid_output','같은 형식의 새 출력 경로가 필요합니다.',2)
    output = Path(output)
    if output.exists():
        raise KdocError('output_exists','기존 파일을 덮어쓰지 않습니다.',2)
    fd,tmp = tempfile.mkstemp(suffix=output.suffix,dir=output.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w') as z:
            for i in pkg.infos:
                z.writestr(i,pkg.data[i.filename])
        Package(tmp)
        # Exclusive creation prevents racing writers from overwriting a result.
        os.link(tmp,output)
        report['output_sha256'] = sha(output)
    finally:
        os.unlink(tmp)
    return report

def validate(source, output, plan):
    expected = apply(source,plan,dry_run=True)
    a,b = Package(source),Package(output)
    p = Plan.model_validate(plan)
    planned = {o.target_id:o.text for o in p.operations}
    ok = a.data.keys() == b.data.keys() and a.nodes.keys() == b.nodes.keys()
    for k,(_,_,ts,_) in a.nodes.items():
        ok &= k in b.nodes and ''.join(t.text or '' for t in b.nodes[k][2]) == planned.get(k,''.join(t.text or '' for t in ts))
    modified_parts = {a.nodes[o.target_id][0] for o in p.operations if o.text != o.expected_text}
    ok &= all(a.data[n] == b.data.get(n) for n in a.data if n not in modified_parts)
    # Compare full changed XML against deterministic expected patch, including unknown nodes.
    for o in p.operations:
        if o.text != o.expected_text:
            t = a.nodes[o.target_id][2][0]
            t.text = o.text
            if a.kind == 'docx': t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    ok &= all(E.tostring(a.roots[n]) == E.tostring(b.roots[n]) for n in modified_parts)
    expected.update(status='needs_review' if ok else 'failed',source_sha256=sha(source),output_sha256=sha(output))
    expected['checks']['planned_changes_and_preservation'] = 'pass' if ok else 'fail'
    return expected
