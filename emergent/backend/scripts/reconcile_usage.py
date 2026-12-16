"""Operator usage reconciliation (audited).
  python scripts/reconcile_usage.py                       finish interrupted settlements, settle abandoned holds, rebuild the budget
                                                          (briefly locks changes and drains running requests first)
  python scripts/reconcile_usage.py --list                list Unconfirmed (uncertain) charges awaiting review
  Corrections require authenticated MFA via the admin API."""
import argparse, asyncio, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


async def main(a):
    from core import meter
    from core.db import db
    if a.list:
        rows = await db.usage_events.find({"state": "Unconfirmed"}, {"_id": 0, "event_id": 1, "scope": 1, "time": 1, "cost": 1}).to_list(500)
        print(json.dumps({"unconfirmed": rows}))
    else:
        from core import gate
        async with gate.exclusive(db, "operator usage reconciliation"):
            print(json.dumps({"reconciled": await meter.reconcile(rebuild=True)}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--list", action="store_true")
    asyncio.run(main(p.parse_args()))
