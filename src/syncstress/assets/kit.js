// The figure kit: data lookups, DOM and SVG builders, scales, axes, the shared tooltip, theme-aware colour,
// the figure frame and the figure registry. Every page script after this one reads and extends window.WB.
(function () {
  "use strict";
  const WB = (window.WB = window.WB || {});
  const DATA = JSON.parse(document.getElementById("data").textContent);
  const C = window.SyncCalc;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const root = document.documentElement;

  // A script that fails to load (a syntax error in one figure file) still shows up in the gallery's error list.
  const errors = [];
  const errorListeners = new Set();
  function reportError(name, err) {
    const message = err && err.message ? err.message : String(err);
    errors.push({ name, message });
    console.error(`[${name}]`, err);
    errorListeners.forEach((fn) => fn(errors));
  }
  window.addEventListener("error", (e) => reportError("script", `${e.message} (line ${e.lineno})`));

  const forced = new URLSearchParams(location.search).get("theme");
  if (forced === "dark" || forced === "light") root.dataset.theme = forced;

  // ------------------------------------------------------------- builders
  function append(el, kids) {
    for (const kid of kids.flat(Infinity)) {
      if (kid == null || kid === false) continue;
      el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    return append(el, kids);
  }
  function s(tag, attrs, ...kids) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v);
    }
    return append(el, kids);
  }

  // ----------------------------------------------------------- formatters
  const MINUS = "\u2212";
  const missing = (x) => x == null || Number.isNaN(x);
  function signed(x, digits) {
    const text = Math.abs(x).toFixed(digits);
    return (x < 0 && Number(text) !== 0 ? MINUS : "") + text;
  }
  const pct = (x, digits = 0) => (missing(x) ? "–" : signed(100 * x, digits) + "%");
  const num = (x, digits = 2) => (missing(x) ? "–" : signed(x, digits));
  const int = (n) => (missing(n) ? "–" : (n < 0 ? MINUS : "") + Math.round(Math.abs(n)).toLocaleString("en-US"));

  // -------------------------------------------------------------- lookups
  const scenarioByKey = new Map(DATA.scenarios.map((sc) => [sc.key, sc]));
  const claimById = new Map(DATA.claims.map((c) => [c.id, c]));
  const METHOD = {
    naive_two_stage: { label: "Baseline", description: "Per-dyad observed slope entered as the moderator, classical errors" },
    latent_joint: { label: "Latent model", description: "Re-implementation of the published model class, fitted from a fixed set of starting values under a lower bound on the outcome's residual variance, best solution kept. Robust Wald test. No estimate when the solution is improper" },
    latent_joint_single: { label: "Latent model, one start", description: "The same model fitted once from regression starting values, as a program run with its defaults would" },
    calibrated_two_stage: { label: "Mean structure only", description: "Calibrated synchrony score, robust errors that include the first stage. Ignores outcome variance" },
    "adjusted.calibrated_two_stage": { label: "+ own-RSA products", description: "Mean structure only, adding maternal symptoms × each partner's own mean RSA" },
    "surrogate.calibrated_two_stage": { label: "Re-paired mothers", description: "The same analysis after every infant is paired with another dyad's mother" },
    permutation: { label: "Shuffled-family permutation", description: "Latent model again, judged by the rank of its likelihood-ratio statistic after each dyad's physiology is assigned to another family. Exact only when physiology is exchangeable across families, which fails if synchrony is related to symptoms or the outcome. Run for the published-design scenarios that show a value." },
  };
  const STANCE = { supports: "Supports the buffering reading", challenges: "Challenges it", context: "Context" };
  const KIND = { finding: "Published finding, quote verified", inference: "This project's inference", gap: "Not found by search" };

  // Icons are 14-unit squares stroked in currentColor, so the chip's text colour carries them: [path, stroke width].
  const DOTS = "M3.5 3.5h.01M7 3.5h.01M10.5 3.5h.01M3.5 7h.01M7 7h.01M10.5 7h.01M3.5 10.5h.01M7 10.5h.01M10.5 10.5h.01";
  const BASIS = {
    published: { label: "Arithmetic on published numbers", icon: [["M3 1.5h5.5l2.5 2.5v8.5H3z", 1.3], ["M5 6.5h4M5 9h4", 1.3]] },
    synthetic: { label: "Synthetic cohorts, truth known", icon: [[DOTS, 2.4]] },
    formula: { label: "Planning formula", icon: [["M1.5 12.5C5 12.5 6.5 2 12.5 1.5", 1.4], ["M1.5 12.5h11", 1]] },
    illustration: { label: "Illustration from the planning formula, not data", icon: [["M1.5 9.5c2-5 4-5 5.5-1.5s4 3.5 5.5-3", 1.4], ["M1.5 12.5h2M6 12.5h2M10.5 12.5h2", 1]] },
    example: { label: "One synthetic example cohort", icon: [["M7 2a5 5 0 1 0 0 10a5 5 0 1 0 0-10", 1.3], ["M7 7h.01", 3]] },
    evidence: { label: "Evidence base, sources checked", icon: [["M2 7.5l3 3 7-7", 1.6]] },
    assumption: { label: "Assumed structure, not a result", icon: [["M2.5 3.5h3v3h-3zM8.5 7.5h3v3h-3z", 1.2], ["M5.5 5l3 4", 1.2]] },
  };
  function basisChip(key) {
    const b = BASIS[key];
    return h("span", { class: "basis-chip", "data-basis": key },
      s("svg", { class: "basis-icon", viewBox: "0 0 14 14", width: 14, height: 14, "aria-hidden": "true" },
        b.icon.map(([d, w]) => s("path", { d, fill: "none", stroke: "currentColor", "stroke-width": w, "stroke-linecap": "round", "stroke-linejoin": "round" }))),
      b.label);
  }

  // ---------------------------------------------------------------- theme
  const darkQuery = matchMedia("(prefers-color-scheme: dark)");
  const motionQuery = matchMedia("(prefers-reduced-motion: reduce)");
  const isDark = () => root.dataset.theme === "dark" || (root.dataset.theme !== "light" && darkQuery.matches);
  const themeListeners = new Set();
  let themeSeen = isDark();
  function themeChanged() {
    if (isDark() === themeSeen) return;
    themeSeen = isDark();
    styleCache.clear();
    rampCache.clear();
    themeListeners.forEach((fn) => fn(themeSeen ? "dark" : "light"));
  }
  darkQuery.addEventListener("change", themeChanged);
  new MutationObserver(themeChanged).observe(root, { attributes: true, attributeFilter: ["data-theme"] });
  function onTheme(fn) {
    themeListeners.add(fn);
    return () => themeListeners.delete(fn);
  }

  const styleCache = new Map();
  function color(name) {
    if (!styleCache.has(name)) styleCache.set(name, getComputedStyle(root).getPropertyValue("--" + name).trim());
    return styleCache.get(name);
  }
  const hexRgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const rgbHex = (rgb) => "#" + rgb.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
  // Sequential ramps, seven steps each in app.css. Step 0 is the low end and sits nearest the surface in both themes.
  const RAMP_STEPS = 7;
  const rampCache = new Map();
  function ramp(name, t) {
    if (name !== "blue" && name !== "orange") throw new Error(`unknown ramp "${name}"`);
    if (!rampCache.has(name)) rampCache.set(name, Array.from({ length: RAMP_STEPS }, (_, i) => hexRgb(color(`seq-${name}-${i}`))));
    const steps = rampCache.get(name);
    const x = Math.min(1, Math.max(0, t)) * (RAMP_STEPS - 1), i = Math.min(RAMP_STEPS - 2, Math.floor(x)), f = x - i;
    return rgbHex(steps[i].map((v, k) => v + (steps[i + 1][k] - v) * f));
  }
  // The text colour that reads on a given fill: near-black on light fills, white on dark ones.
  function inkOn(fill) {
    const lum = hexRgb(fill).map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * lum[0] + 0.7152 * lum[1] + 0.0722 * lum[2] > 0.25 ? "#0b0b0b" : "#ffffff";
  }

  // ------------------------------------------------------- scales and ticks
  function ticks(d0, d1, n = 5) {
    const lo = Math.min(d0, d1), hi = Math.max(d0, d1);
    if (hi === lo) return [lo];
    const raw = (hi - lo) / Math.max(1, n), mag = 10 ** Math.floor(Math.log10(raw)), r = raw / mag;
    const step = (r >= 7.5 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1) * mag;
    const digits = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
    const out = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toFixed(digits)));
    return out;
  }
  function makeScale(d0, d1, r0, r1, fwd, inv) {
    const f0 = fwd(d0), f1 = fwd(d1);
    const scale = (v) => r0 + ((fwd(v) - f0) / (f1 - f0)) * (r1 - r0);
    scale.invert = (px) => inv(f0 + ((px - r0) / (r1 - r0)) * (f1 - f0));
    scale.domain = [d0, d1];
    scale.range = [r0, r1];
    scale.ticks = (n) => ticks(d0, d1, n);
    return scale;
  }
  const scale = {
    linear: (d0, d1, r0, r1) => makeScale(d0, d1, r0, r1, (v) => v, (v) => v),
    sqrt: (d0, d1, r0, r1) => makeScale(d0, d1, r0, r1, (v) => Math.sign(v) * Math.sqrt(Math.abs(v)), (v) => Math.sign(v) * v * v),
  };

  // ------------------------------------------------------------ plot chrome
  // An SVG at real pixel size with a margin box. x0..x1 and y1..y0 bound the plot area (y0 is the baseline).
  function plot(width, height, margin) {
    const m = { t: 24, r: 16, b: 44, l: 48, ...margin };
    const svg = s("svg", { class: "wb-svg", width, height, viewBox: `0 0 ${width} ${height}` });
    const frame = { svg, width, height, x0: m.l, x1: width - m.r, y0: height - m.b, y1: m.t };
    svg.__frame = frame;
    return frame;
  }
  const tickValues = (sc, t) => (Array.isArray(t) ? t : sc.ticks(t == null ? 5 : t));
  const defaultFormat = (v) => num(v, Math.min(6, (String(v).split(".")[1] || "").length));
  const axis = {
    // opts: { y: baseline px, ticks: count or values, format, label, grid: false, top: px for gridlines }
    x(svg, sc, opts = {}) {
      const g = s("g", { class: "axis axis-x" }), y = opts.y, fmt = opts.format || defaultFormat;
      const [a, b] = [Math.min(...sc.range), Math.max(...sc.range)], width = Number(svg.getAttribute("width")) || Infinity;
      for (const t of tickValues(sc, opts.ticks)) {
        const x = sc(t), text = fmt(t), half = measure(text) / 2;
        if (opts.grid) g.append(s("line", { class: "grid", x1: x, x2: x, y1: y, y2: opts.top }));
        // A label that would cross the SVG's edge is anchored to its tick from the inside instead of clipped.
        g.append(s("text", { x, y: y + 18, "text-anchor": x - half < 0 ? "start" : x + half > width ? "end" : "middle" }, text));
      }
      g.append(s("line", { class: "baseline", x1: a, x2: b, y1: y, y2: y }));
      if (opts.label) g.append(s("text", { class: "axis-label", x: (a + b) / 2, y: y + 38, "text-anchor": "middle" }, opts.label));
      svg.append(g);
      return g;
    },
    // opts: { x: left px, right: px gridlines run to, ticks, format, label (printed above the axis), grid: true }
    y(svg, sc, opts = {}) {
      const g = s("g", { class: "axis axis-y" }), fmt = opts.format || defaultFormat;
      const top = Math.min(...sc.range);
      for (const t of tickValues(sc, opts.ticks)) {
        const y = sc(t);
        if (opts.grid !== false) g.append(s("line", { class: "grid", x1: opts.x, x2: opts.right, y1: y, y2: y }));
        g.append(s("text", { x: opts.x - 8, y: y + 4, "text-anchor": "end" }, fmt(t)));
      }
      if (opts.label) g.append(s("text", { class: "axis-label", x: opts.labelX == null ? 0 : opts.labelX, y: top - 12, "text-anchor": "start" }, opts.label));
      svg.append(g);
      return g;
    },
  };
  // A dashed reference line across the plot, ending in its name and number.
  // opts: { x: scale | y: scale, at: value, from, to: pixel extent across, name, format, label (overrides name and
  // number), anchor, row: label line, counted down from the top, for a second line that would collide with the first }
  // A vertical line's label flips to the other side of the line rather than leave the plot frame.
  function refLine(svg, opts) {
    const fmt = opts.format || ((v) => num(v, 2));
    const label = opts.label != null ? opts.label : [opts.name, fmt(opts.at)].filter(Boolean).join(" ");
    const g = s("g", { class: "ref-line" });
    if (opts.x) {
      const x = opts.x(opts.at), w = measure(label, 12, 600) + 5, frame = svg.__frame || { x0: 0, x1: Infinity };
      let anchor = opts.anchor || "start";
      if (anchor === "end" && x - w < frame.x0) anchor = "start";
      else if (anchor === "start" && x + w > frame.x1) anchor = "end";
      g.append(s("line", { x1: x, x2: x, y1: opts.from, y2: opts.to }),
        s("text", { class: "halo", x: x + (anchor === "end" ? -5 : 5), y: Math.min(opts.from, opts.to) + 10 + 15 * (opts.row || 0), "text-anchor": anchor }, label));
    } else {
      const y = opts.y(opts.at), anchor = opts.anchor || "end";
      g.append(s("line", { x1: opts.from, x2: opts.to, y1: y, y2: y }),
        s("text", { class: "halo", x: anchor === "end" ? Math.max(opts.from, opts.to) : Math.min(opts.from, opts.to), y: y - 5, "text-anchor": anchor }, label));
    }
    svg.append(g);
    return g;
  }
  let measureCtx;
  function measure(text, px = 12, weight = 400) {
    measureCtx = measureCtx || document.createElement("canvas").getContext("2d");
    measureCtx.font = `${weight} ${px}px system-ui, -apple-system, "Segoe UI", sans-serif`;
    return measureCtx.measureText(text).width;
  }

  // ---------------------------------------------------------------- tooltip
  const tipEl = document.getElementById("tip");
  const tip = {
    // evt: a pointer event, or a focus event or element to sit beside. node: a Node, a string, or an array of them.
    show(evt, node) {
      tipEl.replaceChildren();
      append(tipEl, [node]);
      tipEl.hidden = false;
      const pad = 14, r = tipEl.getBoundingClientRect();
      let x, y;
      if (evt && evt.clientX != null && (evt.clientX || evt.clientY)) {
        x = evt.clientX + pad; y = evt.clientY + pad;
        if (x + r.width > innerWidth - 8) x = evt.clientX - r.width - pad;
        if (y + r.height > innerHeight - 8) y = evt.clientY - r.height - pad;
      } else {
        const target = (evt && evt.target) || evt, box = target.getBoundingClientRect();
        x = box.left; y = box.bottom + 6;
        if (y + r.height > innerHeight - 8) y = box.top - r.height - 6;
      }
      tipEl.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + "px";
      tipEl.style.top = Math.max(8, y) + "px";
    },
    hide() { tipEl.hidden = true; },
    // Hover and keyboard focus show the same content. opts.focusable: false leaves the element out of the tab order.
    bind(el, content, opts = {}) {
      const resolve = () => (typeof content === "function" ? content() : content);
      if (opts.focusable !== false && el.tabIndex < 0 && !el.hasAttribute("tabindex")) el.setAttribute("tabindex", "0");
      el.setAttribute("aria-describedby", "tip");
      el.addEventListener("pointermove", (e) => tip.show(e, resolve()));
      el.addEventListener("pointerleave", tip.hide);
      el.addEventListener("focus", (e) => tip.show(e, resolve()));
      el.addEventListener("blur", tip.hide);
      return el;
    },
  };
  // A tooltip body: the value line strong, then plain lines.
  const tipText = (head, ...lines) => h("div", {}, h("strong", {}, head), lines.filter((l) => l != null && l !== "").map((l) => h("div", {}, l)));
  window.addEventListener("scroll", tip.hide, { passive: true });

  // ----------------------------------------------------------------- canvas
  function canvas(width, height) {
    const dpr = window.devicePixelRatio || 1;
    const el = h("canvas", { width: Math.round(width * dpr), height: Math.round(height * dpr), style: `width:${width}px;height:${height}px` });
    const ctx = el.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { el, ctx };
  }

  // Deterministic random numbers for illustrations: mulberry32, normals by Box-Muller.
  function rng(seed) {
    let a = seed >>> 0;
    const uniform = () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    let spare = null;
    const normal = () => {
      if (spare != null) { const v = spare; spare = null; return v; }
      const u = 1 - uniform(), v = uniform(), r = Math.sqrt(-2 * Math.log(u));
      spare = r * Math.sin(2 * Math.PI * v);
      return r * Math.cos(2 * Math.PI * v);
    };
    return { uniform, normal };
  }

  function inView(el, fn) {
    if (!("IntersectionObserver" in window)) { fn(); return; }
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { io.disconnect(); fn(); }
    }, { threshold: 0.2 });
    io.observe(el);
  }

  // ------------------------------------------------------------------ mount
  // draw(width) returns the plot for a container that is width pixels wide. It runs when the container is first laid
  // out, again whenever its width changes, and again when the theme changes. A draw that throws leaves a visible error.
  // The observer watches a zero-height sizer inside the container, not the container: a draw changes the container's
  // height, and observing that would re-trigger the observer inside its own callback.
  const mounts = new Set();
  const resizeObserver = new ResizeObserver((entries) => {
    for (const entry of entries) {
      const rec = entry.target.__wbMount;
      if (!rec) continue;
      const width = Math.floor(entry.contentRect.width);
      if (width <= 0 || width === rec.width) continue;
      rec.width = width;
      if (rec.drawn) { cancelAnimationFrame(rec.frame); rec.frame = requestAnimationFrame(() => paint(rec)); }
      else paint(rec);
    }
  });
  function paint(rec) {
    rec.drawn = true;
    try {
      const node = rec.draw(rec.width);
      rec.container.replaceChildren(rec.sizer, ...(node ? [node] : []));
      rec.container.dataset.width = rec.width;
    } catch (err) {
      const fig = rec.container.closest(".fig");
      reportError(fig ? fig.id : "mount", err);
      rec.container.replaceChildren(rec.sizer, errorBox(fig ? fig.id : "plot", err));
    }
  }
  function forget(rec) {
    resizeObserver.unobserve(rec.sizer);
    mounts.delete(rec);
  }
  function mount(container, draw) {
    for (const old of mounts) if (old.drawn && !old.container.isConnected) forget(old);
    const sizer = h("div", { class: "wb-sizer", "aria-hidden": "true" });
    const rec = { container, sizer, draw, width: 0, drawn: false, frame: 0 };
    container.classList.add("wb-mount");
    container.replaceChildren(sizer);
    sizer.__wbMount = rec;
    mounts.add(rec);
    resizeObserver.observe(sizer);
    return {
      redraw() { if (rec.width) paint(rec); },
      destroy() { forget(rec); },
    };
  }
  onTheme(() => {
    for (const rec of mounts) {
      if (rec.drawn && !rec.container.isConnected) forget(rec);
      else if (rec.width) paint(rec);
    }
  });

  // ----------------------------------------------------------- figure frame
  let uid = 0;
  function figure(spec) {
    if (!spec || !spec.basis) throw new Error(`figure "${spec && spec.id}" has no basis`);
    if (!BASIS[spec.basis]) throw new Error(`figure "${spec.id}" has unknown basis "${spec.basis}"; use one of ${Object.keys(BASIS).join(", ")}`);
    if (!spec.id) throw new Error("figure has no id");
    const titleId = `fig-title-${++uid}`;
    const el = h("figure", { class: "fig", id: spec.id, "data-basis": spec.basis, "aria-labelledby": titleId },
      h("header", { class: "fig-head" },
        h("div", { class: "fig-meta" }, spec.number != null ? h("span", { class: "fig-num" }, `Figure ${spec.number}`) : null, basisChip(spec.basis)),
        h("h3", { class: "fig-title", id: titleId }, spec.title),
        spec.deck ? h("p", { class: "fig-deck" }, spec.deck) : null),
      spec.controls ? h("div", { class: "fig-controls" }, spec.controls) : null,
      h("div", { class: "fig-body" }, spec.body),
      spec.legend ? h("div", { class: "fig-legend" }, spec.legend) : null,
      spec.note ? h("figcaption", { class: "fig-note" }, spec.note) : null);
    if (spec.table) {
      const holder = h("div", { class: "table-scroll" });
      const details = h("details", { class: "fig-table" }, h("summary", {}, "View as table"), holder);
      const fill = () => holder.replaceChildren(dataTable(spec.table()));
      fill();
      details.addEventListener("toggle", () => { if (details.open) fill(); });
      el.append(details);
      el.refreshTable = () => { if (details.open) fill(); };
    }
    return el;
  }
  // { columns: [label | {label, num}], rows: [[cell, ...]] } -> <table>. Numeric columns align right.
  function dataTable({ columns, rows, caption }) {
    const cols = columns.map((c) => (typeof c === "object" && c && !c.nodeType ? c : { label: c }));
    const numeric = cols.map((c, i) => (c.num != null ? c.num : rows.length > 0 && rows.every((r) => typeof r[i] === "number" || /^[−\-–]?[\d.,]+[%×]?$/.test(String(r[i])))));
    return h("table", {}, caption ? h("caption", {}, caption) : null,
      h("thead", {}, h("tr", {}, cols.map((c, i) => h("th", { class: numeric[i] ? "num" : null, scope: "col" }, c.label)))),
      h("tbody", {}, rows.map((r) => h("tr", {}, r.map((cell, i) => h("td", { class: numeric[i] ? "num" : null }, typeof cell === "number" ? String(cell) : cell))))));
  }

  // -------------------------------------------------------- figure registry
  const registry = new Map();
  function register(name, factory) {
    if (registry.has(name)) throw new Error(`figure "${name}" is registered twice`);
    registry.set(name, factory);
  }
  function errorBox(name, err) {
    return h("div", { class: "fig-error", role: "alert" }, h("strong", {}, `Figure "${name}" failed to draw.`), " ", err && err.message ? err.message : String(err));
  }
  function fig(name, opts) {
    try {
      const factory = registry.get(name);
      if (!factory) throw new Error(`no figure is registered as "${name}"`);
      const el = factory(opts || {});
      if (!(el instanceof HTMLElement)) throw new Error("the factory did not return an element");
      return el;
    } catch (err) {
      reportError(name, err);
      return errorBox(name, err);
    }
  }

  // ---------------------------------------------------------------- controls
  // items: [{ label, color: CSS colour, shape: "rect" | "line" | "dash" | "dot" | "ring" | "square" | "diamond", count }]
  function swatch(shape, fill) {
    const c = fill || "currentColor";
    const mark = {
      rect: () => s("rect", { x: 1, y: 3, width: 12, height: 8, rx: 2, fill: c }),
      line: () => s("line", { x1: 0, x2: 14, y1: 7, y2: 7, stroke: c, "stroke-width": 2, "stroke-linecap": "round" }),
      dash: () => s("line", { x1: 0, x2: 14, y1: 7, y2: 7, stroke: c, "stroke-width": 1.5, "stroke-dasharray": "4 3" }),
      dot: () => s("circle", { cx: 7, cy: 7, r: 4.5, fill: c }),
      ring: () => s("circle", { cx: 7, cy: 7, r: 4, fill: "none", stroke: c, "stroke-width": 1.8 }),
      square: () => s("rect", { x: 2.5, y: 2.5, width: 9, height: 9, rx: 1, fill: c }),
      diamond: () => s("path", { d: "M7 1.5L12.5 7 7 12.5 1.5 7z", fill: c }),
    }[shape || "rect"];
    if (!mark) throw new Error(`unknown legend shape "${shape}"`);
    return s("svg", { class: "swatch", viewBox: "0 0 14 14", width: 14, height: 14, "aria-hidden": "true" }, mark());
  }
  function legend(items) {
    return h("ul", { class: "legend" }, items.filter(Boolean).map((it) =>
      h("li", {}, swatch(it.shape, it.color), h("span", {}, it.label), it.count != null ? h("span", { class: "legend-count" }, int(it.count)) : null)));
  }
  // options: ["a", ...] or [[value, label], ...] or [{ value, label }, ...]. Arrow keys move the choice.
  function segmented(options, value, onChange, opts = {}) {
    const items = options.map((o) => (Array.isArray(o) ? { value: o[0], label: o[1] } : typeof o === "object" ? o : { value: o, label: String(o) }));
    const group = h("div", { class: "seg", role: "radiogroup", "aria-label": opts.label || null });
    let current = value;
    const buttons = items.map((it, i) => h("button", {
      type: "button", role: "radio", class: "seg-option",
      onclick: () => choose(it.value, true),
      onkeydown: (e) => {
        const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
        if (!step) return;
        e.preventDefault();
        const next = items[(i + step + items.length) % items.length];
        choose(next.value, true);
        buttons[items.indexOf(next)].focus();
      },
    }, it.label));
    function sync() {
      buttons.forEach((b, i) => {
        const on = items[i].value === current;
        b.setAttribute("aria-checked", String(on));
        b.tabIndex = on ? 0 : -1;
      });
      if (!items.some((it) => it.value === current) && buttons[0]) buttons[0].tabIndex = 0;
    }
    function choose(v, fire) {
      if (v === current) return;
      current = v;
      sync();
      if (fire && onChange) onChange(v);
    }
    group.append(...buttons);
    sync();
    group.set = (v) => choose(v, false);
    Object.defineProperty(group, "value", { get: () => current });
    return group;
  }
  // spec: { id, label, min, max, step, value, format, onInput, hint }
  function slider(spec) {
    const fmt = spec.format || String;
    const id = spec.id || `slider-${++uid}`;
    const out = h("output", { for: id }, fmt(spec.value));
    const input = h("input", {
      type: "range", id, min: spec.min, max: spec.max, step: spec.step, value: spec.value,
      oninput: (e) => { out.textContent = fmt(+e.target.value); if (spec.onInput) spec.onInput(+e.target.value); },
    });
    const el = h("div", { class: "field" }, h("label", { for: id }, spec.label), out, input, spec.hint ? h("small", {}, spec.hint) : null);
    el.input = input;
    el.set = (v) => { input.value = v; out.textContent = fmt(v); };
    return el;
  }

  // ---------------------------------------------------------- claim drawer
  const drawer = document.getElementById("drawer");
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
      rec.status === "match" ? `Quote found verbatim in ${where} (${int(rec.record_chars)} characters fetched), checked ${DATA.checked_at}.` : `Quote check: ${rec.status}.`);
  }
  function claimBody(c, compact) {
    const parts = [
      h("header", {}, h("span", { class: "cid" }, c.id), h("span", { class: `tag ${c.kind}-kind` }, KIND[c.kind]),
        c.stance !== "context" ? h("span", { class: `tag ${c.stance}` }, STANCE[c.stance]) : null, c.nodes.map((n) => h("span", { class: "tag" }, n))),
      h("p", { class: "claim-statement" }, c.statement),
      c.quote ? h("blockquote", {}, "“" + c.quote + "”") : null,
      c.quote && c.locator ? h("p", { class: "meta" }, `Where: ${c.locator}.`) : null,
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
  let drawerReturn = null;
  function closeDrawer() {
    if (drawer.hidden) return;
    drawer.hidden = true;
    if (drawerReturn && drawerReturn.isConnected) drawerReturn.focus();
  }
  function openClaim(id) {
    const c = claimById.get(id);
    if (!c) return;
    drawerReturn = document.activeElement;
    drawer.replaceChildren(h("button", { class: "btn close", type: "button", onclick: closeDrawer }, "Close"), h("h3", {}, "Claim"), ...claimBody(c, false));
    drawer.hidden = false;
    drawer.querySelector(".close").focus();
  }
  const cite = (id) => h("button", { class: "cite", type: "button", "data-claim": id }, id);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeDrawer(); tip.hide(); } });
  document.addEventListener("click", (e) => {
    const button = e.target.closest(".cite");
    if (button) { openClaim(button.dataset.claim); e.stopPropagation(); }
    else if (!drawer.hidden && !e.target.closest("#drawer")) closeDrawer();
  });

  Object.assign(WB, {
    DATA, C, h, s, pct, num, int,
    scenario: (key) => scenarioByKey.get(key), claim: (id) => claimById.get(id), METHOD, STANCE, KIND, BASIS,
    figure, dataTable, register, fig, names: () => [...registry.keys()], errors, onError: (fn) => { errorListeners.add(fn); return () => errorListeners.delete(fn); }, reportError,
    mount, plot, scale, ticks, axis, refLine, measure, tip, tipText,
    color, ramp, inkOn, canvas, rng, onTheme, isDark, inView,
    legend, swatch, segmented, slider,
    openClaim, closeDrawer, claimBody, cite,
  });
  Object.defineProperty(WB, "reducedMotion", { get: () => motionQuery.matches, enumerable: true });
})();
