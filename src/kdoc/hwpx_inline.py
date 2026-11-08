"""Lossless reads and explicit replacement of known HWPX text controls."""
from lxml import etree as E
from .package import HP, KdocError, inspected_text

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
        raise KdocError('target_missing', 'Direct guidance table does not exist.')
    table = tables[operation.table_index]
    paragraphs = list(table.iter(f'{{{HP}}}p'))
    ids = [k for k, v in package.nodes.items() if v[1] in paragraphs]
    if any(k in reserved for k in ids):
        raise KdocError('conflict', 'Guidance table contains mapped or required paragraphs.')
    affected = [owner, table, *table.iterdescendants()]
    if any(n in affected or n in owner.iterancestors() for n in protected):
        raise KdocError('conflict', 'Guidance table overlaps caller protection.')
    if any(n.tag == f'{{{HP}}}tc' and n.get('protect') in ('1', 'true')
           for n in [*owner.iterancestors(), *table.iter()]):
        raise KdocError('protected_slot', 'Guidance table overlaps native cell protection.')
    allowed = {'tbl', 'tr', 'tc', 'subList', 'p', 'run', 't', 'cellAddr', 'cellMargin',
               'cellSpan', 'cellSz', 'inMargin', 'outMargin', 'pos', 'sz', 'lineseg',
               'linesegarray', *CONTROLS}
    if len(list(table.iter(f'{{{HP}}}tbl'))) != 1 or any(
            not isinstance(e.tag, str) or E.QName(e).namespace != HP or
            E.QName(e).localname not in allowed for e in table.iter()):
        raise KdocError('unsafe_layout_target', 'Nested tables and non-text objects cannot be removed as guidance.', 3)
    actual = '\n'.join(''.join(inspected_text(t) for t in p.findall(f'{{{HP}}}run/{{{HP}}}t'))
                       for p in paragraphs)
    if actual != operation.expected_text:
        raise KdocError('expected_text_mismatch', 'Full guidance table text changed.')
    table.getparent().remove(table)
    for cache in owner.findall(f'{{{HP}}}linesegarray'):
        owner.remove(cache)
    return part, ids
