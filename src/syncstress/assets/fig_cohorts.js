// What a study design returns when the truth is known. cohort-rain draws every synthetic cohort as one dot;
// retrodesign works out the same significance filter analytically at the published standard error.
(function () {
  "use strict";
  const { DATA, C, h, s, num, pct, int, METHOD } = WB;
  const PUB = DATA.designs.published, PRO = DATA.designs.proposed, DERIVED = DATA.audit.derived;
  const LO = -1.2, HI = 1.2; // the x domain both figures share; cohort estimates beyond it stack at the ends
  const ROW = 16; // one row of labels in the band above a plot
  const AXIS = 46; // room under the baseline for tick labels and the axis title
  const TAU = 2 * Math.PI;

  const minutesOf = (sc) => (sc.params.n_epochs * PUB.epoch_seconds) / 60;
  // The published estimate is drawn only beside cohorts of the published sample size.
  const atPublishedSize = (sc) => sc.params.n_dyads === PUB.n_dyads;
  const minutesText = (m) => num(m, Number.isInteger(m) ? 0 : 1);
  const tickText = (t) => (t === 0 ? "0" : num(t, Number.isInteger(t) ? 0 : 1));
  const tickValues = (span) => (span < 380 ? [-1, 0, 1] : [-1, -0.5, 0, 0.5, 1]);
  const clampX = (v) => Math.max(LO, Math.min(HI, v));

  function designOf(sc) {
    for (const [name, d] of [["the published design", PUB], ["the proposed design", PRO]]) {
      if (sc.params.n_dyads === d.n_dyads && sc.params.n_epochs === d.n_epochs) return name;
    }
    return `${int(sc.params.n_dyads)} dyads with ${minutesText(minutesOf(sc))} minutes of recording`;
  }
  const NOUN = {
    naive_two_stage: "the baseline analysis",
    latent_joint: "the latent model",
    latent_joint_single: "the latent model fitted from one start",
    calibrated_two_stage: "the mean-structure-only analysis",
  };
  const nounOf = (m) => NOUN[m] || METHOD[m].label;
  const capital = (text) => text[0].toUpperCase() + text.slice(1);

  // ------------------------------------------------------------ band labels
  // A label beside x on the preferred side, flipped to the other side rather than leave [0, width], and pushed
  // inside the edge when neither side has room.
  function beside(x, text, side, width, weight = 600) {
    const w = WB.measure(text, 12, weight), gap = 5;
    const fits = (sd) => (sd === "start" ? x + gap + w <= width : x - gap - w >= 0);
    if (!fits(side) && fits(side === "start" ? "end" : "start")) side = side === "start" ? "end" : "start";
    const tx = side === "start" ? Math.min(x + gap, width - w) : Math.max(x - gap, w);
    return { text, weight, anchor: side, tx, x0: side === "start" ? tx : tx - w, x1: side === "start" ? tx + w : tx };
  }
  function centred(x, text, width, weight = 400) {
    const w = WB.measure(text, 12, weight), tx = Math.max(w / 2, Math.min(width - w / 2, x));
    return { text, weight, anchor: "middle", tx, x0: tx - w / 2, x1: tx + w / 2 };
  }
  // A bracket from a to b in one row of the band, named beyond b, else beyond a, else in the row above it.
  function bracket(a, b, text, width) {
    const w = WB.measure(text, 12, 400), out = b < a ? "end" : "start", back = out === "start" ? "end" : "start";
    const room = (x, side) => (side === "start" ? x + 5 + w <= width : x - 5 - w >= 0);
    const lo = Math.min(a, b), hi = Math.max(a, b);
    if (room(b, out) || room(a, back)) {
      const lab = room(b, out) ? beside(b, text, out, width, 400) : beside(a, text, back, width, 400);
      return [{ ...lab, bracket: [a, b], x0: Math.min(lo, lab.x0), x1: Math.max(hi, lab.x1) }];
    }
    const span = { text: null, bracket: [a, b], x0: lo, x1: hi };
    return [span, { ...centred((a + b) / 2, text, width), after: span }];
  }
  // Puts each label in the lowest row of the band where it overlaps no other label and, when it ends a reference
  // line rising from the plot, where that line crosses no label in the rows beneath. Returns the number of rows.
  function placeRows(items) {
    const rows = [];
    const free = (r, a, b) => !(rows[r] || []).some(([p, q]) => a < q + 8 && b > p - 8);
    const lineClear = (it, r) => it.line == null || Array.from({ length: r }, (_, q) => q).every((q) => free(q, it.line - 2, it.line + 2));
    for (const it of items) {
      const first = it.after ? it.after.row + 1 : 0; // a label that must sit above another item
      let r = first;
      while (r <= rows.length && !(free(r, it.x0, it.x1) && lineClear(it, r))) r++;
      if (r > rows.length) for (r = first; !free(r, it.x0, it.x1); r++);
      (rows[r] = rows[r] || []).push([it.x0, it.x1]);
      if (it.line != null) for (let q = 0; q < r; q++) (rows[q] = rows[q] || []).push([it.line - 2, it.line + 2]);
      it.row = r;
    }
    return rows.length;
  }
  // Draws placed labels. bandH is the band's height; row 0 sits just above the plot.
  function drawLabels(svg, items, bandH, base) {
    const textY = (r) => bandH - 6 - r * ROW;
    for (const it of items) {
      const y = textY(it.row);
      const text = it.text == null ? null : s("text", { class: it.weight === 600 ? "strong halo" : "halo", x: it.tx, y, "text-anchor": it.anchor }, it.text);
      if (it.line != null) {
        svg.append(s("g", { class: "ref-line" }, s("line", { x1: it.line, x2: it.line, y1: base, y2: y - 10 }), text));
      } else if (it.bracket) {
        const [a, b] = it.bracket, by = y - 4;
        svg.append(s("path", { class: "cr-bracket", d: `M${a} ${by + 4}V${by}H${b}V${by + 4}` }), ...(text ? [text] : []));
      } else {
        svg.append(text);
      }
    }
  }

  // ------------------------------------------------------------- cohort-rain
  const CLASS = {
    right: "Significant, true direction",
    wrong: "Significant and misleading: wrong sign, or synchrony is inert",
    none: "Not significant",
    failed: "No estimate: improper solution or collapsed variance",
  };
  const COUNTED = { right: "significant in the true direction", wrong: "significant and misleading", none: "not significant" };
  const STACK = { right: 0, wrong: 1, none: 2 }; // order within a bin, from the baseline up
  const FALL = 420; // ms one dot takes to fall
  const SWEEP = 520; // ms between the leftmost and the rightmost dot starting to fall

  // Every cohort of one world under one analysis. Draws hold only the fits that produced an estimate; the rest are
  // the method's `failed` count. The figure refuses to draw if the two disagree with the saved rejection rate.
  function model(sc, method) {
    const d = sc.draws[method], m = sc.methods[method], truth = sc.target_interaction;
    const cohorts = d.estimate.map((est, i) => ({
      est, cls: !d.significant[i] ? "none" : truth !== 0 && Math.sign(est) === Math.sign(truth) ? "right" : "wrong",
    }));
    const counts = { right: 0, wrong: 0, none: 0, failed: m.failed };
    cohorts.forEach((c) => { counts[c.cls] += 1; });
    const significant = counts.right + counts.wrong;
    if (cohorts.length + counts.failed !== sc.replicates || Math.abs(significant / sc.replicates - m.reject.rate) > 1e-9) {
      throw new Error(`${sc.key} ${method}: ${cohorts.length} estimates and ${counts.failed} failures do not make ${sc.replicates} cohorts at the saved rate`);
    }
    return {
      sc, method, m, truth, counts, significant, total: sc.replicates,
      inside: cohorts.filter((c) => c.est >= LO && c.est <= HI),
      lo: cohorts.filter((c) => c.est < LO), hi: cohorts.filter((c) => c.est > HI),
    };
  }
  // Bins are closed on the left; the tolerance keeps an estimate that sits on an edge, such as −0.3, out of the bin
  // below it, where floating-point division would put it.
  const binIndex = (est, width, n) => Math.min(n - 1, Math.floor((est - LO) / width + 1e-9));
  const binOf = (est, L) => binIndex(est, L.binW, L.nb);

  // Horizontal layout shared by every panel: the dot size d, the bins, and the blocks for estimates beyond the
  // domain and for fits with no estimate. d is the largest size at which the tallest stack fits the panel height.
  function fit(width, d, rows, nLo, nHi, nFail) {
    // A block's shape carries no density, so it is kept compact, about two and a half times as tall as wide.
    const cols = (n) => (n ? Math.ceil(n / Math.min(rows, Math.ceil(Math.sqrt(2.5 * n)))) : 0);
    const gap = Math.max(10, 1.5 * d), pileGap = Math.max(24, 3 * d);
    const lo = cols(nLo), hi = cols(nHi), pile = cols(nFail);
    const side = (c, g) => (c ? c * d + g : 0);
    const avail = width - 8 - side(lo, gap) - side(hi, gap) - side(pile, pileGap);
    let nb = Math.floor(avail / d);
    nb -= nb % 2;
    if (nb < 16) return null;
    const x0 = 4 + side(lo, gap) + (avail - nb * d) / 2, x1 = x0 + nb * d;
    return {
      d, rows, nb, x0, x1, binW: (HI - LO) / nb, x: WB.scale.linear(LO, HI, x0, x1),
      lo: lo ? { cols: lo, edge: x0 - gap } : null,
      hi: hi ? { cols: hi, edge: x1 + gap } : null,
      pile: pile ? { cols: pile, edge: x1 + side(hi, gap) + pileGap } : null,
    };
  }
  function tallest(p, L) {
    const n = new Map();
    let top = 0;
    for (const c of p.inside) {
      const i = binOf(c.est, L), v = (n.get(i) || 0) + 1;
      n.set(i, v);
      if (v > top) top = v;
    }
    return top;
  }
  function layout(width, panels) {
    const most = (f) => Math.max(0, ...panels.map(f));
    const nLo = most((p) => p.lo.length), nHi = most((p) => p.hi.length), nFail = most((p) => p.counts.failed);
    // A panel may grow taller before its dots get small: [height limit, smallest acceptable dot] in turn.
    const base = Math.round(Math.max(180, Math.min(330, width * 0.3)));
    let last = null;
    for (const [hmax, dMin] of [[base, 5], [base * 1.5, 4], [base * 2, 3.5], [base * 2, 2.5]]) {
      for (let d = 12; d >= dMin; d -= 0.25) {
        const L = fit(width, d, Math.floor(hmax / d), nLo, nHi, nFail);
        if (!L) continue;
        L.tallest = most((p) => tallest(p, L));
        if (L.tallest <= L.rows) return L;
        last = L;
      }
    }
    if (!last) throw new Error(`the plot is too narrow at ${width} px`);
    last.rows = Math.max(last.rows, last.tallest); // nothing fits: the panel grows rather than the dots shrink further
    return last;
  }

  // One panel's dots, keyboard stops and labels, in pixels. Dots carry their stack row k; y is set once the label
  // band's height is known.
  function place(p, L, width) {
    const { d, x } = L;
    const order = (a, b) => STACK[a.cls] - STACK[b.cls] || a.est - b.est;
    const dots = [], stops = [];
    const bins = new Map();
    for (const c of p.inside) {
      const i = binOf(c.est, L);
      if (!bins.has(i)) bins.set(i, []);
      bins.get(i).push(c);
    }
    let rows = 4;
    for (const i of [...bins.keys()].sort((a, b) => a - b)) {
      const list = bins.get(i).sort(order), cx = L.x0 + (i + 0.5) * d;
      list.forEach((c, k) => dots.push({ ...c, x: cx, k }));
      rows = Math.max(rows, list.length);
      stops.push({ x0: cx - d / 2, x1: cx + d / 2, top: list.length, list, name: `${num(LO + i * L.binW)} to ${num(LO + (i + 1) * L.binW)}` });
    }
    // A block fills row by row from the baseline, growing away from the domain (dir −1 to the left, +1 to the right).
    function block(list, spec, dir, name) {
      if (!spec || !list.length) return null;
      list.forEach((c, k) => dots.push({ ...c, x: spec.edge + dir * ((k % spec.cols) + 0.5) * d, k: Math.floor(k / spec.cols) }));
      const top = Math.ceil(list.length / spec.cols), far = spec.edge + dir * spec.cols * d;
      rows = Math.max(rows, top);
      const stop = { x0: Math.min(spec.edge, far), x1: Math.max(spec.edge, far), top, list, name };
      stops.push(stop);
      return stop;
    }
    const lo = block(p.lo.sort(order), L.lo, -1, `below ${num(LO, 1)}`);
    const hi = block(p.hi.sort(order), L.hi, 1, `above ${num(HI, 1)}`);
    const pile = block(Array.from({ length: p.counts.failed }, () => ({ cls: "failed" })), L.pile, 1, "no estimate");
    stops.sort((a, b) => a.x0 - b.x0);

    const items = [];
    const t = p.truth, pub = DERIVED.standardized_interaction;
    const showPub = atPublishedSize(p.sc);
    const merged = showPub && Math.abs(x(pub) - x(t)) < 3, narrow = width < 520;
    const mergedText = narrow ? `truth ${num(t)}, as published` : `truth ${num(t)}, as large as the published estimate`;
    items.push({ ...beside(x(t), merged ? mergedText : `truth ${num(t)}`, showPub && !merged && pub > t ? "end" : "start", width), line: x(t) });
    if (showPub && !merged) {
      items.push({ ...beside(x(pub), `${narrow ? "published" : "published estimate"} ${num(pub)}`, pub < t ? "end" : "start", width), line: x(pub) });
    }
    const msa = p.m.median_significant_abs;
    if (msa != null && p.significant > 0) {
      const size = `${narrow ? "median significant" : "median size when significant"} ${num(msa)}`;
      const [a, b] = t !== 0 ? [x(t), x(clampX(Math.sign(t) * msa))] : [x(clampX(-msa)), x(clampX(msa))];
      const label = t !== 0 && p.m.estimates_structural_effect ? `${size}, ${num(msa / Math.abs(t), 1)}× ${narrow ? "truth" : "the truth"}` : size;
      items.push(...bracket(a, b, label, width));
    }
    if (pile) {
      const text = `${int(p.counts.failed)} no estimate`, w = WB.measure(text, 12, 600);
      items.push(w <= pile.x1 - pile.x0 ? centred((pile.x0 + pile.x1) / 2, text, width, 600) : beside(pile.x1 + 5, text, "end", width));
    }
    if (lo) items.push(beside(lo.x0 - 5, `${int(lo.list.length)} below ${num(LO, 1)}`, "start", width, 400));
    if (hi) items.push(beside(hi.x1 + 5, `${int(hi.list.length)} above ${num(HI, 1)}`, "end", width, 400));
    const bandH = placeRows(items) * ROW + 8;
    return { dots, stops, items, bandH, rows, lo, hi, pile };
  }

  // The canvas: t is ms since the drop began, Infinity for the settled state, null for no dots yet.
  function paint(g, t) {
    const { ctx } = g.canvas, r = g.r;
    ctx.clearRect(0, 0, g.width, g.height);
    if (t == null) return;
    const ink = { right: WB.color("series-1"), wrong: WB.color("series-2"), ring: WB.color("series-2-ring"), none: WB.color("neutral-mark"), failed: WB.color("text-tertiary") };
    const ringWidth = r >= 3 ? 1.25 : 0.9;
    for (const dot of g.dots) {
      let y = dot.y, alpha = 1;
      if (t !== Infinity) {
        const f = (t - dot.delay) / FALL;
        if (f <= 0) continue;
        if (f < 1) {
          y = dot.y - g.fall * (1 - f) ** 3;
          alpha = Math.min(1, f * 3);
        }
      }
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      if (dot.cls === "none") {
        ctx.arc(dot.x, y, Math.max(1.1, r * 0.75), 0, TAU);
        ctx.fillStyle = ink.none;
        ctx.fill();
      } else if (dot.cls === "failed") {
        ctx.arc(dot.x, y, Math.max(1, r - 0.6), 0, TAU);
        ctx.lineWidth = 1.2;
        ctx.strokeStyle = ink.failed;
        ctx.stroke();
      } else {
        ctx.arc(dot.x, y, r, 0, TAU);
        ctx.fillStyle = ink[dot.cls];
        ctx.fill();
        if (dot.cls === "wrong") {
          ctx.beginPath();
          ctx.arc(dot.x, y, Math.max(0.5, r - ringWidth / 2), 0, TAU);
          ctx.lineWidth = ringWidth;
          ctx.strokeStyle = ink.ring;
          ctx.stroke();
        }
      }
    }
    ctx.globalAlpha = 1;
  }

  function classLegend(present, counts) {
    const look = { right: ["series-1", "dot"], wrong: ["series-2", "dot"], none: ["neutral-mark", "dot"], failed: ["text-tertiary", "ring"] };
    const list = WB.legend(present.map((k) => ({ label: CLASS[k], color: `var(--${look[k][0]})`, shape: look[k][1], count: counts ? counts[k] : null })));
    present.forEach((k, i) => {
      const item = list.children[i], mark = item.querySelector("circle"), count = item.querySelector(".legend-count");
      // Inside the label, the count follows the text when a long label wraps instead of floating at the row's end.
      if (count) item.children[1].append(" ", count);
      if (k === "wrong") { mark.setAttribute("stroke", "var(--series-2-ring)"); mark.setAttribute("stroke-width", "1.5"); }
      if (k === "none") mark.setAttribute("r", "3");
    });
    return list;
  }
  function stopSummary(stop) {
    const n = { right: 0, wrong: 0, none: 0, failed: 0 };
    stop.list.forEach((c) => { n[c.cls] += 1; });
    const head = stop.name === "no estimate" ? `${int(n.failed)} cohorts with no estimate` : `${int(stop.list.length)} cohort${stop.list.length === 1 ? "" : "s"}, estimates ${stop.name}`;
    return [head, ...["right", "wrong", "none"].filter((k) => n[k]).map((k) => `${int(n[k])} ${COUNTED[k]}`)];
  }
  function failureReason(m) {
    const f = m.failed_reasons;
    if (f) return `${int(f.improper)} improper, ${int(f.boundary)} zero slope variance, ${int(f.singular + f.not_converged)} not a maximum`;
    return "The first-stage fit failed or the synchrony score's estimated reliability collapsed";
  }

  // opts: { scenario, method, compare: scenario key or null, controls: true, animate: true, onMethod(method) }
  WB.register("cohort-rain", (opts) => {
    const key = opts.scenario || "published_signal";
    // With no options at all it draws the overview's pairing, the published design against the proposed one.
    const compareKey = "compare" in opts ? opts.compare : opts.scenario ? null : "proposed_signal";
    const worlds = [key, compareKey].filter((k, i) => k && (i === 0 || k !== key)).map((k) => {
      const sc = WB.scenario(k);
      if (!sc) throw new Error(`no scenario "${k}"`);
      return sc;
    });
    const analyses = Object.keys(METHOD).filter((m) => worlds.every((sc) => sc.draws && sc.draws[m]));
    if (!analyses.length) throw new Error(`no analysis has per-cohort estimates in ${worlds.map((sc) => sc.key).join(" and ")}`);
    const state = { method: analyses.includes(opts.method) ? opts.method : analyses.includes("latent_joint") ? "latent_joint" : analyses[0] };
    let panels = worlds.map((sc) => model(sc, state.method));

    // The drop plays once when the plot first scrolls into view and again on Replay; never under reduced motion.
    const anim = { phase: opts.animate === false || WB.reducedMotion ? "done" : "waiting", start: 0, raf: 0, total: 0 };
    let drawn = [];
    function paintAll() {
      const t = anim.phase === "done" ? Infinity : anim.phase === "waiting" ? null : performance.now() - anim.start;
      drawn.forEach((g) => paint(g, t));
      return t;
    }
    function frame() {
      const t = paintAll();
      if (anim.phase !== "running") return;
      if (t < anim.total) anim.raf = requestAnimationFrame(frame);
      else { anim.phase = "done"; paintAll(); }
    }
    function drop() {
      cancelAnimationFrame(anim.raf);
      if (WB.reducedMotion) { anim.phase = "done"; paintAll(); return; }
      anim.phase = "running";
      anim.start = performance.now();
      anim.raf = requestAnimationFrame(frame);
    }

    function drawPanel(p, L, width) {
      const g = place(p, L, width);
      const { d } = L;
      const plotH = g.rows * d + 2, base = g.bandH + plotH, height = base + AXIS;
      g.width = width; g.height = height; g.r = (d - (d >= 7 ? 2 : d >= 4.5 ? 1 : 0.75)) / 2; g.fall = Math.min(140, plotH) + d;
      const rowStep = Math.min(14, 300 / Math.max(1, L.rows));
      g.dots.forEach((dot) => { dot.y = base - (dot.k + 0.5) * d; dot.delay = (SWEEP * dot.x) / width + dot.k * rowStep; });
      g.canvas = WB.canvas(width, height);

      const svg = s("svg", { class: "wb-svg cr-svg", width, height, "aria-hidden": "true" });
      WB.axis.x(svg, L.x, { y: base, ticks: tickValues(L.x1 - L.x0), format: tickText, label: "Estimated standardized interaction" });
      for (const b of [g.lo, g.hi, g.pile]) if (b) svg.append(s("line", { class: "baseline", x1: b.x0, x2: b.x1, y1: base, y2: base }));
      drawLabels(svg, g.items, g.bandH, base);
      const cursor = s("rect", { class: "cr-cursor", x: 0, y: g.bandH, width: 0, height: plotH, rx: 3, visibility: "hidden" });
      const ring = s("circle", { class: "cr-hover", r: g.r + 2.5, visibility: "hidden" });
      svg.append(cursor, ring);

      const live = h("p", { class: "cr-live", "aria-live": "polite" });
      const stage = h("div", {
        class: "cr-stage", style: `height:${height}px`, tabindex: 0, role: "group", "aria-roledescription": "dot plot", "aria-describedby": "tip",
        "aria-label": `${p.sc.title}. ${int(p.significant)} of ${int(p.total)} synthetic cohorts significant${p.counts.failed ? `, ${int(p.counts.failed)} with no estimate` : ""}. Left and right arrow keys move across the bins; the table view lists every bin.`,
      }, g.canvas.el, svg);

      // Nearest dot under the pointer.
      stage.addEventListener("pointermove", (e) => {
        const box = stage.getBoundingClientRect(), px = e.clientX - box.left, py = e.clientY - box.top;
        let best = null, dist = Math.max(10, d);
        for (const dot of g.dots) {
          const dd = Math.hypot(dot.x - px, dot.y - py);
          if (dd < dist) { dist = dd; best = dot; }
        }
        if (!best) { ring.setAttribute("visibility", "hidden"); WB.tip.hide(); return; }
        ring.setAttribute("cx", best.x); ring.setAttribute("cy", best.y); ring.setAttribute("visibility", "visible");
        WB.tip.show(e, best.cls === "failed"
          ? WB.tipText(`No estimate: ${int(p.counts.failed)} of ${int(p.total)} cohorts`, failureReason(p.m), "Counted as not significant")
          : WB.tipText(`Estimate ${num(best.est)}`, best.cls !== "wrong" ? capital(COUNTED[best.cls]) : p.truth !== 0 ? "Significant with the wrong sign" : "Significant, though synchrony moderates nothing here", "One synthetic cohort"));
      });
      stage.addEventListener("pointerleave", () => { ring.setAttribute("visibility", "hidden"); WB.tip.hide(); });

      // Keyboard: a cursor moves across the bins and the blocks, and the tooltip and a live region summarise each.
      let at = -1;
      function show(i) {
        at = Math.max(0, Math.min(g.stops.length - 1, i));
        const stop = g.stops[at];
        cursor.setAttribute("x", stop.x0 - 1); cursor.setAttribute("width", stop.x1 - stop.x0 + 2); cursor.setAttribute("visibility", "visible");
        const lines = stopSummary(stop), box = stage.getBoundingClientRect();
        WB.tip.show({ clientX: box.left + stop.x1, clientY: box.top + base - stop.top * d }, WB.tipText(...lines));
        live.textContent = lines.join(", ") + ".";
      }
      stage.addEventListener("focus", () => {
        if (!stage.matches(":focus-visible") || !g.stops.length) return;
        if (at < 0) {
          const tx = L.x(p.truth);
          at = g.stops.reduce((bi, st, i) => (Math.abs((st.x0 + st.x1) / 2 - tx) < Math.abs((g.stops[bi].x0 + g.stops[bi].x1) / 2 - tx) ? i : bi), 0);
        }
        show(at);
      });
      stage.addEventListener("blur", () => { cursor.setAttribute("visibility", "hidden"); WB.tip.hide(); });
      stage.addEventListener("keydown", (e) => {
        const step = { ArrowRight: 1, ArrowLeft: -1, Home: -Infinity, End: Infinity }[e.key];
        if (step == null || !g.stops.length) return;
        e.preventDefault();
        show(step === Infinity ? g.stops.length - 1 : step === -Infinity ? 0 : (at < 0 ? 0 : at) + step);
      });

      const head = h("div", { class: "cr-head" },
        h("span", { class: "cr-name" }, p.sc.title),
        h("span", { class: "cr-meta" }, `${int(p.sc.params.n_dyads)} dyads, ${minutesText(minutesOf(p.sc))} minutes of recording, ${int(p.total)} synthetic cohorts`),
        h("span", { class: "cr-count" }, `${int(p.significant)} of ${int(p.total)} significant`));
      return { g, node: h("div", { class: "cr-panel" }, head, stage, live) };
    }

    function draw(width) {
      const L = layout(width, panels);
      const built = panels.map((p) => drawPanel(p, L, width));
      drawn = built.map((b) => b.g);
      anim.total = Math.max(0, ...drawn.flatMap((g) => g.dots.map((dot) => dot.delay))) + FALL;
      paintAll();
      return h("div", { class: "cr-panels" }, built.map((b) => b.node));
    }

    function titleText() {
      const [a, b] = panels, noun = nounOf(state.method);
      if (!b) {
        const truth = a.truth !== 0 ? `a true interaction of ${num(a.truth)}` : "no true moderation by synchrony";
        return `At ${designOf(a.sc)} with ${truth}, ${noun} was significant in ${int(a.significant)} of ${int(a.total)} synthetic cohorts` +
          (a.counts.failed ? ` and gave no estimate in ${int(a.counts.failed)}` : "");
      }
      if (a.truth === b.truth && designOf(a.sc) !== designOf(b.sc)) {
        const truth = a.truth !== 0 ? `the same true interaction of ${num(a.truth)}` : "no true moderation by synchrony in either";
        return `With ${truth}, ${noun} was significant in ${int(a.significant)} of ${int(a.total)} synthetic cohorts at ${designOf(a.sc)} and in ${int(b.significant)} of ${int(b.total)} at ${designOf(b.sc)}`;
      }
      return `${capital(noun)} was significant in ${int(a.significant)} of ${int(a.total)} synthetic cohorts in the upper world and in ${int(b.significant)} of ${int(b.total)} in the lower`;
    }
    function deckText() {
      return `Each dot is one synthetic cohort, placed at the interaction ${nounOf(state.method)} estimated and stacked with its neighbours. ` +
        (panels.some((p) => p.counts.failed) ? "Hollow dots, piled at the right, are cohorts whose fit gave no estimate." : "Every cohort gave an estimate.");
    }
    function noteText() {
      const pubLine = panels.some((p) => atPublishedSize(p.sc)) ? ", and a second marks the published estimate" : "";
      const parts = [`Synthetic data. The dashed line marks the truth the simulation set${pubLine}. A fit that gave no estimate counts as not significant, so the counts are rates of the whole procedure (results, section 2).`];
      if (state.method.startsWith("latent_joint")) parts.push("The latent model is this project's implementation of the published model class.");
      if (panels.some((p) => !p.m.estimates_structural_effect)) {
        parts.push(`Where this analysis's coefficient has another target than the structural interaction${state.method === "naive_two_stage" ? " (the baseline's is per SD of the noisy observed slope)" : ""}, its estimates need not centre on the truth line and no ratio to the truth is shown (results, section 3).`);
      }
      if (panels.some((p) => p.lo.length || p.hi.length)) parts.push(`Estimates beyond ±${num(HI, 1)} are stacked at the ends.`);
      return parts.join(" ");
    }
    const present = () => ["right", "wrong", "none", "failed"].filter((k) => panels.some((p) => p.counts[k]));
    const legendHolder = h("div", {}), titleNode = h("span", {}), deckNode = h("span", {}), noteNode = h("span", {});
    function fillText() {
      titleNode.textContent = titleText();
      deckNode.textContent = deckText();
      noteNode.textContent = noteText();
      legendHolder.replaceChildren(classLegend(present(), panels.length === 1 ? panels[0].counts : null));
    }
    fillText();

    const body = h("div", { class: "cr-body" });
    const plot = WB.mount(body, draw);
    if (anim.phase === "waiting") WB.inView(body, () => { if (anim.phase === "waiting") drop(); });
    // A printout shows the settled dots even if the plot never scrolled into view.
    window.addEventListener("beforeprint", () => { if (body.isConnected) { cancelAnimationFrame(anim.raf); anim.phase = "done"; paintAll(); } });

    let el = null;
    const controls = opts.controls === false ? null : h("div", { class: "cr-controls" },
      analyses.length > 1 ? WB.segmented(analyses.map((m) => [m, METHOD[m].label]), state.method, (m) => {
        state.method = m;
        panels = worlds.map((sc) => model(sc, m));
        fillText();
        plot.redraw();
        el.refreshTable();
        if (opts.onMethod) opts.onMethod(m);
      }, { label: "Analysis" }) : null,
      WB.reducedMotion ? null : h("button", { type: "button", class: "btn", onclick: drop }, "Replay"));

    el = WB.figure({
      id: "cohort-rain",
      basis: "synthetic",
      title: titleNode,
      deck: deckNode,
      controls,
      body,
      legend: legendHolder,
      note: noteNode,
      table: () => {
        const cls = present().filter((k) => k !== "failed");
        const step = 0.1, nb = Math.round((HI - LO) / step), multi = panels.length > 1;
        const tally = (list) => { const n = { right: 0, wrong: 0, none: 0 }; list.forEach((c) => { n[c.cls] += 1; }); return n; };
        const rows = [];
        for (const p of panels) {
          const lead = multi ? [p.sc.title] : [];
          const bins = Array.from({ length: nb }, () => ({ right: 0, wrong: 0, none: 0 }));
          p.inside.forEach((c) => { bins[binIndex(c.est, step, nb)][c.cls] += 1; });
          const row = (name, n) => [...lead, name, ...cls.map((k) => int(n[k])), "–"];
          if (p.lo.length) rows.push(row(`below ${num(LO, 1)}`, tally(p.lo)));
          bins.forEach((n, i) => { if (n.right + n.wrong + n.none) rows.push(row(`${num(LO + i * step, 1)} to ${num(LO + (i + 1) * step, 1)}`, n)); });
          if (p.hi.length) rows.push(row(`above ${num(HI, 1)}`, tally(p.hi)));
          if (p.counts.failed) rows.push([...lead, "no estimate", ...cls.map(() => "–"), int(p.counts.failed)]);
        }
        return {
          columns: [...(multi ? ["World"] : []), "Estimate", ...cls.map((k) => ({ label: CLASS[k].split(":")[0], num: true })), { label: "No estimate", num: true }],
          rows,
        };
      },
    });
    return el;
  });

  // ------------------------------------------------------------- retrodesign
  const normalPdf = (z) => Math.exp(-0.5 * z * z) / Math.sqrt(TAU);

  // opts: { truth: one of the audit's assumed truths, controls: true, onTruth(key) }
  WB.register("retrodesign", (opts) => {
    const R = DERIVED.retrodesign, se = DERIVED.standardized_se, cut = DERIVED.smallest_significant, pub = DERIVED.standardized_interaction;
    const keys = Object.keys(R).sort((a, b) => Number(b) - Number(a));
    // The labels are the audit's numbers and the picture is the page's formula; refuse to draw if they disagree.
    for (const k of keys) {
      const r = C.retrodesign(Number(k), se), want = R[k];
      const off = Math.max(Math.abs(r.power - want.power), Math.abs(r.wrongSign - want.wrong_sign), Math.abs(r.exaggeration / want.exaggeration - 1));
      if (!(off < 1e-4)) throw new Error(`the audit's design analysis at ${k} does not match the page's formula`);
    }
    if (!(Math.abs(C.normPpf(0.975) * se - cut) < 1e-6)) throw new Error("the audit's smallest significant estimate does not match its standard error");
    const wanted = opts.truth == null ? null : keys.find((k) => Number(k) === Number(opts.truth));
    const state = { key: wanted || keys[0] };
    const wrongText = (w) => (w < 0.0005 ? "≈ " + pct(0) : pct(w, 1));

    const stats = h("div", { class: "rd-stats" });
    const stat = (label, value, hint) => h("div", { class: "rd-stat" }, h("div", { class: "rd-stat-label" }, label), h("div", { class: "rd-stat-value" }, value), h("div", { class: "rd-stat-hint" }, hint));
    function fillStats() {
      const r = R[state.key];
      stats.replaceChildren(
        stat("Power", pct(r.power), "share of estimates that reach p < .05"),
        stat("Exaggeration", `${num(r.exaggeration, 1)}×`, "average size of a significant estimate, over the truth"),
        stat("Wrong sign", wrongText(r.wrong_sign), "share of significant estimates on the wrong side of zero"));
    }

    function draw(width) {
      const r = R[state.key], t = Number(state.key), pad = 4;
      const x = WB.scale.linear(LO, HI, pad, width - pad);
      const merged = Math.abs(x(pub) - x(t)) < 3, narrow = width < 520;
      // The thresholds stop at the top of the plot, so no label above can be crossed by one. Narrow plots leave the
      // tail names to the legend.
      const items = [
        { ...beside(x(t), merged ? `assumed truth ${num(t)}, ${narrow ? "as published" : "as large as the published estimate"}` : `${narrow ? "truth" : "assumed truth"} ${num(t)}`, pub > t && !merged ? "end" : "start", width), line: x(t) },
        merged ? null : { ...beside(x(pub), `${narrow ? "published" : "published estimate"} ${num(pub)}`, pub < t ? "end" : "start", width), line: x(pub) },
        centred(x(0), `inside ±${num(cut)}: ${narrow ? "not significant" : "cannot reach p < .05"}`, width),
        narrow ? null : beside(x(-cut), "significant, right sign", "end", width, 400),
        narrow ? null : beside(x(cut), "significant, wrong sign", "start", width, 400),
      ].filter(Boolean);
      const bandH = placeRows(items) * ROW + 8;
      const plotH = Math.round(Math.max(140, Math.min(210, width * 0.2)));
      const base = bandH + plotH, height = base + AXIS;
      const peak = normalPdf(0) / se;
      const y = WB.scale.linear(0, peak * 1.04, base, bandH + 4);
      const curve = (a, b, close) => {
        const n = Math.max(2, Math.ceil((x(b) - x(a)) / 1.5)), pts = [];
        for (let i = 0; i <= n; i++) { const v = a + ((b - a) * i) / n; pts.push(`${x(v).toFixed(1)} ${y(normalPdf((v - t) / se) / se).toFixed(1)}`); }
        return close ? `M${x(a).toFixed(1)} ${base}L${pts.join("L")}L${x(b).toFixed(1)} ${base}Z` : `M${pts.join("L")}`;
      };
      const f = WB.plot(width, height, { t: bandH, b: AXIS, l: pad, r: pad });
      const svg = f.svg;
      svg.classList.add("rd-svg");
      svg.append(
        s("rect", { class: "rd-band", x: x(-cut), y: bandH, width: x(cut) - x(-cut), height: plotH }),
        s("path", { class: "rd-mid", d: curve(-cut, cut, true) }),
        s("path", { class: "rd-left", d: curve(LO, -cut, true) }),
        s("path", { class: "rd-right", d: curve(cut, HI, true) }),
        s("path", { class: "rd-curve", d: curve(LO, HI, false) }));
      for (const v of [-cut, cut]) svg.append(s("line", { class: "rd-cut-line", x1: x(v), x2: x(v), y1: base, y2: bandH }));
      WB.axis.x(svg, x, { y: base, ticks: tickValues(width), format: tickText, label: "Standardized estimate a study would report" });
      drawLabels(svg, items, bandH, base);
      const right = r.power * r.wrong_sign, left = r.power - right;
      const region = (a, b, share, what, where) => {
        const rect = s("rect", { class: "rd-hit", x: x(a), y: bandH, width: x(b) - x(a), height: plotH, role: "img", "aria-label": `${what}: ${pct(share, 1)} of estimates, ${where}` });
        return WB.tip.bind(rect, () => WB.tipText(`${share < 0.001 ? pct(share, 2) : pct(share, 1)} of estimates`, what, where));
      };
      svg.append(
        region(LO, -cut, left, "Significant, right sign", `below ${num(-cut)}`),
        region(-cut, cut, 1 - r.power, "Cannot reach p < .05", `between ${num(-cut)} and ${num(cut)}`),
        region(cut, HI, right, "Significant, wrong sign", `above ${num(cut)}`));
      return svg;
    }

    const body = h("div", { class: "rd-body" }, stats, h("div", { class: "rd-plot" }));
    const plot = WB.mount(body.lastChild, draw);
    const titleNode = h("span", {}), deckNode = h("span", {});
    function fillText() {
      const r = R[state.key];
      titleNode.textContent = `If the true interaction were ${num(Number(state.key))}, a study with the published standard error would reach significance ${pct(r.power)} of the time, and its significant estimates would overstate the truth ${num(r.exaggeration, 1)}-fold on average`;
      deckNode.textContent = `The estimates such a study would produce: a normal distribution centred on an assumed truth, with the published standard error of ${num(se)} in standardized units. Only estimates beyond ±${num(cut)} reach p < .05.`;
    }
    fillStats();
    fillText();
    const controls = opts.controls === false ? null : h("div", { class: "rd-controls" },
      h("span", { class: "rd-control-label", "aria-hidden": "true" }, "Assumed true interaction"),
      WB.segmented(keys.map((k) => [k, num(Number(k))]), state.key, (k) => {
        state.key = k;
        fillStats();
        fillText();
        plot.redraw();
        if (opts.onTruth) opts.onTruth(k);
      }, { label: "Assumed true interaction" }));
    return WB.figure({
      id: "retrodesign",
      basis: "published",
      title: titleNode,
      deck: deckNode,
      controls,
      body,
      legend: WB.legend([
        { label: "Significant, right sign", color: "var(--series-1)", shape: "rect" },
        { label: "Significant, wrong sign", color: "var(--series-2)", shape: "rect" },
        { label: "Cannot reach p < .05", color: "var(--neutral-mark)", shape: "rect" },
      ]),
      note: h("span", {}, `The true effect sizes are assumptions, not estimates. Design analysis after Gelman and Carlin, as in the audit: power, the average exaggeration of a significant estimate (Type M) and the share of significant estimates with the wrong sign (Type S), for a normally distributed estimate. The published estimate is ${num(pub)}. `, WB.cite("C-AUD-04"), " ", WB.cite("C-INT-06")),
      table: () => ({
        columns: ["Assumed truth", { label: "Power", num: true }, { label: "Exaggeration", num: true }, { label: "Wrong sign", num: true }],
        rows: keys.map((k) => [num(Number(k)), pct(R[k].power), `${num(R[k].exaggeration, 1)}×`, wrongText(R[k].wrong_sign)]),
      }),
    });
  });
})();
