"""Preview preflight. Run beside the local MongoDB process after each restart."""
import os
from pathlib import Path
import sys

def check(pid):
    proc = Path("/proc") / str(int(pid))
    if (proc / "comm").read_text().strip() != "mongod":
        raise ValueError("MongoDB is outside this process namespace")
    for line in (proc / "limits").read_text().splitlines():
        if line.startswith("Max open files"):
            soft = line.split()[3]
            print("MongoDB open-file soft limit", soft)
            if soft == "unlimited" or int(soft) >= 64000:
                return 0
            print("Below 64000. Request a persistent platform increase before heavy tests.")
            return 1
    raise ValueError("Limit unavailable")

if __name__ == "__main__":
    try:
        sys.exit(check(sys.argv[1]))
    except (IndexError, OSError, ValueError):
        print("Unknown. Supply the local mongod PID or request the limit from platform support.")
        sys.exit(2)
