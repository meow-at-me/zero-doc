"""Run under an external timeout. Uses only the dedicated Hancom instance."""
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from lxml import etree as E
import win32com.client
import pymupdf

root = Path(__file__).resolve().parents[1]
d = root/'examples/government_form'
temp = Path(tempfile.mkdtemp(prefix='zero_doc_hwp_'))
hwp = win32com.client.DispatchEx('HWPFrame.HwpObject')
report = {'renderer': 'Hancom Hwp automation', 'files': {}}
try:
    report['version'] = str(hwp.Version)
    hwp.XHwpWindows.Item(0).Visible = False
    for name, src in {
        'reference': root/'references/downloads/mss_market_plan.hwpx',
        'application_result': d/'application_result.hwpx',
        'plan_roundtrip_result': d/'plan_roundtrip_result.hwpx',
    }.items():
        target = temp/f'{name}.hwpx'
        # Normalize only the disposable rendering copy, never the delivered HWPX.
        with zipfile.ZipFile(src) as original, zipfile.ZipFile(target, 'w') as copy:
            for info in original.infolist():
                data = original.read(info)
                if info.filename == 'settings.xml':
                    settings = E.fromstring(data)
                    for item in settings.iter():
                        if item.get('name') == 'PrintMethod': item.text = '0'
                    data = E.tostring(settings, encoding='UTF-8', xml_declaration=True)
                copy.writestr(info, data)
        print('Opening', name, flush=True)
        if not hwp.Open(str(target), 'HWPX', ''): raise RuntimeError('Hancom open failed')
        pdf = temp/f'{name}.pdf'
        if not hwp.SaveAs(str(pdf), 'PDF', ''): raise RuntimeError('Hancom PDF save failed')
        shutil.copy2(pdf, d/pdf.name)
        doc = pymupdf.open(pdf)
        for i, page in enumerate(doc):
            page.get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3)).save(d/f'{name}-{i+1}.png')
        report['files'][name] = {'pages': len(doc), 'application_reopen': 'pass', 'render_copy_print_method': 0}
        print(name, len(doc), flush=True)
finally:
    hwp.Quit()
    (d/'render_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
