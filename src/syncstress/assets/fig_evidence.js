// Figures drawn from the evidence base and the published tables: every claim as one mark (claim-map), the reported
// finding (published-fan) and the outcome-variance signature the fitted model implies (variance-u).
(function () {
  "use strict";
  const { DATA, h, s, num, int, STANCE, KIND } = WB;
  const MINUS = "\u2212";

  function audit() {
    if (!DATA.audit) throw new Error("results/published_audit.json is missing; run `syncstress audit`");
    return DATA.audit;
  }

  // A pointer crosshair over a plot frame. readout(xValue) returns the tooltip body for that x.
  function crosshair(f, x, readout) {
    const cursor = s("line", { class: "cursor", x1: 0, x2: 0, y1: f.y0, y2: f.y1, visibility: "hidden" });
    const hit = s("rect", { class: "ev-hit", x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1 });
    hit.addEventListener("pointermove", (e) => {
      const px = Math.max(f.x0, Math.min(f.x1, e.clientX - f.svg.getBoundingClientRect().left));
      cursor.setAttribute("x1", px);
      cursor.setAttribute("x2", px);
      cursor.setAttribute("visibility", "visible");
      WB.tip.show(e, readout(x.invert(px)));
    });
    hit.addEventListener("pointerleave", () => { cursor.setAttribute("visibility", "hidden"); WB.tip.hide(); });
    f.svg.prepend(hit);
    f.svg.append(cursor);
  }

  // ---------------------------------------------------------------- claim map
  const STANCES = ["supports", "context", "challenges"];
  const KINDS = ["finding", "inference", "gap"];
  const SHORT_STANCE = { supports: "Supports", context: "Context", challenges: "Challenges" };

  // The kind of a claim is its shape; the stance is its colour and its zone.
  function glyph(kind, tone) {
    const mark = {
      finding: () => s("circle", { class: "fill", cx: 7, cy: 7, r: 5.5 }),
      inference: () => s("path", { class: "fill", d: "M7 0.8L13.2 7 7 13.2 0.8 7z" }),
      gap: () => s("circle", { class: "hollow", cx: 7, cy: 7, r: 5 }),
    }[kind];
    if (!mark) throw new Error(`unknown claim kind "${kind}"`);
    return s("svg", { class: `ev-glyph ev-${tone}`, viewBox: "0 0 14 14", width: 14, height: 14, "aria-hidden": "true" }, mark());
  }

  // "Lan Q, Zhang C, ... (2024). Title" -> "Lan et al. (2024)".
  function shortCitation(src) {
    const m = /^(.*?)\s*\((\d{4}[a-z]?)\)/.exec(src.citation);
    if (!m) return src.citation.length > 60 ? src.citation.slice(0, 59) + "…" : src.citation;
    const authors = m[1].split(/,\s*/).filter(Boolean).map((a) => a.replace(/\s+[A-Z]{1,4}$/, ""));
    const who = authors.length === 1 ? authors[0] : authors.length === 2 ? `${authors[0]} and ${authors[1]}` : `${authors[0]} et al.`;
    return `${who} (${m[2]})`;
  }

  function clip(text, max) {
    if (text.length <= max) return text;
    const cut = text.slice(0, max);
    return cut.slice(0, Math.max(cut.lastIndexOf(" "), max - 20)).replace(/[\s,;:.]+$/, "") + "…";
  }

  // opts: { node: id of the highlighted row | null, onNode(id) }. The returned element's update(opts) changes the
  // highlighted row without rebuilding the map, so focus stays where it was.
  WB.register("claim-map", (opts) => {
    const state = { node: opts.node || null, onNode: opts.onNode || null };
    const nodes = Object.entries(DATA.nodes).map(([id, n]) => ({ id, title: n.title, summary: n.summary }));
    const rows = new Map(nodes.map((n) => [n.id, { supports: [], context: [], challenges: [] }]));
    for (const c of DATA.claims) {
      if (!STANCES.includes(c.stance)) throw new Error(`claim ${c.id} has unknown stance "${c.stance}"`);
      for (const id of c.nodes) {
        if (!rows.has(id)) throw new Error(`claim ${c.id} bears on unknown node "${id}"`);
        rows.get(id)[c.stance].push(c);
      }
    }
    // Within a zone, published findings sit nearest the centre, then inferences, then search gaps; ties keep file order.
    for (const row of rows.values()) for (const st of STANCES) row[st].sort((a, b) => KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind));
    const widest = Object.fromEntries(STANCES.map((st) => [st, Math.max(1, ...[...rows.values()].map((r) => r[st].length))]));
    const zoneColumns = STANCES.map((st) => `minmax(0, ${widest[st]}fr)`).join(" ");
    const marksTotal = [...rows.values()].reduce((a, r) => a + STANCES.reduce((b, st) => b + r[st].length, 0), 0);

    function describe(c) {
      const srcs = (c.sources || []).map((id) => DATA.sources[id]).filter(Boolean);
      const cited = srcs.length ? shortCitation(srcs[0]) + (srcs.length > 1 ? `, and ${srcs.length - 1} more` : "") : null;
      return WB.tipText(`${c.id}: ${KIND[c.kind]}`, clip(c.statement, 160), cited);
    }

    // Roving tabindex: one tab stop per row; arrows move along the row and between rows.
    const rowMarks = [];
    function activate(r, i, focus) {
      const marks = rowMarks[r];
      marks.forEach((m, j) => { m.tabIndex = j === i ? 0 : -1; });
      if (focus) marks[i].focus();
    }
    function nearest(r, x) {
      let best = 0, gap = Infinity;
      rowMarks[r].forEach((m, j) => {
        const box = m.getBoundingClientRect(), d = Math.abs(box.left + box.width / 2 - x);
        if (d < gap) { gap = d; best = j; }
      });
      return best;
    }
    function onKey(e, r, i) {
      const marks = rowMarks[r];
      const along = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: marks.length - 1 }[e.key];
      if (along != null) {
        e.preventDefault();
        activate(r, Math.max(0, Math.min(marks.length - 1, along)), true);
        return;
      }
      const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
      if (!step) return;
      e.preventDefault();
      let next = r + step;
      while (next >= 0 && next < rowMarks.length && !rowMarks[next].length) next += step;
      if (next < 0 || next >= rowMarks.length) return;
      const box = marks[i].getBoundingClientRect();
      activate(next, nearest(next, box.left + box.width / 2), true);
    }

    function markButton(c, r) {
      const b = h("button", {
        type: "button", class: "ev-mark", tabindex: -1, "data-claim": c.id, "data-stance": c.stance, "data-kind": c.kind,
        "aria-label": `${c.id}, ${KIND[c.kind]}, ${STANCE[c.stance]}`,
        onclick: (e) => {
          // The kit's document handler closes the drawer on any click outside it, so this click stops here.
          e.stopPropagation();
          activate(r, rowMarks[r].indexOf(b), false);
          WB.openClaim(c.id);
        },
      }, glyph(c.kind, c.stance));
      b.addEventListener("keydown", (e) => onKey(e, r, rowMarks[r].indexOf(b)));
      return WB.tip.bind(b, () => describe(c));
    }

    const rowEls = nodes.map((n, r) => {
      const row = rows.get(n.id);
      const zones = Object.fromEntries(STANCES.map((st) => [st, row[st].map((c) => markButton(c, r))]));
      // Visual order, left to right: supports from the far end inward, then context, then challenges outward.
      rowMarks[r] = [...zones.supports.slice().reverse(), ...zones.context, ...zones.challenges];
      if (rowMarks[r].length) rowMarks[r][0].tabIndex = 0;
      const counts = STANCES.map((st) => `${int(row[st].length)} ${SHORT_STANCE[st].toLowerCase()}`).join(", ");
      const label = h("button", { type: "button", class: "ev-node", "aria-pressed": "false", onclick: () => {
        if (state.onNode) state.onNode(n.id);
        else el.update({ node: state.node === n.id ? null : n.id });
      } }, h("span", { class: "ev-nhead" }, h("span", { class: "ev-nid" }, n.id), " ", h("span", { class: "ev-ntitle" }, n.title)), h("span", { class: "ev-nsum" }, n.summary));
      return h("div", { class: "ev-row", role: "group", "data-node": n.id, "aria-label": `${n.id} ${n.title}. ${n.summary} ${counts}` },
        label,
        h("div", { class: "ev-zones", style: `grid-template-columns:${zoneColumns}` },
          STANCES.map((st) => h("div", { class: "ev-zone", "data-stance": st }, zones[st]))));
    });

    const head = h("div", { class: "ev-head", "aria-hidden": "true" }, h("span", {}),
      h("div", { class: "ev-zones", style: `grid-template-columns:${zoneColumns}` },
        h("span", { class: "ev-zone-name", "data-stance": "supports" }, h("span", { class: "ev-long" }, "← " + STANCE.supports), h("span", { class: "ev-short" }, "← " + SHORT_STANCE.supports)),
        h("span", { class: "ev-zone-name", "data-stance": "context" }, STANCE.context),
        h("span", { class: "ev-zone-name", "data-stance": "challenges" }, h("span", { class: "ev-long" }, STANCE.challenges + " →"), h("span", { class: "ev-short" }, SHORT_STANCE.challenges + " →"))));
    const map = h("div", { class: "ev-map", style: `--ev-marks:${STANCES.reduce((a, st) => a + widest[st], 0)}` }, head, rowEls);

    const claimsBy = (key, value) => DATA.claims.filter((c) => c[key] === value).length;
    const alternatives = nodes.filter((n) => /^A\d+$/.test(n.id));
    const others = nodes.length - alternatives.length - 1;
    const findings = DATA.claims.filter((c) => c.kind === "finding");
    const matched = findings.filter((c) => DATA.log[c.id] && DATA.log[c.id].status === "match").length;

    const legend = h("ul", { class: "legend ev-legend" },
      STANCES.map((st) => h("li", {}, glyph("finding", st), h("span", {}, STANCE[st]))),
      h("li", { class: "ev-legend-break", "aria-hidden": "true" }),
      KINDS.map((k) => h("li", {}, glyph(k, "ink"), h("span", {}, KIND[k]))));

    const el = WB.figure({
      id: "claim-map",
      basis: "evidence",
      title: `${int(DATA.claims.length)} claims in the evidence base: ${int(claimsBy("stance", "supports"))} support the buffering reading, ${int(claimsBy("stance", "challenges"))} challenge it, ${int(claimsBy("stance", "context"))} are context`,
      deck: `Rows are the published hypothesis, ${alternatives.length} alternatives (${alternatives[0].id} to ${alternatives[alternatives.length - 1].id}) and ${others} further topics. ` +
        `A claim appears once in each row it bears on, ${int(marksTotal)} marks in all. A mark is a claim, not a weight of evidence: the map shows where the argument is contested, not a vote.`,
      body: map,
      legend,
      note: `“Supports” and “challenges” are relative to the published buffering reading, as recorded in the evidence base. ` +
        `${int(matched)} of ${int(findings.length)} published findings carry a quote matched verbatim against the fetched record` + (DATA.checked_at ? `, checked ${DATA.checked_at}` : "") +
        `. Inferences and search gaps are labelled and never quoted. Select a mark to read the claim and its source; arrow keys move between marks.`,
      table: () => {
        const totals = KINDS.map(() => 0), out = [];
        for (const n of nodes) for (const st of STANCES) {
          const byKind = KINDS.map((k, i) => { const count = rows.get(n.id)[st].filter((c) => c.kind === k).length; totals[i] += count; return count; });
          out.push([n.id, STANCE[st], ...byKind.map(int), int(rows.get(n.id)[st].length)]);
        }
        out.push(["All rows", "All", ...totals.map(int), int(marksTotal)]);
        return { columns: ["Row", "Stance", ...KINDS.map((k) => KIND[k]), "Marks"], rows: out };
      },
    });

    el.update = (next) => {
      Object.assign(state, next);
      if (state.node) map.dataset.node = state.node;
      else delete map.dataset.node;
      for (const row of rowEls) {
        const on = row.dataset.node === state.node;
        row.classList.toggle("is-on", on);
        row.querySelector(".ev-node").setAttribute("aria-pressed", String(on));
      }
    };
    el.update({});
    return el;
  });

  // ------------------------------------------------------------ published fan
  const panelHeight = (width) => Math.round(Math.max(250, Math.min(320, width * 0.66)));
  function panel(letter, title, svg) {
    return h("div", { class: "ev-panel" }, h("p", { class: "ev-panel-title" }, h("span", { class: "ev-panel-letter" }, letter), " ", title), svg);
  }

  WB.register("published-fan", () => {
    const { published: P, derived: D } = audit();
    const names = [`${MINUS}1 SD synchrony`, "mean synchrony", "+1 SD synchrony"];
    const short = [`${MINUS}1 SD`, "mean", "+1 SD"];
    const levels = P.sync_levels.map((sync, i) => ({ sync, slope: P.simple_slopes[i], name: names[i], short: short[i], color: `var(--seq-blue-${2 + 2 * i})` }));
    const slopeAt = (sync) => P.b_dep_at_zero_sync + P.b_interaction * sync;
    const e0 = Math.max(0, P.epds_mean - 2 * P.epds_sd), e1 = P.epds_mean + 2 * P.epds_sd;
    const diff = (slope, epds) => slope * (epds - P.epds_mean);
    const [fsMin, fsMax] = P.factor_score_range;
    const pad = D.sync_sd / 2;
    const s0 = Math.min(fsMin, ...P.sync_levels) - pad, s1 = Math.max(P.johnson_neyman_bound, fsMax, ...P.sync_levels) + pad;

    function fan(width) {
      // Wide panels name each line at its end on two lines; narrow ones keep one short line, still outside the plot.
      const wide = width >= 420;
      const ends = levels.map((l) => (wide ? [`slope ${num(l.slope)}`, `${l.short}, synchrony ${num(l.sync)}`] : [`${l.short}: ${num(l.slope)}`]));
      const right = Math.ceil(Math.max(...ends.flat().map((t) => WB.measure(t, 12, 600)))) + 14;
      const f = WB.plot(width, panelHeight(width), { l: 44, r: right, t: 34, b: 52 });
      const ys = levels.flatMap((l) => [diff(l.slope, e0), diff(l.slope, e1)]);
      const x = WB.scale.linear(e0, e1, f.x0, f.x1);
      const y = WB.scale.linear(Math.min(...ys) * 1.08, Math.max(...ys) * 1.08, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: 5, format: (t) => num(t, 0), label: "Predicted difference in internalizing (CBCL points)" });
      const xLabel = ["Maternal depressive symptoms at 6 months (EPDS)", "Maternal depressive symptoms (EPDS)"].find((t) => WB.measure(t) <= f.x1 - f.x0 + 40) || "EPDS";
      WB.axis.x(f.svg, x, { y: f.y0, ticks: 5, format: (t) => num(t, 0), label: xLabel });
      f.svg.append(s("line", { class: "baseline", x1: f.x0, x2: f.x1, y1: y(0), y2: y(0) }));
      levels.forEach((l, i) => {
        const yEnd = y(diff(l.slope, e1));
        f.svg.append(s("line", { class: "series-line", x1: x(e0), y1: y(diff(l.slope, e0)), x2: x(e1), y2: yEnd, stroke: l.color }),
          s("circle", { class: "end-dot", cx: x(e1), cy: yEnd, r: 4.5, fill: l.color }));
        f.svg.append(s("text", { class: "strong halo", x: x(e1) + 10, y: yEnd + (wide ? 0 : 4) }, ends[i][0]));
        if (wide) f.svg.append(s("text", { class: "halo", x: x(e1) + 10, y: yEnd + 15 }, ends[i][1]));
      });
      f.svg.append(s("circle", { class: "ring-dot", cx: x(P.epds_mean), cy: y(0), r: 4 }));
      crosshair(f, x, (epds) => WB.tipText(`EPDS ${num(epds, 1)}`, ...levels.map((l) => `${l.name}: ${num(diff(l.slope, epds), 1)} CBCL points`), `relative to EPDS ${num(P.epds_mean)}, the sample mean`));
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `Three straight lines through the sample mean EPDS, with the reported simple slopes ${levels.map((l) => `${num(l.slope)} at ${l.name}`).join(", ")}.`);
      return f.svg;
    }

    function slopeLine(width) {
      const f = WB.plot(width, panelHeight(width), { l: 44, r: 16, t: 34, b: 52 });
      const vals = [slopeAt(s0), slopeAt(s1), ...levels.map((l) => l.slope)];
      const x = WB.scale.linear(s0, s1, f.x0, f.x1);
      const y = WB.scale.linear(Math.min(...vals) - 0.45, Math.max(...vals) + 0.25, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: 5, format: (t) => num(t, 1), label: "Simple slope (CBCL points per EPDS point)" });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: width < 420 ? 4 : 6, format: (t) => num(t, 2), label: "RSA synchrony" });
      f.svg.append(s("line", { class: "baseline", x1: f.x0, x2: f.x1, y1: y(0), y2: y(0) }));
      // The range of the published factor scores, as a bar just above the axis.
      const barY = f.y0 - 12, bx = x(P.johnson_neyman_bound);
      const rangeLabel = [`published factor scores, ${num(fsMin)} to ${num(fsMax)}`, `factor scores, ${num(fsMin)} to ${num(fsMax)}`]
        .find((t) => x(fsMin) + WB.measure(t) < bx - 8) || "factor scores";
      f.svg.append(s("rect", { class: "ev-range", x: x(fsMin), y: barY - 4, width: x(fsMax) - x(fsMin), height: 8, rx: 4 }),
        s("text", { class: "halo", x: x(fsMin), y: barY - 10 }, rangeLabel));
      // The region-of-significance bound, in the paper's own terms only.
      f.svg.append(s("g", { class: "ref-line" }, s("line", { x1: bx, x2: bx, y1: f.y0, y2: f.y1 }),
        s("text", { class: "halo", x: bx - 6, y: f.y1 + 10, "text-anchor": "end" }, "reported region of significance"),
        s("text", { class: "halo", x: bx - 6, y: f.y1 + 25, "text-anchor": "end" }, `synchrony > ${num(P.johnson_neyman_bound)} (${num(P.johnson_neyman_bound_in_sd)} SD)`)));
      f.svg.append(s("line", { class: "series-line ev-ink-line", x1: x(s0), y1: y(slopeAt(s0)), x2: x(s1), y2: y(slopeAt(s1)) }));
      levels.forEach((l) => {
        const dot = s("circle", { class: "end-dot", cx: x(l.sync), cy: y(l.slope), r: 5, fill: l.color });
        WB.tip.bind(dot, () => WB.tipText(`Reported slope ${num(l.slope)}`, `${l.name}, ${num(l.sync)}`, `The line gives ${num(slopeAt(l.sync))}`));
        // The line falls to the right, so above-right and below-left of a point are clear of it. Above-right is used
        // unless it would reach the bound's two-line label at the top of the plot or the bound's line.
        const above = y(l.slope) - 21 > f.y1 + 30 && x(l.sync) + 9 + WB.measure(l.short) < bx - 6;
        f.svg.append(dot, s("text", { class: "halo", x: x(l.sync) + (above ? 9 : -9), y: y(l.slope) + (above ? -9 : 17), "text-anchor": above ? "start" : "end" }, l.short));
      });
      crosshair(f, x, (sync) => WB.tipText(`Slope ${num(slopeAt(sync))}`, `synchrony ${num(sync, 3)}`, `${num(P.b_dep_at_zero_sync)} ${MINUS} ${num(Math.abs(P.b_interaction))} × synchrony`));
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `The simple slope ${num(P.b_dep_at_zero_sync)} ${MINUS} ${num(Math.abs(P.b_interaction))} times synchrony, with the three reported slopes, the range of published factor scores and the reported region-of-significance bound at ${num(P.johnson_neyman_bound)}.`);
      return f.svg;
    }

    function draw(width) {
      const twoUp = width >= 760, gap = 28, w = twoUp ? Math.floor((width - gap) / 2) : width;
      return h("div", { class: "ev-panels" + (twoUp ? " two-up" : "") },
        panel("a", "The three reported simple slopes", fan(w)),
        panel("b", "The simple slope as a line in synchrony", slopeLine(w)));
    }
    const body = h("div", { class: "plot" });
    WB.mount(body, draw);
    const [lo, , hi] = levels;
    return WB.figure({
      id: "published-fan",
      basis: "published",
      title: `As reported: the slope of child internalizing on maternal symptoms is ${num(lo.slope)} at low synchrony (${lo.short}) and ${num(hi.slope)} at high synchrony (${hi.short})`,
      deck: `Panel a draws the simple slopes the paper reports at synchrony one SD below the mean, at the mean and one SD above, as differences from a mother at the mean EPDS (${num(P.epds_mean)}). ` +
        `Panel b draws the slope implied by the Table 2 coefficients, ${num(P.b_dep_at_zero_sync)} ${MINUS} ${num(Math.abs(P.b_interaction))} × synchrony.`,
      body,
      note: [`Lines show reported slopes only, drawn through the sample mean; intercept differences are not shown. The line in panel b meets the reported slopes within rounding. ` +
        `The paper reports the region of significance as synchrony > ${num(P.johnson_neyman_bound)} (${num(P.johnson_neyman_bound_in_sd)} SD). Its estimated factor scores ranged from ${num(fsMin)} to ${num(fsMax)}, a range the authors attribute to shrinkage. `,
        WB.cite("C-LAN-01"), " ", WB.cite("C-LAN-05")],
      table: () => ({
        columns: ["Synchrony level", { label: "Synchrony", num: true }, { label: "Reported simple slope", num: true }, { label: "Line from Table 2", num: true }],
        rows: levels.map((l) => [l.name, num(l.sync), num(l.slope), num(slopeAt(l.sync))]),
      }),
    });
  });

  // --------------------------------------------------------------- variance U
  // The audit names each level "mean", "+1 SD", "-1 SD" or "EPDS of 0"; this places one on the EPDS axis.
  function epdsAt(key, P) {
    if (key === "mean") return P.epds_mean;
    const sd = /^([+-]?\d+(?:\.\d+)?) SD$/.exec(key);
    if (sd) return P.epds_mean + Number(sd[1]) * P.epds_sd;
    const raw = /^EPDS of (\d+(?:\.\d+)?)$/.exec(key);
    if (raw) return Number(raw[1]);
    throw new Error(`unknown EPDS level "${key}" in variance_component_by_epds`);
  }

  WB.register("variance-u", () => {
    const { published: P, derived: D } = audit();
    const curve = (epds) => (P.b_sync + P.b_interaction * (epds - P.epds_mean)) ** 2 * D.sync_sd ** 2;
    const levelName = (key) => key.replace("-", MINUS);
    const points = Object.entries(D.variance_component_by_epds).map(([key, value]) => ({ key, value, epds: epdsAt(key, P) })).sort((a, b) => a.epds - b.epds);
    // The curve is drawn from the coefficients; the dots are the audit's own numbers. They must agree.
    const missed = points.filter((p) => !(Math.abs(curve(p.epds) - p.value) <= 0.005 + 1e-6 * Math.abs(p.value)));
    if (missed.length) {
      throw new Error("the curve drawn from the published coefficients misses the audit's own values: " +
        missed.map((p) => `${levelName(p.key)} drawn ${num(curve(p.epds), 3)}, audit ${num(p.value, 3)}`).join("; "));
    }
    const total = P.cbcl_sd ** 2;
    const e1 = P.epds_mean + 2 * P.epds_sd;
    const low = points.reduce((a, b) => (b.value < a.value ? b : a)), high = points.reduce((a, b) => (b.value > a.value ? b : a));
    const at = (p) => (p.key === "mean" ? "the mean EPDS" : p.key.startsWith("EPDS") ? `an ${p.key}` : `EPDS ${levelName(p.key)}`);
    const sdFrom = (epds) => (epds - P.epds_mean) / P.epds_sd;

    function draw(width) {
      const f = WB.plot(width, Math.round(Math.max(260, Math.min(360, width * 0.42))), { l: 44, r: 20, t: 34, b: 68 });
      const x = WB.scale.linear(0, e1, f.x0, f.x1);
      const y = WB.scale.linear(0, Math.max(high.value, total) * 1.1, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: 5, format: (t) => num(t, 0), label: width < 460 ? "Variance from synchrony (CBCL points²)" : "Outcome variance attributed to unobserved synchrony (CBCL points²)" });
      for (const p of points) if (Math.abs(sdFrom(p.epds)) <= 1 + 1e-9) f.svg.append(s("line", { class: "grid", x1: x(p.epds), x2: x(p.epds), y1: f.y0, y2: f.y1 }));
      WB.axis.x(f.svg, x, { y: f.y0, ticks: points.map((p) => p.epds), format: (t) => (t === 0 ? "0" : num(t, 2)) });
      const axisG = f.svg.lastChild;
      for (const p of points) if (!p.key.startsWith("EPDS")) axisG.append(s("text", { class: "ev-sublabel", x: x(p.epds), y: f.y0 + 33, "text-anchor": p.epds === e1 ? "end" : "middle" }, levelName(p.key)));
      axisG.append(s("text", { class: "axis-label", x: (f.x0 + f.x1) / 2, y: f.y0 + 54, "text-anchor": "middle" }, "Maternal depressive symptoms at 6 months (EPDS)"));
      WB.refLine(f.svg, { y, at: total, from: f.x0, to: f.x1, anchor: "start", label: `total outcome variance ${num(total, 1)}` });
      const pts = [];
      for (let i = 0; i <= 240; i += 1) { const e = (e1 * i) / 240; pts.push(`${x(e).toFixed(1)} ${y(curve(e)).toFixed(1)}`); }
      f.svg.append(s("path", { class: "series-line ev-ink-line", d: "M" + pts.join("L") }));
      const bottom = P.epds_mean - P.b_sync / P.b_interaction;
      for (const p of points) {
        const cx = x(p.epds), cy = y(p.value), label = num(p.value, 1);
        // Left of the curve's lowest point the curve falls to the right, so the label goes up and right; past it, up and left.
        const place = p.epds === e1 ? { x: cx - 10, y: cy + 4, a: "end" } : Math.abs(p.epds - bottom) < P.epds_sd / 2 ? { x: cx, y: cy - 10, a: "middle" }
          : p.epds < bottom ? { x: cx + 8, y: cy - 8, a: "start" } : { x: cx - 8, y: cy - 8, a: "end" };
        const dot = s("circle", { class: "ring-dot", cx, cy, r: 5 });
        WB.tip.bind(dot, () => WB.tipText(`${num(p.value, 2)}, the audit's value`, `EPDS ${num(p.epds, 2)} (${levelName(p.key)})`, `The curve gives ${num(curve(p.epds), 2)}`));
        f.svg.append(dot, s("text", { class: "strong halo", x: place.x, y: place.y, "text-anchor": place.a }, label));
      }
      crosshair(f, x, (epds) => WB.tipText(`${num(curve(epds), 1)} attributed to synchrony`, `EPDS ${num(epds, 1)}, ${num(sdFrom(epds), 1)} SD from the mean`, `of a total outcome variance of ${num(total, 1)}`));
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `A U-shaped curve of model-implied outcome variance against EPDS, through the audit's values ${points.map((p) => `${num(p.value, 1)} at ${levelName(p.key)}`).join(", ")}. The table view lists them.`);
      return f.svg;
    }
    const body = h("div", { class: "plot" });
    WB.mount(body, draw);
    return WB.figure({
      id: "variance-u",
      basis: "published",
      title: `Model-implied, not observed: the outcome variance the fitted model attributes to unobserved synchrony is ${num(low.value, 1)} at ${at(low)} and ${num(high.value, 1)} at ${at(high)}`,
      deck: `The curve is (B_sync + B_interaction × (EPDS ${MINUS} mean))² × Var(synchrony) from the published coefficients (B_sync ${num(P.b_sync)}, B_interaction ${num(P.b_interaction)}, synchrony SD ${num(D.sync_sd)}). ` +
        `Ringed dots are the audit's own ${points.length} values, and the figure checks that the curve passes through them.`,
      body,
      note: [`Model-implied quantities, not observed ones, and not inconsistencies: a conditional variance above the total at one EPDS level is not a contradiction, because only the average is bounded. ` +
        `Averaged over EPDS it is ${num(D.variance_component_average, 1)} of a total outcome variance of ${num(total, 1)}. ` +
        `This is a prediction of the fitted model under normal, independent synchrony, and the existing data could check the U shape. With ${int(P.n_outcome)} outcomes that comparison would be noisy, and a variance pattern of this shape has other possible causes. `,
        WB.cite("C-AUD-07"), " ", WB.cite("C-AUD-02")],
      table: () => ({
        caption: `Total outcome variance ${num(total, 1)}; averaged over EPDS ${num(D.variance_component_average, 1)}.`,
        columns: ["EPDS level", { label: "EPDS", num: true }, { label: "Audit value", num: true }, { label: "Curve", num: true }],
        rows: points.map((p) => [levelName(p.key), num(p.epds, 2), num(p.value, 2), num(curve(p.epds), 2)]),
      }),
    });
  });
})();
