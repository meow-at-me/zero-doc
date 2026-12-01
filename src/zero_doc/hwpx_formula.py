"""Refresh explicitly reviewed integer addition fields in an HWPX table."""
import re
from .package import HP, ZeroDocError, inspected_text


def refresh_formulas(pkg, rules, protected):
    changed = set()
    report = []
    by_table = {}
    tag = lambda name: f'{{{HP}}}{name}'
    for key, expression in rules.items():
        if key not in pkg.nodes:
            raise ZeroDocError('target_missing','계산 셀이 없습니다.',2)
        part,p,_,_ = pkg.nodes[key]
        cell = next((x for x in p.iterancestors() if x.tag==tag('tc')),None)
        table = next((x for x in p.iterancestors() if x.tag==tag('tbl')),None)
        # Cell protection remains active. Formula results are derived exclusively
        # from the existing expression; there is no API for assigning a value.
        if cell is None or table is None or any(x in protected for x in [p,*p.iterancestors()]):
            raise ZeroDocError('protected_slot','계산 셀을 변경할 수 없습니다.',2)
        by_table.setdefault(table,{})[cell] = (key,expression,part,p)
    for table, targets in by_table.items():
        cells = {}
        for cell in table.findall(f'{tag("tr")}/{tag("tc")}'):
            addr=cell.find(tag('cellAddr'))
            cells[int(addr.get('colAddr'))+1,int(addr.get('rowAddr'))+1] = cell
        visiting=set()
        done={}
        def value(address):
            if address in done:
                return done[address]
            if address in visiting or address not in cells:
                raise ZeroDocError('invalid_formula','순환 참조 또는 지원하지 않는 셀 참조입니다.',2)
            visiting.add(address)
            cell=cells[address]
            begins=list(cell.iter(tag('fieldBegin')))
            if cell not in targets:
                content=''.join(inspected_text(t) for t in cell.iter(tag('t'))).strip()
                if begins or not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)?',content):
                    raise ZeroDocError('invalid_formula','참조 셀에 미검토 계산식 또는 숫자 외 값이 있습니다.',2)
                result=int(content.replace(',','') or '0')
            else:
                key,expression,part,p=targets[cell]
                if len(begins)!=1 or begins[0].get('type')!='FORMULA':
                    raise ZeroDocError('invalid_formula','단일 계산식 필드가 필요합니다.',2)
                params={x.get('name'):x for x in begins[0].iter(tag('stringParam'))}
                texts=p.findall(f'{tag("run")}/{tag("t")}')
                children=[c for run in p.findall(tag('run')) for c in run]
                end = children[2].find(tag('fieldEnd')) if len(children)==4 else None
                if (len(texts)!=2 or end is None or children!=[begins[0].getparent(),texts[0],end.getparent(),texts[1]]
                        or end.get('beginIDRef')!=begins[0].get('id')):
                    raise ZeroDocError('invalid_formula','계산 결과 표시 영역을 식별할 수 없습니다.',2)
                if (params.get('Formula') is None or params['Formula'].text!=expression or 'LastResult' not in params
                        or params.get('ResultFormat') is None or params['ResultFormat'].text!='%g,'
                        or len(texts)!=2 or len(texts[0]) or inspected_text(texts[1]).strip()):
                    raise ZeroDocError('invalid_formula','계산식 또는 표시 형식이 검토본과 다릅니다.',2)
                expr=expression.upper()
                interval=re.fullmatch(r'=SUM\(([A-Z])\?:([A-Z])\?\)',expr)
                if interval and interval[1]<=interval[2]:
                    references=[(c,address[1]) for c in range(ord(interval[1])-64,ord(interval[2])-63)]
                elif re.fullmatch(r'=[A-Z][1-9][0-9]*(?:\+[A-Z][1-9][0-9]*)*',expr):
                    references=[(ord(token[0])-64,int(token[1:])) for token in expr[1:].split('+')]
                else:
                    raise ZeroDocError('unsupported_formula','이 계산식은 재계산을 지원하지 않습니다.',3)
                result=sum(value(ref) for ref in references)
                texts[0].text=f'{result:,}'
                params['LastResult'].text=str(result)
                for cache in p.findall(tag('linesegarray')):
                    p.remove(cache)
                changed.add(part)
                report.append({'node_id':key,'formula':expression,'value':result})
            done[address]=result
            visiting.remove(address)
            return result
        for address,cell in cells.items():
            if cell in targets:
                value(address)
    return changed,report
