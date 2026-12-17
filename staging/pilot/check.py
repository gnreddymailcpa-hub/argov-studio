"""Read-only import and HTTPS acceptance checks for Argov staging."""
import argparse
import hashlib
import http.client
import json
import ssl
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
PROBES = {"/api/healthz": 200, "/api/readyz": 200, "/api/workspace": 401,
          "/api/release-check": 401, "/api/workspace?org=a&org=b": 400}


def verify(root, expected):
    root = root.resolve()
    mismatch = []
    for name, digest in expected.items():
        path = root / name
        try:
            if path.resolve() != path or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                mismatch.append(name)
        except (OSError, RuntimeError):
            mismatch.append(name)
    return mismatch


def probe(host, path, expected):
    conn = http.client.HTTPSConnection(host, timeout=8, context=ssl.create_default_context())
    try:
        conn.request("GET", path, headers={"Accept": "application/json"})
        res = conn.getresponse()
        ok = (res.status == expected and "no-store" in res.getheader("Cache-Control", "").lower()
              and res.getheader("X-Content-Type-Options") == "nosniff"
              and res.getheader("Referrer-Policy") == "no-referrer"
              and res.headers.get_content_type() == "application/json")
        if ok and expected == 200:
            ok = json.loads(res.read(4096)).get("ok") is True
        return {"status": res.status, "pass": ok}
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        return {"status": "unavailable", "pass": False}
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=BASE.parents[1])
    parser.add_argument("--origin", help="Authorized staging HTTPS origin without credentials")
    args = parser.parse_args()
    manifest = json.loads((BASE / "source.json").read_text())
    mismatch = verify(args.root, manifest["files"])
    result = {"source": manifest["revision"], "expected_files": len(manifest["files"]),
              "mismatched": mismatch, "hosted": "unchecked"}
    if args.origin and not mismatch:
        url = urlsplit(args.origin)
        if (url.scheme != "https" or not url.hostname or url.netloc != url.hostname
                or url.path not in ("", "/") or url.query or url.fragment):
            parser.error("Supply an HTTPS hostname only")
        result["hosted"] = {path: probe(url.hostname, path, code) for path, code in PROBES.items()}
    print(json.dumps(result, indent=2))
    if mismatch:
        return 1
    if not args.origin:
        return 2
    return int(not all(item["pass"] for item in result["hosted"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
