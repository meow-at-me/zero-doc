import json
from pathlib import Path
import unittest
from zero_doc.cli import build_parser, inspect_selection

class InspectCostTests(unittest.TestCase):
    def test_summary_has_no_body_and_compact_preserves_text(self):
        source=Path(__file__).resolve().parents[1]/'examples/school_event/original.docx'
        def read(*options):
            return inspect_selection(build_parser().parse_args(['inspect',str(source),*options]))
        full=read();compact=read('--compact');summary=read('--summary')
        self.assertNotIn('nodes',summary)
        self.assertEqual([n['text'] for n in full['nodes']],[n['text'] for n in compact['nodes']])
        self.assertLess(len(json.dumps(compact)),len(json.dumps(full)))
        self.assertEqual(summary['total_nodes'],full['total_nodes'])
