"""Conservative HWPX slot filling; no conversion or document regeneration."""
from lxml import etree as E
from .services import ZeroDocError, sha, HP, W
from .package import inspected_text
from .hwpx_inline import supported_text, write_text, remove_guidance_table


def leaf_texts(p, ns):
    run = 'r' if ns == W else 'run'
    return p.findall(f'./{{{ns}}}{run}/{{{ns}}}t')


def redundant_body_spacers(package, targets, reserved):
    """Find duplicate blank lines between filled narrative sections of a form."""
    identifiers = {entry[1]: key for key, entry in package.nodes.items()}
    filled = {package.nodes[key][1] for key in targets}
    section = '{http://www.hancom.co.kr/hwpml/2011/section}sec'
    for paragraph in filled:
        if paragraph.getparent().tag != section:
            continue
        blanks = []
        following = paragraph.getnext()
        while following is not None and following.tag == f'{{{HP}}}p':
            if following.get('pageBreak', '0') != '0' or following.get('columnBreak', '0') != '0':
                break
            if not simple_slot(following):
                break
            if any(inspected_text(t) for t in leaf_texts(following, HP)):
                # The next heading must introduce another filled body field.
                if len(blanks) > 1 and following.getnext() in filled:
                    yield from (identifiers[p] for p in blanks[1:])
                break
            if identifiers[following] in reserved:
                break
            if blanks and (following.get('paraPrIDRef'), following.get('styleIDRef')) != (
                    blanks[0].get('paraPrIDRef'), blanks[0].get('styleIDRef')):
                break
            blanks.append(following)
            following = following.getnext()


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
        raise ZeroDocError('unsupported_source', 'HWPX 양식 입력은 현재 단순 DOCX 원문만 지원합니다.', 3)
    if a.blocked or b.blocked:
        raise ZeroDocError('protected_document', '서명 또는 편집 제한 문서입니다.')
    if sha(a.path) != plan.source_sha256 or sha(b.path) != plan.template_sha256:
        raise ZeroDocError('stale_plan', '원문 또는 기준 서식 hash 불일치')
    if plan.table_layout:
        raise ZeroDocError('unsupported_layout', 'HWPX 표 크기 변경은 지원하지 않습니다.', 3)
    body = a.roots['word/document.xml'].find(f'{{{W}}}body')
    if body is None or any(c.tag not in (f'{{{W}}}p', f'{{{W}}}sectPr') for c in body):
        raise ZeroDocError('unsupported_source', '원문은 일반 본문 문단만 지원합니다.', 3)
    if any(n.startswith(('word/header', 'word/footer', 'word/footnotes', 'word/endnotes', 'word/comments')) for n in a.data):
        raise ZeroDocError('unsupported_source', '원문의 별도 story는 이동할 수 없습니다.', 3)
    if any(not plain(v[1], W) for v in a.nodes.values()):
        raise ZeroDocError('unsupported_source', '필드·링크·개체를 포함한 원문은 지원하지 않습니다.', 3)
    if any(k not in b.nodes for k in plan.protected_node_ids + plan.required_node_ids):
        raise ZeroDocError('target_missing', '보호 또는 필수 문단 ID가 없습니다.')
    protected = [b.nodes[k][1] for k in plan.protected_node_ids]
    used, targets, changed, mappings = set(), set(), set(), []
    style_cache, style_changes = {}, []
    for slot in plan.slots:
        if slot.target_id not in b.nodes:
            raise ZeroDocError('target_missing', '기준 서식의 문단이 없습니다.')
        part, p, _, _ = b.nodes[slot.target_id]
        if slot.target_id in targets or any(p is n or n in p.iterancestors() for n in protected):
            raise ZeroDocError('conflict', '중복 대상 또는 보호 영역 침범')
        targets.add(slot.target_id)
        if any(n.tag == f'{{{HP}}}tc' and n.get('protect') in ('1', 'true') for n in p.iterancestors()):
            raise ZeroDocError('protected_slot', 'The HWPX cell has native protection enabled.')
        if not simple_slot(p):
            raise ZeroDocError('unsupported_slot', '제어 개체가 없는 HWPX 텍스트 문단만 지원합니다.', 3)
        ts = leaf_texts(p, HP)
        before = ''.join(inspected_text(t) for t in ts)
        if before != slot.expected_text:
            raise ZeroDocError('expected_text_mismatch', '기준 서식의 문구가 변경되었습니다.')
        if not ts:
            ts = [E.SubElement(p.find(f'{{{HP}}}run'), f'{{{HP}}}t')]
            changed.add(part)
        if len(slot.source_node_ids) != 1:
            raise ZeroDocError('unsupported_mapping', 'HWPX는 문단 일대일 매핑만 지원합니다.', 3)
        sid = slot.source_node_ids[0]
        if sid in used or sid not in a.nodes:
            raise ZeroDocError('source_conflict', '중복 또는 없는 원문 문단')
        used.add(sid)
        text = text_of(a.nodes[sid])
        if any(c in text for c in '\r\n\t'):
            raise ZeroDocError('unsupported_text', '줄바꿈·탭은 별도 구조 편집이 필요합니다.', 3)
        segments = slot.run_texts
        if segments is None:
            if text == before:
                segments = [inspected_text(t) for t in ts]
            elif len(ts) == 1:
                segments = [text]
            else:
                raise ZeroDocError('run_mapping_required', '혼합 글꼴·강조를 보존할 run_texts가 필요합니다.', 3)
        if len(segments) != len(ts) or ''.join(segments) != text:
            raise ZeroDocError('run_mapping_mismatch', 'run_texts는 원문과 완전히 같고 서식 run 수와 일치해야 합니다.')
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
        raise ZeroDocError('unmapped_content', '비어 있지 않은 원문 문단을 모두 매핑해야 합니다.')
    removed = []
    guidance_changes = []
    removed_tables = set()
    for op in plan.hwpx_layout:
        if op.target_id not in b.nodes:
            raise ZeroDocError('target_missing', 'Layout target does not exist.')
        part, node, _, _ = b.nodes[op.target_id]
        if op.target_id in targets or op.target_id in removed or op.target_id in plan.required_node_ids or any(node is n or n in node.iterancestors() for n in protected):
            raise ZeroDocError('conflict', 'Layout target overlaps a filled, required, protected or removed paragraph.')
        if op.op == 'remove_guidance_table':
            key = (op.target_id, op.table_index)
            if key in removed_tables:
                raise ZeroDocError('conflict', 'Duplicate guidance table removal.')
            # Multiple indices on one owner would shift after removal; reject ambiguity.
            if any(k[0] == op.target_id for k in removed_tables):
                raise ZeroDocError('conflict', 'Only one table removal per owner per plan is supported.')
            part, deleted_ids = remove_guidance_table(b, op, protected, targets | set(plan.required_node_ids))
            removed_tables.add(key)
            removed.extend(deleted_ids)
            guidance_changes.append({'target_id': op.target_id, 'removed_node_ids': deleted_ids,
                                     'expected_text': op.expected_text, 'reason': op.reason})
            changed.add(part)
            continue
        actual = ''.join(inspected_text(t) for t in leaf_texts(node, HP))
        if actual != op.expected_text:
            raise ZeroDocError('expected_text_mismatch', 'Layout target text changed.')
        if (actual.strip() or not simple_slot(node) or
                node.getparent().tag != '{http://www.hancom.co.kr/hwpml/2011/section}sec' or
                node.get('pageBreak', '0') != '0' or node.get('columnBreak', '0') != '0'):
            raise ZeroDocError('unsafe_layout_target', 'Only empty top-level paragraphs without objects or explicit breaks can be removed.', 3)
        node.getparent().remove(node)
        removed.append(op.target_id)
        changed.add(part)
    if plan.compact_body_spacing:
        reserved = targets | set(plan.protected_node_ids) | set(plan.required_node_ids)
        for key in sorted(redundant_body_spacers(b, targets, reserved)):
            part, paragraph, _, _ = b.nodes[key]
            paragraph.getparent().remove(paragraph)
            removed.append(key)
            changed.add(part)
    # Stable source locators change after deletion; report actual output IDs.
    formula_checks = []
    if plan.formula_cells:
        if (set(removed) | targets) & plan.formula_cells.keys():
            raise ZeroDocError('conflict','계산 필드와 편집 영역이 겹칩니다.',2)
        from .hwpx_formula import refresh_formulas
        parts,formula_checks = refresh_formulas(b,plan.formula_cells,protected)
        changed.update(parts)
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
        'style_changes': style_changes, 'formula_checks':formula_checks,
        'checks': {'source_text_coverage': 'pass', 'template_unchanged_parts': 'pass',
                   'meaning': 'not_checked', 'layout': 'not_checked', 'application_reopen': 'not_checked',
                   'references': 'not_checked'},
        'needs_input': [k for k in plan.required_node_ids if not ''.join(inspected_text(t) for t in leaf_texts(b.nodes[k][1], HP)).strip()],
        'warnings': ['매핑하지 않은 기준 서식 문구는 그대로 유지됩니다. 예시 문구가 남는지 검토하세요.',
                     'Preview 캐시는 원본 상태입니다. 변경 문단의 줄 배치는 한글에서 재계산해야 합니다.'],
        'retained_template_text_nodes': [k for k,v in b.nodes.items() if k not in targets and k not in removed and leaf_texts(v[1], HP) and ''.join(inspected_text(t) for t in leaf_texts(v[1], HP)).strip()],
    }
