"""The web view on a phone: an audit in headless Chromium at two Android sizes (360×780 and 412×915).

On every page and every sheet (a note, its editor, the filters, the scratchpad, the ⋯ menu):
  - nothing scrolls sideways but what is made to (the kanban's columns, a timeline, a wide formula);
  - every control on screen is a 44 px touch target (Apple's 44 pt, Material's 48 dp, WCAG 2.5.5),
    the marks of a drawing (the tree's notes, the calendar's bars) at least 24 px (WCAG 2.5.8),
    links inside running text excepted (WCAG's inline exception);
  - every field's text is at least 16 px;
  - an icon alone in its button sits at the button's centre;
  - the app's own bars leave the content at least all but 128 px of the screen;
  - every page is a labelled button on screen;
  - the phone's Back closes what is open (a note, the note it came from first, the filters, the
    scratchpad), and never leaves the page.
No script error on any screen. It needs Chromium (Playwright's, or RFT_CHROME) and the websocket-client
module, and skips without them. RFT_PHONE_SHOTS=<dir> also saves a screenshot of each screen.

    python3 -m unittest tests.test_phone -v
"""
import base64
import datetime
import glob
import json
import os
import re
import select
import shutil
import subprocess
import sys
import time
import unittest
import urllib.request
from pathlib import Path

try:
    import websocket  # websocket-client
except ImportError:  # pragma: no cover
    websocket = None

sys.path.insert(0, str(Path(__file__).resolve().parent))
import procs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SIZES = [(360, 780), (412, 915)]


def find_chrome():
    if os.environ.get("RFT_CHROME"):
        return os.environ["RFT_CHROME"]
    found = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux/chrome")))
    if found:
        return found[-1]
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(name):
            return shutil.which(name)
    return None


CHROME = find_chrome()

# --------------------------------------------------------------------------- the audit, in the page

AUDIT_JS = r"""
(() => {
  const W = innerWidth, H = innerHeight, out = []
  // what is made to scroll sideways
  const HSCROLL = '.kb-cols, .cal-body, .tl-scroll, .cal-deadlines, #note pre, #note .katex-display, #note .table-wrap, .ms-thread pre, .drawer-actions, .sl-thumbs, .CodeMirror, .jobs-list, .jobs-tabs'
  // links inside running text: WCAG 2.5.8's inline exception
  const INLINE = '#note a, .t-text a, .fn-pop a, .drawer-origin a, .drawer-superseded a, .art-summary a, .drawer-concept a, .drawer-code a, .ms-empty a, .art-state a, .hint a, .editor-hint a, .edit-nokey a'
  // the marks of a drawing: 24 px
  const DENSE = '#canvas g.node, #canvas g.fold, #canvas .badge, #concept-canvas .cnode, #concept-canvas .cfocus, .cal-body *'
  const SKIP = '.CodeMirror *, #tooltip, #tooltip *, iframe'
  const shown = el => {
    if (el.closest('[hidden]')) return false
    if (el.checkVisibility && !el.checkVisibility({ checkVisibilityCSS: true })) return false
    const r = el.getBoundingClientRect()
    return r.width > 0 && r.height > 0
  }
  const name = el => {
    const t = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder') || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 28)
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''
    return `${el.id ? '#' + el.id : el.tagName.toLowerCase() + cls}${t ? ` "${t}"` : ''}`
  }
  const inScroller = el => Boolean(el.parentElement && el.parentElement.closest(HSCROLL))
  // on top at its centre (what a tap there reaches), its centre brought into the screen
  const reachable = el => {
    const r = el.getBoundingClientRect()
    const x = Math.min(Math.max(r.left + r.width / 2, 1), W - 1), y = Math.min(Math.max(r.top + r.height / 2, 1), H - 1)
    const hit = document.elementFromPoint(x, y)
    return Boolean(hit && (hit === el || el.contains(hit) || hit.contains(el) || (hit.closest('label') && hit.closest('label') === el.closest('label'))))
  }

  if (document.documentElement.scrollWidth > W + 1) out.push(`the page scrolls sideways (${document.documentElement.scrollWidth} px wide)`)
  for (const el of document.querySelectorAll('body *')) {
    if (el.matches(SKIP) || el.matches(HSCROLL) || !shown(el)) continue
    const s = getComputedStyle(el)
    if ((s.overflowX === 'auto' || s.overflowX === 'scroll') && el.scrollWidth > el.clientWidth + 2) out.push(`${name(el)} scrolls sideways (${el.scrollWidth} in ${el.clientWidth} px)`)
  }

  const CONTROLS = 'button, a[href], a[title], input:not([type=hidden]), select, textarea, summary, [role=tab], [role=button], [role=radio], [tabindex="0"], label, #canvas g.node, #canvas g.fold, #concept-canvas .cnode, #concept-canvas .cfocus'
  for (const el of document.querySelectorAll(CONTROLS)) {
    if (el.matches(SKIP) || el.matches(INLINE) || !shown(el)) continue
    if (el.tagName === 'LABEL' && !el.querySelector('input[type=checkbox], input[type=radio]')) continue
    if (el.matches('input[type=checkbox], input[type=radio]') && el.closest('label')) continue // its label is the target
    if (el.matches('input, select, textarea') && el.closest('label') && !el.closest('label').querySelector('input[type=checkbox], input[type=radio]')) { /* a field in a label: its own target */ }
    const r = el.getBoundingClientRect()
    const off = r.right > W + 1 || r.left < -1 || r.top < -1 || r.bottom > H + 1
    if (off && !inScroller(el) && !el.closest('#canvas, #concept-canvas, #drawer, #filters, #pad, #inbox, #reading, #jobs, .kb-cols, .cal-body, .ms-body, .sl-body, #kanban, #calendar, #manuscript, #slides, #legend, #bar-more')) {
      out.push(`${name(el)} is off the screen (x ${Math.round(r.left)}–${Math.round(r.right)}, y ${Math.round(r.top)}–${Math.round(r.bottom)})`)
      continue
    }
    if (r.right > W + 1 && !inScroller(el)) { out.push(`${name(el)} is cut at the right edge (x ${Math.round(r.left)}–${Math.round(r.right)})`); continue }
    if (off || !reachable(el)) continue // scrolled away, or under a sheet: not a target now
    const min = el.matches(DENSE) || el.closest('.cal-body') ? 24 : 44
    // an SVG group's own box is its drawing; a fold handle's target is its widest circle
    let w = r.width, h = r.height
    if (w < min - 0.5 || h < min - 0.5) out.push(`${name(el)} is ${Math.round(w)}×${Math.round(h)} px (< ${min})`)
  }

  // an icon alone in its button (a badge or a dot on it aside): at its centre, though the button is wider than the icon
  const pseudo = (el, p) => { const s = getComputedStyle(el, p); return !/^(none|normal)$/.test(s.content) && s.position !== 'absolute' }
  for (const el of document.querySelectorAll('button, a.icon-btn')) {
    if (el.matches(SKIP) || !shown(el) || !reachable(el)) continue
    const kids = [...el.children].filter(k => shown(k) && getComputedStyle(k).position !== 'absolute')
    if (!kids.length || kids.some(k => k.tagName.toLowerCase() !== 'svg') || pseudo(el, '::before') || pseudo(el, '::after')) continue
    if ([...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue
    const r = el.getBoundingClientRect(), ks = kids.map(k => k.getBoundingClientRect())
    const dx = (Math.min(...ks.map(k => k.left)) + Math.max(...ks.map(k => k.right))) / 2 - (r.left + r.width / 2)
    const dy = (Math.min(...ks.map(k => k.top)) + Math.max(...ks.map(k => k.bottom))) / 2 - (r.top + r.height / 2)
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) out.push(`${name(el)}: its icon is ${dx.toFixed(1)}, ${dy.toFixed(1)} px off the button's centre`)
  }

  for (const el of document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), select, textarea')) {
    if (el.matches(SKIP) || !shown(el) || !reachable(el)) continue
    const px = parseFloat(getComputedStyle(el).fontSize)
    if (px < 15.5) out.push(`${name(el)}: text ${px} px (< 16)`)
  }

  const main = document.querySelector('main').getBoundingClientRect()
  const tabs = [...document.querySelectorAll('[data-show]')]
  const tabsTop = Math.min(...tabs.filter(shown).map(t => t.getBoundingClientRect().top), H)
  const content = Math.min(main.bottom, tabsTop >= main.top + 40 ? tabsTop : main.bottom) - main.top
  if (H - content > 128) out.push(`the app's bars take ${Math.round(H - content)} px of ${H} (> 128)`)

  for (const t of tabs) {
    if (!shown(t)) { out.push(`page ${t.dataset.show}: no button on screen`); continue }
    const r = t.getBoundingClientRect()
    if (r.right > W + 1 || r.left < -1 || r.bottom > H + 1 || r.top < -1) out.push(`page ${t.dataset.show}: its button is off the screen`)
    const label = (t.innerText || '').trim() || (getComputedStyle(t, '::after').content || '').replace(/^none$|^normal$|^""$/, '')
    if (!label) out.push(`page ${t.dataset.show}: its button has no visible name`)
  }
  return out
})()
"""

# --------------------------------------------------------------------------- the page's states

READY = "document.querySelectorAll('#nodes g.node').length > 0"


def page(v):
    return f"document.querySelector('[data-show={v}]').click()"


def tap_node(note_id, ctrl=False):
    return ("(() => { const g = [...document.querySelectorAll('#nodes g.node')].find(n => n.__data__ && n.__data__.data.id === %s);"
            " g.dispatchEvent(new MouseEvent('click', { bubbles: true, ctrlKey: %s })); })()" % (json.dumps(note_id), "true" if ctrl else "false"))


# the middle of a note's node on the canvas, where a mouse clicks it
NODE_AT = ("(() => { const g = [...document.querySelectorAll('#nodes g.node')].find(n => n.__data__ && n.__data__.data.id === %s);"
           " const r = [...g.querySelectorAll('circle, path, polygon')].map(e => e.getBoundingClientRect()).find(r => r.width > 0);"
           " return [r.left + r.width / 2, r.top + r.height / 2] })()")


OPEN_MENU = "(() => { const b = document.getElementById('bar-more-toggle'); if (b) b.click() })()"
# the queue's button, as web/queue.js shows it where the queue runs (the test's server has no queue), with its count
QUEUE_BUTTON = ("(() => { document.getElementById('jobs-toggle').hidden = false;"
                " const b = document.getElementById('jobs-badge'); b.textContent = '17'; b.hidden = false })()")
# the Manuscript's document compiled and its PDF pane open
MS_PDF = [page("manuscript"), "document.querySelector('[data-ms-level=documents]').click()",
          "(() => { const s = document.getElementById('ms-doc'); s.value = 'two-pages'; s.dispatchEvent(new Event('change', { bubbles: true })) })()",
          "document.querySelector('.phone-panes[data-for=ms-body] [data-pane=pdf]').click()",
          "document.getElementById('ms-compile').click()",
          "new Promise(done => { const t0 = Date.now(), t = setInterval(() => { if (document.querySelector('#ms-pdf-pages canvas[data-drawn]') || Date.now() - t0 > 60000) { clearInterval(t); done(true) } }, 100) })"]
# each page of the PDF drawn: the dark pixels on its canvas (-1: not drawn)
PDF_INK = ("[...document.querySelectorAll('#ms-pdf-pages canvas.ms-pdf-page')].map(c => { if (!c.width) return -1;"
           " const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;"
           " for (let i = 0; i < d.length; i += 4) if (d[i] < 128 && d[i + 3] > 0) n++; return n })")
SCREENS = [
    ("tree", [page("tree"), QUEUE_BUTTON]),
    ("menu", [page("tree"), OPEN_MENU]),
    ("note", [page("tree"), tap_node("D00")]),
    ("note-edit", [page("tree"), tap_node("E07"), "document.querySelector('#note .sec-edit').click()"]),
    ("note-rename", [page("tree"), tap_node("E07"), "document.querySelector('#note h1 .title-edit').click()"]),
    ("notes-open", [page("tree"), tap_node("D00"), tap_node("E07", ctrl=True), "document.getElementById('drawer-opened').click()"]),
    ("filters", [page("tree"), "document.getElementById('filters-toggle').click()"]),
    ("pad", [page("tree"), "document.getElementById('pad-toggle').click()"]),
    ("inbox", [page("tree"), "document.getElementById('inbox-toggle').click()"]),
    ("reading-note", [page("tree"), "document.getElementById('inbox-toggle').click()", "document.querySelector('#inbox-list .inbox-note').click()"]),
    ("concepts", [page("concepts")]),
    ("kanban", [page("kanban")]),
    ("timeline", [page("calendar"), "document.querySelector('[data-cal-mode=timeline]').click()"]),
    ("month", [page("calendar"), "document.querySelector('[data-cal-mode=month]').click()"]),
    ("manuscript", [page("manuscript")]),
    ("manuscript-files", MS_PDF[:2]),  # a document's file list: its bar, a row's own actions
    ("manuscript-text", MS_PDF[:2] + ["document.querySelector('.phone-panes[data-for=ms-body] [data-pane=text]').click()"]),  # a document's head: its engine, its repository
    ("manuscript-text-folded", MS_PDF[:2] + ["document.querySelector('.phone-panes[data-for=ms-body] [data-pane=text]').click()", "document.querySelector('#ms-head .ms-fold').click()"]),  # its head folded to one line
    ("manuscript-new-document", MS_PDF[:2] + ["document.getElementById('ms-new-doc').click()"]),  # its template menu, and loading one
    ("manuscript-pdf", MS_PDF),
    ("slides", [page("slides")]),
    ("slides-text", [page("slides"), "document.querySelector('.sl-item').click()"]),
]


def demo_vault(dst: Path):
    """The demo project, with what the calendar, the scratchpad and the Slides tab show."""
    shutil.copytree(ROOT / "examples" / "demo" / "vault", dst)
    today = datetime.date.today()
    day = lambda n: (today + datetime.timedelta(days=n)).isoformat()  # noqa: E731
    for name, start, est in (("E04", day(-3), "1w"), ("E06", day(4), "5d")):
        p = next((dst / "experiments").glob(f"{name} *.md"))
        p.write_text(p.read_text().replace("\n---\n", f"\nstart: {start}\nest: {est}\n---\n", 1))
    (dst / "milestones").mkdir()
    (dst / "milestones" / "M01 Workshop paper.md").write_text(
        f'---\nid: M01\ntype: milestone\nstatus: open\ndue: {day(10)} 23:59 AoE\nneeds: ["[[E06 CutMix with cosine schedule on three datasets]]"]\n---\n\n# M01 · Workshop paper\n')
    (dst / "meetings").mkdir()
    (dst / "meetings" / "G01 Supervisor meeting.md").write_text(
        f"---\nid: G01\ntype: meeting\nwhen: {day(-14)} 14:00\nduration: 1h\nevery: week\n---\n\n# G01 · Supervisor meeting\n")
    (dst / "decks").mkdir()
    (dst / "decks" / "P01 Weekly wrap-up.md").write_text(
        "---\nid: P01\ntype: deck\nlocked: true\n---\n\n# Weekly wrap-up\n\n---\n\n## E06 so far\n\n- CutMix holds at 1k\n- next: three seeds\n")
    (dst / "Scratchpad.md").write_text("- [ ] read the CutMix ablation\n- [x] mail the supervisor\n- a note\n")
    shutil.copy(Path(__file__).resolve().parent / "fixtures" / "inbox" / "Inbox.md", dst / "Inbox.md")
    # a document of two pages, for the Manuscript's PDF
    (dst / "documents" / "two-pages").mkdir(parents=True)
    (dst / "documents" / "documents.json").write_text('{"locked": true, "unlocked": []}\n')
    (dst / "documents" / "two-pages" / "main.tex").write_text(
        "\\documentclass{article}\n\\begin{document}\n\\section{One}\nThe first page.\n\\newpage\n\\section{Two}\nThe second page.\n\\end{document}\n")
    # urgent and high full (1 and 5 open notes), so a card's priority menu names the notes holding them
    open_notes = sorted(p for p in dst.glob("*/*.md") if re.search(r"^status: (idea|planned|running)$", p.read_text(), re.M))
    for p, prio in zip(open_notes, ["urgent"] + ["high"] * 5):
        p.write_text(p.read_text().replace("\n---\n", f"\npriority: {prio}\n---\n", 1))


class Browser:
    """Headless Chromium over the DevTools protocol, with a phone's screen and touch."""

    # a headless browser says it has no pointing device at all, and the page's (hover: hover) rules
    # cannot be emulated: a browser told at its start that it has a mouse
    MOUSE = "--blink-settings=primaryHoverType=2,availableHoverTypes=2,primaryPointerType=4,availablePointerTypes=4"

    def __init__(self, profile: Path, mouse=False):
        self.ws = None
        self.proc = procs.start([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", *([self.MOUSE] if mouse else []),
                                 "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.connect(profile)
        except BaseException:  # a browser that did not come up is not left running
            self.close()
            raise

    def connect(self, profile: Path):
        port_file = profile / "DevToolsActivePort"
        for _ in range(100):
            if port_file.exists() and port_file.read_text().strip():
                break
            time.sleep(0.1)
        port = port_file.read_text().split()[0]
        for _ in range(50):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                break
            except OSError:
                time.sleep(0.1)
        tab = next(t for t in tabs if t["type"] == "page")
        self.ws = websocket.create_connection(tab["webSocketDebuggerUrl"], suppress_origin=True, timeout=30)
        self.n = 0
        self.errors = []
        self.drags = []
        self.call("Runtime.enable")
        self.call("Page.enable")

    def call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.errors.append((d.get("exception") or {}).get("description") or d.get("text"))
            if m.get("method") == "Input.dragIntercepted":  # a drag the mouse started (Input.setInterceptDrags)
                self.drags.append(m["params"]["data"])
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    def js(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(f"{expr[:80]}: {r['exceptionDetails'].get('exception', {}).get('description')}")
        return r.get("result", {}).get("value")

    def wait(self, expr, timeout=8.0):
        end = time.time() + timeout
        while time.time() < end:
            if self.js(expr):
                return True
            time.sleep(0.1)
        return False

    def size(self, w, h):
        self.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=True)
        self.call("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)

    def open(self, url):
        self.call("Page.navigate", url=url)
        time.sleep(0.3)
        if not self.wait(READY):
            raise RuntimeError("the tree did not draw")

    def tap(self, selector):
        """A finger's tap at the middle of the element."""
        x, y = self.js("(() => { const r = document.querySelector(%s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2] })()" % json.dumps(selector))
        self.call("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        self.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])

    def shot(self, path):
        Path(path).write_bytes(base64.b64decode(self.call("Page.captureScreenshot", format="png")["data"]))

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        finally:
            procs.stop(self.proc)


@unittest.skipUnless(CHROME and websocket, "needs Chromium (Playwright's, or RFT_CHROME) and websocket-client")
class PhoneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # each cleanup is set as soon as there is something to clean: a setUpClass that fails has no tearDownClass
        cls.tmp = procs.folder("rft-phone-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        demo_vault(cls.tmp / "vault")
        (cls.tmp / "vault" / ".obsidian").mkdir()  # an Obsidian vault, for the note's "Open in Obsidian"
        cls.server = procs.start([sys.executable, str(ROOT / "server" / "rft_server.py"), "--vault", str(cls.tmp / "vault"),
                                  "--web", str(ROOT / "web"), "--port", "0", "--project", "demo", "--no-watch"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        cls.addClassCleanup(procs.stop, cls.server)
        line = cls.server.stdout.readline()
        cls.url = re.search(r"RFT_SERVER_URL (\S+)", line).group(1)
        (cls.tmp / "profile").mkdir()
        cls.b = Browser(cls.tmp / "profile")
        cls.addClassCleanup(cls.b.close)
        cls.shots = os.environ.get("RFT_PHONE_SHOTS")

    def screen(self, steps):
        # each screen from a fresh start: the page keeps which panels were open
        self.b.js("try { localStorage.clear() } catch (e) {}")
        self.b.open(self.url)
        for s in steps:
            self.b.js(s)
            time.sleep(0.45)
        time.sleep(0.4)

    def test_layout_on_every_screen(self):
        found = {}
        for w, h in SIZES:
            self.b.size(w, h)
            for name, steps in SCREENS:
                self.screen(steps)
                if self.shots:
                    os.makedirs(self.shots, exist_ok=True)
                    self.b.shot(os.path.join(self.shots, f"{w}-{name}.png"))
                for f in self.b.js(AUDIT_JS):
                    found.setdefault(f"{w}px {name}", []).append(f)
        if self.b.errors:
            found["script errors"] = list(self.b.errors)
        report = "\n".join(f"{k}:\n  " + "\n  ".join(v) for k, v in found.items())
        n = sum(len(v) for v in found.values())
        self.assertEqual(n, 0, f"{n} problems on {len(found)} screens\n{report}")

    def back_closes(self, w, h, steps, is_open, label):
        self.b.size(w, h)
        self.screen(steps)
        self.assertTrue(self.b.js(is_open), f"{label}: did not open")
        self.b.js("history.back()")
        time.sleep(0.8)
        here = self.b.js("location.origin + location.pathname")
        self.assertTrue(self.url.startswith(here or "-"), f"{label}: Back left the page (now at {here})")
        self.assertFalse(self.b.js(is_open), f"{label}: still open after Back")

    def test_compiled_pdf_is_drawn(self):
        # Chrome on Android shows no PDF in a frame (a broken page): pdf.js draws its pages, the width of the pane
        if not shutil.which("latexmk"):
            self.skipTest("needs latexmk")
        for w, h in SIZES:
            self.b.size(w, h)
            self.screen(MS_PDF)
            self.assertTrue(self.b.wait("document.querySelectorAll('#ms-pdf-pages canvas.ms-pdf-page').length === 2", 60),
                            f"{w}px: no pages drawn; status: {self.b.js('document.getElementById("ms-status").textContent')!r},"
                            f" note: {self.b.js('document.getElementById("ms-pdf-note").textContent')!r}")
            self.assertTrue(self.b.wait(f"{PDF_INK}.every(n => n > 50)", 15), f"{w}px: ink per page {self.b.js(PDF_INK)}")
            self.assertTrue(self.b.js("document.getElementById('ms-pdf-frame').hidden"), f"{w}px: the frame is shown")
            fit = self.b.js("(() => { const p = document.getElementById('ms-pdf-pages'), c = p.querySelector('canvas');"
                            " return [c.clientWidth, p.clientWidth, c.width / c.clientWidth] })()")
            self.assertGreater(fit[0], fit[1] - 24, f"{w}px: a page {fit[0]} px wide in a pane of {fit[1]}")
            self.assertAlmostEqual(fit[2], 2, delta=0.05, msg=f"{w}px: drawn at {fit[2]}× (the screen's 2×)")
        self.assertEqual(self.b.errors, [])

    def test_latex_pane_draws_its_text(self):
        # the editor is filled while its pane is hidden (one pane at a time): shown, its text is drawn, clear of the line numbers
        self.b.size(412, 915)
        self.screen(MS_PDF[:3] + ["document.querySelector('.phone-panes[data-for=ms-body] [data-pane=text]').click()"])
        got = self.b.js("(() => { const g = document.querySelector('#ms-cm .CodeMirror-gutters'), l = document.querySelector('#ms-cm .CodeMirror-line');"
                        " return l ? [g.getBoundingClientRect().right, l.getBoundingClientRect().left, l.textContent] : null })()")
        self.assertIsNotNone(got, "no line of the document drawn")
        self.assertIn("documentclass", got[2])
        self.assertGreaterEqual(got[1], got[0] - 0.5, f"its text starts at x {got[1]}, under the line numbers (to x {got[0]})")

    def test_head_folds_to_one_line(self):
        # a document's head (its engine, its repository, Place, Insert) folds to one line: the room goes to the text, and stays so
        self.b.size(412, 915)
        text = MS_PDF[:2] + ["document.querySelector('.phone-panes[data-for=ms-body] [data-pane=text]').click()"]
        self.screen(text)
        sizes = ("(() => { const h = id => document.getElementById(id).getBoundingClientRect().height, f = document.querySelector('#ms-head .ms-fold');"
                 " return [h('ms-head'), h('ms-cm'), f.getAttribute('aria-expanded'), document.querySelector('#ms-head select[aria-label=Engine]').getClientRects().length,"
                 " ['.ms-sel-btn[data-kind=comment]', '.ms-ib.primary', '.icon-btn'].every(q => document.querySelector('#ms-head ' + q).getClientRects().length)] })()")
        head, cm, open_, engine, kept = self.b.js(sizes)
        self.assertEqual([open_, engine, kept], ["true", 1, True])
        self.b.tap("#ms-head .ms-fold")
        time.sleep(0.4)
        head2, cm2, open2, engine2, kept2 = self.b.js(sizes)
        self.assertEqual([open2, engine2, kept2], ["false", 0, True], "folded: the engine is still shown, or Comment, Save or the lock is gone")
        self.assertLessEqual(head2, 64, f"folded, the head is {head2} px high: more than one line")
        self.assertAlmostEqual(cm2 - cm, head - head2, delta=1, msg="the room the head gave up did not go to the text")
        self.assertGreater(cm2 - cm, 150)
        # it stays folded when the page is opened again, and unfolds
        self.b.open(self.url)
        for s in text:
            self.b.js(s)
            time.sleep(0.45)
        self.assertEqual(self.b.js(sizes)[2:4], ["false", 0], "opened again, it is not folded")
        self.b.tap("#ms-head .ms-fold")
        time.sleep(0.4)
        self.assertEqual(self.b.js(sizes)[2:4], ["true", 1])
        # with a mouse on a wide screen there is no such button, and a head folded on the phone is whole
        self.b.js("document.querySelector('#ms-head .ms-fold').click()")
        self.b.size(1280, 800)
        time.sleep(0.4)
        self.assertEqual(self.b.js("[document.querySelector('#ms-head .ms-fold').getClientRects().length, document.querySelector('#ms-head select[aria-label=Engine]').getClientRects().length]"), [0, 1])
        self.assertEqual(self.b.errors, [])

    def test_suggestion_keeps_what_is_typed(self):
        # the Manuscript reads its threads again every 4 s: a suggestion being written keeps its text and the keyboard
        self.b.size(412, 915)
        self.screen(MS_PDF[:3] + ["document.querySelector('.phone-panes[data-for=ms-body] [data-pane=text]').click()",
                                  "document.querySelector('#ms-cm .CodeMirror').CodeMirror.setSelection({ line: 3, ch: 0 }, { line: 3, ch: 9 })",
                                  "document.querySelector('.ms-sel-btn[data-kind=suggestion]').click()"])
        self.assertTrue(self.b.js("!!document.querySelector('.ms-composer')"), "no composer")
        self.b.js("document.querySelector('.ms-composer textarea:not(.ms-repl-box)').focus()")
        self.b.call("Input.insertText", text="Say wh")
        time.sleep(5)  # a poll of the threads
        self.b.call("Input.insertText", text="ich page")
        typed = ("(() => { const m = document.querySelector('.ms-composer textarea:not(.ms-repl-box)'), r = document.querySelector('.ms-composer .ms-repl-box');"
                 " return m && [m.value, r && r.value, document.activeElement === m, m.selectionStart] })()")
        self.assertEqual(self.b.js(typed), ["Say which page", "The first", True, 14])
        # a thread posted meanwhile (Claude's, another tab's): the discussion is drawn again, what is typed and the cursor kept
        token = re.search(r"token=([^&#]+)", self.url).group(1)
        posted = self.b.js("fetch('api/comment', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-RFT-Token': %s },"
                           " body: JSON.stringify({ id: 'two-pages', action: 'new', kind: 'comment', quote: 'second', prefix: 'The ', suffix: ' page.', text: 'elsewhere' }) }).then(r => r.status)"
                           % json.dumps(token))
        self.assertEqual(posted, 200)
        self.assertTrue(self.b.wait("document.querySelectorAll('#ms-threads .ms-thread').length === 1", 8), "the new thread is not shown")
        self.assertEqual(self.b.js(typed), ["Say which page", "The first", True, 14])

    def asked_of_session(self, verb, timeout=8.0):
        """The next request the server handed the session (its stdout, where the plugin reads it) of
        this verb, as {verb: request}; None when none came. Earlier ones of other verbs are passed over."""
        end = time.time() + timeout
        while time.time() < end:
            ready, _, _ = select.select([self.server.stdout], [], [], max(0.0, end - time.time()))
            if not ready:
                break
            line = self.server.stdout.readline()
            if line.startswith(f"{verb} "):
                return json.loads(line[len(verb) + 1:])
        return None

    def test_note_status_is_set_from_its_menu(self):
        """Situation (b) of the spec: a running experiment set to done from the phone. The status is
        a menu in the note's line, a target a thumb can hit; picking a status asks the session (here
        the test does what the session would) and the line shows it once the note has it."""
        p = next((self.tmp / "vault" / "experiments").glob("E04 *.md"))
        before = p.read_text(encoding="utf-8")
        self.addCleanup(p.write_text, before, encoding="utf-8")
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), tap_node("E04")])
        pick = "document.getElementById('drawer-status')"
        self.assertTrue(self.b.wait(f"{pick} && {pick}.value === 'running' && !{pick}.disabled"), "no status menu on the note")
        r = self.b.js(f"(() => {{ const r = {pick}.getBoundingClientRect(); return [r.height >= 44, parseFloat(getComputedStyle({pick}).fontSize) >= 16,"
                      f" [...{pick}.options].map(o => o.value)] }})()")
        self.assertEqual(r, [True, True, ["idea", "planned", "running", "done", "dropped", "discussed", "moved"]])
        # a real tap reaches it: it takes the focus (the phone then shows its own list, which a test cannot drive)
        self.b.tap("#drawer-status")
        self.assertTrue(self.b.wait(f"document.activeElement === {pick}"))
        self.b.js(f"(() => {{ const s = {pick}; s.value = 'done'; s.dispatchEvent(new Event('change', {{ bubbles: true }})) }})()")
        self.assertEqual(self.asked_of_session("RFT_SET_STATUS"), {"id": "E04", "status": "done"})
        # while the session works the menu waits; then the session writes the note, and the line shows it
        self.assertTrue(self.b.js(f"{pick}.disabled"))
        p.write_text(before.replace("status: running", "status: done", 1), encoding="utf-8")
        self.assertTrue(self.b.wait(f"{pick}.value === 'done' && !{pick}.disabled", 15), self.b.js(f"[{pick}.value, {pick}.disabled]"))
        self.assertEqual(self.b.errors, [])

    def desk(self, w=1400, h=900):
        """A wide screen with a mouse."""
        self.b.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
        self.b.call("Emulation.setTouchEmulationEnabled", enabled=False)

    def click_at(self, x, y, modifiers=0, button="left"):
        """A mouse's click (Alt 1, Ctrl 2, ⌘ 4), as the browser gets one."""
        for kind in ("mousePressed", "mouseReleased"):
            self.b.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, clickCount=1, modifiers=modifiers)
        time.sleep(0.5)

    def drag_canvas(self, dx, dy):
        """The canvas dragged by the mouse from its top left corner, where no note is."""
        x0, y0 = self.b.js("(() => { const r = document.querySelector('main').getBoundingClientRect(); return [r.left + 30, r.top + 30] })()")
        self.b.call("Input.dispatchMouseEvent", type="mousePressed", x=x0, y=y0, button="left", buttons=1, clickCount=1)
        for k in range(1, 11):
            self.b.call("Input.dispatchMouseEvent", type="mouseMoved", x=x0 + dx * k / 10, y=y0 + dy * k / 10, button="left", buttons=1)
        self.b.call("Input.dispatchMouseEvent", type="mouseReleased", x=x0 + dx, y=y0 + dy, button="left", buttons=0, clickCount=1)
        time.sleep(0.4)

    def click_node(self, note_id, modifiers=0, button="left"):
        x, y = self.b.js(NODE_AT % json.dumps(note_id))
        # a note under the drawer: the canvas dragged left until it is beside it
        left = self.b.js("(() => { const d = document.getElementById('drawer'), s = document.getElementById('side');"
                         " return Math.min(...[d, s].filter(e => !e.hidden).map(e => e.getBoundingClientRect().left), innerWidth) })()")
        if x > left - 40:
            self.drag_canvas(left - 120 - x, 0)
            x, y = self.b.js(NODE_AT % json.dumps(note_id))
        hit = self.b.js(f"(() => {{ const e = document.elementFromPoint({x}, {y}); const g = e && e.closest('g.node'); return g ? g.__data__.data.id : (e ? e.tagName + '#' + e.id : null) }})()")
        self.assertEqual(hit, note_id, f"{note_id} is not under the mouse at {round(x)}, {round(y)}")
        self.click_at(x, y, modifiers, button)

    def click_el(self, selector, modifiers=0, button="left"):
        # a tool of the note's menu, shut (a desk's ⋯): the menu opened first, as a person does
        if self.b.js("(() => { const e = document.querySelector(%s); return Boolean(e && e.closest('#drawer-tools') && !e.getClientRects().length) })()" % json.dumps(selector)):
            self.click_el("#drawer-more")
        x, y = self.b.js("(() => { const r = document.querySelector(%s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2] })()" % json.dumps(selector))
        self.click_at(x, y, modifiers, button)

    def start_drag(self, selector):
        """The mouse pressed on the element and moved off it: the browser's own drag starts, held
        for the test to carry (Input.dispatchDragEvent); its data."""
        self.b.call("Input.setInterceptDrags", enabled=True)
        self.b.drags.clear()
        x, y = self.b.js("(() => { const r = document.querySelector(%s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2] })()" % json.dumps(selector))
        self.b.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", buttons=1, clickCount=1)
        for k in range(1, 6):
            self.b.call("Input.dispatchMouseEvent", type="mouseMoved", x=x - 30 * k, y=y + 15 * k, button="left", buttons=1)
        self.b.js("1")
        self.assertTrue(self.b.drags, f"no drag started from {selector}")
        data = self.b.drags[-1]
        # a test that fails half way leaves no button pressed for the next one
        self.addCleanup(lambda: self.b.drags and self.end_drag(data, x, y, drop=False))
        return data

    def drag_over(self, data, x, y):
        for kind in ("dragEnter", "dragOver"):  # as a drag coming over the page
            self.b.call("Input.dispatchDragEvent", type=kind, x=x, y=y, data=data)
        time.sleep(0.15)

    def end_drag(self, data, x, y, drop=True):
        """The drag let go at (x, y), or given up (Esc)."""
        self.b.drags.clear()
        self.b.call("Input.dispatchDragEvent", type="drop" if drop else "dragCancel", x=x, y=y, data=data)
        self.b.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", buttons=0, clickCount=1)
        self.b.call("Input.setInterceptDrags", enabled=False)
        time.sleep(0.4)

    # where the page marks a tab dragged will open: [left, top, width, height], or None
    DROP_MARK = "(() => { const m = document.getElementById('tab-drop'); if (!m || m.hidden) return null; const r = m.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round) })()"
    RECT = "(() => { const r = document.getElementById(%s).getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round) })()"
    # what the page outlines or marks: nothing, once no tab is dragged
    MARKED = ("[...document.querySelectorAll('main, main > *')].filter(e => !e.hidden && getComputedStyle(e).display !== 'none'"
              " && (getComputedStyle(e).outlineStyle !== 'none' || e.id === 'tab-drop')).map(e => e.id || e.tagName)")

    TABS = ("[...document.querySelectorAll('#drawer-tabs .tab')].map(t => (t.classList.contains('on') ? '*' : '') + t.querySelector('.tab-label').textContent.split(' ')[0])")
    SIDE_TABS = ("[...document.querySelectorAll('#side-tabs .tab')].map(t => (t.classList.contains('on') ? '*' : '') + t.querySelector('.tab-label').textContent.split(' ')[0])")
    FRONT = "document.querySelector('#note h1') && document.querySelector('#note h1').textContent.split(' ')[0]"
    SIDE = "!document.getElementById('side').hidden && document.querySelector('#side-note h1') && document.querySelector('#side-note h1').textContent.split(' ')[0]"

    def test_desk_tabs_and_the_split(self):
        """Situations (a) and (c) of the spec: notes opened in tabs by a mouse's click, Ctrl+click
        and middle click; another note on the other side by Alt+click, read there while the note
        in front stays, its links opening there; a click brings it to the front; a tab moved
        across; all of it as it was after a reload; the drawer over the whole page."""
        self.desk()
        self.screen([page("tree")])
        self.click_node("D02")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'D02'"), "the note did not open")
        # one note: no tab strip
        self.assertTrue(self.b.js("document.getElementById('drawer-tabs').hidden"))
        # Ctrl+click: a new tab, in front; a plain click: in the current tab
        self.click_node("E07", modifiers=2)
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        self.assertEqual(self.b.js(self.TABS), ["D02", "*E07"])
        self.click_node("E04")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E04'"))
        self.assertEqual(self.b.js(self.TABS), ["D02", "*E04"])
        # the middle button: a new tab too
        self.click_node("E07", button="middle")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        self.assertEqual(self.b.js(self.TABS), ["D02", "E04", "*E07"])
        # a tab clicked: in front; a tab's middle click closes it
        self.click_el("#drawer-tabs .tab:first-child")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'D02'"))
        self.click_el("#drawer-tabs .tab:nth-child(2)", button="middle")
        self.assertEqual(self.b.js(self.TABS), ["*D02", "E07"])
        # Alt+click: on the other side, made on the left; D02 stays in front, where it was
        right = self.b.js("document.getElementById('drawer').getBoundingClientRect().right")
        self.click_node("T01", modifiers=1)
        self.assertTrue(self.b.wait(f"{self.SIDE} === 'T01'"), "the other side did not open")
        self.assertEqual(self.b.js(self.FRONT), "D02")
        at = self.b.js("(() => { const d = document.getElementById('drawer').getBoundingClientRect(), s = document.getElementById('side').getBoundingClientRect();"
                       " return [Math.round(d.right), Math.round(s.right) === Math.round(d.left), Math.abs(d.width - s.width) < 2] })()")
        self.assertEqual(at, [round(right), True, True])
        self.assertEqual(self.b.js(self.SIDE_TABS), ["*T01"])
        # a link on the other side opens there; the note in front stays
        self.click_el("#side-note a[data-go^='E07']")
        self.assertTrue(self.b.wait(f"{self.SIDE} === 'E07'"))
        self.assertEqual(self.b.js(self.FRONT), "D02")
        # a click in the other side's text brings it to the front; the note that was there goes to the other side
        self.click_el("#side-note h1")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07' && {self.SIDE} === 'D02'"), self.b.js(f"[{self.FRONT}, {self.SIDE}]"))
        # Alt+click on a tab moves it across: the side it left, empty, goes; the other side had E07 already, and shows it
        self.click_el("#drawer-tabs .tab.on", modifiers=1)
        self.assertTrue(self.b.wait("document.getElementById('side').hidden"), "the split did not end")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        self.assertEqual(self.b.js(self.TABS), ["D02", "*E07"])
        # split again, then a reload: the tabs, the split and the note in front as they were
        self.click_node("T01", modifiers=1)
        self.assertTrue(self.b.wait(f"{self.SIDE} === 'T01'"))
        self.b.open(self.url)
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07' && {self.SIDE} === 'T01'"), "the tabs were not kept")
        self.assertEqual(self.b.js(self.TABS), ["D02", "*E07"])
        # the drawer over the whole page: the two sides share it
        self.click_el("#drawer-full")
        widths = self.b.js("[document.querySelector('main').clientWidth, document.getElementById('drawer').getBoundingClientRect().width, document.getElementById('side').getBoundingClientRect().width]")
        self.assertLess(abs(widths[1] - widths[0] / 2), 2, widths)
        self.assertLess(abs(widths[2] - widths[0] / 2), 2, widths)
        self.click_el("#drawer-full")
        # the drawer's ✕ shuts both; the next note opened comes back in the tab in front, the split with it
        self.click_el("#drawer-close")
        self.assertTrue(self.b.js("document.getElementById('drawer').hidden && document.getElementById('side').hidden"))
        self.click_node("E04")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E04' && {self.SIDE} === 'T01'"))
        self.assertEqual(self.b.js(self.TABS), ["D02", "*E04"])
        self.assertEqual(self.b.errors, [])

    def test_desk_a_tab_dragged_across(self):
        """A tab dragged to the other side, by the browser's own drag: a mark shows where it will
        open only while it is over a place that takes it, and nothing stays marked after a drop, a
        drag given up, or with every tab closed (the drop draws the tab again, so the browser's
        dragend reached the old element alone and the page's outline stayed: the user's report)."""
        self.desk()
        self.screen([page("tree")])
        self.click_node("D02")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'D02'"))
        self.click_node("E07", modifiers=2)
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        drawer = self.b.js(self.RECT % "'drawer'")
        # D02's tab dragged over its own side: no mark; over the tree: the mark, where the new side will be
        data = self.start_drag("#drawer-tabs .tab:first-child")
        self.drag_over(data, drawer[0] + drawer[2] // 2, drawer[1] + 300)
        self.assertIsNone(self.b.js(self.DROP_MARK))
        self.drag_over(data, 200, 400)
        mark = self.b.js(self.DROP_MARK)
        self.assertIsNotNone(mark, "no mark over the tree")
        self.drag_over(data, drawer[0] + drawer[2] // 2, drawer[1] + 300)
        self.assertIsNone(self.b.js(self.DROP_MARK), "the mark stayed back over the tab's own side")
        self.drag_over(data, 200, 400)
        self.end_drag(data, 200, 400)
        self.assertTrue(self.b.wait(f"{self.SIDE} === 'D02'"), "the tab did not go across")
        self.assertEqual(self.b.js(self.TABS), ["*E07"])
        side = self.b.js(self.RECT % "'side'")
        self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(mark, side)), f"the mark {mark} was not where the side opened, {side}")
        self.assertEqual(self.b.js(self.MARKED), [])
        # the other side's tab, over the tree: the mark is on the front, where it goes; given up, nothing moved, nothing marked
        data = self.start_drag("#side-tabs .tab")
        self.drag_over(data, 200, 400)
        self.assertEqual(self.b.js(self.DROP_MARK), self.b.js(self.RECT % "'drawer'"))
        self.end_drag(data, 200, 400, drop=False)
        self.assertEqual(self.b.js(self.MARKED), [])
        self.assertEqual(self.b.js(self.SIDE_TABS), ["*D02"])
        # dropped: it goes to the front, and the side, left empty, goes
        data = self.start_drag("#side-tabs .tab")
        self.drag_over(data, 200, 400)
        self.end_drag(data, 200, 400)
        self.assertTrue(self.b.wait("document.getElementById('side').hidden"), "the side did not go")
        self.assertEqual(sorted(t.lstrip("*") for t in self.b.js(self.TABS)), ["D02", "E07"])
        self.assertEqual(self.b.js(self.MARKED), [])
        # every tab closed: nothing marked
        self.click_el("#drawer-close")
        self.assertTrue(self.b.js("document.getElementById('drawer').hidden"))
        self.assertEqual(self.b.js(self.MARKED), [])
        self.assertEqual(self.b.errors, [])

    def test_desk_tabs_narrow_to_their_ids(self):
        """Ten notes open: each tab narrows down to its id, kept whole, before the strip scrolls; a
        cut title has no "…"; a tab's × shows only while the mouse is on that tab, and closes it
        (the user's asks, as a browser's tabs)."""
        self.desk()
        self.screen([page("tree")])
        ids = ["D00", "E01", "D01", "E02", "D02", "E07", "D03", "E04", "D04", "E05"]
        self.b.js(tap_node(ids[0]))
        for i in ids[1:]:
            time.sleep(0.15)
            self.b.js(tap_node(i, ctrl=True))
        self.assertTrue(self.b.wait(f"document.querySelectorAll('#drawer-tabs .tab').length === {len(ids)}"))
        shown = self.b.js("""[...document.querySelectorAll('#drawer-tabs .tab')].map(t => {
          const id = t.querySelector('.tab-id'), r = id.getBoundingClientRect(), l = t.querySelector('.tab-label').getBoundingClientRect()
          return [id.textContent, r.right <= l.right + 0.5, Math.round(t.getBoundingClientRect().width), getComputedStyle(t.querySelector('.tab-title')).textOverflow]
        })""")
        self.assertEqual([s[0] for s in shown], ids)
        self.assertTrue(all(s[1] for s in shown), f"an id was cut: {shown}")
        self.assertLess(max(s[2] for s in shown), 70, f"the tabs did not narrow: {shown}")
        self.assertEqual({s[3] for s in shown}, {"clip"})
        # the tab in front scrolled into view
        self.assertTrue(self.b.js("(() => { const s = document.getElementById('drawer-tabs').getBoundingClientRect(), t = document.querySelector('#drawer-tabs .tab.on').getBoundingClientRect(); return t.left >= s.left - 0.5 && t.right <= s.right + 0.5 })()"))
        self.assertEqual(self.b.errors, [])
        # with a mouse (a browser of its own, told it has one): a tab's × only while the mouse is on that tab
        (self.tmp / "profile-mouse").mkdir(exist_ok=True)
        m = Browser(self.tmp / "profile-mouse", mouse=True)
        self.addCleanup(m.close)
        m.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
        m.open(self.url)
        m.js(tap_node("D02"))
        for i in ("E07", "E04"):
            time.sleep(0.15)
            m.js(tap_node(i, ctrl=True))
        self.assertTrue(m.wait("document.querySelectorAll('#drawer-tabs .tab').length === 3"))
        seen = "[...document.querySelectorAll('#drawer-tabs .tab')].filter(t => getComputedStyle(t.querySelector('.tab-close')).visibility === 'visible').map(t => t.querySelector('.tab-id').textContent)"
        m.call("Input.dispatchMouseEvent", type="mouseMoved", x=20, y=600)
        self.assertEqual(m.js(seen), [])
        x, y = m.js("(() => { const r = document.querySelector('#drawer-tabs .tab').getBoundingClientRect(); return [r.left + 8, r.top + r.height / 2] })()")
        m.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        self.assertEqual(m.js(seen), ["D02"])
        x, y = m.js("(() => { const r = document.querySelector('#drawer-tabs .tab .tab-close').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2] })()")
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            m.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
        self.assertTrue(m.wait("document.querySelectorAll('#drawer-tabs .tab').length === 2"), "the × did not close its tab")
        self.assertEqual(m.js("[...document.querySelectorAll('#drawer-tabs .tab-id')].map(e => e.textContent)"), ["E07", "E04"])
        self.assertEqual(m.errors, [])

    def test_desk_bar_is_one_line(self):
        """On any desk width the bar keeps one line, the queue's button shown too, nothing past the
        window's edge: the counts drop whole, piece by piece; below 940 px the search box is a
        magnifier that opens over the bar's end when clicked. Filters and Agents are icons; the text
        size is one button whose row opens under it (the user's asks)."""
        self.desk()
        self.screen([page("tree")])
        self.b.js("document.getElementById('jobs-toggle').hidden = false")
        LAID = """(() => {
          const bar = document.getElementById('bar'), mid = e => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2 }
          const kids = [...bar.querySelectorAll('#bar > *, #bar-more > *')].filter(e => e.getClientRects().length && getComputedStyle(e).position !== 'absolute')
          const c = document.getElementById('counts').getBoundingClientRect()
          const pieces = [...document.querySelectorAll('#counts > span')].map(s => s.getBoundingClientRect())
          return { rows: new Set(kids.map(e => Math.round(mid(e) / 8))).size, right: Math.max(...kids.map(e => e.getBoundingClientRect().right)),
                   cut: pieces.filter(r => r.top < c.bottom - 1 && r.right > c.right + 0.5).length,
                   shown: pieces.filter(r => r.top < c.bottom - 1).length }
        })()"""
        for w in (1600, 1200, 940, 850, 760, 701):
            self.desk(w, 700)
            time.sleep(0.3)
            m = self.b.js(LAID)
            self.assertEqual(m["rows"], 1, (w, m))
            self.assertLessEqual(m["right"], w, (w, m))
            self.assertEqual(m["cut"], 0, (w, m))
            if w == 1600:
                self.assertEqual(m["shown"], 4, m)
        # the tree's own controls one group, the text size after it; on the pages without them their
        # place stays, so the other buttons keep theirs (the user's asks)
        self.desk(900, 700)
        self.assertEqual(self.b.js("[...document.querySelector('#bar .tree-only').children].map(e => e.id)"), ["layout", "fit", "fold-all", "cmode", "origins-toggle"])
        self.assertEqual(self.b.js("document.querySelector('#bar .tree-only').nextElementSibling.id || document.querySelector('#bar .tree-only').nextElementSibling.querySelector('button').id"), "font-menu")
        PLACES = "['font-menu', 'filters-toggle', 'agents-open', 'search', 'theme'].map(id => Math.round(document.getElementById(id).getBoundingClientRect().left))"
        places = {}
        for p in ("tree", "concepts", "kanban", "calendar", "manuscript", "slides"):
            self.b.js(page(p))
            time.sleep(0.3)
            places[p] = self.b.js(PLACES)
        self.assertEqual(len({tuple(v) for v in places.values()}), 1, places)
        self.assertEqual(self.b.js("getComputedStyle(document.querySelector('#bar .tree-only')).visibility"), "hidden")
        # text size, Filters and Agents at the right, beside the search box (the user's ask)
        gaps = self.b.js("(() => { const r = id => document.getElementById(id).getBoundingClientRect(); return [r('filters-toggle').left - r('font-menu').right, r('agents-open').left - r('filters-toggle').right, r('search').left - r('agents-open').right] })()")
        self.assertTrue(all(0 <= g <= 14 for g in gaps), gaps)
        self.desk(1600, 700)
        self.assertLess(self.b.js("document.getElementById('search').getBoundingClientRect().left - document.getElementById('agents-open').getBoundingClientRect().right"), 14)
        self.desk(900, 700)
        self.b.js(page("tree"))
        self.desk(760, 700)
        # 760: the magnifier opens the search box over the bar's end
        self.b.call("Emulation.setFocusEmulationEnabled", enabled=True)
        self.click_el("#search")
        self.assertEqual(self.b.js("[document.activeElement.id, getComputedStyle(document.activeElement).position]"), ["search", "absolute"])
        self.assertGreater(self.b.js("document.getElementById('search').getBoundingClientRect().width"), 150)
        self.b.js("document.activeElement.blur()")
        self.b.call("Emulation.setFocusEmulationEnabled", enabled=False)
        # icons, named
        self.desk()
        self.assertEqual(self.b.js("['filters-toggle', 'agents-open'].map(id => { const b = document.getElementById(id); return [b.getAttribute('aria-label'), b.textContent.trim(), !!b.querySelector('svg')] })"),
                         [["Filters", "", True], ["Agents…", "", True]])
        # the text size: its row under one button
        ROW = "getComputedStyle(document.getElementById('font-row')).display"
        self.assertEqual(self.b.js(ROW), "none")
        self.click_el("#font-menu")
        self.assertEqual(self.b.js(ROW), "flex")
        self.click_el("#font-up")
        self.assertEqual(self.b.js("[document.getElementById('font-size').textContent, document.getElementById('font-menu').title]"), ["110 %", "Text size: 110 %"])
        self.click_el("#font-down")
        self.click_at(300, 500)
        self.assertEqual(self.b.js(ROW), "none")
        self.assertEqual(self.b.errors, [])

    def test_desk_note_tools_are_a_menu(self):
        """On a desk the note's tools are a menu behind ⋯, ✕ beside it; with one note open its
        concept path is in the top band, level with them, and under the tabs once there are two
        (the user's asks)."""
        self.desk()
        self.screen([page("tree")])
        self.click_node("E04")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E04'"))
        OPEN = "document.querySelector('#drawer-bar .drawer-actions').classList.contains('open')"
        SHOWN = "[...document.querySelectorAll('#drawer-tools > .icon-btn')].filter(e => e.getClientRects().length).map(e => e.getAttribute('aria-label'))"
        LEVEL = ("(() => { const p = document.getElementById('drawer-concept'), m = document.getElementById('drawer-more').getBoundingClientRect(), r = p.getBoundingClientRect();"
                 " return [p.parentElement.id, Math.abs((r.top + r.bottom) / 2 - (m.top + m.bottom) / 2) < 6] })()")
        self.assertEqual(self.b.js(LEVEL), ["drawer-bar", True])
        self.assertEqual(self.b.js(SHOWN), [])
        self.click_el("#drawer-more")
        self.assertTrue(self.b.js(OPEN))
        self.assertEqual(self.b.js("document.getElementById('drawer-more').getAttribute('aria-expanded')"), "true")
        self.assertIn("Full width", self.b.js(SHOWN))
        self.assertIn("Add a child note", self.b.js(SHOWN))
        # Esc shuts it; a press elsewhere too
        self.key("Escape")
        self.assertFalse(self.b.js(OPEN))
        self.click_el("#drawer-more")
        self.click_at(200, 500)
        self.assertFalse(self.b.js(OPEN))
        # a tool chosen: it runs, the menu shuts
        self.click_el("#drawer-full")
        self.assertTrue(self.b.js("document.querySelector('main').classList.contains('drawers-full')"))
        self.assertFalse(self.b.js(OPEN))
        self.click_el("#drawer-full")
        self.assertFalse(self.b.js("document.querySelector('main').classList.contains('drawers-full')"))
        # two notes: the tabs in the band, the concept path under it
        self.click_node("E07", modifiers=2)
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        self.assertEqual(self.b.js("document.getElementById('drawer-concept').parentElement.id"), "drawer")
        self.assertLess(self.b.js("document.getElementById('drawer-bar').getBoundingClientRect().bottom"),
                        self.b.js("document.getElementById('drawer-concept').getBoundingClientRect().top") + 1)
        self.assertEqual(self.b.errors, [])

    def test_desk_notebook_pane_is_over_the_drawer(self):
        """The notebook's pane over a drawer wide enough to reach under it: the pane is on top, the
        drawer's top band (its tabs and tools) and the other side's tabs under it (the user's
        report: the tabs showed over the notebook)."""
        under = """(id => {
          const pane = document.getElementById('nbpane').getBoundingClientRect()
          const r = document.getElementById(id).getBoundingClientRect()
          const x = Math.max(r.left, pane.left) + 20, y = r.top + r.height / 2
          if (x > pane.right) return id + ' is not under the pane'
          const e = document.elementFromPoint(x, y)
          return e && e.closest('#nbpane') ? 'pane' : id + ' over the pane: ' + (e ? e.tagName + '#' + e.id + '.' + e.className : null)
        })(%s)"""
        self.desk()
        self.screen([page("tree")])
        self.click_node("D02")
        self.click_node("E07", modifiers=2)
        # the drawer over the whole page, its tabs and tools under the pane
        self.click_el("#drawer-full")
        self.b.js("document.getElementById('nbpane').hidden = false")  # as a note with a notebook opens it
        bar = self.b.js(under % "'drawer-bar'")
        self.b.js("document.getElementById('nbpane').hidden = true")
        self.click_el("#drawer-full")
        # a split over the whole page: the other side, on the left, under the pane
        self.click_node("T01", modifiers=1)
        self.assertTrue(self.b.wait(f"{self.SIDE} === 'T01'"))
        self.click_el("#drawer-full")
        self.b.js("document.getElementById('nbpane').hidden = false")
        side = self.b.js(under % "'side-tabs'")
        self.b.js("document.getElementById('nbpane').hidden = true")
        self.click_el("#drawer-full")
        self.assertEqual([bar, side], ["pane", "pane"])
        self.assertEqual(self.b.errors, [])

    def test_desk_note_window(self):
        """A note in a window of its own: the page with the drawer alone, over the whole window."""
        self.desk(900, 800)
        self.b.js("try { localStorage.clear(); sessionStorage.clear() } catch (e) {}")
        self.b.open(self.url + ("&" if "?" in self.url else "?") + "note=E07&window=1")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        got = self.b.js("[document.body.classList.contains('note-window'), getComputedStyle(document.getElementById('bar')).display,"
                        " Math.round(document.getElementById('drawer').getBoundingClientRect().width) === document.querySelector('main').clientWidth,"
                        " getComputedStyle(document.getElementById('drawer-close')).display]")
        self.assertEqual(got, [True, "none", True, "none"])
        self.assertEqual(self.b.errors, [])

    def test_phone_lists_the_notes_open(self):
        """On a phone one note fills the screen; the drawer's button counts the notes open, lists
        them at a tap, and a tap on one shows it; Back closes the list."""
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), tap_node("D00"), tap_node("E07", ctrl=True)])
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07'"))
        self.assertEqual(self.b.js("[getComputedStyle(document.getElementById('drawer-tabs')).display, document.querySelector('#drawer-opened .count').textContent]"), ["none", "2"])
        self.b.tap("#drawer-opened")
        self.assertTrue(self.b.wait("!document.getElementById('tab-list').hidden"))
        self.assertEqual(self.b.js("[...document.querySelectorAll('#tab-list .tab-go')].map(b => b.textContent.split(' ')[0])"), ["D00", "E07"])
        self.b.js("history.back()")
        self.assertTrue(self.b.wait("document.getElementById('tab-list').hidden"), "Back did not close the list")
        self.assertTrue(self.b.js("!document.getElementById('drawer').hidden"))
        self.b.tap("#drawer-opened")
        self.assertTrue(self.b.wait("!document.getElementById('tab-list').hidden"))
        self.b.tap("#tab-list .tab-row:first-child .tab-go")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'D00' && document.getElementById('tab-list').hidden"))
        self.assertEqual(self.b.errors, [])

    # a section of the note shown, by its heading
    SECTION = "[...document.querySelectorAll('#note section.sec')].find(s => s.querySelector('h2') && s.querySelector('h2').textContent.trim().startsWith(%s))"

    def dblclick_at(self, x, y):
        for n in (1, 2):
            self.b.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=n)
            self.b.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=n)
        time.sleep(0.5)

    def dblclick_section(self, title, part="p"):
        self.b.js(f"({self.SECTION % json.dumps(title)}).querySelector({json.dumps(part)}).scrollIntoView({{ block: 'center' }})")
        time.sleep(0.2)
        x, y = self.b.js(f"(() => {{ const r = ({self.SECTION % json.dumps(title)}).querySelector({json.dumps(part)}).getBoundingClientRect(); return [r.left + 12, r.top + 8] }})()")  # its first line: a link may start another
        self.dblclick_at(x, y)

    def key(self, name, code=None):
        codes = {"Enter": 13, "Escape": 27, "ArrowDown": 40}
        for kind in ("keyDown", "keyUp"):
            self.b.call("Input.dispatchKeyEvent", type=kind, key=name, code=code or name, windowsVirtualKeyCode=codes.get(name, 0))
        time.sleep(0.3)

    BOX = "document.querySelector('#note .sec-editor textarea')"
    MSG = "(document.querySelector('#note .sec-msg') || {}).textContent"

    def test_desk_edit_a_section_in_place(self):
        """Situations (a) and (c): a section of E07 opened in place by a double-click, typed in and
        saved by itself into the file, every other byte as it was; bold from the toolbar; a link by
        `[[` and the picker; Esc draws the note again. A write elsewhere in the note meanwhile is
        kept; one to the same section asks, and Keep mine writes over that section alone. The
        tree's own list does not open; empty sections say so; a verified note's claim asks once."""
        p = next((self.tmp / "vault" / "experiments").glob("E07 *.md"))
        before = p.read_text(encoding="utf-8")
        self.addCleanup(p.write_text, before, encoding="utf-8")
        self.desk()
        self.screen([page("tree")])
        self.click_node("E07")
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E07' && document.querySelectorAll('#note section.sec').length === 5"), "the sections are not in the page")
        # the empty ones say so; no whole-note editor
        self.assertEqual(self.b.js("[document.querySelectorAll('#note .sec-empty').length, document.getElementById('drawer-edit').hidden]"), [2, True])
        # the tree's own list does not open
        self.dblclick_section("Children in the tree", "h2")
        self.assertFalse(self.b.js(f"Boolean({self.BOX})"))
        # Result, double-clicked: its markdown in place, the caret at its end
        self.dblclick_section("Result")
        self.assertTrue(self.b.wait(f"Boolean({self.BOX})"), "the section did not open")
        self.assertEqual(self.b.js(f"{self.BOX}.value"), "## Result\nAt magnitude 15 the gap closes at 5k and 10k images, but not at 1k (still 1.9 ± 0.7 points).")
        self.b.call("Input.insertText", text="\nRerun with 3 seeds.")
        self.assertTrue(self.b.wait(f"{self.MSG} === 'Saved'", 5), self.b.js(self.MSG))
        want = before.replace("(still 1.9 ± 0.7 points).\n", "(still 1.9 ± 0.7 points).\nRerun with 3 seeds.\n")
        self.assertEqual(p.read_text(encoding="utf-8"), want)
        # bold, from the toolbar, on a selection
        self.b.js(f"(() => {{ const b = {self.BOX}, i = b.value.indexOf('3 seeds'); b.setSelectionRange(i, i + 7) }})()")
        self.click_el("#note .sec-tools [data-tool=b]")
        self.assertTrue(self.b.wait(f"{self.BOX}.value.endsWith('Rerun with **3 seeds**.') && {self.MSG} === 'Saved'", 5), self.b.js(f"[{self.BOX}.value, {self.MSG}]"))
        # a link: [[ and part of its id, the picker, Enter
        self.b.js(f"(() => {{ const b = {self.BOX}; b.focus(); b.setSelectionRange(b.value.length, b.value.length) }})()")
        self.b.call("Input.insertText", text=" See [[R01")
        self.assertTrue(self.b.wait("document.querySelector('#note .link-pick .lp-item.on') && document.querySelector('#note .link-pick .lp-item.on').textContent.startsWith('R01 ')"), "no picker")
        self.key("Enter")
        self.assertTrue(self.b.js(f"{self.BOX}.value.endsWith(' See [[R01 Cubuk 2019 RandAugment, no separate search phase]]')"), self.b.js(f"{self.BOX}.value"))
        self.assertFalse(self.b.js("Boolean(document.querySelector('#note .link-pick'))"))
        # Esc: the note drawn again, saved
        self.key("Escape")
        self.assertTrue(self.b.wait(f"!{self.BOX} && document.querySelector('#note strong') && [...document.querySelectorAll('#note strong')].some(s => s.textContent === '3 seeds')"))
        self.assertTrue(self.b.wait(f"({self.SECTION % json.dumps('Result')}).textContent.includes('R01 Cubuk 2019')"))
        self.assertTrue(self.b.wait("document.querySelectorAll('#note section.sec').length === 5"))
        self.assertIn("Rerun with **3 seeds**. See [[R01 Cubuk 2019 RandAugment, no separate search phase]]\n\n## Directions found", p.read_text(encoding="utf-8"))
        # opened again; meanwhile another section is written (as Claude would): typing goes into the newer text
        self.dblclick_section("Result")
        self.assertTrue(self.b.wait(f"Boolean({self.BOX})"))
        p.write_text(p.read_text(encoding="utf-8").replace("Magnitude 5, 9, 15;", "Magnitude 5, 9, 15, 20;"), encoding="utf-8")
        self.b.call("Input.insertText", text=" Done.")
        self.assertTrue(self.b.wait(f"{self.MSG} === 'Saved'", 5), self.b.js(self.MSG))
        now = p.read_text(encoding="utf-8")
        self.assertIn("Magnitude 5, 9, 15, 20;", now)
        self.assertIn("phase]] Done.\n", now)
        # the same section written meanwhile: asked; Keep mine writes over this section alone
        p.write_text(now.replace("Rerun with", "Claude's line.\nRerun with"), encoding="utf-8")
        self.b.call("Input.insertText", text=" Mine.")
        self.assertTrue(self.b.wait(f"{self.MSG}.includes('changed since you opened it') && !document.querySelector('#note .sec-conflict.primary').hidden", 5), self.b.js(self.MSG))
        self.click_el("#note .sec-conflict.primary")
        self.assertTrue(self.b.wait(f"{self.MSG} === 'Saved'", 5), self.b.js(self.MSG))
        now = p.read_text(encoding="utf-8")
        self.assertNotIn("Claude's line.", now)
        self.assertIn("Magnitude 5, 9, 15, 20;", now)
        self.assertIn("phase]] Done. Mine.\n\n## Directions found", now)
        self.key("Escape")
        # a verified note: its claim asks once, the second double-click opens it
        p.write_text(now.replace("status: done", "status: verified", 1), encoding="utf-8")
        self.assertTrue(self.b.wait("document.getElementById('drawer-status') && document.getElementById('drawer-status').value === 'verified'", 8))
        time.sleep(1)  # the note's text, read again after its head
        self.dblclick_section("Result")
        self.assertFalse(self.b.js(f"Boolean({self.BOX})"))
        self.assertIn("sends it to review", self.b.js("document.getElementById('notice').textContent"))
        self.dblclick_section("Result")
        self.assertTrue(self.b.wait(f"Boolean({self.BOX})"))
        self.key("Escape")
        # another section of a verified note opens at once
        self.dblclick_section("What")
        self.assertTrue(self.b.wait(f"Boolean({self.BOX}) && {self.BOX}.value.startsWith('## What')"))
        self.key("Escape")
        self.assertEqual(self.b.errors, [])

    def test_phone_edits_a_section_with_its_pen(self):
        """On a phone a section opens at a tap on its ✎; the toolbar sits at the bottom, above the
        keyboard; the text saves itself."""
        p = next((self.tmp / "vault" / "experiments").glob("E07 *.md"))
        before = p.read_text(encoding="utf-8")
        self.addCleanup(p.write_text, before, encoding="utf-8")
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), tap_node("E07")])
        self.assertTrue(self.b.wait("document.querySelectorAll('#note .sec-edit').length === 4"), "no pen on the sections")
        self.b.js(f"({self.SECTION % json.dumps('What')}).scrollIntoView({{ block: 'center' }})")
        self.b.tap(f"#note section.sec[data-sec='0'] .sec-edit")
        self.assertTrue(self.b.wait(f"Boolean({self.BOX})"), "the section did not open")
        bottom = self.b.js("(() => { const r = document.querySelector('#note .sec-tools').getBoundingClientRect(); return [Math.round(r.bottom) === innerHeight, r.height >= 44] })()")
        self.assertEqual(bottom, [True, True])
        self.b.js(f"(() => {{ const b = {self.BOX}; b.focus(); b.setSelectionRange(b.value.length, b.value.length) }})()")
        self.b.call("Input.insertText", text=" On the phone.")
        self.assertTrue(self.b.wait(f"{self.MSG} === 'Saved'", 5), self.b.js(self.MSG))
        self.assertIn("5 seeds per size. On the phone.\n", p.read_text(encoding="utf-8"))
        self.assertEqual(self.b.errors, [])

    TITLE_BOX = "document.querySelector('#note h1 .title-input')"

    def test_desk_rename_a_note_by_its_title(self):
        """Situation (c): a title fixed where it is read. A click on it opens it in a box; Esc leaves
        it; a title that breaks links is refused with the reason, the box kept; Enter asks the
        session (here the test does what it would) and the page follows the new name, its tab too.
        Beside the title, the note in Obsidian. With no key the title says why it cannot be renamed."""
        p = next((self.tmp / "vault" / "experiments").glob("E04 *.md"))
        before = p.read_text(encoding="utf-8")
        new = p.with_name("E04 Distance to the training set, 3 sizes.md")

        def back():
            new.unlink(missing_ok=True)
            p.write_text(before, encoding="utf-8")

        self.addCleanup(back)
        self.desk()
        self.screen([page("tree")])
        self.click_node("E07")
        self.click_node("E04", modifiers=2)
        self.assertTrue(self.b.wait(f"{self.FRONT} === 'E04' && Boolean(document.querySelector('#note h1.note-title .title-edit'))"), "no rename on the title")
        href = self.b.js("document.querySelector('#note h1 .obsidian-open').getAttribute('href')")
        self.assertEqual(href, "obsidian://open?vault=vault&file=experiments%2FE04%20Distance%20of%20augmented%20samples%20to%20the%20training%20set")
        # a click on the title: its box, the title chosen; Esc leaves it as it was, nothing asked
        x, y = self.b.js("(() => { const r = document.querySelector('#note h1').getBoundingClientRect(); return [r.left + 60, r.top + r.height / 2] })()")
        self.click_at(x, y)
        self.assertTrue(self.b.wait(f"Boolean({self.TITLE_BOX}) && document.activeElement === {self.TITLE_BOX}"), "the title did not open")
        self.assertEqual(self.b.js(f"[{self.TITLE_BOX}.value, {self.TITLE_BOX}.selectionStart, {self.TITLE_BOX}.selectionEnd]"),
                         ["Distance of augmented samples to the training set", 0, 49])
        self.key("Escape")
        self.assertTrue(self.b.wait(f"!{self.TITLE_BOX} && document.querySelector('#note h1').textContent.startsWith('E04 · Distance of augmented')"))
        self.assertFalse(self.b.js("document.getElementById('drawer').hidden"))
        # a title with a colon: refused with the reason, the box kept with what was typed
        self.click_at(x, y)
        self.assertTrue(self.b.wait(f"document.activeElement === {self.TITLE_BOX}"))
        self.b.call("Input.insertText", text="Distance to the training set: 3 sizes")
        self.key("Enter")
        self.assertTrue(self.b.wait("Boolean(document.querySelector('#note h1 .title-msg.error'))"), "no reason given")
        self.assertEqual(self.b.js("document.querySelector('#note h1 .title-msg').textContent"),
                         "Not renamed: a title cannot hold :: it breaks links and file names.")
        self.assertEqual(self.b.js(f"[{self.TITLE_BOX}.value, {self.TITLE_BOX}.disabled]"), ["Distance to the training set: 3 sizes", False])
        # fixed, Enter: the session is asked; the box waits for it
        self.b.js(f"{self.TITLE_BOX}.select()")
        self.b.call("Input.insertText", text="Distance to the training set, 3 sizes")
        self.key("Enter")
        self.assertEqual(self.asked_of_session("RFT_RENAME"), {"id": "E04", "title": "Distance to the training set, 3 sizes"})
        self.assertTrue(self.b.js(f"{self.TITLE_BOX}.disabled"))
        new.write_text(before.replace("# E04 · Distance of augmented samples to the training set", "# E04 · Distance to the training set, 3 sizes"), encoding="utf-8")
        p.unlink()
        self.assertTrue(self.b.wait(f"!{self.TITLE_BOX} && document.querySelector('#note h1').textContent.startsWith('E04 · Distance to the training set, 3 sizes')", 15),
                        self.b.js("document.querySelector('#note h1').textContent"))
        self.assertTrue(self.b.wait("[...document.querySelectorAll('#drawer-tabs .tab-label')].some(l => l.textContent.includes('3 sizes'))"), self.b.js(self.TABS))
        self.assertEqual(self.b.js(self.TABS), ["E07", "*E04"])
        self.assertIn("file=experiments%2FE04%20Distance%20to%20the%20training%20set%2C%203%20sizes", self.b.js("document.querySelector('#note h1 .obsidian-open').getAttribute('href')"))
        self.assertEqual(self.b.errors, [])
        # no key in this browser: the title cannot be renamed, and says why
        self.b.js("try { localStorage.clear() } catch (e) {}")
        self.b.open(re.sub(r"[?&#]token=[^&#]+", "", self.url))
        time.sleep(0.8)
        self.click_node("E04")
        self.assertTrue(self.b.wait("Boolean(document.querySelector('#note h1.note-title.blocked .title-edit[aria-disabled=true]'))"), "the title is not greyed out")
        self.assertIn("once you open the address /rft printed", self.b.js("document.querySelector('#note h1').title"))
        self.click_at(*self.b.js("(() => { const r = document.querySelector('#note h1').getBoundingClientRect(); return [r.left + 60, r.top + r.height / 2] })()"))
        self.assertFalse(self.b.js(f"Boolean({self.TITLE_BOX})"))
        self.assertIn("renamed here once you open the address /rft printed", self.b.js("document.getElementById('notice').textContent"))
        self.assertEqual(self.b.errors, [])

    def test_back_closes_what_is_open(self):
        w, h = SIZES[0]
        self.back_closes(w, h, [page("tree"), tap_node("D00")], "!document.getElementById('drawer').hidden", "a note")
        self.back_closes(w, h, [page("tree"), "document.getElementById('filters-toggle').click()"], "!document.getElementById('filters').hidden", "the filters")
        self.back_closes(w, h, [page("tree"), "document.getElementById('pad-toggle').click()"], "!document.getElementById('pad').hidden", "the scratchpad")
        self.back_closes(w, h, [page("tree"), "document.getElementById('inbox-toggle').click()"], "!document.getElementById('inbox').hidden", "the inbox")
        # an item's reading note: Back gives the page back to the inbox, and a second Back closes that
        self.back_closes(w, h, [page("tree"), "document.getElementById('inbox-toggle').click()", "document.querySelector('#inbox-list .inbox-note').click()"],
                         "!document.getElementById('reading').hidden", "a reading note")
        self.assertFalse(self.b.js("document.getElementById('inbox').hidden"), "Back from a reading note: the inbox is not back")
        self.b.js("history.back()")
        time.sleep(0.8)
        self.assertEqual(self.b.js("[document.getElementById('inbox').hidden, document.getElementById('reading').hidden]"), [True, True], "a second Back: the inbox is still open")

    def test_inbox_takes_a_link_at_its_top(self):
        box = self.tmp / "vault" / "Inbox.md"
        before = box.read_text(encoding="utf-8")
        self.addCleanup(box.write_text, before, encoding="utf-8")
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), "document.getElementById('inbox-toggle').click()"])
        # the field is at the top of the page-sized panel, over the list, and a finger's size
        at = self.b.js("(() => { const r = id => document.getElementById(id).getBoundingClientRect(), f = r('inbox-link'), y = r('inbox-why'), s = r('inbox-save'), l = r('inbox-list');"
                       " return [f.top - r('inbox').top < 80, s.bottom <= l.top, Math.min(f.height, y.height, s.height, s.width) >= 44, f.width > innerWidth - 40,"
                       " document.getElementById('inbox-link').disabled, document.activeElement.id] })()")
        self.assertEqual(at, [True, True, True, True, False, "inbox-close"])
        n = self.b.js("document.querySelectorAll('#inbox-list .inbox-item').length")

        def paste(link, why=""):
            for field, text in (("inbox-link", link), ("inbox-why", why)):
                self.b.js(f"(() => {{ const f = document.getElementById('{field}'); f.focus(); f.select() }})()")
                if text:
                    self.b.call("Input.insertText", text=text)
            self.b.tap("#inbox-save")

        paste("https://example.org/phone/post/", "from the phone")
        last = ("(() => { const li = document.querySelector('#inbox-list .inbox-item[data-key=\"https://example.org/phone/post\"]');"
                " return [li.querySelector('.inbox-link').textContent, li.querySelector('.inbox-under').textContent] })()")
        self.assertTrue(self.b.wait(f"document.querySelectorAll('#inbox-list .inbox-item').length === {n + 1}"), "the item is not in the list")
        today = datetime.date.today().isoformat()
        self.assertEqual(self.b.js(last), ["example.org/phone/post", f"from the phoneadded {today}mark readProcess"])
        self.assertEqual(self.b.js("[document.getElementById('inbox-link').value, document.getElementById('inbox-why').value, document.getElementById('inbox-add-msg').hidden,"
                                   " document.getElementById('inbox-count').textContent, document.getElementById('inbox-badge').textContent]"), ["", "", True, f"{n + 1} items", str(n + 1)])
        lines, now = before.split("\n"), box.read_text(encoding="utf-8").split("\n")
        put = lines.index("- see also the list in Scratchpad") + 1
        self.assertEqual(now, lines[:put] + [f"- https://example.org/phone/post/ — from the phone · added {today}"] + lines[put:])
        # the same link again, and one that was processed: not added, and the page says where each is
        for link, said in (("https://EXAMPLE.org/phone/post#top", f"Not added: already in the inbox, added {today}."),
                           ("arXiv:2111.06377", "Not added: already processed on 2026-11-10 (R03)."),
                           ("something to read", "Not added: not a link: paste a URL, an arXiv id or a DOI.")):
            paste(link)
            self.assertTrue(self.b.wait(f"document.getElementById('inbox-add-msg').textContent === {json.dumps(said)}"), f"{link}: {self.b.js('document.getElementById(`inbox-add-msg`).textContent')}")
            self.assertEqual(self.b.js("document.getElementById('inbox-link').value"), link)  # what was typed stays, to be mended
        time.sleep(2.5)  # a poll of the file leaves what was said
        self.assertEqual(self.b.js("document.getElementById('inbox-add-msg').textContent"), said)
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), now)
        self.assertEqual(self.b.js("(() => { const m = document.getElementById('inbox-add-msg').getBoundingClientRect(); return m.right <= innerWidth && innerWidth === %d && document.documentElement.scrollWidth <= innerWidth })()" % w), True)
        self.assertEqual(self.b.errors, [])

    def test_inbox_item_takes_a_reading_priority_a_why_and_a_discard(self):
        box = self.tmp / "vault" / "Inbox.md"
        before = box.read_text(encoding="utf-8")
        self.addCleanup(box.write_text, before, encoding="utf-8")
        lines = before.split("\n")
        today = datetime.date.today().isoformat()
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), "document.getElementById('inbox-toggle').click()"])
        keys = "[...document.querySelectorAll('#inbox-list .inbox-item')].map(li => li.dataset.key + ' ' + li.dataset.nth).join('|')"
        pressed = "[...document.querySelectorAll('[data-inbox-order]')].map(b => b.dataset.inboxOrder + ' ' + b.getAttribute('aria-pressed')).join('|')"
        blog, mae, mixup = "https://lilianweng.github.io/posts/2021-05-31-contrastive 0", "https://openreview.net/forum?id=abc123 0", "arxiv:2406.01234"
        by_priority = [mae, f"{mixup} 0", "arxiv:2501.00001 0", "doi:10.1109/cvpr.2022.01553 0", blog, "arxiv:2311.09876 0", f"{mixup} 1", "doi:10.1007/s11263-021-01453-z 0"]
        by_date = ["arxiv:2501.00001 0", f"{mixup} 0", "doi:10.1109/cvpr.2022.01553 0", blog, "arxiv:2311.09876 0", f"{mixup} 1", "doi:10.1007/s11263-021-01453-z 0", mae]
        row = lambda k: "document.querySelector(%s)" % json.dumps('#inbox-list .inbox-item[data-key="%s"][data-nth="%s"]' % tuple(k.rsplit(" ", 1)))
        self.assertEqual(self.b.js(keys).split("|"), by_priority)
        self.assertEqual(self.b.js(pressed), "priority true|date false")
        # the reading priority, the why and ✕ of every item are a finger's size, on the screen; so are the order's buttons
        small = self.b.js("[...document.querySelectorAll('#inbox-list .inbox-prio, #inbox-list .inbox-x, #inbox-list button.inbox-why, #inbox [data-inbox-order]')]"
                          ".filter(e => { const r = e.getBoundingClientRect(); return !(r.height >= 44 && r.width >= 44 && r.left >= 0 && r.right <= innerWidth) })"
                          ".map(e => e.className + ' ' + e.textContent.slice(0, 20) + ' ' + JSON.stringify(e.getBoundingClientRect()))")
        self.assertEqual(small, [])
        self.assertEqual(self.b.js("[document.querySelectorAll('#inbox-list .inbox-prio').length, document.querySelectorAll('#inbox-list .inbox-x').length,"
                                   " document.querySelectorAll('#inbox-list button.inbox-why').length, innerWidth, document.documentElement.scrollWidth <= innerWidth]"), [8, 8, 8, w, True])
        self.assertEqual(self.b.js(f"[{row(mae)}.querySelector('.inbox-prio').className, {row(mae)}.querySelector('.inbox-prio').dataset.priority, {row(blog)}.querySelector('.inbox-prio').className]"),
                         ["inbox-prio p-urgent", "urgent", "inbox-prio"])
        # the reading priority is an icon and no word, in a chip no wider than a finger needs
        self.assertEqual(self.b.js("[...document.querySelectorAll('#inbox-list .inbox-prio')].filter(b => b.tagName !== 'BUTTON' || b.textContent.trim() || !b.querySelector('svg') || b.getBoundingClientRect().width > 48 || !b.getAttribute('aria-label').includes('eading priority')).length"), 0)
        # by date, and still so after the page is loaded again; the file is as it was
        self.b.tap("[data-inbox-order=date]")
        self.assertTrue(self.b.wait(f"{keys} === {json.dumps('|'.join(by_date))}"), self.b.js(keys))
        self.b.open(self.url)
        self.assertTrue(self.b.wait(f"!document.getElementById('inbox').hidden && {keys} === {json.dumps('|'.join(by_date))}"), self.b.js(keys))
        self.assertEqual(self.b.js(pressed), "priority false|date true")
        self.assertEqual(box.read_text(encoding="utf-8"), before)
        self.b.tap("[data-inbox-order=priority]")
        self.assertTrue(self.b.wait(f"{keys} === {json.dumps('|'.join(by_priority))}"), self.b.js(keys))
        # a reading priority by taps on its icon: each tap steps it (none, low, medium, high, urgent), and the taps of one go
        # are written once, after the last; until then the item stays where the finger is
        prio = f"{row(blog)}.querySelector('.inbox-prio')"
        self.b.js(f"{prio}.scrollIntoView({{ block: 'center' }})")
        self.b.tap(f'#inbox-list .inbox-item[data-key="{blog.rsplit(" ", 1)[0]}"] .inbox-prio')
        self.assertTrue(self.b.wait(f"{prio}.dataset.priority === 'low'", 2), "a tap did not step the reading priority")
        self.assertEqual(self.b.js(f"(() => {{ const b = {prio}; b.focus(); b.click(); b.click(); b.click(); return [b.dataset.priority, b.className, b.getAttribute('aria-label').startsWith('Reading priority: urgent, of '), {keys}] }})()"),
                         ["urgent", "inbox-prio p-urgent pending", True, "|".join(by_priority)])
        self.assertTrue(self.b.wait(f"{keys}.startsWith({json.dumps(blog + '|' + mae)})"), self.b.js(keys))
        at = lines.index("- https://lilianweng.github.io/posts/2021-05-31-contrastive/")
        lines[at] += " · urgent"
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), lines)
        self.assertEqual(self.b.js(f"[{prio}.className, document.activeElement === {prio}]"), ["inbox-prio p-urgent", True])
        # one more tap after urgent is none again, and stepped all the way round nothing is written
        self.b.js(f"(() => {{ const b = {prio}; for (let i = 0; i < 5; i++) b.click() }})()")
        self.assertEqual(self.b.js(f"[{prio}.dataset.priority, {prio}.className]"), ["urgent", "inbox-prio p-urgent"])
        time.sleep(1.2)
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), lines)
        self.b.js("document.activeElement.blur()")

        def tap(selector):  # an item may be under the fold of the list
            self.b.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }})")
            self.b.tap(selector)

        def key(name, code):
            for kind in ("keyDown", "keyUp"):
                self.b.call("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code)

        # a why: a tap opens a field, Esc gives the edit up and not the panel, Enter saves it
        paper = "arxiv:2311.09876 0"
        why = f"{row(paper)}.querySelector('.inbox-why')?.textContent"
        tap(f"#inbox-list .inbox-item[data-key='arxiv:2311.09876'] .inbox-why")
        self.assertTrue(self.b.wait("document.activeElement.className === 'inbox-why-edit'"), "no field for the why")
        self.assertEqual(self.b.js("(() => { const r = document.activeElement.getBoundingClientRect(); return r.height >= 44 && r.right <= innerWidth && parseFloat(getComputedStyle(document.activeElement).fontSize) >= 16 })()"), True)
        self.b.call("Input.insertText", text="given up")
        key("Escape", 27)
        self.assertEqual(self.b.js(f"[document.getElementById('inbox').hidden, {why}, document.querySelectorAll('.inbox-why-edit').length]"), [False, "+ why", 0])
        tap(f"#inbox-list .inbox-item[data-key='arxiv:2311.09876'] .inbox-why")
        self.assertTrue(self.b.wait("document.activeElement.className === 'inbox-why-edit'"), "no field for the why")
        self.b.call("Input.insertText", text="for the related work")
        key("Enter", 13)
        self.assertTrue(self.b.wait(f"{why} === 'for the related work'", 4), self.b.js("document.getElementById('inbox-msg').textContent"))
        at = lines.index("- 2311.09876")
        lines[at] += " — for the related work"
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), lines)
        # a why that would read as a reading priority is not taken: the foot says so, and it stays in its field
        tap(f"#inbox-list .inbox-item[data-key='arxiv:2311.09876'] .inbox-why")
        self.assertTrue(self.b.wait("document.activeElement.className === 'inbox-why-edit'"), "no field for the why")
        self.b.js("document.activeElement.select()")
        self.b.call("Input.insertText", text="urgent")
        key("Enter", 13)
        self.assertTrue(self.b.wait("document.getElementById('inbox-msg').textContent.startsWith('Not changed: ')"), "nothing said of a why not taken")
        self.assertEqual(self.b.js("[document.querySelector('.inbox-why-edit').value, document.getElementById('inbox-msg').classList.contains('error')]"), ["urgent", True])
        # the sentence wraps in the foot: the page is no wider for it
        self.assertEqual(self.b.js("(() => { const m = document.getElementById('inbox-msg').getBoundingClientRect(); return [innerWidth, m.left >= 0 && m.right <= innerWidth, document.documentElement.scrollWidth <= innerWidth] })()"), [w, True, True])
        key("Escape", 27)
        self.assertEqual(self.b.js(f"[document.getElementById('inbox').hidden, {why}]"), [False, "for the related work"])
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), lines)
        # ✕ asks once: a first tap changes nothing, and leaving it takes the question back
        x = "#inbox-list .inbox-item[data-key='arxiv:2311.09876'] .inbox-x"
        said = f"document.querySelector({json.dumps(x)}).textContent"
        tap(x)
        self.assertTrue(self.b.wait(f"{said} === 'Discard?'"), self.b.js(said))
        self.assertEqual(self.b.js("(() => { const r = document.querySelector('.inbox-x.armed').getBoundingClientRect(); return r.right <= innerWidth && r.height >= 44 })()"), True)
        self.b.js("document.activeElement.blur()")
        self.assertTrue(self.b.wait(f"{said} === '✕'"), self.b.js(said))
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), lines)
        # a second tap discards it: out of the list, and kept whole under Discarded, its line as it was (docs/adr/0007)
        tap(x)
        self.assertTrue(self.b.wait(f"{said} === 'Discard?'"), self.b.js(said))
        tap(x)
        self.assertTrue(self.b.wait(f"!{row(paper)}", 4), self.b.js("document.getElementById('inbox-msg').textContent"))
        self.assertEqual(self.b.js("[document.querySelectorAll('#inbox-list .inbox-item').length, document.getElementById('inbox-count').textContent, document.getElementById('inbox-badge').textContent]"), [7, "7 items", "7"])
        foot = "document.getElementById('inbox-msg').textContent"
        self.assertEqual(self.b.js(foot), "Discarded: kept with its reading note. Paste its link again to bring it back.")
        self.assertEqual(self.b.js("document.documentElement.scrollWidth <= innerWidth"), True)
        kept = lines.pop(at)
        self.assertEqual(lines[-1], "")
        open_list = list(lines)
        lines[-1:] = ["", "## Discarded", "", kept, f"  - discarded {today}", ""]
        self.assertEqual(box.read_text(encoding="utf-8").split("\n"), lines)
        # its link pasted again brings it back as it was, at the end of the list, and the foot says so
        self.b.js("(() => { const f = document.getElementById('inbox-link'); f.focus(); f.select() })()")
        self.b.call("Input.insertText", text="2311.09876")
        self.b.tap("#inbox-save")
        self.assertTrue(self.b.wait(f"!!{row(paper)}", 4), self.b.js("document.getElementById('inbox-add-msg').textContent"))
        self.assertEqual(self.b.js(foot), f"Brought back as it was: you discarded it on {today}.")
        self.assertEqual(self.b.js("[document.querySelectorAll('#inbox-list .inbox-item').length, document.getElementById('inbox-badge').textContent]"), [8, "8"])
        back = box.read_text(encoding="utf-8").split("\n")
        self.assertEqual((kept in back[:back.index("## Discarded")], back[back.index("## Discarded"):]), (True, ["## Discarded", ""]))
        self.assertEqual(sorted(l for l in back if l.startswith(("- ", "* "))), sorted(l for l in open_list + [kept] if l.startswith(("- ", "* "))))
        self.assertEqual(self.b.js("[innerWidth, visualViewport.offsetTop, document.documentElement.scrollWidth <= innerWidth]"), [w, 0, True])
        self.assertEqual(self.b.errors, [])

    def test_inbox_item_has_a_reading_note_a_read_mark_and_discuss(self):
        """Case A as far as the page goes: the user quotes on the phone in the item's reading note,
        which saves itself into a file of its own; marks the item as read, in two taps; and the
        row's button reads Discuss from then on."""
        vault = self.tmp / "vault"
        box, folder = vault / "Inbox.md", vault / "Reading notes"
        before = box.read_text(encoding="utf-8")
        self.addCleanup(box.write_text, before, encoding="utf-8")
        self.addCleanup(shutil.rmtree, folder, True)
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), "document.getElementById('inbox-toggle').click()"])
        item = "#inbox-list .inbox-item[data-key='arxiv:2311.09876']"

        def tap(selector):  # an item may be under the fold of the list
            self.b.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }})")
            self.b.tap(selector)

        # every item has the sign, faint while its note holds nothing; none has a file
        self.assertEqual(self.b.js("[document.querySelectorAll('#inbox-list .inbox-note').length, document.querySelectorAll('#inbox-list .inbox-note.mine').length]"), [8, 0])
        tap(f"{item} .inbox-note")
        self.assertTrue(self.b.wait("!document.getElementById('reading').hidden && !document.getElementById('reading-text').readOnly"), "the reading note did not open")
        # the whole page, in the inbox's place; the text takes most of it; no file for a note only opened
        at = self.b.js("(() => { const r = document.getElementById('reading').getBoundingClientRect(), t = document.getElementById('reading-text').getBoundingClientRect(),"
                       " q = document.getElementById('reading-quote').getBoundingClientRect(), c = document.getElementById('reading-close').getBoundingClientRect();"
                       " const m = document.querySelector('main').getBoundingClientRect();"
                       " return [Math.round(r.left), Math.round(r.top - m.top), Math.round(r.width) === innerWidth, r.height > m.height - 4, t.height > innerHeight * 0.6, Math.min(q.height, c.height, c.width) >= 44,"
                       " document.getElementById('inbox').hidden, document.getElementById('reading-title').textContent, document.getElementById('reading-imp').hidden,"
                       " document.documentElement.scrollWidth <= innerWidth] })()")
        self.assertEqual(at, [0, 0, True, True, True, True, True, "arXiv 2311.09876", True, True])
        self.assertFalse(folder.exists())
        # a quote and a line of the user's own: saved a moment after typing stops
        self.b.js("document.getElementById('reading-text').focus()")
        self.b.call("Input.insertText", text="> The gain vanishes below 1k images\n\nmine")
        msg = "document.getElementById('reading-msg').textContent"
        self.assertTrue(self.b.wait(f"{msg} === 'Saved'", 4), self.b.js(msg))
        note = folder / "arxiv-2311.09876.md"
        self.assertEqual(note.read_text(encoding="utf-8"), "# arXiv 2311.09876\n<https://arxiv.org/abs/2311.09876>\n\n## My reading\n\n> The gain vanishes below 1k images\n\nmine\n")
        self.assertEqual(self.b.js("[document.getElementById('reading-count').textContent, document.getElementById('reading-file').textContent]"), ["1 quote", "Reading notes/arxiv-2311.09876.md"])
        # Paste as quote, with a line selected: the line becomes a quote
        self.b.js("(() => { const t = document.getElementById('reading-text'); t.focus(); t.setSelectionRange(t.value.length - 4, t.value.length) })()")
        tap("#reading-quote")
        self.assertTrue(self.b.wait("document.getElementById('reading-text').value.endsWith('\\n\\n> mine')"), self.b.js("document.getElementById('reading-text').value"))
        # with nothing selected it waits for the user's own paste, which goes in as a quote of its own
        self.b.js("(() => { const t = document.getElementById('reading-text'); t.focus(); t.setSelectionRange(t.value.length, t.value.length) })()")
        tap("#reading-quote")
        armed = "document.getElementById('reading-quote').getAttribute('aria-pressed') === 'true'"
        if self.b.wait(armed, 2):
            self.b.js("(() => { const d = new DataTransfer(); d.setData('text/plain', '  pasted one\\r\\npasted two\\n\\n'); "
                      "document.getElementById('reading-text').dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })) })()")
            self.assertTrue(self.b.wait("document.getElementById('reading-text').value.endsWith('> mine\\n\\n>   pasted one\\n> pasted two\\n\\n')"), self.b.js("document.getElementById('reading-text').value"))
            self.assertFalse(self.b.js(armed))
        self.assertTrue(self.b.wait(f"{msg} === 'Saved'", 4), self.b.js(msg))
        self.assertIn("\n\n> mine\n", note.read_text(encoding="utf-8"))
        # Claude saves its impression meanwhile (the plugin's write): shown folded under the text, and no conflict with what is typed next
        text = note.read_text(encoding="utf-8")
        note.write_text(text + "\n## Claude's impression (2026-11-24)\n\n### Claims\n\nIt claims x.\n", encoding="utf-8")
        self.assertTrue(self.b.wait("!document.getElementById('reading-imp').hidden", 5), "the impression is not shown")
        self.assertEqual(self.b.js("[document.getElementById('reading-imp').open, document.getElementById('reading-imp-head').textContent, document.getElementById('reading-imp-text').textContent]"),
                         [False, "Claude's impression · 2026-11-24", "### Claims\n\nIt claims x."])
        self.b.js("(() => { const t = document.getElementById('reading-text'); t.focus(); t.setSelectionRange(0, 0) })()")
        self.b.call("Input.insertText", text="first\n\n")
        self.assertTrue(self.b.wait(f"{msg} === 'Saved'", 4), self.b.js(msg))
        now = note.read_text(encoding="utf-8")
        self.assertTrue(now.startswith("# arXiv 2311.09876\n<https://arxiv.org/abs/2311.09876>\n\n## My reading\n\nfirst\n\n> The gain") and now.endswith("\n\n## Claude's impression (2026-11-24)\n\n### Claims\n\nIt claims x.\n"), now)
        self.assertEqual(self.b.js("(() => { const m = document.getElementById('reading').getBoundingClientRect(); return [innerWidth, m.right <= innerWidth, document.documentElement.scrollWidth <= innerWidth] })()"), [w, True, True])
        # closed: the inbox is back, the sign is lit, and the inbox's file was never written
        tap("#reading-close")
        self.assertTrue(self.b.wait(f"document.getElementById('reading').hidden && !document.getElementById('inbox').hidden && !!document.querySelector({json.dumps(item + ' .inbox-note.mine.imp')})", 5), "back in the inbox, the sign is not lit")
        self.assertEqual(box.read_text(encoding="utf-8"), before)
        # the read mark: the first tap asks, the second sets it and asks the chat; the button reads Discuss
        mark, button, foot = f"{item} .inbox-read", f"{item} .inbox-process", "document.getElementById('inbox-msg').textContent"
        self.assertEqual(self.b.js(f"[document.querySelector({json.dumps(mark)}).textContent, document.querySelector({json.dumps(button)}).textContent]"), ["mark read", "Process"])
        tap(mark)
        self.assertTrue(self.b.wait(f"document.querySelector({json.dumps(mark)}).textContent === 'Mark as read?'"), "the mark did not ask")
        self.assertEqual(box.read_text(encoding="utf-8"), before)
        fits = self.b.js(f"(() => {{ const r = document.querySelector({json.dumps(mark)}).getBoundingClientRect(); return r.right <= innerWidth && r.height >= 44 && document.documentElement.scrollWidth <= innerWidth }})()")
        self.assertTrue(fits, "the question does not fit the row")
        tap(mark)
        self.assertTrue(self.b.wait(f"{foot}.startsWith('Marked as read.')", 4), self.b.js(foot))
        today = datetime.date.today().isoformat()
        self.assertIn(f"- 2311.09876 · read {today}\n", box.read_text(encoding="utf-8"))
        self.assertTrue(self.b.wait(f"document.querySelector({json.dumps(button)}).textContent === 'Discuss'"), "the button does not read Discuss")
        self.assertEqual(self.b.js(f"[document.querySelector({json.dumps(mark)}).textContent, document.querySelector({json.dumps(mark)}).getAttribute('aria-pressed'), document.querySelectorAll('#inbox-list .inbox-process[data-action=discuss]').length]"), ["✓ read", "true", 1])
        time.sleep(0.3)
        # ✕ asks once, whatever the item's note holds: a discard keeps the note with the item (docs/adr/0007)
        tap(f"{item} .inbox-x")
        self.assertTrue(self.b.wait(f"document.querySelector({json.dumps(item + ' .inbox-x')}).textContent === 'Discard?'"), "✕ did not ask")
        self.assertEqual(self.b.js(f"(() => {{ const r = document.querySelector({json.dumps(item + ' .inbox-x')}).getBoundingClientRect(); return r.right <= innerWidth && document.documentElement.scrollWidth <= innerWidth }})()"), True)
        self.b.js("document.activeElement && document.activeElement.blur()")
        self.assertTrue(note.exists())
        # the mark taken off, in one tap: the line as it was
        tap(mark)
        self.assertTrue(self.b.wait(f"document.querySelector({json.dumps(button)}).textContent === 'Process'", 4), "the mark was not taken off")
        self.assertEqual(box.read_text(encoding="utf-8"), before)
        self.assertEqual(self.b.errors, [])

    def test_a_close_that_waits_is_confirmed_in_the_reading_note(self):
        """Case D as far as the page goes: Claude's close, refused for quotes the user left out,
        waits in the item's reading note (docs/adr/0009). The row's sign says so; the view shows
        the close and the quotes it leaves out, above the text; one tap closes the item, and its
        note is kept in Processed/ without the close's line."""
        vault = self.tmp / "vault"
        box, folder = vault / "Inbox.md", vault / "Reading notes"
        before = box.read_text(encoding="utf-8")
        self.addCleanup(box.write_text, before, encoding="utf-8")
        self.addCleanup(shutil.rmtree, folder, True)
        folder.mkdir()
        mine = "# arXiv 2311.09876\n<https://arxiv.org/abs/2311.09876>\n\n## My reading\n\n> kept elsewhere\n\n> left out on purpose\n\nmine\n"
        note, kept = folder / "arxiv-2311.09876.md", folder / "Processed" / "arxiv-2311.09876.md"
        note.write_text(mine.replace("\n\n## My reading", "\nClose to confirm: → R03 (asked 2026-12-01)\n\n## My reading", 1), encoding="utf-8")
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), "document.getElementById('inbox-toggle').click()"])
        item = "#inbox-list .inbox-item[data-key='arxiv:2311.09876']"

        def tap(selector):  # an item may be under the fold of the list
            self.b.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }})")
            self.b.tap(selector)

        self.assertTrue(self.b.wait(f"!!document.querySelector({json.dumps(item + ' .inbox-note.closing')})", 5), "the row's sign does not say a close waits")
        self.assertEqual(self.b.js("document.querySelectorAll('#inbox-list .inbox-note.closing').length"), 1)
        tap(f"{item} .inbox-note")
        self.assertTrue(self.b.wait("!document.getElementById('reading').hidden && !document.getElementById('reading-closing').hidden", 5), "the close is not shown")
        at = self.b.js("(() => { const g = document.getElementById('reading-closing-go').getBoundingClientRect(), t = document.getElementById('reading-text').getBoundingClientRect();"
                       " return [document.getElementById('reading-closing-text').textContent, document.getElementById('reading-closing-left').textContent,"
                       " g.height >= 44, g.right <= innerWidth, t.height > innerHeight * 0.4, document.documentElement.scrollWidth <= innerWidth] })()")
        self.assertEqual(at, ["Claude's close waits for you: → R03. 2 of your 2 quotes are not in R03: they stay here, in the reading note kept with the item.",
                              "> kept elsewhere\n\n> left out on purpose", True, True, True, True])
        tap("#reading-closing-go")
        foot = "document.getElementById('inbox-msg').textContent"
        self.assertTrue(self.b.wait(f"document.getElementById('reading').hidden && !document.getElementById('inbox').hidden && {foot}.startsWith('Closed')", 5), self.b.js(foot))
        self.assertEqual(self.b.js(foot), "Closed → R03. Its reading note is kept in Reading notes/Processed/arxiv-2311.09876.md, with the 2 quotes you left out.")
        self.assertTrue(self.b.wait(f"!document.querySelector({json.dumps(item)})", 5), "the item is still in the inbox's list")
        today = datetime.date.today().isoformat()
        self.assertTrue(box.read_text(encoding="utf-8").endswith(f"\n- {today} https://arxiv.org/abs/2311.09876 → R03\n"), box.read_text(encoding="utf-8"))
        self.assertEqual((note.exists(), kept.read_text(encoding="utf-8")), (False, mine))
        self.assertEqual(self.b.errors, [])

    def test_inbox_process_is_a_chip_and_a_brief_shows_at_a_tap(self):
        box = self.tmp / "vault" / "Inbox.md"
        before = box.read_text(encoding="utf-8")
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), "document.getElementById('inbox-toggle').click()"])

        def tap(selector):  # an item may be under the fold of the list
            self.b.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }})")
            self.b.tap(selector)

        # Process on every item and the mark of the briefed one: a finger's size, on the screen
        small = self.b.js("[...document.querySelectorAll('#inbox-list .inbox-process, #inbox-list .inbox-briefed, #inbox-list .inbox-note, #inbox-list .inbox-read')]"
                          ".filter(e => { const r = e.getBoundingClientRect(); return !(r.height >= 44 && r.width >= 44 && r.left >= 0 && r.right <= innerWidth) })"
                          ".map(e => e.className + ' ' + e.textContent.slice(0, 20) + ' ' + JSON.stringify(e.getBoundingClientRect()))")
        self.assertEqual(small, [])
        self.assertEqual(self.b.js("[document.querySelectorAll('#inbox-list .inbox-process').length, [...document.querySelectorAll('#inbox-list .inbox-briefed')].map(b => b.textContent + ' ' + b.closest('li').dataset.key),"
                                   " [...document.querySelectorAll('#inbox-list .inbox-process')].every(b => b.textContent === 'Process' && !b.disabled), innerWidth, document.documentElement.scrollWidth <= innerWidth]"),
                         [8, ["briefed 2026-11-20 arxiv:2406.01234"], True, w, True])
        # the brief is shut until its mark is tapped; then its lines, under the item and within the screen
        mark, brief = "#inbox-list .inbox-briefed", "document.querySelector('#inbox-list .inbox-brief')"
        state = (f"(() => {{ const b = {brief}, r = b.getBoundingClientRect(); return [b.hidden, document.querySelector({json.dumps(mark)}).getAttribute('aria-expanded'),"
                 " [...b.children].map(l => l.textContent), b.hidden || (r.left >= 0 && r.right <= innerWidth && r.height > 0)] })()")
        lines = ["claims strong augmentation still helps at ViT-H scale", "touches R07, E12", "recommends: reference under D04"]
        self.assertEqual(self.b.js(state), [True, "false", lines, True])
        tap(mark)
        self.assertTrue(self.b.wait(f"!{brief}.hidden"), "the brief is not shown")
        self.assertEqual(self.b.js(state), [False, "true", lines, True])
        self.assertEqual(self.b.js(f"{brief}.closest('li').dataset.key"), "arxiv:2406.01234")
        # it stays open when the list is drawn again
        self.b.tap("[data-inbox-order=date]")
        self.assertTrue(self.b.wait("document.querySelector('[data-inbox-order=date]').getAttribute('aria-pressed') === 'true'"))
        self.assertEqual(self.b.js(state), [False, "true", lines, True])
        self.b.tap("[data-inbox-order=priority]")
        tap(mark)
        self.assertTrue(self.b.wait(f"{brief}.hidden"), "the brief is not shut")
        # Process asks the chat: the foot says so, the button waits against a second tap, nothing is written
        foot = "document.getElementById('inbox-msg').textContent"
        first = "#inbox-list .inbox-item[data-key='arxiv:2406.01234'][data-nth='0'] .inbox-process"
        tap(first)
        self.assertTrue(self.b.wait(f"{foot} === 'Asked in the chat: Claude reads it on its own and gives its brief there.'", 4), self.b.js(foot))
        self.assertEqual(self.b.js(f"[document.querySelector({json.dumps(first)}).disabled, document.getElementById('inbox-msg').classList.contains('error')]"), [True, False])
        other = "#inbox-list .inbox-item[data-key='arxiv:2311.09876'] .inbox-process"
        tap(other)
        self.assertTrue(self.b.wait(f"{foot} === 'Asked in the chat: Claude reads it on its own and gives its brief there.'", 4), self.b.js(foot))
        self.assertEqual(self.b.js("[...document.querySelectorAll('#inbox-list .inbox-process')].filter(b => b.disabled).length"), 2)
        self.assertEqual(self.b.js("(() => { const m = document.getElementById('inbox-msg').getBoundingClientRect(); return [innerWidth, m.left >= 0 && m.right <= innerWidth, document.documentElement.scrollWidth <= innerWidth] })()"), [w, True, True])
        self.assertEqual(box.read_text(encoding="utf-8"), before)
        self.assertEqual(self.b.errors, [])
        # a page that may not write has no Process; the brief is still read
        self.b.js("try { localStorage.clear() } catch (e) {}")
        self.b.open(re.sub(r"\?token=[^&#]+", "", self.url))
        self.b.js("document.getElementById('inbox-toggle').click()")
        self.assertTrue(self.b.wait("document.querySelectorAll('#inbox-list .inbox-item').length === 8"), "the read-only page lists no items")
        self.assertEqual(self.b.js("[document.querySelectorAll('#inbox-list .inbox-process').length, document.querySelectorAll('#inbox-list .inbox-briefed').length]"), [0, 1])
        tap(mark)
        self.assertTrue(self.b.wait(f"!{brief}.hidden"), "the brief is not shown on a read-only page")

    def test_back_returns_from_a_deck_to_the_decks(self):
        w, h = SIZES[0]
        self.back_closes(w, h, [page("slides"), "document.querySelector('.sl-item').click()"],
                         "document.getElementById('sl-body').dataset.pane === 'text' && !!document.querySelector('#sl-cm .CodeMirror')", "a deck's text")
        self.assertEqual(self.b.js("document.getElementById('sl-body').dataset.pane"), "list")

    def test_comment_on_a_selection_by_touch(self):
        """A long press selects (no mouseup), the bar comes once the selection rests, a tap on Comment opens the composer."""
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), tap_node("D00")])
        self.assertTrue(self.b.wait("[...document.querySelectorAll('#note p')].some(p => p.textContent.length > 40)"))
        self.b.js("""(() => { const p = [...document.querySelectorAll('#note p')].find(p => p.textContent.length > 40);
            const t = document.createTreeWalker(p, NodeFilter.SHOW_TEXT).nextNode();
            getSelection().setBaseAndExtent(t, 0, t, Math.min(20, t.length)) })()""")
        self.assertTrue(self.b.wait("!document.getElementById('sel-bar').hidden"), "no bar under a touch selection")
        r = self.b.js("(() => { const r = document.getElementById('sel-bar').getBoundingClientRect(); return [r.top, r.bottom] })()")
        self.assertLessEqual(r[1], h, "the bar is below the screen")
        self.b.tap("#sel-bar [data-compose=comment]")
        self.assertTrue(self.b.wait("!document.getElementById('composer').hidden"), "a tap on Comment did not open the composer")

    def test_back_returns_to_the_note_a_link_came_from(self):
        w, h = SIZES[0]
        self.b.size(w, h)
        self.screen([page("tree"), tap_node("D00")])
        self.assertTrue(self.b.wait("[...document.querySelectorAll('#note a')].some(a => /E01/.test(a.textContent))"))
        self.b.js("[...document.querySelectorAll('#note a')].find(a => /E01/.test(a.textContent)).click()")
        self.assertTrue(self.b.wait("/E01/.test(document.querySelector('#note h1') && document.querySelector('#note h1').textContent)"))
        self.b.js("history.back()")
        self.assertTrue(self.b.wait("/D00/.test(document.querySelector('#note h1') && document.querySelector('#note h1').textContent)"),
                        "Back from E01 did not show D00 again")
        self.b.js("history.back()")
        self.assertTrue(self.b.wait("document.getElementById('drawer').hidden"), "the second Back did not close the note")


if __name__ == "__main__":
    unittest.main()
