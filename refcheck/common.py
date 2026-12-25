"""Shared helpers: find identifiers in a git checkout and fetch reference data."""

from __future__ import annotations

import json
import re
import subprocess
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

SKIP_PATH = re.compile(r"(^|/)(node_modules|vendor|dist|\.git)(/|$)")


def grep_ids(repo: str, pattern: str, paths: list[str] | None = None) -> dict[str, list[str]]:
    """Return {identifier: ["file:line", ...]} for every regex match in tracked text files."""
    cmd = ["git", "-C", repo, "grep", "-IEn", pattern]
    if paths:
        cmd += ["--", *paths]
    out = subprocess.run(cmd, capture_output=True, text=True, check=False).stdout
    found: dict[str, list[str]] = defaultdict(list)
    rx = re.compile(pattern)
    for line in out.splitlines():
        try:
            path, lineno, text = line.split(":", 2)
        except ValueError:
            continue
        if SKIP_PATH.search(path):
            continue
        for match in rx.finditer(text):
            found[match.group(0)].append(f"{path}:{lineno}")
    return found


def fetch(url: str, timeout: int = 30) -> bytes | None:
    """GET a URL. Returns None on 404, raises on other errors."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def cached_json(url: str, cache: Path) -> dict | None:
    """Fetch JSON once and keep it on disk."""
    if cache.exists():
        return json.loads(cache.read_text())
    data = fetch(url)
    if data is None:
        return None
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return json.loads(data)
