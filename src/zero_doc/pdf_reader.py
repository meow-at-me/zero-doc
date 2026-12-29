"""PDFium access for previews, text coverage and printed table checks."""
import ctypes
from functools import cached_property
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import threading
from contextlib import contextmanager

import pypdfium2 as pdfium
from pypdfium2 import raw


# PDFium cannot be called concurrently, even for different documents.
_lock = threading.RLock()


@contextmanager
def open_pdf(source):
    if not isinstance(source, bytes):
        path = Path(source)
        if path.stat().st_size > 128 * 1024 * 1024:
            raise ValueError('PDF exceeds analysis size limit')
        source = path.read_bytes()
    with _lock, pdfium.PdfDocument(source) as document:
        if raw.FPDF_GetSecurityHandlerRevision(document) != -1:
            raise ValueError('Encrypted PDF')
        yield Document(document)


class Document:
    def __init__(self, document):
        self.document = document

    def __len__(self):
        return len(self.document)

    def __iter__(self):
        for index in range(len(self)):
            page = self.document[index]
            try:
                yield Page(page, index)
            finally:
                page.close()


class Page:
    def __init__(self, page, index):
        self.page = page
        self.number = index
        self.left, bottom, right, self.top = page.get_bbox()
        self.width, self.height = right - self.left, self.top - bottom

    @cached_property
    def textpage(self):
        return self.page.get_textpage()

    def get_text(self):
        return self.textpage.get_text_bounded().replace('\r\n', '\n')

    def has_images(self):
        return next(self.page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE]), None) is not None

    @cached_property
    def glyphs(self):
        """Individual character boxes use a top-left origin relative to the crop."""
        text = self.textpage
        result = []
        for i in range(text.count_chars()):
            code = raw.FPDFText_GetUnicode(text, i)
            if not code or code > 0x10ffff or chr(code).isspace():
                continue
            obj = raw.FPDFText_GetTextObject(text, i)
            if obj and raw.FPDFTextObj_GetTextRenderMode(obj) == raw.FPDF_TEXTRENDERMODE_INVISIBLE:
                continue
            x, bottom, right, top = text.get_charbox(i)
            result.append((x-self.left, self.top-top, right-self.left, self.top-bottom, chr(code)))
        return result

    def rule_segments(self):
        """Return stroked edges and the centre lines of thin filled rectangles."""
        for obj in self.page.get_objects(filter=[raw.FPDF_PAGEOBJ_PATH]):
            fill, stroke = ctypes.c_int(), ctypes.c_int()
            if not raw.FPDFPath_GetDrawMode(obj, fill, stroke):
                continue
            matrix = obj.get_matrix()
            parent = obj.container
            while parent is not None:
                matrix = matrix.multiply(parent.get_matrix())
                parent = parent.container
            points = []
            for i in range(raw.FPDFPath_CountSegments(obj)):
                segment = raw.FPDFPath_GetPathSegment(obj, i)
                x, y = ctypes.c_float(), ctypes.c_float()
                if not raw.FPDFPathSegment_GetPoint(segment, x, y):
                    break
                kind = raw.FPDFPathSegment_GetType(segment)
                a, b = matrix.on_point(x.value, y.value)
                point = (a-self.left, self.top-b)
                if kind == raw.FPDF_SEGMENT_MOVETO:
                    points = []
                if points and stroke.value and kind == raw.FPDF_SEGMENT_LINETO:
                    yield *points[-1], *point
                points.append(point)
                if raw.FPDFPathSegment_GetClose(segment):
                    if stroke.value:
                        yield *points[-1], *points[0]
                    elif fill.value and len(points) in (4, 5):
                        xs, ys = zip(*points)
                        left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
                        if 0 < right-left <= 1.5:
                            mid = (left+right)/2
                            yield mid, top, mid, bottom
                        if 0 < bottom-top <= 1.5:
                            mid = (top+bottom)/2
                            yield left, mid, right, mid
                    points = []

    def save_png(self, output, scale=1.3):
        if not 0 < self.width*self.height*scale**2 <= 40_000_000:
            raise ValueError('Unsupported PDF page dimensions')
        bitmap = self.page.render(scale=scale)
        try:
            with bitmap.to_pil() as image:
                image.save(output, format='PNG')
        finally:
            bitmap.close()

    def ocr_text(self):
        # Optional local OCR only. No PDF contents are placed on a command line.
        command = shutil.which('tesseract.exe' if os.name == 'nt' else 'tesseract')
        if not command:
            return ''
        image = BytesIO()
        self.save_png(image, scale=3)
        try:
            result = subprocess.run([command, 'stdin', 'stdout', '-l', 'kor+eng'],
                input=image.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError):
            return ''
        return result.stdout.decode('utf-8', 'replace') if result.returncode == 0 else ''
