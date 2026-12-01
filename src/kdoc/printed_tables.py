"""Read straight-sided printed grids and compare entire columns in source order."""
from bisect import bisect_right
from collections import Counter,defaultdict
from dataclasses import dataclass
from .layout_review import compact,table_rules


@dataclass
class Grid:
    page: int
    top: int
    bottom: int
    edges: tuple
    columns: list[str]


def page_grids(page):
    _,vertical=table_rules(page)
    events=defaultdict(Counter)
    for x,top,bottom in vertical:
        events[top][x]+=1
        events[bottom][x]-=1
    grids=[]
    active=Counter()
    levels=sorted(events)
    for top,bottom in zip(levels,levels[1:]):
        active.update(events[top])
        active=+active
        if bottom-top<=1:
            continue
        # Coincident edges of adjacent cells may round to neighbouring points.
        edges=[]
        for x in sorted(active):
            if not edges or x-edges[-1]>1:edges.append(x)
        if len(edges)<3:continue
        edges=tuple(edges)
        if grids and grids[-1].edges==edges and top-grids[-1].bottom<=2:
            grids[-1].bottom=bottom
        else:
            grids.append(Grid(page.number+1,top,bottom,edges,[]))
    if not grids:return []
    words=page.get_text('words')
    for grid in grids:
        columns=[[] for _ in grid.edges[1:]]
        for x,y,u,v,value,*_ in words:
            col=bisect_right(grid.edges,(x+u)/2)-1
            if grid.top<=(y+v)/2<grid.bottom and 0<=col<len(columns):
                columns[col].append(value)
        grid.columns=[compact(''.join(c)) for c in columns]
    return [g for g in grids if any(g.columns)]


def inspect_tables(pdf,tables):
    """Only accept coverage when all columns match, including duplicate values."""
    if not tables:return []
    grids=[g for page in pdf for g in page_grids(page)]
    cursor=0
    checks=[]
    for table in tables:
        headers=[compact(v) for v in table.headers]
        labels=[compact(v.split('\n')[0]) for v in table.headers]
        expected=[h+''.join(compact(row.cells[i]) for row in table.rows) for i,h in enumerate(headers)]
        check={'status':'not_checked','reason':'No distinct printed grid matched the column headings.'}
        for start in range(cursor,len(grids)):
            grid=grids[start]
            # A very long one-line heading can itself span several printed
            # pages. Its visible prefix only identifies a candidate; the
            # subsequent whole-column equality is still mandatory for a pass.
            if len(grid.columns)!=len(expected) or not all(
                    col.startswith(label) or (len(col)>=4 and header.startswith(col))
                    for col,label,header in zip(grid.columns,labels,headers)):
                continue
            found=['']*len(headers)
            for end in range(start,len(grids)):
                current=grids[end]
                if len(current.columns)!=len(found):break
                if end>start and (current.page-grids[end-1].page>1 or
                    any(abs(x-y)>2 for x,y in zip(current.edges,grid.edges))):break
                values=current.columns
                if end>start and current.page>grids[end-1].page:
                    for repeated in (headers,labels):
                        if all(v.startswith(h) for v,h in zip(values,repeated)):
                            raw=[f+v for f,v in zip(found,values)]
                            if not all(e.startswith(v) for e,v in zip(expected,raw)):
                                values=[v[len(h):] for v,h in zip(values,repeated)]
                            break
                found=[f+v for f,v in zip(found,values)]
                if found==expected:
                    check={'status':'pass','pages':[grid.page,current.page],'columns':len(found)}
                    cursor=end+1
                    break
                if not all(e.startswith(v) for e,v in zip(expected,found)):break
            if check['status']=='pass':break
            check={'status':'needs_review','reason':'Printed column order or contents could not be confirmed.',
                   'first_page':grid.page}
        checks.append(check)
    return checks
