#!/usr/bin/env python3
"""Publish a rogsoft plugin .tar.gz to SourceForge FRS using rsync over SSH."""

import os
import sys
import shutil
import tempfile
import subprocess
from pathlib import Path

SF_HOST = "frs.sourceforge.net"


def get_input(name, required=True):
    value = os.environ.get(f"INPUT_{name.upper()}", "").strip()
    if required and not value:
        raise SystemExit(f"::error::Missing required input: {name}")

    return value


def is_true(value):
    return value.lower() in {"1", "true", "yes", "y", "on"}


def repo_name():
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    return repository.split("/", 1)[1] if "/" in repository else "plugin"


def run_build(workspace):
    script = Path(workspace) / "build.py"
    if not script.is_file():
        print("::notice::build.py not found, skipping build step")
        return

    print("::group::Running build.py")
    try:
        subprocess.run([sys.executable, str(script)], cwd=workspace, check=True)
    finally:
        print("::endgroup::")


def find_package(workspace, package_input):
    package_input = package_input.strip()
    path = (
        Path(workspace) / package_input
        if package_input
        else Path(workspace) / f"{repo_name()}.tar.gz"
    )
    if not path.is_file():
        raise SystemExit(
            f"::error::Plugin package not found at {path}. "
            f"Make sure build.py generates {path.name} or set the 'package' input."
        )

    return path


def stage(workspace, package, version):
    staging = Path(tempfile.mkdtemp(prefix="release-to-sf-"))
    version_dir = staging / f"v{version}"
    version_dir.mkdir(parents=True)
    shutil.copy2(package, version_dir / package.name)
    for extra in ("README.md", "LICENSE"):
        source = Path(workspace) / extra
        if source.is_file():
            shutil.copy2(source, staging / extra)

    return staging


def upload(staging, username, password, remote_base):
    env = os.environ.copy()
    env["SSHPASS"] = password
    source = f"{staging}{os.sep}"
    destination = f"{username}@{SF_HOST}:{remote_base}/"
    subprocess.run(
        [
            "rsync",
            "-avz",
            "-e",
            (
                "sshpass -e ssh -vvv "
                "-o StrictHostKeyChecking=no "
                "-o PubkeyAuthentication=no "
                "-o PreferredAuthentications=keyboard-interactive,password "
                "-o NumberOfPasswordPrompts=1 "
                "-o ConnectTimeout=30"
            ),
            source,
            destination,
        ],
        check=True,
        env=env,
    )


def main():
    version = get_input("version")
    if version.startswith("v"):
        version = version[1:]
    if not version:
        raise SystemExit(
            "::error::'version' must not be empty after stripping a leading 'v'"
        )

    sf_pass = get_input("sf_pass")
    sf_owner = get_input("sf_owner")
    sf_repo = get_input("sf_repo")
    package_input = get_input("package", required=False)
    run_build_flag = is_true(get_input("run_build", required=False) or "true")
    workspace = Path(os.environ.get("GITHUB_WORKSPACE") or os.getcwd())
    if run_build_flag:
        run_build(workspace)

    package = find_package(workspace, package_input)
    staging = stage(workspace, package, version)
    remote_base = f"/home/frs/project/{sf_repo}"
    print(f"Publishing v{version} of {sf_repo} to {SF_HOST} as {sf_owner}")
    try:
        upload(staging, sf_owner, sf_pass, remote_base)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"::error::Upload failed: {exc}") from exc

    print(
        f"::notice::v{version} published to "
        f"https://sourceforge.net/projects/{sf_repo}/files/v{version}/"
    )


if __name__ == "__main__":
    main()
