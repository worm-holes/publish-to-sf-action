#!/usr/bin/env bash
set -euo pipefail

required_inputs=(VERSION SF_PASS SF_OWNER SF_REPO PACKAGE)
for name in "${required_inputs[@]}"; do
  if [[ -z "${!name:-}" ]]; then
    echo "::error::Missing required input: ${name,,}"
    exit 1
  fi
done

if [[ "$VERSION" == v* ]]; then
  VERSION="${VERSION#v}"
fi
if [[ -z "$VERSION" || ! "$VERSION" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "::error::'version' must contain only letters, numbers, dots, underscores, or hyphens"
  exit 1
fi
if [[ "$SF_REPO" == */* || "$SF_REPO" == *:* ]]; then
  echo "::error::'sf_repo' must be a SourceForge project name, not a path"
  exit 1
fi

WORKSPACE="${GITHUB_WORKSPACE:-$PWD}"
RUN_BUILD="${RUN_BUILD:-true}"
if [[ "${RUN_BUILD,,}" != "false" && "${RUN_BUILD,,}" != "0" && "${RUN_BUILD,,}" != "no" ]]; then
  if [[ -f "$WORKSPACE/build.py" ]]; then
    echo "::group::Running build.py"
    (cd "$WORKSPACE" && python build.py)
    echo "::endgroup::"
  else
    echo "::notice::build.py not found, skipping build step"
  fi
fi

if [[ "$PACKAGE" == /* ]]; then
  PACKAGE_PATH="$PACKAGE"
else
  PACKAGE_PATH="$WORKSPACE/$PACKAGE"
fi
if [[ ! -f "$PACKAGE_PATH" ]]; then
  echo "::error::Plugin package not found at $PACKAGE_PATH"
  exit 1
fi

STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT
mkdir -p "$STAGING/v$VERSION"
cp "$PACKAGE_PATH" "$STAGING/v$VERSION/"
for file in LICENSE README.md; do
  if [[ -f "$WORKSPACE/$file" ]]; then
    cp "$WORKSPACE/$file" "$STAGING/"
  fi
done

REMOTE_BASE="/home/frs/project/$SF_REPO"
echo "Publishing v$VERSION of $SF_REPO to frs.sourceforge.net as $SF_OWNER"
export SSHPASS="$SF_PASS"
unset SF_PASS
sshpass -e rsync -avz -e "ssh -o StrictHostKeyChecking=no" \
  "$STAGING/" "$SF_OWNER@frs.sourceforge.net:$REMOTE_BASE/"

echo "::notice::v$VERSION published to https://sourceforge.net/projects/$SF_REPO/files/v$VERSION/"
