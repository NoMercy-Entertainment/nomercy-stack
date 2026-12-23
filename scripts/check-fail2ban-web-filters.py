#!/usr/bin/env python3
"""The web scan jails ban scanners, never a normal visitor (stack#4).

Expands the real filter files the way fail2ban does (%(name)s and <HOST>), runs
them on proxy access-log lines in the main_timed format (proxy/nginx.conf), and
checks the ban length: for ever for credential theft and exploits, a timer for
everything less certain. Exit 1 lists every failure.
"""
import configparser
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "fail2ban/config/fail2ban"
JAILS = ["nginx-wp-scan", "nginx-aggressive-scan", "nginx-vuln-scan", "nginx-zero-tolerance", "keycloak-auth"]
# Credential theft and exploit attempts: these jails never end a ban.
PERMANENT = {"nginx-wp-scan", "nginx-vuln-scan", "nginx-zero-tolerance", "nginx-exploit-attempts"}
# fail2ban's <HOST> for an address; enough to prove which field it binds to.
HOST = r"(?P<host>(?:\d{1,3}\.){3}\d{1,3}|[0-9a-fA-F:]+:[0-9a-fA-F:]+)"
VISITOR = "198.51.100.7"
EDGE = "203.0.113.9"


def line(request, status="404", referer="-", agent="Mozilla/5.0"):
    return (f'[12/Nov/2026:02:00:00 +0100] "{request}" {status} 153 "{referer}" '
            f'"{agent}" {VISITOR} {EDGE} 0.010 0.010 . -')


def debug_line(request):
    """The debug_headers format that nginx-exploit-attempts reads."""
    return f'[12/Nov/2026:02:00:00 +0100] {VISITOR} "{request}" CF-Connecting-IP: {VISITOR} CF-Ray: "-"'


def read(path):
    parser = configparser.RawConfigParser(strict=False)
    parser.optionxform = str
    for name in (path.with_suffix(".conf"), path.with_suffix(".local")):
        if name.exists():
            parser.read(name, encoding="utf-8")
    return parser


def regexes(jail, option="failregex"):
    d = dict(read(ROOT / "filter.d" / jail).items("Definition"))
    out = []
    for raw in d.get(option, "").strip().splitlines():
        rx = raw.strip()
        for _ in range(5):
            rx = re.sub(r"%\((\w+)\)s", lambda m: d[m.group(1)], rx)
        out.append(re.compile(rx.replace("<HOST>", HOST)))
    return out


def banned(jail, text):
    if any(rx.search(text) for rx in regexes(jail, "ignoreregex")):
        return None
    for rx in regexes(jail):
        m = rx.search(text)
        if m:
            return m.group("host")
    return None


# Lines a real visitor sends. None of them may ban.
VISITORS = [
    line("GET /api/v1/music/nowplaying HTTP/1.1"),
    line("GET /newpage HTTP/1.1", referer="https://nomercy.tv/newpage"),
    line("GET /app/settings HTTP/2.0"),
    line("GET /search?q=wordpress HTTP/2.0"),
    line("GET /search?q=.env HTTP/2.0"),
    line("GET /admin/users/0000 HTTP/2.0"),
    line("GET /api/v1/admin/servers HTTP/2.0"),
    line("GET /blog/2026-roundup HTTP/2.0"),
    line("GET /docs/contributing-to-github HTTP/2.0"),
    line("GET /nowplaying HTTP/2.0", agent="NoMercy wp-app/1.0"),
]
# Probes a scanner sends: each must ban the visitor address, not the edge one.
PROBES = {
    "nginx-wp-scan": [line("GET /wp-login.php HTTP/1.1"), line("GET /.env HTTP/1.1", status="403"),
                      line("POST /xmlrpc.php HTTP/1.1", status="405"), line("GET /.git/config HTTP/1.1")],
    "nginx-aggressive-scan": [line("GET /backup HTTP/1.1"), line("GET /site.zip HTTP/1.1"),
                              line("GET /old/index.php HTTP/1.1"), line("GET /phpmyadmin/ HTTP/1.1")],
    "nginx-vuln-scan": [line("GET /.env HTTP/1.1"), line("GET /.aws/credentials HTTP/1.1"),
                        line("GET /cgi-bin/alfacgiapi/perl.alfa HTTP/1.1")],
    "nginx-zero-tolerance": [line("GET /wp-login.php HTTP/1.1"), line("GET /.env HTTP/1.1", status="200"),
                             line("GET /userfiles?path=../../.env HTTP/1.1"),
                             line("GET /read?file=%2Fapp%2F.env HTTP/1.1"),
                             line("GET /index.php?file=../wp-config.php HTTP/1.1"),
                             line("GET /index.php?page=php://filter/convert.base64-encode/resource=.env HTTP/1.1"),
                             line(r"GET /php-cgi.exe?prepend=C:\x5C\x5Cxampp\x5C.env HTTP/1.1")],
    "keycloak-auth": [line("POST /realms/Example/protocol/openid-connect/token HTTP/1.1", status="401"),
                      line("POST /realms/Example/login-actions/authenticate?execution=1 HTTP/2.0", status="401")],
}
# A sign-in link that a spam site filled with junk, and a token with zero bytes in
# base64: the person or crawler that follows it is no attacker.
SIGN_IN = "GET /realms/Example/protocol/openid-connect/auth?client_id=web&redirect_uri=http%3A%2F%2Fspam.example%2F"
DEBUG_VISITORS = [
    debug_line("GET / HTTP/2.0"),
    debug_line(SIGN_IN + r"a.php?x=\x5C\x5C\x5C HTTP/1.1"),
    debug_line("GET /callback?code=eyJhAAAAAAAAAAAAzQ HTTP/2.0"),
]
DEBUG_PROBES = [
    debug_line(r"\x16\x03\x01\x00\xEE"),
    debug_line(r"GET /@fs/C:\x5CUsers\x5C.env HTTP/1.1"),
    debug_line("GET /" + "A" * 300 + " HTTP/1.1"),
    debug_line("CONNECT example.com:443 HTTP/1.1"),
]

failures = []

# Cloudflare gives an IPv6 visitor a stand-in address from 240.0.0.0/4. A ban of a
# stand-in stops nobody, so the proxy must log the real address in its place.
VISITOR_V6 = "2001:db8:7::9"
STAND_IN = "245.1.2.3"
NGINX = (ROOT.parents[2] / "proxy" / "nginx.conf").read_text(encoding="utf-8")
formats = dict(re.findall(r"log_format\s+(\w+)\s+(.*?);", NGINX, re.S))
for name, wanted in (("main_timed", '"$http_user_agent" $visitor_addr $remote_addr '),
                     ("debug_headers", '[$time_local] $visitor_addr "$request" ')):
    if wanted not in "".join(re.findall(r"'([^']*)'", formats.get(name, ""))):
        failures.append(f"nginx.conf: {name} does not log $visitor_addr where the filters read the visitor")
visitor_map = re.search(r'map "\$remote_addr\|\$http_cf_connecting_ipv6" \$visitor_addr \{(.*?)\n    \}', NGINX, re.S)
rule = re.search(r'"~(\^[^"]+)"\s+\$visitor_v6;', visitor_map.group(1)) if visitor_map else None
if not rule or not re.search(r"default\s+\$remote_addr;", visitor_map.group(1)):
    failures.append("nginx.conf: no $visitor_addr map that falls back to $remote_addr")
else:
    pattern = re.compile(rule.group(1).replace("(?<", "(?P<"))
    # Only a stand-in may be replaced: anyone can send the header, only Cloudflare sets a stand-in.
    for remote, header, expected in ((STAND_IN, VISITOR_V6, VISITOR_V6), ("240.0.0.1", VISITOR_V6, VISITOR_V6),
                                     ("255.9.9.9", VISITOR_V6, VISITOR_V6), (STAND_IN, "-", None),
                                     (STAND_IN, "", None), (STAND_IN, f'{VISITOR_V6} "x', None),
                                     (VISITOR, VISITOR_V6, None), ("24.5.6.7", VISITOR_V6, None),
                                     ("239.1.1.1", VISITOR_V6, None), ("2001:db8::1", VISITOR_V6, None)):
        found = pattern.search(f"{remote}|{header}")
        if (found.group("visitor_v6") if found else None) != expected:
            failures.append(f"nginx.conf: $visitor_addr is wrong for {remote} with header {header!r}")


# Web traffic comes through Cloudflare, so a jail on the proxy logs that bans only in
# the host firewall stops nobody.
edge = read(ROOT / "jail.d" / "zz-edge-bans")
for jail in [*JAILS, "nginx-exploit-attempts"]:
    if "cloudflare-edge[" not in edge.get(jail, "action", fallback=""):
        failures.append(f"{jail} does not ban at Cloudflare")


def from_v6(text):
    """The same request, sent by an IPv6 visitor."""
    return text.replace(EDGE, STAND_IN).replace(VISITOR, VISITOR_V6)


for jail in [*JAILS, "nginx-exploit-attempts"]:
    for text in PROBES.get(jail, DEBUG_PROBES):
        host = banned(jail, from_v6(text))
        if host != VISITOR_V6:
            failures.append(f"{jail} misses an IPv6 probe (got {host}): {from_v6(text)}")

for jail in JAILS:
    for text in VISITORS:
        if banned(jail, text):
            failures.append(f"{jail} bans a visitor: {text}")
    for text in PROBES[jail]:
        host = banned(jail, text)
        if host != VISITOR:
            failures.append(f"{jail} misses a probe (got {host}): {text}")
    for name in sorted((ROOT / "jail.d").glob(jail + ".*")):
        # No inline comment stripping: fail2ban keeps "604800   # note" as the value,
        # finds it is not a number and silently falls back to its default.
        parser = configparser.RawConfigParser(strict=False)
        parser.read(name, encoding="utf-8")
        for key in ("bantime", "maxretry", "findtime"):
            value = parser.get(jail, key, fallback=None)
            if value is not None and not re.fullmatch(r"-?\d+", value.strip()):
                failures.append(f"{name.name}: {key} = {value.strip()!r} is not a plain number")
        bantime = parser.get(jail, "bantime", fallback=None)
        if jail not in PERMANENT and bantime is not None and bantime.strip().startswith("-"):
            failures.append(f"{name.name}: bantime {bantime.strip()} bans for ever")

for text in DEBUG_VISITORS:
    if banned("nginx-exploit-attempts", text):
        failures.append(f"nginx-exploit-attempts bans a visitor: {text}")
for text in DEBUG_PROBES:
    if banned("nginx-exploit-attempts", text) != VISITOR:
        failures.append(f"nginx-exploit-attempts misses a probe: {text}")

for jail in sorted(PERMANENT):
    bantime = read(ROOT / "jail.d" / jail).get(jail, "bantime", fallback="not set").strip()
    if bantime != "-1":
        failures.append(f"{jail}: bantime {bantime} ends the ban of a credential thief or exploiter")

# A break-in tool names itself in the user agent, whatever path it asks for.
for agent in ("sqlmap/1.8", "ALFA_DATA", "alfacgiapi"):
    if banned("nginx-zero-tolerance", line("GET / HTTP/1.1", status="200", agent=agent)) != VISITOR:
        failures.append(f"nginx-zero-tolerance misses the break-in tool {agent}")

# Every jail file: number settings must be plain numbers (an inline comment makes
# fail2ban fall back to its default without an error).
for name in sorted((ROOT / "jail.d").glob("*")):
    parser = configparser.RawConfigParser(strict=False)
    parser.read(name, encoding="utf-8")
    for section in parser.sections():
        for key in ("bantime", "maxretry", "findtime"):
            value = parser.get(section, key, fallback=None)
            if value is not None and "%" not in value and not re.fullmatch(r"-?\d+[smhdw]?", value.strip()):
                failures.append(f"{name.name} [{section}]: {key} = {value.strip()!r} is not a plain number")

# No action a jail uses may put a secret on a command line: a process list in
# the container shows it (a Cloudflare token leaked that way, 2026-11-12).
SECRET = re.compile(r"<\w*(?:token|apikey|api_key|secret|password)\w*>", re.I)
used = set()
for name in (ROOT / "jail.d").glob("*"):
    for m in re.finditer(r"^\s*(?:action\s*=)?\s*([\w-]+)\[", name.read_text(encoding="utf-8"), re.M):
        used.add(m.group(1))
for action in sorted(used):
    for path in (ROOT / "action.d" / f"{action}.conf", ROOT / "action.d" / f"{action}.local"):
        if not path.exists():
            continue
        for n, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not text.lstrip().startswith("#") and SECRET.search(text):
                failures.append(f"{path.name}:{n} puts a secret on a command line: {SECRET.search(text).group(0)}")

for f in failures:
    print("FAIL", f)
print(f"{len(failures)} failure(s) over {len(JAILS)} jails, {len(VISITORS)} visitor lines, "
      f"{sum(len(v) for v in PROBES.values())} probes")
sys.exit(1 if failures else 0)
