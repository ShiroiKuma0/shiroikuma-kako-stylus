#!/usr/bin/env python3
"""Timing test for the fork's preinstalled style library: what one inserted element costs.

`verify-default-styles.py` asserts what the library paints.  It cannot see what the library COSTS,
and a rule can be right on every pixel and still make a page crawl: through 2.4.10.121 nearly every
element a script inserted on a large page took 170-590 ms of style recalculation, all of it from
`:has()` in `ui: overlays` (RESTYLE COST in `make-default-styles.py`).

Builds .scratch/timing.html -- a synthetic page of about ten thousand elements shaped the way the
law needs: deep nesting, long rows of siblings, pictures, films and controls mixed in -- with the
library's global styles injected, and a script that inserts and removes one element at a time at
a fixed set of places and writes what each cost into `#results`.

  firefox --headless --profile "$PWD/.scratch/ffprof" --window-size=1000,900 \\
    --screenshot "$PWD/.scratch/timing-gecko.png" "file://$PWD/.scratch/timing.html"

Two kinds of place are measured, and only the first is asserted:

  deep    inside a card, a list entry, a player, a toolbar -- where pages insert things.  The
          median over these, per tag, must stay under BUDGET_MS.  The 2.4.10.121 library scores
          far over it here; pass `--lib <file>` to time another library JSON and see.
  wide    a box with hundreds of later siblings.  Gecko restyles every later sibling of a
          `:has()` anchor with its whole subtree (servo/ports/geckolib/glue.rs,
          `relative_selector_invalidated_at`), so such a place costs a restyle of most of the page
          whatever a selector does, short of never matching a `div`.  Reported, not asserted.

Flush with `document.body.offsetWidth`.  `getComputedStyle(document.body)` does not resolve the
pending restyle of a subtree, and a timing built on it measures nothing.
"""
import html, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lib_path = os.path.join(ROOT, "src", "background", "fork-default-styles.json")
if "--lib" in sys.argv:
    lib_path = sys.argv[sys.argv.index("--lib") + 1]
lib = json.load(open(lib_path, encoding="utf-8"))
globals_ = [s for s in lib if not s["sections"][0]["domains"] and s["enabled"]
            and not s.get("inclusions")]
BUDGET_MS = 20

sheets = "\n".join('<style class="stylus" data-name="%s">%s</style>'
                   % (html.escape(s["name"]), s["sections"][0]["code"]) for s in globals_)

CARD = ('<div class="card"><a class="thumb" href="#c"><img alt="" width="160" height="90"></a>'
        '<div class="body"><h3><a href="#c">A title</a></h3><p>Some words <span>and more</span></p>'
        '<div class="row"><button>Save</button><span class="count">12</span></div></div></div>')
ENTRY = '<li><div class="entry"><span>An entry</span> <a href="#e">more</a></div></li>'
WIDGET = '<div class="widget"><div><div><button>Open</button><span>a widget</span></div></div></div>'
PLAYER = ('<div class="stage"><div class="player"><video></video><div class="layer"><div></div></div>'
          '<div class="bar"><button>Play</button><button>Mute</button><div class="progress">'
          '<div></div></div></div></div></div>')
SECTION = ('<section><h2>A section</h2><div class="grid">%s</div>%s<ul class="feed">%s</ul>'
           '</section>' % (CARD * 120, PLAYER, ENTRY * 150))

PAGE = """<!doctype html><meta charset="utf-8"><title>timing</title>
<style id="page">
  body { font-family: sans-serif; background: #fff; color: #222; }
  .grid { display: flex; flex-wrap: wrap; } .card { width: 170px; background: #fff; }
  .player { position: relative; width: 640px; height: 360px; }
  .layer { position: absolute; inset: 0; }
</style>
__SHEETS__
<body>
<header><nav><a href="#a">Home</a> <a href="#b">New</a> <button>Menu</button></nav></header>
<div class="wrap"><div class="column"><main>__SECTIONS__</main></div></div>
<aside><h2>Aside</h2><ul>__ENTRIES__</ul></aside>
__WIDGETS__
<script>
const flush = () => document.body.offsetWidth;
const pair = (p, tag) => { flush(); const t = performance.now(); const d = document.createElement(tag);
  p.appendChild(d); flush(); d.remove(); flush(); return performance.now() - t; };
const med = a => { a = [...a].sort((x, y) => x - y); return a[a.length >> 1]; };
const once = (p, tag) => med([pair(p, tag), pair(p, tag), pair(p, tag)]);
const q = s => document.querySelector(s);
const DEEP = {
  'the words of a card': q('section:nth-of-type(2) .card:nth-child(40) .body'),
  'the button row of a card': q('section:nth-of-type(2) .card:nth-child(41) .row'),
  'the picture link of a card': q('section:nth-of-type(2) .card:nth-child(42) .thumb'),
  'a heading in a card': q('section:nth-of-type(1) .card:nth-child(7) h3'),
  'a list entry': q('section:nth-of-type(2) .feed li:nth-child(75) .entry'),
  'a player': q('section:nth-of-type(2) .player'),
  'the bar of a player': q('section:nth-of-type(2) .bar'),
  'the navigation': q('nav'),
  'inside a widget': q('.widget:nth-of-type(30) > div > div'),
};
const WIDE = {
  'a card with 80 later siblings': q('section:nth-of-type(2) .card:nth-child(40)'),
  'a list item with 75 later siblings': q('section:nth-of-type(2) .feed li:nth-child(75)'),
  'the first section': q('section:nth-of-type(1)'),
  'a widget on the page with 50 later siblings': q('.widget:nth-of-type(10)'),
  'the page itself': document.body,
};
const TAGS = ['div', 'span', 'img', 'video', 'button', 'a'];
const BUDGET = __BUDGET__;
const lines = [], fails = [];
const row = (name, el) => TAGS.map(t => once(el, t));
lines.push(document.querySelectorAll('*').length + ' elements, ' +
           document.querySelectorAll('style.stylus').length + ' sheets; ms per insert-and-remove');
lines.push('');
lines.push(TAGS.map(t => t.padStart(7)).join('') + '   deep');
const deep = Object.entries(DEEP).map(([n, el]) => [n, row(n, el)]);
for (const [n, r] of deep) lines.push(r.map(v => v.toFixed(0).padStart(7)).join('') + '   ' + n);
const medians = TAGS.map((t, i) => med(deep.map(([, r]) => r[i])));
lines.push(medians.map(v => v.toFixed(0).padStart(7)).join('') + '   MEDIAN (budget ' + BUDGET + ')');
TAGS.forEach((t, i) => { if (medians[i] > BUDGET) fails.push(t + ' ' + medians[i].toFixed(0) + ' ms'); });
lines.push('');
lines.push(TAGS.map(t => t.padStart(7)).join('') + '   wide (reported, not asserted)');
for (const [n, el] of Object.entries(WIDE))
  lines.push(row(n, el).map(v => v.toFixed(0).padStart(7)).join('') + '   ' + n);
lines.push('');
lines.push(fails.length ? 'FAILED: over budget for ' + fails.join(', ') : 'PASSED');
const out = document.createElement('pre');
out.id = 'results';
out.textContent = lines.join('\\n');
out.setAttribute('style', 'all:initial;display:block;white-space:pre;font:13px monospace;'
  + 'background:#000;color:' + (fails.length ? '#ff5555' : '#00ff00') + ';padding:12px');
document.body.replaceChildren(out);
</script>
"""
out = os.path.join(ROOT, ".scratch", "timing.html")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w", encoding="utf-8").write(
    PAGE.replace("__SHEETS__", sheets).replace("__SECTIONS__", SECTION * 3)
        .replace("__ENTRIES__", ENTRY * 40).replace("__WIDGETS__", WIDGET * 60)
        .replace("__BUDGET__", str(BUDGET_MS)))
print("%s  <-  %s (%d enabled global styles)" % (out, os.path.basename(lib_path), len(globals_)))
