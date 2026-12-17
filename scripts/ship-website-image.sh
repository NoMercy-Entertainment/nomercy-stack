#!/bin/bash
# Build the website image on THIS machine (the build PC) and ship it to the
# droplet, so the droplet never compiles it. Pair of `PREBUILT=1` in
# scripts/deploy-website.sh. Does not deploy anything.
#
# Steps (one ssh connection each; the droplet's ufw allows 6 per 30 s):
#   1. ssh: read the idle color and the compose image names from the droplet.
#   2. build: `git archive` of the nomercy-tv commit into a temp context under
#      C:/Projects/.work/tmp (never your checkout; no .env, and the image build
#      needs none), plus the stack's Dockerfile and config/. Same Dockerfile
#      and DATA_DIR build arg as website-compose.yml, label release.sha.
#   3. ssh: docker save | gzip | docker load on the droplet.
#   4. ssh: docker image inspect of the loaded image, printed with its label.
#
# Usage: scripts/ship-website-image.sh <RELEASE_SHA (40 hex)>
# Run it through heavy-run.ps1 so the build takes a machine slot:
#   powershell -NoProfile -File .claude/scripts/heavy-run.ps1 -Wait -Name ship-website \
#     -Command "bash <stack>/scripts/ship-website-image.sh <sha>"
#
# Settings (environment):
#   SSH_HOST      droplet alias in ~/.ssh/config          (default DigitalOcean)
#   SSH_BIN       the ssh client                          (default ssh)
#   TV_REPO       local nomercy-tv checkout, read only    (default C:/Projects/NoMercy/saas/nomercy-tv)
#   WORK_ROOT     where the temp build context goes       (default C:/Projects/.work/tmp)
#   REMOTE_STACK  stack folder on the droplet             (default /opt/nomercy-stack)

set -euo pipefail

STACK_REPO="$(cd "$(dirname "$0")/.." && pwd)"
SSH_HOST="${SSH_HOST:-DigitalOcean}"
SSH_BIN="${SSH_BIN:-ssh}"
TV_REPO="${TV_REPO:-C:/Projects/NoMercy/saas/nomercy-tv}"
WORK_ROOT="${WORK_ROOT:-C:/Projects/.work/tmp}"
REMOTE_STACK="${REMOTE_STACK:-/opt/nomercy-stack}"

release_sha="${1:-${RELEASE_SHA:-}}"
if ! [[ "$release_sha" =~ ^[0-9a-f]{40}$ ]]; then
  echo "usage: $0 <RELEASE_SHA, 40 lowercase hex characters>" >&2
  exit 2
fi

echo "step 1: ask the droplet for the idle color and image names"
remote_state=$("$SSH_BIN" -o BatchMode=yes "$SSH_HOST" \
  "cd '$REMOTE_STACK' && cat website/.active-color && docker compose config --images website-blue website-green")
active=$(printf '%s\n' "$remote_state" | head -n 1 | tr -d '[:space:]')
case "$active" in
  blue) idle=green; data_dir=data-green ;;
  green) idle=blue; data_dir=data ;;
  *) echo "ERROR: unrecognized active color '$active' on the droplet" >&2; exit 1 ;;
esac
image=$(printf '%s\n' "$remote_state" | tail -n +2 | grep -E -- "-website-${idle}\$" | head -n 1)
if [ -z "$image" ]; then
  echo "ERROR: the droplet's compose names no image for website-${idle}" >&2
  exit 1
fi
echo "active=$active idle=$idle image=$image DATA_DIR=$data_dir"

if ! git -C "$TV_REPO" cat-file -e "${release_sha}^{commit}" 2>/dev/null; then
  git -C "$TV_REPO" fetch origin
  git -C "$TV_REPO" cat-file -e "${release_sha}^{commit}"
fi

mkdir -p "$WORK_ROOT"
ctx=$(mktemp -d "$WORK_ROOT/ship-website-XXXXXX")
trap 'rm -rf "$ctx"' EXIT

echo "step 2: build $image from nomercy-tv $release_sha"
mkdir "$ctx/$data_dir"
git -C "$TV_REPO" archive "$release_sha" | tar -x -C "$ctx/$data_dir"
cp -R "$STACK_REPO/website/Dockerfile" "$STACK_REPO/website/config" "$STACK_REPO/website/.dockerignore" "$ctx/"
if [ -e "$ctx/$data_dir/.env" ]; then
  echo "ERROR: the commit tracks a .env; refusing to bake it into an image" >&2
  exit 1
fi
docker build --no-cache --platform linux/amd64 \
  --build-arg "DATA_DIR=$data_dir" \
  --label "release.sha=$release_sha" \
  -t "$image" "$ctx"

echo "step 3: load $image on the droplet"
docker save "$image" | gzip -1 | "$SSH_BIN" -o BatchMode=yes "$SSH_HOST" 'gunzip | docker load'

echo "step 4: inspect the loaded image on the droplet"
"$SSH_BIN" -o BatchMode=yes "$SSH_HOST" \
  "docker image inspect --format '{{.RepoTags}} id={{.Id}} size={{.Size}} release.sha={{ index .Config.Labels \"release.sha\" }}' '$image'"
echo "shipped: PREBUILT=1 RELEASE_SHA=$release_sha scripts/deploy-website.sh will accept it."
