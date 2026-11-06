"""Fill explicit template slots, preserving template package and formatting."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import zipfile
from typing import Literal
from lxml import etree as E
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .services import Package, KdocError, sha, W

class Slot(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    target_id: str
    expected_text: str
    source_node_ids: list[str] = Field(min_length=1)
    run_texts: list[str] | None = None

class TableLayout(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    table_index: int = Field(ge=0)
    op: Literal['inline_table']
    row_min_heights_twips: dict[int, int] = Field(default_factory=dict)
    page_break_before: bool = False

    @field_validator('row_min_heights_twips', mode='before')
    @classmethod
    def json_row_keys(cls, value):
        if not isinstance(value,dict): return value
        return {int(k) if isinstance(k,str) and k.isascii() and k.isdigit() else k:v for k,v in value.items()}


class EmptyParagraphRemoval(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    op: Literal['remove_empty_paragraph']
    target_id: str
    expected_text: str


class TemplatePlan(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal['1']
    source_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    template_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    protected_node_ids: list[str] = Field(default_factory=list)
    table_layout: list[TableLayout] = Field(default_factory=list)
    required_node_ids: list[str] = Field(default_factory=list)
    slots: list[Slot]
    hwpx_layout: list[EmptyParagraphRemoval] = Field(default_factory=list)

def text_of(node):
    return ''.join(t.text or '' for t in node[2])

def plain(p, ns):
    # Properties may be rich; content must be plain text, never fields/links/objects.
    run = 'r' if ns == W else 'run'
    for child in p:
        if child.tag == '{'+ns+'}pPr': continue
        if child.tag != '{'+ns+'}'+run: return False
        if any(c.tag not in ('{'+ns+'}rPr','{'+ns+'}t') or (c.tag.endswith('}t') and len(c)) for c in child): return False
    return True

def prepare(source, template, raw):
    plan = TemplatePlan.model_validate(raw)
    a,b = Package(source),Package(template)
    if b.kind == 'hwpx':
        from .hwpx_templates import prepare_hwpx
        return prepare_hwpx(a, b, plan)
    if any(slot.run_texts is not None for slot in plan.slots):
        raise KdocError('unsupported_run_mapping', 'run_texts는 HWPX 양식에만 지원합니다.', 3)
    if plan.hwpx_layout:
        raise KdocError('unsupported_layout', 'hwpx_layout requires an HWPX template.', 3)
    if a.kind != b.kind: raise KdocError('format_mismatch','원문과 양식 형식이 같아야 합니다.',3)
    if a.kind != 'docx': raise KdocError('unsupported_template','양식 입력은 현재 DOCX 지원입니다.',3)
    if a.blocked or b.blocked: raise KdocError('protected_document','제한·서명 문서는 입력할 수 없습니다.')
    if sha(source) != plan.source_sha256 or sha(template) != plan.template_sha256: raise KdocError('stale_plan','원문 또는 양식 hash 불일치')
    # Transferring nontext objects/stories without a mapping would silently lose content.
    forbidden = {'drawing','pict','object','tbl','footnoteReference','endnoteReference','hyperlink','fldChar','instrText','sdt','ins','del'}
    if any(E.QName(e).localname in forbidden for e in a.roots['word/document.xml'].iter() if isinstance(e.tag,str)):
        raise KdocError('unsupported_source','표·그림·필드 등 복합 원문은 아직 양식으로 이동할 수 없습니다.',3)
    if any(n.startswith(('word/header','word/footer','word/footnotes','word/endnotes','word/comments')) for n in a.data):
        raise KdocError('unsupported_source','머리말·꼬리말·각주·주석 이동은 미지원입니다.',3)
    if any(k not in b.nodes for k in plan.required_node_ids + plan.protected_node_ids):
        raise KdocError('target_missing','?? ?? ?? ?? ID? ????.')
    used, targets, changed = set(),set(),set()
    mappings=[]
    for slot in plan.slots:
        if slot.target_id in targets or slot.target_id in plan.protected_node_ids: raise KdocError('conflict','중복 또는 보호 슬롯')
        targets.add(slot.target_id)
        if slot.target_id not in b.nodes: raise KdocError('target_missing','양식 슬롯 없음')
        part,p,ts,_ = b.nodes[slot.target_id]
        if text_of(b.nodes[slot.target_id]) != slot.expected_text: raise KdocError('expected_text_mismatch','양식 슬롯 문구 불일치')
        if not plain(p,b.ns) or len(ts)>1 or p.find('.//{'+W+'}sectPr') is not None: raise KdocError('unsupported_slot','단일 텍스트 run 슬롯만 지원합니다.',3)
        if any(E.QName(e).localname == 'sdt' for e in p.iterancestors()): raise KdocError('protected_slot','콘텐츠 컨트롤 슬롯은 미지원입니다.',3)
        for sid in slot.source_node_ids:
            if sid in used or sid not in a.nodes: raise KdocError('source_conflict','원문 중복 또는 없는 문단')
            used.add(sid)
            if not plain(a.nodes[sid][1],a.ns): raise KdocError('unsupported_source','복합 문단 이동 미지원',3)
        parent=p.getparent(); position=parent.index(p)
        for offset,sid in enumerate(slot.source_node_ids):
            new=deepcopy(p)
            # Cloned paragraph identity must not be duplicated.
            for attr in list(new.attrib):
                if E.QName(attr).localname in ('paraId','textId'): del new.attrib[attr]
            texts=list(new.iter('{'+W+'}t'))
            if texts:
                t=texts[0]
            else:
                run=new.find('{'+W+'}r')
                if run is None:
                    run=E.SubElement(new,'{'+W+'}r')
                    props=new.find('{'+W+'}pPr/{'+W+'}rPr')
                    if props is not None: run.append(deepcopy(props))
                t=E.SubElement(run,'{'+W+'}t')
            t.text=text_of(a.nodes[sid]); t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
            parent.insert(position+offset,new)
            mappings.append({'source_node_id':sid,'template_node_id':slot.target_id,'slot_index':offset})
        parent.remove(p); changed.add(part)
    required={k for k,v in a.nodes.items() if text_of(v).strip()}
    if required-used: raise KdocError('unmapped_content','비어 있지 않은 원문 문단을 모두 매핑해야 합니다.')
    tables=list(b.roots['word/document.xml'].iter('{'+W+'}tbl'))
    for layout in plan.table_layout:
        if layout.table_index >= len(tables): raise KdocError('target_missing','? ?? ??')
        table=tables[layout.table_index]
        rows=table.findall('{'+W+'}tr')
        for index,height in layout.row_min_heights_twips.items():
            if index < 0 or index >= len(rows) or height < 240 or height > 10000: raise KdocError('invalid_layout','? ?? ?? ??',2)
            pr=rows[index].find('{'+W+'}trPr')
            if pr is None: pr=E.Element('{'+W+'}trPr'); rows[index].insert(0,pr)
            h=pr.find('{'+W+'}trHeight')
            if h is None: h=E.SubElement(pr,'{'+W+'}trHeight')
            h.set('{'+W+'}val',str(height)); h.set('{'+W+'}hRule','atLeast')
            changed.add('word/document.xml')
        if layout.page_break_before:
            if table.getparent().tag != '{'+W+'}body': raise KdocError('unsupported_layout','?? ? ??? ???',3)
            boundary=E.Element('{'+W+'}p'); run=E.SubElement(boundary,'{'+W+'}r'); br=E.SubElement(run,'{'+W+'}br'); br.set('{'+W+'}type','page'); table.addprevious(boundary)
            changed.add('word/document.xml')
        props=tables[layout.table_index].find('{'+W+'}tblPr')
        floating=props.find('{'+W+'}tblpPr') if props is not None else None
        if floating is not None:
            props.remove(floating); changed.add('word/document.xml')
    for part in changed: b.data[part]=E.tostring(b.roots[part],xml_declaration=True,encoding='UTF-8')
    report={'status':'needs_review','source_sha256':sha(source),'template_sha256':sha(template),'mappings':mappings,'checks':{'source_text_coverage':'pass','template_unchanged_parts':'pass','layout':'not_checked','application_reopen':'not_checked'},'warnings':['서식은 양식 슬롯에서 상속합니다. 원문의 강조 등 run 서식은 이동하지 않습니다.','고정 항목은 보존하며 양식 예시 문구는 명시적으로 매핑한 슬롯만 교체합니다.']}
    report['table_layout']=[o.model_dump() for o in plan.table_layout]
    report['needs_input']=[k for k in plan.required_node_ids if k not in targets and not text_of(b.nodes[k]).strip()]
    return b,report

def fill_template(source,template,plan,output=None,dry_run=False):
    b,report=prepare(source,template,plan)
    report['dry_run']=dry_run
    if dry_run: return report
    if not output or Path(output).suffix.lower() != '.' + b.kind: raise KdocError('invalid_output','새 DOCX 출력 경로가 필요합니다.',2)
    output=Path(output)
    if output.exists(): raise KdocError('output_exists','기존 파일 덮어쓰기 금지',2)
    fd,tmp=tempfile.mkstemp(suffix='.' + b.kind,dir=output.parent); os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w') as z:
            for i in b.infos: z.writestr(i,b.data[i.filename])
        reloaded=Package(tmp)
        if reloaded.data != b.data: raise KdocError('save_mismatch','저장 결과 불일치')
        os.link(tmp,output)
    finally: os.unlink(tmp)
    report['output_sha256']=sha(output)
    return report

def validate_template(source,template,plan,result):
    expected,report=prepare(source,template,plan)
    actual=Package(result)
    ok=expected.data == actual.data
    report['checks']['exact_planned_package']='pass' if ok else 'fail'
    report['status']='needs_review' if ok else 'failed'
    report['output_sha256']=sha(result)
    return report
