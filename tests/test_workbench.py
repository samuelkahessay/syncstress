"""The workbench page: self-contained, complete, and consistent with the Python arithmetic."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from syncstress import design, workbench

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "syncstress" / "assets"
NODE = shutil.which("node")


def test_markdown_subset():
    html = workbench.markdown_to_html(
        "# Title\n\nA **bold** claim [C-LAN-01] with `code`.\n\n<!-- generated:x -->\n| a | b |\n|---|---|\n| 1 | 2 |\n<!-- /generated -->\n\n"
        "1. one\n2. two\n   continued\n\n- x\n\n> quoted\n\n```\nraw <tag>\n```\n"
    )
    assert "<h1>Title</h1>" in html
    assert '<button class="cite" data-claim="C-LAN-01">C-LAN-01</button>' in html
    assert "<strong>bold</strong>" in html and "<code>code</code>" in html
    assert "<th>a</th>" in html and "<td>2</td>" in html
    assert "<ol><li>one</li><li>two continued</li></ol>" in html
    assert "<ul><li>x</li></ul>" in html and "<blockquote>quoted</blockquote>" in html
    assert "raw &lt;tag&gt;" in html and "generated" not in html


def test_markdown_escapes_html_in_prose():
    assert "<script>" not in workbench.markdown_to_html("a <script>alert(1)</script> b")


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    out = workbench.build(tmp_path_factory.mktemp("wb") / "index.html")
    return out.read_text()


def _data(page: str) -> dict:
    raw = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S).group(1)
    return json.loads(raw.replace("<\\/", "</"))


def test_page_is_self_contained(page):
    assert not re.search(r'<(script|img|link|iframe)[^>]+(src|href)="https?://', page)
    assert "@import" not in page and "fetch(" not in page and "XMLHttpRequest" not in page
    assert "__DATA__" not in page and "/*__" not in page


def test_page_says_the_data_are_synthetic(page):
    assert "Synthetic data only." in page


def test_page_carries_every_claim_source_and_check(page):
    data = _data(page)
    claims = json.loads((ROOT / "evidence" / "claims.json").read_text())
    assert [c["id"] for c in data["claims"]] == [c["id"] for c in claims]
    for c in claims:
        for source in c.get("sources", []):
            assert source in data["sources"]
        if c["kind"] == "finding":
            assert data["log"][c["id"]]["status"] == "match"
    assert all(v["status"] == "match" for v in data["published"]["values"])


def test_every_citation_button_in_the_page_points_to_a_claim(page):
    data = _data(page)
    known = {c["id"] for c in data["claims"]}
    in_docs = set(re.findall(r'data-claim=\\?"(C-[A-Z0-9-]+)', json.dumps(data["docs"])))
    in_app = set(re.findall(r'"data-claim": "(C-[A-Z0-9-]+)"', (ASSETS / "app.js").read_text()))
    dag = {c for e in data["dag"]["edges"] for c in e["claims"]}
    assert in_docs and in_app
    assert (in_docs | in_app | dag) <= known, sorted((in_docs | in_app | dag) - known)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize("name", ["calc.js", "app.js"])
def test_scripts_parse(name):
    subprocess.run([NODE, "--check", str(ASSETS / name)], check=True)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_browser_calculator_agrees_with_python():
    script = """
    const c = require(process.argv[1]);
    const out = [];
    for (const T of [12, 40, 120, 481]) out.push(c.slopeReliability(T, 0.09, 0.7, 0.55), c.scoreReliability(T, 0.09, 0.7, 0.55));
    for (const v of [[24, 0.05, 1.0, 0.4], [6, 0.2, 0.5, 0.9], [4, 0.09, 0.7, 0.55]]) out.push(c.scoreReliability(...v));
    for (const t of [0.3, 0.5, 0.8]) out.push(c.epochsForReliability(t, 0.09, 0.7, 0.55));
    for (const [n, r] of [[115, 0.105], [450, 0.6], [90, 0.15]]) { const se = c.interactionSe(n, r, 0.04); out.push(se, c.power(0.15, se)); }
    for (const [e, r] of [[0.15, 0.105], [0.15, 0.5], [0.1, 0.61], [0.25, 0.9]]) out.push(c.nForPower(e, r), c.nForPower(e, r, 0.8, 0.05, 0.04));
    for (const [e, se] of [[-0.15, 0.166], [-0.5, 0.166], [0.05, 0.3]]) { const r = c.retrodesign(e, se); out.push(r.power, r.wrongSign, r.exaggeration); }
    console.log(JSON.stringify(out));
    """
    got = json.loads(subprocess.run([NODE, "-e", script, str(ASSETS / "calc.js")], capture_output=True, text=True, check=True).stdout)
    want = []
    for T in (12, 40, 120, 481):
        want += [design.slope_reliability(T, 0.09, 0.7, 0.55), design.score_reliability(T, 0.09, 0.7, 0.55)]
    want += [design.score_reliability(*v) for v in ((24, 0.05, 1.0, 0.4), (6, 0.2, 0.5, 0.9), (4, 0.09, 0.7, 0.55))]
    want += [design.epochs_for_reliability(t, 0.09, 0.7, 0.55) for t in (0.3, 0.5, 0.8)]
    for n, r in ((115, 0.105), (450, 0.6), (90, 0.15)):
        se = design.interaction_se(n, r, 0.04)
        want += [se, design.power(0.15, se)]
    for e, r in ((0.15, 0.105), (0.15, 0.5), (0.1, 0.61), (0.25, 0.9)):
        want += [design.n_for_power(e, r), design.n_for_power(e, r, other_r2=0.04)]
    for e, se in ((-0.15, 0.166), (-0.5, 0.166), (0.05, 0.3)):
        r = design.retrodesign(e, se)
        want += [r.power, r.wrong_sign, r.exaggeration]
    assert got == pytest.approx(want, rel=2e-5, abs=2e-6)


def test_the_page_uses_one_definition_of_reliability():
    """Power on the page must come from the score reliability, as in the Python package."""
    app = (ASSETS / "app.js").read_text()
    assert "C.scoreReliability(" in app and "C.slopeReliability(" not in app


def test_the_page_uses_the_same_residual_variance_as_the_audit():
    from syncstress.audit import OTHER_R2

    app = (ASSETS / "app.js").read_text()
    assert f"C.interactionSe(nOut, rel, {OTHER_R2:.2f})" in app
    assert f"C.nForPower(calc.effect, rel, 0.8, 0.05, {OTHER_R2:.2f})" in app


def test_calculator_presets_match_the_scenarios():
    from syncstress.scenarios import PROPOSED, PUBLISHED

    app = (ASSETS / "app.js").read_text()
    assert f'"Proposed design": {{ dyads: {PROPOSED.n_dyads}, attrition: {PROPOSED.attrition_rate * 100:.0f}, minutes: {PROPOSED.n_epochs // 4},' in app
    assert f'"Published design": {{ dyads: {PUBLISHED.n_dyads}, attrition: {PUBLISHED.attrition_rate * 100:.0f}, minutes: {PUBLISHED.n_epochs // 4},' in app


def test_the_page_data_is_strict_json_even_when_a_result_is_missing():
    """A rate that could not be computed is NaN in Python. A browser's JSON.parse rejects NaN and the page would be blank."""
    from syncstress import workbench

    cleaned = workbench._finite({"a": float("nan"), "b": [1.0, float("inf"), {"c": -float("inf"), "d": 2}], "e": "NaN"})
    assert cleaned == {"a": None, "b": [1.0, None, {"c": None, "d": 2}], "e": "NaN"}
    json.dumps(cleaned, allow_nan=False)
