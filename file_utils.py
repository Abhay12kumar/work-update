"""
File text extraction helpers for .txt, .md, .docx, .xlsx, .pdf
Keep this simple on purpose -- if a file type gives you trouble, this is the file to fix.
"""
import os

MAX_CHARS_PER_FILE = 60_000  # safety cap so one huge file doesn't blow the context window


def extract_text(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext in (".txt", ".md"):
            return _read_plain(filepath)
        elif ext == ".docx":
            return _read_docx(filepath)
        elif ext == ".xlsx":
            return _read_xlsx(filepath)
        elif ext == ".pdf":
            return _read_pdf(filepath)
        else:
            return f"[Unsupported file type: {ext}]"
    except Exception as e:
        return f"[Error reading {os.path.basename(filepath)}: {e}]"


def _cap(text: str) -> str:
    if len(text) > MAX_CHARS_PER_FILE:
        return text[:MAX_CHARS_PER_FILE] + "\n\n[...truncated, file too long...]"
    return text


def _read_plain(filepath: str) -> str:
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return _cap(f.read())


def _read_docx(filepath: str) -> str:
    import docx
    doc = docx.Document(filepath)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    # also pull table content
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            if row_text.strip(" |"):
                parts.append(row_text)
    return _cap("\n".join(parts))


def _read_xlsx(filepath: str) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(filepath, data_only=True)
    parts = []
    for sheet in wb.worksheets:
        parts.append(f"--- Sheet: {sheet.title} ---")
        for row in sheet.iter_rows(values_only=True):
            if any(cell is not None for cell in row):
                row_text = " | ".join("" if c is None else str(c) for c in row)
                parts.append(row_text)
    return _cap("\n".join(parts))


def _read_pdf(filepath: str) -> str:
    from pypdf import PdfReader
    reader = PdfReader(filepath)
    parts = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if text.strip():
            parts.append(f"--- Page {i + 1} ---\n{text}")
    return _cap("\n".join(parts))
