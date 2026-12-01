#!/usr/bin/env python3
"""Check whether domain names are registered, using RDAP (the successor to WHOIS).

    ./check_domain.py theo.church theostudy.org dryfesands.com

For each name it asks the registry for that name's top-level domain (found through IANA's RDAP
bootstrap list) and prints REGISTERED, LIKELY AVAILABLE (the registry has no record of it), or
UNKNOWN with the reason. "Likely available" is not a guarantee: some names are reserved or
premium, and only a registrar can say for sure.
"""

import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BOOTSTRAP = "https://data.iana.org/rdap/dns.json"
# Some registries (e.g. .org) refuse Python's default User-Agent with 403.
HEADERS = {"User-Agent": "check-domain/1.0", "Accept": "application/rdap+json, application/json"}
TIMEOUT = 10


def fetch(url):
    return urlopen(Request(url, headers=HEADERS), timeout=TIMEOUT)


def load_registries():
    """Top-level domain -> its RDAP server, preferring an https address."""
    with fetch(BOOTSTRAP) as response:
        services = json.load(response)["services"]
    registries = {}
    for tlds, urls in (s[:2] for s in services):
        url = next((u for u in urls if u.startswith("https://")), urls[0])
        for tld in tlds:
            registries[tld.lower()] = url
    return registries


def check(domain, registries):
    domain = domain.lower().strip().rstrip(".")
    if "." not in domain:
        return "UNKNOWN (not a domain name)"
    try:
        domain = domain.encode("idna").decode("ascii")       # accented names, e.g. für.de
    except UnicodeError:
        return "UNKNOWN (not a valid domain name)"
    server = registries.get(domain.rsplit(".", 1)[-1])
    if not server:
        return "UNKNOWN (this top-level domain has no RDAP server)"
    try:
        with fetch(f"{server.rstrip('/')}/domain/{domain}"):
            return "REGISTERED"
    except HTTPError as e:
        if e.code == 404:
            return "LIKELY AVAILABLE"
        if e.code == 429:
            return "UNKNOWN (the registry is rate-limiting; try again shortly)"
        return f"UNKNOWN (HTTP {e.code})"
    except URLError as e:
        return f"ERROR ({e.reason})"
    except (TimeoutError, OSError) as e:                     # a timeout while reading, a reset
        return f"ERROR ({e})"


def main(names):
    if not names:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        registries = load_registries()
    except (URLError, OSError, ValueError, KeyError) as e:
        print(f"Couldn't load the RDAP registry list from {BOOTSTRAP}: {e}", file=sys.stderr)
        return 1
    for name in names:
        print(f"{name:35} {check(name, registries)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
