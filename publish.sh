#!/usr/bin/env bash
set -euo pipefail

required_inputs=(VERSION SF_SSH_KEY SF_OWNER SF_REPO PACKAGE)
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
	echo "::error::'repo' must be a SourceForge project name, not a path"
	exit 1
fi
if [[ "$SF_SSH_KEY" != *"PRIVATE KEY"* ]]; then
	echo "::error::'key' does not look like an SSH private key"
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
KEY_FILE="$(mktemp)"
trap 'rm -rf "$STAGING" "$KEY_FILE"' EXIT
printf '%s\n' "$SF_SSH_KEY" >"$KEY_FILE"
chmod 600 "$KEY_FILE"
unset SF_SSH_KEY
mkdir -p "$STAGING/v$VERSION"
cp "$PACKAGE_PATH" "$STAGING/v$VERSION/"
for file in LICENSE README.md; do
	if [[ -f "$WORKSPACE/$file" ]]; then
		cp "$WORKSPACE/$file" "$STAGING/"
	fi
done

REMOTE_BASE="/home/frs/project/$SF_REPO"
echo "Publishing v$VERSION of $SF_REPO to frs.sourceforge.net as $SF_OWNER"
rc=0
rsync -avzI --no-perms --no-owner --no-group \
-e "ssh -o StrictHostKeyChecking=no -o IdentitiesOnly=yes -i $KEY_FILE" \
"$STAGING/" "$SF_OWNER@frs.sourceforge.net:$REMOTE_BASE/" || rc=$?
if [[ $rc -eq 23 || $rc -eq 24 ]]; then
	echo "::warning::rsync finished with exit $rc: files were uploaded but some attributes could not be set on SourceForge"
elif [[ $rc -ne 0 ]]; then
	echo "::error::rsync failed with exit code $rc"
	exit $rc
fi

echo "::notice::v$VERSION published to https://sourceforge.net/projects/$SF_REPO/files/v$VERSION/"
