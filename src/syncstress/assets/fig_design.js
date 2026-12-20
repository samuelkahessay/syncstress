// Figures about measurement and design: what one dyad's recording holds, what a reliability near the planning estimate
// looks like, and a map of what a study can detect. dyad-trace, reliability-cloud, power-landscape.
(function () {
  "use strict";
  const { DATA, C, h, s, num, pct, int } = WB;
  const PUB = DATA.designs.published, PRO = DATA.designs.proposed, PLAN = DATA.constants.planning, R2 = DATA.constants.other_r2;
  const PUBLISHED = DATA.audit.published, DERIVED = DATA.audit.derived;

  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const minutesOf = (epochs, epochSeconds) => (epochs * epochSeconds) / 60;
  const epochsOf = (minutes, epochSeconds) => (minutes * 60) / epochSeconds;
  const designMinutes = (d) => minutesOf(d.n_epochs, d.epoch_seconds);
  const shortMinutes = (m) => (m >= 10 ? Math.round(m) : Number(m.toFixed(1)));
  const fmtMin = (m) => `${shortMinutes(m)} min`;
  const minutesWords = (m) => `${shortMinutes(m)} minutes`;
  const snap = (v, step) => Math.round(v / step) * step;
  const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;

  // The planning inputs unless opts names others. Every reliability here is the calculator's: the score reliability at
  // minutes × 60 / epoch length epochs, not rounded.
  function inputs(opts) {
    return {
      epochSeconds: opts.epochSeconds != null ? opts.epochSeconds : PUB.epoch_seconds,
      syncSd: opts.syncSd != null ? opts.syncSd : PLAN.sync_sd,
      motherSd: opts.motherSd != null ? opts.motherSd : PLAN.mother_within_sd,
      infantSd: opts.infantSd != null ? opts.infantSd : PLAN.infant_resid_sd,
    };
  }
  const INPUT_KEYS = ["epochSeconds", "syncSd", "motherSd", "infantSd"];
  const inputsKey = (p) => INPUT_KEYS.map((k) => p[k]).join("|");
  const reliabilityAt = (p, minutes) => C.scoreReliability(epochsOf(minutes, p.epochSeconds), p.syncSd, p.motherSd, p.infantSd);
  // The design grid and the audit were computed on the planning inputs with the published epoch length.
  const usesPlanning = (p) => p.syncSd === PLAN.sync_sd && p.motherSd === PLAN.mother_within_sd && p.infantSd === PLAN.infant_resid_sd && p.epochSeconds === PUB.epoch_seconds;
  function assignKnown(p, next, keys) {
    for (const k of keys) if (next[k] !== undefined) p[k] = next[k];
  }

  function logScale(d0, d1, r0, r1) {
    const l0 = Math.log(d0), span = Math.log(d1) - l0;
    const sc = (v) => r0 + ((Math.log(v) - l0) / span) * (r1 - r0);
    sc.invert = (px) => Math.exp(l0 + ((px - r0) / (r1 - r0)) * span);
    sc.domain = [d0, d1];
    sc.range = [r0, r1];
    sc.ticks = () => [d0, d1];
    return sc;
  }

  // A 12px label beside a point, on the first side whose box stays inside the plot and at least 3px clear of the boxes already taken;
  // failing that, the first side that stays inside, or no label at all when it is optional. Its box joins the taken list.
  function placeLabel(text, x, y, taken, f, sides = ["right", "left", "above", "below"], gap = 10, optional = false) {
    const w = WB.measure(text, 12, 600), ht = 14;
    const boxOf = (side) => ({
      right: { x: x + gap, y: y - ht / 2 }, left: { x: x - gap - w, y: y - ht / 2 },
      above: { x: x - w / 2, y: y - gap - ht }, below: { x: x - w / 2, y: y + gap },
      "above-left": { x: x - w, y: y - gap - ht }, "below-left": { x: x - w, y: y + gap },
      "above-right": { x, y: y - gap - ht }, "below-right": { x, y: y + gap },
    }[side]);
    const inside = (b) => b.x >= f.x0 && b.x + w <= f.x1 && b.y >= f.y1 - 2 && b.y + ht <= f.y0 + 2;
    const pad = 3;
    const clear = (b) => !taken.some((t) => b.x - pad < t.x + t.w && t.x < b.x + w + pad && b.y - pad < t.y + t.h && t.y < b.y + ht + pad);
    const boxes = sides.map(boxOf);
    const box = boxes.find((b) => inside(b) && clear(b)) || (optional ? null : boxes.find(inside) || boxes[0]);
    if (!box) return null;
    taken.push({ x: box.x, y: box.y, w, h: ht });
    return s("text", { class: "strong halo", x: box.x, y: box.y + 11 }, text);
  }
  const markBox = (x, y, r) => ({ x: x - r, y: y - r, w: 2 * r, h: 2 * r });
  const lineBoxes = (pts, every = 3) => pts.filter((_, i) => i % every === 0).map(([x, y]) => markBox(x, y, 2.5));

  // ============================================================== dyad-trace
  // Each dyad's own least-squares slope of infant RSA on mother RSA, both centred within the dyad.
  let exampleCache = null;
  function example() {
    if (exampleCache) return exampleCache;
    const dyads = (DATA.example && DATA.example.dyads) || [];
    if (!dyads.length) throw new Error("DATA.example has no dyads");
    exampleCache = dyads.map((d) => {
      const pairs = d.mother.map((m, k) => ({ epoch: k + 1, mother: m, infant: d.infant[k] })).filter((q) => q.mother != null && q.infant != null);
      const mm = mean(pairs.map((q) => q.mother)), mi = mean(pairs.map((q) => q.infant));
      for (const q of pairs) { q.m = q.mother - mm; q.i = q.infant - mi; }
      const sxx = pairs.reduce((a, q) => a + q.m * q.m, 0), sxy = pairs.reduce((a, q) => a + q.m * q.i, 0);
      return { id: d.id, epochs: d.mother.length, pairs, slope: sxy / sxx };
    });
    return exampleCache;
  }

  const STRIP_SEED = 12;
  // opts: { dyad: id to show first, onSelect(id) }
  WB.register("dyad-trace", (opts) => {
    const dyads = example();
    const n = dyads.length, ES = PUB.epoch_seconds, T = Math.max(...dyads.map((d) => d.epochs));
    const slopes = dyads.map((d) => d.slope);
    const slopeMean = mean(slopes), slopeSd = Math.sqrt(slopes.reduce((a, v) => a + (v - slopeMean) ** 2, 0) / (n - 1));
    const trueMean = PUBLISHED.sync_fixed, trueSd = PLAN.sync_sd;
    const readings = Object.keys(DERIVED.sync_sd_readings).length;
    const byRank = dyads.map((_, i) => i).sort((a, b) => slopes[a] - slopes[b]);
    const rankOf = new Map(byRank.map((i, r) => [i, r]));
    // Fixed frames, so stepping through dyads moves the data and never the axes.
    const lim = Math.ceil(2 * Math.max(...dyads.flatMap((d) => d.pairs.flatMap((q) => [Math.abs(q.m), Math.abs(q.i)])))) / 2;
    const slim = Math.ceil(4 * Math.max(...slopes.map(Math.abs), Math.abs(trueMean) + trueSd)) / 4;
    const rand = WB.rng(STRIP_SEED);
    const jitter = dyads.map(() => 0.15 + 0.7 * rand.uniform());
    const clock = (sec) => `${Math.floor(sec / 60)}:${String(Math.round(sec - 60 * Math.floor(sec / 60))).padStart(2, "0")}`;
    const epochSpan = (k) => `${clock((k - 1) * ES)}–${clock(k * ES)}`;

    const start = opts.dyad != null ? dyads.findIndex((d) => d.id === opts.dyad) : 0;
    let index = start >= 0 ? start : 0, timer = null, hot = null;
    const hotMarks = new Map();

    function setHot(k) {
      for (const [epoch, els] of hotMarks) els.forEach((el) => el.classList.toggle("is-hot", epoch === k));
      hot = k;
    }
    function epochTip(d, q) {
      return WB.tipText(`Epoch ${q.epoch}, ${epochSpan(q.epoch)}`,
        `Mother ${num(q.mother)} (${num(q.m)} from her mean)`, `Infant ${num(q.infant)} (${num(q.i)} from the infant's mean)`, `Dyad ${d.id}`);
    }
    function bindEpoch(el, d, q) {
      el.addEventListener("pointerenter", () => setHot(q.epoch));
      el.addEventListener("pointerleave", () => setHot(null));
      WB.tip.bind(el, () => epochTip(d, q), { focusable: false });
      return el;
    }
    function remember(epoch, el) {
      hotMarks.set(epoch, [...(hotMarks.get(epoch) || []), el]);
      return el;
    }

    function seriesPanel(width, height, d) {
      const f = WB.plot(width, height, { l: 40, r: 58, t: 30, b: 46 });
      const x = WB.scale.linear(0, T * ES, f.x0, f.x1), y = WB.scale.linear(-lim, lim, f.y0, f.y1);
      const step = T * ES <= 300 ? 30 : 60;
      const xt = [];
      for (let t = 0; t <= T * ES; t += step) xt.push(t);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: WB.ticks(-lim, lim, 4), format: (v) => num(v, 0), label: "RSA, centred on each partner's own mean", labelX: 4 });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: xt, format: clock, label: `Time into the recording, ${ES}-second epochs` });
      const at = (q) => x((q.epoch - 0.5) * ES);
      for (const q of d.pairs) {
        f.svg.append(remember(q.epoch, s("rect", { class: "dt-epoch", x: x((q.epoch - 1) * ES), y: f.y1, width: x(ES) - x(0), height: f.y0 - f.y1 })));
      }
      const line = (key) => "M" + d.pairs.map((q) => `${at(q).toFixed(1)} ${y(q[key]).toFixed(1)}`).join("L");
      f.svg.append(s("path", { class: "series-line", d: line("m"), stroke: "var(--series-7)" }), s("path", { class: "series-line", d: line("i"), stroke: "var(--series-3)" }));
      for (const q of d.pairs) {
        f.svg.append(s("circle", { class: "end-dot", cx: at(q), cy: y(q.m), r: 4, fill: "var(--series-7)" }),
          s("rect", { class: "end-dot", x: at(q) - 4, y: y(q.i) - 4, width: 8, height: 8, rx: 1, fill: "var(--series-3)" }));
      }
      const last = d.pairs[d.pairs.length - 1], ym = y(last.m), yi = y(last.i);
      if (Math.abs(ym - yi) >= 14) {
        f.svg.append(s("text", { class: "strong halo", x: at(last) + 10, y: ym + 4 }, "Mother"), s("text", { class: "strong halo", x: at(last) + 10, y: yi + 4 }, "Infant"));
      }
      for (const q of d.pairs) {
        f.svg.append(bindEpoch(s("rect", { x: x((q.epoch - 1) * ES), y: f.y1, width: x(ES) - x(0), height: f.y0 - f.y1, fill: "transparent" }), d, q));
      }
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `Mother and infant RSA over ${d.pairs.length} epochs for dyad ${d.id}. The table view lists the values.`);
      return f.svg;
    }

    let clipUid = 0;
    function scatterPanel(width, height, d) {
      const f = WB.plot(width, height, { l: 40, r: 14, t: 30, b: 46 });
      const pw = f.x1 - f.x0, ph = f.y0 - f.y1, ppu = Math.min(pw, ph) / (2 * lim);
      const xl = pw / 2 / ppu, yl = ph / 2 / ppu;
      const x = WB.scale.linear(-xl, xl, f.x0, f.x1), y = WB.scale.linear(-yl, yl, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: WB.ticks(-yl, yl, 4), format: (v) => num(v, 0), label: "Infant RSA, centred", labelX: 4 });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: WB.ticks(-xl, xl, Math.max(3, Math.round(pw / 70))), format: (v) => num(v, 0), label: "Mother RSA, centred" });
      const id = `dt-clip-${++clipUid}`;
      f.svg.append(s("clipPath", { id }, s("rect", { x: f.x0, y: f.y1, width: pw, height: ph })));
      const clipped = s("g", { "clip-path": `url(#${id})` });
      const lo = trueMean - trueSd, hi = trueMean + trueSd;
      for (const side of [1, -1]) {
        clipped.append(s("path", { class: "dt-band", d: `M${x(0)} ${y(0)}L${x(side * xl)} ${y(side * xl * lo)}L${x(side * xl)} ${y(side * xl * hi)}Z` }));
      }
      clipped.append(s("line", { class: "dt-fit", x1: x(-xl), y1: y(-xl * d.slope), x2: x(xl), y2: y(xl * d.slope) }));
      f.svg.append(clipped);
      const taken = [];
      for (const q of d.pairs) {
        const cx = x(q.m), cy = y(q.i);
        taken.push(markBox(cx, cy, 5));
        f.svg.append(remember(q.epoch, s("circle", { class: "dt-pair end-dot", cx, cy, r: 4.5 })));
      }
      const reach = Math.min(xl, yl / Math.max(Math.abs(d.slope), 1e-9)) * 0.8;
      f.svg.append(placeLabel(`slope ${num(d.slope)}`, x(reach), y(reach * d.slope), taken, f, d.slope >= 0 ? ["above-left", "below", "left"] : ["below-left", "above", "left"], 8));
      for (const q of d.pairs) f.svg.append(bindEpoch(s("circle", { cx: x(q.m), cy: y(q.i), r: 12, fill: "transparent" }), d, q));
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `Infant against mother RSA for the ${d.pairs.length} epochs of dyad ${d.id}, with its least-squares slope of ${num(d.slope)}.`);
      return f.svg;
    }

    function stripPanel(width) {
      const f = WB.plot(width, 118, { l: 14, r: 14, t: 34, b: 44 });
      const x = WB.scale.linear(-slim, slim, f.x0, f.x1);
      const yOf = (i) => f.y1 + jitter[i] * (f.y0 - f.y1);
      f.svg.append(s("rect", { class: "dt-band", x: x(trueMean - trueSd), y: f.y1, width: x(trueMean + trueSd) - x(trueMean - trueSd), height: f.y0 - f.y1 }));
      const bandLabel = `planning spread of true slopes, ${num(trueMean)} ± ${num(trueSd)}`;
      const bw = WB.measure(bandLabel, 12, 400), bx = clamp(x(trueMean) - bw / 2, f.x0, f.x1 - bw);
      f.svg.append(s("text", { x: bx, y: 12 }, bandLabel));
      const axisLabel = width < 560 ? "Each dyad's own least-squares slope" : `Each dyad's own least-squares slope, infant RSA on mother RSA, ${T} epochs`;
      WB.axis.x(f.svg, x, { y: f.y0, ticks: WB.ticks(-slim, slim, Math.max(4, Math.round(width / 110))), format: (v) => num(v, 1), label: axisLabel });
      dyads.forEach((dy, i) => { if (i !== index) f.svg.append(s("circle", { class: "dt-dot", cx: x(dy.slope), cy: yOf(i), r: 4 })); });
      const cur = dyads[index], cx = x(cur.slope), cy = yOf(index);
      const label = `${cur.id}: ${num(cur.slope)}`, lw = WB.measure(label, 12, 600);
      f.svg.append(s("line", { class: "dt-tick", x1: cx, x2: cx, y1: f.y1 - 4, y2: f.y0 }), s("circle", { class: "dt-current", cx, cy, r: 6 }),
        s("text", { class: "strong halo", x: clamp(cx - lw / 2, f.x0, f.x1 - lw), y: f.y1 - 8 }, label));
      const hover = s("circle", { class: "dt-hover", r: 8, visibility: "hidden" });
      f.svg.append(hover);
      const nearest = (e) => {
        const r = f.svg.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
        let best = 0, bestD = Infinity;
        dyads.forEach((dy, i) => { const dd = (x(dy.slope) - px) ** 2 + ((yOf(i) - py) * 0.5) ** 2; if (dd < bestD) { bestD = dd; best = i; } });
        return best;
      };
      f.svg.addEventListener("pointermove", (e) => {
        const i = nearest(e);
        hover.setAttribute("cx", x(dyads[i].slope)); hover.setAttribute("cy", yOf(i)); hover.setAttribute("visibility", "visible");
        WB.tip.show(e, WB.tipText(`${dyads[i].id}: slope ${num(dyads[i].slope)}`, "Click to show this dyad"));
      });
      f.svg.addEventListener("pointerleave", () => { hover.setAttribute("visibility", "hidden"); WB.tip.hide(); });
      f.svg.addEventListener("click", (e) => { stop(); select(nearest(e)); });
      Object.entries({
        tabindex: 0, role: "slider", class: "wb-svg dt-strip-svg", "aria-label": "Dyads ordered by their own least-squares slope",
        "aria-valuemin": 1, "aria-valuemax": n, "aria-valuenow": rankOf.get(index) + 1, "aria-valuetext": `${cur.id}, slope ${num(cur.slope)}`,
      }).forEach(([k, v]) => f.svg.setAttribute(k, v));
      f.svg.addEventListener("keydown", (e) => {
        const r = rankOf.get(index);
        const to = { ArrowRight: r + 1, ArrowUp: r + 1, ArrowLeft: r - 1, ArrowDown: r - 1, Home: 0, End: n - 1 }[e.key];
        if (to == null) return;
        e.preventDefault();
        stop();
        select(byRank[clamp(to, 0, n - 1)]);
      });
      return h("div", { class: "dt-strip" },
        h("p", { class: "dt-strip-head" }, `All ${int(n)} dyads. These slopes have a standard deviation of ${num(slopeSd)}; the planning standard deviation of true slopes is ${num(trueSd)}.`),
        f.svg);
    }

    function draw(width) {
      hotMarks.clear();
      const d = dyads[index], wide = width >= 640, gap = 20;
      const scatterW = wide ? Math.min(380, Math.round(width * 0.38)) : width;
      const seriesW = wide ? width - scatterW - gap : width;
      const panelH = wide ? 300 : 236;
      const node = h("div", { class: "dt-grid" + (wide ? " dt-wide" : "") },
        seriesPanel(seriesW, panelH, d), scatterPanel(scatterW, wide ? panelH : Math.min(width, 320), d), stripPanel(width));
      if (hot != null) setHot(hot);
      return node;
    }

    const readout = h("p", { class: "dt-readout", "aria-live": "polite" });
    const sayDyad = () => { const d = dyads[index]; readout.textContent = `Dyad ${d.id}, ${index + 1} of ${int(n)}: its own least-squares slope is ${num(d.slope)}.`; };
    const body = h("div", { class: "plot" });
    const handle = WB.mount(body, draw);
    function select(i) {
      const refocus = document.activeElement && document.activeElement.matches(".dt-strip-svg") && body.contains(document.activeElement);
      index = (i + n) % n;
      hot = null;
      handle.redraw();
      if (refocus) body.querySelector(".dt-strip-svg").focus();
      sayDyad();
      if (el.refreshTable) el.refreshTable();
      if (opts.onSelect) opts.onSelect(dyads[index].id);
    }
    const play = h("button", { class: "btn", type: "button", "aria-pressed": "false", onclick: () => (timer ? stop() : begin()) }, "Play");
    function begin() {
      play.setAttribute("aria-pressed", "true");
      play.textContent = "Pause";
      timer = setInterval(() => (el.isConnected ? select(index + 1) : stop()), 2000);
    }
    function stop() {
      if (!timer) return;
      clearInterval(timer);
      timer = null;
      play.setAttribute("aria-pressed", "false");
      play.textContent = "Play";
    }
    const controls = h("div", { class: "dt-controls" },
      h("button", { class: "btn", type: "button", onclick: () => { stop(); select(index - 1); } }, "Previous dyad"),
      h("button", { class: "btn", type: "button", onclick: () => { stop(); select(index + 1); } }, "Next dyad"),
      play, readout);
    sayDyad();

    const minutes = minutesOf(T, ES);
    const el = WB.figure({
      id: "dyad-trace",
      basis: "example",
      title: `Each dyad's synchrony score rests on ${T} pairs of numbers from ${minutesWords(minutes)} of recording`,
      deck: `One synthetic cohort of ${int(n)} dyads, generated by this project's simulator in the format of the analysis command; no real family. ` +
        `Left, one dyad's RSA in ${ES}-second epochs; right, the same ${T} epochs as pairs, with this dyad's own least-squares slope. ` +
        "Below, that slope for every dyad in the cohort.",
      controls,
      body,
      legend: WB.legend([
        { label: "Mother", color: "var(--series-7)", shape: "dot" },
        { label: "Infant", color: "var(--series-3)", shape: "square" },
        { label: "This dyad's own least-squares slope", color: "var(--text-primary)", shape: "line" },
        { label: "Planning spread of true slopes, mean ± 1 SD", color: "var(--dt-band)", shape: "rect" },
      ]),
      note: `The band is an assumption, not an estimate from this cohort: the published average slope of ${num(trueMean)} and a standard deviation of ${num(trueSd)}, ` +
        `one of ${readings} readings of the published tables. The slope here is a plain least-squares fit of the ${T} pairs; the analyses in this project also remove each dyad's time trend.`,
      table: () => {
        const d = dyads[index];
        return {
          caption: `Dyad ${d.id}. Its own least-squares slope is ${num(d.slope)}.`,
          columns: ["Epoch", "Time", { label: "Mother RSA", num: true }, { label: "Infant RSA", num: true }],
          rows: d.pairs.map((q) => [String(q.epoch), epochSpan(q.epoch), num(q.mother), num(q.infant)]),
        };
      },
    });
    return el;
  });

  // ======================================================= reliability-cloud
  // opts: { minutes, epochSeconds, syncSd, motherSd, infantSd, controls: true, onMinutes(minutes) }
  const CLOUD_SEED = 20240604;
  const CLOUD_MAX_MINUTES = 80, CLOUD_MIN_MINUTES = 1.5;
  function standardize(xs) {
    const m = mean(xs), sd = Math.sqrt(mean(xs.map((v) => (v - m) ** 2)));
    return xs.map((v) => (v - m) / sd);
  }
  // Fixed standard normal draws for the illustrative dyads: u places each true slope, z its measurement error. z is made
  // exactly uncorrelated with u in the sample, so the cloud's squared correlation is the formula's reliability itself.
  let cloudDraws = null;
  function draws() {
    if (cloudDraws) return cloudDraws;
    const g = WB.rng(CLOUD_SEED), n = PUB.n_dyads;
    const u = standardize(Array.from({ length: n }, g.normal));
    const raw = Array.from({ length: n }, g.normal);
    const k = raw.reduce((a, v, i) => a + v * u[i], 0) / u.reduce((a, v) => a + v * v, 0);
    cloudDraws = { u, z: standardize(raw.map((v, i) => v - k * u[i])) };
    return cloudDraws;
  }
  // The measurement error SD that gives a squared correlation of rel between true slope and score.
  const errorSd = (syncSd, rel) => (rel > 0 ? syncSd * Math.sqrt((1 - rel) / rel) : Infinity);
  const simulatedByEpochs = () => {
    const by = new Map();
    for (const c of DATA.grid.cells) by.set(c.n_epochs, [...(by.get(c.n_epochs) || []), c.simulated_reliability]);
    return [...by].map(([epochs, vals]) => ({ epochs, mean: mean(vals), cells: vals.length })).sort((a, b) => a.epochs - b.epochs);
  };

  WB.register("reliability-cloud", (opts) => {
    const p = { minutes: opts.minutes != null ? opts.minutes : designMinutes(PUB), ...inputs(opts) };
    const { u, z } = draws();
    const center = PUBLISHED.sync_fixed, sims = simulatedByEpochs();
    const pubMinutes = designMinutes(PUB), proMinutes = designMinutes(PRO);
    let curveCache = { key: null, pts: [] }, frameCache = { key: null, half: 0 };

    // The cloud's frame depends on the inputs and never on the recording length, so dragging the slider moves the dots
    // and not the axes. It holds every score at the slider's shortest length, or at the published number of epochs when
    // the shortest length is too few epochs for a score; dots that still leave it are marked at its edge.
    function cloudHalf() {
      const key = inputsKey(p);
      if (frameCache.key !== key) {
        const shortest = reliabilityAt(p, CLOUD_MIN_MINUTES);
        const sigma = errorSd(p.syncSd, shortest > 0 ? shortest : C.scoreReliability(PUB.n_epochs, p.syncSd, p.motherSd, p.infantSd));
        const far = Math.max(...u.map((v, i) => Math.abs(p.syncSd * v + sigma * z[i])));
        frameCache = { key, half: Number.isFinite(far) ? Math.ceil(far * 1.04 * 20) / 20 : 1 };
      }
      return frameCache.half;
    }
    function curve() {
      const key = inputsKey(p);
      if (curveCache.key !== key) {
        const pts = [];
        for (let m = 0; m <= CLOUD_MAX_MINUTES + 1e-9; m += 0.25) pts.push([m, reliabilityAt(p, m)]);
        curveCache = { key, pts };
      }
      return curveCache.pts;
    }
    const fifty = () => C.epochsForReliability(0.5, p.syncSd, p.motherSd, p.infantSd);
    const eighty = () => C.epochsForReliability(0.8, p.syncSd, p.motherSd, p.infantSd);

    function cloudPanel(width, height, rel) {
      const f = WB.plot(width, height, { l: 46, r: 16, t: 30, b: 46 });
      const half = cloudHalf(), pw = f.x1 - f.x0, ph = f.y0 - f.y1, ppu = Math.min(pw, ph) / (2 * half);
      const xh = pw / 2 / ppu, yh = ph / 2 / ppu;
      const x = WB.scale.linear(center - xh, center + xh, f.x0, f.x1), y = WB.scale.linear(center - yh, center + yh, f.y0, f.y1);
      const tickN = (px) => Math.max(3, Math.round(px / 80));
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: WB.ticks(center - yh, center + yh, tickN(ph)), format: (v) => num(v, 1), label: "Score", labelX: 4 });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: WB.ticks(center - xh, center + xh, tickN(pw)), format: (v) => num(v, 1), label: "True slope (same units on both axes)" });
      const reach = Math.min(xh, yh);
      f.svg.append(s("g", { class: "ref-line" }, s("line", { x1: x(center - reach), y1: y(center - reach), x2: x(center + reach), y2: y(center + reach) })));
      const sigma = errorSd(p.syncSd, rel);
      const dots = s("g", { class: "rc-dots" });
      let beyond = 0;
      const pts = [];
      if (Number.isFinite(sigma)) {
        u.forEach((v, i) => {
          const t = center + p.syncSd * v, score = t + sigma * z[i], cx = x(t);
          if (Math.abs(score - center) <= yh) {
            dots.append(s("circle", { class: "rc-dot", cx, cy: y(score), r: 3.5 }));
            pts.push({ cx, cy: y(score), t, score });
          } else {
            beyond += 1;
            const up = score > center, edge = up ? f.y1 : f.y0, dir = up ? 1 : -1;
            dots.append(s("path", { class: "rc-beyond", d: `M${cx - 4} ${edge + dir * 6}L${cx + 4} ${edge + dir * 6}L${cx} ${edge}Z` }));
          }
        });
      }
      f.svg.append(dots);
      // The diagonal is named at the first point along it where the label clears every dot, on either side of the line.
      // Where no such point exists the legend alone names it.
      const idLabel = "score = true slope", dotBoxes = pts.map((q) => markBox(q.cx, q.cy, 4));
      const onDiagonal = (t) => [x(center + t * reach), y(center + t * reach)];
      const idText = [0.6, 0.4, 0.8, 0.2, -0.2, -0.4, -0.6].reduce((got, t) => got || placeLabel(idLabel, ...onDiagonal(t), dotBoxes, f, ["below-right", "above-left"], 6, true), null);
      if (idText) f.svg.append(idText);
      if (!Number.isFinite(sigma)) {
        f.svg.append(s("text", { class: "strong halo", x: (f.x0 + f.x1) / 2, y: (f.y0 + f.y1) / 2, "text-anchor": "middle" }, "Too few epochs for a score"));
      }
      const hover = s("circle", { class: "dt-hover", r: 7, visibility: "hidden" });
      f.svg.append(hover);
      f.svg.addEventListener("pointermove", (e) => {
        if (!pts.length) return;
        const r = f.svg.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
        const q = pts.reduce((a, b) => ((b.cx - px) ** 2 + (b.cy - py) ** 2 < (a.cx - px) ** 2 + (a.cy - py) ** 2 ? b : a));
        hover.setAttribute("cx", q.cx); hover.setAttribute("cy", q.cy); hover.setAttribute("visibility", "visible");
        WB.tip.show(e, WB.tipText(`Score ${num(q.score)}`, `True slope ${num(q.t)}`, "An illustrative dyad, not data"));
      });
      f.svg.addEventListener("pointerleave", () => { hover.setAttribute("visibility", "hidden"); WB.tip.hide(); });
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", `${int(u.length)} illustrative dyads, score against true slope, drawn at a reliability of ${rel.toFixed(2)}.`);
      return { svg: f.svg, beyond };
    }

    function curvePanel(width, height, rel) {
      const f = WB.plot(width, height, { l: 46, r: 18, t: 30, b: 46 });
      const x = WB.scale.linear(0, CLOUD_MAX_MINUTES, f.x0, f.x1), y = WB.scale.linear(0, 1, f.y0, f.y1);
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: [0, 0.2, 0.4, 0.6, 0.8, 1], format: (v) => v.toFixed(1), label: "Reliability of one dyad's score", labelX: 4 });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: width < 420 ? [0, 20, 40, 60, 80] : [0, 10, 20, 30, 40, 50, 60, 70, 80], format: String, label: `Minutes of usable recording, ${p.epochSeconds}-second epochs` });
      const need = [[0.5, fifty()], [0.8, eighty()]];
      need.forEach(([level, epochs]) => {
        const m = epochs == null ? null : minutesOf(epochs, p.epochSeconds);
        const label = m == null ? `${level.toFixed(1)} is out of reach` : m > CLOUD_MAX_MINUTES ? `${level.toFixed(1)} needs more than ${CLOUD_MAX_MINUTES} min` : `${level.toFixed(1)} needs ${fmtMin(m)}`;
        WB.refLine(f.svg, { y, at: level, from: f.x0, to: f.x1, label, anchor: level < 0.8 ? "end" : "start" });
        if (m != null && m <= CLOUD_MAX_MINUTES) f.svg.append(s("line", { class: "rc-drop", x1: x(m), x2: x(m), y1: y(level), y2: f.y0 }));
      });
      const taken = [];
      const range = p.epochSeconds === PUB.epoch_seconds ? DERIVED.reliability_range : null;
      if (range) {
        const [lo, hi] = range, bx = x(pubMinutes);
        f.svg.append(WB.tip.bind(s("rect", { class: "rc-range", x: bx - 5, y: y(hi), width: 10, height: y(lo) - y(hi), rx: 2 }),
          () => WB.tipText(`${lo.toFixed(2)} to ${hi.toFixed(2)}`, `Range across readings of the published tables, at ${fmtMin(pubMinutes)}`), { focusable: false }));
        taken.push(markBox(bx, (y(lo) + y(hi)) / 2, Math.max(6, (y(lo) - y(hi)) / 2)));
      }
      const curvePts = curve().filter(([m]) => m > 0).map(([m, r]) => [x(m), y(r)]);
      f.svg.append(s("path", { class: "series-line", d: "M" + curvePts.map((q) => `${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join("L"), stroke: "var(--series-1)" }));
      taken.push(...lineBoxes(curvePts, 1));
      const showSims = usesPlanning(p);
      if (showSims) {
        for (const sim of sims) {
          const m = minutesOf(sim.epochs, p.epochSeconds);
          if (m > CLOUD_MAX_MINUTES) continue;
          const dot = s("circle", { class: "ring-dot", cx: x(m), cy: y(sim.mean), r: 5 });
          taken.push(markBox(x(m), y(sim.mean), 6));
          WB.tip.bind(dot, () => WB.tipText(`Simulated ${sim.mean.toFixed(2)}`, `${int(sim.epochs)} epochs, ${fmtMin(m)}`, `Formula ${reliabilityAt(p, m).toFixed(2)}`, `Mean over ${sim.cells} design-grid cells`), { focusable: false });
          f.svg.append(dot);
        }
      }
      const cm = clamp(p.minutes, 0, CLOUD_MAX_MINUTES), cx = x(cm), cy = y(rel);
      f.svg.append(s("circle", { class: "end-dot", cx, cy, r: 5.5, fill: "var(--series-1)" }));
      taken.push(markBox(cx, cy, 6));
      f.svg.append(placeLabel(`${fmtMin(p.minutes)}: ${rel.toFixed(2)}`, cx, cy, taken, f, ["below-right", "right", "above-left", "left", "below", "above"], 12));
      if (range) {
        const rangeLabel = placeLabel(`${range[0].toFixed(2)} to ${range[1].toFixed(2)}`, x(pubMinutes), y(range[0]) - 2, taken, f, ["right", "below-right"], 10, true);
        if (rangeLabel) f.svg.append(rangeLabel);
      }
      const cursor = s("line", { class: "cursor", y1: f.y0, y2: f.y1, visibility: "hidden" });
      const hit = s("rect", { x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1, fill: "transparent", class: "rc-hit" });
      const minutesAt = (e) => clamp(snap(x.invert(e.clientX - f.svg.getBoundingClientRect().left), 0.5), CLOUD_MIN_MINUTES, CLOUD_MAX_MINUTES);
      hit.addEventListener("pointermove", (e) => {
        const m = minutesAt(e);
        cursor.setAttribute("x1", x(m)); cursor.setAttribute("x2", x(m)); cursor.setAttribute("visibility", "visible");
        WB.tip.show(e, WB.tipText(`Reliability ${reliabilityAt(p, m).toFixed(2)}`, `${fmtMin(m)}, ${int(epochsOf(m, p.epochSeconds))} epochs`, "Click to set the recording length"));
      });
      hit.addEventListener("pointerleave", () => { cursor.setAttribute("visibility", "hidden"); WB.tip.hide(); });
      hit.addEventListener("click", (e) => setMinutes(minutesAt(e), true));
      f.svg.prepend(hit);
      f.svg.append(cursor);
      f.svg.setAttribute("role", "img");
      f.svg.setAttribute("aria-label", "Reliability against minutes of usable recording. The table view lists the values.");
      return f.svg;
    }

    const big = h("span", { class: "rc-big" }), bigNote = h("span", { class: "rc-big-note" }), beyondNote = h("span", { class: "rc-beyond-note" });
    function draw(width) {
      const rel = reliabilityAt(p, p.minutes), wide = width >= 720, gap = 24;
      const cloudW = wide ? Math.round((width - gap) * 0.47) : width;
      const curveW = wide ? width - cloudW - gap : width;
      const height = wide ? 380 : Math.min(340, Math.max(280, width));
      const cloud = cloudPanel(cloudW, height, rel);
      big.textContent = rel.toFixed(2);
      bigNote.textContent = `reliability at ${fmtMin(p.minutes)}, ${int(epochsOf(p.minutes, p.epochSeconds))} epochs of ${p.epochSeconds} seconds`;
      beyondNote.textContent = cloud.beyond ? `${int(cloud.beyond)} of ${int(u.length)} scores fall beyond the frame and are marked at its edge.` : "";
      return h("div", { class: "rc-grid" + (wide ? " rc-wide" : "") }, cloud.svg, curvePanel(curveW, wide ? height : 260, rel));
    }

    const body = h("div", {}, h("p", { class: "rc-readout", "aria-live": "polite" }, big, bigNote, beyondNote));
    const plotEl = h("div", { class: "plot" });
    body.append(plotEl);
    const handle = WB.mount(plotEl, draw);

    const slider = WB.slider({ label: "Usable recording per dyad", min: CLOUD_MIN_MINUTES, max: CLOUD_MAX_MINUTES, step: 0.5, value: p.minutes, format: fmtMin, onInput: (v) => setMinutes(v, true) });
    const presets = [["Published design", pubMinutes], ["Proposed design", proMinutes]].map(([name, m]) =>
      h("button", { class: "btn", type: "button", "data-minutes": m, onclick: () => setMinutes(m, true) }, `${name}, ${fmtMin(m)}`));
    const syncControls = () => {
      slider.set(p.minutes);
      presets.forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.minutes) === p.minutes)));
    };
    function setMinutes(m, fromReader) {
      p.minutes = m;
      syncControls();
      handle.redraw();
      if (el.refreshTable) el.refreshTable();
      if (fromReader && opts.onMinutes) opts.onMinutes(m);
    }
    syncControls();

    const legendHolder = h("div", {});
    const legendItems = () => WB.legend([
      { label: "Formula", color: "var(--series-1)", shape: "line" },
      usesPlanning(p) ? { label: "Simulated, mean of the design-grid cells", color: "var(--text-primary)", shape: "ring" } : null,
      p.epochSeconds === PUB.epoch_seconds ? { label: `Range across readings of the published tables at ${fmtMin(pubMinutes)}, ${DERIVED.reliability_range.map((v) => v.toFixed(2)).join(" to ")}`, color: "var(--rc-range)", shape: "rect" } : null,
      { label: "Score equals true slope", color: "var(--text-secondary)", shape: "dash" },
    ]);
    legendHolder.append(legendItems());
    const rs = DERIVED.reliability_score;
    const el = WB.figure({
      id: "reliability-cloud",
      basis: "illustration",
      title: `What a reliability of ${rs.toFixed(2)} looks like: on the planning estimate, about ${pct(1 - rs)} of the variance between dyads' ${PUB.n_epochs}-epoch scores is sampling noise`,
      deck: `Left, ${int(u.length)} illustrative dyads drawn in the browser: true slope across, score up. Their scores correlate with their true slopes exactly as the formula's reliability says, ` +
        "so as the recording gets longer the same dyads close in on the diagonal. Right, the formula's reliability by minutes of usable recording.",
      controls: opts.controls === false ? null : h("div", { class: "rc-controls" }, slider, h("div", { class: "rc-presets" }, presets)),
      body,
      legend: legendHolder,
      note: h("span", {}, "The cloud is drawn from the planning formula and is not data. The formula assumes independent epochs; autocorrelated RSA carries less information per minute than this assumes. " +
        "The paper does not report this reliability; it is a planning estimate from the published tables. ", WB.cite("C-AUD-03")),
      table: () => {
        const lengths = [CLOUD_MIN_MINUTES, pubMinutes, proMinutes, CLOUD_MAX_MINUTES, p.minutes,
          ...[fifty(), eighty()].filter((e) => e != null).map((e) => minutesOf(e, p.epochSeconds)),
          ...sims.map((sim) => minutesOf(sim.epochs, p.epochSeconds))].filter((m) => m >= CLOUD_MIN_MINUTES && m <= CLOUD_MAX_MINUTES);
        const rows = [...new Set(lengths)].sort((a, b) => a - b);
        const showSims = usesPlanning(p);
        return {
          columns: ["Minutes", "Epochs", "Formula", ...(showSims ? ["Simulated"] : [])],
          rows: rows.map((m) => {
            const epochs = epochsOf(m, p.epochSeconds), sim = sims.find((q) => Math.abs(q.epochs - epochs) < 1e-9);
            return [num(m, m % 1 ? 2 : 0), num(epochs, epochs % 1 ? 1 : 0), reliabilityAt(p, m).toFixed(2), ...(showSims ? [sim ? sim.mean.toFixed(2) : "–"] : [])];
          }),
        };
      },
    });
    el.update = (next) => {
      assignKnown(p, next, ["minutes", ...INPUT_KEYS]);
      syncControls();
      legendHolder.replaceChildren(legendItems());
      handle.redraw();
      el.refreshTable();
    };
    return el;
  });

  // ========================================================= power-landscape
  // opts: { effect, attrition, epochSeconds, syncSd, motherSd, infantSd, current: {dyads, minutes} | null, onPick({dyads, minutes}) }
  const DYADS = [100, 1600], MINUTES = [1.5, 60];
  const DYAD_TICKS = [100, 200, 400, 800, 1600], MINUTE_TICKS = [1.5, 3, 5, 10, 20, 30, 60];
  const EDGES = [0.1, 0.2, 0.35, 0.5, 0.65, 0.8];
  const bandOf = (power) => EDGES.filter((e) => power >= e).length;
  const bandColor = (band) => `var(--seq-blue-${band})`;
  // The field runs from near the surface to far from it, so a mark in text ink alone vanishes at one end in each theme.
  // Each mark sits on a copy of itself stroked in the surface colour.
  const haloed = (el) => {
    const halo = el.cloneNode();
    halo.setAttribute("class", el.getAttribute("class") === "pl-cross" ? "pl-halo pl-halo-thin" : "pl-halo");
    return [halo, el];
  };

  WB.register("power-landscape", (opts) => {
    const cells = DATA.grid.cells.filter((c) => c.effect !== 0);
    const signal = WB.scenario("published_signal");
    const p = {
      effect: Math.abs(signal ? signal.target_interaction : cells[0].effect), attrition: PUB.attrition_rate, current: null,
      ...inputs(opts),
    };
    assignKnown(p, opts, ["effect", "attrition", "current"]);
    let cursor = null, layer = null, rowCache = { key: null, rows: [] };
    const gridEffect = cells.length ? Math.abs(cells[0].effect) : null;
    const showGrid = () => usesPlanning(p) && p.attrition === PUB.attrition_rate && Math.abs(p.effect) === gridEffect;
    const rate = (c) => c.methods.calibrated_two_stage.reject;

    const powerAt = (dyads, rel) => (rel > 0 ? C.power(p.effect, C.interactionSe(dyads * (1 - p.attrition), rel, R2)) : NaN);
    // Dyads enrolled for a target power at a reliability, as the calculator counts them: dyads with the outcome rounded
    // up, then divided by the share kept and rounded up again.
    const enrolledFor = (rel, target) => (rel > 0 && p.effect !== 0 ? Math.ceil(C.nForPower(p.effect, rel, target, 0.05, R2) / (1 - p.attrition)) : Infinity);
    // Power depends on dyads and reliability only through their product, so each band edge is one product.
    function edgeProducts() {
      const at = (prod) => C.power(p.effect, Math.sqrt((1 - R2) / prod));
      return EDGES.map((target) => {
        let lo = 1e-6, hi = 1e9;
        if (at(hi) < target) return Infinity;
        for (let i = 0; i < 90; i++) { const mid = Math.sqrt(lo * hi); if (at(mid) >= target) hi = mid; else lo = mid; }
        return hi;
      });
    }
    function rowsFor(f, y) {
      const key = `${inputsKey(p)}|${f.y1}|${f.y0}`;
      if (rowCache.key !== key) {
        const rows = [];
        for (let py = Math.floor(f.y1); py < Math.ceil(f.y0); py++) {
          const m = y.invert(py + 0.5);
          rows.push({ py, minutes: m, rel: reliabilityAt(p, m) });
        }
        rowCache = { key, rows };
      }
      return rowCache.rows;
    }
    const describe = (dyads, minutes) => {
      const rel = reliabilityAt(p, minutes), pw = powerAt(dyads, rel), need = enrolledFor(rel, 0.8);
      return { dyads, minutes, rel, pw, need, epochs: epochsOf(minutes, p.epochSeconds) };
    };
    const needText = (need) => (Number.isFinite(need) ? `${int(need)} dyads` : "no number of dyads");

    function draw(width) {
      const narrow = width < 560;
      const height = Math.round(clamp(width * 0.56, 300, 470));
      const f = WB.plot(width, height, { l: 46, r: narrow ? 14 : 22, t: 26, b: 46 });
      const x = logScale(DYADS[0], DYADS[1], f.x0, f.x1), y = logScale(MINUTES[0], MINUTES[1], f.y0, f.y1);
      const { el: cv, ctx } = WB.canvas(width, height);
      cv.className = "pl-field";
      const products = edgeProducts(), colors = Array.from({ length: EDGES.length + 1 }, (_, i) => WB.ramp("blue", i / EDGES.length));
      const rows = rowsFor(f, y), share = 1 - p.attrition;
      for (const row of rows) {
        let left = f.x0;
        for (let band = 0; band <= EDGES.length; band++) {
          const edgeDyads = band < EDGES.length && row.rel > 0 ? products[band] / row.rel / share : Infinity;
          const right = band < EDGES.length ? clamp(Number.isFinite(edgeDyads) ? x(edgeDyads) : Infinity, f.x0, f.x1) : f.x1;
          if (right > left) { ctx.fillStyle = colors[band]; ctx.fillRect(left, row.py, right - left, 1); }
          left = Math.max(left, right);
        }
      }
      f.svg.classList.add("pl-overlay");
      WB.axis.y(f.svg, y, { x: f.x0, right: f.x1, ticks: MINUTE_TICKS, format: (v) => String(v), grid: false, label: "Minutes of usable recording per dyad, log scale", labelX: 4 });
      WB.axis.x(f.svg, x, { y: f.y0, ticks: DYAD_TICKS, format: (v) => int(v), label: narrow ? "Dyads enrolled, log scale" : `Dyads enrolled, ${pct(p.attrition)} lost before the outcome, log scale` });
      const taken = [], isoLines = [];
      for (const [target, name] of [[0.5, pct(0.5)], [0.8, narrow ? pct(0.8) : `${pct(0.8)} power`]]) {
        // Whole dyads make a staircase where one dyad spans pixels; the line runs through the middle row of each step.
        const steps = [];
        for (const row of rows) {
          const d = enrolledFor(row.rel, target);
          if (!Number.isFinite(d) || d < DYADS[0] || d > DYADS[1]) continue;
          const last = steps[steps.length - 1];
          if (last && last.d === d) last.rows.push(row.py + 0.5); else steps.push({ d, rows: [row.py + 0.5] });
        }
        const pts = steps.map((st) => [x(st.d), st.rows[Math.floor(st.rows.length / 2)]]);
        if (pts.length < 2) continue;
        const path = "M" + pts.map((q) => `${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join("L");
        f.svg.append(s("path", { class: "pl-iso-halo", d: path }), s("path", { class: "pl-iso", d: path }));
        isoLines.push({ name, pts });
      }
      for (const line of isoLines) taken.push(...lineBoxes(line.pts));
      // Each line is named beside its top end, or failing that a little further down the line, where the label is clear.
      for (const { name, pts } of isoLines) {
        const anchors = [0, 0.15, 0.3, 0.45].map((t, i) => { const [ax, ay] = pts[Math.round(t * (pts.length - 1))]; return [ax, i === 0 ? ay + 9 : ay]; });
        const label = anchors.reduce((got, [ax, ay]) => got || placeLabel(name, ax, ay, taken, f, ["left", "right"], 6, true), null);
        f.svg.append(label || placeLabel(name, anchors[0][0], anchors[0][1], taken, f, ["left", "right"], 6));
      }
      const markers = [];
      if (showGrid()) {
        for (const c of cells) {
          const cx = x(c.n_dyads), cy = y(minutesOf(c.n_epochs, PUB.epoch_seconds));
          f.svg.append(...haloed(s("circle", { class: "pl-cell", cx, cy, r: 5.5, fill: bandColor(bandOf(rate(c).rate)) })));
          taken.push(markBox(cx, cy, 8));
          markers.push({ cx, cy, at: { dyads: c.n_dyads, minutes: minutesOf(c.n_epochs, PUB.epoch_seconds) }, tip: () => WB.tipText(`Simulated ${pct(rate(c).rate, 1)} ± ${pct(2 * rate(c).mc_se, 1)}`, `Formula ${pct(c.analytic_power, 1)}`,
            `${int(c.n_dyads)} dyads, ${fmtMin(minutesOf(c.n_epochs, PUB.epoch_seconds))}, ${int(c.n_epochs)} epochs`, `${int(c.replicates)} synthetic cohorts, mean structure only`) });
        }
      }
      const designs = [[PUB, "Published design", "Published"], [PRO, "Proposed design", "Proposed"]].map(([d, name, short]) => {
        const cx = x(d.n_dyads), cy = y(designMinutes(d));
        f.svg.append(...haloed(s("rect", { class: "pl-design", x: cx - 9, y: cy - 9, width: 18, height: 18, rx: 2 })));
        taken.push(markBox(cx, cy, 10));
        const own = C.power(p.effect, C.interactionSe(d.n_dyads * (1 - d.attrition_rate), reliabilityAt(p, designMinutes(d)), R2));
        markers.push({ cx, cy, at: { dyads: d.n_dyads, minutes: designMinutes(d) }, tip: () => WB.tipText(`${name}: ${pct(own)} power`, `${int(d.n_dyads)} dyads, ${fmtMin(designMinutes(d))}, ${pct(d.attrition_rate)} lost before the outcome`) });
        return { label: narrow ? short : name, cx, cy };
      });
      const around = ["right", "above-right", "below-right", "left", "above-left", "below-left", "above", "below"];
      for (const d of designs) f.svg.append(placeLabel(d.label, d.cx, d.cy, taken, f, around, 13));
      if (p.current && p.current.dyads >= DYADS[0] && p.current.dyads <= DYADS[1] && p.current.minutes >= MINUTES[0] && p.current.minutes <= MINUTES[1]) {
        const cx = x(p.current.dyads), cy = y(p.current.minutes);
        f.svg.append(...haloed(s("line", { class: "pl-cross", x1: f.x0, x2: f.x1, y1: cy, y2: cy })), ...haloed(s("line", { class: "pl-cross", x1: cx, x2: cx, y1: f.y1, y2: f.y0 })),
          ...haloed(s("circle", { class: "pl-current", cx, cy, r: 7 })));
        taken.push(markBox(cx, cy, 9));
        f.svg.append(placeLabel(narrow ? "Selected" : "Selected design", cx, cy, taken, f, ["right", "above-right", "below-right", "left", "above-left", "below-left", "above", "below"], 12));
      }
      const ring = s("g", { visibility: "hidden" }, haloed(s("circle", { class: "pl-cursor", r: 7 })));
      const hit = s("rect", { x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1, fill: "transparent", class: "pl-hit" });
      const pick = (e) => {
        const r = f.svg.getBoundingClientRect();
        return { dyads: clamp(snap(x.invert(e.clientX - r.left), 10), DYADS[0], DYADS[1]), minutes: clamp(snap(y.invert(e.clientY - r.top), 0.5), MINUTES[0], MINUTES[1]) };
      };
      // Near a marker the cursor takes that design's own values, so the tooltip and a click both describe it.
      const nearMarker = (e) => {
        const r = f.svg.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
        return markers.find((m) => (m.cx - px) ** 2 + (m.cy - py) ** 2 <= 144);
      };
      hit.addEventListener("pointermove", (e) => {
        const near = nearMarker(e);
        cursor = near ? { ...near.at } : pick(e);
        paintCursor(near ? near.tip() : null, e);
      });
      hit.addEventListener("pointerleave", () => { ring.setAttribute("visibility", "hidden"); WB.tip.hide(); });
      hit.addEventListener("click", (e) => { const near = nearMarker(e); choose(near ? { ...near.at } : pick(e)); });
      f.svg.prepend(hit);
      f.svg.append(ring);
      f.svg.setAttribute("aria-hidden", "true");
      layer = { x, y, ring, svg: f.svg };
      return h("div", { class: "pl-wrap", style: `width:${width}px;height:${height}px` }, cv, f.svg);
    }

    const readout = h("p", { class: "pl-readout", "aria-live": "polite" }, "Hover the map, or focus it and use the arrow keys, to read a design. Click or press Enter to pick it.");
    function paintCursor(extra, evt) {
      if (!layer || !cursor) return;
      const cx = layer.x(cursor.dyads), cy = layer.y(cursor.minutes), info = describe(cursor.dyads, cursor.minutes);
      layer.ring.setAttribute("transform", `translate(${cx} ${cy})`); layer.ring.setAttribute("visibility", "visible");
      const lines = [`${int(info.dyads)} dyads enrolled, ${fmtMin(info.minutes)}, ${int(info.epochs)} epochs`, `Reliability ${info.rel.toFixed(2)}`,
        `80% power needs ${needText(info.need)} at this length`];
      const r = layer.svg.getBoundingClientRect();
      WB.tip.show(evt && evt.clientX != null ? evt : { clientX: r.left + cx, clientY: r.top + cy },
        extra ? [extra, h("hr", { class: "pl-tip-rule" }), WB.tipText(`Map: ${pct(info.pw)} power`, ...lines)] : WB.tipText(`Power ${pct(info.pw)}`, ...lines));
      readout.textContent = `${int(info.dyads)} dyads, ${fmtMin(info.minutes)}: reliability ${info.rel.toFixed(2)}, power ${pct(info.pw)}. 80% power needs ${needText(info.need)} at this length.`;
    }
    function choose(at) {
      p.current = at;
      handle.redraw();
      paintCursor(null);
      if (opts.onPick) opts.onPick({ dyads: at.dyads, minutes: at.minutes });
    }

    const body = h("div", { class: "plot pl-map", tabindex: 0, role: "group", "aria-roledescription": "power map",
      "aria-label": "Power by dyads enrolled and minutes of recording. Arrow keys move the cursor, Shift moves further, Enter picks the design." });
    const handle = WB.mount(body, draw);
    body.addEventListener("focus", () => {
      if (!body.matches(":focus-visible")) return;
      if (!cursor) cursor = p.current ? { ...p.current } : { dyads: PUB.n_dyads, minutes: designMinutes(PUB) };
      paintCursor(null);
    });
    body.addEventListener("blur", () => { if (layer) layer.ring.setAttribute("visibility", "hidden"); WB.tip.hide(); });
    body.addEventListener("keydown", (e) => {
      if (!cursor) return;
      const big = e.shiftKey ? 10 : 1;
      const move = { ArrowRight: [10, 0], ArrowLeft: [-10, 0], ArrowUp: [0, 0.5], ArrowDown: [0, -0.5] }[e.key];
      if (move) {
        e.preventDefault();
        cursor = { dyads: clamp(cursor.dyads + move[0] * big, DYADS[0], DYADS[1]), minutes: clamp(cursor.minutes + move[1] * big, MINUTES[0], MINUTES[1]) };
        paintCursor(null);
      } else if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        choose({ ...cursor });
      }
    });

    const SEG = 34, bands = EDGES.length + 1;
    const scale = h("div", { class: "pl-scale" }, h("span", { class: "pl-scale-name" }, "Power"),
      s("svg", { class: "pl-scale-bar", width: bands * SEG, height: 28, viewBox: `0 0 ${bands * SEG} 28`, role: "img", "aria-label": `Power bands with edges at ${EDGES.map((e) => pct(e)).join(", ")}` },
        Array.from({ length: bands }, (_, i) => s("rect", { x: i * SEG + 1, y: 0, width: SEG - 2, height: 10, rx: 2, fill: bandColor(i) })),
        EDGES.map((e, i) => s("text", { x: (i + 1) * SEG, y: 24, "text-anchor": "middle" }, pct(e)))));
    // The kit's swatches have no hollow square, the design marker's shape.
    const designKey = h("li", {}, s("svg", { class: "swatch", viewBox: "0 0 14 14", width: 14, height: 14, "aria-hidden": "true" },
      s("rect", { x: 2, y: 2, width: 10, height: 10, rx: 1.5, fill: "none", stroke: "currentColor", "stroke-width": 1.6 })), h("span", {}, "Published and proposed designs"));
    const legendHolder = h("div", { class: "pl-legend" });
    function drawLegend() {
      const keys = WB.legend([
        { label: "50% and 80% power", color: "var(--text-primary)", shape: "line" },
        showGrid() ? { label: "Simulated power, synthetic cohorts, same bands", color: "var(--text-primary)", shape: "ring" } : null,
        p.current ? { label: "Selected design", color: "var(--text-primary)", shape: "ring" } : null,
      ]);
      keys.append(designKey);
      legendHolder.replaceChildren(scale, keys);
    }
    drawLegend();

    const title = h("span", {}), deck = h("span", {});
    function words() {
      const at = (d) => enrolledFor(reliabilityAt(p, designMinutes(d)), 0.8);
      title.textContent = `80% power takes ${needText(at(PUB))} at ${minutesWords(designMinutes(PUB))} of recording and ${needText(at(PRO))} at ${minutesWords(designMinutes(PRO))}`;
      deck.textContent = `Planning-formula power to detect a true interaction of ${num(-Math.abs(p.effect))} with ${pct(p.attrition)} of dyads lost before the outcome, ` +
        "by dyads enrolled and minutes of usable recording. Both axes are logarithmic.";
    }
    words();
    const reps = cells.length ? cells[0].replicates : 0;
    const el = WB.figure({
      id: "power-landscape",
      basis: "formula",
      title,
      deck,
      body: h("div", {}, body, readout),
      legend: legendHolder,
      note: "Power here is for an estimator that uses the mean structure only. Approximations: independent epochs, an error-free exposure independent of synchrony, a linear outcome, " +
        `an association of ${num(Math.sqrt(R2))} between exposure and outcome, loss to follow-up at random. The standard error is the small-effect form, so for a large interaction measured with low reliability the power shown is too high. ` +
        `The stress test is the check: its synthetic cohorts are the ringed dots, ${int(reps)} a cell, shown when the inputs match theirs. At twelve epochs that analysis's standard error is conservative (results, section 9).`,
      table: () => {
        const sim = showGrid();
        return {
          caption: sim ? null : `Simulated cells use a true interaction of ${num(cells.length ? cells[0].effect : NaN)}, the planning inputs and ${pct(PUB.attrition_rate)} attrition; they are listed when the figure's inputs match.`,
          columns: ["Dyads", "Minutes", "Epochs", "Formula", ...(sim ? ["Simulated", "± 2 MC SE", "Cohorts"] : [])],
          rows: cells.slice().sort((a, b) => a.n_epochs - b.n_epochs || a.n_dyads - b.n_dyads).map((c) => {
            const m = minutesOf(c.n_epochs, PUB.epoch_seconds), pw = powerAt(c.n_dyads, reliabilityAt(p, m));
            return [int(c.n_dyads), num(m, m % 1 ? 1 : 0), int(c.n_epochs), pct(pw, 1), ...(sim ? [pct(rate(c).rate, 1), pct(2 * rate(c).mc_se, 1), int(c.replicates)] : [])];
          }),
        };
      },
    });
    el.update = (next) => {
      assignKnown(p, next, ["effect", "attrition", "current", ...INPUT_KEYS]);
      words();
      drawLegend();
      handle.redraw();
      if (cursor && document.activeElement === body) paintCursor(null);
      el.refreshTable();
    };
    return el;
  });
})();
