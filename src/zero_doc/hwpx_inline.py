"""Lossless reads and explicit replacement of known HWPX text controls."""
from lxml import etree as E
from .package import HP, ZeroDocError, inspected_text

CONTROLS = {'fwSpace': '\u3000', 'nbSpace': '\u00a0', 'lineBreak': '\n'}


def supported_text(t):
    return all(c.tag in {f'{{{HP}}}{name}' for name in CONTROLS}
               and not len(c) and not c.attrib and not c.text for c in t)


def write_text(t, value):
    if inspected_text(t) == value:
        return
    for child in list(t):
        t.remove(child)
    t.text = ''
    reverse = {value: key for key, value in CONTROLS.items()}
    last = None
    for char in value:
        if char in reverse:
            last = E.SubElement(t, f'{{{HP}}}{reverse[char]}')
        elif last is None:
            t.text += char
        else:
            last.tail = (last.tail or '') + char


def remove_guidance_table(package, operation, protected, reserved):
    part, owner, _, _ = package.nodes[operation.target_id]
    tables = owner.findall(f'{{{HP}}}run/{{{HP}}}tbl')
    if operation.table_index >= len(tables):
        raise ZeroDocError('target_missing', 'Direct guidance table does not exist.')
    table = tables[operation.table_index]
    paragraphs = list(table.iter(f'{{{HP}}}p'))
    ids = [k for k, v in package.nodes.items() if v[1] in paragraphs]
    if any(k in reserved for k in ids):
        raise ZeroDocError('conflict', 'Guidance table contains mapped or required paragraphs.')
    affected = [owner, table, *table.iterdescendants()]
    if any(n in affected or n in owner.iterancestors() for n in protected):
        raise ZeroDocError('conflict', 'Guidance table overlaps caller protection.')
    if any(n.tag == f'{{{HP}}}tc' and n.get('protect') in ('1', 'true')
           for n in [*owner.iterancestors(), *table.iter()]):
        raise ZeroDocError('protected_slot', 'Guidance table overlaps native cell protection.')
    allowed = {'tbl', 'tr', 'tc', 'subList', 'p', 'run', 't', 'cellAddr', 'cellMargin',
               'cellSpan', 'cellSz', 'inMargin', 'outMargin', 'pos', 'sz', 'lineseg',
               'linesegarray', *CONTROLS}
    # A guidance cover can hide its page number. Only accept that exact control.
    for ctrl in table.iter(f'{{{HP}}}ctrl'):
        if len(ctrl) != 1 or ctrl[0].tag != f'{{{HP}}}pageHiding' or len(ctrl[0]):
            raise ZeroDocError('unsafe_layout_target', 'Unexpected control in guidance table.', 3)
    allowed.update(('ctrl', 'pageHiding'))
    if len(list(table.iter(f'{{{HP}}}tbl'))) != 1 or any(
            not isinstance(e.tag, str) or E.QName(e).namespace != HP or
            E.QName(e).localname not in allowed for e in table.iter()):
        raise ZeroDocError('unsafe_layout_target', 'Nested tables and non-text objects cannot be removed as guidance.', 3)
    actual = '\n'.join(''.join(inspected_text(t) for t in p.findall(f'{{{HP}}}run/{{{HP}}}t'))
                       for p in paragraphs)
    if actual != operation.expected_text:
        raise ZeroDocError('expected_text_mismatch', 'Full guidance table text changed.')
    if operation.join_following_page:
        following = owner.getnext()
        if (owner.getprevious() is not None or owner.getparent().tag != '{http://www.hancom.co.kr/hwpml/2011/section}sec'
                or following is None or following.tag != f'{{{HP}}}p' or following.get('pageBreak') != '1'
                or following in protected or len(tables) != 1 or
                any((t.text or '').strip() for t in owner.findall(f'{{{HP}}}run/{{{HP}}}t'))):
            raise ZeroDocError('unsafe_layout_target', 'Cannot join the page after this guidance cover.', 3)
        following.set('pageBreak','0')
    table.getparent().remove(table)
    if operation.join_following_page:
        # Preserve the section/column properties without introducing an extra
        # paragraph above the first application page.
        runs = owner.findall(f'{{{HP}}}run')
        for run in runs:
            for child in run:
                if child.tag == f'{{{HP}}}t' and not len(child) and not (child.text or '').strip():
                    continue
                if child.tag == f'{{{HP}}}secPr':
                    continue
                if child.tag == f'{{{HP}}}ctrl' and len(child)==1 and child[0].tag==f'{{{HP}}}colPr':
                    continue
                raise ZeroDocError('unsafe_layout_target', 'Cover contains other controls.', 3)
        if any(c.tag not in (f'{{{HP}}}run', f'{{{HP}}}linesegarray') for c in owner):
            raise ZeroDocError('unsafe_layout_target','Unexpected cover paragraph element.',3)
        for run in reversed(runs):
            if any(c.tag in (f'{{{HP}}}secPr',f'{{{HP}}}ctrl') for c in run):
                following.insert(0,run)
        owner.getparent().remove(owner)
        ids.append(operation.target_id)
    for cache in owner.findall(f'{{{HP}}}linesegarray'):
        owner.remove(cache)
    return part, ids
