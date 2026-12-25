import json
import subprocess

import yaml

from refcheck import arxiv_titles, atlas_ids, cve_status
from refcheck.common import grep_ids


def make_repo(tmp_path, files):
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return str(tmp_path)


def test_grep_ids_finds_tracked_matches_and_skips_vendor(tmp_path):
    repo = make_repo(
        tmp_path,
        {"docs/a.md": "see CVE-2024-5480 and CVE-2022-45907\n", "vendor/x.md": "CVE-1999-0001\n"},
    )
    found = grep_ids(repo, cve_status.CVE)
    assert set(found) == {"CVE-2024-5480", "CVE-2022-45907"}
    assert found["CVE-2024-5480"] == ["docs/a.md:1"]


def test_record_url_buckets():
    assert cve_status.record_url("CVE-2024-5480").endswith("/cves/2024/5xxx/CVE-2024-5480.json")
    assert cve_status.record_url("CVE-2026-126974").endswith("/cves/2026/126xxx/CVE-2026-126974.json")
    assert cve_status.record_url("CVE-2019-0708").endswith("/cves/2019/0xxx/CVE-2019-0708.json")


def test_lookup_reads_rejected_state_from_cache(tmp_path):
    record = {
        "cveMetadata": {"state": "REJECTED", "dateRejected": "2024-10-02T15:34:29.781Z"},
        "containers": {"cna": {"rejectedReasons": [{"value": "withdrawn"}]}},
    }
    (tmp_path / "CVE-2024-5480.json").write_text(json.dumps(record))
    cve, state, note = cve_status.lookup("CVE-2024-5480", tmp_path)
    assert (cve, state) == ("CVE-2024-5480", "REJECTED")
    assert note == "rejected 2024-10-02: withdrawn"


def test_atlas_names_and_subtechnique_full_name(tmp_path):
    atlas = {
        "collection": {"version": "2026.12"},
        "tactics": {},
        "mitigations": {},
        "case-studies": {},
        "techniques": {
            "AML.T0137": {"name": "Training Data Information from AI Models"},
            "AML.T0137.000": {"name": "Infer Membership"},
        },
    }
    path = tmp_path / "atlas.yaml"
    path.write_text(yaml.safe_dump(atlas))
    names, version = atlas_ids.load_names(str(path))
    assert version == "2026.12"
    assert "AML.T0024.000" not in names
    assert atlas_ids.full_name("AML.T0137.000", names) == "Training Data Information from AI Models: Infer Membership"


def test_arxiv_mismatch_rules():
    cse1 = "Purple Llama CyberSecEval: A Secure Coding Benchmark for Language Models"
    cse2 = "CyberSecEval 2: A Wide-Ranging Cybersecurity Evaluation Suite for Large Language Models"
    cse3 = "CYBERSECEVAL 3: Advancing the Evaluation of Cybersecurity Risks and Capabilities in Large Language Models"
    assert arxiv_titles.mismatch("cyberseceval_3", cse3, cse1, "") == "titles share few words"
    assert arxiv_titles.mismatch("cyberseceval_4", "CyberSecEval 4", cse2, "") == "version number differs"
    assert arxiv_titles.mismatch("cyberseceval_2", "CyberSecEval_2", cse2, "") is None
    assert arxiv_titles.mismatch("cyberseceval_3", cse3, cse3, "") is None
