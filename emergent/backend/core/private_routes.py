"""Optional deployment-wide connector isolation. Only two fixed read contracts."""
from dataclasses import dataclass, field
import hmac
import ipaddress
import json
import os
import re
import ssl
import stat

import httpx
from pymongo.errors import DuplicateKeyError

NETWORKS = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
SETTINGS = ("ARGOV_PRIVATE_ROUTES", "ARGOV_PRIVATE_SECRET_DIR", "ARGOV_PRIVATE_BINDING_KEY")


def enabled():
    # A partially configured deployment must never fall back to public providers.
    return any(name in os.environ for name in SETTINGS)


def require(ok):
    if not ok:
        raise ValueError("Private connector unavailable.")


def distinct(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def mounted(key):
    root = os.environ["ARGOV_PRIVATE_SECRET_DIR"]
    require(os.path.isabs(root) and re.fullmatch(r"lib_[a-z0-9_]{1,30}", key))
    fd = os.open(os.path.join(root, key+".json"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o077 and
                info.st_uid in (0, os.geteuid()) and 0 < info.st_size <= 8192)
        return json.loads(stream.read(8193), object_pairs_hook=distinct)


@dataclass(frozen=True)
class Route:
    policy: dict = field(repr=False)
    generation: int
    digest: str
    secret: str = field(repr=False)


def resolve(profile):
    """Match the profile against an independently provisioned destination and credential."""
    try:
        scope, key, provider = (profile[k] for k in ("scope", "id", "provider"))
        policies = json.loads(os.environ["ARGOV_PRIVATE_ROUTES"], object_pairs_hook=distinct)
        require(isinstance(policies, list) and all(isinstance(r, dict) for r in policies))
        rule, = [r for r in policies if r.get("id") == key]
        fields = {"id","scope","provider","address","host","port","resource","region","ca"}
        require(isinstance(scope, str) and scope.startswith(("person-", "org-")) and
                isinstance(profile["label"], str) and 0 < len(profile["label"]) <= 80 and profile["label"].isprintable())
        require(provider in ("postgres", "postgrest") and rule["scope"] == scope and rule["provider"] == provider)
        require(set(rule) == (fields if provider == "postgres" else fields | {"columns"}))
        host, port, resource = rule["host"], rule["port"], rule["resource"]
        require(type(port) is int and 1 <= port <= 65535 and
                0 < len(host) <= 253 and "." in host and host.split(".")[-1].isalpha() and
                all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part) for part in host.split(".")))
        require(isinstance(rule["address"], str) and any(ipaddress.IPv4Address(rule["address"]) in n for n in NETWORKS))
        require(re.fullmatch(r"[A-Za-z0-9_-]{1,48}", rule["region"]) and
                re.fullmatch(r"/[a-zA-Z0-9_/.-]{1,250}", rule["ca"]) and ".." not in rule["ca"].split("/"))
        if provider == "postgres":
            require((host, port, resource, rule["ca"]) ==
                    (profile["host"], profile["port"], profile["database"], profile["ca"]))
        else:
            require(not set(profile) - {"id", "scope", "provider", "label", "url", "version"})
            require(port == 443 and re.fullmatch(r"/[a-zA-Z_][a-zA-Z0-9_]{0,62}", resource)
                    and profile["url"] == "https://"+host+resource)
            cols = rule["columns"]
            require(isinstance(cols, list) and 1 <= len(cols) <= 20 and len(set(cols)) == len(cols) and
                    all(re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,62}", c) for c in cols))
        credential = mounted(key)
        require(set(credential) == {"id", "scope", "generation", "secret"} and
                credential["id"] == key and credential["scope"] == scope)
        generation, secret = credential["generation"], credential["secret"]
        require(type(generation) is int and 0 < generation < 2**31 and isinstance(secret, str) and
                16 <= len(secret) <= 4096 and secret.isascii() and secret.isprintable() and not re.search(r"\s", secret))
        binding_key = os.environ["ARGOV_PRIVATE_BINDING_KEY"].encode()
        require(len(binding_key) >= 32)
        data = json.dumps([profile, rule, credential], sort_keys=True, allow_nan=False).encode()
        tag = hmac.digest(binding_key, data, "sha256").hex()
        return Route(rule, generation, "private-"+tag, secret)
    except (OSError, KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise ValueError("Private connector unavailable.") from None


async def observe(vault, route):
    """Advance only to a higher generation. Reject rollback and reuse with altered settings."""
    marker = "generation:"+route.policy["id"]
    target = {"_id":marker}
    existing = await vault.find_one(target)
    if existing and existing["generation"] >= route.generation:
        return existing["generation"] == route.generation and existing["rev"] == route.digest
    try:
        await vault.update_one({**target, "generation":{"$lt":route.generation}},
            {"$set":dict(scope=route.policy["scope"], rev=route.digest, generation=route.generation)}, upsert=True)
    except DuplicateKeyError:
        pass
    return bool(await vault.find_one({**target, "rev":route.digest, "generation":route.generation}))


def tls_context(ca):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_verify_locations(cafile=ca)
    return context


async def preview(route):
    """Connect to the fixed IP, authenticate the configured hostname, accept only approved scalar fields."""
    rule = route.policy
    try:
        tls = tls_context(rule["ca"])
        url = "https://"+rule["address"]+rule["resource"]
        headers = {"Host":rule["host"], "Authorization":"Bearer "+route.secret,
                   "Accept":"application/json", "Accept-Encoding":"identity"}
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, verify=tls, timeout=12) as client:
            async with client.stream("GET", url, headers=headers, extensions={"sni_hostname":rule["host"]},
                                     params={"select":",".join(rule["columns"]), "limit":10}) as response:
                require(response.status_code == 200 and
                        response.headers.get("content-type","").split(";")[0].strip().lower() == "application/json" and
                        response.headers.get("content-encoding","identity").lower() == "identity")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    require(len(data) <= 100000)
        rows = json.loads(data, object_pairs_hook=distinct)
        require(isinstance(rows, list) and len(rows) <= 10)
        for row in rows:
            require(isinstance(row, dict) and set(row) == set(rule["columns"]) and
                    all(not isinstance(value, (dict,list)) and route.secret not in str(value)
                        for value in row.values()))
        result = json.dumps(rows, ensure_ascii=False, allow_nan=False)
        require(len(result) <= 20000 and route.secret not in result)
        return result
    except (OSError, httpx.HTTPError, TypeError, ValueError, RecursionError):
        raise ValueError("Private read unavailable.") from None
