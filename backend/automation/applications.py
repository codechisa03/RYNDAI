"""Document & application adapters (Word, Excel, PDF) using native libraries."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class ApplicationAdapters:
    """Provides high-reliability document creation/analysis without fragile UI clicks."""

    def create_word_document(self, path: str, title: str, paragraphs: list[str]) -> dict[str, Any]:
        import docx

        doc = docx.Document()
        doc.add_heading(title, level=1)
        for p in paragraphs:
            doc.add_paragraph(p)
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out))
        return {"ok": True, "path": str(out)}

    def analyze_excel(self, path: str) -> dict[str, Any]:
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        summary = {}
        for name in wb.sheetnames:
            ws = wb[name]
            summary[name] = {"rows": ws.max_row, "cols": ws.max_column}
        wb.close()
        return {"ok": True, "sheets": summary}

    def summarize_pdf(self, path: str, max_pages: int = 10) -> dict[str, Any]:
        import fitz  # pymupdf

        doc = fitz.open(path)
        pages = [doc[i].get_text() for i in range(min(len(doc), max_pages))]
        total = len(doc)
        doc.close()
        return {"ok": True, "page_count": total, "text": "\n".join(pages)}
