// The three charts the page had before the figure kit, rebuilt on it. Later figures replace them:
// legacy-histogram by cohort-rain, legacy-reliability by reliability-cloud, legacy-power by power-landscape.
(function () {
  "use strict";
  const { DATA, C, h, s, num, pct, int, METHOD } = WB;
  const PUB = DATA.designs.published;
  const PLAN = DATA.constants.planning;
  const minutesFor = (epochs, epochSeconds) => (epochs * epochSeconds) / 60;
  const plotHeight = (width) => Math.round(Math.max(230, Math.min(320, width * 0.5)));

  // ------------------------------------------------------------ histogram
  const OUTCOME = {
    none: { label: "Not significant", token: "neutral-mark", shape: "rect" },
    right: { label: "Significant, true direction", token: "series-1", shape: "rect" },
    wrong: { label: "Significant and misleading: wrong sign, or synchrony is inert", token: "series-2", shape: "rect" },
  };
  // opts: { scenario, method, onMethod }. With onMethod, a control above the plot picks among the saved analyses.
  WB.register("legacy-histogram", (opts) => {
    const key = opts.scenario || "published_signal", method = opts.method || "latent_joint";
    const sc = WB.scenario(key);
    if (!sc) throw new Error(`no scenario "${key}"`);
    const draws = sc.draws && sc.draws[method];
    const truth = sc.target_interaction;
    if (!draws) {
      return WB.figure({ id: "legacy-histogram", basis: "synthetic", title: `${METHOD[method].label}: ${sc.title}`, body: h("p", { class: "sub" }, "No per-cohort estimates were saved for this analysis.") });
    }
    const lo = -1.2, hi = 1.2, step = 0.1, nb = Math.round((hi - lo) / step);
    const bins = Array.from({ length: nb }, (_, i) => ({ from: lo + i * step, none: 0, right: 0, wrong: 0 }));
    draws.estimate.forEach((e, i) => {
      const bin = bins[Math.min(nb - 1, Math.max(0, Math.floor((e - lo) / step)))];
      if (!draws.significant[i]) bin.none += 1;
      else if (truth !== 0 && Math.sign(e) === Math.sign(truth)) bin.right += 1;
      else bin.wrong += 1;
    });
    const total = draws.estimate.length, sig = draws.significant.reduce((a, b) => a + b, 0);
    const present = Object.keys(OUTCOME).filter((k) => bins.some((b) => b[k] > 0));
    const published = DATA.audit && DATA.audit.derived.standardized_interaction;
    const showPublished = published != null && sc.params.n_dyads === PUB.n_dyads && Math.abs(published - truth) > 0.12;

    function draw(width) {
      const f = WB.plot(width, plotHeight(width), { l: 48, r: 12, t: 30, b: 50 });
      const top = Math.max(...bins.map((b) => b.none + b.right + b.wrong));
      const x = WB.scale.linear(lo, hi, f.x0, f.x1), y = WB.scale.linear(0, top * 1.08, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: 4, format: (t) => int(t), label: "Synthetic cohorts" });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: width < 420 ? [-1, 0, 1] : [-1, -0.5, 0, 0.5, 1], format: (t) => num(t, 1), label: "Estimated standardized interaction" });
      const bw = x(lo + step) - x(lo);
      for (const b of bins) {
        let base = f.y0;
        for (const k of ["none", "right", "wrong"]) {
          if (!b[k]) continue;
          const height = Math.max(1, f.y0 - y(b[k]));
          const rect = s("rect", { x: x(b.from) + 1, y: base - height, width: Math.max(1, bw - 2), height, rx: Math.min(2, (bw - 2) / 2), fill: `var(--${OUTCOME[k].token})` });
          WB.tip.bind(rect, () => WB.tipText(`${int(b[k])} of ${int(total)} cohorts`, `${num(b.from, 1)} to ${num(b.from + step, 1)}`, OUTCOME[k].label), { focusable: false });
          f.svg.append(rect);
          base -= height + 2;
        }
      }
      WB.refLine(f.svg, { x, at: truth, from: f.y0, to: f.y1, name: "truth" });
      if (showPublished) {
        const label = `published ${num(published)}`, room = Math.abs(x(published) - x(truth)) - 10;
        WB.refLine(f.svg, { x, at: published, from: f.y0, to: f.y1, label, anchor: published < truth ? "end" : "start", row: WB.measure(label, 12, 600) + 5 > room ? 1 : 0 });
      }
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `Histogram of ${total} estimates. ${sig} significant. The table view lists every bin.`);
      return f.svg;
    }
    const body = h("div", { class: "plot" });
    WB.mount(body, draw);
    const analyses = Object.keys(sc.draws);
    return WB.figure({
      id: "legacy-histogram",
      basis: "synthetic",
      controls: opts.onMethod && analyses.length > 1 ? WB.segmented(analyses.map((m) => [m, METHOD[m].label]), method, opts.onMethod, { label: "Analysis" }) : null,
      title: `${METHOD[method].label}: what ${int(total)} synthetic cohorts returned`,
      deck: `${sc.title}. ${int(sig)} of ${int(total)} estimates were significant. Values beyond ±1.2 are counted in the end bars.`,
      body,
      legend: WB.legend(present.map((k) => ({ label: OUTCOME[k].label, color: `var(--${OUTCOME[k].token})`, shape: OUTCOME[k].shape }))),
      note: "Synthetic data. Fits in which the synchrony variance collapsed to zero are not shown.",
      table: () => ({
        columns: ["From", "To", ...present.map((k) => OUTCOME[k].label)],
        rows: bins.filter((b) => b.none + b.right + b.wrong).map((b) => [num(b.from, 1), num(b.from + step, 1), ...present.map((k) => int(b[k]))]),
      }),
    });
  });

  // ----------------------------------------------------------- reliability
  // Mean simulated reliability per recording length, from the design grid, whose cohorts use the planning inputs.
  function simulatedByEpochs() {
    const by = new Map();
    for (const cell of DATA.grid.cells) by.set(cell.n_epochs, [...(by.get(cell.n_epochs) || []), cell.simulated_reliability]);
    return [...by].map(([epochs, vals]) => ({ epochs, mean: vals.reduce((a, b) => a + b, 0) / vals.length })).sort((a, b) => a.epochs - b.epochs);
  }
  WB.register("legacy-reliability", (opts) => {
    const p = {
      minutes: minutesFor(PUB.n_epochs, PUB.epoch_seconds), epochSeconds: PUB.epoch_seconds,
      syncSd: PLAN.sync_sd, motherSd: PLAN.mother_within_sd, infantSd: PLAN.infant_resid_sd, ...opts,
    };
    const maxMin = 60;
    const rel = (minutes) => C.scoreReliability((minutes * 60) / p.epochSeconds, p.syncSd, p.motherSd, p.infantSd);
    const usesPlanning = () => p.syncSd === PLAN.sync_sd && p.motherSd === PLAN.mother_within_sd && p.infantSd === PLAN.infant_resid_sd && p.epochSeconds === PUB.epoch_seconds;
    const sims = simulatedByEpochs();

    function draw(width) {
      const f = WB.plot(width, plotHeight(width), { l: 48, r: 24, t: 36, b: 50 });
      const x = WB.scale.linear(0, maxMin, f.x0, f.x1), y = WB.scale.linear(0, 1, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: [0, 0.25, 0.5, 0.75, 1], format: (t) => t.toFixed(2), label: "Reliability of one dyad's synchrony score" });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: width < 420 ? [0, 20, 40, 60] : [0, 10, 20, 30, 40, 50, 60], format: String, label: `Minutes of usable recording (${p.epochSeconds}-second epochs)` });
      const pts = [];
      for (let m = 1.5; m <= maxMin; m += 0.5) pts.push([x(m), y(rel(m))]);
      WB.refLine(f.svg, { y, at: 0.5, from: f.x0, to: f.x1, name: "reliability", format: (v) => v.toFixed(1) });
      f.svg.append(s("path", { class: "series-line", d: "M" + pts.map((q) => q[0].toFixed(1) + " " + q[1].toFixed(1)).join("L"), stroke: "var(--series-1)" }));
      if (usesPlanning()) {
        for (const sim of sims) {
          const m = minutesFor(sim.epochs, PUB.epoch_seconds);
          if (m > maxMin) continue;
          const dot = s("circle", { class: "ring-dot", cx: x(m), cy: y(sim.mean), r: 5 });
          WB.tip.bind(dot, () => WB.tipText(`Simulated ${sim.mean.toFixed(2)}`, `${sim.epochs} epochs (${m} min)`, `Formula ${rel(m).toFixed(2)}`), { focusable: false });
          f.svg.append(dot);
        }
      }
      if (p.minutes <= maxMin) {
        const r = rel(p.minutes), cx = x(p.minutes), cy = y(r), label = `${p.minutes} min: ${r.toFixed(2)}`;
        // The curve rises, so the empty side is below it on the right and above it on the left.
        const right = cx + 10 + WB.measure(label, 12, 600) < f.x1;
        f.svg.append(s("circle", { class: "end-dot", cx, cy, r: 5, fill: "var(--series-1)" }),
          s("text", { class: "strong halo", x: right ? cx + 10 : cx - 10, y: right ? Math.min(cy + 17, f.y0 - 4) : cy - 9, "text-anchor": right ? "start" : "end" }, label));
      }
      const cursor = s("line", { class: "cursor", x1: 0, x2: 0, y1: f.y0, y2: f.y1, visibility: "hidden" });
      const hit = s("rect", { x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1, fill: "transparent" });
      hit.addEventListener("pointermove", (e) => {
        const m = Math.max(1.5, Math.min(maxMin, x.invert(e.clientX - f.svg.getBoundingClientRect().left)));
        cursor.setAttribute("x1", x(m)); cursor.setAttribute("x2", x(m)); cursor.setAttribute("visibility", "visible");
        WB.tip.show(e, WB.tipText(`Reliability ${rel(m).toFixed(2)}`, `${m.toFixed(1)} minutes`, `${Math.round((m * 60) / p.epochSeconds)} epochs`));
      });
      hit.addEventListener("pointerleave", () => { cursor.setAttribute("visibility", "hidden"); WB.tip.hide(); });
      f.svg.prepend(hit);
      f.svg.append(cursor);
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", "Reliability against minutes of recording. The table view lists the values.");
      return f.svg;
    }
    const body = h("div", { class: "plot" });
    const plotHandle = WB.mount(body, draw);
    const legendItems = () => [{ label: "Formula", color: "var(--series-1)", shape: "line" }, usesPlanning() ? { label: "Simulation (synthetic cohorts)", color: "var(--text-primary)", shape: "ring" } : null];
    const legendHolder = h("div", {}, WB.legend(legendItems()));
    const el = WB.figure({
      id: "legacy-reliability",
      basis: "formula",
      title: "How much recording a dyad-level score needs",
      deck: "Share of between-dyad variance in the synchrony slope that is real, by length of usable recording.",
      body,
      legend: legendHolder,
      note: "Inputs: slope SD and within-person variances. Autocorrelated RSA carries less information per minute than this assumes.",
      table: () => {
        const current = Math.round((p.minutes * 60) / p.epochSeconds);
        const rows = [...new Set([...sims.map((sim) => sim.epochs), current])].sort((a, b) => a - b);
        return {
          columns: ["Minutes", "Epochs", "Formula", ...(usesPlanning() ? ["Simulated"] : [])],
          rows: rows.map((epochs) => {
            const m = minutesFor(epochs, p.epochSeconds), sim = sims.find((q) => q.epochs === epochs);
            return [num(m, 1), int(epochs), rel(m).toFixed(2), ...(usesPlanning() ? [sim ? sim.mean.toFixed(2) : "–"] : [])];
          }),
        };
      },
    });
    // The calculator changes inputs on every slider step; it updates this figure instead of rebuilding it.
    el.update = (next) => {
      Object.assign(p, next);
      legendHolder.replaceChildren(WB.legend(legendItems()));
      plotHandle.redraw();
      el.refreshTable();
    };
    return el;
  });

  // ----------------------------------------------------------------- power
  const MARKS = ["dot", "square", "diamond"];
  function marker(shape, cx, cy, fill) {
    if (shape === "square") return s("rect", { class: "end-dot", x: cx - 4.5, y: cy - 4.5, width: 9, height: 9, rx: 1, fill });
    if (shape === "diamond") return s("path", { class: "end-dot", d: `M${cx} ${cy - 6}L${cx + 6} ${cy}L${cx} ${cy + 6}L${cx - 6} ${cy}z`, fill });
    return s("circle", { class: "end-dot", cx, cy, r: 5, fill });
  }
  WB.register("legacy-power", () => {
    const cells = DATA.grid.cells.filter((c) => c.effect !== 0);
    if (!cells.length) throw new Error("the design grid has no cells with a true effect");
    const effect = cells[0].effect;
    const dyads = [...new Set(cells.map((c) => c.n_dyads))].sort((a, b) => a - b);
    const epochs = [...new Set(cells.map((c) => c.n_epochs))].sort((a, b) => a - b);
    const minutes = (T) => minutesFor(T, PUB.epoch_seconds);
    const seriesName = (T) => `${T} epochs (${minutes(T)} min)`;
    // Ordinal steps of the blue ramp, as CSS variables so the marks and the legend follow the theme.
    const shade = (i) => `var(--seq-blue-${Math.round(2 + (4 * i) / Math.max(1, epochs.length - 1))})`;
    const rate = (c) => c.methods.calibrated_two_stage.reject.rate;

    function draw(width) {
      const labels = width >= 520;
      const f = WB.plot(width, plotHeight(width), { l: 48, r: labels ? 132 : 20, t: 36, b: 50 });
      const pad = (dyads[dyads.length - 1] - dyads[0]) * 0.05;
      const x = WB.scale.linear(dyads[0] - pad, dyads[dyads.length - 1] + pad, f.x0, f.x1), y = WB.scale.linear(0, 1, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: [0, 0.2, 0.4, 0.6, 0.8, 1], format: (t) => pct(t), label: `Share of cohorts detecting a true ${num(effect)}` });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: dyads, format: (t) => int(t), label: `Dyads enrolled (${pct(PUB.attrition_rate)} lost before the outcome)` });
      WB.refLine(f.svg, { y, at: 0.8, from: f.x0, to: f.x1, label: pct(0.8), anchor: labels ? "end" : "start" });
      epochs.forEach((T, i) => {
        const row = dyads.map((n) => cells.find((c) => c.n_dyads === n && c.n_epochs === T)).filter(Boolean);
        const fill = shade(i), pts = row.map((c) => [x(c.n_dyads), y(rate(c))]);
        f.svg.append(s("path", { class: "series-line", d: "M" + pts.map((q) => q.join(" ")).join("L"), stroke: fill }));
        row.forEach((c, j) => {
          const dot = marker(MARKS[i % MARKS.length], pts[j][0], pts[j][1], fill);
          WB.tip.bind(dot, () => WB.tipText(`Mean structure only: ${pct(rate(c))}`, `${int(c.n_dyads)} dyads, ${seriesName(T)}`,
            `Latent model: ${pct(c.methods.latent_joint.reject.rate)}`, `Baseline: ${pct(c.methods.naive_two_stage.reject.rate)}`,
            `Formula: ${pct(c.analytic_power)}`, `${int(c.replicates)} synthetic cohorts`), { focusable: false });
          f.svg.append(dot);
        });
        if (labels) {
          const last = pts[pts.length - 1];
          f.svg.append(s("text", { class: "strong halo", x: last[0] + 10, y: last[1] + 4 }, seriesName(T)));
        }
      });
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", "Power by dyads enrolled for three recording lengths. The table view lists every point.");
      return f.svg;
    }
    const body = h("div", { class: "plot" });
    WB.mount(body, draw);
    return WB.figure({
      id: "legacy-power",
      basis: "synthetic",
      title: "Power to detect a modest true interaction",
      deck: `Mean-structure-only estimator, true standardized interaction ${num(effect)}, by sample size and recording length.`,
      body,
      legend: WB.legend(epochs.map((T, i) => ({ label: seriesName(T), color: shade(i), shape: MARKS[i % MARKS.length] }))),
      note: "Synthetic data, planning variances, clean measurement. Hover a point for the other estimators and the formula.",
      table: () => ({
        columns: ["Dyads", "Epochs", "Minutes", "Mean structure only", "Latent model", "Baseline", "Formula", "Cohorts"],
        rows: cells.slice().sort((a, b) => a.n_epochs - b.n_epochs || a.n_dyads - b.n_dyads).map((c) => [
          int(c.n_dyads), int(c.n_epochs), num(minutes(c.n_epochs), 0), pct(rate(c)), pct(c.methods.latent_joint.reject.rate),
          pct(c.methods.naive_two_stage.reject.rate), pct(c.analytic_power), int(c.replicates)]),
      }),
    });
  });
})();
