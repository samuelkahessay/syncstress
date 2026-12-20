// Which analyses are fooled in which synthetic worlds: the world matrix, the hidden-moderator dose, the impostors'
// fingerprints and the preregistered decision rule. Every rate shown is read from DATA.scenarios.
(function () {
  "use strict";
  const { DATA, h, s, pct, num, int, METHOD } = WB;
  const PUB = DATA.designs.published, PRO = DATA.designs.proposed;
  // The level every test here is judged against. A rate within two Monte Carlo standard errors of it is no finding.
  const NOMINAL = 0.05;
  const NOM = pct(NOMINAL);
  const REPAIRED = "surrogate.calibrated_two_stage";

  // ------------------------------------------------------------- shared
  const rate1 = (r) => pct(r.rate, 1);
  const withSe = (r) => (r ? `${pct(r.rate, 1)} ± ${pct(r.mc_se, 1)}` : "–");
  const nearNominal = (r) => r.rate - 2 * r.mc_se <= NOMINAL;
  const buffers = (sc) => sc.target_interaction !== 0;
  const minutes = (epochs) => String(+((epochs * PUB.epoch_seconds) / 60).toFixed(1));
  const sizeText = (p) => `${int(p.n_dyads)} dyads, ${int(p.n_epochs)} epochs (${minutes(p.n_epochs)} min)`;
  const sameDesign = (p, d) => p.n_dyads === d.n_dyads && p.n_epochs === d.n_epochs;
  const capital = (t) => t.charAt(0).toUpperCase() + t.slice(1);
  const shortTitle = (sc) => capital(sc.title.replace(/^(Published|Proposed) design, /, ""));
  const truthChip = (sc) => (buffers(sc)
    ? h("span", { class: "wf-truth wf-truth-buffers" }, `buffers ${num(sc.target_interaction)}`)
    : h("span", { class: "wf-truth" }, "inert"));
  // The significance rate of one analysis in one world, or null where it was not run.
  function rateOf(sc, col) {
    const r = col === "permutation" ? sc.permutation && sc.permutation.permutation : sc.methods[col] && sc.methods[col].reject;
    return r && r.rate != null ? r : null;
  }
  function mark(shape, cx, cy, r, color) {
    const d = r * 1.3;
    if (shape === "diamond") return s("path", { class: "wf-mark", d: `M${cx} ${cy - d}L${cx + d} ${cy}L${cx} ${cy + d}L${cx - d} ${cy}z`, fill: color });
    if (shape === "square") return s("rect", { class: "wf-mark", x: cx - r * 0.9, y: cy - r * 0.9, width: r * 1.8, height: r * 1.8, rx: 1, fill: color });
    if (shape === "ring") return s("circle", { class: "wf-mark wf-ring", cx, cy, r: r - 1, style: `stroke:${color}` });
    return s("circle", { class: "wf-mark", cx, cy, r, fill: color });
  }
  function wrap(text, width) {
    const lines = [""];
    for (const word of text.split(" ")) {
      const next = lines[lines.length - 1] ? `${lines[lines.length - 1]} ${word}` : word;
      if (lines[lines.length - 1] && WB.measure(next) > width) lines.push(word);
      else lines[lines.length - 1] = next;
    }
    return lines;
  }
  // Moves labels apart to a minimum vertical gap, keeping their order. Each item keeps its first position as y0.
  function spread(items, gap) {
    items.forEach((it) => { it.y0 = it.y; });
    items.sort((a, b) => a.y - b.y);
    for (let pass = 0; pass < 30; pass++) {
      let moved = false;
      for (let i = 1; i < items.length; i++) {
        const short = gap - (items[i].y - items[i - 1].y);
        if (short > 0.01) { items[i - 1].y -= short / 2; items[i].y += short / 2; moved = true; }
      }
      if (!moved) break;
    }
  }

  // ------------------------------------------------------- world-matrix
  const COLUMNS = ["naive_two_stage", "latent_joint", "latent_joint_single", "calibrated_two_stage", "adjusted.calibrated_two_stage", REPAIRED, "permutation"];
  const DESIGN_GROUPS = [
    ["Published design", (p) => sameDesign(p, PUB)],
    ["Proposed design", (p) => sameDesign(p, PRO)],
    ["Estimator check", (p) => !sameDesign(p, PUB) && !sameDesign(p, PRO)],
  ];
  // Where synchrony truly moderates a rate is power, except under re-paired mothers: that control should stay near the
  // nominal level in every world.
  function verdict(sc, col, r) {
    if (!r) return "missing";
    if (buffers(sc) && col !== REPAIRED) return "power";
    return nearNominal(r) ? "quiet" : "misled";
  }
  // The orange ramp runs on the square root of the excess over the nominal level, so a modest excess still shows.
  const excess = (rate) => Math.sqrt(Math.max(0, rate - NOMINAL) / (1 - NOMINAL));
  const CELL_READING = {
    power: () => "Synchrony truly moderates here, so this rate is power.",
    quiet: (col) => (col === REPAIRED ? `Within two Monte Carlo SE of ${NOM}, as for a dyadic effect.` : `Within two Monte Carlo SE of the nominal ${NOM}.`),
    misled: (col) => (col === REPAIRED
      ? `More than two Monte Carlo SE above ${NOM}: the pattern does not depend on who the infant was paired with.`
      : `More than two Monte Carlo SE above ${NOM}, though synchrony has no structural role here.`),
  };
  function rampKey(name, label, ticks, position) {
    const stops = Array.from({ length: 7 }, (_, i) => `var(--seq-${name}-${i})`).join(", ");
    return h("div", { class: "wf-key wf-ramp-key" },
      h("span", { class: "wf-key-label" }, label),
      h("span", { class: "wf-ramp", style: `background:linear-gradient(to right, ${stops})`, "aria-hidden": "true" }),
      h("span", { class: "wf-ramp-ticks", "aria-hidden": "true" }, ticks.map((t, i) =>
        h("span", { class: "wf-ramp-tick" + (i === 0 ? " is-first" : i === ticks.length - 1 ? " is-last" : ""), style: `left:${(100 * position(t)).toFixed(1)}%` }, pct(t)))));
  }

  // opts: { selected: scenario key, onSelect(key) }
  WB.register("world-matrix", (opts) => {
    const worlds = DATA.scenarios;
    if (!worlds.length) throw new Error("DATA has no scenario results");
    let selected = opts.selected != null ? opts.selected : null;
    let rows = []; // [{ key, tr, button }] in display order, rebuilt by each draw
    function sync(tabStop) {
      const stop = tabStop != null ? tabStop : Math.max(0, rows.findIndex((r) => r.key === selected));
      rows.forEach((r, i) => {
        const on = r.key === selected;
        r.tr.classList.toggle("is-selected", on);
        r.button.setAttribute("aria-pressed", String(on));
        r.button.tabIndex = i === stop ? 0 : -1;
      });
    }
    function choose(key) {
      selected = key;
      sync();
      if (opts.onSelect) opts.onSelect(key);
    }
    // One tab stop for all rows: arrow keys, Home and End move focus, Enter or Space selects (the button's own click).
    function onKey(e) {
      const i = rows.findIndex((r) => r.button === document.activeElement);
      const to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: rows.length - 1 }[e.key];
      if (i < 0 || to == null) return;
      e.preventDefault();
      const j = Math.max(0, Math.min(rows.length - 1, to));
      sync(j);
      rows[j].button.focus();
    }
    function cell(sc, col) {
      const r = rateOf(sc, col), kind = verdict(sc, col, r);
      const cls = "wf-cell" + (col === REPAIRED ? " wf-control" : "");
      if (kind === "missing") return h("td", { class: cls + " wf-missing" }, h("span", { "aria-hidden": "true" }, "–"), h("span", { class: "wf-sr" }, "not run"));
      const fill = kind === "power" ? WB.ramp("blue", r.rate) : kind === "misled" ? WB.ramp("orange", excess(r.rate)) : null;
      const td = h("td", { class: cls },
        h("span", { class: `wf-box wf-${kind}`, style: fill ? `background:${fill};color:${WB.inkOn(fill)}` : null },
          kind === "misled" ? h("span", { class: "wf-flag", "aria-hidden": "true" }, "▲") : null,
          rate1(r), kind === "misled" ? h("span", { class: "wf-sr" }, ", above chance") : null));
      return WB.tip.bind(td, () => WB.tipText(`${rate1(r)} of ${int(r.n)} synthetic cohorts significant`, `Monte Carlo SE ${pct(r.mc_se, 1)}`,
        `${METHOD[col].label}. ${sc.title}.`, CELL_READING[kind](col)), { focusable: false });
    }
    function row(sc) {
      const button = h("button", { type: "button", class: "wf-rowbtn", tabindex: "-1", "aria-pressed": "false" }, shortTitle(sc));
      WB.tip.bind(button, () => WB.tipText(sc.title, sizeText(sc.params), `${int(sc.replicates)} synthetic cohorts`,
        buffers(sc) ? `True standardized interaction ${num(sc.target_interaction)}` : "Synchrony has no structural role"));
      const tr = h("tr", { class: "wf-row", "data-key": sc.key, onclick: () => choose(sc.key) },
        h("th", { scope: "row", class: "wf-world" }, h("span", { class: "wf-world-inner" }, button, truthChip(sc))),
        COLUMNS.map((col) => cell(sc, col)));
      rows.push({ key: sc.key, tr, button });
      return tr;
    }
    function draw(width) {
      rows = [];
      const head = h("thead", {}, h("tr", {},
        h("th", { scope: "col", class: "wf-world wf-world-head" }, "Synthetic world"),
        COLUMNS.map((col) => WB.tip.bind(h("th", { scope: "col", class: "wf-col" + (col === REPAIRED ? " wf-control" : "") }, METHOD[col].label),
          WB.tipText(METHOD[col].label, METHOD[col].description)))));
      const bodies = DESIGN_GROUPS.map(([label, test]) => {
        const list = worlds.filter((sc) => test(sc.params));
        if (!list.length) return null;
        const sizes = [...new Set(list.map((sc) => sizeText(sc.params)))];
        return h("tbody", {},
          h("tr", { class: "wf-group" }, h("th", { scope: "colgroup", colspan: COLUMNS.length + 1 },
            // The label sticks to the left edge while the table scrolls, so it must wrap within the visible width.
            h("span", { class: "wf-group-label", style: `max-width:${width - 20}px` }, h("span", { class: "wf-group-name" }, label), sizes.length === 1 ? h("span", { class: "wf-group-size" }, sizes[0]) : null))),
          list.map(row));
      });
      const table = h("table", { class: "wf-matrix", onkeydown: onKey }, head, bodies);
      sync();
      return h("div", { class: "wf-matrix-scroll" + (width < 640 ? " is-narrow" : "") }, table);
    }
    const body = h("div", { class: "wf-matrix-body" });
    WB.mount(body, draw);
    const permutationCohorts = [...new Set(worlds.filter((sc) => sc.permutation).map((sc) => sc.permutation.replicates))];
    return WB.figure({
      id: "world-matrix",
      basis: "synthetic",
      title: `Which analysis reports moderation by synchrony, in each of ${int(worlds.length)} synthetic worlds`,
      deck: `Each cell is the share of synthetic cohorts in which an analysis reported significant moderation. Blue where synchrony truly buffers: the rate is power. Where synchrony is inert, and always under re-paired mothers, it should sit near ${NOM}; orange and ▲ mark a rate more than two Monte Carlo standard errors above it.` +
        (opts.onSelect ? " Select a row to see that world in detail." : ""),
      body,
      legend: h("div", { class: "wf-legend" },
        rampKey("blue", "Synchrony truly buffers: share significant, read as power", [0, 0.5, 1], (t) => t),
        rampKey("orange", `Inert, or re-paired mothers: share significant, when above ${NOM} by more than two SE (▲)`, [NOMINAL, 0.1, 0.25, 0.5, 1], excess),
        h("div", { class: "wf-key" }, h("span", { class: "wf-key-swatch", "aria-hidden": "true" }), `No fill: within two Monte Carlo SE of ${NOM}`),
        h("div", { class: "wf-key" }, h("span", { class: "wf-key-dash", "aria-hidden": "true" }, "–"), "Not run")),
      note: `A fit that gave no estimate counts as not significant, so each rate is that of the whole procedure. With this many rates, some will sit two standard errors from their true value by chance. The latent model is this project's implementation of the published model class.` +
        (permutationCohorts.length ? ` The shuffled-family permutation test ran on ${permutationCohorts.map(int).join(" or ")} further cohorts in each world that shows it.` : ""),
      table: () => ({
        caption: "Share of synthetic cohorts significant, ± one Monte Carlo standard error.",
        columns: ["World", "True interaction", "Cohorts", ...COLUMNS.map((c) => ({ label: METHOD[c].label, num: true }))],
        rows: worlds.map((sc) => [sc.title, buffers(sc) ? num(sc.target_interaction) : "none", int(sc.replicates), ...COLUMNS.map((c) => withSe(rateOf(sc, c)))]),
      }),
    });
  });

  // -------------------------------------------------------- hidden-dose
  const DOSE = ["published_null", "published_hidden_moderator_small", "published_hidden_moderator", "published_hidden_moderator_large"];
  const TESTS = [
    { label: "Likelihood ratio", long: "Latent model, likelihood-ratio test", color: "var(--series-2)", shape: "dot", get: (sc) => sc.latent_joint_test_variants && sc.latent_joint_test_variants.p_lrt },
    { label: "Robust Wald", long: "Latent model, robust Wald test", color: "var(--wf-wald)", shape: "square", get: (sc) => sc.methods.latent_joint && sc.methods.latent_joint.reject },
    { label: "Mean structure only", long: "Mean structure only", color: "var(--neutral-mark)", shape: "diamond", get: (sc) => sc.methods.calibrated_two_stage && sc.methods.calibrated_two_stage.reject },
  ];
  WB.register("hidden-dose", () => {
    const dose = (sc) => Math.abs(sc.params.effect_hidden_moderator_interaction);
    const worlds = DOSE.map(WB.scenario).filter(Boolean).sort((a, b) => dose(a) - dose(b));
    if (worlds.length < 2) throw new Error("DATA lacks the hidden-moderator worlds");
    const gap = TESTS.find((t) => worlds.some((sc) => !t.get(sc) || t.get(sc).rate == null));
    if (gap) throw new Error(`a hidden-moderator world has no rate for ${gap.long}`);
    const [lrt, wald] = TESTS;
    const first = worlds[0], last = worlds[worlds.length - 1];
    const endText = (t) => `${t.label} ${rate1(t.get(last))}`;

    function draw(width) {
      const wide = width >= 560;
      const right = wide ? Math.max(WB.measure(`nominal ${NOM}`, 12, 600), ...TESTS.map((t) => WB.measure(endText(t), 12, 600))) + 22 : 12;
      const f = WB.plot(width, Math.round(Math.max(270, Math.min(340, width * 0.4))), { l: 48, r: right, t: 34, b: 50 });
      const lead = (dose(last) - dose(first)) * 0.06;
      const x = WB.scale.linear(dose(first) - lead, dose(last), f.x0, f.x1);
      const top = Math.max(...worlds.flatMap((sc) => TESTS.map((t) => t.get(sc).rate + 2 * t.get(sc).mc_se)));
      const y = WB.scale.linear(0, top * 1.1, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: 5, format: (v) => pct(v), label: "Share of cohorts crediting synchrony" });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: worlds.map(dose), format: (v) => (v === 0 ? "none" : num(v, 2)),
        label: wide ? "Strength of the hidden moderator (absolute standardized interaction)" : "Strength of the hidden moderator" });
      WB.refLine(f.svg, { y, at: NOMINAL, from: f.x0, to: f.x1, label: wide ? "" : `nominal ${NOM}` });

      for (const t of TESTS) {
        const pts = worlds.map((sc) => [x(dose(sc)), t.get(sc)]);
        for (const [px, r] of pts) {
          const lo = y(Math.max(0, r.rate - 2 * r.mc_se)), hi = y(r.rate + 2 * r.mc_se);
          f.svg.append(s("path", { class: "wf-whisker", d: `M${px - 4} ${lo}H${px + 4}M${px} ${lo}V${hi}M${px - 4} ${hi}H${px + 4}`, stroke: t.color }));
        }
        f.svg.append(s("path", { class: "series-line", d: "M" + pts.map(([px, r]) => `${px.toFixed(1)} ${y(r.rate).toFixed(1)}`).join("L"), stroke: t.color }));
      }
      for (const t of TESTS) for (const sc of worlds) f.svg.append(mark(t.shape, x(dose(sc)), y(t.get(sc).rate), 5, t.color));

      // With nothing hidden the likelihood-ratio test is already above its nominal rate (results, section 4).
      const l0 = lrt.get(first);
      if (!nearNominal(l0) && worlds.length > 2) {
        const px = x(dose(first)), stop = x(dose(worlds[2]));
        const lines = wrap(`With nothing hidden, the likelihood-ratio test already credits synchrony in ${rate1(l0)} of cohorts`, Math.min(230, Math.max(110, stop - px - 22)));
        const ceiling = Math.min(...worlds.slice(0, 3).map((sc) => y(lrt.get(sc).rate + 2 * lrt.get(sc).mc_se)));
        const lastLine = Math.max(f.y1 + 12 + 15 * (lines.length - 1), ceiling - 14);
        f.svg.append(s("line", { class: "wf-leader", x1: px, x2: px, y1: lastLine + 5, y2: y(l0.rate) - 8 }),
          s("text", { class: "wf-annot halo", x: px + 7, y: lastLine - 15 * (lines.length - 1) },
            lines.map((line, i) => s("tspan", { x: px + 7, dy: i ? 15 : 0 }, line))));
      }

      if (wide) {
        const items = TESTS.map((t) => ({ text: endText(t), y: y(t.get(last).rate), cls: "strong" }));
        items.push({ text: `nominal ${NOM}`, y: y(NOMINAL), cls: "wf-ref-label" });
        spread(items, 15);
        for (const it of items) {
          if (Math.abs(it.y - it.y0) > 1.5) f.svg.append(s("path", { class: "wf-leader", d: `M${f.x1 + 8} ${it.y0}L${f.x1 + 12} ${it.y}` }));
          f.svg.append(s("text", { class: it.cls, x: f.x1 + 14, y: it.y + 4 }, it.text));
        }
      }

      // One tooltip per synthetic world, every test in it, wherever the pointer is in that world's column.
      const cursor = s("line", { class: "cursor", x1: 0, x2: 0, y1: f.y0, y2: f.y1, visibility: "hidden" });
      f.svg.append(cursor);
      worlds.forEach((sc, i) => {
        const cx = x(dose(sc));
        const from = i === 0 ? f.x0 : (cx + x(dose(worlds[i - 1]))) / 2, to = i === worlds.length - 1 ? f.x1 + 8 : (cx + x(dose(worlds[i + 1]))) / 2;
        const band = s("rect", { x: from, y: f.y1, width: to - from, height: f.y0 - f.y1, fill: "transparent" });
        WB.tip.bind(band, () => WB.tipText(shortTitle(sc), ...TESTS.map((t) => `${t.long}: ${withSe(t.get(sc))}`), `${int(sc.replicates)} synthetic cohorts`), { focusable: false });
        band.addEventListener("pointerenter", () => { cursor.setAttribute("x1", cx); cursor.setAttribute("x2", cx); cursor.setAttribute("visibility", "visible"); });
        band.addEventListener("pointerleave", () => cursor.setAttribute("visibility", "hidden"));
        f.svg.append(band);
      });
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", "Share of cohorts in which each test credited synchrony, by strength of a hidden moderator. The table view lists every value.");
      return wide ? f.svg : h("div", {}, f.svg, h("div", { class: "wf-inline-legend" },
        WB.legend([...TESTS.map((t) => ({ label: t.label, color: t.color, shape: t.shape })), { label: `nominal ${NOM}`, color: "var(--text-secondary)", shape: "dash" }])));
    }
    const body = h("div", { class: "plot wf-dose" });
    WB.mount(body, draw);
    const reps = worlds.map((sc) => sc.replicates);
    return WB.figure({
      id: "hidden-dose",
      basis: "synthetic",
      title: `With synchrony inert, the latent model credits it more often as a hidden moderator grows: robust Wald ${rate1(wald.get(first))} to ${rate1(wald.get(last))}, likelihood ratio ${rate1(lrt.get(first))} to ${rate1(lrt.get(last))}`,
      deck: `${worlds.length} synthetic worlds at the published design, ${sizeText(first.params)}. Synchrony is inert in each, and an unmeasured moderator of the symptom-to-outcome slope grows in strength. Each point is the share of ${int(Math.min(...reps))} to ${int(Math.max(...reps))} cohorts in which a test reported moderation by synchrony; whiskers span two Monte Carlo standard errors each way.`,
      body,
      note: [`Synthetic data, this project's implementation of the model. The likelihood-ratio test is a diagnostic here, not a calibrated test (results, section 4), so only its excess over the rate with nothing hidden is attributable to a hidden moderator. The mean-structure standard error is conservative at twelve epochs, so that rate sits below ${NOM} when synchrony is inert (results, section 9). `, WB.cite("C-AUD-08")],
      table: () => ({
        caption: "Share of synthetic cohorts significant, ± one Monte Carlo standard error.",
        columns: ["World", "Hidden moderator", "Cohorts", ...TESTS.map((t) => ({ label: t.long, num: true })), { label: "Shuffled-family permutation", num: true }],
        rows: worlds.map((sc) => [sc.title, num(sc.params.effect_hidden_moderator_interaction), int(sc.replicates), ...TESTS.map((t) => withSe(t.get(sc))),
          sc.permutation ? `${withSe(sc.permutation.permutation)} (${int(sc.permutation.replicates)} cohorts)` : "not run"]),
      }),
    });
  });

  // ---------------------------------------------------------- impostors
  const IMPOSTOR_ROWS = [
    ["proposed_signal", "Synchrony truly buffers"],
    ["competing_moderator", "The infant's own RSA level is the moderator"],
    ["pseudo_synchrony", "A shared task time course makes the slope"],
  ];
  const PROBES = [
    { col: "calibrated_two_stage", label: "Standard analysis (mean structure only)", shape: "dot" },
    { col: "adjusted.calibrated_two_stage", label: "With own-RSA products", shape: "diamond" },
    { col: REPAIRED, label: "With re-paired mothers", shape: "ring" },
  ];
  const OUTCOME = {
    power: { color: "var(--series-1)", label: "Correct detection: synchrony truly buffers" },
    misled: { color: "var(--series-2)", label: "Impostor credited as synchrony" },
    quiet: { color: "var(--neutral-mark)", label: `Within two Monte Carlo SE of ${NOM}` },
  };
  const markKind = (sc, col, r) => (nearNominal(r) ? "quiet" : buffers(sc) && col !== REPAIRED ? "power" : "misled");
  // One line of reading per world, chosen by whether each control leaves the rate within Monte Carlo error of 5%.
  function reading(sc) {
    const [std, adj, rep] = PROBES.map((p) => rateOf(sc, p.col));
    if (!std || !adj || !rep) return "Not every analysis was run in this world.";
    if (nearNominal(std)) return `The standard analysis stays within two Monte Carlo SE of ${NOM} (${rate1(std)}).`;
    return (nearNominal(adj) ? `Collapses to ${rate1(adj)} with own-RSA products` : `Stays at ${rate1(adj)} with own-RSA products`) + "; " +
      (nearNominal(rep) ? `nothing with re-paired mothers (${rate1(rep)}).` : `survives re-pairing (${rate1(rep)}), so it does not depend on who the infant was paired with.`);
  }
  // Positions marks and value labels on one track, in pixels relative to the track's centre line. Marks closer than
  // their own width fan out vertically and are labelled beside themselves; the rest are labelled above or below all
  // marks on the first free line. No label overlaps another label or a mark.
  function layout(items, x, width, R) {
    const LINE = 14, half = (it) => (it.p.shape === "diamond" ? R * 1.3 : R);
    const sorted = items.slice().sort((a, b) => a.r.rate - b.r.rate);
    const clusters = [];
    for (const it of sorted) {
      it.cx = x(it.r.rate);
      const open = clusters[clusters.length - 1];
      if (open && it.cx - open[open.length - 1].cx < 2 * R + 4) open.push(it);
      else clusters.push([it]);
    }
    for (const c of clusters) c.forEach((it, i) => { it.dy = (i - (c.length - 1) / 2) * (2 * R + 5); });
    const marks = items.map((it) => ({ x0: it.cx - half(it) - 1, x1: it.cx + half(it) + 1, y0: it.dy - half(it), y1: it.dy + half(it) }));
    const labels = [];
    const free = (b) => b.x0 >= 0 && b.x1 <= width && ![...labels, ...marks].some((o) => o.x0 < b.x1 && b.x0 < o.x1 && o.y0 < b.y1 && b.y0 < o.y1);
    const take = (it, b) => { it.label = b; labels.push(b); };
    for (const c of clusters) {
      if (c.length < 2) continue;
      for (const it of c) {
        const w = WB.measure(it.text, 12, 600), gap = half(it) + 5;
        const left = { x0: it.cx - gap - w, x1: it.cx - gap, y0: it.dy - 9, y1: it.dy + 4, tx: it.cx - gap, ty: it.dy + 4, anchor: "end" };
        const right = { x0: it.cx + gap, x1: it.cx + gap + w, y0: it.dy - 9, y1: it.dy + 4, tx: it.cx + gap, ty: it.dy + 4, anchor: "start" };
        const spot = [left, right].find(free);
        if (spot) take(it, spot);
      }
    }
    const up = Math.max(0, ...items.map((it) => -it.dy)), down = Math.max(0, ...items.map((it) => it.dy));
    for (const it of sorted) {
      if (it.label) continue;
      const w = WB.measure(it.text, 12, 600) + 8, tx = Math.max(w / 2, Math.min(width - w / 2, it.cx));
      const sides = it.dy > 0 ? ["below", "above"] : ["above", "below"];
      for (let line = 0; !it.label; line++) {
        for (const side of sides) {
          const ty = side === "above" ? -up - R - 5 - line * LINE : down + R + 14 + line * LINE;
          const b = { x0: tx - w / 2, x1: tx + w / 2, y0: ty - 11, y1: ty + 2, tx, ty, anchor: "middle" };
          if (free(b)) { take(it, b); break; }
        }
      }
    }
    return { top: Math.min(...marks.map((m) => m.y0), ...labels.map((b) => b.y0)), bottom: Math.max(...marks.map((m) => m.y1), ...labels.map((b) => b.y1)) };
  }
  WB.register("impostors", () => {
    const rows = IMPOSTOR_ROWS.map(([key, label]) => ({ sc: WB.scenario(key), label })).filter((r) => r.sc);
    if (rows.length < IMPOSTOR_ROWS.length) throw new Error("DATA lacks one of the impostor worlds");
    const sizes = [...new Set(rows.map((r) => `${sizeText(r.sc.params)}, ${int(r.sc.replicates)} cohorts`))];
    const TICKS = [0, 0.25, 0.5, 0.75, 1], R = 6;

    function track(sc, label, width, x) {
      const items = PROBES.map((p) => { const r = rateOf(sc, p.col); return r && { p, r, kind: markKind(sc, p.col, r), text: rate1(r) }; }).filter(Boolean);
      const extent = layout(items, x, width, R);
      const mid = Math.ceil(6 - extent.top), height = Math.ceil(mid + extent.bottom + 6);
      const svg = s("svg", { class: "wb-svg wf-track", width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
        "aria-label": `${label}: ` + items.map((it) => `${it.p.label} ${it.text}`).join(", ") });
      for (const t of TICKS) svg.append(s("line", { class: "grid", x1: x(t), x2: x(t), y1: 0, y2: height }));
      const xs = items.map((it) => it.cx);
      svg.append(s("line", { class: "wf-track-base", x1: x(0), x2: x(1), y1: mid, y2: mid }),
        s("line", { class: "wf-connector", x1: Math.min(...xs), x2: Math.max(...xs), y1: mid, y2: mid }));
      for (const it of items) {
        svg.append(mark(it.p.shape, it.cx, mid + it.dy, R, OUTCOME[it.kind].color),
          s("text", { class: "strong halo", x: it.label.tx, y: mid + it.label.ty, "text-anchor": it.label.anchor }, it.text));
      }
      for (const it of items) {
        const hit = s("circle", { cx: it.cx, cy: mid + it.dy, r: 12, fill: "transparent" });
        WB.tip.bind(hit, () => WB.tipText(`${withSe(it.r)} of ${int(it.r.n)} cohorts significant`, it.p.label, sc.title, OUTCOME[it.kind].label), { focusable: false });
        svg.append(hit);
      }
      return svg;
    }
    function axis(width, x) {
      const svg = s("svg", { class: "wb-svg wf-imp-axis", width, height: 42, viewBox: `0 0 ${width} 42`, "aria-hidden": "true" });
      svg.append(s("line", { class: "baseline", x1: x(0), x2: x(1), y1: 4, y2: 4 }));
      for (const t of TICKS) svg.append(s("text", { x: x(t), y: 20, "text-anchor": "middle" }, pct(t)));
      svg.append(s("text", { class: "axis-label", x: (x(0) + x(1)) / 2, y: 38, "text-anchor": "middle" }, "Share of cohorts in which the analysis credited synchrony"));
      return svg;
    }
    function draw(width) {
      const wide = width >= 760;
      const labelW = wide ? 210 : 0, readW = wide ? Math.min(300, Math.round(width * 0.28)) : 0, gap = wide ? 20 : 0;
      const trackW = width - labelW - readW - 2 * gap;
      const x = WB.scale.linear(0, 1, 22, trackW - 22);
      const kids = [];
      for (const { sc, label } of rows) {
        kids.push(h("div", { class: "wf-imp-label" }, h("span", { class: "wf-row-title" }, label),
            h("span", { class: "wf-row-meta" }, truthChip(sc), sizes.length > 1 ? h("span", {}, sizeText(sc.params)) : null)),
          track(sc, label, trackW, x),
          h("p", { class: "wf-imp-reading" }, reading(sc)));
      }
      kids.push(wide ? h("div", {}) : null, axis(trackW, x), wide ? h("div", {}) : null);
      return h("div", { class: "wf-imp" + (wide ? " is-wide" : ""), style: wide ? `grid-template-columns:${labelW}px ${trackW}px ${readW}px;column-gap:${gap}px` : null }, kids);
    }
    const body = h("div", { class: "wf-imp-body" });
    WB.mount(body, draw);
    return WB.figure({
      id: "impostors",
      basis: "synthetic",
      title: "Two controls catch two different impostors",
      deck: `Each row is a synthetic world and each mark the share of its cohorts in which an analysis reported moderation by synchrony. The same estimate run three ways: as it stands, with each partner's own RSA level allowed to moderate, and with every infant paired with another dyad's mother.` +
        (sizes.length === 1 ? ` All three worlds: ${sizes[0]}.` : ""),
      body,
      legend: WB.legend([
        ...PROBES.map((p) => ({ label: p.label, color: "var(--text-secondary)", shape: p.shape })),
        ...Object.values(OUTCOME).map((o) => ({ label: o.label, color: o.color, shape: "rect" })),
      ]),
      note: "Synthetic data. The own-RSA products are maternal symptoms × each partner's own mean RSA; the adjusted analysis does not enter products of covariates with synchrony, and no stress-task context is simulated (results, section 5).",
      table: () => ({
        caption: "Share of synthetic cohorts significant, ± one Monte Carlo standard error.",
        columns: ["World", "Truth", "Cohorts", ...PROBES.map((p) => ({ label: p.label, num: true }))],
        rows: rows.map(({ sc }) => [sc.title, buffers(sc) ? num(sc.target_interaction) : "none", int(sc.replicates), ...PROBES.map((p) => withSe(rateOf(sc, p.col)))]),
      }),
    });
  });

  // ------------------------------------------------------ decision-rule
  const VERDICTS = [
    { key: "supported", label: "H1 supported", token: "series-1" },
    { key: "neither_supported_nor_refuted", label: "Neither supported nor refuted", token: "neutral-mark" },
    { key: "refuted", label: "H1 refuted", token: "series-7" },
  ];
  const CONDITIONS = [
    ["condition_1_primary_negative_and_significant", "1. Primary estimate negative, significant"],
    ["condition_2a_permutation_rejects", "2a. Real families stand out"],
    ["condition_2b_repaired_mothers_show_nothing", "2b. Nothing with re-paired mothers"],
    ["condition_3_survives_adjustment", "3. Survives the three products"],
    ["condition_4_mother_report_same_sign", "4. Mother report, same sign"],
  ];
  // Synchrony inert, but something else in the world moderates the symptom-to-outcome slope.
  const IMPOSTOR_PARAMS = ["effect_hidden_moderator_interaction", "effect_rsa_level_interaction", "effect_task_reactivity_interaction"];
  const TRUTH_GROUPS = [
    ["Synchrony buffers", (sc) => buffers(sc)],
    ["Synchrony inert", (sc) => !buffers(sc) && !IMPOSTOR_PARAMS.some((k) => sc.params[k])],
    ["Impostor worlds", (sc) => !buffers(sc) && IMPOSTOR_PARAMS.some((k) => sc.params[k])],
  ];
  WB.register("decision-rule", () => {
    const all = DATA.scenarios;
    const worlds = all.filter((sc) => sc.decision && VERDICTS.every((v) => sc.decision[v.key] && sc.decision[v.key].rate != null));
    if (!worlds.length) throw new Error("no world in DATA ran the full decision rule");
    const groups = TRUTH_GROUPS.map(([label, test]) => [label, worlds.filter(test)]).filter(([, list]) => list.length);
    function bar(sc, width) {
      const parts = VERDICTS.map((v) => ({ v, r: sc.decision[v.key] })).filter((p) => p.r.rate > 0);
      const usable = width - 2 * (parts.length - 1) - 1;
      return h("div", { class: "wf-bar", role: "group", "aria-label": `${sc.title}: ` + parts.map((p) => `${p.v.label} ${rate1(p.r)}`).join(", ") },
        parts.map((p) => {
          const w = Math.max(1, p.r.rate * usable), fill = WB.color(p.v.token), text = rate1(p.r);
          const seg = h("div", { class: "wf-seg", role: "img", "aria-label": `${p.v.label}: ${text} of ${int(p.r.n)} cohorts`, style: `width:${w.toFixed(1)}px;background:${fill};color:${WB.inkOn(fill)}` },
            WB.measure(text, 12, 600) + 12 <= w ? text : null);
          return WB.tip.bind(seg, () => WB.tipText(withSe(p.r), p.v.label, `${int(p.r.n)} synthetic cohorts`, sc.title));
        }));
    }
    function draw(width) {
      const wide = width >= 640, labelW = wide ? 300 : 0, gap = wide ? 20 : 0;
      const kids = [];
      for (const [label, list] of groups) {
        kids.push(h("div", { class: "wf-dec-group" }, label));
        for (const sc of list) {
          kids.push(h("div", { class: "wf-dec-row", style: wide ? `grid-template-columns:${labelW}px minmax(0, 1fr);column-gap:${gap}px` : null },
            h("div", { class: "wf-dec-label" }, h("span", { class: "wf-row-title" }, sc.title),
              h("span", { class: "wf-row-meta" }, truthChip(sc), h("span", {}, `${int(sc.replicates)} cohorts` +
                (buffers(sc) && sc.target_on_informant_scale != null ? `, ${num(sc.target_on_informant_scale)} on the informant's score` : "")))),
            bar(sc, width - labelW - gap)));
        }
      }
      return h("div", { class: "wf-dec" }, kids);
    }
    const body = h("div", { class: "wf-dec-body" });
    WB.mount(body, draw);
    const truly = worlds.find(TRUTH_GROUPS[0][1]), inert = worlds.find(TRUTH_GROUPS[1][1]);
    const claims = [
      truly ? `with synchrony truly buffering, the rule declared H1 supported in ${rate1(truly.decision.supported)} of cohorts` : null,
      inert ? `with synchrony inert, refuted in ${rate1(inert.decision.refuted)} and supported in ${rate1(inert.decision.supported)}` : null,
    ].filter(Boolean);
    const shuffles = [...new Set(worlds.map((sc) => sc.decision.n_permutations).filter((n) => n != null))];
    const designs = [...new Set(worlds.map((sc) => sizeText(sc.params)))];
    const conditions = CONDITIONS.filter(([key]) => worlds.some((sc) => sc.decision[key]));
    return WB.figure({
      id: "decision-rule",
      basis: "synthetic",
      title: claims.length ? capital(claims.join("; ")) : "The preregistered decision rule, run as a whole",
      deck: `Each bar splits one world's synthetic cohorts by the verdict of the rule in the study design. Refutation takes priority, so the three shares make up the whole.` +
        (designs.length === 1 ? ` ${worlds.length === 1 ? "One world" : worlds.length === 2 ? "Both worlds" : "Every world"}: ${designs[0]}.` : ""),
      body,
      legend: WB.legend(VERDICTS.map((v) => ({ label: v.label, color: `var(--${v.token})`, shape: "rect" }))),
      note: (shuffles.length ? `An abbreviated rule: ${shuffles.map(int).join(" or ")} shuffles where the plan specifies 999, and one re-pairing of mothers. ` : "") +
        `Measurement is clean. With synchrony inert, “refuted” is the chance of a correct refutation and “neither” the chance that a true null is left unresolved. The full rule was run in ${int(worlds.length)} of ${int(all.length)} synthetic worlds.`,
      table: () => ({
        caption: "Share of synthetic cohorts, ± one Monte Carlo standard error. Conditions are counted on the same cohorts.",
        columns: ["World", "True interaction", "Cohorts", ...VERDICTS.map((v) => ({ label: v.label, num: true })), ...conditions.map(([, label]) => ({ label, num: true }))],
        rows: worlds.map((sc) => [sc.title, buffers(sc) ? num(sc.target_interaction) : "none", int(sc.replicates),
          ...VERDICTS.map((v) => withSe(sc.decision[v.key])), ...conditions.map(([key]) => withSe(sc.decision[key]))]),
      }),
    });
  });
})();
