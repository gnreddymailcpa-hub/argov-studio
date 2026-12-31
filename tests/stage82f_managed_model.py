"""Offline pure policy and source assertions; no HTTP, credentials or provider calls."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from triallens82.managed_model import managed_profile_allowed

oid = "00000000-0000-4000-8000-000000000001"
scope = "org-" + oid
url = "https://example.invalid/v1/chat/completions"
env = {"APP_ENV": "staging", "STUDIO82_ORG_ID": oid, "STUDIO82_MODEL_PROFILE": "championship-mini",
       "STUDIO82_MODEL_ID": "gpt-5.4-mini", "STUDIO82_MANAGED_MODEL_URL": url}
p = {"workspace": scope, "id": "championship-mini", "keyEnv": "EMERGENT_LLM_KEY", "billing": "managed",
     "provider": "openai", "model": "gpt-5.4-mini", "url": url}
assert managed_profile_allowed(scope, p, env)
for key, value in [
    ("workspace", "other"), ("id", "default"), ("id", "other"), ("keyEnv", "OTHER_SECRET"),
    ("billing", "customer"), ("billing", "local"), ("provider", "anthropic"),
    ("model", "gpt-5.4-mini-2026-03-17"), ("model", "gpt-4.1-mini"),
    ("url", "https://other.invalid/v1/chat/completions")
]:
    assert not managed_profile_allowed(scope, {**p, key: value}, env), key
for key, value in [("APP_ENV", "production"), ("STUDIO82_ORG_ID", "invalid"),
                   ("STUDIO82_MODEL_PROFILE", ""), ("STUDIO82_MODEL_ID", "gpt-4.1-mini"),
                   ("STUDIO82_MANAGED_MODEL_URL", "")]:
    assert not managed_profile_allowed(scope, p, {**env, key: value}), key
for bad in ["http://example.invalid/v1/chat/completions",
            "https://example.invalid:8443/v1/chat/completions",
            "https://user:pass@example.invalid/v1/chat/completions",
            url + "?token=x", url + "#x", "https://example.invalid/other"]:
    assert not managed_profile_allowed(scope, {**p, "url": bad}, {**env, "STUDIO82_MANAGED_MODEL_URL": bad})
assert not managed_profile_allowed("org-other", p, env)
source = (Path(__file__).resolve().parents[1] / "backend/core/models.py").read_text()
assert 'elif (key or not local) and not re.fullmatch("ARGOV_KEY_[A-Z0-9_]+", key)' in source
assert 'not stage82 or not managed_profile_allowed(scope, p, os.environ)' in source
assert 'os.getenv("STUDIO82D_RELEASE_APPROVED") != "yes"' in source
assert source.index('raise ValueError("Championship managed inference refused")') < source.index('headers = {"Authorization"')
print("PASS: pinned managed profile and 22 rejection cases; no model calls")
