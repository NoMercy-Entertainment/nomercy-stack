#!/usr/bin/env python3
"""A permanent ban stays at Cloudflare when a timed ban of the same address ends.

Cloudflare keeps one rule per address. Runs the real commands of
action.d/cloudflare-edge.conf against a small local stand-in for its API.
Needs bash and curl. Exit 1 lists every failure.
"""
import configparser
import http.server
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent / "fail2ban/config/fail2ban"
ADDRESS = "198.51.100.7"
TIMED, PERMANENT = ("nginx-aggressive-scan", "604800"), ("nginx-zero-tolerance", "-1")
rules = {}


class Cloudflare(http.server.BaseHTTPRequestHandler):
    def reply(self, status, result):
        body = json.dumps({"result": result, "success": status == 200}, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

    def rule_id(self):
        return self.path.rsplit("/", 1)[1]

    def do_GET(self):
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
        self.reply(200, [rule for rule in rules.values()
                         if rule["configuration"]["value"] == query["configuration.value"]
                         and query.get("notes", "") in rule["notes"]])

    def do_POST(self):
        rule = self.body()
        if any(known["configuration"] == rule["configuration"] for known in rules.values()):
            return self.reply(400, None)
        rule["id"] = f"rule{len(rules) + 1}"
        rules[rule["id"]] = rule
        return self.reply(200, rule)

    def do_PATCH(self):
        rules[self.rule_id()].update(self.body())
        self.reply(200, rules[self.rule_id()])

    def do_DELETE(self):
        self.reply(200, rules.pop(self.rule_id()))

    def log_message(self, *_):
        pass


def run(command, jail, url, auth):
    name, bantime = jail
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    parser.read(ROOT / "action.d/cloudflare-edge.conf", encoding="utf-8")
    tags = {**dict(parser.items("Init")), **dict(parser.items("Definition")),
            "_cf_url": url, "cfauthfile": auth, "ip": ADDRESS, "name": name, "bantime": bantime}
    text = tags[command]
    for _ in range(5):
        text = re.sub(r"<(\w+)>", lambda tag: tags.get(tag.group(1), tag.group(0)), text)
    return subprocess.run([shutil.which("bash"), "-c", text], capture_output=True, text=True, timeout=60)


SCENARIOS = {
    "timed ban, permanent ban, timed ban ends": (
        [("actionban", TIMED), ("actionban", PERMANENT), ("actionunban", TIMED)], True),
    "permanent ban, timed ban, timed ban ends": (
        [("actionban", PERMANENT), ("actionban", TIMED), ("actionunban", TIMED)], True),
    "timed ban ends": ([("actionban", TIMED), ("actionunban", TIMED)], False),
    "permanent ban lifted by hand": ([("actionban", PERMANENT), ("actionunban", PERMANENT)], False),
}

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Cloudflare)
threading.Thread(target=server.serve_forever, daemon=True).start()
failures = []
with tempfile.TemporaryDirectory() as folder:
    auth = pathlib.Path(folder) / "auth"
    auth.write_text("Authorization: Bearer test\n", encoding="utf-8")
    for title, (steps, blocked) in SCENARIOS.items():
        rules.clear()
        for command, jail in steps:
            result = run(command, jail, f"http://127.0.0.1:{server.server_port}/rules", auth.as_posix())
            if result.returncode:
                failures.append(f"{title}: {command} of {jail[0]} exit {result.returncode} {result.stderr.strip()}")
        if bool(rules) != blocked:
            failures.append(f"{title}: blocked at Cloudflare = {bool(rules)}, expected {blocked}")
server.shutdown()

for failure in failures:
    print("FAIL", failure)
print(f"{len(failures)} failure(s) over {len(SCENARIOS)} scenarios")
sys.exit(1 if failures else 0)
