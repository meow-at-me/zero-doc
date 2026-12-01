"""Live end-to-end school notice acceptance with a supplied figure."""
from pathlib import Path
import runpy
import tempfile
import pymupdf

root=Path(__file__).resolve().parents[1]
script=(root/'tests/browser_public_form.py').read_text(encoding='utf-8')
script=script.replace("acceptance-browser'","acceptance-pipeline-r1'")
script=script.replace('short_report.txt','parent_notice.txt').replace("select_option('official')","select_option('parent_notice')").replace("'public_report'","'school_notice'")
script=script.replace("expect(page.locator('#draft-preview')).to_contain_text('등록번호')","expect(page.locator('#draft-preview table')).to_be_visible()")
with tempfile.TemporaryDirectory() as folder:
    image=Path(folder)/'sample.png'
    doc=pymupdf.open();page=doc.new_page(width=400,height=80)
    page.insert_text((30,45),'SAMPLE ATTACHMENT - QA ONLY',fontsize=18)
    page.get_pixmap().save(image);doc.close()
    script=script.replace("        page.locator('#quick-create').click()",f"        page.locator('#figure-image').set_input_files({str(image)!r})\n        page.locator('#quick-create').click()")
    exec(compile(script,str(root/'tests/browser_public_form.py'),'exec'),{'__file__':str(root/'tests/browser_public_form.py'),'__name__':'__main__'})
