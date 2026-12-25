"""Report CVE IDs cited in a repository that are not PUBLISHED in the CVE List.

A scanner or advisory that attaches a rejected CVE to a finding is hard to defend to
whoever receives the report. This check looks every cited ID up in CVEProject/cvelistV5.

usage: python -m refcheck.cve_status PATH_TO_REPO [--paths src docs] [--cache DIR]
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import cached_json, grep_ids

CVE = r"CVE-[0-9]{4}-[0-9]{4,7}"
RAW = "https://raw.githubusercontent.com/CVEProject/cvelistV5/main/cves/{year}/{bucket}xxx/{cve}.json"


def record_url(cve: str) -> str:
    _, year, number = cve.split("-")
    return RAW.format(year=year, bucket=number[:-3] or "0", cve=cve)


def lookup(cve: str, cache: Path) -> tuple[str, str, str]:
    """Return (cve, state, note). State is PUBLISHED, REJECTED or NOT_FOUND."""
    record = cached_json(record_url(cve), cache / f"{cve}.json")
    if record is None:
        return cve, "NOT_FOUND", "not in the CVE List (reserved, unpublished or mistyped)"
    meta = record["cveMetadata"]
    if meta["state"] != "REJECTED":
        return cve, meta["state"], ""
    reasons = record["containers"]["cna"].get("rejectedReasons", [])
    reason = reasons[0]["value"] if reasons else ""
    return cve, "REJECTED", f"rejected {meta.get('dateRejected', '')[:10]}: {reason}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo")
    parser.add_argument("--paths", nargs="*", help="limit the search to these paths")
    parser.add_argument("--cache", default=".refcheck-cache/cve")
    args = parser.parse_args()

    cited = grep_ids(args.repo, CVE, args.paths)
    cache = Path(args.cache)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda c: lookup(c, cache), sorted(cited)))

    problems = [r for r in results if r[1] != "PUBLISHED"]
    for cve, state, note in problems:
        where = ", ".join(cited[cve][:3])
        more = f" (+{len(cited[cve]) - 3} more)" if len(cited[cve]) > 3 else ""
        print(f"{state:9} {cve}  {note}\n          {where}{more}")
    print(f"{len(results)} CVE IDs checked, {len(problems)} not PUBLISHED")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
