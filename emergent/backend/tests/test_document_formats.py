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
