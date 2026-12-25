"""Report MITRE ATLAS IDs cited in a repository that the current ATLAS release no longer has.

ATLAS moves and retires technique IDs between monthly releases. This check compares every
AML.* ID in a repository with an ATLAS YAML file (dist/ATLAS-latest.yaml from
mitre-atlas/atlas-data) and, for markdown links, compares the link text with the current name.

usage: python -m refcheck.atlas_ids PATH_TO_REPO ATLAS_YAML [--paths docs]
"""

from __future__ import annotations

import argparse
import re
import subprocess

import yaml

from .common import grep_ids

ATLAS_ID = r"AML\.(T|TA|M|CS)[0-9]{4}(\.[0-9]{3})?"
KINDS = ("tactics", "techniques", "mitigations", "case-studies")


def load_names(atlas_yaml: str) -> tuple[dict[str, str], str]:
    with open(atlas_yaml, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    names: dict[str, str] = {}
    for kind in KINDS:
        for atlas_id, obj in data.get(kind, {}).items():
            names[atlas_id] = obj["name"]
    return names, str(data.get("collection", {}).get("version", "unknown"))


def full_name(atlas_id: str, names: dict[str, str]) -> str:
    """Sub-techniques are usually written 'Parent: Child'."""
    if atlas_id.count(".") == 2:
        parent = atlas_id.rsplit(".", 1)[0]
        if parent in names:
            return f"{names[parent]}: {names[atlas_id]}"
    return names[atlas_id]


def link_titles(repo: str, paths: list[str] | None) -> list[tuple[str, str, str]]:
    """Return (location, link text, ATLAS id) for markdown links to atlas.mitre.org."""
    cmd = ["git", "-C", repo, "grep", "-IEn", r"atlas\.mitre\.org/[a-z-]+/AML\."]
    if paths:
        cmd += ["--", *paths]
    out = subprocess.run(cmd, capture_output=True, text=True, check=False).stdout
    rx = re.compile(r"\[([^\]]+)\]\(https?://atlas\.mitre\.org/[a-z-]+/(" + ATLAS_ID + r")/?\)")
    rows = []
    for line in out.splitlines():
        path, lineno, text = line.split(":", 2)
        for match in rx.finditer(text):
            rows.append((f"{path}:{lineno}", match.group(1), match.group(2)))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo")
    parser.add_argument("atlas_yaml")
    parser.add_argument("--paths", nargs="*")
    args = parser.parse_args()

    names, version = load_names(args.atlas_yaml)
    cited = grep_ids(args.repo, ATLAS_ID, args.paths)
    retired = sorted(i for i in cited if i not in names)
    for atlas_id in retired:
        print(f"RETIRED  {atlas_id}  {', '.join(cited[atlas_id][:3])}")

    renamed = 0
    for where, text, atlas_id in link_titles(args.repo, args.paths):
        if atlas_id not in names:
            continue
        shown = re.sub(r"^MITRE ATLAS[:\s-]*", "", text)
        shown = re.sub(r"^sec\.\s*" + ATLAS_ID + r":\s*", "", shown)
        shown = re.sub(r"\s*\(" + ATLAS_ID + r"\)\s*$", "", shown).strip()
        current = {names[atlas_id].lower(), full_name(atlas_id, names).lower()}
        if shown and shown.lower() not in current:
            renamed += 1
            print(
                f"RENAMED  {atlas_id}  link says '{shown}', ATLAS {version} says '{full_name(atlas_id, names)}'  {where}"
            )

    print(
        f"{len(cited)} ATLAS IDs checked against ATLAS {version}: {len(retired)} retired, {renamed} link titles differ"
    )
    return 1 if retired or renamed else 0


if __name__ == "__main__":
    raise SystemExit(main())
