// Workbench front end. Reads the embedded data, draws every view. No network, no dependencies.
(function () {
  "use strict";
  const DATA = JSON.parse(document.getElementById("data").textContent);
  const C = window.SyncCalc;
  const view = document.getElementById("view");
  const tip = document.getElementById("tip");
  const drawer = document.getElementById("drawer");
  const SVG = "http://www.w3.org/2000/svg";

  // ---------------------------------------------------------------- helpers
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "html") el.innerHTML = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return el;
  }
  function s(tag, attrs, ...kids) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) el.setAttribute(k, v);
    for (const kid of kids.flat(Infinity)) if (kid != null) el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return el;
  }
  const pct = (x, d = 0) => (x == null || Number.isNaN(x) ? "–" : (100 * x).toFixed(d) + "%");
  const num = (x, d = 2) => (x == null || Number.isNaN(x) ? "–" : (x < 0 ? "−" : "") + Math.abs(x).toFixed(d));
  const cssVar = (name) => `var(--${name})`;
  function showTip(evt, html) {
    tip.innerHTML = html;
    tip.hidden = false;
    const pad = 14, r = tip.getBoundingClientRect();
    let x = evt.clientX + pad, y = evt.clientY + pad;
    if (x + r.width > innerWidth - 8) x = evt.clientX - r.width - pad;
    if (y + r.height > innerHeight - 8) y = evt.clientY - r.height - pad;
    tip.style.left = Math.max(8, x) + "px";
    tip.style.top = Math.max(8, y) + "px";
  }
  const hideTip = () => { tip.hidden = true; };
  function hover(el, html) {
    el.addEventListener("mousemove", (e) => showTip(e, typeof html === "function" ? html() : html));
    el.addEventListener("mouseleave", hideTip);
    return el;
  }
  const scenario = (key) => DATA.scenarios.find((x) => x.key === key);
  const claimById = Object.fromEntries(DATA.claims.map((c) => [c.id, c]));
  const STANCE = { supports: "Supports the buffering reading", challenges: "Challenges it", context: "Context" };
  const KIND = { finding: "Published finding, quote verified", inference: "This project's inference", gap: "Not found by search" };
  const METHOD = {
    naive_two_stage: ["Baseline", "Per-dyad observed slope entered as the moderator, classical errors"],
    latent_joint: ["Latent model", "Re-implementation of the published model class, fitted from a fixed set of starting values under a lower bound on the outcome's residual variance, best solution kept. Robust Wald test. No estimate when the solution is improper"],
    latent_joint_single: ["Latent model, one start", "The same model fitted once from regression starting values, as a program run with its defaults would"],
    calibrated_two_stage: ["Mean structure only", "Calibrated synchrony score, robust errors that include the first stage. Ignores outcome variance"],
    "adjusted.calibrated_two_stage": ["+ own-RSA products", "Mean structure only, adding maternal symptoms × each partner's own mean RSA"],
    "surrogate.calibrated_two_stage": ["Re-paired mothers", "The same analysis after every infant is paired with another dyad's mother"],
  };

  // ------------------------------------------------------------ claim drawer
  function sourceBlock(src) {
    return h("dl", { class: "kv" },
      h("dt", {}, "Source"), h("dd", {}, src.citation, " ", h("a", { href: src.url, rel: "noopener", target: "_blank" }, "open record")),
      h("dt", {}, "Design"), h("dd", {}, src.design),
      h("dt", {}, "Sample"), h("dd", {}, src.sample),
      h("dt", {}, "Limits"), h("dd", {}, src.limitations),
      h("dt", {}, "Read as"), h("dd", {}, { fulltext: "full text", abstract: "abstract only", page: "public web page" }[src.access] || src.access));
  }
  function verification(c) {
    const rec = DATA.log[c.id];
    if (c.kind !== "finding") return h("p", { class: "meta" }, c.kind === "gap" ? "A search result, not a published finding. Provisional." : "Reasoning or arithmetic by this project, not a published result.");
    if (!rec) return h("p", { class: "meta unverified" }, "Quote not yet checked against its source.");
    const where = { pubmed: "the PubMed abstract", pmc: "the PubMed Central full text", crossref: "the Crossref record", page: "the public page" }[rec.origin];
    return h("p", { class: "meta " + (rec.status === "match" ? "verified" : "unverified") },
      rec.status === "match" ? `Quote found verbatim in ${where} (${rec.record_chars.toLocaleString()} characters fetched), checked ${DATA.checked_at}.` : `Quote check: ${rec.status}.`);
  }
  function claimBody(c, compact) {
    const nodes = c.nodes.map((n) => h("span", { class: "tag" }, n));
    const parts = [
      h("header", {}, h("span", { class: "cid" }, c.id), h("span", { class: `tag ${c.kind}-kind` }, KIND[c.kind]),
        c.stance !== "context" ? h("span", { class: `tag ${c.stance}` }, STANCE[c.stance]) : null, nodes),
      h("p", {}, c.statement),
      c.quote ? h("blockquote", {}, "“" + c.quote + "”") : null,
      c.quote ? h("p", { class: "meta" }, c.locator ? `Where: ${c.locator}. ` : "", ) : null,
      c.basis ? h("p", {}, h("strong", {}, "Basis. "), c.basis) : null,
      c.uncertainty ? h("p", {}, h("strong", {}, "Uncertainty. "), c.uncertainty) : null,
      verification(c),
    ];
    const srcs = (c.sources || []).map((id) => DATA.sources[id]).filter(Boolean);
    if (srcs.length) {
      const blocks = srcs.map(sourceBlock);
      parts.push(compact ? h("details", {}, h("summary", {}, srcs.length === 1 ? "Source, design, sample and limits" : `${srcs.length} sources`), blocks) : h("div", {}, blocks));
    }
    return parts;
  }
  function openClaim(id) {
    const c = claimById[id];
    if (!c) return;
    drawer.replaceChildren(h("button", { class: "btn close", onclick: closeDrawer }, "Close"), h("h3", {}, "Claim"), ...claimBody(c, false));
    drawer.hidden = false;
    drawer.querySelector(".close").focus();
  }
  function closeDrawer() { drawer.hidden = true; }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });
  document.addEventListener("click", (e) => {
    const cite = e.target.closest(".cite");
    if (cite) { openClaim(cite.dataset.claim); e.stopPropagation(); }
    else if (!drawer.hidden && !e.target.closest("#drawer")) closeDrawer();
  });

  // ------------------------------------------------------------------ charts
  function frame(width, height, m) {
    const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img" });
    return { svg, x0: m.l, x1: width - m.r, y0: height - m.b, y1: m.t };
  }
  function linear(d0, d1, r0, r1) { return (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0); }
  function axes(f, xs, ys, xTicks, yTicks, xLabel, yLabel, fmtX, fmtY) {
    for (const t of yTicks) {
      f.svg.append(s("line", { x1: f.x0, x2: f.x1, y1: ys(t), y2: ys(t), stroke: cssVar("grid"), "stroke-width": 1 }));
      f.svg.append(s("text", { x: f.x0 - 8, y: ys(t) + 4, "text-anchor": "end" }, fmtY(t)));
    }
    f.svg.append(s("line", { x1: f.x0, x2: f.x1, y1: f.y0, y2: f.y0, stroke: cssVar("axis"), "stroke-width": 1 }));
    for (const t of xTicks) f.svg.append(s("text", { x: xs(t), y: f.y0 + 18, "text-anchor": "middle" }, fmtX(t)));
    if (xLabel) f.svg.append(s("text", { x: (f.x0 + f.x1) / 2, y: f.y0 + 38, "text-anchor": "middle" }, xLabel));
    if (yLabel) f.svg.append(s("text", { x: f.x0 - 44, y: f.y1 - 12, "text-anchor": "start" }, yLabel));
  }
  function refLine(f, xs, ys, at, label, vertical, anchor) {
    const a = { stroke: cssVar("text-secondary"), "stroke-width": 1.5, "stroke-dasharray": "6 4" };
    if (vertical) {
      f.svg.append(s("line", { x1: xs(at), x2: xs(at), y1: f.y0, y2: f.y1, ...a }));
      f.svg.append(s("text", { x: xs(at) + (anchor === "end" ? -5 : 5), y: f.y1 + 10, "text-anchor": anchor || "start", class: "strong" }, label));
    } else {
      f.svg.append(s("line", { x1: f.x0, x2: f.x1, y1: ys(at), y2: ys(at), ...a }));
      f.svg.append(s("text", { x: f.x1, y: ys(at) - 5, "text-anchor": "end", class: "strong" }, label));
    }
  }
  function chartCard(title, sub, svg, legend, note) {
    svg.setAttribute("aria-label", title + ". " + sub);
    return h("div", { class: "chart" }, h("h4", {}, title), h("p", { class: "chart-sub" }, sub), svg,
      legend ? h("p", { class: "legend" }, legend) : null, note ? h("p", { class: "chart-sub", style: "margin-top:8px" }, note) : null);
  }
  const swatch = (color, label, line) => h("span", { class: line ? "line" : "", style: `--sw:${color}` }, label);

  function histogram(sc, method) {
    const draws = sc.draws && sc.draws[method];
    if (!draws) return h("p", { class: "sub" }, "No per-cohort estimates were saved for this analysis.");
    const lo = -1.2, hi = 1.2, step = 0.1, nb = Math.round((hi - lo) / step);
    const bins = Array.from({ length: nb }, () => [0, 0]);
    draws.estimate.forEach((e, i) => {
      const b = Math.min(nb - 1, Math.max(0, Math.floor((e - lo) / step)));
      bins[b][draws.significant[i] ? 1 : 0] += 1;
    });
    const total = draws.estimate.length, top = Math.max(...bins.map((b) => b[0] + b[1]));
    const f = frame(640, 300, { l: 56, r: 16, t: 30, b: 50 });
    const xs = linear(lo, hi, f.x0, f.x1), ys = linear(0, top * 1.08, f.y0, f.y1);
    const yStep = top > 400 ? 100 : top > 150 ? 50 : top > 60 ? 20 : 10;
    const yTicks = []; for (let t = 0; t <= top; t += yStep) yTicks.push(t);
    axes(f, xs, ys, [-1, -0.5, 0, 0.5, 1], yTicks, "Estimated standardized interaction", "Synthetic cohorts", (t) => num(t, 1), (t) => t);
    const bw = xs(lo + step) - xs(lo);
    bins.forEach((b, i) => {
      const x = xs(lo + i * step) + 1, w = bw - 2, from = lo + i * step;
      let base = f.y0;
      [[b[0], cssVar("neutral-mark"), "not significant"], [b[1], cssVar("series-1"), "significant at p < .05"]].forEach(([n, color, label]) => {
        if (!n) return;
        const hgt = f.y0 - ys(n);
        const rect = s("rect", { x, y: base - hgt + (base < f.y0 ? -2 : 0), width: w, height: Math.max(1, hgt - (base < f.y0 ? 0 : 0)), fill: color, rx: 2 });
        hover(rect, `<strong>${num(from, 1)} to ${num(from + step, 1)}</strong><br>${n} of ${total} cohorts, ${label}`);
        f.svg.append(rect);
        base -= hgt + 2;
      });
    });
    refLine(f, xs, ys, sc.target_interaction, `truth ${num(sc.target_interaction, 2)}`, true, sc.target_interaction < -0.3 ? "start" : "start");
    const pub = DATA.audit && DATA.audit.derived.standardized_interaction;
    if (pub && sc.params.n_dyads === 166 && Math.abs(pub - sc.target_interaction) > 0.12) refLine(f, xs, ys, pub, `published ${num(pub, 2)}`, true, "end");
    const sig = draws.significant.reduce((a, b) => a + b, 0);
    return chartCard(
      `${METHOD[method][0]}: what ${total.toLocaleString()} synthetic cohorts returned`,
      `${sc.title}. ${sig} of ${total} estimates were significant. Values beyond ±1.2 are counted in the end bars.`,
      f.svg,
      [swatch(cssVar("series-1"), "Significant at p < .05"), swatch(cssVar("neutral-mark"), "Not significant")],
      "Synthetic data. Fits in which the synchrony variance collapsed to zero are not shown.");
  }

  function reliabilityChart(p) {
    const f = frame(640, 300, { l: 56, r: 24, t: 30, b: 50 });
    const maxMin = 60, xs = linear(0, maxMin, f.x0, f.x1), ys = linear(0, 1, f.y0, f.y1);
    axes(f, xs, ys, [0, 10, 20, 30, 40, 50, 60], [0, 0.25, 0.5, 0.75, 1], `Minutes of usable recording (${p.epochSeconds}-second epochs)`, "Reliability of one dyad's synchrony score", (t) => t, (t) => t.toFixed(2));
    const pts = [];
    for (let m = 1.5; m <= maxMin; m += 0.5) {
      const epochs = (m * 60) / p.epochSeconds;
      pts.push([m, C.scoreReliability(epochs, p.syncSd, p.motherSd, p.infantSd)]);
    }
    f.svg.append(s("path", { d: pts.map((q, i) => (i ? "L" : "M") + xs(q[0]).toFixed(1) + " " + ys(q[1]).toFixed(1)).join(" "), fill: "none", stroke: cssVar("series-1"), "stroke-width": 2, "stroke-linejoin": "round" }));
    refLine(f, xs, ys, 0.5, "0.5", false);
    const sims = {};
    for (const cell of DATA.grid.cells) (sims[cell.n_epochs] = sims[cell.n_epochs] || []).push(cell.simulated_reliability);
    if (p.isPublishedVariances) {
      for (const [epochs, vals] of Object.entries(sims)) {
        const m = (epochs * 15) / 60, mean = vals.reduce((a, b) => a + b, 0) / vals.length;
        if (m > maxMin) continue;
        const dot = s("circle", { cx: xs(m), cy: ys(mean), r: 5, fill: cssVar("series-2"), stroke: cssVar("surface-1"), "stroke-width": 2 });
        hover(dot, `<strong>${epochs} epochs (${m} min)</strong><br>Simulated reliability ${mean.toFixed(2)}<br>Formula ${C.scoreReliability(+epochs, p.syncSd, p.motherSd, p.infantSd).toFixed(2)}`);
        f.svg.append(dot);
      }
    }
    const cur = (p.minutes * 60) / p.epochSeconds, rel = C.scoreReliability(cur, p.syncSd, p.motherSd, p.infantSd);
    if (p.minutes <= maxMin) {
      f.svg.append(s("circle", { cx: xs(p.minutes), cy: ys(rel), r: 6, fill: cssVar("series-1"), stroke: cssVar("surface-1"), "stroke-width": 2 }));
      f.svg.append(s("text", { x: xs(p.minutes) + 10, y: ys(rel) + (rel > 0.8 ? 16 : -8), class: "strong" }, `${p.minutes} min: ${rel.toFixed(2)}`));
    }
    const hit = s("rect", { x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1, fill: "transparent" });
    hit.addEventListener("mousemove", (e) => {
      const box = f.svg.getBoundingClientRect(), m = Math.max(1.5, Math.min(maxMin, ((e.clientX - box.left) / box.width * 640 - f.x0) / (f.x1 - f.x0) * maxMin));
      const r = C.scoreReliability((m * 60) / p.epochSeconds, p.syncSd, p.motherSd, p.infantSd);
      showTip(e, `<strong>${m.toFixed(1)} minutes</strong><br>${Math.round((m * 60) / p.epochSeconds)} epochs<br>Reliability ${r.toFixed(2)}`);
    });
    hit.addEventListener("mouseleave", hideTip);
    f.svg.prepend(hit);
    return chartCard("How much recording a dyad-level score needs",
      "Share of between-dyad variance in the synchrony slope that is real, by length of usable recording.",
      f.svg,
      [swatch(cssVar("series-1"), "Formula", true), p.isPublishedVariances ? swatch(cssVar("series-2"), "Simulation (synthetic cohorts)") : null],
      "Inputs: slope SD and within-person variances. Autocorrelated RSA carries less information per minute than this assumes.");
  }

  function powerChart() {
    const cells = DATA.grid.cells.filter((c) => c.effect !== 0);
    if (!cells.length) return null;
    const dy = [...new Set(cells.map((c) => c.n_dyads))].sort((a, b) => a - b), ep = [...new Set(cells.map((c) => c.n_epochs))].sort((a, b) => a - b);
    const f = frame(640, 300, { l: 56, r: 130, t: 30, b: 50 });
    const xs = linear(dy[0] - 30, dy[dy.length - 1] + 30, f.x0, f.x1), ys = linear(0, 1, f.y0, f.y1);
    axes(f, xs, ys, dy, [0, 0.2, 0.4, 0.6, 0.8, 1], "Dyads enrolled (31% lost before the outcome)", "Share of cohorts detecting a true −0.15", (t) => t, (t) => pct(t));
    refLine(f, xs, ys, 0.8, "80%", false);
    const colors = ["series-1", "series-2", "series-3"];
    ep.forEach((T, i) => {
      const row = dy.map((n) => cells.find((c) => c.n_dyads === n && c.n_epochs === T));
      const pts = row.map((c) => [xs(c.n_dyads), ys(c.methods.calibrated_two_stage.reject.rate)]);
      f.svg.append(s("path", { d: pts.map((q, j) => (j ? "L" : "M") + q[0] + " " + q[1]).join(" "), fill: "none", stroke: cssVar(colors[i]), "stroke-width": 2 }));
      row.forEach((c, j) => {
        const dot = s("circle", { cx: pts[j][0], cy: pts[j][1], r: 5, fill: cssVar(colors[i]), stroke: cssVar("surface-1"), "stroke-width": 2 });
        hover(dot, `<strong>${c.n_dyads} dyads, ${T} epochs (${T / 4} min)</strong><br>Mean structure only: ${pct(c.methods.calibrated_two_stage.reject.rate)}<br>Latent model: ${pct(c.methods.latent_joint.reject.rate)}<br>Baseline: ${pct(c.methods.naive_two_stage.reject.rate)}<br>Formula: ${pct(c.analytic_power)}<br>${c.replicates} synthetic cohorts`);
        f.svg.append(dot);
      });
      const last = pts[pts.length - 1];
      f.svg.append(s("text", { x: last[0] + 10, y: last[1] + 4, class: "strong" }, `${T} epochs (${T / 4} min)`));
    });
    return chartCard("Power to detect a modest true interaction", "Mean-structure-only estimator, true standardized interaction −0.15, by sample size and recording length.", f.svg, null,
      "Synthetic data, planning variances, clean measurement. Hover a point for the other estimators and the formula.");
  }

  // ---------------------------------------------------------------- overview
  function tile(label, value, note) {
    return h("div", { class: "card tile" }, h("div", { class: "label" }, label), h("div", { class: "value" }, value), h("div", { class: "note" }, note));
  }
  function goto(tab, label) { return h("button", { class: "linkbtn", onclick: () => select(tab) }, label); }
  function rate(key, method) { const sc = scenario(key); return sc && sc.methods[method] ? sc.methods[method].reject.rate : null; }
  function overview() {
    const findings = DATA.claims.filter((c) => c.kind === "finding");
    const matched = findings.filter((c) => DATA.log[c.id] && DATA.log[c.id].status === "match").length;
    const pv = DATA.published.values, pvOk = pv.filter((v) => v.status === "match").length;
    const cohorts = DATA.scenarios.reduce((a, x) => a + x.replicates + ((x.permutation || {}).replicates || 0), 0) + DATA.grid.cells.reduce((a, x) => a + x.replicates, 0);
    const d = DATA.audit ? DATA.audit.derived : null;
    const sig = scenario("published_signal"), hid = scenario("published_hidden_moderator"), prop = scenario("proposed_signal");
    const lrtRate = (sc) => sc && sc.latent_joint_test_variants && sc.latent_joint_test_variants.p_lrt ? sc.latent_joint_test_variants.p_lrt.rate : null;
    const hidLrt = lrtRate(hid);
    const hidDose = ["published_hidden_moderator_small", "published_hidden_moderator_large"].map(scenario).filter(Boolean).map((x) => `${num(x.params.effect_hidden_moderator_interaction)} gives ${pct(x.methods.latent_joint.reject.rate)}` + (lrtRate(x) != null ? ` (likelihood ratio ${pct(lrtRate(x))})` : ""));
    const cards = [];
    if (d) cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "From the published tables"), h("div", { class: "big" }, `Reliability ≈ ${d.reliability_score.toFixed(2)}`),
      h("p", {}, `A planning estimate for a dyad's synchrony score from twelve 15-second epochs, not a value the paper identifies. Other readings of the same tables give ${d.reliability_range[0].toFixed(2)} to ${d.reliability_range[1].toFixed(2)}. On the planning inputs, reaching 0.5 takes about ${d.epochs_for_half} epochs, ${Math.round(d.epochs_for_half / 4)} minutes.`),
      h("p", {}, h("button", { class: "cite", "data-claim": "C-AUD-03" }, "C-AUD-03"), " ", goto("published", "See the arithmetic"))));
    if (d) cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "From the published tables"), h("div", { class: "big" }, `${pct(d.variance_share)} of outcome variance`),
      h("p", {}, `Taken at its point estimate, the reported interaction (standardized ${num(d.standardized_interaction)}) accounts for this share of 24-month internalizing through the outcome's variance (${pct(d.variance_share_lower)} at the end of its interval). The model then predicts a U-shape: scores spread more at low and at high maternal symptoms than near the mean. The existing data can check that prediction.`),
      h("p", {}, h("button", { class: "cite", "data-claim": "C-AUD-02" }, "C-AUD-02"), " ", h("button", { class: "cite", "data-claim": "C-AUD-07" }, "C-AUD-07"))));
    if (sig) cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "Synthetic stress test"), h("div", { class: "big" }, `${pct(sig.methods.latent_joint.reject.rate)} power`),
      h("p", {}, `If synchrony truly buffered with a standardized interaction of −0.15, an idealized version of the published design would detect it this often with this project's fit of the published model class. The estimates that reached significance had a median size of ${num(sig.methods.latent_joint.median_significant_abs)}, and ${pct(sig.methods.latent_joint.wrong_sign.rate)} of them had the wrong sign.`),
      h("p", {}, goto("stress", "See the stress test"))));
    if (hid) cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "Synthetic stress test"), h("div", { class: "big" }, `${pct(hid.methods.latent_joint.reject.rate)} false positives`),
      h("p", {}, `When synchrony is inert and an unmeasured factor of strength ${num(hid.params.effect_hidden_moderator_interaction)} moderates the association, the latent model's Wald test credits synchrony this often (nominal 5%)` + (hidLrt != null ? `, and its likelihood-ratio test ${pct(hidLrt)}` : "") + `. The mean-structure-only estimate does so ${pct(hid.methods.calibrated_two_stage.reject.rate)} of the time, with a standard error that is conservative at twelve epochs` + (hid.permutation ? `, and the shuffled-family permutation test ${pct(hid.permutation.permutation.rate)}.` : ".") + (hidDose.length ? ` At other strengths: ${hidDose.join(", ")}.` : "")),
      h("p", {}, h("button", { class: "cite", "data-claim": "C-AUD-08" }, "C-AUD-08"), " ", goto("stress", "See the scenario"))));
    if (prop) cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "Synthetic stress test"), h("div", { class: "big" }, `${pct(prop.methods.calibrated_two_stage.reject.rate)} power`),
      h("p", {}, `A design with ${prop.params.n_dyads} dyads and ${prop.params.n_epochs / 4} minutes of epochs detects the same −0.15 this often, with estimates centred on ${num(prop.methods.calibrated_two_stage.mean)}.`),
      h("p", {}, goto("calculator", "Open the design calculator"))));
    const chk = DATA.optimizer_check ? DATA.optimizer_check.total : null;
    if (chk) cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "Synthetic stress test"), h("div", { class: "big" }, `${pct(chk.wider_search_best_is_improper / chk.cohorts)} improper`),
      h("p", {}, `The model's likelihood has no maximum unless the outcome's residual variance is bounded below, so it is fitted here with a bound. In ${chk.wider_search_best_is_improper} of ${chk.cohorts} synthetic cohorts at the published design the best solution found was improper: the bound was active, or a solution on the bound fitted as well, so latent synchrony stood in for the outcome's residual. A single optimizer start stopped short of a wider search in ${chk.single_start_short_of_wider_search} cohorts.`),
      h("p", {}, h("button", { class: "cite", "data-claim": "C-AUD-09" }, "C-AUD-09"), " ", goto("stress", "See both fits"))));
    cards.push(h("div", { class: "card finding" }, h("div", { class: "kicker" }, "Kept in the record"), h("div", { class: "big" }, "One conjecture failed"),
      h("p", {}, "This project first guessed that a skewed sum-score outcome alone would manufacture the interaction. The simulation did not support it. Neuroimaging was examined and no confirmatory hypothesis is justified."),
      h("p", {}, h("button", { class: "cite", "data-claim": "C-AUD-06" }, "C-AUD-06"), " ", h("button", { class: "cite", "data-claim": "C-NEU-11" }, "C-NEU-11"))));
    return [
      h("section", {},
        h("p", { class: "lede" }, "Lan and colleagues (2024) reported that maternal depressive symptoms at 6 months predicted child internalizing at 24 months less strongly in dyads whose RSA moved together during play. This workbench asks whether that interaction is specific to dyadic co-regulation, or is what the measurement and the model would return anyway."),
        h("p", { class: "sub" }, "It links every claim to a checked source, recomputes what the published numbers imply, states a design with falsification tests, and runs that design on synthetic cohorts where the truth is known. Nothing here shows the published finding is wrong.")),
      h("section", {}, h("div", { class: "grid tiles" },
        tile("Sources", Object.keys(DATA.sources).length, "each with design, sample and limits"),
        tile("Quotes matched to their record", `${matched} of ${findings.length}`, "checked " + DATA.checked_at),
        tile("Published numbers re-read", `${pvOk} of ${pv.length}`, "from the paper's tables and text"),
        tile("Inferences and gaps, labelled", DATA.claims.length - findings.length, "this project's reasoning, never quoted"),
        tile("Synthetic cohorts simulated", cohorts.toLocaleString(), "no real data anywhere"))),
      h("section", {}, h("h2", {}, "What it found"), h("p", { class: "sub" }, "Arithmetic on published summary statistics, and behaviour of analyses on synthetic data. Not findings about real families."), h("div", { class: "grid findings" }, cards)),
      h("section", {}, h("h2", {}, "What this cannot establish"), h("div", { class: "card" }, h("ul", { class: "plain" },
        h("li", {}, "Whether synchrony buffers children. Only real data with a reliable measure can say."),
        h("li", {}, "That the published estimate is inflated. The arithmetic shows it could be, and how to check."),
        h("li", {}, "That the authors' software behaves like this project's re-implementation of their model. The two were not compared."),
        h("li", {}, "Anything causal. Every design here is observational."),
        h("li", {}, "That any cohort holds the variables needed. Public descriptions were treated as starting points only.")),
        h("p", {}, goto("documents", "Read the brief, the design and the limits")))),
    ];
  }

  // ---------------------------------------------------------------- evidence
  const filter = { node: null, stance: "", kind: "", text: "" };
  function evidence() {
    const list = h("div", {});
    const counts = (node) => {
      const cs = DATA.claims.filter((c) => c.nodes.includes(node));
      return { supports: cs.filter((c) => c.stance === "supports").length, challenges: cs.filter((c) => c.stance === "challenges").length, context: cs.filter((c) => c.stance === "context").length };
    };
    const board = h("div", { class: "grid board" }, Object.entries(DATA.nodes).map(([id, n]) => {
      const k = counts(id);
      const btn = h("button", { class: "node", "aria-pressed": String(filter.node === id), onclick: () => { filter.node = filter.node === id ? null : id; select("evidence"); } },
        h("div", { class: "nid" }, id), h("div", { class: "ntitle" }, n.title), h("div", { class: "nsum" }, n.summary),
        h("div", { class: "ncounts" }, h("span", { class: "tag supports" }, `${k.supports} for`), h("span", { class: "tag challenges" }, `${k.challenges} against`), h("span", { class: "tag" }, `${k.context} context`)));
      return btn;
    }));
    function draw() {
      const q = filter.text.toLowerCase();
      const shown = DATA.claims.filter((c) => (!filter.node || c.nodes.includes(filter.node)) && (!filter.stance || c.stance === filter.stance) && (!filter.kind || c.kind === filter.kind) &&
        (!q || (c.statement + " " + (c.quote || "") + " " + c.id + " " + (c.sources || []).map((x) => DATA.sources[x] ? DATA.sources[x].citation : "").join(" ")).toLowerCase().includes(q)));
      list.replaceChildren(h("p", { class: "sub" }, `${shown.length} of ${DATA.claims.length} claims` + (filter.node ? ` on ${filter.node}: ${DATA.nodes[filter.node].title}` : "")), ...shown.map((c) => h("article", { class: "claim" }, claimBody(c, true))));
    }
    const sel = (key, options) => h("select", { onchange: (e) => { filter[key] = e.target.value; draw(); } }, options.map(([v, t]) => h("option", { value: v, selected: filter[key] === v }, t)));
    const controls = h("div", { class: "controls" },
      h("label", {}, "Bearing", sel("stance", [["", "Any"], ["supports", "Supports the buffering reading"], ["challenges", "Challenges it"], ["context", "Context"]])),
      h("label", {}, "Kind", sel("kind", [["", "Any"], ["finding", "Published finding"], ["inference", "This project's inference"], ["gap", "Not found by search"]])),
      h("label", {}, "Search", h("input", { type: "search", value: filter.text, placeholder: "author, word, claim id", oninput: (e) => { filter.text = e.target.value; draw(); } })),
      filter.node ? h("button", { class: "btn", onclick: () => { filter.node = null; select("evidence"); } }, "Show all hypotheses") : null);
    draw();
    return [h("section", {}, h("h2", {}, "Evidence map"),
      h("p", { class: "sub" }, "One hypothesis and five alternatives, with the claims that bear on each. “For” and “against” are relative to the published buffering reading. A published finding carries a verbatim quote that was matched against the fetched record. Inferences and search gaps are labelled and never quoted. Select a card to filter."),
      board, controls, list)];
  }

  // -------------------------------------------------------- published numbers
  function published() {
    const where = (w) => w.text ? `Sentence: “${w.text}”` : `${w.table}, row “${w.row}”` + (w.occurrence ? ` (occurrence ${w.occurrence + 1})` : "") + `, column ${w.column}`;
    const rows = DATA.published.values.map((v) => h("tr", {}, h("td", {}, h("code", {}, v.key)), h("td", { class: "num" }, String(v.value).replace("-", "−")), h("td", {}, where(v.where), v.note ? h("div", { class: "meta" }, v.note) : null),
      h("td", {}, h("span", { class: v.status === "match" ? "verified" : "unverified" }, v.status === "match" ? "re-read from the record" : v.status))));
    const STATUS = { consistent: ["ok", "✓ Consistent with the paper"], derived: ["weak", "Derived here"], flag: ["bad", "▲ Worth checking in the data"] };
    const checks = (DATA.audit ? DATA.audit.checks : []).map((c) => h("tr", {}, h("td", {}, c.label), h("td", {}, c.value), h("td", {}, h("span", { class: "flag " + STATUS[c.status][0] }, STATUS[c.status][1])), h("td", { class: "meta" }, c.how)));
    return [
      h("section", {}, h("h2", {}, "What the published numbers imply"),
        h("p", { class: "sub" }, "Computed by this project from summary statistics printed in Lan et al. (2024). None of these is a result the authors reported, and none uses their data. ", h("button", { class: "cite", "data-claim": "C-LAN-01" }, "C-LAN-01")),
        h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Check"), h("th", {}, "Result"), h("th", {}, "Status"), h("th", {}, "How"))), h("tbody", {}, checks)))),
      h("section", {}, h("h3", {}, "Inputs, each tied to where it is printed"),
        h("p", { class: "sub" }, `Source: ${DATA.sources[DATA.published.source].citation} The provenance check re-reads every value from the fetched full text.`),
        h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Quantity"), h("th", { class: "num" }, "Value"), h("th", {}, "Where it is printed"), h("th", {}, "Check"))), h("tbody", {}, rows)))),
    ];
  }

  // ------------------------------------------------------------------- design
  const ROLE = { target: ["series-1", "Path under test"], confounding: ["series-2", "Confounding"], measurement: ["series-3", "Measurement"], selection: ["series-5", "Selection"], bias: ["series-4", "Hidden moderator"] };
  function dagSvg() {
    const W = 1120, colW = 224, rowH = 62, bw = 200, bh = 46, pad = 10;
    const pos = {};
    DATA.dag.nodes.forEach((n) => { pos[n.id] = { x: pad + n.col * colW, y: 34 + n.row * rowH, n }; });
    const H = 34 + (Math.max(...DATA.dag.nodes.map((n) => n.row)) + 1) * rowH;
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "dag", role: "img", "aria-label": "Assumed causal diagram. Every edge is also listed in the table below." });
    const defs = s("defs", {});
    Object.entries(ROLE).forEach(([role, [color]]) => defs.append(s("marker", { id: "arr-" + role, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, s("path", { d: "M0 0 L10 5 L0 10 z", fill: cssVar(color) }))));
    svg.append(defs);
    [[0, "Before birth"], [1, "At 6 months"], [3, "At 24 months"], [4, "Observed at 24 months"]].forEach(([i, w]) => svg.append(s("text", { x: pad + i * colW, y: 16, style: "font-weight:600" }, w)));
    function anchor(a, b) {
      const ax = a.x + bw / 2, ay = a.y + bh / 2, bx = b.x + bw / 2, by = b.y + bh / 2, dx = bx - ax, dy = by - ay;
      const t = Math.min(Math.abs((bw / 2) / (dx || 1e-9)), Math.abs((bh / 2) / (dy || 1e-9)));
      return [ax + dx * t, ay + dy * t];
    }
    DATA.dag.edges.forEach((e) => {
      const a = pos[e.source], b = pos[e.target], [x1, y1] = anchor(a, b), [x2, y2] = anchor(b, a);
      const line = s("line", { x1, y1, x2, y2, stroke: cssVar(ROLE[e.role][0]), "stroke-width": e.role === "target" ? 2.5 : 1.6, "marker-end": `url(#arr-${e.role})`, "stroke-dasharray": e.role === "bias" ? "5 3" : null });
      const hit = s("line", { x1, y1, x2, y2, stroke: "transparent", "stroke-width": 12 });
      hover(hit, `<strong>${a.n.label} → ${b.n.label}</strong><br>${ROLE[e.role][1]}${e.note ? "<br>" + e.note : ""}`);
      svg.append(line, hit);
    });
    Object.values(pos).forEach(({ x, y, n }) => {
      const latent = /latent|unmeasured/.test(n.status);
      const g = s("g", {}, s("rect", { x, y, width: bw, height: bh, rx: 7, class: "nodebox" + (latent ? " latent" : "") }));
      const words = n.label.split(" "), lines = [""];
      words.forEach((w) => { if ((lines[lines.length - 1] + " " + w).length > 27) lines.push(w); else lines[lines.length - 1] = (lines[lines.length - 1] + " " + w).trim(); });
      g.append(s("text", { x: x + 9, y: y + (lines.length > 1 ? 19 : 28), style: "font-weight:700" }, n.id));
      lines.slice(0, 2).forEach((l, i) => g.append(s("text", { x: x + 34, y: y + (lines.length > 1 ? 19 : 28) + i * 15 }, l + (i === 1 && lines.length > 2 ? "…" : ""))));
      hover(g, `<strong>${n.id}: ${n.label}</strong><br>${n.wave}<br>${n.status}`);
      svg.append(g);
    });
    return svg;
  }
  function design() {
    const nodeLabel = Object.fromEntries(DATA.dag.nodes.map((n) => [n.id, n.label]));
    const rows = DATA.dag.edges.map((e) => h("tr", {}, h("td", {}, `${e.source} → ${e.target}`), h("td", {}, `${nodeLabel[e.source]} → ${nodeLabel[e.target]}`),
      h("td", {}, h("span", { class: "tag" }, ROLE[e.role][1])), h("td", {}, e.note), h("td", {}, e.claims.map((c) => [h("button", { class: "cite", "data-claim": c }, c), " "]))));
    return [
      h("section", {}, h("h2", {}, "Causal design"),
        h("p", { class: "sub" }, DATA.dag.note + " Dashed boxes are latent or unmeasured. The interaction itself cannot be drawn as an arrow; H1 says S changes the size of the D → Y path."),
        h("div", { class: "chart" }, h("div", { class: "table-scroll" }, dagSvg()),
          h("p", { class: "legend" }, Object.values(ROLE).map(([color, label]) => swatch(cssVar(color), label, true)))),
        h("h3", {}, "Every edge, with what supports it"),
        h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Edge"), h("th", {}, "From → to"), h("th", {}, "Role"), h("th", {}, "Why it is there"), h("th", {}, "Claims"))), h("tbody", {}, rows)))),
      DATA.docs.study_design ? h("section", {}, h("div", { class: "doc", html: DATA.docs.study_design.html })) : null,
    ];
  }

  // ------------------------------------------------------------- stress test
  let chosen = { key: "published_signal", method: "latent_joint" };
  function rateCell(x, truthy) {
    if (x == null) return h("td", { class: "num" }, "–");
    const r = x.rate != null ? x.rate : x, n = x.n, se = x.mc_se;
    const flag = truthy ? null : r > 0.10 ? h("span", { class: "flag bad" }, "▲ misled") : null;
    const cell = h("td", {}, h("div", { class: "ratecell" }, h("span", { class: "num" }, pct(r, r < 0.1 ? 1 : 0)), h("div", { class: "ratebar" }, h("i", { style: `width:${Math.min(100, r * 100)}%` }), h("b", {}))), flag);
    return hover(cell, `<strong>${pct(r, 1)}</strong> of ${n} synthetic cohorts significant` + (se != null ? `<br>Monte Carlo SE ${pct(se, 1)}` : "") + (truthy ? "<br>Synchrony truly moderates here, so higher is better." : "<br>Synchrony is inert here, so this should be near 5%."));
  }
  function stress() {
    if (!DATA.scenarios.length) return [h("section", {}, h("h2", {}, "Stress test"), h("p", { class: "sub" }, "No results yet. Run `uv run syncstress run`."))];
    const cols = ["naive_two_stage", "latent_joint", "latent_joint_single", "calibrated_two_stage", "adjusted.calibrated_two_stage", "surrogate.calibrated_two_stage"];
    const detail = h("div", {});
    const body = h("tbody", {});
    function drawDetail() {
      if (!scenario(chosen.key)) chosen.key = DATA.scenarios[0].key;
      const sc = scenario(chosen.key);
      if (sc.draws && !sc.draws[chosen.method]) chosen.method = "latent_joint";
      [...body.children].forEach((tr) => tr.setAttribute("aria-selected", String(tr.dataset.key === chosen.key)));
      const methods = Object.entries(sc.methods).map(([k, m]) => h("tr", {}, h("td", {}, h("code", {}, k)), h("td", { class: "num" }, num(m.mean, 3)), h("td", { class: "num" }, num(m.empirical_sd, 3)), h("td", { class: "num" }, num(m.mean_se, 3)),
        h("td", { class: "num" }, pct(m.reject.rate, 1)), h("td", { class: "num" }, m.coverage ? pct(m.coverage.rate, 0) : "other target"), h("td", { class: "num" }, m.median_significant_abs == null ? "–" : num(m.median_significant_abs)), h("td", { class: "num" }, m.wrong_sign ? pct(m.wrong_sign.rate, 0) : "–"), h("td", { class: "num" }, `${m.failed}`), h("td", { class: "num" }, m.failed_reasons ? `${m.failed_reasons.improper} / ${m.failed_reasons.boundary} / ${m.failed_reasons.singular + (m.failed_reasons.not_converged || 0)}` : "–")));
      const perm = sc.permutation;
      const extras = h("ul", { class: "plain" },
        h("li", {}, `Estimated reliability of a dyad's score: mean ${sc.reliability_hat.mean.toFixed(2)} across cohorts (SD ${sc.reliability_hat.sd.toFixed(2)}).`),
        sc.latent_joint_test_variants && sc.latent_joint_test_variants.p_lrt ? h("li", {}, `Latent model, other tests of the same fit: likelihood ratio ${pct(sc.latent_joint_test_variants.p_lrt.rate, 1)}, Wald on the standardized coefficient ${pct(sc.latent_joint_test_variants.p_standardized_robust.rate, 1)}. The primary test is the robust Wald test of the raw coefficient.`) : null,
        perm ? h("li", {}, `Shuffled-family permutation test on ${perm.usable} cohorts with ${perm.n_permutations} shuffles each: significant in ${pct(perm.permutation.rate, 1)} (Monte Carlo SE ${pct(perm.permutation.mc_se, 1)}). On the same cohorts the Wald test gave ${pct(perm.wald.rate, 1)} and the chi-square likelihood-ratio test ${pct(perm.lrt_chi2.rate, 1)}.`) : null,
        sc.variance_trend_reject ? h("li", {}, `Outcome variance changed detectably with maternal symptoms in ${pct(sc.variance_trend_reject.rate, 0)} of cohorts.`) : null,
        sc.decision && sc.decision.supported ? h("li", {}, `Preregistered decision rule on these cohorts (primary outcome from an independent informant, on whose score the interaction is ${num(sc.target_on_informant_scale)}): primary test significant in ${pct(sc.decision.condition_1_primary_negative_and_significant.rate, 0)}, H1 supported in ${pct(sc.decision.supported.rate, 0)}, refuted in ${pct(sc.decision.refuted.rate, 0)}, neither in ${pct(sc.decision.neither_supported_nor_refuted.rate, 0)}. An abbreviated rule: ${sc.decision.n_permutations} shuffles where the plan specifies 999, and one re-pairing of mothers.`) : null,
        sc.cv_gain ? h("li", {}, `Prediction: adding measured synchrony changed out-of-sample R² by ${num(sc.cv_gain.mean, 3)} on average.`) : null,
        sc.main_mother ? h("li", {}, `Main association with the mother's report ${num(sc.main_mother.maternal)}, with an independent informant ${num(sc.main_observer.maternal)}. The paternal negative control was significant in ${pct(sc.main_mother.paternal_reject.rate, 0)} of cohorts.`) : null);
      const pick = h("select", { onchange: (e) => { chosen.method = e.target.value; drawDetail(); } }, Object.keys(sc.draws || {}).map((m) => h("option", { value: m, selected: m === chosen.method }, METHOD[m][0])));
      detail.replaceChildren(
        h("h3", {}, sc.title), h("p", { class: "sub" }, sc.question),
        h("div", { class: "grid two" }, h("div", {}, h("div", { class: "controls" }, h("label", {}, "Analysis", pick)), histogram(sc, chosen.method)), h("div", { class: "card" }, h("h4", { style: "margin:0 0 6px;font:600 15px system-ui" }, "Also measured in this scenario"), extras)),
        h("h3", {}, "Every analysis in this scenario"),
        h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Analysis"), h("th", { class: "num" }, "Mean estimate"), h("th", { class: "num" }, "SD across cohorts"), h("th", { class: "num" }, "Mean reported SE"), h("th", { class: "num" }, "Significant"), h("th", { class: "num" }, "95% interval covers truth"), h("th", { class: "num" }, "Median |estimate| when significant"), h("th", { class: "num" }, "Wrong sign when significant"), h("th", { class: "num" }, "No estimate"), h("th", { class: "num" }, "improper / zero slope variance / not a maximum"))), h("tbody", {}, methods))),
        h("p", { class: "sub" }, `True standardized interaction ${num(sc.target_interaction)}. ${sc.replicates} synthetic cohorts of ${sc.params.n_dyads} dyads with ${sc.params.n_epochs} epochs, seed ${sc.seed}. The latent model is fitted with the outcome's residual variance bounded below at 1% of the outcome's variance, because its likelihood has no maximum otherwise. A latent fit gives no estimate when its solution is improper (that bound is active, or a solution on the bound fits as well), when the between-dyad synchrony variance is zero, or when the solution is not a maximum. Coverage is shown only where the fitted coefficient's own target is the structural interaction. A fit with no estimate counts as not significant. Prefixes: adjusted adds own-RSA products, surrogate uses re-paired mothers, observer uses an independent informant.`));
    }
    DATA.scenarios.forEach((sc) => {
      const truthy = sc.target_interaction !== 0;
      const tr = h("tr", { class: "rowbtn", tabindex: 0, "data-key": sc.key, onclick: () => { chosen.key = sc.key; drawDetail(); }, onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); chosen.key = sc.key; drawDetail(); } } },
        h("td", {}, h("strong", {}, sc.title), h("div", { class: "meta" }, `${sc.params.n_dyads} dyads · ${sc.params.n_epochs} epochs · ${sc.replicates} cohorts`)),
        h("td", {}, truthy ? h("span", { class: "tag supports" }, `Yes, ${num(sc.target_interaction)}`) : h("span", { class: "tag" }, "No")),
        cols.map((c) => rateCell(sc.methods[c] ? sc.methods[c].reject : null, c.startsWith("surrogate") ? false : truthy)),
        rateCell(sc.permutation ? sc.permutation.permutation : null, truthy));
      body.append(tr);
    });
    const head = h("thead", {}, h("tr", {}, h("th", {}, "Synthetic world"), h("th", {}, "Does synchrony truly moderate?"), cols.map((c) => hover(h("th", {}, METHOD[c][0]), METHOD[c][1])), hover(h("th", {}, "Shuffled-family permutation"), "Latent model again, judged by the rank of its likelihood-ratio statistic after each dyad's physiology is assigned to another family. Exact only when physiology is exchangeable across families, which fails if synchrony is related to symptoms or the outcome. Run for the published-design scenarios that show a value.")));
    drawDetail();
    const pc = powerChart();
    return [
      h("section", {}, h("h2", {}, "Stress test on synthetic cohorts"),
        h("p", { class: "sub" }, "Each row is a world in which the truth is set by the simulation. Each cell is the share of synthetic cohorts in which an analysis reported significant moderation by synchrony. Where synchrony is inert the cell should sit near the 5% tick. Select a row for detail."),
        h("div", { class: "table-scroll" }, h("table", {}, head, body)),
        h("p", { class: "sub" }, "The “Re-paired mothers” column should stay near 5% when the moderation is truly dyadic. A high value there means the evidence does not depend on who the infant was paired with. The latent model's likelihood has several modes and often peaks at an improper solution, so it is shown fitted two ways: by a search from a fixed set of starting values under a bound on the residual variance, and from one start. No finite search certifies the highest likelihood. The optimizer check is in the results document. With twelve epochs the “Mean structure only” column sits below 5% when synchrony is inert, because its standard error is conservative there (results, section 9). ", h("button", { class: "cite", "data-claim": "C-AUD-09" }, "C-AUD-09"))),
      h("section", {}, detail),
      h("section", {}, h("h2", {}, "Design grid"), h("div", { class: "grid two" }, reliabilityChart({ minutes: 3, epochSeconds: 15, syncSd: 0.09, motherSd: 0.7, infantSd: 0.55, isPublishedVariances: true }), pc)),
    ];
  }

  // -------------------------------------------------------------- calculator
  const calc = { dyads: 166, attrition: 31, minutes: 3, epochSeconds: 15, effect: 0.15, syncSd: 0.09, motherSd: 0.7, infantSd: 0.55, direct: false, reliability: 0.15 };
  const PRESETS = {
    "Published design": { dyads: 166, attrition: 31, minutes: 3, epochSeconds: 15, direct: false },
    "Proposed design": { dyads: 800, attrition: 25, minutes: 30, epochSeconds: 15, direct: false },
    "30-second epochs for mothers": { dyads: 800, attrition: 25, minutes: 30, epochSeconds: 30, direct: false },
    "A moderator of known reliability (for example one connectivity edge, 0.15)": { dyads: 100, attrition: 20, direct: true, reliability: 0.15 },
  };
  function calculator() {
    const out = h("div", {});
    function draw() {
      const epochs = (calc.minutes * 60) / calc.epochSeconds;
      const rel = calc.direct ? calc.reliability : C.scoreReliability(epochs, calc.syncSd, calc.motherSd, calc.infantSd);
      const nOut = calc.dyads * (1 - calc.attrition / 100), se = C.interactionSe(nOut, rel, 0.04), pw = C.power(calc.effect, se), retro = C.retrodesign(calc.effect, se);
      const need = C.nForPower(calc.effect, rel, 0.8, 0.05, 0.04), needEnrolled = Math.ceil(need / (1 - calc.attrition / 100));
      out.replaceChildren(
        h("div", { class: "grid tiles" },
          tile("Reliability of the moderator", rel.toFixed(2), calc.direct ? "entered directly" : `${Math.round(epochs)} epochs per dyad`),
          tile("Power", pct(pw), `for a true interaction of −${calc.effect.toFixed(2)}`),
          tile("Smallest significant estimate", num(1.96 * se), "anything smaller cannot reach p < .05"),
          tile("Exaggeration when significant", "×" + retro.exaggeration.toFixed(1), `wrong sign ${pct(retro.wrongSign, 1)} of the time`),
          tile("Dyads needed for 80% power", needEnrolled.toLocaleString(), `${need.toLocaleString()} with the outcome`)),
        h("div", { style: "margin-top:14px" }, calc.direct ? null : reliabilityChart({ ...calc, isPublishedVariances: calc.syncSd === 0.09 && calc.motherSd === 0.7 && calc.infantSd === 0.55 && calc.epochSeconds === 15 })),
        h("p", { class: "sub", style: "margin-top:12px" }, "Approximations: independent, standardized exposure and moderator, a linear outcome, an association of 0.20 between exposure and outcome, loss to follow-up at random. Power here is for an estimator that uses the mean structure only. Reliability is within one session; it says nothing about stability across days. Entering a reliability directly covers a noisy moderator only, not a noisy outcome or exposure. The stress test checks these formulas against simulation."));
    }
    function field(key, label, min, max, step, fmt, hint) {
      const o = h("output", {}, fmt(calc[key]));
      const input = h("input", { type: "range", min, max, step, value: calc[key], id: "f-" + key, oninput: (e) => { calc[key] = +e.target.value; o.textContent = fmt(calc[key]); draw(); } });
      return h("div", { class: "field" }, h("label", { for: "f-" + key }, label), o, input, hint ? h("small", {}, hint) : null);
    }
    const panel = h("div", { class: "card" });
    function drawPanel() {
      panel.replaceChildren(
        h("div", { class: "presets" }, Object.entries(PRESETS).map(([name, p]) => h("button", { class: "btn", onclick: () => { Object.assign(calc, p); drawPanel(); draw(); } }, name))),
        field("dyads", "Dyads enrolled", 40, 3000, 10, (v) => v.toLocaleString()),
        field("attrition", "Lost before the outcome", 0, 60, 1, (v) => v + "%"),
        field("effect", "True standardized interaction", 0.05, 0.6, 0.01, (v) => "−" + v.toFixed(2), "0.15 turns an association of 0.20 into 0.05 at one SD above mean synchrony."),
        h("div", { class: "field" }, h("label", { for: "f-direct" }, "Enter the moderator's reliability directly"), h("input", { type: "checkbox", id: "f-direct", checked: calc.direct, onchange: (e) => { calc.direct = e.target.checked; drawPanel(); draw(); } }),
          h("small", {}, "For any noisy moderator, not only RSA synchrony.")),
        calc.direct ? field("reliability", "Reliability", 0.05, 1, 0.01, (v) => v.toFixed(2)) : [
          field("minutes", "Usable recording per dyad", 1.5, 60, 0.5, (v) => v + " min"),
          field("epochSeconds", "Epoch length", 10, 60, 5, (v) => v + " s", "The adult method this literature cites is defined on 30-second epochs."),
          field("syncSd", "Between-dyad SD of the true slope", 0.03, 0.3, 0.01, (v) => v.toFixed(2), "0.09 is one of four readings of the published tables, which run from 0.090 to 0.100."),
          field("motherSd", "Within-person SD of mother RSA", 0.3, 1.2, 0.05, (v) => v.toFixed(2)),
          field("infantSd", "Residual SD of infant RSA", 0.3, 1.2, 0.05, (v) => v.toFixed(2))]);
    }
    drawPanel(); draw();
    return [h("section", {}, h("h2", {}, "Design calculator"),
      h("p", { class: "sub" }, "What a study can detect, given how well it measures the moderator. Defaults are the published design with planning variances read from the published tables, which the paper does not report directly. ", h("button", { class: "cite", "data-claim": "C-AUD-03" }, "C-AUD-03")),
      h("div", { class: "grid calc" }, panel, out),
      h("p", { class: "sub" }, "The standard error behind these figures is the small-effect form. It leaves out two terms that grow with the square of the interaction, so for a large interaction measured with low reliability (for example -0.50 at 12 epochs) the power shown is too high. The stress test is the check for those cases."))];
  }

  // --------------------------------------------------------------- documents
  let docName = Object.keys(DATA.docs)[0];
  function documents() {
    const names = Object.keys(DATA.docs);
    if (!names.length) return [h("section", {}, h("p", { class: "sub" }, "No documents found in docs/."))];
    if (!DATA.docs[docName]) docName = names[0];
    return [h("section", {}, h("div", { class: "docnav" }, names.map((n) => h("button", { class: "btn", "aria-pressed": String(n === docName), onclick: () => { docName = n; select("documents"); } }, DATA.docs[n].title))),
      h("div", { class: "doc", html: DATA.docs[docName].html }))];
  }

  // -------------------------------------------------------------------- tabs
  const TABS = [["overview", "Overview", overview], ["evidence", "Evidence map", evidence], ["published", "Published numbers", published], ["design", "Causal design", design], ["stress", "Stress test", stress], ["calculator", "Design calculator", calculator], ["documents", "Documents", documents]];
  const tabs = document.getElementById("tabs");
  function select(id) {
    const tab = TABS.find((t) => t[0] === id) || TABS[0];
    [...tabs.children].forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab[0])));
    hideTip();
    view.replaceChildren(...tab[2]().filter(Boolean));
    if (location.hash.slice(1) !== tab[0]) history.replaceState(null, "", "#" + tab[0]);
    window.scrollTo(0, 0);
  }
  TABS.forEach(([id, label]) => tabs.append(h("button", { role: "tab", "data-tab": id, onclick: () => select(id) }, label)));
  const REPOSITORY = "https://github.com/samuelkahessay/syncstress";
  const foot = document.getElementById("foot");
  foot.textContent = `Built ${DATA.built_at} from evidence/, docs/ and results/ in the repository. Self-contained: this page makes no network requests. Simulation results are synthetic. Nobody named in the sources was contacted or has endorsed this. `;
  foot.appendChild(h("a", { href: REPOSITORY, rel: "noopener" }, "Source, tests and results on GitHub"));
  select(location.hash.slice(1) || "overview");
  window.__workbench = { select, DATA };
})();
