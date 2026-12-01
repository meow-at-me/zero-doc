"""Package the rendered examples in a portable HTML reader and an editable archive."""

import base64
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'output' / 'public-work-examples'


def encoded(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')


def build_gallery():
    documents = []
    sources = []
    for key in range(1, 15):
        folder = OUT / f'{key:02}'
        meta = json.loads((folder / 'document.json').read_text(encoding='utf-8'))
        pdf, editable = (folder / meta[field] for field in ('pdf', 'editable'))
        documents.append(
            {
                'id': meta['id'],
                'category': meta['category'],
                'title': meta['title'],
                'extension': editable.suffix[1:].upper(),
                'pdf': encoded(pdf),
                'native': encoded(editable),
                'images': [encoded(folder / p) for p in meta['pages']],
            }
        )
        sources.extend((path, f"{meta['category']}/{path.name}") for path in (pdf, editable))
    template = (HERE / 'municipal_gallery.html').read_text(encoding='utf-8')
    data = json.dumps(documents, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    html = OUT / 'index.html'
    html.write_text(template.replace('__DOCUMENTS__', data), encoding='utf-8')
    archive = OUT.with_suffix('.zip')
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as bundle:
        bundle.write(html, 'index.html')
        for path, name in sources:
            bundle.write(path, name)
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
    print(f'{len(documents)} documents, {sum(len(d["images"]) for d in documents)} pages')


if __name__ == '__main__':
    build_gallery()
