"""Operator command: finish interrupted usage settlements and settle abandoned holds at their reserved maximum (idempotent).
Usage: python scripts/reconcile_usage.py"""
import asyncio, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


async def main():
    from core.meter import reconcile
    print(json.dumps({"reconciled": await reconcile()}))


if __name__ == "__main__":
    asyncio.run(main())
