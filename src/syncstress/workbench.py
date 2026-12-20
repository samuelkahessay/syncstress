"""Assemble workbench/index.html: one self-contained page, no network requests.

The page is a view of files that already exist: evidence/*.json, docs/*.md and
results/*.json. Nothing is computed here except counts for the summary tiles.
"""
from __future__ import annotations

import csv
import html
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent / "assets"

NODES = {
    "H1": ("Dyad-specific buffering", "Play synchrony weakens the link between maternal symptoms and child internalizing."),
    "A1": ("Noise, selection, hidden moderator", "The estimate is what a noisy score and this model class return anyway."),
    "A2": ("Not dyadic", "The moderator is one partner's physiology or behaviour, not the coupling."),
    "A3": ("Context-dependent sign", "Synchrony buffers in calm play and amplifies under stress."),
    "A4": ("Confounded exposure, one reporter", "The association being moderated is not an effect of exposure."),
    "A5": ("Scale and functional form", "The interaction comes from a skewed score or omitted nonlinearity."),
    "DESIGN": ("Design and measurement", "What was measured, how, and how well."),
    "NEURO": ("Neuroimaging", "What is and is not known about brain measures here."),
    "CONTEXT": ("People and cohort", "Public descriptions used as starting points only."),
}
# The published method's epoch length [C-LAN-02]. The simulator counts epochs, not seconds.
EPOCH_SECONDS = 15
DOCS = (
    ("brief", "Reviewer brief"),
    ("scientific_case", "Scientific case"),
    ("study_design", "Study design"),
    ("results", "Stress-test results"),
    ("preregistration_plan", "Validation plan"),
    ("novelty_search", "Novelty search"),
    ("decisions", "Decisions and limits"),
)


# ------------------------------------------------------------------ markdown


def _inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" rel="noopener">\1</a>', text)
    return re.sub(r"\[(C-[A-Z0-9-]+)\]", r'<button class="cite" data-claim="\1">\1</button>', text)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def markdown_to_html(md: str) -> str:
    """The small subset of Markdown these documents use."""
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    lines = md.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1 : j])) + "</code></pre>")
            i = j + 1
        elif m := re.match(r"(#{1,4}) (.*)", line):
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            i += 1
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"\|[\s:|-]+\|?$", lines[i + 1].strip()):
            head = _cells(line)
            j = i + 2
            body = []
            while j < len(lines) and lines[j].startswith("|"):
                body.append(_cells(lines[j]))
                j += 1
            rows = "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in body)
            out.append(
                '<div class="table-scroll"><table><thead><tr>'
                + "".join(f"<th>{_inline(c)}</th>" for c in head)
                + f"</tr></thead><tbody>{rows}</tbody></table></div>"
            )
            i = j
        elif re.match(r"(\d+\.|-) ", line):
            ordered = line[0].isdigit()
            items = []
            while i < len(lines) and (re.match(r"(\d+\.|-) ", lines[i]) or (lines[i].startswith("  ") and lines[i].strip())):
                if re.match(r"(\d+\.|-) ", lines[i]):
                    items.append(re.sub(r"^(\d+\.|-) ", "", lines[i]))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> "))
                i += 1
            out.append("<blockquote>" + _inline(" ".join(quote)) + "</blockquote>")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,4} |```|\||>|(\d+\.|-) )", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
    return "\n".join(out)


# --------------------------------------------------------------------- build


def _json(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def _number(text: str) -> float | None:
    return float(text) if text else None


def _example() -> dict:
    """The synthetic example cohort, one record per dyad with its epoch series in order."""
    folder = ROOT / "examples"
    epochs: dict[str, list[dict]] = {}
    with (folder / "SYNTHETIC_epochs.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            epochs.setdefault(row["dyad_id"], []).append(row)
    dyads = []
    with (folder / "SYNTHETIC_dyads.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            series = sorted(epochs.get(row["dyad_id"], []), key=lambda r: int(r["epoch"]))
            dyads.append({
                "id": row["dyad_id"],
                "mother": [_number(r["mother_rsa"]) for r in series],
                "infant": [_number(r["infant_rsa"]) for r in series],
                "exposure": _number(row["maternal_symptoms"]),
                "outcome": _number(row["child_internalizing"]),
            })
    return {"dyads": dyads}


def _design(params) -> dict:
    return {
        "n_dyads": params.n_dyads,
        "n_epochs": params.n_epochs,
        "attrition_rate": params.attrition_rate,
        "epoch_seconds": EPOCH_SECONDS,
    }


def collect() -> dict:
    """Everything the page shows, read from the files that hold it."""
    evidence = ROOT / "evidence"
    claims = _json(evidence / "claims.json")
    log = _json(evidence / "verification_log.json", {"records": [], "published_values": [], "checked_at": None})
    published = _json(evidence / "published_values.json")
    status = {r["key"]: r["status"] for r in log.get("published_values", [])}
    for entry in published["values"]:
        entry["status"] = status.get(entry["key"], "not checked")
    scenarios = [_json(p) for p in sorted((ROOT / "results" / "scenarios").glob("*.json"))]
    from .audit import OTHER_R2, PLANNING
    from .scenarios import PROPOSED, PUBLISHED, SCENARIOS

    order = {s.key: i for i, s in enumerate(SCENARIOS)}
    scenarios.sort(key=lambda s: order.get(s["key"], 99))
    docs = {}
    for name, title in DOCS:
        path = ROOT / "docs" / f"{name}.md"
        if path.exists():
            docs[name] = {"title": title, "html": markdown_to_html(path.read_text())}
    return {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "nodes": {k: {"title": t, "summary": s} for k, (t, s) in NODES.items()},
        "claims": claims,
        "sources": {s["id"]: s for s in _json(evidence / "sources.json")},
        "log": {r["claim"]: r for r in log["records"]},
        "checked_at": log.get("checked_at"),
        "published": published,
        "audit": _json(ROOT / "results" / "published_audit.json"),
        "optimizer_check": _json(ROOT / "results" / "optimizer_check.json"),
        "dag": _json(evidence / "dag.json"),
        "scenarios": scenarios,
        "grid": _json(ROOT / "results" / "design_grid.json", {"cells": []}),
        "first_stage_error_check": _json(ROOT / "results" / "first_stage_error_check.json"),
        "example": _example(),
        "designs": {"published": _design(PUBLISHED), "proposed": _design(PROPOSED)},
        "constants": {"other_r2": OTHER_R2, "planning": dict(PLANNING)},
        "docs": docs,
    }


def _finite(value):
    """The same structure with every non-finite number replaced by None, so that the page's data is strict JSON."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(v) for v in value]
    return value


def scripts() -> list[Path]:
    """The page's scripts in load order: the formulas, the kit, every figure, then the views that place them."""
    return [ASSETS / "calc.js", ASSETS / "kit.js", *sorted(ASSETS.glob("fig_*.js")), ASSETS / "views.js"]


def styles() -> list[Path]:
    return [ASSETS / "app.css", *sorted(ASSETS.glob("fig_*.css"))]


def _script_tags() -> str:
    tags = []
    for path in scripts():
        source = path.read_text()
        if "</script" in source.lower():
            raise ValueError(f"{path.name} contains </script, which would end its script element early")
        # One element per file, so a syntax error in one figure file leaves the rest of the page running.
        tags.append(f"<script>/* {path.name} */\n{source}</script>")
    return "\n".join(tags)


def build(out: Path | None = None) -> Path:
    out = out or ROOT / "workbench" / "index.html"
    # Python writes NaN into JSON and a browser refuses to parse it, which would leave the page blank.
    data = _finite(collect())
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    page = (ASSETS / "page.html").read_text()
    page = page.replace("/*__CSS__*/", "\n".join(path.read_text() for path in styles()))
    page = page.replace("<!--__SCRIPTS__-->", _script_tags())
    page = page.replace('"__DATA__"', payload)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return out
