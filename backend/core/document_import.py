import base64
import json
from pathlib import Path
import subprocess
import sys
from core.content_validation import require, clean


def parse(name, encoded, structured=False):
    ext = name.split(".")[-1].lower()
    if structured:
        require(ext in ("csv", "xlsx"), "Choose an XLSX or UTF-8 CSV file.")
    try:
        raw = base64.b64decode(encoded, validate=True)
        require(0 < len(raw) <= 2000000, "Choose a non-empty file up to 2 MB.")
        result = subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("document_reader.py")),ext] + (["tables"] if structured else []),
                                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
                                env={"OPENBLAS_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1"}, check=True)
        passages = json.loads(result.stdout)
    except subprocess.CalledProcessError as error:
        if error.returncode == 22:
            require(False, "Replace Excel formulas and errors with values first.")
        if error.returncode == 23:
            require(False, "Use unique, non-empty headers for every column.")
        if error.returncode == 24:
            require(False, "Split the workbook. Maximum 20 sheets, 5,000 rows, 100 columns and 800 KB decoded JSON.")
        limit = "250,000" if ext in ("xlsx", "csv") else "100,000"
        if error.returncode == 20:
            require(False, f"Extracted text exceeds {limit} characters. Split the file into smaller parts. Spreadsheet headers count on every row.")
        if error.returncode == 21:
            require(False, "More than 1,500 passages. Split the file into smaller parts.")
        require(False, "Cannot read this document. Check the file type and remove password protection.")
    except subprocess.TimeoutExpired:
        require(False, "Import timed out. Try a smaller document.")
    except (ValueError, TypeError, OSError):
        require(False, "Could not load the document. Check the file and try again.")
    if structured:
        require(passages, "No visible tables found. Include headers and data rows.")
        return passages
    require(passages,"No readable text found. Scanned PDFs need OCR before import.")
    for label, value in passages:
        clean(label,150)
        clean(value,1000)
    return passages
