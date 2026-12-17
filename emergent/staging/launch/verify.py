"""Read-only HTTPS checks. A successful exit is technical evidence only."""
import argparse
import http.client
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
import check as pilot

PAGES = ("/", "/welcome", "/reviews", "/governance", "/operations")


def valid_origin(value):
    try:
        url = urlsplit(value)
        return (url.scheme == "https" and value == "https://" + url.hostname
                and bool(re.fullmatch(r"[a-z0-9.-]+", url.hostname)))
    except (TypeError, ValueError):
        return False


def policy(headers, allowed, production):
    directives = {}
    for item in headers.get("Content-Security-Policy", "").split(";"):
        parts = item.split()
        if parts:
            directives.setdefault(parts[0].lower(), parts[1:])
    frames = set(directives.get("frame-ancestors", []))
    return {
        "framing": frames == ({"'self'"} | allowed) and
                   (not allowed or not headers.get("X-Frame-Options")),
        "objects": directives.get("object-src") == ["'none'"],
        "base": directives.get("base-uri") == ["'none'"],
        "nosniff": headers.get("X-Content-Type-Options") == "nosniff",
        "referrer": headers.get("Referrer-Policy") == "no-referrer",
        **({"hsts": hsts(headers)} if production else {}),
    }


def hsts(headers):
    age = re.search(r"(?:^|;)\s*max-age=(\d+)\s*(?:;|$)",
                    headers.get("Strict-Transport-Security", ""), re.I)
    return bool(age and int(age[1]) >= 31536000)


def fetch(host, path, production, allowed):
    conn = http.client.HTTPSConnection(host, timeout=8)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        if path in PAGES:
            return dict(policy(response.headers, allowed, production),
                        page=response.status == 200 and response.headers.get_content_type() == "text/html"
                        and b"Argov Studio" in response.read(65536))
        return {"hsts": hsts(response.headers)}
    except (OSError, http.client.HTTPException):
        return {"reachable": False}
    finally:
        conn.close()


def redirects(host):
    conn = http.client.HTTPConnection(host, timeout=8)
    try:
        conn.request("GET", "/")
        r = conn.getresponse()
        return r.status in (301, 308) and r.getheader("Location") == "https://" + host + "/"
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("origin")
    parser.add_argument("--production", action="store_true")
    parser.add_argument("--frame", action="append", default=[])
    args = parser.parse_args()
    if not all(map(valid_origin, [args.origin, *args.frame])) or (args.production and args.frame):
        parser.error("Use exact HTTPS origins. Production permits same-origin framing only.")
    host = urlsplit(args.origin).hostname
    report = {p: fetch(host, p, args.production, set(args.frame)) for p in PAGES}
    for path, expected in pilot.PROBES.items():
        report[path] = {"api": pilot.probe(host, path, expected)["pass"]}
        if args.production:
            report[path].update(fetch(host, path, True, set()))
    if args.production:
        report["transport"] = {"redirect": redirects(host)}
    failures = {p: [k for k, ok in row.items() if not ok] for p, row in report.items() if not all(row.values())}
    print(json.dumps({"origin": args.origin, "production": args.production, "checks": report,
                      "failures": failures}, indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
