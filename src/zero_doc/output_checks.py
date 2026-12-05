"""Check printed text coverage, page bounds and table cell assignments."""

def check_pdf(path,draft):
    import pymupdf
    expected=[draft.title]
    tables=[block.table for block in draft.blocks if block.table]
    expected.extend(block.text for block in draft.blocks)
    with pymupdf.open(path) as pdf:
        from .layout_review import missing_content
        from .printed_tables import inspect_tables
        table_checks=inspect_tables(pdf,tables)
        for table,check in zip(tables,table_checks):
            if check['status']!='pass':
                expected.extend(table.headers)
                expected.extend(cell for row in table.rows for cell in row.cells)
        missing=missing_content(pdf,expected)
        pages=len(pdf)
        empty_pages=[i+1 for i,p in enumerate(pdf) if not p.get_text().strip() and not p.get_images()]
        outside=[]
        for i,page in enumerate(pdf):
            for block in page.get_text('blocks'):
                if not (page.rect+pymupdf.Rect(-2,-2,2,2)).contains(pymupdf.Rect(block[:4])):outside.append(i+1)
    uncertain=any(check['status']!='pass' for check in table_checks)
    return {'status':'warning' if missing or empty_pages or outside or uncertain else 'pass','pages':pages,'missing_text':missing,
            'table_columns':table_checks,
            'empty_pages':empty_pages,'out_of_page_text':sorted(set(outside)),
            'scope':'PDF text coverage, page bounds and ruled table cells. Layout requires visual review.'}
