"""Explicit HWPX text-color overrides without changing shared definitions."""
from copy import deepcopy
from lxml import etree as E
from .services import ZeroDocError, HP

HH = 'http://www.hancom.co.kr/hwpml/2011/head'
HEADER = 'Contents/header.xml'


def black_text(pkg, paragraph, cache):
    root = pkg.roots.get(HEADER)
    props = root.find(f'.//{{{HH}}}charProperties') if root is not None else None
    if props is None:
        raise ZeroDocError('missing_style_definition', 'HWPX charProperties header is required for text color changes.', 3)
    entries = props.findall(f'{{{HH}}}charPr')
    ids = [item.get('id') for item in entries]
    if (any(ident is None or not ident.isascii() or not ident.isdigit() for ident in ids)
            or len(set(ids)) != len(ids) or props.get('itemCnt') != str(len(entries))):
        raise ZeroDocError('invalid_style_definitions', 'HWPX character style IDs/count are inconsistent.')
    by_id = dict(zip(ids, entries))
    updates = []
    for run in paragraph.findall(f'{{{HP}}}run'):
        original_id = run.get('charPrIDRef')
        if original_id not in by_id:
            raise ZeroDocError('missing_style_definition', 'A referenced HWPX character style is missing.', 3)
        original = by_id[original_id]
        if original.get('textColor') == '#000000':
            continue
        if original_id not in cache:
            copied = deepcopy(original)
            new_id = str(max((int(i) for i in by_id), default=-1) + 1)
            copied.set('id', new_id)
            copied.set('textColor', '#000000')
            props.append(copied)
            by_id[new_id] = copied
            props.set('itemCnt', str(len(by_id)))
            cache[original_id] = new_id
        run.set('charPrIDRef', cache[original_id])
        updates.append({'from_char_pr': original_id, 'to_char_pr': cache[original_id], 'text_color': '#000000'})
    return updates
