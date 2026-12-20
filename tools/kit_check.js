// Exercises every member of window.WB in a real browser. tools/check_page.py appends this script to a copy of the
// page, loads it on the overview, and reads the verdict it writes into <pre id="kit-check">.
(async function () {
  const failures = [];
  const check = (name, ok, detail) => { if (!ok) failures.push(name + (detail != null ? `: ${detail}` : "")); };
  const throws = (fn) => { try { fn(); return false; } catch (e) { return true; } };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const root = document.documentElement;
  const startTheme = root.dataset.theme;
  const errorsBefore = WB.errors.length;
  try {
    const members = ["DATA", "C", "h", "s", "pct", "num", "int", "scenario", "claim", "METHOD", "STANCE", "KIND", "BASIS",
      "figure", "dataTable", "register", "fig", "names", "errors", "onError", "reportError",
      "mount", "plot", "scale", "ticks", "axis", "refLine", "measure", "tip", "tipText",
      "color", "ramp", "inkOn", "canvas", "rng", "onTheme", "isDark", "inView", "reducedMotion",
      "legend", "swatch", "segmented", "slider", "openClaim", "closeDrawer", "claimBody", "cite"];
    check("members", members.every((m) => m in WB), members.filter((m) => !(m in WB)).join(", "));
    check("C is SyncCalc", WB.C === window.SyncCalc);

    // builders and formatters
    check("h uses text, not markup", WB.h("p", {}, "<b>x</b>").innerHTML === "&lt;b&gt;x&lt;/b&gt;");
    check("s makes SVG", WB.s("circle", { r: 2 }).namespaceURI === "http://www.w3.org/2000/svg");
    check("pct", WB.pct(-0.05) === "\u22125%" && WB.pct(0.1234, 1) === "12.3%" && WB.pct(null) === "–", WB.pct(-0.05));
    check("num", WB.num(-1.5, 1) === "\u22121.5" && WB.num(-0.001, 2) === "0.00" && WB.num(0.15) === "0.15", WB.num(-0.001, 2));
    check("int", WB.int(14300) === "14,300", WB.int(14300));

    // lookups
    check("scenario", WB.scenario("published_signal") && WB.scenario("published_signal").key === "published_signal");
    check("claim", WB.claim(WB.DATA.claims[0].id) === WB.DATA.claims[0]);
    check("METHOD", Object.values(WB.METHOD).every((m) => m.label && m.description));
    check("BASIS", ["published", "synthetic", "formula", "illustration", "example", "evidence"].every((k) => WB.BASIS[k] && WB.BASIS[k].label));
    check("STANCE and KIND label every claim", WB.DATA.claims.every((c) => WB.STANCE[c.stance] && WB.KIND[c.kind]));

    // scales and ticks
    const lin = WB.scale.linear(0, 10, 100, 200), sq = WB.scale.sqrt(0, 100, 0, 10);
    check("scale.linear", lin(5) === 150 && lin.invert(150) === 5);
    check("scale.sqrt", Math.abs(sq(25) - 5) < 1e-12 && Math.abs(sq.invert(5) - 25) < 1e-9);
    check("ticks", JSON.stringify(WB.ticks(0, 1, 5)) === "[0,0.2,0.4,0.6,0.8,1]" && WB.ticks(-1.2, 1.2, 5).includes(0), JSON.stringify(WB.ticks(0, 1, 5)));

    // figure frame and registry
    check("figure throws without basis", throws(() => WB.figure({ id: "k1", title: "t", body: WB.h("div") })));
    check("figure throws on unknown basis", throws(() => WB.figure({ id: "k2", basis: "vibes", title: "t", body: WB.h("div") })));
    const frame = WB.figure({ id: "k3", basis: "formula", number: 4, title: "Title", deck: "Deck", note: "Note", controls: WB.h("span", {}, "c"), legend: WB.h("span", {}, "l"),
      body: WB.h("div", {}, "body"), table: () => ({ columns: ["a", "b"], rows: [[1, "x"], [2, "y"]] }) });
    check("figure chip", frame.querySelector(".basis-chip svg") && frame.querySelector(".basis-chip").textContent === WB.BASIS.formula.label);
    check("figure number", frame.querySelector(".fig-num").textContent === "Figure 4");
    check("figure parts", [".fig-title", ".fig-deck", ".fig-controls", ".fig-body", ".fig-legend", ".fig-note"].every((q) => frame.querySelector(q)));
    check("figure table", frame.querySelector("details.fig-table summary").textContent === "View as table" && frame.querySelectorAll("details.fig-table tbody tr").length === 2);
    WB.register("kit-check-figure", () => frame);
    check("register and fig", WB.fig("kit-check-figure") === frame && WB.names().includes("kit-check-figure"));
    check("register rejects a duplicate name", throws(() => WB.register("kit-check-figure", () => frame)));
    let heard = 0;
    const unhear = WB.onError(() => { heard += 1; });
    const broken = WB.fig("kit-check-missing");
    check("fig records an error", broken.classList.contains("fig-error") && WB.errors.length === errorsBefore + 1 && heard === 1);
    unhear();
    WB.reportError("kit-check-missing", new Error("reported on purpose"));
    check("onError unsubscribes, reportError records", heard === 1 && WB.errors.length === errorsBefore + 2);
    WB.errors.splice(errorsBefore);
    const table = WB.dataTable({ columns: ["name", "value"], rows: [["a", 0.5], ["b", 1.25]], caption: "cap" });
    check("dataTable", table.querySelectorAll("tbody tr").length === 2 && table.querySelector("caption").textContent === "cap" && table.querySelector("td.num"));

    // chrome on a plot
    const p = WB.plot(400, 200, { l: 40 });
    const x = WB.scale.linear(-1, 1, p.x0, p.x1), y = WB.scale.linear(0, 1, p.y0, p.y1);
    WB.axis.x(p.svg, x, { y: p.y0, ticks: [-1, 0, 1], label: "x" });
    WB.axis.y(p.svg, y, { x: p.x0, right: p.x1, ticks: 4, label: "y" });
    WB.refLine(p.svg, { x, at: -0.15, from: p.y0, to: p.y1, name: "truth" });
    check("axis.x", p.svg.querySelectorAll(".axis-x text").length === 4);
    check("axis.y", p.svg.querySelectorAll(".axis-y .grid").length === WB.ticks(0, 1, 4).length);
    check("refLine", p.svg.querySelector(".ref-line text").textContent === "truth \u22120.15");
    check("measure", WB.measure("wide text", 12) > WB.measure("w", 12) && WB.measure("w", 12) > 0);

    // tooltip, by pointer and by keyboard focus
    const target = WB.h("button", { type: "button" }, "t");
    document.body.append(target);
    WB.tip.bind(target, () => WB.tipText("tip", "text"));
    const tipEl = document.getElementById("tip");
    target.focus();
    check("tip on focus, with tipText", !tipEl.hidden && tipEl.textContent === "tiptext" && tipEl.querySelector("strong").textContent === "tip");
    target.blur();
    check("tip hides on blur", tipEl.hidden);
    WB.tip.show({ clientX: 20, clientY: 20 }, WB.h("strong", {}, "shown"));
    check("tip.show", !tipEl.hidden && tipEl.textContent === "shown");
    WB.tip.hide();
    check("tip.hide", tipEl.hidden);
    target.remove();

    // colour, in this theme and the other
    const dark = WB.isDark();
    check("color", /^#[0-9a-f]{6}$/i.test(WB.color("series-1")) && WB.color("series-1") === (dark ? "#338ced" : "#257de0"), WB.color("series-1"));
    check("ramp ends are the CSS steps", WB.ramp("blue", 0) === WB.color("seq-blue-0") && WB.ramp("orange", 1) === WB.color("seq-orange-6"));
    check("ramp clamps", WB.ramp("blue", -3) === WB.ramp("blue", 0) && WB.ramp("blue", 7) === WB.ramp("blue", 1));
    check("ramp rejects an unknown name", throws(() => WB.ramp("rainbow", 0.5)));
    check("inkOn", WB.inkOn("#ffffff") === "#0b0b0b" && WB.inkOn("#0e3d7e") === "#ffffff");

    // canvas, random numbers, motion
    const cv = WB.canvas(100, 50);
    check("canvas", cv.el.style.width === "100px" && cv.el.width === Math.round(100 * (window.devicePixelRatio || 1)) && cv.ctx);
    const a = WB.rng(7), b = WB.rng(7), c = WB.rng(8);
    const seqA = [a.uniform(), a.normal(), a.normal()], seqB = [b.uniform(), b.normal(), b.normal()];
    check("rng is deterministic", JSON.stringify(seqA) === JSON.stringify(seqB) && c.uniform() !== seqA[0] && seqA.every(Number.isFinite));
    check("reducedMotion", typeof WB.reducedMotion === "boolean");

    // controls
    const legend = WB.legend([{ label: "One", color: "var(--series-1)", shape: "dot", count: 3 }, { label: "Two", shape: "dash" }]);
    check("legend", legend.querySelectorAll("li").length === 2 && legend.querySelector(".legend-count").textContent === "3" && legend.querySelector("svg"));
    check("swatch", ["rect", "line", "dash", "dot", "ring", "square", "diamond"].every((shape) => WB.swatch(shape, "var(--series-1)").namespaceURI === "http://www.w3.org/2000/svg"));
    let picked = null;
    const seg = WB.segmented([["a", "A"], ["b", "B"], ["c", "C"]], "a", (v) => { picked = v; });
    document.body.append(seg);
    seg.querySelectorAll("button")[1].click();
    check("segmented click", picked === "b" && seg.querySelectorAll("button")[1].getAttribute("aria-checked") === "true");
    seg.querySelectorAll("button")[1].dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    check("segmented arrow keys", picked === "c" && document.activeElement === seg.querySelectorAll("button")[2]);
    seg.remove();
    let slid = null;
    const sl = WB.slider({ label: "S", min: 0, max: 10, step: 1, value: 2, format: (v) => v + " u", onInput: (v) => { slid = v; } });
    sl.input.value = "7";
    sl.input.dispatchEvent(new Event("input"));
    check("slider", slid === 7 && sl.querySelector("output").textContent === "7 u");

    // evidence drawer
    const drawer = document.getElementById("drawer"), id = WB.DATA.claims[0].id;
    const button = WB.cite(id);
    document.body.append(button);
    button.click();
    check("cite opens the drawer", !drawer.hidden && drawer.textContent.includes(id));
    WB.closeDrawer();
    WB.openClaim(id);
    check("openClaim", !drawer.hidden);
    const body = WB.claimBody(WB.DATA.claims[0], true);
    check("claimBody", [].concat(body).some((node) => node.textContent && node.textContent.includes(WB.DATA.claims[0].statement.slice(0, 20))));
    WB.closeDrawer();
    check("drawer closes", drawer.hidden);
    button.remove();

    // mount draws at the container's width, redraws on a width change and on a theme change
    const box = WB.h("div", { style: "width: 321px" });
    document.body.append(box);
    let draws = 0, lastWidth = 0;
    WB.mount(box, (w) => { draws += 1; lastWidth = w; return WB.h("div", { class: "kit-drawn" }, String(w)); });
    await sleep(100);
    check("mount draws at width", lastWidth === 321 && box.dataset.width === "321" && box.querySelector(".kit-drawn"), lastWidth);
    box.style.width = "250px";
    await sleep(100);
    check("mount redraws on resize", lastWidth === 250, lastWidth);
    let themeSeen = null;
    const stop = WB.onTheme((t) => { themeSeen = t; });
    const before = draws;
    root.dataset.theme = dark ? "light" : "dark";
    await sleep(50);
    check("onTheme fires", themeSeen === (dark ? "light" : "dark"), themeSeen);
    check("mount redraws on theme", draws > before);
    check("color follows the theme", WB.color("series-1") === (dark ? "#257de0" : "#338ced"), WB.color("series-1"));
    stop();
    if (startTheme) root.dataset.theme = startTheme; else delete root.dataset.theme;
    await sleep(50);
    box.remove();

    // inView calls back once the element is on screen
    let seen = 0;
    const spot = WB.h("div", { style: "position: fixed; top: 0; left: 0; width: 10px; height: 10px" });
    document.body.append(spot);
    WB.inView(spot, () => { seen += 1; });
    await sleep(100);
    check("inView", seen === 1, seen);
    spot.remove();

    check("no errors raised", WB.errors.length === errorsBefore, JSON.stringify(WB.errors.slice(errorsBefore)));
  } catch (err) {
    failures.push(`threw: ${err && err.stack ? err.stack : err}`);
  }
  document.body.append(WB.h("pre", { id: "kit-check" }, failures.length ? "KIT FAIL\n" + failures.join("\n") : "KIT OK"));
})();
