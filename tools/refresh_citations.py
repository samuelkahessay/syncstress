"""Rebuild every citation string in evidence/sources.json from the indexed record.

PubMed esummary for sources with a PMID, Crossref for DOI-only sources. Web
pages keep their hand-written label. Run: uv run python tools/refresh_citations.py
"""
import json
import subprocess
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "evidence" / "sources.json"
UA = "syncstress-provenance/0.1"


def get(url: str) -> dict:
    out = subprocess.run(["curl", "-sS", "-L", "-m", "60", "-A", UA, url], capture_output=True, text=True)
    return json.loads(out.stdout)


def main() -> None:
    sources = json.loads(PATH.read_text())
    pmids = [s["pmid"] for s in sources if s.get("pmid")]
    summary = get(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&retmode=json&id=" + ",".join(pmids)
    )["result"]
    for s in sources:
        if s.get("pmid"):
            r = summary[s["pmid"]]
            authors = [a["name"] for a in r.get("authors", [])]
            names = ", ".join(authors) if len(authors) <= 8 else ", ".join(authors[:6]) + ", et al."
            year = r.get("pubdate", "")[:4]
            where = r.get("fulljournalname") or r.get("source", "")
            vol = r.get("volume", "")
            issue = f"({r['issue']})" if r.get("issue") else ""
            pages = f", {r['pages']}" if r.get("pages") else ""
            title = r.get("title", "").rstrip(".")
            s["citation"] = f"{names} ({year}). {title}. {where}, {vol}{issue}{pages}. PMID {s['pmid']}."
            s["citation_from"] = "PubMed esummary"
        elif s.get("doi"):
            m = get("https://api.crossref.org/works/" + s["doi"])["message"]
            names = ", ".join(f"{a.get('family', '')} {a.get('given', '')[:1]}" for a in m.get("author", []))
            year = m.get("issued", {}).get("date-parts", [[None]])[0][0]
            where = (m.get("container-title") or [""])[0]
            s["citation"] = f"{names} ({year}). {m['title'][0]}. {where}, {m.get('volume', '')}({m.get('issue', '')}). DOI {s['doi']}."
            s["citation_from"] = "Crossref"
        else:
            s["citation_from"] = "page title, written by hand"
    PATH.write_text(json.dumps(sources, indent=1, ensure_ascii=False) + "\n")
    print(f"refreshed {len(sources)} citations")


if __name__ == "__main__":
    main()
