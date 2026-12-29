"""Executed by the staged interpreter, with no access to the build Python."""
import json
import os
from pathlib import Path
import subprocess
import sys

import olefile
import psutil
from PIL import Image
import pypdfium2
import pythoncom
import win32com.client
import win32process

from zero_doc import authoring, iris_web, webapp
from zero_doc.draft_document import write_draft
from zero_doc.package import Package


if __name__ == '__main__':
    stage = Path(sys.argv[1])
    runtime = stage / 'app/runtime'
    assert sys.flags.isolated and sys.flags.no_user_site
    assert all(Path(path).is_relative_to(runtime) for path in sys.path)
    assert not list(runtime.rglob('pymupdf*'))
    assert (stage / 'zero-doc.ico').is_file()
    assert (webapp.ASSETS / 'index.html').is_file()
    assert authoring.codex_command() == [str(runtime / 'zero_doc/bin/codex.exe')]
    home = stage / 'test-account'
    home.mkdir()
    env = dict(os.environ, CODEX_HOME=str(home))
    for key in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'CODEX_ACCESS_TOKEN', 'CODEX_THREAD_ID'):
        env.pop(key, None)
    result = subprocess.run([*authoring.codex_command(), '--version'], env=env,
                            capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW,
                            check=True, text=True)
    assert result.stdout.strip() == 'codex-cli ' + sys.argv[2]
    sample = json.loads((webapp.ASSETS.parent / 'assets/example_notice.json').read_text(encoding='utf-8'))
    for form in ('school_notice', 'public_report', 'official_letter'):
        path = stage / f'{form}.docx'
        write_draft(sample['source'], sample['draft'], path, form=form)
        assert Package(path).inspect()['nodes']
    from zero_doc.pdf_reader import open_pdf
    with open_pdf(Path(__file__).resolve().parents[2] / 'docs/demo/spring-field-trip.pdf') as pdf:
        assert len(pdf) == 1
        for page in pdf:
            assert '올림픽공원' in page.get_text()
            page.save_png(stage / 'demo.png')
    with Image.open(stage / 'demo.png') as preview:
        preview.verify()
    print('Verified isolated Python, native dependencies, built-in forms and DOCX output.')
