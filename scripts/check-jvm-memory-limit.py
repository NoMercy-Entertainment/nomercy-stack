#!/usr/bin/env python3
"""Every JVM service has a memory limit (2026-11-28).

A JVM sizes its heap as a share of the memory it can see (Keycloak: 50% at start, 70% max).
Without a container limit it sees the whole host or Docker VM: Keycloak grew to 6 GB on a
31 GB Docker VM, and on the 3.8 GB droplet it could take 2.7 GB from the website and the
databases. A `mem_limit` gives the JVM a ceiling it sizes itself to.

Scans every tracked compose file for a service whose image is a known JVM image and fails
when that service block has no `mem_limit`. Exit 1 lists every hit as file:line.
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
JVM_IMAGES = re.compile(r"^\s+image:\s*['\"]?(?:quay\.io/keycloak/keycloak|[^\s]*elasticsearch|[^\s]*opensearch)\b")
SERVICE = re.compile(r"^  ([A-Za-z0-9_.-]+):\s*$")
LIMIT = re.compile(r"^\s+mem_limit:\s*\S+")


def hits(text, name):
    """(name, line) of every JVM service block in `text` without a mem_limit."""
    found = []
    block, start, jvm, limited = None, 0, False, False
    lines = text.splitlines() + ["  __end__:"]
    for number, line in enumerate(lines, 1):
        match = SERVICE.match(line)
        if match:
            if block and jvm and not limited:
                found.append(f"{name}:{start} service {block} runs a JVM image without mem_limit")
            block, start, jvm, limited = match.group(1), number, False, False
            continue
        jvm = jvm or bool(JVM_IMAGES.match(line))
        limited = limited or bool(LIMIT.match(line))
    return found


# Planted defects: each must hit, or the check is blind.
MUST_HIT = "services:\n  keycloak:\n    image: quay.io/keycloak/keycloak:26.7.2\n    restart: unless-stopped\n"
MUST_PASS = "services:\n  keycloak:\n    image: quay.io/keycloak/keycloak:26.7.2\n    mem_limit: 1536m\n  web:\n    image: nginx:1.30\n"


def main():
    if not hits(MUST_HIT, "planted") or hits(MUST_PASS, "planted"):
        print("check-jvm-memory-limit: the planted cases do not behave; the check is broken")
        return 1
    files = subprocess.run(["git", "ls-files", "*compose*.yml", "*compose*.yaml"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    found = [hit for f in files for hit in hits((ROOT / f).read_text(encoding="utf-8"), f)]
    for hit in found:
        print(hit)
    print(f"check-jvm-memory-limit: {len(files)} compose files, {len(found)} JVM service(s) without mem_limit")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
