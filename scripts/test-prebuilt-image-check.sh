#!/bin/bash
# PREBUILT=1 deploys must refuse unless the idle service's image already exists
# with the label release.sha equal to RELEASE_SHA. Uses a stub `docker`.

set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
fail=0

check() {
  if [ "$2" = "$3" ]; then
    echo "ok: $1"
  else
    echo "FAIL: $1 (expected '$2', got '$3')" >&2
    fail=1
  fi
}

mkdir "$TMP/bin"
cat > "$TMP/bin/docker" <<'STUB'
#!/bin/bash
if [ "$1" = "compose" ] && [ "$2" = "config" ] && [ "$3" = "--images" ]; then
  # The real command also lists the images of depends_on services (mysql).
  echo "stack-$4"
  echo "mysql:8.4.11"
  exit 0
fi
if [ "$1" = "image" ] && [ "$2" = "inspect" ]; then
  [ "${STUB_MISSING:-0}" = 1 ] && exit 1
  # Only the website image carries the label; any other image (mysql) has none.
  [ "${@: -1}" = "stack-website-green" ] || { echo ""; exit 0; }
  echo "${STUB_LABEL:-}"
  exit 0
fi
exit 99
STUB
chmod +x "$TMP/bin/docker"
export PATH="$TMP/bin:$PATH"

# shellcheck source=release-sha.sh
if ! source "$ROOT/scripts/release-sha.sh"; then
  echo "FAIL: scripts/release-sha.sh cannot be sourced" >&2
  exit 1
fi
if ! declare -F require_prebuilt_image > /dev/null; then
  echo "FAIL: require_prebuilt_image is not defined in release-sha.sh" >&2
  exit 1
fi

sha_a=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
sha_b=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb

(RELEASE_SHA="$sha_a" STUB_LABEL="$sha_a" require_prebuilt_image website-green > /dev/null 2>&1)
check "label equals RELEASE_SHA passes" "0" "$?"

(RELEASE_SHA="$sha_b" STUB_LABEL="$sha_a" require_prebuilt_image website-green > /dev/null 2>&1)
check "label differs from RELEASE_SHA refuses" "1" "$?"

(RELEASE_SHA="$sha_a" STUB_LABEL="" require_prebuilt_image website-green > /dev/null 2>&1)
check "image without the label refuses" "1" "$?"

(RELEASE_SHA="$sha_a" STUB_MISSING=1 require_prebuilt_image website-green > /dev/null 2>&1)
check "missing image refuses" "1" "$?"

(unset RELEASE_SHA; STUB_LABEL="$sha_a" require_prebuilt_image website-green > /dev/null 2>&1)
check "unset RELEASE_SHA refuses" "1" "$?"

if ! grep -q 'docker compose build' "$ROOT/scripts/deploy-website.sh"; then
  echo "FAIL: deploy-website.sh lost its default build step" >&2
  fail=1
fi
if ! grep -q 'PREBUILT' "$ROOT/scripts/deploy-website.sh"; then
  echo "FAIL: deploy-website.sh does not read PREBUILT" >&2
  fail=1
fi

exit "$fail"
