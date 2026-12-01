import copy
import unittest
from pydantic import ValidationError
from zero_doc.drafting import check_draft, report_draft_risks


class DraftTableTests(unittest.TestCase):
    def draft(self):
        return {'document_type':'notice','title':'Supplies','blocks':[
            {'kind':'table','text':'Items','source_lines':[1,2], 'table':{
                'headers':['Item','Amount'], 'rows':[
                    {'cells':['Lunch','30'], 'source_lines':[1]},
                    {'cells':['Water','50'], 'source_lines':[2]}]}}]}

    def test_row_numbers_cannot_borrow_from_other_rows(self):
        draft=self.draft()
        draft['blocks'][0]['table']['rows'][0]['cells'][1]='50'
        draft['blocks'][0]['table']['rows'][1]['cells'][1]='30'
        risks=report_draft_risks('Lunch 30\nWater 50',draft)
        additions=[w for w in risks['warnings'] if w['code']=='number_without_cited_source']
        self.assertEqual([w['row_index'] for w in additions],[0,1])
        self.assertEqual(len([w for w in risks['warnings'] if w['code']=='number_missing_from_corresponding_text']),2)

    def test_invalid_table_shape_kind_and_citations_rejected(self):
        for mutate in (
            lambda b:b['table']['rows'][0]['cells'].append('extra'),
            lambda b:b.update(kind='paragraph'),
            lambda b:b['table']['rows'][0].update(source_lines=[3]),
        ):
            draft=copy.deepcopy(self.draft());mutate(draft['blocks'][0])
            with self.assertRaises(ValidationError):check_draft(draft,'Lunch 30\nWater 50')

    def test_native_table_has_editable_cells_and_repeated_header(self):
        from zero_doc.draft_tables import make_table
        block=check_draft(self.draft(),'Lunch 30\nWater 50').blocks[0]
        table=make_table(block)
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        self.assertEqual(len(table.findall('w:tr',ns)),3)
        self.assertEqual(len(table.findall('.//w:tc',ns)),6)
        self.assertIsNotNone(table.find('w:tr/w:trPr/w:tblHeader',ns))
