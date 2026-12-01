"""Derive the writing area from XML ancestry, independently of template labels."""
from .package import HP,W,inspected_text


def describe_slots(pkg):
    result={}
    previous={}
    ns=pkg.ns
    is_word=ns==W
    tbl=f'{{{ns}}}tbl'
    tc=f'{{{ns}}}tc'
    tables={t:i for root in pkg.roots.values() for i,t in enumerate(root.iter(tbl),1)}
    for key,(part,p,ts,_) in pkg.nodes.items():
        cell=next(p.iterancestors(tc),None)
        table=next(p.iterancestors(tbl),None)
        # Never let a label inside a table describe the next body paragraph.
        scope=(part,cell if cell is not None else p.getparent())
        label=previous.get(scope,'')
        context={'kind':'cell' if cell is not None else 'body','label':label}
        if cell is not None and table is not None:
            context['table']=tables[table]
            row=cell.getparent()
            if is_word:
                context['row']=table.findall(f'{{{W}}}tr').index(row)+1 if row in table.findall(f'{{{W}}}tr') else None
                cells=row.findall(tc)
                context['column']=cells.index(cell)+1
            else:
                addr=cell.find(f'{{{HP}}}cellAddr')
                if addr is not None:
                    context.update(row=1+int(addr.get('rowAddr','0')),column=1+int(addr.get('colAddr','0')))
            if not label:
                left=cell.getprevious()
                if left is not None and left.tag==tc:
                    context['label']=''.join(inspected_text(t) for t in left.iter(f'{{{ns}}}t'))[:80]
        result[key]=context
        value=''.join(inspected_text(t) for t in ts).strip()
        if value:previous[scope]=value[:80]
    return result
