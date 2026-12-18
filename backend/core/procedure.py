"""Extract candidate lines for human selection. No model or workspace writes."""
import re
from core.content_validation import clean, require
from core.document_import import parse


def outline(name, content):
    clean(name, 150)
    require("." in name and name.rsplit(".", 1)[1].lower() in {"txt", "md", "pdf", "docx"},
            "Choose a TXT, Markdown, PDF or DOCX procedure.")
    require(isinstance(content, str), "Choose a readable procedure.")
    blocks = []
    for label, value in parse(name, content):
        if blocks and re.search(r" part (?!1$)\d+$", label):
            blocks[-1][1] += value
        else:
            blocks.append([label, value])
    candidates = []
    context = {}
    for label, text in blocks:
        for i, raw in enumerate(text.splitlines(), 1):
            line = raw.strip().lstrip("#").strip()
            if not line:
                continue
            clean(line, 100000)
            key, _, value = line.partition(":")
            field = {"title": "title", "purpose": "purpose", "audience": "audience",
                     "sources": "sources", "reviewer": "reviewer"}.get(key.lower())
            if field and value.strip() and field not in context and len(value.strip()) <= 220:
                context[field] = value.strip()
                continue
            match = re.match(r"^(?:(?:step\s+)?\d+[.):]|[-*•])\s+(.+)", line, re.I)
            candidates.append(dict(location=f"{label} · line {i}", text=match[1] if match else line,
                                   listed=bool(match)))
            require(len(candidates) <= 200, "Choose an excerpt of up to 200 non-empty lines.")
    require(candidates, "Include procedure steps in the document.")
    return dict(context=context, candidates=candidates)
