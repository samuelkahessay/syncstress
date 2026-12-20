// The page: the tab shell, the gallery route and the seven views. Figures come from the registry (fig_*.js).
(function () {
  "use strict";
  const { DATA, C, h, s, pct, num, int, cite } = WB;
  const view = document.getElementById("view");
  const PUB = DATA.designs.published, PRO = DATA.designs.proposed, PLAN = DATA.constants.planning;
  const minutesOf = (epochs, design) => (epochs * design.epoch_seconds) / 60;

  // Document HTML is built by workbench.py from the repository's Markdown, with every text run escaped there.
  function docHtml(markup) {
    const el = h("div", { class: "doc" });
    el.innerHTML = markup;
    return el;
  }
  function tile(label, value, note) {
    return h("div", { class: "tile" }, h("div", { class: "tile-label" }, label), h("div", { class: "tile-value" }, value), h("div", { class: "tile-note" }, note));
  }
  function goto(tab, label) { return h("button", { class: "linkbtn", type: "button", onclick: () => select(tab) }, label); }

  // A registered figure, numbered when it sits in the overview's sequence.
  function fig(name, opts, number) {
    const el = WB.fig(name, opts || {});
    const meta = el.querySelector(".fig-meta");
    if (number != null && meta) meta.prepend(h("span", { class: "fig-num" }, `Figure ${number}`));
    return el;
  }
  // One step of the overview: a heading and a paragraph in the reading column, then the figure at full width.
  function step(title, text, figure) {
    return h("section", { class: "step" }, h("div", { class: "reading" }, h("h2", {}, title), h("p", { class: "prose" }, text)), figure);
  }

  // ---------------------------------------------------------------- overview
  function overview() {
    const scenario = WB.scenario;
    const findings = DATA.claims.filter((c) => c.kind === "finding");
    const matched = findings.filter((c) => DATA.log[c.id] && DATA.log[c.id].status === "match").length;
    const pv = DATA.published.values, pvOk = pv.filter((v) => v.status === "match").length;
    const cohorts = DATA.scenarios.reduce((a, x) => a + x.replicates + ((x.permutation || {}).replicates || 0), 0) + DATA.grid.cells.reduce((a, x) => a + x.replicates, 0);
    const d = DATA.audit ? DATA.audit.derived : null;
    const sig = scenario("published_signal"), hid = scenario("published_hidden_moderator"), prop = scenario("proposed_signal");
    const lrt = hid && hid.latent_joint_test_variants && hid.latent_joint_test_variants.p_lrt ? hid.latent_joint_test_variants.p_lrt.rate : null;
    const chk = DATA.optimizer_check ? DATA.optimizer_check.total : null;
    const steps = [
      step("Three minutes, twelve epochs",
        [`A dyad's synchrony is one number: the slope linking the infant's RSA to the mother's across up to ${int(PUB.n_epochs)} ${PUB.epoch_seconds}-second epochs of free play. The picture steps through synthetic dyads. No real recording appears anywhere on this page. `, cite("C-LAN-02")],
        fig("dyad-trace", {}, 1)),
      step("The reported finding",
        ["The paper reports that the association between maternal symptoms and child internalizing weakens as synchrony rises. The figure redraws it from the printed coefficients.",
          d ? ` Taken at its point estimate, the reported interaction (standardized ${num(d.standardized_interaction)}) accounts for ${pct(d.variance_share)} of the variance in 24-month internalizing (${pct(d.variance_share_lower)} at the end of its interval). ` : " ",
          cite("C-LAN-01"), " ", cite("C-AUD-02")],
        fig("published-fan", {}, 2)),
      d ? step("How well three minutes measures a dyad",
        [`A planning estimate of the reliability of a dyad's score from twelve ${PUB.epoch_seconds}-second epochs is ${d.reliability_score.toFixed(2)}. It is not a value the paper identifies. Other readings of the same tables give ${d.reliability_range[0].toFixed(2)} to ${d.reliability_range[1].toFixed(2)}. On the planning inputs, reaching 0.5 takes about ${d.epochs_for_half} epochs, ${Math.round(minutesOf(d.epochs_for_half, PUB))} minutes. `, cite("C-AUD-03"), " ", goto("published", "See the arithmetic")],
        fig("reliability-cloud", {}, 3)) : null,
      sig && prop ? step("What the published design returns when the truth is known",
        [`Suppose synchrony truly buffered, with a standardized interaction of ${num(sig.target_interaction)}. Each dot is one synthetic cohort analysed with this project's fit of the published model class. An idealized version of the published design detects the effect in ${pct(sig.methods.latent_joint.reject.rate)} of cohorts. The estimates that reach significance have a median size of ${num(sig.methods.latent_joint.median_significant_abs)}, and ${pct(sig.methods.latent_joint.wrong_sign.rate)} of them have the wrong sign. `, goto("stress", "See every synthetic world")],
        fig("cohort-rain", { scenario: "published_signal", compare: "proposed_signal", method: "latent_joint", controls: true }, 4)) : null,
      hid ? step("A moderator that is not synchrony",
        [`Now make synchrony inert, and let an unmeasured factor of strength ${num(hid.params.effect_hidden_moderator_interaction)} moderate the association. The latent model's Wald test credits synchrony in ${pct(hid.methods.latent_joint.reject.rate)} of cohorts (nominal 5%)` + (lrt != null ? `, and its likelihood-ratio test in ${pct(lrt)}` : "") + `. The mean-structure-only estimate does so in ${pct(hid.methods.calibrated_two_stage.reject.rate)}, with a standard error that is conservative at twelve epochs. `, cite("C-AUD-08")],
        fig("hidden-dose", {}, 5)) : null,
      step("Two controls, two impostors",
        ["The proposed design carries two falsification tests. One lets each partner's own RSA level moderate the association. The other pairs every infant with another dyad's mother. Each catches a different impostor. ", goto("design", "See the causal design")],
        fig("impostors", {}, 6)),
      prop ? step("A design that could tell",
        [`A design with ${int(prop.params.n_dyads)} dyads and ${num(minutesOf(prop.params.n_epochs, PRO), 0)} minutes of epochs detects the same ${num(prop.target_interaction)} in ${pct(prop.methods.calibrated_two_stage.reject.rate)} of synthetic cohorts, with estimates centred on ${num(prop.methods.calibrated_two_stage.mean)}. The map gives the planning formula's power for any number of dyads and any recording length. `, goto("calculator", "Open the design calculator")],
        fig("power-landscape", {}, 7)) : null,
      step("The preregistered rule, run as a whole",
        ["The study design states in advance what counts as support for the buffering hypothesis and what counts as refutation. Here the whole rule is run on synthetic cohorts, once where synchrony buffers and once where it does not. ", goto("documents", "Read the study design")],
        fig("decision-rule", {}, 8)),
    ];
    return [
      h("section", { class: "reading" },
        h("p", { class: "lede" }, "Lan and colleagues (2024) reported that maternal depressive symptoms at 6 months predicted child internalizing at 24 months less strongly in dyads whose RSA moved together during play. This workbench asks whether that interaction is specific to dyadic co-regulation, or is what the measurement and the model would return anyway."),
        h("p", { class: "prose" }, "It links every claim to a checked source, recomputes what the published numbers imply, states a design with falsification tests, and runs that design on synthetic cohorts where the truth is known. Nothing here shows the published finding is wrong.")),
      ...steps,
      h("section", {}, h("div", { class: "reading" }, h("h2", {}, "How this was checked"),
        h("p", { class: "prose" }, "Arithmetic on published summary statistics, and behaviour of analyses on synthetic data. Not findings about real families.")),
        h("div", { class: "tiles" },
          tile("Sources", int(Object.keys(DATA.sources).length), "each with design, sample and limits"),
          tile("Quotes matched to their record", `${matched} of ${findings.length}`, "checked " + DATA.checked_at),
          tile("Published numbers re-read", `${pvOk} of ${pv.length}`, "from the paper's tables and text"),
          tile("Inferences and gaps, labelled", int(DATA.claims.length - findings.length), "this project's reasoning, never quoted"),
          tile("Synthetic cohorts simulated", int(cohorts), "no real data anywhere")),
        h("div", { class: "reading" },
          chk ? h("p", { class: "prose" }, `The model's likelihood has no maximum unless the outcome's residual variance is bounded below, so it is fitted here with a bound. In ${int(chk.wider_search_best_is_improper)} of ${int(chk.cohorts)} synthetic cohorts at the published design (${pct(chk.wider_search_best_is_improper / chk.cohorts)}) the best solution found was improper: the bound was active, or a solution on the bound fitted as well, so latent synchrony stood in for the outcome's residual. A single optimizer start stopped short of a wider search in ${int(chk.single_start_short_of_wider_search)} cohorts. `, cite("C-AUD-09")) : null,
          h("p", { class: "prose" }, "One conjecture failed and stays in the record. This project first guessed that a skewed sum-score outcome alone would manufacture the interaction. The simulation did not support it. Neuroimaging was examined and no confirmatory hypothesis is justified. ", cite("C-AUD-06"), " ", cite("C-NEU-11")))),
      h("section", { class: "reading" }, h("h2", {}, "What this cannot establish"), h("ul", { class: "prose limits" },
        h("li", {}, "Whether synchrony buffers children. Only real data with a reliable measure can say."),
        h("li", {}, "That the published estimate is inflated. The arithmetic shows it could be, and how to check."),
        h("li", {}, "That the authors' software behaves like this project's re-implementation of their model. The two were not compared."),
        h("li", {}, "Anything causal. Every design here is observational."),
        h("li", {}, "That any cohort holds the variables needed. Public descriptions were treated as starting points only.")),
        h("p", {}, goto("documents", "Read the brief, the design and the limits"))),
    ];
  }

  // ---------------------------------------------------------------- evidence
  const filter = { node: null, stance: "", kind: "", text: "" };
  function evidence() {
    const list = h("div", {}), reset = h("span", {});
    let map = null;
    function pickNode(id) {
      filter.node = filter.node === id ? null : id;
      if (map.update) map.update({ node: filter.node });
      draw();
    }
    function draw() {
      const q = filter.text.toLowerCase();
      const shown = DATA.claims.filter((c) => (!filter.node || c.nodes.includes(filter.node)) && (!filter.stance || c.stance === filter.stance) && (!filter.kind || c.kind === filter.kind) &&
        (!q || (c.statement + " " + (c.quote || "") + " " + c.id + " " + (c.sources || []).map((x) => DATA.sources[x] ? DATA.sources[x].citation : "").join(" ")).toLowerCase().includes(q)));
      reset.replaceChildren(...(filter.node ? [h("button", { class: "btn", type: "button", onclick: () => pickNode(filter.node) }, "Show all rows")] : []));
      list.replaceChildren(h("p", { class: "sub", "aria-live": "polite" }, `${shown.length} of ${DATA.claims.length} claims` + (filter.node && DATA.nodes[filter.node] ? ` on ${filter.node}: ${DATA.nodes[filter.node].title}` : "")), ...shown.map((c) => h("article", { class: "claim" }, WB.claimBody(c, true))));
    }
    map = WB.fig("claim-map", { node: filter.node, onNode: pickNode });
    const sel = (key, options) => h("select", { onchange: (e) => { filter[key] = e.target.value; draw(); } }, options.map(([v, t]) => h("option", { value: v, selected: filter[key] === v }, t)));
    const controls = h("div", { class: "controls" },
      h("label", {}, "Bearing", sel("stance", [["", "Any"], ["supports", "Supports the buffering reading"], ["challenges", "Challenges it"], ["context", "Context"]])),
      h("label", {}, "Kind", sel("kind", [["", "Any"], ["finding", "Published finding"], ["inference", "This project's inference"], ["gap", "Not found by search"]])),
      h("label", {}, "Search", h("input", { type: "search", value: filter.text, placeholder: "author, word, claim id", oninput: (e) => { filter.text = e.target.value; draw(); } })),
      reset);
    draw();
    return [h("section", {}, h("h2", {}, "Evidence map"),
      h("p", { class: "sub" }, "One hypothesis and five alternatives, with the claims that bear on each. “Supports” and “challenges” are relative to the published buffering reading. A published finding carries a verbatim quote that was matched against the fetched record. Inferences and search gaps are labelled and never quoted. Select a mark to read its claim, or a row's name to filter the list."),
      map),
      h("section", {}, h("h3", {}, "Every claim"), controls, list)];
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
        h("p", { class: "sub" }, "Computed by this project from summary statistics printed in Lan et al. (2024). None of these is a result the authors reported, and none uses their data. ", cite("C-LAN-01")),
        DATA.audit ? WB.fig("published-fan", {}) : null),
      DATA.audit ? h("section", {}, WB.fig("retrodesign", {})) : null,
      DATA.audit ? h("section", {}, WB.fig("variance-u", {})) : null,
      h("section", {}, h("h3", {}, "Every check"),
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
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, class: "dag wb-svg", role: "img", "aria-label": "Assumed causal diagram. Every edge is also listed in the table below." });
    const defs = s("defs", {});
    Object.entries(ROLE).forEach(([role, [token]]) => defs.append(s("marker", { id: "arr-" + role, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, s("path", { d: "M0 0 L10 5 L0 10 z", fill: `var(--${token})` }))));
    svg.append(defs);
    [[0, "Before birth"], [1, "At 6 months"], [3, "At 24 months"], [4, "Observed at 24 months"]].forEach(([i, w]) => svg.append(s("text", { class: "strong", x: pad + i * colW, y: 16 }, w)));
    function anchor(a, b) {
      const ax = a.x + bw / 2, ay = a.y + bh / 2, bx = b.x + bw / 2, by = b.y + bh / 2, dx = bx - ax, dy = by - ay;
      const t = Math.min(Math.abs((bw / 2) / (dx || 1e-9)), Math.abs((bh / 2) / (dy || 1e-9)));
      return [ax + dx * t, ay + dy * t];
    }
    DATA.dag.edges.forEach((e) => {
      const a = pos[e.source], b = pos[e.target], [x1, y1] = anchor(a, b), [x2, y2] = anchor(b, a);
      const line = s("line", { x1, y1, x2, y2, stroke: `var(--${ROLE[e.role][0]})`, "stroke-width": e.role === "target" ? 2.5 : 1.6, "marker-end": `url(#arr-${e.role})`, "stroke-dasharray": e.role === "bias" ? "5 3" : null });
      const hit = s("line", { x1, y1, x2, y2, stroke: "transparent", "stroke-width": 12 });
      WB.tip.bind(hit, WB.tipText(`${a.n.label} → ${b.n.label}`, ROLE[e.role][1], e.note), { focusable: false });
      svg.append(line, hit);
    });
    Object.values(pos).forEach(({ x, y, n }) => {
      const latent = /latent|unmeasured/.test(n.status);
      const g = s("g", {}, s("rect", { x, y, width: bw, height: bh, rx: 6, class: "nodebox" + (latent ? " latent" : "") }));
      const words = n.label.split(" "), lines = [""];
      words.forEach((w) => { if ((lines[lines.length - 1] + " " + w).length > 27) lines.push(w); else lines[lines.length - 1] = (lines[lines.length - 1] + " " + w).trim(); });
      g.append(s("text", { class: "nid", x: x + 9, y: y + (lines.length > 1 ? 19 : 28) }, n.id));
      lines.slice(0, 2).forEach((l, i) => g.append(s("text", { x: x + 34, y: y + (lines.length > 1 ? 19 : 28) + i * 15 }, l + (i === 1 && lines.length > 2 ? "…" : ""))));
      WB.tip.bind(g, WB.tipText(`${n.id}: ${n.label}`, n.wave, n.status), { focusable: false });
      svg.append(g);
    });
    return svg;
  }
  function design() {
    const nodeLabel = Object.fromEntries(DATA.dag.nodes.map((n) => [n.id, n.label]));
    const edgeRow = (e) => [`${e.source} → ${e.target}`, `${nodeLabel[e.source]} → ${nodeLabel[e.target]}`, ROLE[e.role][1], e.note];
    const rows = DATA.dag.edges.map((e) => { const r = edgeRow(e); return h("tr", {}, h("td", {}, r[0]), h("td", {}, r[1]),
      h("td", {}, h("span", { class: "tag" }, r[2])), h("td", {}, r[3]), h("td", {}, e.claims.map((c) => [cite(c), " "]))); });
    const diagram = WB.figure({
      id: "causal-diagram", basis: "assumption",
      title: "The assumed causal structure: one path under test, and four ways the same interaction could arise without it",
      deck: DATA.dag.note + " Dashed boxes are latent or unmeasured. The interaction itself cannot be drawn as an arrow; H1 says S changes the size of the D → Y path.",
      body: h("div", { class: "table-scroll dag-scroll" }, dagSvg()),
      legend: WB.legend(Object.values(ROLE).map(([token, label]) => ({ label, color: `var(--${token})`, shape: "line" }))),
      table: () => ({ columns: ["Edge", "From → to", "Role", "Why it is there"], rows: DATA.dag.edges.map(edgeRow) }),
    });
    return [
      h("section", {}, h("h2", {}, "Causal design"),
        h("p", { class: "sub" }, "What the proposed study assumes, drawn so that each assumption can be argued with. Hover a box or an arrow for its note. Every edge is also listed in the table below."),
        diagram),
      h("section", {}, h("h3", {}, "Every edge, with what supports it"),
        h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Edge"), h("th", {}, "From → to"), h("th", {}, "Role"), h("th", {}, "Why it is there"), h("th", {}, "Claims"))), h("tbody", {}, rows)))),
      DATA.docs.study_design ? h("section", {}, docHtml(DATA.docs.study_design.html)) : null,
    ];
  }

  // ------------------------------------------------------------- stress test
  const chosen = { key: "published_signal", method: "latent_joint" };
  function stress() {
    if (!DATA.scenarios.length) return [h("section", {}, h("h2", {}, "Stress test"), h("p", { class: "sub" }, "No results yet. Run `uv run syncstress run`."))];
    const detail = h("div", { class: "world-detail", id: "world-detail", tabindex: -1 });
    function drawDetail(animate) {
      if (!WB.scenario(chosen.key)) chosen.key = DATA.scenarios[0].key;
      const sc = WB.scenario(chosen.key);
      if (sc.draws && !sc.draws[chosen.method]) chosen.method = "latent_joint";
      const methods = Object.entries(sc.methods).map(([k, m]) => h("tr", {}, h("td", {}, h("code", {}, k)), h("td", { class: "num" }, num(m.mean, 3)), h("td", { class: "num" }, num(m.empirical_sd, 3)), h("td", { class: "num" }, num(m.mean_se, 3)),
        h("td", { class: "num" }, pct(m.reject.rate, 1)), h("td", { class: "num" }, m.coverage ? pct(m.coverage.rate, 0) : "other target"), h("td", { class: "num" }, m.median_significant_abs == null ? "–" : num(m.median_significant_abs)), h("td", { class: "num" }, m.wrong_sign ? pct(m.wrong_sign.rate, 0) : "–"), h("td", { class: "num" }, int(m.failed)), h("td", { class: "num" }, m.failed_reasons ? `${m.failed_reasons.improper} / ${m.failed_reasons.boundary} / ${m.failed_reasons.singular + (m.failed_reasons.not_converged || 0)}` : "–")));
      const perm = sc.permutation;
      const extras = h("ul", { class: "plain" },
        h("li", {}, `Estimated reliability of a dyad's score: mean ${sc.reliability_hat.mean.toFixed(2)} across cohorts (SD ${sc.reliability_hat.sd.toFixed(2)}).`),
        sc.latent_joint_test_variants && sc.latent_joint_test_variants.p_lrt ? h("li", {}, `Latent model, other tests of the same fit: likelihood ratio ${pct(sc.latent_joint_test_variants.p_lrt.rate, 1)}, Wald on the standardized coefficient ${pct(sc.latent_joint_test_variants.p_standardized_robust.rate, 1)}. The primary test is the robust Wald test of the raw coefficient.`) : null,
        perm ? h("li", {}, `Shuffled-family permutation test on ${int(perm.usable)} cohorts with ${int(perm.n_permutations)} shuffles each: significant in ${pct(perm.permutation.rate, 1)} (Monte Carlo SE ${pct(perm.permutation.mc_se, 1)}). On the same cohorts the Wald test gave ${pct(perm.wald.rate, 1)} and the chi-square likelihood-ratio test ${pct(perm.lrt_chi2.rate, 1)}.`) : null,
        sc.variance_trend_reject ? h("li", {}, `Outcome variance changed detectably with maternal symptoms in ${pct(sc.variance_trend_reject.rate, 0)} of cohorts.`) : null,
        sc.decision && sc.decision.supported ? h("li", {}, `Preregistered decision rule on these cohorts (primary outcome from an independent informant, on whose score the interaction is ${num(sc.target_on_informant_scale)}): primary test significant in ${pct(sc.decision.condition_1_primary_negative_and_significant.rate, 0)}, H1 supported in ${pct(sc.decision.supported.rate, 0)}, refuted in ${pct(sc.decision.refuted.rate, 0)}, neither in ${pct(sc.decision.neither_supported_nor_refuted.rate, 0)}. An abbreviated rule: ${int(sc.decision.n_permutations)} shuffles where the plan specifies 999, and one re-pairing of mothers.`) : null,
        sc.cv_gain ? h("li", {}, `Prediction: adding measured synchrony changed out-of-sample R² by ${num(sc.cv_gain.mean, 3)} on average.`) : null,
        sc.main_mother ? h("li", {}, `Main association with the mother's report ${num(sc.main_mother.maternal)}, with an independent informant ${num(sc.main_observer.maternal)}. The paternal negative control was significant in ${pct(sc.main_mother.paternal_reject.rate, 0)} of cohorts.`) : null);
      detail.replaceChildren(
        h("h2", {}, sc.title), h("p", { class: "sub" }, sc.question),
        sc.draws ? WB.fig("cohort-rain", { scenario: sc.key, compare: null, method: chosen.method, controls: true, animate: animate !== false, onMethod: (m) => { chosen.method = m; } }) : null,
        h("div", { class: "panel" }, h("h4", {}, "Also measured in this world"), extras),
        h("h3", {}, "Every analysis in this world"),
        h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Analysis"), h("th", { class: "num" }, "Mean estimate"), h("th", { class: "num" }, "SD across cohorts"), h("th", { class: "num" }, "Mean reported SE"), h("th", { class: "num" }, "Significant"), h("th", { class: "num" }, "95% interval covers truth"), h("th", { class: "num" }, "Median |estimate| when significant"), h("th", { class: "num" }, "Wrong sign when significant"), h("th", { class: "num" }, "No estimate"), h("th", { class: "num" }, "improper / zero slope variance / not a maximum"))), h("tbody", {}, methods))),
        h("p", { class: "sub" }, `True standardized interaction ${num(sc.target_interaction)}. ${int(sc.replicates)} synthetic cohorts of ${int(sc.params.n_dyads)} dyads with ${int(sc.params.n_epochs)} epochs, seed ${sc.seed}. The latent model is fitted with the outcome's residual variance bounded below at 1% of the outcome's variance, because its likelihood has no maximum otherwise. A latent fit gives no estimate when its solution is improper (that bound is active, or a solution on the bound fits as well), when the between-dyad synchrony variance is zero, or when the solution is not a maximum. Coverage is shown only where the fitted coefficient's own target is the structural interaction. A fit with no estimate counts as not significant. Prefixes: adjusted adds own-RSA products, surrogate uses re-paired mothers, observer uses an independent informant.`));
    }
    drawDetail();
    const matrix = WB.fig("world-matrix", { selected: chosen.key, onSelect: (key) => { chosen.key = key; drawDetail(); } });
    return [
      h("section", {}, h("h2", {}, "Stress test on synthetic cohorts"),
        h("p", { class: "sub" }, "Each row is a world in which the truth is set by the simulation. Where synchrony is inert, an analysis should report moderation in about 5% of cohorts. Select a row to see that world in detail below."),
        matrix,
        h("p", { class: "sub" }, "The “Re-paired mothers” column should stay near 5% when the moderation is truly dyadic. A high value there means the evidence does not depend on who the infant was paired with. The latent model's likelihood has several modes and often peaks at an improper solution, so it is shown fitted two ways: by a search from a fixed set of starting values under a bound on the residual variance, and from one start. No finite search certifies the highest likelihood. The optimizer check is in the results document. With twelve epochs the “Mean structure only” column sits below 5% when synchrony is inert, because its standard error is conservative there (results, section 9). ", cite("C-AUD-09"))),
      h("section", {}, detail),
      h("section", {}, h("h2", {}, "Across worlds"),
        h("p", { class: "sub" }, "Three questions that no single world answers."),
        WB.fig("hidden-dose", {})),
      h("section", {}, WB.fig("impostors", {})),
      h("section", {}, WB.fig("decision-rule", {})),
    ];
  }

  // -------------------------------------------------------------- calculator
  const designPreset = (d) => ({ dyads: d.n_dyads, attrition: Math.round(d.attrition_rate * 100), minutes: minutesOf(d.n_epochs, d), epochSeconds: d.epoch_seconds, direct: false });
  const PRESETS = {
    "Published design": designPreset(PUB),
    "Proposed design": designPreset(PRO),
    "30-second epochs for mothers": { ...designPreset(PRO), epochSeconds: 30 },
    "A moderator of known reliability (for example one connectivity edge, 0.15)": { dyads: 100, attrition: 20, direct: true, reliability: 0.15 },
  };
  // The default effect is the modest true buffering the stress test simulates; the association is the planning one.
  const modest = -WB.scenario("published_signal").target_interaction, association = Math.sqrt(DATA.constants.other_r2);
  const large = WB.scenario("published_as_reported");
  const calc = { ...PRESETS["Published design"], effect: modest, syncSd: PLAN.sync_sd, motherSd: PLAN.mother_within_sd, infantSd: PLAN.infant_resid_sd, reliability: 0.15 };
  function calculator() {
    const readings = Object.values(DATA.audit.derived.sync_sd_readings);
    const tiles = h("div", { class: "tiles" });
    const variances = () => ({ epochSeconds: calc.epochSeconds, syncSd: calc.syncSd, motherSd: calc.motherSd, infantSd: calc.infantSd });
    const mapInputs = () => ({ ...variances(), effect: calc.effect, attrition: calc.attrition / 100, current: { dyads: calc.dyads, minutes: calc.minutes } });
    const panel = h("div", { class: "panel calc-panel" });
    // A design picked on the map, or a length set on the cloud, moves the sliders; the sliders move both figures.
    const landscape = WB.fig("power-landscape", { ...mapInputs(), onPick: ({ dyads, minutes }) => {
      calc.dyads = Math.min(3000, Math.max(40, Math.round(dyads / 10) * 10));
      calc.minutes = Math.min(60, Math.max(1.5, Math.round(minutes * 2) / 2));
      drawPanel(); draw();
    } });
    const cloud = WB.fig("reliability-cloud", { ...variances(), minutes: calc.minutes, controls: false, onMinutes: (m) => { calc.minutes = Math.min(60, Math.max(1.5, m)); drawPanel(); draw(); } });
    const charts = h("div", { class: "calc-charts" }, landscape, cloud);
    function draw() {
      const epochs = (calc.minutes * 60) / calc.epochSeconds;
      const rel = calc.direct ? calc.reliability : C.scoreReliability(epochs, calc.syncSd, calc.motherSd, calc.infantSd);
      const nOut = calc.dyads * (1 - calc.attrition / 100), se = C.interactionSe(nOut, rel, DATA.constants.other_r2), pw = C.power(calc.effect, se), retro = C.retrodesign(calc.effect, se);
      const need = C.nForPower(calc.effect, rel, 0.8, 0.05, DATA.constants.other_r2), needEnrolled = Math.ceil(need / (1 - calc.attrition / 100));
      tiles.replaceChildren(
        tile("Reliability of the moderator", rel.toFixed(2), calc.direct ? "entered directly" : `${Math.round(epochs)} epochs per dyad`),
        tile("Power", pct(pw), `for a true interaction of ${num(-calc.effect)}`),
        tile("Smallest significant estimate", num(1.96 * se), "anything smaller cannot reach p < .05"),
        tile("Exaggeration when significant", "×" + retro.exaggeration.toFixed(1), `wrong sign ${pct(retro.wrongSign, 1)} of the time`),
        tile("Dyads needed for 80% power", int(needEnrolled), `${int(need)} with the outcome`));
      // Both figures plot recording length, so neither applies to a reliability that was typed in.
      charts.hidden = calc.direct;
      if (!calc.direct) {
        if (landscape.update) landscape.update(mapInputs());
        if (cloud.update) cloud.update({ ...variances(), minutes: calc.minutes });
      }
    }
    const field = (key, label, min, max, step, format, hint) => WB.slider({ id: "f-" + key, label, min, max, step, value: calc[key], format, hint, onInput: (v) => { calc[key] = v; draw(); } });
    function drawPanel() {
      // replaceChildren stringifies arrays, so the conditional group of sliders is flattened first.
      panel.replaceChildren(...[
        h("div", { class: "presets" }, Object.entries(PRESETS).map(([name, p]) => h("button", { class: "btn", type: "button", onclick: () => { Object.assign(calc, p); drawPanel(); draw(); } }, name))),
        field("dyads", "Dyads enrolled", 40, 3000, 10, (v) => int(v)),
        field("attrition", "Lost before the outcome", 0, 60, 1, (v) => v + "%"),
        field("effect", "True standardized interaction", 0.05, 0.6, 0.01, (v) => num(-v), `${num(modest)} turns an association of ${num(association)} into ${num(association - modest)} at one SD above mean synchrony.`),
        h("div", { class: "field field-check" }, h("input", { type: "checkbox", id: "f-direct", checked: calc.direct, onchange: (e) => { calc.direct = e.target.checked; drawPanel(); draw(); } }),
          h("label", { for: "f-direct" }, "Enter the moderator's reliability directly"),
          h("small", {}, "For any noisy moderator, not only RSA synchrony.")),
        calc.direct ? field("reliability", "Reliability", 0.05, 1, 0.01, (v) => v.toFixed(2)) : [
          field("minutes", "Usable recording per dyad", 1.5, 60, 0.5, (v) => v + " min"),
          field("epochSeconds", "Epoch length", 10, 60, 5, (v) => v + " s", "The adult method this literature cites is defined on 30-second epochs."),
          field("syncSd", "Between-dyad SD of the true slope", 0.03, 0.3, 0.01, (v) => v.toFixed(2),
            `${num(PLAN.sync_sd)} is one of ${readings.length} readings of the published tables, which run from ${num(Math.min(...readings), 3)} to ${num(Math.max(...readings), 3)}.`),
          field("motherSd", "Within-person SD of mother RSA", 0.3, 1.2, 0.05, (v) => v.toFixed(2)),
          field("infantSd", "Residual SD of infant RSA", 0.3, 1.2, 0.05, (v) => v.toFixed(2))]].flat());
    }
    drawPanel(); draw();
    return [h("section", {}, h("h2", {}, "Design calculator"),
      h("p", { class: "sub" }, "What a study can detect, given how well it measures the moderator. Defaults are the published design with planning variances read from the published tables, which the paper does not report directly. Move a slider, or pick a design on the map. ", cite("C-AUD-03")),
      h("div", { class: "calc" }, panel, h("div", { class: "calc-out" }, tiles, charts,
        h("p", { class: "sub" }, `Approximations: independent, standardized exposure and moderator, a linear outcome, an association of ${num(association)} between exposure and outcome, loss to follow-up at random. Power here is for an estimator that uses the mean structure only. Reliability is within one session; it says nothing about stability across days. Entering a reliability directly covers a noisy moderator only, not a noisy outcome or exposure. The stress test checks these formulas against simulation.`),
        h("p", { class: "sub" }, `The standard error behind these figures is the small-effect form. It leaves out two terms that grow with the square of the interaction, so for a large interaction measured with low reliability (for example ${num(large.target_interaction)} at ${int(large.params.n_epochs)} epochs) the power shown is too high. The stress test is the check for those cases.`))))];
  }

  // --------------------------------------------------------------- documents
  let docName = Object.keys(DATA.docs)[0];
  function documents() {
    const names = Object.keys(DATA.docs);
    if (!names.length) return [h("section", {}, h("p", { class: "sub" }, "No documents found in docs/."))];
    if (!DATA.docs[docName]) docName = names[0];
    return [h("section", {}, h("div", { class: "docnav" }, names.map((n) => h("button", { class: "btn", type: "button", "aria-pressed": String(n === docName), onclick: () => { docName = n; select("documents"); } }, DATA.docs[n].title))),
      docHtml(DATA.docs[docName].html))];
  }

  // ----------------------------------------------------------------- gallery
  // Every registered figure with its default options, and every error any figure or script raised.
  function gallery() {
    const status = h("section", { class: "gallery-errors", "aria-live": "polite" });
    function drawErrors(errors) {
      status.replaceChildren(h("p", { class: "gallery-count" }, `${errors.length} figure error${errors.length === 1 ? "" : "s"}`),
        h("ul", {}, errors.map((e) => h("li", {}, h("code", {}, e.name), " ", e.message))));
    }
    const figures = WB.names().map((name) => h("section", { class: "gallery-item" }, h("h2", { class: "gallery-name" }, name), WB.fig(name, {})));
    drawErrors(WB.errors);
    const stop = WB.onError(drawErrors);
    status.__cleanup = stop;
    return [h("section", {}, h("h2", {}, "Figure gallery"), h("p", { class: "sub" }, `${figures.length} registered figures, each drawn with its default options.`), status), ...figures];
  }

  // -------------------------------------------------------------------- tabs
  const TABS = [["overview", "Overview", overview], ["evidence", "Evidence map", evidence], ["published", "Published numbers", published], ["design", "Causal design", design], ["stress", "Stress test", stress], ["calculator", "Design calculator", calculator], ["documents", "Documents", documents]];
  const ROUTES = [...TABS, ["gallery", "Figure gallery", gallery]];
  const tabs = document.getElementById("tabs");
  function select(id) {
    const route = ROUTES.find((t) => t[0] === id) || ROUTES[0];
    [...tabs.children].forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === route[0])));
    WB.tip.hide();
    view.querySelectorAll(".gallery-errors").forEach((el) => el.__cleanup && el.__cleanup());
    view.dataset.route = route[0];
    view.replaceChildren(...route[2]().filter(Boolean));
    if (location.hash.slice(1) !== route[0]) history.replaceState(null, "", location.pathname + location.search + "#" + route[0]);
    window.scrollTo(0, 0);
  }
  TABS.forEach(([id, label]) => tabs.append(h("button", { role: "tab", type: "button", "data-tab": id, onclick: () => select(id) }, label)));
  window.addEventListener("hashchange", () => select(location.hash.slice(1)));
  const REPOSITORY = "https://github.com/samuelkahessay/syncstress";
  const foot = document.getElementById("foot");
  foot.textContent = `Built ${DATA.built_at} from evidence/, docs/ and results/ in the repository. Self-contained: this page makes no network requests. Simulation results are synthetic. Nobody named in the sources was contacted or has endorsed this. `;
  foot.appendChild(h("a", { href: REPOSITORY, rel: "noopener" }, "Source, tests and results on GitHub"));
  select(location.hash.slice(1) || "overview");
  window.__workbench = { select, DATA };
})();
