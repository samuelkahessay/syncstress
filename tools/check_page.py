"""Open the workbench page in headless Chromium and check every route draws.

Builds the page to a temporary folder, then loads each route (the seven tabs and the figure gallery) in light and
dark at 1400 px, the overview and gallery at 390 px, and the overview with no ?theme so the system's dark setting
decides. Every load tells the page the system prefers dark. Each load reads the DOM and writes a full-page screenshot
to --out. A load fails when the page logs anything to the console, asks the network for anything, shows a figure
error, leaves a plot undrawn, draws the wrong theme, or lacks the content that route always has. The gallery must
also say "0 figure errors". Two more loads run tools/kit_check.js inside a copy of the page, one light and one dark
with reduced motion; it exercises every member of window.WB and must report "KIT OK".

Chromium is $CHROME, else the newest chrome-headless-shell that Playwright cached; with neither, the check is skipped.
It runs as one process, driven over its DevTools pipe with the standard library only.

    uv run python tools/check_page.py --out <folder> [--height 1000]
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import json
import os
import re
import select
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from syncstress import workbench

PLAYWRIGHT_CACHE = Path.home() / "Library" / "Caches" / "ms-playwright"
KIT_CHECK = Path(__file__).with_name("kit_check.js")
# kit_check.js asks for a figure that does not exist, to see the kit report it; that report is expected.
KIT_EXPECTED_CONSOLE = '[kit-check-missing]'

# Text or markup each route always contains once its view has rendered.
EXPECTED = {
    "overview": ["How this was checked", "Synthetic data only.", "Nothing here shows the published finding is wrong.", 'class="tile"',
                 *(f'id="{name}"' for name in ("dyad-trace", "published-fan", "reliability-cloud", "cohort-rain", "hidden-dose", "impostors", "power-landscape", "decision-rule")),
                 "Figure 8"],
    "evidence": ["Evidence map", 'class="claim"', 'id="claim-map"'],
    "published": ["What the published numbers imply", "Inputs, each tied to where it is printed", 'id="published-fan"', 'id="retrodesign"', 'id="variance-u"'],
    "design": ["Causal design", 'class="dag wb-svg"', 'id="causal-diagram"', "Every edge, with what supports it"],
    "stress": ["Stress test on synthetic cohorts", 'id="world-matrix"', 'id="cohort-rain"', 'id="hidden-dose"', 'id="impostors"', 'id="decision-rule"'],
    "calculator": ["Design calculator", 'id="power-landscape"', 'id="reliability-cloud"', "Usable recording per dyad", "Dyads needed for 80% power"],
    "documents": ["Reviewer brief", 'class="doc"'],
    "gallery": ["0 figure errors", 'class="gallery-name"'],
    "kit": ["KIT OK"],
}
NARROW_ROUTES = ("overview", "gallery")
LOCAL_SCHEMES = {"file", "data", "blob", "about"}
MAX_SHOT_HEIGHT = 8000


@dataclass(frozen=True)
class Load:
    route: str  # a key of EXPECTED; "kit" loads the overview of the page copy that runs kit_check.js
    theme: str  # "light" or "dark" for ?theme=, or "system" for none
    width: int
    reduced_motion: bool = False

    @property
    def name(self) -> str:
        return f"{self.route}-{self.theme}-{self.width}" + ("-reduced-motion" if self.reduced_motion else "")

    @property
    def hash(self) -> str:
        return "overview" if self.route == "kit" else self.route


def find_chromium() -> Path | None:
    if os.environ.get("CHROME"):
        return Path(os.environ["CHROME"])
    shells = PLAYWRIGHT_CACHE.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")
    versioned = [(int(m.group(1)), p) for p in shells if (m := re.search(r"chromium_headless_shell-(\d+)", str(p)))]
    return max(versioned)[1] if versioned else None


def _visible_markup(dom: str) -> str:
    """The DOM without the page's own CSS, scripts and data, which mention class names as text."""
    return re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", dom, flags=re.S | re.I)


def problems(load: Load, dom: str, console: list[str]) -> list[str]:
    found = [f"console: {line}" for line in console if not (load.route == "kit" and KIT_EXPECTED_CONSOLE in line)]
    markup = _visible_markup(dom)
    if not markup.strip():
        return found + ["the DOM dump is empty"]
    if load.theme == "dark" and 'data-theme="dark"' not in markup:
        found.append("?theme=dark did not set data-theme on <html>")
    if re.search(r'class="[^"]*\bfig-error\b', markup):
        box = re.search(r'class="[^"]*\bfig-error\b[^>]*>(.*?)</div>', markup, re.S).group(1)
        found.append("a figure error is on the page: " + " ".join(re.sub(r"<[^>]+>", " ", box).split()))
    for tag in re.findall(r'<div\b[^>]*class="[^"]*\bwb-mount\b[^"]*"[^>]*>', markup):
        if not re.search(r'data-width="\d+"', tag):
            found.append(f"a plot was never drawn: {tag[:120]}")
    for text in EXPECTED[load.route]:
        if text not in markup:
            found.append(f"missing expected content: {text}")
    if load.route == "kit" and (verdict := re.search(r'<pre id="kit-check">(.*?)</pre>', markup, re.S)) and "KIT FAIL" in verdict.group(1):
        found.extend("kit: " + line for line in verdict.group(1).splitlines()[1:])
    return found


class DevTools:
    """Chromium over its DevTools pipe: commands go in on fd 3, replies and events come back on fd 4, as NUL-ended JSON.

    Frames run in real time, so ResizeObserver and IntersectionObserver callbacks arrive as they would for a reader.
    """

    def __init__(self, chromium: Path, profile: Path):
        to_chrome, self._send_fd = os.pipe()
        self._recv_fd, from_chrome = os.pipe()

        def wire() -> None:  # in the child, before exec; os.dup2 leaves the copies inheritable
            a, b = os.dup(to_chrome), os.dup(from_chrome)
            os.dup2(a, 3)
            os.dup2(b, 4)

        self.proc = subprocess.Popen(
            [str(chromium), "--headless", "--remote-debugging-pipe", "--hide-scrollbars", f"--user-data-dir={profile}", "about:blank"],
            preexec_fn=wire, close_fds=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        os.close(to_chrome)
        os.close(from_chrome)
        self._buffer = b""
        self._next_id = 0
        self.events: list[dict] = []

    def _read(self, deadline: float) -> dict:
        while b"\0" not in self._buffer:
            if not select.select([self._recv_fd], [], [], max(0.0, deadline - time.monotonic()))[0]:
                raise TimeoutError("Chromium did not answer in time")
            chunk = os.read(self._recv_fd, 1 << 16)
            if not chunk:
                raise EOFError("Chromium closed the DevTools pipe")
            self._buffer += chunk
        message, self._buffer = self._buffer.split(b"\0", 1)
        return json.loads(message)

    def call(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = 30) -> dict:
        self._next_id += 1
        message = {"id": self._next_id, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        data = json.dumps(message).encode() + b"\0"
        while data:
            data = data[os.write(self._send_fd, data):]
        deadline = time.monotonic() + timeout
        while True:
            reply = self._read(deadline)
            if reply.get("id") != self._next_id:
                self.events.append(reply)
            elif "error" in reply:
                raise RuntimeError(f"{method}: {reply['error'].get('message')}")
            else:
                return reply["result"]

    def wait_for(self, session: str, method: str, timeout: float = 30) -> None:
        deadline = time.monotonic() + timeout
        while not any(e.get("sessionId") == session and e.get("method") == method for e in self.events):
            self.events.append(self._read(deadline))

    def evaluate(self, session: str, expression: str, timeout: float = 30):
        result = self.call("Runtime.evaluate", {"expression": expression, "awaitPromise": True, "returnByValue": True}, session, timeout)
        if "exceptionDetails" in result:
            raise RuntimeError(f"evaluate failed: {result['exceptionDetails'].get('text')}")
        return result["result"].get("value")

    def close(self) -> None:
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        os.close(self._send_fd)
        os.close(self._recv_fd)


# Resolves once the view has settled: the kit check has written its verdict, then two frames have painted.
SETTLED = """new Promise((done) => {
  const start = performance.now();
  (function poll() {
    const ready = %s && performance.now() - start > 300;
    if (ready) requestAnimationFrame(() => requestAnimationFrame(() => done(true)));
    else setTimeout(poll, 50);
  })();
})"""

# What the reader's settings did: whether the page drew dark, with the dark tokens, and saw reduced motion.
PROBE = """(() => {
  const root = document.documentElement, plane = () => getComputedStyle(root).getPropertyValue("--plane").trim();
  const now = plane(), set = root.dataset.theme;
  root.dataset.theme = "dark";
  const dark = plane();
  if (set === undefined) delete root.dataset.theme; else root.dataset.theme = set;
  return { isDark: WB.isDark(), darkTokens: now === dark, reducedMotion: WB.reducedMotion, width: innerWidth };
})()"""


def _first_line(text: str) -> str:
    """An error's message without its stack."""
    return text.strip().split("\n", 1)[0]


def _console_line(event: dict) -> str | None:
    method, params = event.get("method"), event.get("params", {})
    if method == "Runtime.consoleAPICalled":
        text = " ".join(str(a.get("value", a.get("description", ""))) for a in params.get("args", []))
        return f"console.{params.get('type')}: {_first_line(text)}"
    if method == "Runtime.exceptionThrown":
        details = params.get("exceptionDetails", {})
        return "uncaught: " + _first_line(details.get("exception", {}).get("description", details.get("text", "")))
    if method == "Log.entryAdded" and params.get("entry", {}).get("level") == "error":
        return "log: " + params["entry"].get("text", "")
    return None


def _request_url(event: dict) -> str | None:
    if event.get("method") != "Network.requestWillBeSent":
        return None
    url = event["params"]["request"]["url"]
    return None if url.split(":", 1)[0] in LOCAL_SCHEMES else url


def run(browser: DevTools, page: Path, load: Load, out: Path, height: int) -> list[str]:
    if load.route == "kit":
        page = page.with_name("kit.html")
    query = "" if load.theme == "system" else f"?theme={load.theme}"
    target = browser.call("Target.createTarget", {"url": "about:blank"})["targetId"]
    session = browser.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
    try:
        for domain in ("Page", "Runtime", "Log", "Network"):
            browser.call(f"{domain}.enable", session=session)
        # The reader's system asks for dark, so a light load also proves that ?theme=light overrides it.
        browser.call("Emulation.setEmulatedMedia", {"features": [
            {"name": "prefers-color-scheme", "value": "dark"},
            {"name": "prefers-reduced-motion", "value": "reduce" if load.reduced_motion else "no-preference"},
        ]}, session)
        browser.call("Emulation.setDeviceMetricsOverride", {"width": load.width, "height": height, "deviceScaleFactor": 1, "mobile": False}, session)
        browser.call("Page.navigate", {"url": f"{page.as_uri()}{query}#{load.hash}"}, session)
        browser.wait_for(session, "Page.loadEventFired")
        ready = "document.getElementById('kit-check') !== null" if load.route == "kit" else "true"
        browser.evaluate(session, SETTLED % ready)
        dom = browser.evaluate(session, "document.documentElement.outerHTML")
        full = min(browser.evaluate(session, "document.documentElement.scrollHeight"), MAX_SHOT_HEIGHT)
        shot = browser.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True,
                                                       "clip": {"x": 0, "y": 0, "width": load.width, "height": full, "scale": 1}}, session)
        (out / f"{load.name}.png").write_bytes(base64.b64decode(shot["data"]))
        probe = browser.evaluate(session, PROBE)
    except (RuntimeError, TimeoutError, EOFError) as err:
        return [f"the load did not finish: {err}"]
    finally:
        mine = [e for e in browser.events if e.get("sessionId") == session]
        browser.events = [e for e in browser.events if e.get("sessionId") != session]
        with contextlib.suppress(RuntimeError, TimeoutError, EOFError):
            browser.call("Target.closeTarget", {"targetId": target}, timeout=10)
    console = [line for e in mine if (line := _console_line(e))]
    found = problems(load, dom, console)
    found += [f"the page asked the network for {url}" for e in mine if (url := _request_url(e))]
    dark = load.theme in ("dark", "system")
    if probe["isDark"] != dark or probe["darkTokens"] != dark:
        found.append(f"expected the {'dark' if dark else 'light'} theme, got isDark={probe['isDark']}, dark tokens={probe['darkTokens']}")
    if probe["reducedMotion"] != load.reduced_motion:
        found.append(f"WB.reducedMotion is {probe['reducedMotion']} with prefers-reduced-motion {'on' if load.reduced_motion else 'off'}")
    if probe["width"] != load.width:
        found.append(f"the viewport is {probe['width']} px wide, not {load.width}")
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, required=True, help="folder for the screenshots")
    ap.add_argument("--height", type=int, default=1000, help="viewport height in pixels; screenshots take the whole page")
    args = ap.parse_args()
    chromium = find_chromium()
    if chromium is None or not chromium.exists():
        print("check_page: skipped, no Chromium found (set CHROME or install Playwright's chrome-headless-shell)")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    # The dark loads run with reduced motion, so their screenshots show the cohort dots where they land.
    loads = [Load(route, theme, 1400, reduced_motion=theme == "dark") for route in EXPECTED if route != "kit" for theme in ("light", "dark")]
    loads += [Load(route, theme, 390) for route in NARROW_ROUTES for theme in ("light", "dark")]
    loads += [Load("overview", "system", 1400), Load("kit", "light", 1400), Load("kit", "dark", 1400, reduced_motion=True)]
    with tempfile.TemporaryDirectory() as tmp:
        page = workbench.build(Path(tmp) / "index.html")
        head, tail = page.read_text().rsplit("</body>", 1)
        page.with_name("kit.html").write_text(f"{head}<script>{KIT_CHECK.read_text()}</script>\n</body>{tail}")
        browser = DevTools(chromium, Path(tmp) / "profile")
        try:
            results = [run(browser, page, load, args.out, args.height) for load in loads]
        finally:
            browser.close()
    failed = 0
    for load, found in zip(loads, results, strict=True):
        print(f"{'FAIL' if found else 'ok  '} {load.name}")
        for line in found:
            print(f"     {line}")
        failed += bool(found)
    print(f"{len(loads) - failed} of {len(loads)} loads passed; screenshots in {args.out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
