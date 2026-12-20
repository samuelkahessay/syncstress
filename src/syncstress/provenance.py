"""Provenance checks for the evidence base.

Two layers:

check_offline()
    Structural rules that need no network. Every claim that reports a published
    finding must name a source and carry a verbatim quote. Every claim that is
    this project's own reasoning must say so and name what it rests on. Every
    quoted claim must have an entry in evidence/verification_log.json whose
    hash matches the quote as it stands now.

verify_online()
    Refetches each source record from NCBI (PubMed abstract or PMC full text),
    Crossref, or the public web page, and checks that each quote is an exact
    substring after whitespace is collapsed. Writes verification_log.json.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "evidence"
CACHE = EVIDENCE / "cache"
USER_AGENT = "syncstress-provenance/0.1"

KINDS = {"finding", "inference", "gap"}
STANCES = {"supports", "challenges", "context"}
QUOTE_ORIGINS = {"pubmed", "pmc", "crossref", "page"}
NODES = {"H1", "A1", "A2", "A3", "A4", "A5", "NEURO", "DESIGN", "CONTEXT"}


def load(name: str):
    return json.loads((EVIDENCE / name).read_text())


def normalize(text: str) -> str:
    """Collapse every run of whitespace, including non-breaking spaces, to one space."""
    return re.sub(r"\s+", " ", html.unescape(text).replace("\u00a0", " ").replace("\u2009", " ")).strip()


def quote_hash(quote: str) -> str:
    return hashlib.sha256(normalize(quote).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ offline


def check_offline() -> list[str]:
    problems: list[str] = []
    sources = {s["id"]: s for s in load("sources.json")}
    claims = load("claims.json")
    log_path = EVIDENCE / "verification_log.json"
    raw_log = json.loads(log_path.read_text()) if log_path.exists() else {}
    log = {r["claim"]: r for r in raw_log.get("records", [])}
    checked_values = {r["key"]: r for r in raw_log.get("published_values", [])}
    spec = load("published_values.json")
    if raw_log.get("published_values_from") != published_values_origin(spec, sources):
        problems.append("published values: the source, record or address they are read from changed since they were last checked")
    for e in load("published_values.json")["values"]:
        rec = checked_values.get(e["key"])
        if rec is None:
            problems.append(f"published value {e['key']}: never checked against the paper")
        elif rec["value"] != e["value"] or rec.get("where") != e["where"]:
            problems.append(f"published value {e['key']}: value or locator changed since it was last checked")
        elif rec["status"] != "match":
            problems.append(f"published value {e['key']}: {rec['status']}")

    for sid, s in sources.items():
        for field in ("citation", "url", "design", "sample", "limitations", "access"):
            if not s.get(field):
                problems.append(f"source {sid}: missing {field}")
        if not (s.get("pmid") or s.get("doi") or s.get("access") == "page"):
            problems.append(f"source {sid}: needs a PMID or DOI unless it is a web page")
        if not str(s.get("url", "")).startswith("https://"):
            problems.append(f"source {sid}: url must be https")

    seen = set()
    for c in claims:
        cid = c.get("id", "?")
        if cid in seen:
            problems.append(f"claim {cid}: duplicate id")
        seen.add(cid)
        if c.get("kind") not in KINDS:
            problems.append(f"claim {cid}: kind must be one of {sorted(KINDS)}")
        if c.get("stance") not in STANCES:
            problems.append(f"claim {cid}: stance must be one of {sorted(STANCES)}")
        if not c.get("statement"):
            problems.append(f"claim {cid}: empty statement")
        if not c.get("nodes") or not set(c["nodes"]) <= NODES:
            problems.append(f"claim {cid}: nodes must be a non-empty subset of {sorted(NODES)}")
        for sid in c.get("sources", []):
            if sid not in sources:
                problems.append(f"claim {cid}: unknown source {sid}")
        if c.get("kind") == "finding":
            if len(c.get("sources", [])) != 1:
                problems.append(f"claim {cid}: a finding cites exactly one source")
            if not c.get("quote") or c.get("quote_from") not in QUOTE_ORIGINS:
                problems.append(f"claim {cid}: a finding needs a verbatim quote and its origin")
            rec = log.get(cid)
            if rec is None:
                problems.append(f"claim {cid}: quote has never been checked against its source")
            elif rec["quote_hash"] != quote_hash(c.get("quote", "")):
                problems.append(f"claim {cid}: quote changed since it was last checked")
            elif (
                [rec.get("source")] != c.get("sources") or rec.get("origin") != c.get("quote_from")
                or rec.get("source_url") != sources.get(rec.get("source"), {}).get("url")
                or rec.get("retrieved_by") != retrieval_key(sources.get(rec.get("source"), {}), rec.get("origin"))
            ):
                # The quote was matched against one record of one source. Pointing the claim elsewhere voids that.
                problems.append(f"claim {cid}: source, origin or source address changed since the quote was last checked")
            elif rec["status"] != "match" and not c.get("unverified_reason"):
                problems.append(f"claim {cid}: quote check status is {rec['status']} with no stated reason")
        else:
            if c.get("quote"):
                problems.append(f"claim {cid}: only findings carry quotes")
            if not c.get("basis"):
                problems.append(f"claim {cid}: an inference or gap must state its basis")
    return problems


def cited_ids(markdown: str) -> set[str]:
    """Claim ids cited in a document as [C-...] tags."""
    return set(re.findall(r"\[(C-[A-Z0-9-]+)\]", markdown))


# ------------------------------------------------------------------- online


def _curl(url: str) -> str:
    out = subprocess.run(
        ["curl", "-sS", "-L", "-m", "60", "-A", USER_AGENT, url], capture_output=True, text=True, check=False
    )
    return out.stdout


def _cached(key: str, url: str) -> str:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / key
    if path.exists() and path.stat().st_size > 200:
        return path.read_text()
    text = _curl(url)
    time.sleep(0.4)  # stay under the NCBI rate limit for anonymous clients
    path.write_text(text)
    return text


def _xml_text(xml: str, tags: tuple[str, ...] | None) -> str:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ""
    # Two renderings, because inline markup (italics, citations) may or may not
    # be separated from its neighbours by a space in the source XML.
    if tags is None:
        return normalize("".join(root.itertext())) + " \u2016 " + normalize(" ".join(root.itertext()))
    els = [el for tag in tags for el in root.iter(tag)]
    tight = " ".join("".join(el.itertext()) for el in els)
    loose = " ".join(" ".join(el.itertext()) for el in els)
    return normalize(tight) + " \u2016 " + normalize(loose)


def retrieval_key(source: dict, origin: str) -> str:
    """What the record was fetched by. A changed identifier means a different record, even at the same address."""
    field = {"pubmed": "pmid", "pmc": "pmcid", "crossref": "doi", "page": "url"}[origin]
    return f"{field}:{source.get(field)}"


def record_text(source: dict, origin: str) -> str:
    """The text a quote is checked against, for one source and one origin."""
    eutils = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    if origin == "pubmed":
        xml = _cached(f"pubmed_{source['pmid']}.xml", f"{eutils}?db=pubmed&id={source['pmid']}&retmode=xml")
        return _xml_text(xml, ("ArticleTitle", "AbstractText"))
    if origin == "pmc":
        num = source["pmcid"].removeprefix("PMC")
        xml = _cached(f"pmc_{num}.xml", f"{eutils}?db=pmc&id={num}&retmode=xml")
        return _xml_text(xml, None)
    if origin == "crossref":
        raw = _cached(f"crossref_{hashlib.md5(source['doi'].encode()).hexdigest()}.json",
                      f"https://api.crossref.org/works/{source['doi']}")
        try:
            msg = json.loads(raw)["message"]
        except (json.JSONDecodeError, KeyError):
            return ""
        return normalize(re.sub(r"<[^>]+>", " ", " ".join(msg.get("title", [])) + " " + msg.get("abstract", "")))
    if origin == "page":
        raw = _cached(f"page_{hashlib.md5(source['url'].encode()).hexdigest()}.html", source["url"])
        raw = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
        return normalize(re.sub(r"<[^>]+>", " ", raw))
    raise ValueError(origin)


SIGNED_NUMBER = re.compile(r"[-\u2212]?\d*\.?\d+")


def signed_numbers(text: str) -> list[float]:
    """Every number in a string, in order, keeping its sign (ASCII or typographic minus)."""
    return [float(t.replace("\u2212", "-")) for t in SIGNED_NUMBER.findall(text.replace(",", ""))]


def _number(cell: str) -> float | None:
    """The number printed in a table cell, ignoring significance marks."""
    found = signed_numbers(cell)
    return found[0] if found else None


def table_cells(pmc_xml: str) -> dict[str, list[list[str]]]:
    """Each table in a PMC record as rows of cell strings, keyed by its label."""
    try:
        root = ET.fromstring(pmc_xml)
    except ET.ParseError:
        return {}
    tables = {}
    for wrap in root.iter("table-wrap"):
        label = wrap.find("label")
        rows = [[normalize("".join(c.itertext())) for c in tr if c.tag in ("td", "th")] for tr in wrap.iter("tr")]
        tables[normalize("".join(label.itertext())) if label is not None else f"table {len(tables) + 1}"] = rows
    return tables


def check_published_value(entry: dict, tables: dict, text: str) -> str:
    """Status of one number the audit takes from the paper: 'match' or the reason it is not."""
    where = entry["where"]
    if "text" in where:
        snippet = normalize(where["text"])
        if snippet not in text:
            return "sentence-not-found"
        # The sentence must print this exact signed value at the stated position.
        shown = signed_numbers(snippet)
        index = where.get("index")
        if index is None:
            return "no-index-for-sentence"
        if index >= len(shown):
            return "index-outside-sentence"
        return "match" if abs(shown[index] - entry["value"]) < 1e-9 else f"sentence-reads-{shown[index]:g}"
    rows = [r for r in tables.get(where["table"], []) if r and r[0] == where["row"]]
    if len(rows) <= where["occurrence"]:
        return "row-not-found"
    row = rows[where["occurrence"]]
    if len(row) <= where["column"]:
        return "cell-not-found"
    printed = _number(row[where["column"]])
    return "match" if printed is not None and abs(printed - entry["value"]) < 1e-9 else f"cell-reads-{row[where['column']]}"


def published_values_origin(spec: dict, sources: dict) -> dict | None:
    """Which record the published numbers were read from. Bound into the log so the numbers cannot be re-filed under another source."""
    src = sources.get(spec["source"])
    if src is None:
        return None
    return {"source": src["id"], "origin": spec["origin"], "source_url": src["url"], "retrieved_by": retrieval_key(src, spec["origin"])}


def verify_published_values(sources: dict) -> list[dict]:
    spec = load("published_values.json")
    src = sources[spec["source"]]
    text = record_text(src, spec["origin"])
    num = src["pmcid"].removeprefix("PMC")
    tables = table_cells((CACHE / f"pmc_{num}.xml").read_text()) if text else {}
    return [
        {"key": e["key"], "value": e["value"], "where": e["where"],
         "status": check_published_value(e, tables, text) if text else "record-not-retrieved"}
        for e in spec["values"]
    ]


def verify_online() -> dict:
    sources = {s["id"]: s for s in load("sources.json")}
    records = []
    for c in load("claims.json"):
        if c.get("kind") != "finding":
            continue
        src = sources[c["sources"][0]]
        text = record_text(src, c["quote_from"])
        if not text:
            status = "record-not-retrieved"
        elif normalize(c["quote"]) in text:
            status = "match"
        else:
            status = "quote-not-found"
        records.append(
            {
                "claim": c["id"],
                "source": src["id"],
                "origin": c["quote_from"],
                "source_url": src["url"],
                "retrieved_by": retrieval_key(src, c["quote_from"]),
                "quote_hash": quote_hash(c["quote"]),
                "record_sha256": hashlib.sha256(text.encode()).hexdigest()[:16],
                "record_chars": len(text),
                "status": status,
            }
        )
    log = {
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "records": records,
        "published_values_from": published_values_origin(load("published_values.json"), sources),
        "published_values": verify_published_values(sources),
    }
    (EVIDENCE / "verification_log.json").write_text(json.dumps(log, indent=1) + "\n")
    return log
