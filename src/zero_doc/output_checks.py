"""Check printed text coverage, page bounds and table cell assignments."""

def check_pdf(path,draft):
    from .pdf_reader import open_pdf
    expected=[draft.title]
    tables=[block.table for block in draft.blocks if block.table]
    expected.extend(block.text for block in draft.blocks)
    with open_pdf(path) as pdf:
        from .layout_review import missing_content, page_geometry
        from .printed_tables import inspect_tables
        table_checks=inspect_tables(pdf,tables)
        for table,check in zip(tables,table_checks):
            if check['status']!='pass':
                expected.extend(table.headers)
                expected.extend(cell for row in table.rows for cell in row.cells)
        missing=missing_content(pdf,expected)
        pages=len(pdf)
        empty_pages=[i+1 for i,p in enumerate(pdf) if not p.get_text().strip() and not p.has_images()]
        outside=[i+1 for i,page in enumerate(pdf) if page_geometry(page,tolerance=2)]
    uncertain=any(check['status']!='pass' for check in table_checks)
    return {'status':'warning' if missing or empty_pages or outside or uncertain else 'pass','pages':pages,'missing_text':missing,
            'table_columns':table_checks,
            'empty_pages':empty_pages,'out_of_page_text':sorted(set(outside)),
            'scope':'PDF text coverage, page bounds and ruled table cells. Layout requires visual review.'}
