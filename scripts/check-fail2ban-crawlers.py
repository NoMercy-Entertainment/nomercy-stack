#!/usr/bin/env python3
"""Real search crawlers and Cloudflare itself are never banned; nobody else gets that pass.

Runs fail2ban/config/fail2ban/ignore-crawlers.py against a local stand-in for the
published address lists. Exit 1 lists every failure.
"""
import configparser
import http.server
import importlib.util
import ipaddress
import json
import os
import pathlib
import re
import tempfile
import sys
import threading

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent / "fail2ban/config/fail2ban"
SCRIPT = ROOT / "ignore-crawlers.py"
LISTED, LISTED_V6, OTHER = "192.0.2.10", "2001:db8:1::10", "198.51.100.7"
GOOD = {"prefixes": [{"ipv4Prefix": "192.0.2.0/27"}, {"ipv6Prefix": "2001:db8:1::/64"}]}
SECOND = {"prefixes": [{"ipv4Prefix": "203.0.113.0/28"}]}
EVERYONE = {"prefixes": [{"ipv4Prefix": "0.0.0.0/0"}, {"ipv6Prefix": "::/0"}]}
answers = {}
requests = []


class Lists(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        requests.append(self.path)
        answer = answers.get(self.path)
        body = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        self.send_response(503 if answer is None else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


failures = []


def expect(title, got, wanted):
    if got != wanted:
        failures.append(f"{title}: got {got}, expected {wanted}")


def load(cache, port):
    spec = importlib.util.spec_from_file_location("ignore_crawlers", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CACHE = cache
    module.SOURCES = [f"http://127.0.0.1:{port}/first", f"http://127.0.0.1:{port}/second"]
    return module


def make_old(cache):
    os.utime(cache, (0, 0))


if not SCRIPT.exists():
    print(f"FAIL {SCRIPT.name} is missing: a search crawler can be banned")
    sys.exit(1)

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Lists)
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as folder:
    crawlers = load(pathlib.Path(folder) / "crawlers.json", server.server_port)

    expect("no list was ever loaded", crawlers.is_never_banned(LISTED), False)
    crawlers.CACHE.unlink(missing_ok=True)

    answers.update({"/first": GOOD, "/second": SECOND})
    expect("listed address", crawlers.is_never_banned(LISTED), True)
    expect("listed IPv6 address", crawlers.is_never_banned(LISTED_V6), True)
    expect("address of the second list", crawlers.is_never_banned("203.0.113.3"), True)
    expect("other address", crawlers.is_never_banned(OTHER), False)
    expect("not an address", crawlers.is_never_banned("crawl.example.com"), False)
    expect("a fresh list is not fetched again", len(requests), 4)

    for title, broken in (("dead source", None), ("answer that is not JSON", b"<html>"),
                          ("empty list", {"prefixes": []}), ("list that names everyone", EVERYONE)):
        answers["/first"] = broken
        make_old(crawlers.CACHE)
        expect(f"{title}: the old list stays", crawlers.is_never_banned(LISTED), True)
        expect(f"{title}: other address", crawlers.is_never_banned(OTHER), False)
        before = len(requests)
        crawlers.is_never_banned(LISTED)
        expect(f"{title}: no new fetch for every line", len(requests), before)

    answers["/first"] = SECOND
    make_old(crawlers.CACHE)
    expect("address that left the list", crawlers.is_never_banned(LISTED), False)

    crawlers.CACHE.write_text("half a fi", encoding="utf-8")
    expect("damaged cache is fetched again", crawlers.is_never_banned("203.0.113.3"), True)

    # The proxy's own list of Cloudflare ranges decides what has to be safe from a ban.
    proxy = (ROOT.parents[2] / "proxy/nginx.conf").read_text(encoding="utf-8")
    ranges = [ipaddress.ip_network(text) for text in re.findall(r"set_real_ip_from\s+([0-9a-f:.]+/\d+);", proxy)]
    expect("the proxy names IPv4 and IPv6 ranges", {network.version for network in ranges}, {4, 6})
    for network in ranges:
        expect(f"Cloudflare {network}: first address", crawlers.is_never_banned(str(network[0])), True)
        expect(f"Cloudflare {network}: last address", crawlers.is_never_banned(str(network[-1])), True)
    expect("shared address of every Cloudflare Worker", crawlers.is_never_banned("2a06:98c0:3600::103"), True)
server.shutdown()

settings = configparser.RawConfigParser(strict=False)
settings.read(sorted((ROOT / "jail.d").glob("*.local")), encoding="utf-8")
command = settings.defaults().get("ignorecommand", "")
expect("every jail asks the script", command.endswith("/config/fail2ban/ignore-crawlers.py <ip>"), True)
for jail in settings.sections():
    if settings.get(jail, "ignorecommand") != command:
        failures.append(f"{jail} replaces the crawler check with its own ignorecommand")

for failure in failures:
    print("FAIL", failure)
print(f"{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
