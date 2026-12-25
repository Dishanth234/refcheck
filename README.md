# refcheck

Small checkers that compare the security and research references a repository cites
with the official source for each one.

Security tools, standards and benchmarks cite identifiers they do not own: CVE numbers,
MITRE ATLAS and ATT&CK technique IDs, arXiv papers. Those sources change after the
citation is written. A CVE gets rejected, a technique is moved to a new ID, a link is
pasted from the wrong paper. Nothing breaks when that happens, so nobody notices.

Each checker reads a git checkout, pulls the current data from the source, and prints
the citations that no longer match. The output is a list to read by hand. A flagged
line is a question for the maintainers, and some of them have a good answer.

## Checkers

| Module | Compares | Against |
|---|---|---|
| `refcheck.cve_status` | Every CVE ID in the repository | Record state in the CVE List (`CVEProject/cvelistV5`) |
| `refcheck.atlas_ids` | Every MITRE ATLAS ID, and the title of each ATLAS link | An ATLAS release file (`mitre-atlas/atlas-data`) |
| `refcheck.atlas_attack_refs` | The ATT&CK reference on each ATLAS object | Enterprise ATT&CK (`mitre-attack/attack-stix-data`) |
| `refcheck.arxiv_titles` | The `arxiv` link in per-item YAML metadata | The paper title from the arXiv API |

## Install

```bash
git clone https://github.com/Dishanth234/refcheck
cd refcheck
pip install -e .
```

Python 3.10 or later. The only dependency is PyYAML.

## Use

```bash
# CVE IDs that are rejected or missing from the CVE List
python -m refcheck.cve_status path/to/repo --paths src docs

# ATLAS IDs that the current release no longer has, and link titles that changed
curl -LO https://raw.githubusercontent.com/mitre-atlas/atlas-data/main/dist/ATLAS-latest.yaml
python -m refcheck.atlas_ids path/to/repo ATLAS-latest.yaml --paths docs

# ATT&CK references inside ATLAS itself
curl -LO https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json
python -m refcheck.atlas_attack_refs ATLAS-latest.yaml enterprise-attack.json

# arXiv links in per-item metadata files
python -m refcheck.arxiv_titles path/to/repo --glob '**/eval.yaml'
```

`cve_status` and `atlas_ids` exit with status 1 when they flag something, so they can
run in CI. `arxiv_titles` always exits 0, because its output needs a person to read it.

## What the checks do not tell you

- `cve_status` reads the CVE List only. It does not look at NVD, so it says nothing about
  CVSS scores. A rejected ID that sits next to its replacement as an alias is often
  deliberate.
- `atlas_ids` compares against the one ATLAS file you give it. A project that pins an
  older ATLAS release on purpose will show retired IDs that are correct for its pin.
- `arxiv_titles` uses word overlap. It misses a wrong link whose title happens to share
  words with the item, and it flags right links whose paper has an unrelated title.

## Reports made with these checks

Status as of 25 December 2026.

| Project | Report | Check | What it found |
|---|---|---|---|
| promptfoo/modelaudit | [#2385](https://github.com/promptfoo/modelaudit/issues/2385) | `cve_status` | Findings attributed to CVE-2024-5480, which its CNA rejected in October 2024. 35 other cited CVEs are published. |
| OWASP/AISVS | [#1295](https://github.com/OWASP/AISVS/issues/1295) | `atlas_ids` | 3 of 11 ATLAS references in 1.02-dev point to IDs retired in ATLAS 2026.10; 4 link titles use older names. |
| mitre-atlas/atlas-data | [#41](https://github.com/mitre-atlas/atlas-data/issues/41) | `atlas_attack_refs` | One sub-technique references a parent-level ATT&CK ID where a same-named ATT&CK sub-technique exists. |
| UKGovernmentBEIS/inspect_evals | [#3066](https://github.com/UKGovernmentBEIS/inspect_evals/issues/3066) | `arxiv_titles` | The CyberSecEval 3 eval links to the first CyberSecEval paper. |
| intuitem/ciso-assistant-community | [#5690](https://github.com/intuitem/ciso-assistant-community/issues/5690) | `atlas_ids` | The bundled ATLAS library matches release 2026.07; 7 of its technique IDs are gone in 2026.12. |

All five were open when this table was written. An open report is a claim, not a
confirmed defect.

## Tests

```bash
pip install -e '.[dev]'
pytest
ruff check .
```

The tests run offline against small fixtures.

## License

MIT
