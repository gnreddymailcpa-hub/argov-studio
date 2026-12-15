"""Operator-only MFA recovery for a Super Admin who lost both authenticator and recovery codes.
Run on the server after verifying the person out-of-band; it is audited. The admin re-enrolls on next visit.
Usage: python scripts/reset_admin_mfa.py admin@argov.ai --operator "name" --reason "ticket ref"""
import argparse, asyncio, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from core.db import AdminSessions, Audit, MfaStore, db  # noqa: E402


async def main(email, operator, reason):
    user = await db.users.find_one({"email": email.lower(), "platform_role": "super_admin"})
    if not user:
        raise SystemExit("No Super Admin with that email.")
    await MfaStore.delete(user["user_id"])
    await AdminSessions.revoke_user(user["user_id"], "mfa reset by operator")
    await Audit.log("platform", f"operator:{operator}", "mfa_reset", f"{email} · {reason}")
    print("MFA reset recorded. The admin must enroll a new authenticator before admin access returns.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("email")
    p.add_argument("--operator", required=True)
    p.add_argument("--reason", required=True)
    a = p.parse_args()
    asyncio.run(main(a.email, a.operator, a.reason))
