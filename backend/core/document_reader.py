"""Bounded Linux worker. Reads one file on stdin and emits JSON text passages."""
import csv
import io
import json
import resource
import sys
import zipfile


def read(raw, ext, structured=False):
    f = io.BytesIO(raw)
    if ext in ("docx", "xlsx"):
        with zipfile.ZipFile(f) as z:
            if len(z.infolist()) > 1500 or sum(i.file_size for i in z.infolist()) > 16000000:
                raise ValueError()
            for i in z.infolist():
                if i.filename.lower().endswith(".xml") and b"<!DOCTYPE" in z.read(i).replace(b"\x00", b"").upper():
                    raise ValueError()
        f.seek(0)
    if ext == "pdf":
        from pypdf import PdfReader
        pdf = PdfReader(f)
        if pdf.is_encrypted or len(pdf.pages) > 150:
            raise ValueError()
        for i, page in enumerate(pdf.pages, 1):
            yield f"Page {i}", page.extract_text()
    elif ext == "docx":
        from docx import Document
        doc = Document(f)
        for i, p in enumerate(doc.paragraphs, 1):
            yield f"Paragraph {i}", p.text
        for i, table in enumerate(doc.tables, 1):
            for j, row in enumerate(table.rows, 1):
                yield f"Table {i} row {j}", " | ".join(c.text for c in row.cells)
    elif ext == "xlsx":
        from openpyxl import load_workbook
        book = load_workbook(f, read_only=True, data_only=not structured, keep_links=False)
        for sheet in book:
            if sheet.sheet_state == "visible":
                if structured:
                    sheet.reset_dimensions()
                    yield sheet.title, cells(sheet)
                else:
                    yield from rows(sheet.title, sheet.iter_rows(values_only=True))
    elif ext == "csv":
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=structured)
        if structured:
            yield "CSV", reader
        else:
            yield from rows("CSV", reader)
    elif ext in ("txt", "md"):
        yield "Text", raw.decode("utf-8-sig")
    else:
        raise ValueError()


def rows(title, iterator):
    headers = []
    for i, row in enumerate(iterator, 1):
        if i > 5000 or len(row) > 256:
            raise ValueError()
        if i == 1:
            headers = [str(v or "")[:80] for v in row]
        yield f"{title} row {i}", " | ".join(
            (headers[j]+": " if i > 1 and j < len(headers) and headers[j] else "")+str(v)
            for j,v in enumerate(row) if v is not None and v != "")


def cells(sheet):
    for row in sheet.iter_rows():
        if any(c.data_type in ("f", "e") for c in row):
            sys.exit(22)
        yield [c.value if not hasattr(c.value, "isoformat") else c.value.isoformat() for c in row]


def tables(raw, ext):
    result = []
    total = size = 0
    for name, iterator in read(raw, ext, True):
        headers, records = [], []
        for row in iterator:
            values = [None if isinstance(v, str) and not v.strip() else v for v in row]
            while values and values[-1] is None:
                values.pop()
            if not values:
                continue
            if not headers:
                headers = [str(v).strip() if v is not None else "" for v in values]
                if "" in headers or len({h.casefold() for h in headers}) != len(headers):
                    sys.exit(23)
                continue
            if len(values) > len(headers):
                sys.exit(23)
            total += 1
            if total > 5000 or len(headers) > 100:
                sys.exit(24)
            records.append(values + [None] * (len(headers)-len(values)))
        if records:
            size += len(json.dumps([name, headers, records], allow_nan=False).encode())
            if size > 800000 or len(result) >= 20:
                sys.exit(24)
            result.append([name, headers, records])
    return result


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (600000000,600000000))
    resource.setrlimit(resource.RLIMIT_CPU, (7,7))
    if sys.argv[2:] == ["tables"]:
        print(json.dumps(tables(sys.stdin.buffer.read(), sys.argv[1])))
        sys.exit(0)
    passages = []
    size = 0
    limit = 250000 if sys.argv[1] in ('xlsx', 'csv') else 100000
    for label, value in read(sys.stdin.buffer.read(), sys.argv[1]):
        value = value.strip()
        size += len(value)
        if size > limit:
            sys.exit(20)
        for i in range(0,len(value),1000):
            passages.append([label + (f" part {1+i//1000}" if len(value)>1000 else ""),value[i:i+1000]])
            if len(passages)>1500:
                sys.exit(21)
    print(json.dumps(passages))
