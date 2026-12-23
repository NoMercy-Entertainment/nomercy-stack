#!/usr/bin/env python3
"""Exit 0 when an address belongs to a real search crawler or to Cloudflare, 1 for everybody else.

fail2ban runs this as ignorecommand. A crawler follows junk links that other sites
publish, so its request may be refused but its address is never banned. The address
decides, never the name a visitor gives itself: each search engine publishes its list.
"""
import ipaddress
import json
import os
import pathlib
import sys
import time

SOURCES = [
    "https://developers.google.com/static/search/apis/ipranges/googlebot.json",
    "https://www.bing.com/toolbox/bingbot.json",
    "https://duckduckgo.com/duckduckbot.json",
    "https://search.developer.apple.com/applebot.json",
]
CACHE = pathlib.Path(__file__).resolve().parent / "crawlers.json"
REFRESH_SECONDS = 24 * 3600
RETRY_SECONDS = 3600
FETCH_TIMEOUT_SECONDS = 5
# A wider range than this is a broken list, not a crawler: it would switch the bans off.
WIDEST_PREFIX = {4: 16, 6: 32}
# Cloudflare's own ranges, as in proxy/nginx.conf. Every Worker, ours too, sends its requests
# from one shared address: a ban on that address takes app.nomercy.tv down for everyone.
CLOUDFLARE = [ipaddress.ip_network(network) for network in (
    "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22", "104.16.0.0/13", "104.24.0.0/14",
    "108.162.192.0/18", "131.0.72.0/22", "141.101.64.0/18", "162.158.0.0/15", "172.64.0.0/13",
    "173.245.48.0/20", "188.114.96.0/20", "190.93.240.0/20", "197.234.240.0/22", "198.41.128.0/17",
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32",
    "2c0f:f248::/32", "2a06:98c0::/29",
)]


def fetch(source):
    import urllib.request

    request = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0 (compatible; address-list)"})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
        entries = json.load(response)["prefixes"]
    networks = [ipaddress.ip_network(entry.get("ipv4Prefix") or entry["ipv6Prefix"]) for entry in entries]
    if not networks or any(network.prefixlen < WIDEST_PREFIX[network.version] for network in networks):
        raise ValueError("the list is empty or names a range that is too wide")
    return [str(network) for network in networks]


def read_cache():
    try:
        lists = json.loads(CACHE.read_text(encoding="utf-8"))
        return lists, time.time() - CACHE.stat().st_mtime
    except (OSError, ValueError):
        return {}, float("inf")


def refresh(old):
    lists = {}
    complete = True
    for source in SOURCES:
        try:
            lists[source] = fetch(source)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"{source}: {error}", file=sys.stderr)
            lists[source] = old.get(source, [])
            complete = False

    fresh = CACHE.with_name(f"{CACHE.name}.{os.getpid()}")
    fresh.write_text(json.dumps(lists), encoding="utf-8")
    if not complete:
        retry_at = time.time() - REFRESH_SECONDS + RETRY_SECONDS
        os.utime(fresh, (retry_at, retry_at))
    os.replace(fresh, CACHE)
    return lists


def is_never_banned(text):
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return False
    if any(address in network for network in CLOUDFLARE):
        return True

    lists, age = read_cache()
    if age > REFRESH_SECONDS:
        lists = refresh(lists)
    return any(address in ipaddress.ip_network(network) for networks in lists.values() for network in networks)


if __name__ == "__main__":
    sys.exit(0 if len(sys.argv) == 2 and is_never_banned(sys.argv[1]) else 1)
