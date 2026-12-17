#!/bin/bash
# Sourced by deploy-website.sh. Resets a checkout to the commit the deploy job tested.

reset_to_release_sha() {
  local dir="$1"
  if [ -z "${RELEASE_SHA:-}" ]; then
    echo "ERROR: RELEASE_SHA is not set; the deploy needs the commit the deploy job tested." >&2
    return 1
  fi
  git -C "$dir" fetch origin master || return 1
  if ! git -C "$dir" rev-parse --verify --quiet "${RELEASE_SHA}^{commit}" > /dev/null; then
    echo "ERROR: RELEASE_SHA '$RELEASE_SHA' is not a commit in $dir after fetching origin master." >&2
    return 1
  fi
  git -C "$dir" reset --hard "$RELEASE_SHA"
}

# PREBUILT=1 deploys: succeed only when the compose image of $1 (a service name,
# e.g. website-green) exists locally with the label release.sha equal to
# RELEASE_SHA. Built and shipped by scripts/ship-website-image.sh.
require_prebuilt_image() {
  local service="$1" image label
  if [ -z "${RELEASE_SHA:-}" ]; then
    echo "ERROR: RELEASE_SHA is not set; PREBUILT=1 needs the commit the image was built from." >&2
    return 1
  fi
  # The command also lists the images of depends_on services (mysql); the
  # service's own image is the one named <project>-<service>.
  image=$(docker compose config --images "$service" | grep -E -- "-${service}\$" | head -n 1) || true
  if [ -z "$image" ]; then
    echo "ERROR: compose names no image for service '$service'." >&2
    return 1
  fi
  if ! label=$(docker image inspect --format '{{ index .Config.Labels "release.sha" }}' "$image" 2>/dev/null); then
    echo "ERROR: PREBUILT=1 but image '$image' does not exist. Run scripts/ship-website-image.sh on the build PC first." >&2
    return 1
  fi
  if [ "$label" != "$RELEASE_SHA" ]; then
    echo "ERROR: PREBUILT=1 but image '$image' has release.sha '${label:-<none>}', not RELEASE_SHA '$RELEASE_SHA'." >&2
    return 1
  fi
  echo "Prebuilt image '$image' carries release.sha $RELEASE_SHA."
}
