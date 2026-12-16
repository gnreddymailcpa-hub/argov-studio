import re
from fastapi import HTTPException


def require(ok, message, status=400):
    if not ok:
        raise HTTPException(status, message)


def clean(text, limit):
    require(isinstance(text, str) and 0 < len(text.strip()) <= limit and "\x00" not in text,
            f"Enter between 1 and {limit} characters.")
    require(not re.search(r"-----BEGIN .*PRIVATE KEY-----|\b(?:sk-|ghp_|github_pat_)[\w-]{16,}|Bearer\s+[\w.-]{12,}", text, re.I),
            "Remove credentials from reusable content.")
    return text.strip()
