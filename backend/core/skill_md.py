"""Standalone SKILL.md. Only inert text enters the reference channel."""
import hashlib
import json
import re
import unicodedata

import yaml

from core.content_validation import clean, require
from core.instructions import build_prompt

STARTERS = {
    "Email drafting": "Draft a specific subject, short message and one clear next step.",
    "Complaint resolution": "Acknowledge the impact, check policy, propose a remedy and flag exceptions.",
    "FAQ answers": "Match the question to a reference, quote the relevant line and flag gaps.",
    "Lead qualification": "Evaluate fit, timing and budget. Explain your rating and ask about unknowns.",
    "Sales follow-up": "Recap the prospect’s needs and request one concrete next step.",
    "Proposal writing": "Outline scope, deliverables, timeline, exclusions and missing estimates.",
    "Meeting notes": "Separate decisions, unresolved issues and tasks with owners and due dates.",
    "Scheduling": "Collect time zones and availability. Suggest overlapping slots without booking.",
    "Task planning": "Break work into ordered milestones with dependencies and acceptance checks.",
    "Translation": "Ask for the target language if missing. Preserve formatting, names and tone.",
    "Executive summary": "Lead with the decision, then list supporting evidence and risks.",
    "Data extraction": "Extract requested fields into JSON. Use null for missing values.",
    "Data quality": "Check for missing values, inconsistent units and duplicate rows. Report affected records.",
    "Expense sorting": "Group expenses by category and currency. Flag ambiguous items for review.",
    "Variance analysis": "Compare actuals to targets. Show absolute and percentage changes with units.",
    "Market research": "Summarize supplied market evidence by segment. Distinguish assumptions from facts.",
    "Competitor comparison": "Compare named vendors on identical criteria and label unknowns.",
    "SEO outline": "Identify search intent and propose a title, headings and reader questions.",
    "Social copy": "Draft three audience-specific posts with distinct hooks and a call to action.",
    "Contract review": "Extract parties, dates, obligations and terms to review with counsel. Cite sections."
}
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"


def digest(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def slug(name):
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub("[^a-z0-9]+", "-", name.lower())[:64].strip("-") or "studio-skill"


def normalize(data):
    name = clean(data.get("name"), 100)
    body = data.get("body")
    clean(body, 16000)
    require(len(body) <= 16000 and "\r" not in body and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", name + body),
            "Use valid UTF-8 text and LF line endings.")
    require(not re.search(r"</?reference\b", body + name, re.I), "Remove reserved reference tags.")
    desc = clean(data.get("description") or name, 1024)
    require(not re.search(r"[\ud800-\udfff]", desc), "Invalid description.")
    return {"name": name, "description": desc, "body": body}


def export_md(data):
    content = normalize(data)
    name = slug(content["name"])
    header = {"name": name, "description": content["description"]}
    if name != content["name"]:
        header["metadata"] = {"studio-title": content["name"]}
    lines = [k + ": " + json.dumps(header[k], ensure_ascii=False) for k in ("name", "description")]
    if "metadata" in header:
        lines.append("metadata:\n  studio-title: " + json.dumps(content["name"], ensure_ascii=False))
    return "---\n" + "\n".join(lines) + "\n---\n" + content["body"]


def parse_md(raw):
    require(isinstance(raw, str) and len(raw) <= 96000 and not re.search(r"[\ud800-\udfff]", raw)
            and len(raw.encode()) <= 96000, "Choose a UTF-8 SKILL.md up to 96,000 bytes.")
    raw = raw.removeprefix("\ufeff").replace("\r\n", "\n")
    match = re.fullmatch(r"---[ \t]*\n(.{1,12000}?)^---[ \t]*\n(.+)", raw, re.M | re.S)
    require(match, "Expected YAML front matter between --- lines followed by Markdown.")
    try:
        src = match.group(1)
        for token in yaml.scan(src, Loader=yaml.SafeLoader):
            require(isinstance(token, (yaml.StreamStartToken, yaml.StreamEndToken, yaml.BlockMappingStartToken,
                                       yaml.BlockEndToken, yaml.KeyToken, yaml.ValueToken, yaml.ScalarToken)),
                    "Use plain YAML fields. Tags, aliases and lists are unsupported.")
        root = yaml.compose(src, Loader=yaml.SafeLoader)
        require(isinstance(root, yaml.MappingNode), "Expected YAML mapping.")
        data = {}
        for k, v in root.value:
            require(isinstance(k, yaml.ScalarNode) and k.value not in data, "Invalid or duplicate field.")
            if k.value == "metadata":
                require(isinstance(v, yaml.MappingNode) and len(v.value) == 1 and
                        v.value[0][0].value == "studio-title", "Only metadata.studio-title is supported.")
                v = v.value[0][1]
            require(isinstance(v, yaml.ScalarNode) and v.tag == "tag:yaml.org,2002:str", "Expected text values.")
            data[k.value] = v.value
    except (yaml.YAMLError, ValueError, RecursionError, OverflowError):
        require(False, "Invalid YAML header.")
    require(set(data) in ({"name", "description"}, {"name", "description", "metadata"}),
            "Only name, description and optional metadata.studio-title are supported.")
    name = clean(data["name"], 64)
    require(re.fullmatch(SLUG, name) and name == data["name"], "Use a lowercase hyphenated skill name.")
    title = data.get("metadata", name)
    require(slug(title) == name, "Title and name disagree.")
    return normalize({"name": title, "description": clean(data["description"], 1024), "body": match.group(2)})


def test_reference(content, expected, forbidden):
    expected = clean(expected, 160)
    forbidden = clean(forbidden, 160) if forbidden else ""
    skill = normalize(content)
    system, ref = build_prompt({"skills": [skill]})
    passed = (parse_md(export_md(skill)) == skill and system == build_prompt({})[0]
              and ref == "<reference>\nSkill " + skill["name"] + ": " + skill["body"] + "\n</reference>"
              and expected in skill["body"] and (not forbidden or forbidden not in skill["body"]))
    return {"passed": passed, "digest": digest(content), "expected": expected, "forbidden": forbidden}


def approved(row, version):
    if version not in row.get("approved_versions", []):
        return False
    rev = row["revisions"][version-1]
    # Preserve pre-upgrade approvals. New approvals must match the reviewed bytes.
    if not rev.get("governed") and not rev.get("decision"):
        return True
    result, decision = rev.get("test", {}), rev.get("decision", {})
    return (result.get("passed") and decision.get("action") == "approve"
            and decision.get("reviewer") and decision.get("reviewer") != row["author_id"]
            and result.get("digest") == decision.get("digest") == digest(rev["content"]))
