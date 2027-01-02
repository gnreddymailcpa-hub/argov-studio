from io import BytesIO
from base64 import b64decode
from pathlib import Path
from openpyxl import load_workbook
import json,sys
from hashlib import sha256
from cpvia89_extract import PIN

books=json.loads(next(line[12:] for line in Path('frontend/judges.html').read_text().splitlines() if line.startswith('const books=')))
assert len(sys.argv)==2 and len(books)==1
assert sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==PIN
for f,encoded in zip(sys.argv[1:],books):
    src=load_workbook(f,data_only=True)
    dst=load_workbook(BytesIO(b64decode(encoded)),data_only=True)
    assert dst.sheetnames==['ADSL','ADAE','ADTTE']
    aliases={r[1]:f'P{i:03d}' for i,r in enumerate(list(src['ADSL'].values)[1:],1)}
    for sheet,cols in [('ADSL','USUBJID SAFFL TRT01A'),('ADAE','USUBJID TRTEMFL AEDECOD AESER AESEV'),('ADTTE','USUBJID CNSR')]:
        headers,*rows=src[sheet].values
        fields,*subset=dst[sheet].values
        assert list(fields)==cols.split() and len(rows)==len(subset)
        for row,actual in zip(rows,subset):
            expected=[row[headers.index(k)] for k in fields]
            expected[0]=aliases[expected[0]]
            assert [None if v=='' else v for v in expected]==list(actual)
    print('PASS source order, aliases and all 276 extracted rows')
