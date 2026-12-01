"""PDF/image production with honest page signals, not a layout proof."""
from ..services import ZeroDocError


def inspect_pdf(path, directory):
    try:
        import pymupdf
    except ImportError:
        raise ZeroDocError('render_dependency_missing','Install zero-doc[render] for PDF analysis.',3)
    try:
        # Failed file-backed opens can retain a Windows handle until GC.
        # A bounded in-memory stream keeps rollback independent of library cleanup.
        if path.stat().st_size > 128 * 1024 * 1024:
            raise ValueError('PDF exceeds analysis size limit')
        with pymupdf.open(stream=path.read_bytes(), filetype='pdf') as doc:
            if not doc.is_pdf or doc.is_encrypted or not 1 <= len(doc) <= 200:
                raise ValueError('Unsupported PDF')
            images, signals = [], []
            for i,page in enumerate(doc):
                text = page.get_text().strip()
                from ..layout_review import page_geometry,table_border_crossings
                outside=page_geometry(page)
                signals.append({'page':i+1,'text_characters':len(text),
                                'outside_page_glyphs':outside,
                                'table_border_crossings':table_border_crossings(page),
                                'empty_text':'warning' if not text else 'pass',
                                'note':'An empty text layer can also mean an image-only or drawing-only page.' if not text else ''})
                name = f'page-{i+1:03d}.png'
                page.get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).save(directory/name)
                images.append(name)
            return {'pages':len(doc),'images':images,'page_signals':signals}
    except ZeroDocError: raise
    except Exception:
        raise ZeroDocError('invalid_rendered_pdf','Renderer did not produce a valid supported PDF.',4)
