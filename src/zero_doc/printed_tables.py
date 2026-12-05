"""Compare content and row assignments in straight-sided printed tables."""
from bisect import bisect_right
from collections import Counter,defaultdict
from dataclasses import dataclass, field
from .layout_review import compact,table_rules


@dataclass
class Grid:
    page: int
    top: int
    bottom: int
    edges: tuple
    columns: list[str]
    words: list = field(default_factory=list)
    horizontal: list = field(default_factory=list)

    def physical_rows(self, offset, width):
        """Read the cells between complete horizontal rules of the selected table."""
        left,right=self.edges[offset],self.edges[offset+width]
        cuts=sorted({y for y,x,u in self.horizontal
                     if self.top+1<y<self.bottom-1 and x<=left+2 and u>=right-2})
        rows=[['']*width for _ in range(len(cuts)+1)]
        for column,y,value in self.words:
            if offset<=column<offset+width:
                rows[bisect_right(cuts,y)][column-offset]+=value
        return rows


def page_grids(page):
    horizontal,vertical=table_rules(page)
    # Word frequently draws one segment per cell; Hancom draws a full-width rule.
    rules=[]
    for y,x,u in sorted(horizontal):
        if rules and y==rules[-1][0] and x<=rules[-1][2]+2:
            rules[-1]=(y,rules[-1][1],max(u,rules[-1][2]))
        else:
            rules.append((y,x,u))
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
                grid.words.append((col,(y+v)/2,compact(value)))
        grid.columns=[compact(''.join(c)) for c in columns]
        grid.horizontal=[rule for rule in rules if grid.top<rule[0]<grid.bottom]
    return [g for g in grids if any(g.columns)]


def _rows_match(parts, table):
    """Printed continuation rows may span pages, but may not reassign a cell."""
    expected=[tuple(map(compact,table.headers))]+[tuple(map(compact,row.cells)) for row in table.rows]
    width=len(table.headers)
    blank=('',)*width
    repeat_labels={expected[0],tuple(compact(h.split('\n')[0]) for h in table.headers)}
    states={(0,blank)}
    previous_page=None
    for grid,offset in parts:
        for index,values in enumerate(grid.physical_rows(offset,width)):
            values=tuple(values)
            # At a new page a header can also be identical to a genuine data row.
            # Keep both readings until the remaining cells disambiguate them.
            repeated=index==0 and previous_page is not None and grid.page!=previous_page and values in repeat_labels
            following=set(states) if repeated else set()
            for row,partial in states:
                if row==len(expected):continue
                joined=tuple(a+b for a,b in zip(partial,values))
                if joined==expected[row]:
                    following.add((row+1,blank))
                elif all(target.startswith(value) for target,value in zip(expected[row],joined)):
                    following.add((row,joined))
            states=following
            if not states:return False
        previous_page=grid.page
    return (len(expected),blank) in states


def _windows(grid,width):
    # School forms place a second set of borders around the actual table.
    # Ignore outer gutters only when they contain no words.
    for offset in range(len(grid.columns)-width+1):
        if not any(grid.columns[:offset]) and not any(grid.columns[offset+width:]):
            yield offset


def inspect_tables(pdf,tables):
    """Verify column content and logical row assignments in printed native tables."""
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
            width=len(expected)
            offset=next((i for i in _windows(grid,width) if all(
                    col.startswith(label) or (len(col)>=4 and header.startswith(col))
                    for col,label,header in zip(grid.columns[i:i+width],labels,headers))),None)
            if offset is None:continue
            edges=grid.edges[offset:offset+width+1]
            parts=[]
            found=['']*len(headers)
            for end in range(start,len(grids)):
                current=grids[end]
                if end>start and current.page-grids[end-1].page>1:break
                offset=next((i for i in _windows(current,width) if all(
                    abs(x-y)<=2 for x,y in zip(current.edges[i:i+width+1],edges))),None)
                if offset is None:break
                parts.append((current,offset))
                values=current.columns[offset:offset+width]
                if end>start and current.page>grids[end-1].page:
                    for repeated in (headers,labels):
                        if all(v.startswith(h) for v,h in zip(values,repeated)):
                            raw=[f+v for f,v in zip(found,values)]
                            if not all(e.startswith(v) for e,v in zip(expected,raw)):
                                values=[v[len(h):] for v,h in zip(values,repeated)]
                            break
                found=[f+v for f,v in zip(found,values)]
                if found==expected and _rows_match(parts,table):
                    check={'status':'pass','pages':[grid.page,current.page],'columns':len(found)}
                    cursor=end+1
                    break
                if not all(e.startswith(v) for e,v in zip(expected,found)):break
            if check['status']=='pass':break
            check={'status':'needs_review','reason':'Printed row or column assignments could not be confirmed.',
                   'first_page':grid.page}
        checks.append(check)
    return checks
