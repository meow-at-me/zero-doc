import tempfile
from pathlib import Path
import unittest
from zero_doc.drafting import DocumentDraft
from zero_doc.output_checks import check_pdf

class OutputChecksTests(unittest.TestCase):
    def test_amount_must_land_in_the_correct_printed_row(self):
        import pymupdf
        draft = DocumentDraft.model_validate({'document_type':'Report','title':'Budget','blocks':[
            {'kind':'table','text':'Costs','source_lines':[1],'table':{'headers':['Item','Amount'],
             'rows':[{'cells':['Tuition','600'],'source_lines':[1]},
                     {'cells':['Materials',''],'source_lines':[1]}]}}]})
        for ruled, shifted, status in [(True,False,'pass'),(True,True,'warning'),(False,True,'warning')]:
            with self.subTest(ruled=ruled, shifted=shifted), tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/'budget.pdf'
                with pymupdf.open() as pdf:
                    page = pdf.new_page(width=350,height=220)
                    page.insert_text((25,20),'Budget')
                    page.insert_text((25,36),'Costs')
                    if ruled:
                        for x in (10,20,160,310,320):
                            page.draw_line((x,50),(x,170))
                        for y in (50,90,130,170):
                            page.draw_line((20,y),(310,y))
                    for y,label in zip((75,115,155),('Item','Tuition','Materials')):
                        page.insert_text((30,y),label)
                    page.insert_text((175,75),'Amount')
                    page.insert_text((175,155 if shifted else 115),'600')
                    pdf.save(path)
                result = check_pdf(path,draft)
                self.assertEqual(result['missing_text'],[])
                self.assertEqual(result['status'],status)

    def test_column_checks_preserve_order_and_multiplicity_across_pages(self):
        import pymupdf
        from zero_doc.drafting import DraftTable
        from zero_doc.printed_tables import inspect_tables
        from zero_doc.layout_review import table_border_crossings
        from zero_doc.pdf_reader import open_pdf
        table=DraftTable.model_validate({'headers':['first','second'],'rows':[
            {'cells':['X X','Y Y'],'source_lines':[1]}]})
        for second_page,expected in [(['X','Y'],'pass'),(['Y','X'],'needs_review'),(['','Y'],'needs_review')]:
            with self.subTest(second_page=second_page), pymupdf.open() as pdf:
                for values in (['X','Y'],second_page):
                    p=pdf.new_page(width=200,height=150)
                    for x in (20,100,180):
                        p.draw_rect((x,20,x+0.5,100),color=None,fill=(0,0,0))
                    for y in (20,60,100):
                        p.draw_rect((20,y,180,y+0.5),color=None,fill=(0,0,0))
                    for x,label,value in zip((25,105),table.headers,values):
                        p.insert_text((x,40),label);p.insert_text((x,80),value)
                with open_pdf(pdf.tobytes()) as pages:
                    self.assertEqual(inspect_tables(pages,[table])[0]['status'],expected)
                p.insert_text((95,90),'MMMM',fontsize=13)
                with open_pdf(pdf.tobytes()) as pages:
                    self.assertTrue(any(table_border_crossings(page) for page in pages))

    def test_detects_missing_rendered_content(self):
        import pymupdf
        draft=DocumentDraft.model_validate({'document_type':'notice','title':'Title','blocks':[{'kind':'paragraph','text':'Missing body','source_lines':[1]}]})
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.pdf'
            doc=pymupdf.open();page=doc.new_page();page.insert_text((30,30),'Title');doc.save(path);doc.close()
            result=check_pdf(path,draft)
        self.assertEqual(result['status'],'warning')
        self.assertEqual(result['missing_text'],['Missing body'])
