"""Local deployment signals only. Never return environment values or key material."""
import os
from urllib.parse import urlsplit


def valid_frames(value):
    items = value.split()
    if "'self'" not in items:
        return False
    for item in items:
        if item == "'self'":
            continue
        try:
            url = urlsplit(item)
            if (url.scheme != "https" or not url.hostname or url.username is not None
                    or url.path or url.query or url.fragment or "*" in item or "\\" in item
                    or url.port not in (None, 443)):
                return False
        except ValueError:
            return False
    return True


def security_checks(state):
    signing = os.getenv("MFA_SESSION_SECRET", "")
    encryption = os.getenv("MFA_ENCRYPTION_KEY", "")
    worker = getattr(state, "jobs", None)
    return {
        "Startup reconciliation completed": bool(getattr(state, "reconciled", False)),
        "Scheduler task running": worker is not None and not worker.done(),
        "MFA keys configured separately (32+ character signing key)":
            bool(encryption and len(signing) >= 32 and signing != encryption),
        "Explicit HTTPS frame origins or self": valid_frames(os.getenv("STUDIO_FRAME_ANCESTORS", "")),
        "Staging approval exceptions disabled": not os.getenv("STAGING_FALLBACK_APPROVAL_ORGS", "").strip(),
        "Super Admin configured": bool(os.getenv("SUPER_ADMIN_EMAIL", "").strip()),
    }
