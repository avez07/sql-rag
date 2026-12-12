"""Export query results to Excel, PDF or CSV. Rows are streamed so large results don't fill memory."""
import csv
import os
import re
from datetime import datetime
from itertools import islice

EXPORT_DIR = os.environ.get("EXPORT_DIR", "exports")
EXPORT_MAX_ROWS = int(os.environ.get("EXPORT_MAX_ROWS", "1000000"))
PDF_MAX_ROWS = 5000          # PDFs this size are already hard to read; use Excel/CSV beyond it
EXCEL_SHEET_ROWS = 1_000_000  # Excel allows 1,048,576 rows per sheet

FORMATS = {"excel": "xlsx", "xlsx": "xlsx", "pdf": "pdf", "csv": "csv"}


def _path(fmt: str, name: str) -> str:
    os.makedirs(EXPORT_DIR, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")[:40] or "result"
    return os.path.join(EXPORT_DIR, f"{safe}_{datetime.now():%Y%m%d_%H%M%S}.{fmt}")


def export_rows(columns: list[str], rows, fmt: str, name: str = "result") -> dict:
    """Write `rows` (any iterable of lists) to a file. Returns {"path", "rows", "note"}."""
    fmt = FORMATS.get(fmt.lower())
    if fmt is None:
        raise ValueError(f"Unsupported format. Choose one of: {', '.join(sorted(set(FORMATS)))}")
    limit = PDF_MAX_ROWS if fmt == "pdf" else EXPORT_MAX_ROWS
    rows = islice(rows, limit + 1)
    path = _path(fmt, name)
    count = {"xlsx": _xlsx, "csv": _csv, "pdf": _pdf}[fmt](columns, rows, path, limit)
    note = ""
    if count > limit:
        count = limit
        note = f"Stopped at {limit:,} rows (limit for {fmt}). "
        if fmt == "pdf":
            note += "Use excel or csv for the full data."
    return {"path": os.path.abspath(path), "rows": count, "note": note}


def _xlsx(columns, rows, path, limit) -> int:
    from openpyxl import Workbook
    wb = Workbook(write_only=True)
    ws = None
    n = 0
    for n, row in enumerate(rows, 1):
        if n > limit:
            break
        if ws is None or (n - 1) % EXCEL_SHEET_ROWS == 0:
            ws = wb.create_sheet(f"Data{(n - 1) // EXCEL_SHEET_ROWS + 1}")
            ws.append(columns)
        ws.append(row)
    if ws is None:
        wb.create_sheet("Data").append(columns)
    wb.save(path)
    return n


def _csv(columns, rows, path, limit) -> int:
    n = 0
    with open(path, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig so Excel reads any language
        w = csv.writer(f)
        w.writerow(columns)
        for n, row in enumerate(rows, 1):
            if n > limit:
                break
            w.writerow(row)
    return n


def _pdf(columns, rows, path, limit) -> int:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

    font = "Helvetica"
    for candidate in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(candidate):  # a Unicode font so non-English text isn't shown as boxes
            pdfmetrics.registerFont(TTFont("ExportFont", candidate))
            font = "ExportFont"
            break

    style = getSampleStyleSheet()["BodyText"].clone("cell")
    style.fontName, style.fontSize, style.leading = font, 7, 8.5
    cell = lambda v: Paragraph("" if v is None else str(v).replace("&", "&amp;").replace("<", "&lt;"), style)

    data = [[cell(c) for c in columns]]
    n = 0
    for n, row in enumerate(rows, 1):
        if n > limit:
            break
        data.append([cell(v) for v in row])

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=20, rightMargin=20,
                      topMargin=20, bottomMargin=20).build([table])
    return n
