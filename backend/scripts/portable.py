"""Move a complete offline Studio database between MongoDB deployments using a dedicated transfer key."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from cryptography.fernet import Fernet


def transfer(source, dest, seal):
    key = Fernet(os.environ["ARGOV_TRANSFER_KEY"].encode())
    source, dest = Path(source), Path(dest)
    if any(p.is_relative_to(Path(__file__).resolve().parents[3]) for p in (source.resolve(),dest.resolve())):
        raise ValueError("Keep backups outside the repository")
    manifest = json.loads((source/"manifest.json").read_bytes() if seal else
                          key.decrypt((source/"manifest.enc").read_bytes()))
    names = list(manifest["collections"])
    if not names or any(not re.fullmatch("[a-z][a-z0-9_]*",n) for n in names):
        raise ValueError("Invalid collection list")
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in names:
        path = name+".json.gz"
        if seal:
            data = (source/path).read_bytes()
            manifest["collections"][name]["archive_sha256"] = hashlib.sha256(data).hexdigest()
            (dest/(name+".enc")).write_bytes(key.encrypt(data))
        else:
            data = key.decrypt((source/(name+".enc")).read_bytes())
            if hashlib.sha256(data).hexdigest() != manifest["collections"][name]["archive_sha256"]:
                raise ValueError("Archive mismatch")
            (dest/path).write_bytes(data)
    raw = json.dumps(manifest).encode()
    if seal:
        (dest/"manifest.enc").write_bytes(key.encrypt(raw))
    else:
        (dest/"manifest.json").write_bytes(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["seal","unseal"])
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    transfer(args.source,args.destination,args.operation=="seal")
