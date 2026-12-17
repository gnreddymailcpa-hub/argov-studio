"""Check deployment files without opening provider or database connections."""
import argparse
import json
import os
from pathlib import Path
import sys


def network_policy(targets):
    """Operator artifact for a labelled workload. No wildcard destinations or credentials."""
    egress = [{"to":[{"ipBlock":{"cidr":address+"/32"}}], "ports":[{"protocol":"TCP","port":port}]}
              for address, port in sorted(targets)]
    return {"apiVersion":"networking.k8s.io/v1", "kind":"NetworkPolicy",
            "metadata":{"name":"argov-private-connectors"},
            "spec":{"podSelector":{"matchLabels":{"argov.ai/workload":"private-connectors"}},
                    "policyTypes":["Egress"], "egress":egress}}


def check(*, render=False):
    from core import connections, private_routes
    if not private_routes.enabled():
        return {"status":"disabled"}
    try:
        config = json.loads(os.environ["ARGOV_CONNECTIONS"], object_pairs_hook=private_routes.distinct)
        rules = json.loads(os.environ["ARGOV_PRIVATE_ROUTES"], object_pairs_hook=private_routes.distinct)
        if not isinstance(config, list) or not config or len(config) != len(rules):
            raise ValueError
        targets = set()
        for p in config:
            route = private_routes.resolve(p)
            profile = connections.profiles(p["scope"]).get(p["id"])
            if not profile or profile[2] != route.digest:
                raise ValueError
            private_routes.tls_context(route.policy["ca"])
            targets.add((route.policy["address"], route.policy["port"]))
        if render:
            return {"status":"valid", "policy":network_policy(targets)}
        return {"status":"valid", "routes":len(config), "network":"untested", "vault":"untested"}
    except (OSError, TypeError, ValueError, KeyError, RecursionError):
        return {"status":"blocked", "reason":"Check the profiles, routes, mounted credentials and CA files."}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    # The imported runtime constructs a lazy client. Never resolve the deployment's SRV record here.
    os.environ.update(MONGO_URL="mongodb://127.0.0.1:1", DB_NAME="offline_preflight")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network-policy", action="store_true",
                        help="Render a Kubernetes egress policy containing private IPs and ports to stdout.")
    args = parser.parse_args()
    status = check(render=args.network_policy)
    print(json.dumps(status.get("policy", status), indent=2))
    sys.exit({"valid":0,"blocked":1,"disabled":2}[status["status"]])
