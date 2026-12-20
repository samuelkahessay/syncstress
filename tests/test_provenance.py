"""Provenance: every material claim is tied to a real record, and the checker catches tampering."""
import json
import shutil
from pathlib import Path

import pytest

from syncstress import provenance as pv

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = sorted((ROOT / "docs").glob("*.md")) + [ROOT / "README.md"]


@pytest.fixture
def evidence_copy(tmp_path, monkeypatch):
    """A private copy of the evidence base to tamper with."""
    for name in ("claims.json", "sources.json", "verification_log.json", "published_values.json"):
        shutil.copy(pv.EVIDENCE / name, tmp_path / name)
    monkeypatch.setattr(pv, "EVIDENCE", tmp_path)
    return tmp_path


def _edit(path: Path, change) -> None:
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


def test_evidence_base_passes_every_offline_rule():
    assert pv.check_offline() == []


def test_every_finding_has_a_quote_that_matched_its_fetched_record():
    claims = pv.load("claims.json")
    log = {r["claim"]: r for r in pv.load("verification_log.json")["records"]}
    findings = [c for c in claims if c["kind"] == "finding"]
    assert len(findings) >= 60
    for c in findings:
        rec = log[c["id"]]
        assert rec["status"] == "match", c["id"]
        assert rec["quote_hash"] == pv.quote_hash(c["quote"]), c["id"]
        assert rec["record_chars"] > 500, c["id"]


def test_every_published_number_was_reread_from_the_paper():
    spec = pv.load("published_values.json")["values"]
    checked = {r["key"]: r for r in pv.load("verification_log.json")["published_values"]}
    assert len(spec) >= 30
    for e in spec:
        assert checked[e["key"]]["status"] == "match", e["key"]
        assert checked[e["key"]]["value"] == e["value"], e["key"]


def test_inferences_and_gaps_are_labelled_and_carry_no_quote():
    for c in pv.load("claims.json"):
        if c["kind"] != "finding":
            assert c["basis"] and "quote" not in c, c["id"]


def test_sources_are_real_addressable_records():
    for s in pv.load("sources.json"):
        assert s["url"].startswith("https://"), s["id"]
        assert s.get("pmid") or s.get("doi") or s["access"] == "page", s["id"]
        assert s["design"] and s["sample"] and s["limitations"], s["id"]
        if s["access"] != "page":
            assert s.get("citation_from"), f"{s['id']}: citation was not built from a bibliographic record"


def test_a_changed_quote_is_caught(evidence_copy):
    def change(claims):
        claims[0]["quote"] = claims[0]["quote"].replace("2.53", "2.35")

    _edit(evidence_copy / "claims.json", change)
    assert any("C-LAN-01: quote changed" in p for p in pv.check_offline())


def test_a_quote_moved_to_another_source_is_caught(evidence_copy):
    """The quote was matched against one source's record. The same words filed under another source prove nothing."""
    def change(claims):
        claim = next(c for c in claims if c["id"] == "C-LAN-01")
        claim["sources"] = [other_source]

    other_source = next(s["id"] for s in pv.load("sources.json") if s["id"] != "lan2024")
    _edit(evidence_copy / "claims.json", change)
    assert any("C-LAN-01: source, origin or source address changed" in p for p in pv.check_offline())


def test_a_changed_source_address_or_origin_is_caught(evidence_copy):
    def move(sources):
        next(s for s in sources if s["id"] == "lan2024")["url"] = "https://example.org/another-paper"

    _edit(evidence_copy / "sources.json", move)
    assert any("C-LAN-01: source, origin or source address changed" in p for p in pv.check_offline())


def test_a_changed_record_identifier_is_caught(evidence_copy):
    """Same address, another PubMed Central record: the quote was never matched against that one."""
    claim = next(c for c in pv.load("claims.json") if c["id"] == "C-LAN-01")
    field = {"pubmed": "pmid", "pmc": "pmcid", "crossref": "doi"}[claim["quote_from"]]

    def swap(sources):
        next(s for s in sources if s["id"] == "lan2024")[field] = "PMC1" if field == "pmcid" else "1"

    _edit(evidence_copy / "sources.json", swap)
    assert any("C-LAN-01: source, origin or source address changed" in p for p in pv.check_offline())


def test_published_numbers_refiled_under_another_source_are_caught(evidence_copy):
    def refile(spec):
        spec["source"], spec["origin"] = "somers2025", "pubmed"

    _edit(evidence_copy / "published_values.json", refile)
    assert any("published values: the source, record or address" in p for p in pv.check_offline())


def test_a_changed_published_number_is_caught(evidence_copy):
    def change(spec):
        next(e for e in spec["values"] if e["key"] == "b_interaction")["value"] = -6.70

    _edit(evidence_copy / "published_values.json", change)
    assert any("published value b_interaction: value or locator changed" in p for p in pv.check_offline())


def test_a_flipped_sign_in_a_published_number_is_caught(evidence_copy):
    def change(spec):
        entry = next(e for e in spec["values"] if e["key"] == "b_interaction")
        entry["value"] = -entry["value"]

    _edit(evidence_copy / "published_values.json", change)
    assert any("published value b_interaction" in p for p in pv.check_offline())


def test_a_moved_locator_is_caught(evidence_copy):
    def change(spec):
        entry = next(e for e in spec["values"] if "index" in e["where"])
        entry["where"]["index"] += 1

    _edit(evidence_copy / "published_values.json", change)
    assert any("value or locator changed" in p for p in pv.check_offline())


def test_an_unverified_finding_is_caught(evidence_copy):
    def change(log):
        log["records"] = [r for r in log["records"] if r["claim"] != "C-SYN-01"]

    _edit(evidence_copy / "verification_log.json", change)
    assert any("C-SYN-01: quote has never been checked" in p for p in pv.check_offline())


def test_a_finding_without_a_source_and_an_inference_with_a_quote_are_caught(evidence_copy):
    def change(claims):
        by_id = {c["id"]: c for c in claims}
        by_id["C-SYN-03"]["sources"] = []
        by_id["C-AUD-01"]["quote"] = "made to look like a finding"
        by_id["C-NOV-01"]["basis"] = ""

    _edit(evidence_copy / "claims.json", change)
    problems = pv.check_offline()
    assert any("C-SYN-03: a finding cites exactly one source" in p for p in problems)
    assert any("C-AUD-01: only findings carry quotes" in p for p in problems)
    assert any("C-NOV-01: an inference or gap must state its basis" in p for p in problems)


RECORD = """<article><body><p>The interaction was <italic>B</italic> = \u22127.60, SE = 2.53.</p>
<table-wrap><label>Table 2</label><table>
<tr><th>Coefficient</th><th>Estimate</th><th>SE</th></tr>
<tr><td>MDS*RSA synchrony</td><td>\u22127.60</td><td>2.53 **</td></tr>
</table></table-wrap></body></article>"""


def test_quote_matching_is_exact_after_whitespace_only():
    text = pv._xml_text(RECORD, None)
    assert pv.normalize("B = \u22127.60,\u00a0SE  = 2.53") in text
    assert pv.normalize("B = \u22127.60, SE = 2.35") not in text
    assert pv.normalize("B = -7.60, SE = 2.53") not in text  # a hyphen is not the printed minus sign


def test_published_value_check_reads_the_cell_and_rejects_a_wrong_number():
    tables = pv.table_cells(RECORD)
    where = {"table": "Table 2", "row": "MDS*RSA synchrony", "occurrence": 0, "column": 1}
    assert pv.check_published_value({"value": -7.60, "where": where}, tables, "") == "match"
    assert pv.check_published_value({"value": -6.70, "where": where}, tables, "").startswith("cell-reads")
    assert pv.check_published_value({"value": 2.53, "where": {**where, "column": 2}}, tables, "") == "match"
    assert pv.check_published_value({"value": 1.0, "where": {**where, "row": "absent"}}, tables, "") == "row-not-found"


def test_a_number_in_a_sentence_is_matched_by_sign_and_position():
    """Regression tests for a checker that once matched magnitudes anywhere in the sentence."""
    text = pv._xml_text(RECORD, None)
    quote = "B = \u22127.60, SE = 2.53"

    def status(value, index):
        where = {"text": quote} if index is None else {"text": quote, "index": index}
        return pv.check_published_value({"value": value, "where": where}, {}, text)

    assert pv.signed_numbers(pv.normalize(quote)) == [-7.60, 2.53]
    assert status(-7.60, 0) == "match" and status(2.53, 1) == "match"
    assert status(7.60, 0) == "sentence-reads--7.6"  # the sign is part of the number
    assert status(2.53, 0) == "sentence-reads--7.6"  # the right number at the wrong position
    assert status(-7.60, 1) == "sentence-reads-2.53"
    assert status(2.53, None) == "no-index-for-sentence"
    assert status(2.53, 2) == "index-outside-sentence"
    assert pv.check_published_value({"value": 1.0, "where": {"text": "not in the record", "index": 0}}, {}, text) == "sentence-not-found"


def test_a_table_cell_is_matched_by_sign():
    tables = pv.table_cells(RECORD)
    where = {"table": "Table 2", "row": "MDS*RSA synchrony", "occurrence": 0, "column": 1}
    assert pv.check_published_value({"value": 7.60, "where": where}, tables, "").startswith("cell-reads")


def test_every_sentence_locator_in_the_inventory_states_a_position():
    for e in pv.load("published_values.json")["values"]:
        if "text" in e["where"]:
            assert isinstance(e["where"].get("index"), int), e["key"]


@pytest.mark.parametrize("doc", DOCUMENTS, ids=lambda p: p.name)
def test_every_claim_cited_in_a_document_exists(doc):
    known = {c["id"] for c in pv.load("claims.json")}
    missing = pv.cited_ids(doc.read_text()) - known
    assert not missing, f"{doc.name} cites unknown claims: {sorted(missing)}"


def test_the_scientific_case_rests_on_cited_claims():
    cited = pv.cited_ids((ROOT / "docs" / "scientific_case.md").read_text())
    assert len(cited) >= 40
    challenges = {c["id"] for c in pv.load("claims.json") if c["stance"] == "challenges"}
    assert len(cited & challenges) >= 15, "the case must engage the evidence against it"


@pytest.mark.network
def test_quotes_still_match_live_records():
    log = pv.verify_online()
    assert all(r["status"] == "match" for r in log["records"])
    assert all(r["status"] == "match" for r in log["published_values"])
