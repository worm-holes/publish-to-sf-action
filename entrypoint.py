#!/usr/bin/env python3
"""Publish a rogsoft plugin .tar.gz to SourceForge FRS over SFTP."""

import os
import sys
import time
import shutil
import paramiko
import tempfile
import subprocess
from pathlib import Path

SF_HOST = "frs.sourceforge.net"
SF_PORT = 22
SSH_CONNECT_ATTEMPTS = 3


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


def makedirs(sftp, remote_dir):
    if remote_dir in ("", "/"):
        return
    try:
        sftp.stat(remote_dir)
    except OSError:
        makedirs(sftp, remote_dir.rsplit("/", 1)[0])
        sftp.mkdir(remote_dir)


def connect(host, username, password, port):
    attempt = 0
    while True:
        attempt += 1
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(
                host,
                port=port,
                username=username,
                password=password,
                timeout=30,
                banner_timeout=60,
                auth_timeout=30,
                allow_agent=False,
                look_for_keys=False,
            )
        except (paramiko.SSHException, OSError) as exc:
            client.close()
            is_banner_error = isinstance(
                exc, paramiko.SSHException
            ) and "Error reading SSH protocol banner" in str(exc)
            if not is_banner_error or attempt >= SSH_CONNECT_ATTEMPTS:
                raise
            delay = 2 ** (attempt - 1)
            print(
                f"::warning::SSH banner read failed; retrying connection "
                f"in {delay}s (attempt {attempt + 1}/{SSH_CONNECT_ATTEMPTS})"
            )
            time.sleep(delay)
        else:
            return client


def upload(staging, host, username, password, remote_base, port=None):
    if port is None:
        port = SF_PORT
    client = connect(host, username, password, port)
    try:
        sftp = client.open_sftp()
        try:
            makedirs(sftp, remote_base)
            for path in sorted(staging.rglob("*")):
                remote = f"{remote_base}/{path.relative_to(staging).as_posix()}"
                if path.is_dir():
                    makedirs(sftp, remote)
                else:
                    print(
                        f"Uploading {path.relative_to(staging).as_posix()} -> {remote}"
                    )
                    sftp.put(str(path), remote)
        finally:
            sftp.close()
    finally:
        client.close()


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
        upload(staging, SF_HOST, sf_owner, sf_pass, remote_base)
    except (paramiko.SSHException, OSError) as exc:
        raise SystemExit(f"::error::Upload failed: {exc}") from exc

    print(
        f"::notice::v{version} published to "
        f"https://sourceforge.net/projects/{sf_repo}/files/v{version}/"
    )


if __name__ == "__main__":
    main()
