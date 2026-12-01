"""Patch execution and validation; reader names re-exported for API compatibility."""
from pathlib import Path
import zipfile
from lxml import etree as E
from .models import Plan
from .package import Package, ZeroDocError, sha, W, HP, inspected_text
from .atomic_io import publish_file

def apply(source, plan, output=None, dry_run=False):
    plan = Plan.model_validate(plan)
    pkg = Package(source)
    if pkg.source_sha256 != plan.source_sha256:
        raise ZeroDocError('stale_plan', '원본 hash가 변경되었습니다.')
    if pkg.blocked:
        raise ZeroDocError('protected_document', '서명 또는 편집 제한 문서는 편집하지 않습니다.')
    if any(k not in pkg.nodes for k in plan.protected_node_ids):
        raise ZeroDocError('target_missing', 'A protected node ID does not exist.')
    seen, changed, changes = set(), set(), []
    for op in plan.operations:
        if op.target_id in seen or op.target_id in plan.protected_node_ids:
            raise ZeroDocError('conflict', '중복 수정 또는 보호 영역 충돌')
        seen.add(op.target_id)
        if op.target_id not in pkg.nodes:
            raise ZeroDocError('target_missing', '대상 문단이 없습니다.')
        part,p,ts,simple = pkg.nodes[op.target_id]
        if not simple:
            raise ZeroDocError('unsupported_node', '단일 텍스트 run의 최상위 단순 문단만 편집합니다.',3)
        if (ts[0].text or '') != op.expected_text:
            raise ZeroDocError('expected_text_mismatch', '원문이 계획과 다릅니다.')
        if plan.mode == 'format_only' and op.text != op.expected_text:
            raise ZeroDocError('mode_violation','format_only에서 문구 변경 불가')
        if any(c in op.text for c in '\n\r\t'):
            raise ZeroDocError('unsupported_text','줄바꿈과 탭은 별도 구조 편집이 필요합니다.',3)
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
        raise ZeroDocError('invalid_output','같은 형식의 새 출력 경로가 필요합니다.',2)
    output = Path(output)
    if output.exists():
        raise ZeroDocError('output_exists','기존 파일을 덮어쓰지 않습니다.',2)
    def write_and_check(tmp):
        with zipfile.ZipFile(tmp,'w') as z:
            z.comment = pkg.zip_comment
            for i in pkg.infos:
                z.writestr(i,pkg.data[i.filename])
        reloaded = Package(tmp)
        if reloaded.data != pkg.data or reloaded.zip_comment != pkg.zip_comment:
            raise ZeroDocError('save_mismatch', 'Saved package differs from the prepared patch.')
    publish_file(output, write_and_check)
    report['output_sha256'] = sha(output)
    return report

def validate(source, output, plan):
    expected = apply(source,plan,dry_run=True)
    a,b = Package(source),Package(output)
    p = Plan.model_validate(plan)
    planned = {o.target_id:o.text for o in p.operations}
    ok = a.kind == b.kind and a.zip_comment == b.zip_comment and a.data.keys() == b.data.keys() and a.nodes.keys() == b.nodes.keys()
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
