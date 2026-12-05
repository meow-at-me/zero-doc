"""Fill only the title/body slots in the bundled public-sector report form."""
from copy import deepcopy
from pathlib import Path
import zipfile
from lxml import etree as E
from .atomic_io import publish_file
from .draft_tables import set_text_lines
from .package import ZeroDocError

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
FORM_PATH=Path(__file__).parent/'assets/simple_draft.docx'
SOURCE_URL='https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=252189'
FORM_CHOICES=('auto','public_report','notice','school_notice','official_letter')


def form_info(selected):
    names={'public_report':'행안부 별지 제2호서식 기반 내부 보고서',
           'official_letter':'행안부 별지 제1호서식 기반 공문',
           'school_notice':'학교 가정통신문 (참고 이미지 기반)', 'notice':'일반 안내문'}
    notes={'public_report':['등록번호·등록일·결재일·공개 구분·결재자는 자동 생성하지 않으며 결재 시스템에서 입력해야 합니다.',
                            '내부 보고용 작성 사본이며 기관별 지정 서식이나 발신용 공문을 대신하지 않습니다.'],
           'school_notice':['발신 학교를 지정하려면 원문에 “발신 학교: 학교명”을 입력하세요. 본문에 행사 장소나 수신처로만 나온 학교는 머리말에서 제외합니다.',
                            '로고·문서번호·발행일·학교장 명의는 생성하지 않습니다.',
                            '종이 회신이 필요한 경우 초안의 응답 항목을 표로 표시합니다. 별도 항목이 없는 명시적인 서면 제출 요청에는 빈 회신란을 둡니다.'],
           'official_letter':['발신기관·수신·발신 명의, 시행번호·시행일, 전화번호·팩스번호·전자우편 등은 원문에 별도 항목으로 입력하면 해당 칸에 표시합니다.',
                              '서명·직인은 생성하지 않습니다. 발신 전 기관 결재 시스템에서 확인해야 합니다.']}
    return {'id':selected,'name':names[selected],
            'source_url':SOURCE_URL if selected in ('public_report','official_letter') else None,
            'notes':notes.get(selected,[])}


def fill_public_form(draft,path):
    q=lambda n:f'{{{W}}}{n}'
    with zipfile.ZipFile(FORM_PATH) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['word/document.xml']);body=root.find(q('body'))
    slots={''.join(p.itertext()):p for p in body.findall(q('p'))}
    if '{{title}}' not in slots or '{{body}}' not in slots:
        raise ZeroDocError('invalid_builtin_form','Bundled public form has invalid slots.',4)
    set_text_lines(slots['{{title}}'].find('.//'+q('t')), draft.title)
    prototype=slots['{{body}}'];index=body.index(prototype);body.remove(prototype)
    for block_index,block in enumerate(draft.blocks):
        p=deepcopy(prototype)
        set_text_lines(p.find('.//'+q('t')), block.text)
        pp=p.find(q('pPr'))
        pp.find(q('pStyle')).set(q('val'),'ZeroDocHeading' if block.kind=='heading' else 'ZeroDocBody')
        if block.kind=='bullet':
            num=E.SubElement(pp,q('numPr'))
            E.SubElement(num,q('ilvl')).set(q('val'),'0')
            E.SubElement(num,q('numId')).set(q('val'),'9001')
            E.SubElement(pp,q('keepLines'))
            # Keep compact lists together; never chain an arbitrarily long list
            # into an unbreakable page-sized unit.
            start=block_index
            while start>0 and draft.blocks[start-1].kind=='bullet':start-=1
            end=block_index+1
            while end<len(draft.blocks) and draft.blocks[end].kind=='bullet':end+=1
            if end-start<=3 and sum(len(b.text) for b in draft.blocks[start:end])<=240 and block_index<end-1:
                E.SubElement(pp,q('keepNext'))
        body.insert(index,p);index+=1
        if block.table:
            from .draft_tables import make_table,section_box
            E.SubElement(pp,q('keepNext'))
            width,height=section_box(body.find(q('sectPr')))
            body.insert(index,make_table(block,min(9000,width),body_height=height));index+=1
    parts['word/document.xml']=E.tostring(root,encoding='UTF-8',xml_declaration=True)
    def write(target):
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in parts.items():z.writestr(name,data)
    publish_file(Path(path),write)


def select_form(draft, requested='auto'):
    if requested not in FORM_CHOICES:
        raise ZeroDocError('invalid_form','기본 서식을 확인하세요.',2)
    if requested!='auto':return requested
    kind=draft.document_type.lower()
    if '통신문' in kind:return 'school_notice'
    if '공문' in kind and not any(word in kind for word in ('보고','검토','계획')):return 'official_letter'
    return 'notice' if any(word in kind for word in ('안내','notice')) else 'public_report'
