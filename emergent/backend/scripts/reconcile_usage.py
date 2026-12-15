"""Operator usage reconciliation (audited).
  python scripts/reconcile_usage.py                       finish interrupted settlements, settle abandoned holds, rebuild the budget
                                                          (briefly locks changes and drains running requests first)
  python scripts/reconcile_usage.py --list                list Unconfirmed (uncertain) charges awaiting review
  python scripts/reconcile_usage.py --event ID --input N --output M [--cached C] --operator EMAIL
                                                          record the provider's actual usage for one uncertain charge
  python scripts/reconcile_usage.py --event ID --not-charged --operator EMAIL   provider confirmed no charge"""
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
    elif a.event:
        if not a.operator:
            raise SystemExit("--operator is required for an audited adjustment.")
        out = await meter.adjust_unconfirmed(a.event, a.input, a.output, a.cached, a.operator, a.not_charged)
        print(json.dumps(out or {"error": "No Unconfirmed event with that id (already reconciled?)."}))
    else:
        from core import gate
        async with gate.exclusive(db, "operator usage reconciliation"):
            print(json.dumps({"reconciled": await meter.reconcile(rebuild=True)}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--list", action="store_true")
    p.add_argument("--event")
    p.add_argument("--input", type=int, default=0)
    p.add_argument("--output", type=int, default=0)
    p.add_argument("--cached", type=int, default=0)
    p.add_argument("--not-charged", action="store_true")
    p.add_argument("--operator")
    asyncio.run(main(p.parse_args()))
