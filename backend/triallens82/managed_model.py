"""Narrow Stage 82 exception for the previously verified managed provider route."""
import uuid
from urllib.parse import urlsplit


def managed_profile_allowed(scope, profile, env):
    """No other workspace, secret, model, endpoint or billing type is admitted."""
    try:
        oid = env.get("STUDIO82_ORG_ID", "")
        if str(uuid.UUID(oid)) != oid:
            return False
        endpoint = env.get("STUDIO82_MANAGED_MODEL_URL", "")
        url = urlsplit(endpoint)
        return (env.get("APP_ENV") == "staging"
                and scope == profile.get("workspace") == "org-" + oid
                and bool(env.get("STUDIO82_MODEL_PROFILE"))
                and profile.get("id") == env["STUDIO82_MODEL_PROFILE"]
                and profile.get("id") != "default"
                and profile.get("keyEnv") == "EMERGENT_LLM_KEY"
                and profile.get("billing") == "managed"
                and profile.get("provider") == "openai"
                and profile.get("model") == env.get("STUDIO82_MODEL_ID") == "gpt-5.4-mini"
                and profile.get("url") == endpoint
                and url.scheme == "https" and bool(url.hostname)
                and url.port in (None, 443)
                and not url.username and not url.password
                and not url.query and not url.fragment
                and url.path.endswith("/chat/completions"))
    except (ValueError, TypeError, AttributeError):
        return False
