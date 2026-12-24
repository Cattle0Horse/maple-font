"""Prepare custom builds from separate upstream and fork checkouts."""

from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
from hashlib import sha256
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


def _read_object(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def _merge_config(
    base: dict[str, Any], overrides: dict[str, Any], *, path: str = ""
) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    validate_keys = bool(base)
    for key, value in overrides.items():
        full_key = f"{path}.{key}" if path else key
        if validate_keys and key not in base:
            raise ValueError(
                f"Unknown override key {full_key!r}: not present in upstream config.json"
            )
        existing = merged.get(key)
        if isinstance(value, dict):
            if existing is not None and not isinstance(existing, dict):
                raise ValueError(
                    f"Type mismatch for override key {full_key!r}: "
                    f"expected {type(existing).__name__}, got dict"
                )
            merged[key] = _merge_config(
                existing if isinstance(existing, dict) else {}, value, path=full_key
            )
        else:
            if isinstance(existing, dict):
                raise ValueError(
                    f"Type mismatch for override key {full_key!r}: "
                    f"expected dict, got {type(value).__name__}"
                )
            merged[key] = copy.deepcopy(value)
    return merged


def _published_release_exists(repository: str, tag: str) -> bool:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(
        f"https://api.github.com/repos/{repository}/releases/tags/{tag}",
        headers=headers,
    )
    try:
        with urlopen(request, timeout=30) as response:
            release = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return False
        raise
    return not release["draft"]


def prepare_build(
    source: Path, fork: Path, repository: str, *, force: bool = False
) -> dict[str, str]:
    """Apply overrides only for a build that has not already been published."""
    config = _merge_config(
        _read_object(source / "config.json"),
        _read_object(fork / "config.overrides.json"),
    )
    upstream_sha = _git(source, "rev-parse", "HEAD")
    fork_sha = _git(fork, "rev-parse", "HEAD")
    # Keep the 40-hex tag suffix consumed by the Scoop manifest.
    build_id = sha256(f"{upstream_sha}:{fork_sha}".encode()).hexdigest()[:40]
    release_tag = f"custom-{build_id}"
    needs_build = force or not _published_release_exists(repository, release_tag)
    outputs = {
        "upstream_sha": upstream_sha,
        "fork_sha": fork_sha,
        "release_tag": release_tag,
        "needs_build": str(needs_build).lower(),
    }
    if needs_build:
        metadata = {**outputs, "repository": repository}
        (source / "fork-build.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
        (source / "config.json").write_text(
            json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--source", type=Path, required=True)
    prepare.add_argument(
        "--repository", default=os.environ.get("GITHUB_REPOSITORY"), required=False
    )
    prepare.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not args.repository:
        parser.error("prepare requires --repository or GITHUB_REPOSITORY")
    outputs = prepare_build(args.source, Path.cwd(), args.repository, force=args.force)
    if output_path := os.environ.get("GITHUB_OUTPUT"):
        with Path(output_path).open("a", encoding="utf-8") as output:
            output.writelines(f"{key}={value}\n" for key, value in outputs.items())


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.stderr or error.stdout or str(error)) from error
