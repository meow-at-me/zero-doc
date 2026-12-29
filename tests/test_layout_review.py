import tempfile
from pathlib import Path
import unittest
import pymupdf
from lxml import etree as E
from zero_doc.draft_tables import make_table, q, section_box
from zero_doc.drafting import DraftBlock
from zero_doc.layout_review import compare_layout, page_geometry, table_border_crossings
from zero_doc.pdf_reader import open_pdf


class FlowTests(unittest.TestCase):
    def test_oversized_multiline_header_repeats_only_complete_short_labels(self):
        headers=['First\n'+'설명\n'*75,'Second']
        block=DraftBlock.model_validate({'kind':'table','text':'example','source_lines':[1],
              'table':{'headers':headers,'rows':[{'cells':['a','b'],'source_lines':[1]}]}})
        table=make_table(block,width=5000,body_height=4000)
        rows=table.findall(q('tr'))
        self.assertEqual(len(list(table.iter(q('tblHeader')))),1)
        self.assertEqual([next(cell.iter(q('t'))).text for cell in rows[0].findall(q('tc'))],['First','Second'])
        self.assertEqual(sum((t.text or '').count('설명') for t in table.iter(q('t'))),75)
        self.assertGreater(len(rows),3)

    def test_oversized_header_without_short_name_never_repeats_a_partial_name(self):
        block=DraftBlock.model_validate({'kind':'table','text':'example','source_lines':[1],
              'table':{'headers':['한글'*400,'Second'],'rows':[{'cells':['a','b'],'source_lines':[1]}]}})
        table=make_table(block,width=5000,body_height=4000)
        self.assertFalse(list(table.iter(q('tblHeader'))))
        self.assertIn('한글'*400,''.join(t.text or '' for row in table.findall(q('tr')) for t in row.find(q('tc')).iter(q('t'))))

    def test_newlines_in_narrow_cells_may_split_across_pages(self):
        block=DraftBlock.model_validate({'kind':'table','text':'table','source_lines':[1],
            'table':{'headers':['item','note'],'rows':[{'cells':['x','가\n'*70],'source_lines':[1]}]}})
        table=make_table(block,width=4000,body_height=4000)
        rows=table.findall(q('tr'))[1:]
        self.assertGreater(len(rows),1)
        self.assertFalse(any(list(row.iter(q('keepNext'))) for row in rows))
        self.assertEqual(sum(len(t.text or '') for row in rows for t in row.findall(q('tc'))[1].iter(q('t'))),70)
        self.assertEqual(len(list(table.iter(q('tblHeader')))),1)

    def test_width_accounts_for_columns_and_gutter(self):
        s=E.Element(q('sectPr'))
        E.SubElement(s,q('pgSz'),{q('w'):'12000',q('h'):'16000'})
        E.SubElement(s,q('pgMar'),{q('left'):'1000',q('right'):'1000',q('gutter'):'200'})
        E.SubElement(s,q('cols'),{q('num'):'2',q('space'):'600'})
        self.assertEqual(section_box(s)[0],4600)

    def test_crop_and_table_edge_use_glyph_geometry(self):
        with pymupdf.open() as doc:
            p=doc.new_page(width=200,height=180)
            p.draw_rect(pymupdf.Rect(20,20,120,60))
            p.insert_text((30,42),'safe',fontsize=12)
            with open_pdf(doc.tobytes()) as pages:
                for page in pages:
                    self.assertFalse(table_border_crossings(page))
                    self.assertFalse(page_geometry(page))
            p.insert_text((100,42),'AAAAA',fontsize=12)
            p.insert_text((189,90),'outside',fontsize=14)
            with open_pdf(doc.tobytes()) as pages:
                for page in pages:
                    self.assertTrue(table_border_crossings(page))
                    self.assertTrue(page_geometry(page))

    def test_new_page_break_distinct_from_section_moving_intact(self):
        with tempfile.TemporaryDirectory() as t:
            def save(name,pages):
                path=Path(t)/name
                with pymupdf.open() as d:
                    for lines in pages:
                        p=d.new_page()
                        for i,line in enumerate(lines):p.insert_text((60,50+i*20),line)
                    d.save(path)
                return path
            base=save('base.pdf',[['Section heading','First requirement','Last requirement']])
            moved=save('moved.pdf',[['Extra content'],['Section heading','First requirement','Last requirement']])
            broken=save('split.pdf',[['Section heading'],['First requirement','Last requirement']])
            self.assertFalse(compare_layout(base,moved)['new_breaks'])
            self.assertTrue(compare_layout(base,broken)['new_breaks'])
