"""Apply a reviewed, explicit spacer-removal plan to the grant sample."""
import json
from pathlib import Path
from zero_doc.services import Package
from zero_doc.templates import fill_template, validate_template
from zero_doc.hwpx_templates import leaf_texts

root = Path(__file__).resolve().parents[1]
d = root/'examples/grant_application'
ref = root/'references/downloads/mss_startup_application.hwpx'
pkg = Package(ref)
plan = json.loads((d/'plan.json').read_text(encoding='utf-8'))
# Keep spacing before subheadings; remove excess blank lines in overflowing blocks.
ids = [188,190,192,193,194,195,202,204,206,208,209,211,212,
       220,222,232,234,236,237,260,388,397,399,401,408]
plan['hwpx_layout'] = [
    {'op':'remove_empty_paragraph', 'target_id':f'p-{i:04d}',
     'expected_text': ''.join(t.text or '' for t in leaf_texts(pkg.nodes[f'p-{i:04d}'][1],pkg.ns))}
    for i in ids]
(d/'layout_final_plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
fill_template(d/'source.docx',ref,plan,d/'layout_final.hwpx')
report = validate_template(d/'source.docx',ref,plan,d/'layout_final.hwpx')
(d/'layout_final_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('Removed',len(ids),'explicitly reviewed empty paragraphs')
