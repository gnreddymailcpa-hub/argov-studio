"""Verify an offline backup on an isolated MongoDB instance, without replacing an existing database."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid


def drill(folder):
    started = time.monotonic()
    target = "argov_drill_" + uuid.uuid4().hex
    root = Path(__file__).resolve().parent
    env = {**os.environ, "MONGO_URL": os.environ["ARGOV_DRILL_MONGO_URL"], "DB_NAME": target + "_control"}
    if os.getenv("MONGO_URL") == env["MONGO_URL"]:
        raise SystemExit("Use a separate recovery instance")
    result = {"database": target, "ok": False}
    for script, args in [
        ("restore", [str(folder), "--target", target]),
        ("integrity_check", ["--db", target]),
    ]:
        result["step"] = script
        proc = subprocess.run([sys.executable, str(root / (script + ".py")), *args],
                              env=env, capture_output=True, text=True)
        if proc.returncode:
            break
    else:
        result["ok"] = True
    result["seconds"] = round(time.monotonic() - started, 3)
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.getenv("ARGOV_DRILL_MONGO_URL"):
        raise SystemExit("Set ARGOV_DRILL_MONGO_URL and provide the backup folder")
    report = drill(Path(sys.argv[1]).resolve())
    print(json.dumps(report))
    sys.exit(0 if report["ok"] else 1)
