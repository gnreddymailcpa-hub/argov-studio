"""Negative contract only. Does not fabricate a successful live receipt."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from stage88_receipt import verify
for incomplete in ({},{"scenario":"agentic_investigation","state":"HOLD"},
                   {"scenario":"agentic_investigation","state":"DRAFT_READY","model":None,"followups":[]}):
    try:verify(incomplete)
    except (ValueError,KeyError,TypeError):pass
    else:raise AssertionError("Unverified result released")
print("PASS: absent, held, and incomplete receipts rejected.")
