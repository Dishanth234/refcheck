"""Check the attack-reference field of every ATLAS object against Enterprise ATT&CK.

Flags references to ATT&CK IDs that do not exist, are revoked or deprecated, and
sub-techniques whose reference points at a parent-level ATT&CK technique.

usage: python -m refcheck.atlas_attack_refs ATLAS_YAML ENTERPRISE_ATTACK_JSON
"""

from __future__ import annotations

import argparse
import json

import yaml

TYPES = ("attack-pattern", "x-mitre-tactic", "course-of-action")


def load_attack(path: str) -> dict[str, dict]:
    attack = {}
    with open(path, encoding="utf-8") as handle:
        objects = json.load(handle)["objects"]
    for obj in objects:
        if obj.get("type") not in TYPES:
            continue
        for ref in obj.get("external_references", []):
            if ref.get("source_name") == "mitre-attack":
                attack[ref["external_id"]] = obj
    return attack


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("atlas_yaml")
    parser.add_argument("attack_json")
    args = parser.parse_args()

    with open(args.atlas_yaml, encoding="utf-8") as handle:
        atlas = yaml.safe_load(handle)
    attack = load_attack(args.attack_json)
    checked = problems = 0
    for kind in ("tactics", "techniques", "mitigations"):
        for atlas_id, obj in atlas[kind].items():
            ref = obj.get("attack-reference")
            if not ref:
                continue
            checked += 1
            target = attack.get(ref["id"])
            if target is None:
                print(f"MISSING     {atlas_id} -> {ref['id']} is not in Enterprise ATT&CK")
            elif target.get("revoked") or target.get("x_mitre_deprecated"):
                print(f"REVOKED     {atlas_id} -> {ref['id']} {target['name']}")
            elif atlas_id.count(".") == 2 and "." not in ref["id"]:
                print(f"PARENT-REF  {atlas_id} {obj['name']} -> {ref['id']} {target['name']}")
            else:
                continue
            problems += 1
    print(f"{checked} references checked, {problems} flagged")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
