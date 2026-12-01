"""An offline page viewer for a completed renderer output directory."""
from html import escape
from pathlib import Path


def create_viewer(directory, document, rendering, layout_review=None):
    directory = Path(directory)
    images = rendering['artifacts']['images']
    if not images or len(images)!=rendering['pages']:
        raise ValueError('Renderer page inventory mismatch')
    pages = []
    for i, name in enumerate(images,1):
        if Path(name).name!=name or not (directory/'preview'/name).is_file():
            raise ValueError('Missing preview page')
        pages.append(f'<img src="preview/{escape(name,quote=True)}" alt="{i}쪽" loading="lazy">')
    note=''
    if layout_review and layout_review.get('status') in ('warning','failed'):
        note=' · 입력 내용 출력 누락' if layout_review['status']=='failed' else ' · 쪽 나눔·경계 확인 필요'
        if layout_review.get('original_pdf'):
            note+='<a href="layout-original.pdf">비교할 원본 PDF</a>'
    markup = ('<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
              '<title>문서 출력 미리보기</title><style>body{margin:0;background:#e9ebed;font:16px system-ui}'
              'header{position:sticky;top:0;background:#fff;padding:1rem;box-shadow:0 1px 4px #aaa}'
              'img{display:block;width:min(96%,900px);margin:1rem auto;box-shadow:0 1px 5px #aaa}'
              'a{margin-left:1rem}</style><header>검토용 출력물 · '+str(len(images))+'쪽'
              '<a href="preview/document.pdf">PDF</a><a download href="'+escape(document.name,quote=True)+'">원본 형식 다운로드</a>'
              +note+'</header><main>'+''.join(pages)+'</main></html>')
    (directory/'index.html').write_text(markup,encoding='utf-8')
