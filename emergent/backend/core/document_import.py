import base64
import json
from pathlib import Path
import subprocess
import sys
from core.content_validation import require, clean


def parse(name, encoded):
    try:
        raw = base64.b64decode(encoded, validate=True)
        if not 0 < len(raw) <= 2000000:
            raise ValueError()
        result = subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("document_reader.py")),name.split(".")[-1].lower()],
                                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
                                env={"OPENBLAS_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1"}, check=True)
        passages = json.loads(result.stdout)
    except (ValueError, TypeError, subprocess.SubprocessError, OSError):
        require(False,"Check the format and limits. Use a readable file under 2 MB, 100,000 characters and 1,500 passages.")
    require(passages,"No readable text found. Scanned PDFs need OCR before import.")
    for label, value in passages:
        clean(label,150)
        clean(value,1000)
    return passages
