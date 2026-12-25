"""Compare the arXiv link in metadata files with the title arXiv returns for that ID.

Written for registries that keep one YAML file per item with `title` and `arxiv` fields
(for example an eval.yaml per benchmark). It prints the pairs where no distinctive word of
the item's name or title appears in the paper's title or abstract. Those are candidates
to read by hand, not verdicts.

usage: python -m refcheck.arxiv_titles PATH_TO_REPO [--glob '**/eval.yaml']
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET

import yaml

API = "https://export.arxiv.org/api/query?max_results=100&id_list="
ATOM = {"a": "http://www.w3.org/2005/Atom"}
ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5})")
STOP = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "benchmark",
    "bench",
    "eval",
    "evals",
    "evaluation",
    "evaluating",
    "model",
    "models",
    "language",
    "large",
    "llm",
    "llms",
    "test",
    "tests",
}


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 3 and w not in STOP}


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def mismatch(name: str, title: str, paper_title: str, abstract: str) -> str | None:
    """Return why an item and its linked paper look unrelated, or None if they look related."""
    spaced_name = name.replace("_", " ").replace("-", " ")
    item_numbers = set(re.findall(r"\b\d+\b", spaced_name))
    paper_numbers = set(re.findall(r"\b\d+\b", paper_title))
    if item_numbers and paper_numbers and not item_numbers & paper_numbers:
        return "version number differs"
    if squash(name) in squash(paper_title):
        return None
    item_words, paper_words = words(title), words(paper_title)
    if item_words and paper_words:
        overlap = len(item_words & paper_words) / min(len(item_words), len(paper_words))
        if overlap < 0.3:
            return "titles share few words"
        return None
    haystack = squash(paper_title + " " + abstract)
    if any(key in haystack for key in words(spaced_name)):
        return None
    return "name not found in the paper"


def fetch_titles(ids: list[str]) -> dict[str, tuple[str, str]]:
    """Return {arxiv_id: (title, abstract)} using the public arXiv API, 40 IDs per call."""
    found: dict[str, tuple[str, str]] = {}
    for start in range(0, len(ids), 40):
        chunk = ids[start : start + 40]
        with urllib.request.urlopen(API + ",".join(chunk), timeout=60) as resp:
            feed = ET.fromstring(resp.read())
        for entry in feed.findall("a:entry", ATOM):
            match = ARXIV_ID.search(entry.find("a:id", ATOM).text)
            if not match:
                continue
            title = re.sub(r"\s+", " ", entry.find("a:title", ATOM).text).strip()
            summary = re.sub(r"\s+", " ", entry.find("a:summary", ATOM).text).strip()
            found[match.group(1)] = (title, summary)
        time.sleep(3)  # arXiv asks for a pause between API calls
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo")
    parser.add_argument("--glob", default="**/eval.yaml")
    args = parser.parse_args()

    items = []
    for path in sorted(glob.glob(os.path.join(args.repo, args.glob), recursive=True)):
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        match = ARXIV_ID.search(str(data.get("arxiv") or ""))
        if match:
            name = os.path.basename(os.path.dirname(path))
            items.append((os.path.relpath(path, args.repo), name, data.get("title") or "", match.group(1)))

    titles = fetch_titles(sorted({i[3] for i in items}))
    candidates = 0
    for path, name, title, arxiv_id in items:
        if arxiv_id not in titles:
            print(f"NOT-FOUND  {arxiv_id}  {path}")
            candidates += 1
            continue
        paper_title, abstract = titles[arxiv_id]
        reason = mismatch(name, title, paper_title, abstract)
        if reason is None:
            continue
        candidates += 1
        print(
            f"READ       {path}  ({reason})\n           item:  {title or name}\n           paper: {arxiv_id} {paper_title}"
        )
    print(f"{len(items)} files with an arXiv link, {len(titles)} unique papers, {candidates} to read by hand")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
