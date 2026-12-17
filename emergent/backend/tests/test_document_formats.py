"""Generated inputs only."""
from io import BytesIO
import base64
from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from core.document_import import parse


def test_formats():
    pdf = BytesIO()
    writer = PdfWriter()
    page = writer.add_blank_page(400,400)
    font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"):font})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 300 Td (Evidence) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(pdf)
    word = BytesIO()
    doc = Document()
    doc.add_paragraph("Evidence")
    doc.save(word)
    excel = BytesIO()
    book = Workbook()
    book.active.append(["Policy"])
    book.active.append(["Evidence"])
    book.save(excel)
    for ext,file,label in [("pdf",pdf,"Page 1"),("docx",word,"Paragraph 1"),("xlsx",excel,"Sheet row 2")]:
        passages = parse("sample."+ext,base64.b64encode(file.getvalue()).decode())
        assert any(source == label and "Evidence" in text for source,text in passages)


def test_spreadsheet_expansion():
    import pytest
    from fastapi import HTTPException
    excel = BytesIO()
    book = Workbook()
    for i in range(4):
        sheet = book.active if i == 0 else book.create_sheet()
        sheet.append(["Subject", "Summary"])
        for row in range(125):
            sheet.append([row, "sample " * 45])
    book.save(excel)
    parts = parse("study.xlsx", base64.b64encode(excel.getvalue()))
    assert len(parts) == 504 and sum(len(v) for _, v in parts) > 100000
    assert parts[-1][0].endswith("row 126")
    for filename, raw, limit in [
        ("large.csv", b"field\n" + (b"x"*500+b"\n")*501, "250,000"),
        ("large.txt", b"x"*100001, "100,000"),
        ("many.csv", b"field\n"+b"val\n"*1500, "1,500"),
    ]:
        with pytest.raises(HTTPException) as exc:
            parse(filename, base64.b64encode(raw))
        assert limit in exc.value.detail
