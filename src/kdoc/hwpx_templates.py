"""Conservative HWPX slot filling; no conversion or document regeneration."""
from lxml import etree as E
from .services import KdocError, sha, HP, W
from .package import inspected_text
from .hwpx_inline import supported_text, write_text, remove_guidance_table


def leaf_texts(p, ns):
    run = 'r' if ns == W else 'run'
    return p.findall(f'./{{{ns}}}{run}/{{{ns}}}t')


def simple_slot(p):
    for child in p:
        if child.tag == f'{{{HP}}}linesegarray':
            continue
        if child.tag != f'{{{HP}}}run':
            return False
        if any(c.tag != f'{{{HP}}}t' or not supported_text(c) for c in child):
            return False
    return p.find(f'{{{HP}}}run') is not None


def prepare_hwpx(a, b, plan):
    from .templates import plain, text_of
    if a.kind != 'docx':
        raise KdocError('unsupported_source', 'HWPX 양식 입력은 현재 단순 DOCX 원문만 지원합니다.', 3)
    if a.blocked or b.blocked:
        raise KdocError('protected_document', '서명 또는 편집 제한 문서입니다.')
    if sha(a.path) != plan.source_sha256 or sha(b.path) != plan.template_sha256:
        raise KdocError('stale_plan', '원문 또는 기준 서식 hash 불일치')
    if plan.table_layout:
        raise KdocError('unsupported_layout', 'HWPX 표 크기 변경은 지원하지 않습니다.', 3)
    body = a.roots['word/document.xml'].find(f'{{{W}}}body')
    if body is None or any(c.tag not in (f'{{{W}}}p', f'{{{W}}}sectPr') for c in body):
        raise KdocError('unsupported_source', '원문은 일반 본문 문단만 지원합니다.', 3)
    if any(n.startswith(('word/header', 'word/footer', 'word/footnotes', 'word/endnotes', 'word/comments')) for n in a.data):
        raise KdocError('unsupported_source', '원문의 별도 story는 이동할 수 없습니다.', 3)
    if any(not plain(v[1], W) for v in a.nodes.values()):
        raise KdocError('unsupported_source', '필드·링크·개체를 포함한 원문은 지원하지 않습니다.', 3)
    if any(k not in b.nodes for k in plan.protected_node_ids + plan.required_node_ids):
        raise KdocError('target_missing', '보호 또는 필수 문단 ID가 없습니다.')
    protected = [b.nodes[k][1] for k in plan.protected_node_ids]
    used, targets, changed, mappings = set(), set(), set(), []
    style_cache, style_changes = {}, []
    for slot in plan.slots:
        if slot.target_id not in b.nodes:
            raise KdocError('target_missing', '기준 서식의 문단이 없습니다.')
        part, p, _, _ = b.nodes[slot.target_id]
        if slot.target_id in targets or any(p is n or n in p.iterancestors() for n in protected):
            raise KdocError('conflict', '중복 대상 또는 보호 영역 침범')
        targets.add(slot.target_id)
        if any(n.tag == f'{{{HP}}}tc' and n.get('protect') in ('1', 'true') for n in p.iterancestors()):
            raise KdocError('protected_slot', 'The HWPX cell has native protection enabled.')
        if not simple_slot(p):
            raise KdocError('unsupported_slot', '제어 개체가 없는 HWPX 텍스트 문단만 지원합니다.', 3)
        ts = leaf_texts(p, HP)
        before = ''.join(inspected_text(t) for t in ts)
        if before != slot.expected_text:
            raise KdocError('expected_text_mismatch', '기준 서식의 문구가 변경되었습니다.')
        if not ts:
            ts = [E.SubElement(p.find(f'{{{HP}}}run'), f'{{{HP}}}t')]
            changed.add(part)
        if len(slot.source_node_ids) != 1:
            raise KdocError('unsupported_mapping', 'HWPX는 문단 일대일 매핑만 지원합니다.', 3)
        sid = slot.source_node_ids[0]
        if sid in used or sid not in a.nodes:
            raise KdocError('source_conflict', '중복 또는 없는 원문 문단')
        used.add(sid)
        text = text_of(a.nodes[sid])
        if any(c in text for c in '\r\n\t'):
            raise KdocError('unsupported_text', '줄바꿈·탭은 별도 구조 편집이 필요합니다.', 3)
        segments = slot.run_texts
        if segments is None:
            if text == before:
                segments = [inspected_text(t) for t in ts]
            elif len(ts) == 1:
                segments = [text]
            else:
                raise KdocError('run_mapping_required', '혼합 글꼴·강조를 보존할 run_texts가 필요합니다.', 3)
        if len(segments) != len(ts) or ''.join(segments) != text:
            raise KdocError('run_mapping_mismatch', 'run_texts는 원문과 완전히 같고 서식 run 수와 일치해야 합니다.')
        if segments != [inspected_text(t) for t in ts]:
            for t, value in zip(ts, segments):
                write_text(t, value)
            # Layout cache uses old character offsets and must be recalculated by Hancom.
            for cache in p.findall(f'{{{HP}}}linesegarray'):
                p.remove(cache)
            changed.add(part)
        mappings.append({'source_node_id': sid, 'template_node_id': slot.target_id, 'result_node_id': slot.target_id})
        if slot.text_color is not None:
            from .hwpx_styles import black_text, HEADER
            updates = black_text(b, p, style_cache)
            if updates:
                changed.update((part, HEADER))
                style_changes.append({'template_node_id': slot.target_id, 'updates': updates})
    if {k for k,v in a.nodes.items() if text_of(v).strip()} - used:
        raise KdocError('unmapped_content', '비어 있지 않은 원문 문단을 모두 매핑해야 합니다.')
    removed = []
    guidance_changes = []
    removed_tables = set()
    for op in plan.hwpx_layout:
        if op.target_id not in b.nodes:
            raise KdocError('target_missing', 'Layout target does not exist.')
        part, node, _, _ = b.nodes[op.target_id]
        if op.target_id in targets or op.target_id in removed or op.target_id in plan.required_node_ids or any(node is n or n in node.iterancestors() for n in protected):
            raise KdocError('conflict', 'Layout target overlaps a filled, required, protected or removed paragraph.')
        if op.op == 'remove_guidance_table':
            key = (op.target_id, op.table_index)
            if key in removed_tables:
                raise KdocError('conflict', 'Duplicate guidance table removal.')
            # Multiple indices on one owner would shift after removal; reject ambiguity.
            if any(k[0] == op.target_id for k in removed_tables):
                raise KdocError('conflict', 'Only one table removal per owner per plan is supported.')
            part, deleted_ids = remove_guidance_table(b, op, protected, targets | set(plan.required_node_ids))
            removed_tables.add(key)
            removed.extend(deleted_ids)
            guidance_changes.append({'target_id': op.target_id, 'removed_node_ids': deleted_ids,
                                     'expected_text': op.expected_text, 'reason': op.reason})
            changed.add(part)
            continue
        actual = ''.join(inspected_text(t) for t in leaf_texts(node, HP))
        if actual != op.expected_text:
            raise KdocError('expected_text_mismatch', 'Layout target text changed.')
        if (actual.strip() or not simple_slot(node) or
                node.getparent().tag != '{http://www.hancom.co.kr/hwpml/2011/section}sec' or
                node.get('pageBreak', '0') != '0' or node.get('columnBreak', '0') != '0'):
            raise KdocError('unsafe_layout_target', 'Only empty top-level paragraphs without objects or explicit breaks can be removed.', 3)
        node.getparent().remove(node)
        removed.append(op.target_id)
        changed.add(part)
    # Stable source locators change after deletion; report actual output IDs.
    survivors = [k for k in b.nodes if k not in removed]
    result_ids = {k: f'p-{i+1:04d}' for i,k in enumerate(survivors)}
    for mapping in mappings:
        mapping['result_node_id'] = result_ids[mapping['template_node_id']]
    for part in changed:
        b.data[part] = E.tostring(b.roots[part], xml_declaration=True, encoding='UTF-8')
    return b, {
        'status': 'needs_review', 'source_sha256': sha(a.path), 'template_sha256': sha(b.path),
        'mappings': mappings, 'changed_parts': sorted(changed), 'removed_empty_paragraphs': [k for k in removed if not any(k in g['removed_node_ids'] for g in guidance_changes)],
        'removed_guidance_tables': guidance_changes,
        'style_changes': style_changes,
        'checks': {'source_text_coverage': 'pass', 'template_unchanged_parts': 'pass',
                   'meaning': 'not_checked', 'layout': 'not_checked', 'application_reopen': 'not_checked',
                   'references': 'not_checked'},
        'needs_input': [k for k in plan.required_node_ids if not ''.join(inspected_text(t) for t in leaf_texts(b.nodes[k][1], HP)).strip()],
        'warnings': ['매핑하지 않은 기준 서식 문구는 그대로 유지됩니다. 예시 문구가 남는지 검토하세요.',
                     'Preview 캐시는 원본 상태입니다. 변경 문단의 줄 배치는 한글에서 재계산해야 합니다.'],
        'retained_template_text_nodes': [k for k,v in b.nodes.items() if k not in targets and k not in removed and leaf_texts(v[1], HP) and ''.join(inspected_text(t) for t in leaf_texts(v[1], HP)).strip()],
    }
