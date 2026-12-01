"""Offline audit probes. Reproduces gaps without calling models or Office."""
import json
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

from zero_doc.authoring_pipeline import run_authoring_pipeline
from zero_doc.drafting import report_draft_risks
from zero_doc.draft_document import write_draft
from zero_doc.package import Package
from zero_doc.webapp import create_server


def main():
    results = {}
    draft = {'document_type': 'notice', 'title': 'Notice', 'blocks': [
        {'kind': 'paragraph', 'text': '30 people', 'source_lines': [1]}]}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        event = threading.Event()

        def progress(stages):
            if stages[-1]['name'] == '문서 구조 검사' and stages[-1]['status'] == 'pass':
                event.set()

        report = run_authoring_pipeline(
            '30 people', root / 'cancelled', edited_draft=draft,
            output_format='docx', render=False, form='notice',
            cancel_event=event, progress=progress)
        results['cancel_after_final_stage'] = {
            'cancel_requested': event.is_set(),
            'published': (root / 'cancelled/result.docx').exists(),
            'status': report['status']}
        results['invented_title'] = report_draft_risks(
            '30 people', {**draft, 'title': '900 people approved'})
        source = '동의서 제출은 필요하지 않습니다.'
        notice = {'document_type': '가정통신문', 'title': '행사 안내', 'blocks': [
            {'kind': 'paragraph', 'text': source, 'source_lines': [1]}]}
        write_draft(source, notice, root / 'notice.docx', form='school_notice')
        texts = '\n'.join(n['text'] for n in Package(root / 'notice.docx').inspect()['nodes'])
        results['negated_consent'] = {
            'response_form_created': '회 신 란' in texts,
            'consent_choices_created': '□ 동의' in texts}
        history = root / 'history'
        bad = history / 'authored_bad'
        bad.mkdir(parents=True)
        (bad / 'report.json').write_text('{', encoding='utf-8')
        try:
            server = create_server(workspace=history)
            server.server_close()
            results['corrupt_history'] = 'started'
        except Exception as exc:
            results['corrupt_history'] = type(exc).__name__

        def fake_render(src, out, *args):
            out.mkdir()
            (out / 'document.pdf').write_bytes(b'placeholder')
            return {'status': 'needs_review'}

        with patch('zero_doc.renderers.service.render_document', side_effect=fake_render), \
                patch('zero_doc.output_checks.check_pdf', side_effect=RuntimeError('PDF audit failure')):
            try:
                run_authoring_pipeline('30 people', root / 'audit_failure', edited_draft=draft,
                                       output_format='docx', render=True, form='notice')
            except Exception as exc:
                results['pdf_audit_failure'] = {
                    'error': type(exc).__name__,
                    'docx_retained': (root / 'audit_failure/result.docx').exists()}
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
