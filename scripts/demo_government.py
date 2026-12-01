"""Local-only government reference demo. External documents are never bundled."""
from pathlib import Path
import json
from docx import Document
from zero_doc.services import Package, sha
from zero_doc.templates import fill_template, validate_template
from zero_doc.hwpx_templates import simple_slot, leaf_texts

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'examples/government_form'
REF = ROOT / 'references/downloads/mss_market_plan.hwpx'


def save_json(name, value):
    (D/name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    D.mkdir(exist_ok=True)
    pkg = Package(REF)
    # Fictitious applicant data. The two government guidance pages stay unchanged.
    values = {
        'p-0100': ['가상상생연구소(테스트)'],
        'p-0102': ['가상대표'],
        'p-0104': ['경기도 가상시 예시로 10 (가상 주소)'],
        'p-0107': ['가상담당 / 연구원'],
        'p-0110': ['연락처 미정 / demo@example.invalid'],
        'p-0113': ['시장 홍보물 디자인 교육'],
        'p-0121': ['☑ 특화프로그램 : ', '시장 상인 대상 홍보물 제작 교육 2회'],
        'p-0123': ['☑ 전통시장 가는 날 운영 : 연', ' 4회', ''],
        'p-0124': ['☑ 전통시장 물품 구매 : 연', ' 1,000,000원'],
        'p-0125': ['□ 기타 : ', '해당 없음'],
        'p-0127': ['• (매칭 희망시장 개수) ', '1개'],
        'p-0129': ['• (1순위) ', '수원시 소재 시장', '  • (2순위) ', '해당 없음'],
        'p-0130': ['• (3순위) ', '해당 없음', '  • (4순위) ', '해당 없음', ''],
        'p-0137': ['', '2025 년 2 월 10 일 (가상 작성일)'],
        'p-0139': ['기 업 명 : 가상상생연구소(테스트)'],
        'p-0140': ['대표이사 : 가상대표 (테스트용·미서명)'],
    }
    for name in ('application', 'plan_roundtrip'):
        source = Document()
        slots = []
        for key, (_, p, _, _) in pkg.nodes.items():
            if name == 'application':
                if key not in values: continue
                segments = values[key]
            else:
                if int(key[2:]) >= 92 or not simple_slot(p): continue
                segments = [t.text or '' for t in leaf_texts(p, pkg.ns)]
                if not ''.join(segments).strip(): continue
            source.add_paragraph(''.join(segments))
            slots.append({'target_id': key, 'expected_text': ''.join(t.text or '' for t in leaf_texts(p, pkg.ns)),
                          'source_node_ids': [f'p-{len(slots)+1:04d}'], 'run_texts': segments})
        src = D/f'{name}_source.docx'
        source.save(src)
        plan = {'schema_version': '1', 'source_sha256': sha(src), 'template_sha256': sha(REF),
                'slots': slots, 'protected_node_ids': ['p-0001'] if name == 'application' else []}
        save_json(f'{name}_plan.json', plan)
        save_json(f'{name}_dry_run.json', fill_template(src, REF, plan, dry_run=True))
        out = D/f'{name}_result.hwpx'
        if out.exists(): raise RuntimeError(f'Remove or move prior generated output explicitly: {out}')
        fill_template(src, REF, plan, out)
        save_json(f'{name}_validation.json', validate_template(src, REF, plan, out))
        print(name, len(slots), 'mapped paragraphs')


if __name__ == '__main__': main()
