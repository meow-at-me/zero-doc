"""Read-only comparison, content-risk signals and template candidates.

Signals never certify semantic equivalence or turn guessed fixed areas into protections.
"""
from collections import Counter
from difflib import SequenceMatcher
import re
from lxml import etree as E
from .package import Package, ZeroDocError, inspected_text, W, HP


def _texts(pkg):
    return {key: ''.join(inspected_text(t) for t in node[2]) for key,node in pkg.nodes.items()}


def _correspondence(a, b):
    ak, bk = list(a), list(b)
    pairs, removed, added = [], [], []
    matcher = SequenceMatcher(a=list(a.values()), b=list(b.values()), autojunk=False)
    for tag,i,j,k,l in matcher.get_opcodes():
        if tag == 'equal':
            pairs.extend((ak[x],bk[y],'exact_text') for x,y in zip(range(i,j),range(k,l)))
        elif tag == 'replace':
            count=min(j-i,l-k)
            pairs.extend((ak[i+x],bk[k+x],'inferred_position') for x in range(count))
            removed.extend(ak[i+count:j]); added.extend(bk[k+count:l])
        elif tag == 'delete': removed.extend(ak[i:j])
        elif tag == 'insert': added.extend(bk[k:l])
    return pairs,removed,added


def compare_documents(source, result):
    a,b = Package(source),Package(result)
    at,bt = _texts(a),_texts(b)
    pairs,removed,added = _correspondence(at,bt)
    return {
        'status':'needs_review','source_sha256':a.source_sha256,'output_sha256':b.source_sha256,
        'mappings':[{'source_node_id':s,'result_node_id':t,'basis':basis} for s,t,basis in pairs],
        'changes':[{'source_node_id':s,'result_node_id':t,'before':at[s],'after':bt[t], 'basis':basis}
                   for s,t,basis in pairs if at[s] != bt[t]],
        'removed_nodes':[{'source_node_id':s,'text':at[s]} for s in removed],
        'added_nodes':[{'result_node_id':t,'text':bt[t]} for t in added],
        'changed_parts':[part for part in sorted(a.data.keys() | b.data.keys()) if a.data.get(part) != b.data.get(part)],
        'checks':{'meaning':'not_checked','layout':'not_checked'},
        'warnings':['Text alignment is inferred, may be ambiguous for repeated or moved paragraphs; supply explicit mappings for content review.'],
    }


NUMBER = re.compile(r'[-+−]?\d[\d,]*(?:\.\d+)?(?:\s*(?:%|원|만원|백만원|명|개|회|년|월|일|kg|mm))?')
DATE = re.compile(r'\d{2,4}\s*[년./-]\s*\d{1,2}\s*[월./-]\s*\d{1,2}\s*일?')
NEGATION = re.compile(r'아니|않|없|못|불가|금지|제외')
CONDITION = re.compile(r'경우|한해|조건|다만|예외|승인|만약')
MODALITY = re.compile(r'예정|완료|계획|확정|할 수|해야|권고|필수')


def review_content(source, result, mappings=None):
    a,b=Package(source),Package(result); at,bt=_texts(a),_texts(b)
    if mappings is None:
        pairs,removed,added=_correspondence(at,bt)
    else:
        pairs=[]; seen_a=set(); seen_b=set()
        for mapping in mappings:
            s,t=mapping.get('source_node_id'),mapping.get('result_node_id')
            if s not in at or t not in bt or s in seen_a or t in seen_b:
                raise ZeroDocError('invalid_mapping','Content review requires valid, one-to-one source/result node IDs.',2)
            seen_a.add(s);seen_b.add(t);pairs.append((s,t,'explicit'))
        removed=[s for s in at if s not in seen_a];added=[t for t in bt if t not in seen_b]
    risks=[]
    for s,t,basis in pairs:
        old,new=at[s],bt[t]
        if old==new: continue
        categories=['text_changed']
        for name,pattern in [('numeric_or_unit_change',NUMBER),('date_change',DATE),
                             ('negation_change',NEGATION),('certainty_or_obligation_change',MODALITY)]:
            if Counter(pattern.findall(old)) != Counter(pattern.findall(new)): categories.append(name)
        if CONDITION.search(old) or CONDITION.search(new): categories.append('condition_context_review')
        if NUMBER.search(old) and Counter(NUMBER.findall(old))==Counter(NUMBER.findall(new)):
            categories.append('numeric_association_review')
        risks.append({'source_node_id':s,'result_node_id':t,'status':'warning','categories':categories,'mapping_basis':basis})
    for s in removed:
        if at[s].strip():risks.append({'source_node_id':s,'status':'warning','categories':['unmapped_or_removed_content']})
    for t in added:
        if bt[t].strip():risks.append({'result_node_id':t,'status':'warning','categories':['unmapped_or_added_content']})
    return {'status':'needs_review','source_sha256':a.source_sha256,'output_sha256':b.source_sha256,
            'risks':risks,'checks':{'lexical_risk_scan':'warning' if risks else 'pass','meaning':'not_checked'},
            'scope':'Paragraph-local lexical signals only. Matching numbers or no warnings do not prove semantic preservation.'}


def analyze_template(path):
    p=Package(path);text=_texts(p)
    table_tag=f'{{{W}}}tbl' if p.kind=='docx' else f'{{{HP}}}tbl'
    tables=[e for root in p.roots.values() for e in root.iter(table_tag)]
    candidates=[];empty=[]
    for key,(_,node,_,_) in p.nodes.items():
        value=text[key]
        in_table=any(ancestor.tag==table_tag for ancestor in node.iterancestors())
        if in_table and not value.strip() and node.find('.//'+table_tag) is None:empty.append(key)
        reasons=[]
        if re.search(r'결재|승인란|서명|직인|날인',value):reasons.append('approval_or_signature_label')
        if in_table and value.strip() and len(value.strip())<=24:reasons.append('short_table_label')
        if re.search(r'※|작성\s*요령|작성\s*방법|삭제하고|기재하',value):reasons.append('instruction_text')
        if reasons:candidates.append({'node_id':key,'text':value,'reasons':reasons,'confirmed':False})
    styles=Counter()
    for _,node,_,_ in p.nodes.values():
        if p.kind=='hwpx': style=node.get('paraPrIDRef')
        else:
            item=node.find(f'{{{W}}}pPr/{{{W}}}pStyle');style=item.get(f'{{{W}}}val') if item is not None else None
        styles[style or '(inherited/default)']+=1
    return {'source_sha256':p.source_sha256,'format':p.kind,'paragraph_count':len(p.nodes),'table_count':len(tables),
            'paragraph_styles':dict(styles),'empty_cell_candidates':empty,'protection_candidates':candidates,
            'edit_blocked':p.blocked,'checks':{'template_semantics':'not_checked','layout':'not_checked'},
            'warnings':['Candidates are heuristic only; confirm fixed areas and required fields before making an edit plan.']}
