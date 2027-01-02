"""Build the two minimized judges workbooks from the exact CPVIA test fixtures."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json, re, sys
from openpyxl import load_workbook, Workbook

pins = ('2d086cb06fa04ec004229c85791890ba540bfd221021192c2d1bf545393ac4fd',
        'c2424c1bd3f7a7c62b44a431fefa5940d0cea9bf658d738fc8dba96e4048d96e')

def extract(path, pin):
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != pin:
        raise ValueError('Unexpected CPVIA test input or wrong version order')
    source = load_workbook(BytesIO(data), data_only=True)
    book = Workbook()
    book.remove(book.active)
    aliases = {}
    for sheet, columns in [('ADSL','USUBJID SAFFL TRT01A'),
                           ('ADAE','USUBJID TRTEMFL AEDECOD AESER AESEV'),
                           ('ADTTE','USUBJID CNSR')]:
        rows = source[sheet].values
        head = next(rows)
        dest = book.create_sheet(sheet)
        dest.append(columns.split())
        for n,row in enumerate(rows,2):
            values = [row[head.index(k)] for k in columns.split()]
            if sheet == 'ADSL':
                aliases[values[0]] = f'P{n-1:03d}'
            values[0] = aliases[values[0]]
            dest.append(values)
    buf = BytesIO()
    book.save(buf)
    return b64encode(buf.getvalue()).decode()

if __name__ == '__main__':
    original, revised, target = sys.argv[1:]
    books = [extract(path, pin) for path,pin in zip((original,revised), pins)]
    page = Path(target)
    result, count = re.subn(r'^const books=.*$', 'const books='+json.dumps(books), page.read_text(), flags=re.M)
    if count != 1:
        raise ValueError('Expected exactly one workbook array')
    page.write_text(result)
