#!/usr/bin/env python3
"""Generate the fork's default style library for 白い熊 Stylus.

A bg/fg matrix of ten global styles that occupy popup positions 1-9 and 0, three typography
globals, nine UI-affordance globals, and the site-specific leftovers from the old Stylish export.
Per-site tuning is Stylus' own per-style exclusions.

Shipped preinstalled: src/background/fork-default-styles.json, imported by
src/background/fork-default-styles.js on the first start of a profile.  Pass --tmp to also drop a
stamped copy in ~/tmp for hand-importing into a profile that already exists.

### The specificity ladder

An `!important` declaration only beats another `!important` by specificity, so a blanket `*` rule
at (0,0,0) loses to any page rule as ordinary as `.card { background: #fff !important }`.  That is
why white sidebars, white cards and coloured buttons survived earlier versions of this library.

Every rule that has to win such a fight therefore carries `:not(#sk-never)` — an id that matches
nothing, worth (1,0,0) — and the layers are kept apart deliberately:

    (1,0,0)   the bg/fg/border blankets            *:not(#sk-never)
    (1,0,1)   their element groups                 div:not(#sk-never)
    (1,1,x)   UI affordances that must beat both   button:not(#sk-never), a:any-link:not(...)

Typography is left at upstream weights: nothing competes with it, and lifting it would mean
lifting the icon carve-outs in step for no gain.

### RESTYLE COST — what a `:has()` may look at

Measured in Gecko 162 on a video site's watch page (13 700 elements, 426 children of <body>):
with the library as it stood through 2.4.10.121, nearly every element a script inserted ANYWHERE
cost 170-590 ms of style recalculation, against 1 ms with no sheets — a page that scrolls in
thumbnails or updates its player crawled.  All of it came from `:has()` in `ui: overlays`, and
the law behind it is in Gecko's own source (servo/ports/geckolib/glue.rs,
`relative_selector_invalidated_at`; servo/components/selectors/matching.rs):

  * An inserted or removed element that the ARGUMENT of a `:has()` could match makes every
    element that could be its ANCHOR a candidate.  How far the argument looks decides who that
    is.  `:has(> x)` — the parent, one element.  `:has(+ x)`, `:has(~ x)` — the earlier siblings.
    Anything further — `:has(x)`, `:not(:has(x))`, `:has(> * > x)`, `:has(~ * x)`, `:has(+ * >
    x)`, a list of fixed depths too — EVERY ancestor, or every earlier sibling of every ancestor.
  * A candidate is an anchor when the REST of the selector matches it, with every `:has()`
    taken as true.  So only real tests keep one out: the type, a class, an attribute, and the
    compounds to the LEFT of it (`button + div:has(...)` is tested for the button).  Another
    `:has()` in the compound, a `:nth-child()`, a `:where(:not(:has(...)))` do not.
  * For a `:has()` on the SUBJECT, each anchor is restyled — and so is every LATER SIBLING of it,
    with its whole subtree.  (The engine does that for `:nth-child(... of S)`, and tests for any
    sibling combinator ever matched under the parent, which is every parent on every page.)  The
    later siblings of all the ancestors of an element are, together, most of the page.
  * A `:has()` on a NON-subject compound restyles only what the rest of the selector reaches
    from the anchor, one element at a time.

So, for a subject that is `*` or a bare `div`:

  1. `:has()` on the SUBJECT looks one step only: `> x`, `+ x`, `~ x`.
  2. A deeper look goes on a NON-subject compound (`A:has(x) ~ S`, `A:has(x) > S`).
  3. Where a deeper look on the subject cannot be avoided, the selector carries a real test that
     the ancestors of an ordinary insertion fail: a class key on the subject (the drop zone's
     frame, the toolbar gap), an attribute of the document (the player's own document), or a
     typed compound to the left of it.
  4. A typed subject that ancestors rarely are — `a`, `span`, `aside`, `[role=dialog]` — may look
     as deep as it needs.

What is left after that is the one-step case at a box with hundreds of later siblings — a child
appended straight to a body-level box, or to one entry of a long list: the later siblings are
restyled whatever the selector says, as long as it matches a `div` at all.  Only the engine can
take that away.

`tools/verify-default-styles.py` does not see any of this; `tools/time-default-styles.py` does,
on a synthetic page, and a new layer is not done until that passes.  The per-rule scans are in
`.scratch/perf/` (`attr.py`, with `LOO=1` for leave-one-out — rules multiply each other, so a
rule that scores well alone proves nothing).  ⚠ Flush with `document.body.offsetWidth` when
timing: `getComputedStyle(document.body)` does not resolve the pending restyle of a subtree, and
a first analysis built on it measured nothing.
"""
import json
import os
import sys
from datetime import datetime

# --- the specificity guard -------------------------------------------------
NEVER = ":not(#sk-never)"      # (1,0,0) — beats page `!important` up to class level
NEVER_CLS = ":not(.sk-never)"  # (0,1,0) — where only class level is needed

# --- selector groups -------------------------------------------------------
ALL = ["*"]
GROUND = ["html", "body"]
DIV = ["div"]
BLOCKS = ["section", "article", "main", "aside", "nav", "header", "footer", "form",
          "ul", "ol", "table", "thead", "tbody", "tfoot", "tr"]
TEXT = ["p", "span", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
        "blockquote", "dt", "dd", "figcaption", "label"]
EVERY = GROUND + DIV + BLOCKS + TEXT

# --- the shared "not prose" list -------------------------------------------
# Matches how icon systems are built rather than which site is using them.
# [class*="icon" i] is the workhorse: case-insensitive substring catches icon,
# Icon, nav-icon, IconButton, icon-search and most styled-components output.
# [aria-hidden="true"] is the other high-yield one: decorative icons carry it.
ICONS = [
    "i", "svg", "use", "symbol",
    '[class*="icon" i]', '[class*="glyph" i]', '[class*="symbol" i]', '[class*="ico-" i]',
    ".fa", '[class*="fa-"]', '[class*="material-icons"]', '[class*="material-symbols"]',
    '[class*="octicon"]', '[class*="bi-"]', '[class*="emoji" i]',
    '[role="img"]', '[aria-hidden="true"]',
]
CONTROLS = [
    "button", "input", "select", "textarea", "option", "optgroup",
    "progress", "meter", "summary",
    '[role="button"]', '[role="tab"]', '[role="menuitem"]',
    '[role="switch"]', '[role="checkbox"]', '[role="radio"]',
]
MEDIA = ["img", "picture", "video", "canvas", "object", "embed", "iframe"]
# The one element of MEDIA that is a window onto another document rather than a surface of this
# one. `object` and `embed` are the same in kind, but they are NOT in this list: `ui: image-ground`
# already hands them its mid grey at (1,0,1), the very weight this carve-out needs, and two rules
# of equal weight are decided by whichever sheet was injected last. A transparent overlay is an
# iframe in every case met; a plugin element is artwork, and artwork is what the grey is for.
FRAMES = ["iframe"]
# ⚠ ...and a DRAWING SURFACE is a window too, onto whatever it does not draw.  A <canvas> is
# painted by a script and is transparent everywhere the script has drawn nothing; an <svg> is the
# same thing declared instead of scripted.  So the element's own ground is never the drawing — it
# is what shows THROUGH the drawing, and on a layer stacked over a picture that is the picture.
# A mapping site is where it boards the whole thing up: the tiles are <img>s absolutely positioned
# inside zero-sized boxes, and laid across them at the full size of the viewport are a <canvas>
# carrying the labels and route geometry and an <svg> carrying the cadastral outlines.  `bg all`
# paints `*` at (1,0,0), nothing else reaches either element — `ui: image-ground` deliberately
# covers only `img`/`picture`/`object`/`embed`, and `svg` is in ICONS, which is exempt from the
# grey — so both came out opaque black and the map rendered as one black rectangle.
#
# Transparent rather than the grey, and that is the whole argument: the grey exists so a picture's
# own ink is legible whichever way it runs, but a drawing surface that draws nothing is MEANT to
# be seen through, and a mid grey there is the same sheet black was.  The cost of transparency is
# nil wherever the blankets have run — an unpainted box shows its ancestor, and its ancestor is
# black — and it is only where the ancestor is NOT black, over a picture or another drawing, that
# the two differ at all; there transparency is the whole point.  No tie to worry about either:
# `canvas:not(#sk-never)` and `svg:not(#sk-never)` weigh (1,0,1), and nothing else in the library
# gives either element a ground, which is exactly what kept `object` and `embed` out of FRAMES.
DRAWINGS = ["canvas", "svg"]
# An icon is not the only thing a site draws as an empty box with a background image, and the
# `:empty` sweep in `ui: strip-backdrops` cannot tell such a picture from a decorative strip. Same
# heuristic as ICONS — match how the thing is NAMED — carrying the words that mean "this
# background is a picture": reCAPTCHA's privacy badge is
# `<div class="rc-anchor-logo-img rc-anchor-logo-img-large">` with `background: url(logo_48.png)`,
# and nothing in ICONS comes close to it, so the sweep erased the logo and left an empty box.
# The asymmetry that governs the whole file applies here too: guess wrong sparing something and a
# decorative bar stays visible, which is cosmetic; guess wrong stripping something and content is
# simply gone.
# `poster`, `preview` and `cover` were added when the same heuristic had to serve a second
# rule: a video player's poster frame is a background image on the <button> that covers the
# player until you press it, and the class carrying it says so — `…placeholderWithPoster…`.
ART = ['[class*="logo" i]', '[class*="brand" i]', '[class*="badge" i]', '[class*="avatar" i]',
       '[class*="sprite" i]', '[class*="flag" i]', '[class*="thumb" i]', '[class*="img" i]',
       '[class*="photo" i]', '[class*="picture" i]', '[class*="poster" i]',
       '[class*="preview" i]', '[class*="cover" i]']
# The things that look and behave like a button. Split from the void `input` forms because
# `:empty` is always true of a void element and so can tell you nothing about it.
BUTTONS = ["button", "select", '[role="button"]', '[role="tab"]', '[role="switch"]']
BUTTON_INPUTS = ['input[type="submit"]', 'input[type="button"]', 'input[type="reset"]']
# ⚠ ...and `:empty` is Selectors Level 3, where a single space is content. Every repair in this
# file that spares a box BECAUSE it is empty is defeated by one character of whitespace — and a
# page that draws a control's label as a background image has to put SOMETHING in the box, or an
# inline element with no content collapses. The oldest idiom for an icon button is therefore
# exactly `<a class="button reply" role="button" href="#"> </a>`, one U+0020 and nothing else.
# A webmail's classic skin writes all twenty of its toolbar, select and paging buttons that way,
# and the whole strip came out as black pills with nothing in them: `ui: controls` strips a
# control's background image unless the control is `:empty`, and not one of them was.
#
# Selectors Level 4 redefines `:empty` to tolerate whitespace, and no engine ships that yet
# (measured in both: a space says false). Gecko ships the same definition under its own name,
# `:-moz-only-whitespace`, and Gecko is the engine we ship to. It goes inside `:is()`, which is
# forgiving, so an engine that does not know the term drops the term rather than the rule and
# keeps today's behaviour; `:not()` would NOT do, its list being non-forgiving — the whole
# selector would be thrown away in Blink, which is the same trap `:has()` inside `:has()` set for
# `ui: full-width`. The weight is (0,1,0) either way, exactly `:empty`'s, so nothing moves on the
# specificity ladder.
#
# Widened only where the wider match SPARES something — here, where it hands a control back the
# picture that is its only label. The two `:empty` sweeps keep `:empty` on purpose: widening one
# of those erases or unpaints MORE, and that is the direction that costs content. So is the
# wordmark grey in `ui: links`, whose whole argument is that an empty link has no content to give
# it width — a link holding a space HAS width, and would show a grey box with nothing in it.
#
# Limit: `&nbsp;` is whitespace to neither definition (measured: U+00A0 says false), so a skin
# that pads its buttons with one is still stripped. CSS cannot see the difference.
BLANK_TERMS = [":empty", ":-moz-only-whitespace"]
BLANK = ":is(%s)" % ", ".join(BLANK_TERMS)
# ⚠ ...and one button in that webmail's row of twenty holds a real WORD, which the page has
# pushed out of its own box: the archive plugin adds
#
#     #messagetoolbar a.button         { width: 32px; height: 32px; overflow: hidden }
#     #messagetoolbar a.button.archive { text-indent: -5000px; background: url(its own png) }
#
# and `<a class="button archive"><span class="inner">Archive</span></a>`.  The word is at
# x = -4380px, the picture is the label, and nothing about the element says so: `text-indent` is a
# property, and CSS cannot select on a property's value — the same wall `pointer-events: none`, a
# computed `filter`, a transparent border and a field's current padding already stand behind.  So
# it stayed a black pill in a row of restored icons, and a wider one, since the pill padding is
# still applied to it.
#
# What CAN be seen is the company it keeps.  A toolbar is built from ONE KIND OF THING: the
# buttons are the same size, cut from the same sprite sheet, by the same hand, and they have to
# line up — a skin does not put a 32x32 picture button next to a text button in the same row.  So
# a control standing next to a control whose label is a picture is one too, whatever it happens to
# hold.  That is the whole rule, and it is narrow because the neighbour test is: the sibling must
# be a CONTROL holding nothing but whitespace, which is the rare icon-button shape this file has
# already had to name twice.
#
# Both directions, because a button can be anywhere in a row, and the backward arm is written as
# `BLANK_CTRL + *` rather than a second `:has()` — `:has()` has no backward combinator, while
# `:not()` takes a complex selector (verified in both engines, as is `:has(+ x)`).
#
# `button` and `[role="button"]` only, deliberately.  Widening the neighbour to a bare `a` would
# read a page header's empty wordmark link as an icon button and hand the sign-in pill beside it
# whatever background it carries.  And the pair weighs (0,2,0), so the four rules that read it
# move together from (1,3,x) to (1,4,x): above them sits nothing of ours that paints a control,
# and the `ui: overlays` sweep is already excluded from controls precisely so it cannot outrank
# the grey below.
#
# Cost when the guess is wrong: a control keeps a background image our black would have covered —
# an opaque gloss gradient stays, and a yellow label on it may be dim.  Against: an icon button's
# label gone outright.  The asymmetry this whole file runs on says sparing is the safe side.
BLANK_CTRL = ':is(button, [role="button"])' + BLANK
ICON_CTRL_TERMS = BLANK_TERMS + [":has(+ %s)" % BLANK_CTRL, "%s + *" % BLANK_CTRL]
# "the label of this control is a picture": blank, or standing beside one that is
ICON_CTRL = ":is(%s)" % ", ".join(ICON_CTRL_TERMS)
NOT_ICON_CTRL = ":not(:is(%s))" % ", ".join(ICON_CTRL_TERMS)
# The containers a box is built from, holding no content of their own: what a dialog's SHELL is
# made of, and what a spacer inside a drag layer is.  Read twice, by CHROME_KINDS and by
# DIALOG_SHELL_SEL, so it lives here with the other element lists rather than beside either rule.
SHELL_KINDS = ["div", "section", "article", "aside", "form", "style", "script", "template"]
# The pseudo-element variants: * never matches ::before/::after, so a glyph drawn
# in a pseudo would otherwise inherit the parent's forced length.
ICON_PSEUDOS = [
    "i::before", "i::after",
    '[class*="icon" i]::before', '[class*="icon" i]::after',
    '[class*="fa-"]::before', '[class*="fa-"]::after',
    '[class*="material-icons"]::before', '[class*="material-symbols"]::before',
    '[class*="octicon"]::before', '[class*="bi-"]::before',
]
# Links that are really buttons. A cookie banner's "accept" is routinely an <a>, so the control
# rules never reached it — alza.cz uses `href="javascript:…"`, which is a precise signal that the
# link is an action rather than navigation; the class-name forms cover the rest. Kept to `a` so
# the blast radius stays on links, and carrying a doubled guard so these outrank `ui: links`,
# whose own (1,2,1) hover would otherwise repaint them cyan.  `bt-` is the other abbreviation —
# a subtitle archive's Download buttons are `a.bt-dwl`, drawn with a white gradient, and missed by
# every name here they kept it under our cyan ink at 1.2:1.  Matched as a class PREFIX only, since
# "bt-" inside a word would catch `subt-`, `debt-`, `robot-`.
LINK_BUTTONS = ['a[href^="javascript:" i]', 'a[class*="btn" i]', 'a[class*="button" i]',
                'a[class^="bt-" i]', 'a[class*=" bt-" i]']

# Single-line text entry — the things that become a yellow pill.
TEXT_INPUTS = ('[type=text], [type=search], [type=email], [type=url], [type=tel],\n'
               '  [type=password], [type=number], [type=date], [type=datetime-local],\n'
               '  :not([type])')

# Children that draw no box of their own. Counting what stands beside a field, these are not there:
# a search form carries a row of hidden inputs before its box. Inside :where() so a selector reading
# it weighs nothing for it.
NO_BOX = ':where(input[type=hidden], script, style, template, noscript, datalist)'

# A floating label or a fake placeholder is a span or a label that FOLLOWS its control, and that
# order is not a coincidence: it is what makes `input:not(:placeholder-shown) + label` expressible,
# so every implementation of the pattern puts it there. It is then laid back over the control's
# own text line, which is why painting it matters so much more than painting anything else.
#
# Sibling-scoped, and that took a wrong turn to establish. The first version asked instead for
# "anything inside an element that holds a control", which reads well and is far too greedy: a
# page card that merely contains a search box is such an element, and in the fixture it unpainted
# an <hr>, an inline <svg> and a cookie-accept link several rows away from the input.
CONTROLS_OWNING = ["input", "textarea", "select"]
ADORNMENTS = ["span", "label"]
ADORNMENT_SEL = ":is(%s)%s ~ :is(%s)%s" % (", ".join(CONTROLS_OWNING), NEVER,
                                           ", ".join(ADORNMENTS), NEVER)

# --- the transcription over a scanned page ---------------------------------
# ⚠ A transcription is a picture's own words, laid over it and made invisible on purpose.  Every
# viewer of scanned pages draws one: BookReader puts `<div class="BRPageLayer BRtextLayer">` over
# each `<img class="BRpageimage">` — sized to the scan (2700x4696) and scaled down onto it, one
# absolutely-positioned <p> per OCR paragraph, every word a <span> stretched by an inline
# `letter-spacing` to the width of the scanned word beneath it, and `color: transparent`
# throughout — and PDF.js lays `.textLayer` over its <canvas> exactly the same way.  The layer
# exists so that the words of a picture can be selected, searched and read aloud; it is invisible
# because the picture underneath is already showing them.
#
# Painted, it is an opaque sheet at precisely the size of the page, and the ink painters then make
# the OCR the only thing left to read: `bg div` blackens the layer, `bg text` the paragraphs and
# `bg all` every word span, while `fg all` turns the transparent words yellow.  An archive of
# scanned books rendered as black rectangles carrying a bad machine reading of a 19th-century
# Fraktur title page — STANFORD UNIVERSITY i.lBRARIES, MAY 2f 1987NOVOČESKÁ.
#
# Nothing structural can see it, and each near miss is instructive.  It is not `:empty`: it holds
# the paragraphs.  The wrapper-chain rule wants a box whose whole content is ONE box, and this one
# holds ten.  The player rules want a box holding a <video>.  A badge row over a thumbnail has
# exactly this shape — a box of text over a picture — and must keep its ground, so no test on
# "holds content, lies over a picture" can separate them.  The one thing that does is that the
# page made this one's ink transparent, and CSS cannot ask what colour an element already has;
# `pointer-events: none` is on it, as on every layer in this family, and CSS cannot ask that
# either.  So it is named, on the terms `ICONS`, `ART` and `vjs-` are named: the word names an
# idiom and the two libraries most of the web embeds for paged documents, never a site.
#
# Spared WHOLE — ground, ink and metrics — because every one of those is measured against the
# picture.  The metrics are the secondary failure and the partial one: forcing Arial at
# `line-height: 1em` shrank BIBLIOTHÉKA from 388px to 349px and walked the rest of its line left
# with it, so a selection highlight no longer covers the words it is over.  The exclusion keeps
# whatever the page DECLARES on the layer — BookReader's per-line `line-height: 112px`, PDF.js's
# per-span `font-family`, and the `start` alignment that is the right edge of an RTL book.  What
# it cannot keep is an INHERITED face: `font-family` comes down from <body>, which the sans
# blanket has already set to Arial, and there is no value meaning "the font this page wanted" —
# the same wall that makes SANS_SERIF a `:not()` rather than an override.  So a viewer that
# declares no face of its own still narrows by about a tenth; the words stay right and invisible,
# which is what the ground and ink halves are for.  Zero-weight `:where()` throughout, so it can
# be appended to a painter or to a typography blanket without moving either on the ladder — the
# same reason the colour sample's exclusion has it.
#
# Cost, per the asymmetry that governs the file: an element that calls itself a text layer and is
# not one keeps the page's own ground and ink, which on our black may be dark on dark — a design
# tool's canvas is the shape that would do it.  Against that, a transcription missed is a scanned
# page simply gone.
TEXT_LAYERS = ['[class*="textlayer" i]', '[class*="text-layer" i]']
IS_TEXT_LAYER = ":is(%s)" % ", ".join(TEXT_LAYERS)
NOT_TRANSCRIPTION = ":where(:not(%s, %s *))" % (IS_TEXT_LAYER, IS_TEXT_LAYER)

# The icon drawn through a mask — argued where the marks are, below (NOT_MARK_OR_SAMPLE).
MASK_ICON = ':is(span, i)[class*="icon" i]:empty'
# --- design tokens ---------------------------------------------------------
# The shadcn/ui vocabulary, which Tailwind v4 sites declare on :root.  Only the tokens that get
# used ALONE are moved, and that restriction is the whole design.  `--foreground` and
# `--muted-foreground` are ink applied to whatever ground happens to be there — a timestamp is
# `text-muted-foreground` on nothing — so on our black they must move or go dark-on-dark.
# `--primary`, `--secondary`, `--accent` and `--destructive` travel with their own `-foreground`
# partner (`bg-primary text-primary-foreground`), a pair the site has already made legible and
# that a black ground cannot disturb; moving half of one would be how you break a blue button.
# `--accent` in particular is a hover band, and left alone it keeps the hover cue visible.
#
# The surfaces below are moved because their ink partners are: a card must be black if
# `--card-foreground` is yellow.  The line colours have no partner at all, and match `ui: borders`
# — inside a shadow root the token is the ONLY way to reach a border, since no rule of ours does.
TOKENS_SURFACE = ["--background", "--card", "--popover", "--muted", "--sidebar"]
TOKENS_INK = ["--foreground", "--card-foreground", "--popover-foreground", "--sidebar-foreground"]
TOKENS_DIM = ["--muted-foreground"]
TOKENS_LINE = ["--border", "--input", "--ring", "--sidebar-border", "--sidebar-ring"]
# Pharos, the design system whose component HOSTS are the seventeenth layer, draws every link and
# button face inside a shadow root, so its ink is sealed in with it — `#link-element { color:
# var(--pharos-color-interactive-secondary) }`, black — and every link label on our black ground
# was simply gone.  Its tokens are declared on :root in the document and read by inheritance, the
# same route the shadcn vocabulary takes, and the same restriction holds: only ink used ALONE
# moves.  A link's ink sits on nothing, and so do the secondary and subtle buttons' labels (their
# faces are transparent; the icon `fill` reads the same token, so a search glass comes back with
# its label).  The primary button is white on the house red, a pair the site made legible, and a
# dropdown item's ink travels with its own white ground — both stay.  The hover inks stay too:
# `--pharos-color-hover-primary` is the house red, dim on black but a visible cue, and it is also
# the hover ground of the primary button, so moving it would break that pair.
TOKENS_PHAROS_LINK = ["--pharos-color-interactive-secondary"]
TOKENS_PHAROS_INK = ["--pharos-button-color-base-secondary-text-base",
                     "--pharos-button-color-base-subtle-text-base"]
# Codex, the design system of the wiki software most of the world's encyclopaedias run on, names
# its icon ink through tokens: every icon is a mask (see MASK_ICON) over
# `background-color: var(--color-subtle)`, a mid grey chosen for a white page that reads 2.7:1 on
# our black.  The `--color-*` family is ink by the system's own naming, and the ranks are kept:
# the three text ranks to yellow, placeholder and disabled to the dim rank, the progressive (link)
# ink and its states to cyan.  `--color-inverted` is the ink on a filled button, half of a pair,
# and the destructive red is a signal that already reads on black; both stay.
#
# ⚠ Set on the ICON, not on <html>, and the pixel A/B is why.  The first draft moved them for the
# whole document, as the other vocabularies here are moved, and an article's colour-coded infobox
# cells — pale grounds the SAMPLE rule deliberately leaves alone — had their link ink turned cyan
# on pale, since the page's own blue reads the same token.  A custom property declared on an
# element is that element's alone (an empty box has no descendants to inherit it), so the tokens
# move exactly where the ink is a ground and nowhere else.  The scope is the document that is
# this software's — its skins put `mediawiki` on <body> — because the names are generic.
#
# ...and on every PSEUDO-element there, which is the other place the system draws a mask: the
# chevron in an account button is the button's own `::after`, an empty generated box over the same
# `var(--color-subtle)`, and with the tokens on icon elements alone it stayed the page's grey
# beside a yellow avatar.  A custom property can be declared on a pseudo-element directly, and
# there it is as private as on an empty box — nothing inherits from a pseudo.  Our ground painters
# never touch one (`bg all` must never paint `::before`/`::after`), so the page's ground already
# stands and only the token has to move.  The guard goes on the element, before the pseudo.
TOKENS_CODEX_SCOPE = ",\n".join(["body.mediawiki " + MASK_ICON + NEVER,
                                 "body.mediawiki *" + NEVER + "::before",
                                 "body.mediawiki *" + NEVER + "::after"])
TOKENS_CODEX_INK = ["--color-base", "--color-base--hover", "--color-emphasized", "--color-subtle"]
TOKENS_CODEX_DIM = ["--color-placeholder", "--color-disabled"]
TOKENS_CODEX_LINK = ["--color-progressive%s" % state for state in ("", "--hover", "--active",
                                                                    "--focus")]
# Audible's design system (`adbl-*` custom elements) is built the other way round from Pharos: the
# whole page is web components, the light DOM holds only slotted text, and every window, tile,
# button face and label inside is drawn in a shadow root from `--adbl-*` tokens.  So the blankets
# black the hosts and nothing else — a book page was dark navy ink on black throughout, white
# tiles and a white header standing in the black, the sample-play button's label gone.  Unlike
# Pharos it ships a DARK theme of its own (`.dark` / `adbl-theme[mode=dark]`), and that is the lever:
# its `light-dark()` pairs are compiled by the csstools polyfill into
# `var(--csstools-color-scheme--light) <dark value>`, so emptying that one property picks the dark
# half of every pair at once — borders, hover bands, focus rings — the way the site would itself.
# The tokens read ALONE are then moved to the house colours: the four ink ranks (primary and
# secondary yellow, tertiary and quaternary dim, which is how the system ranks its metadata), the
# links, and every ground the ink sits on, which goes black.  `--adbl-inverse-fill` is a ground
# (a menu panel) and also the ink on a `--adbl-primary-fill` face, so black there keeps that pair
# legible as black on yellow.  The accent (the orange call to action) is a pair with
# `--adbl-on-accent` and stays.  The tokens are redeclared on `adbl-theme`'s `:host` and on every
# `adbl-style-scope.light`, so setting them on <html> alone would not survive inheritance; and the
# scope is `:has()`-gated on the document using the system, since the csstools property is the
# polyfill's, not Audible's, and flipping another site's pairs is not this rule's business.
TOKENS_ADBL_SCOPE = ":is(html:has(adbl-theme, .adbl-light), adbl-theme, adbl-style-scope, .adbl-light)"
TOKENS_ADBL_INK = ["--adbl-primary-fill", "--adbl-secondary-fill"]
TOKENS_ADBL_DIM = ["--adbl-tertiary-fill", "--adbl-quaternary-fill"]
TOKENS_ADBL_LINK = ["--adbl-link%s%s" % (kind, state) for kind in ("", "-secondary")
                    for state in ("", "-hover", "-pressed")]
TOKENS_ADBL_VISITED = ["--adbl-link-visited", "--adbl-link-secondary-visited"]
TOKENS_ADBL_SURFACE = ["--adbl-background", "--adbl-surface", "--adbl-surface-hover",
                       "--adbl-surface-pressed", "--adbl-surface-neutral", "--adbl-surface-base",
                       "--adbl-foreground", "--adbl-background-input", "--adbl-background-highlight",
                       "--adbl-inverse-fill", "--adbl-solid", "--adbl-gradient-surface-start",
                       "--adbl-gradient-surface-end", "--adbl-gradient-primary-start",
                       "--adbl-gradient-primary-end"]
TOKENS_ADBL_LINE = ["--adbl-divider", "--adbl-border-default", "--adbl-outline",
                    "--adbl-outline-hover", "--adbl-outline-pressed"]
# hover and press bands: the system's own dark-theme values, a step above black under yellow ink
TOKENS_ADBL_BAND = [("--adbl-solid-hover", "#304864"), ("--adbl-solid-pressed", "#304864"),
                    ("--adbl-simple-hover", "#304864"), ("--adbl-simple-pressed", "#4a6687")]

SITE_TOKENS_REDDIT = json.load(open(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "site-tokens", "reddit-dark.json"), encoding="utf-8"))

# --- exclusion globs -------------------------------------------------------
# The leading `*.` makes the subdomain optional, so one pattern covers both the
# bare host and any subdomain.  See buildOverrideRe() in
# src/background/style-manager/matcher.js.
# Withdrawn: shipped as an exclusion on the ink styles alone by the first library and every build
# after it, which left the site black on black. Kept only so the sync can take it back out of the
# profiles those builds seeded — see `withdrawn` in style().
SUMO = "*://*.sumo.or.jp/*"
SUBSTACK = "*://*.substack.com/*"
UNHERD = "*://*.unherd.com/*"
CLAUDE = "*://*.claude.ai/*"
OWNCLOUD = "*://*.owncloud.online/*"
ALZA = "*://*.alza.cz/*"

YELLOW = "#ffff00"
DIM_YELLOW = "#999900"   # text-legible cousin of the icon's #666600 disabled state
CYAN = "#00ffff"
MAGENTA = "#ff80ff"
CODE_GREY = "#e0e0e0"


# --- the old layout of reddit.com, see `site: old.reddit.com` -------------------------------
# Every subject carries the guard twice, (2,x,y): above the painters and above the pills of
# `ui: controls`.  The layout half stands aside where an add-on has rebuilt the page for a phone
# (it says so with a class on <html>); the colour half does not.
OLD_HTML = "html:not(.orm-m) "
OLD_LIST = OLD_HTML + "body.listing-page:not(.comments-page) "
OLD_BAR = OLD_HTML + "body:is(.listing-page:not(.profile-page), .comments-page) > .side"
OLD_POST = OLD_LIST + ".thing.link"
# the box holding the title, the details and the buttons: a wrapper inside the entry on today's
# markup, the entry itself on the older one
OLD_TOP = OLD_POST + " :is(.thing > .entry > .top-matter, .thing > .entry:not(:has(> .top-matter)))"

# the comments link, stretched over the box above, and the pictures that take room in a row
OLD_COUNT = OLD_POST + " > .entry ul.buttons > li.first > a.comments"
OLD_THUMB = ".thumbnail:not(:is(.self, .default):not(:has(> img)))"
OLD_COUNT_W = 58  # px; the count's column, between the votes and the picture
OLD_TOUCH_W = 32  # the same on a touch screen, where the number stands alone
TOUCH = NEVER * 3  # over every rule for the mouse, whatever pseudo-class that one carries


def wrap(items, per_line=4, sep=",\n"):
    out, line = [], []
    for it in items:
        line.append(it)
        if len(line) == per_line:
            out.append(", ".join(line))
            line = []
    if line:
        out.append(", ".join(line))
    return sep.join(out)


def guarded(items, guard=NEVER, pseudo="", per_line=3):
    """`div, p` -> `div:not(#sk-never), p:not(#sk-never)` at the given pseudo-element."""
    return wrap([it + guard + pseudo for it in items], per_line)


def blanket(guard=NEVER):
    """The universal selector plus its two pseudo-elements, all guarded."""
    return guarded(ALL, guard) + ",\n" + guarded(ALL, guard, "::before") + \
        ",\n" + guarded(ALL, guard, "::after")


def rule(selectors, *decls):
    body = "".join("    %s !important;\n" % d for d in decls)
    return "%s {\n%s}\n" % (selectors, body)


def style(name, code, exclusions=(), domains=(), enabled=True, only_on=(), withdrawn=()):
    """`only_on` turns the style into an allowlist: Stylus applies it to those sites and nowhere
    else. That is `inclusions` plus the `overridden` flag — the "only apply to included sites"
    checkbox — see cache.js:41. Adding a site later is one keystroke in the popup: the menu's
    `+` on the domain row.

    `withdrawn` lists the globs an EARLIER build shipped in this style's `exclusions` or
    `inclusions` and this one no longer does.  The sync keeps every profile's own per-site
    tuning, and the lists it seeded are indistinguishable from that tuning until it has stamped
    what it seeded (`_forkSeed` in fork-default-styles.js); a profile last synced by a build older
    than the stamp needs telling.  Consulted for exactly those profiles, and for nothing else."""
    return {
        "name": name,
        "enabled": enabled,
        "sections": [{
            "code": code,
            "urls": [],
            "urlPrefixes": [],
            "domains": list(domains),
            "regexps": [],
        }],
        "exclusions": list(exclusions),
        "inclusions": list(only_on),
        "overridden": bool(only_on),
        "withdrawn": list(withdrawn),
        "updateUrl": None,
    }


BG = "background-color: black"
FG = "color: yellow"
SANS = 'font-family: "sk-sans", Arial, Helvetica, sans-serif'
MONO = 'font-family: "sk-mono", "DejaVu Sans Mono", "Liberation Mono", Consolas, monospace'
# ⚠ A ground is as tall as the FONT, not as the line.  An inline box's background covers its
# content area, ascent plus descent, 1.12 to 1.16em in these faces, and `line-height: 1em` sets the
# lines 1em apart — so the black ground of a wrapped <span>, of a link or of a code token reaches
# up into the line above and wipes the feet off its g, y, p and the whole of an underscore.  Every
# page with a wrapped span showed it.  The ground cannot go (a page's own light one would show),
# nor be sized (a background colour takes no size), and a looser line-height would change the
# density of every page.  What can move is the content area: the very same installed faces,
# declared again with an ascent and a descent that add up to 1em, so that the grounds of two lines
# meet and never overlap.  0.79 and 0.21 because 0.21em is how deep these faces' descenders go;
# the line gap gives `line-height: normal` its old height back, for the controls that keep it.
# `local()` only — nothing is fetched — and it takes a face's full name, not a family or a
# fontconfig alias, hence the lists and one block per weight and slant.  Where none of the names
# is installed the family is simply missing and the stack goes on as it did before.


def one_em_faces(family, faces, line_gap):
    """@font-face blocks redeclaring installed faces with a content area exactly 1em tall."""
    return "\n".join(
        '@font-face {\n  font-family: "%s";\n  font-weight: %s;\n  font-style: %s;\n'
        "  src: %s;\n  ascent-override: 79%%;\n  descent-override: 21%%;\n"
        "  line-gap-override: %s;\n}"
        % (family, weight, slant,
           ", ".join('local("%s%s")' % (f, tail) for f, tails in faces for tail in [tails[i]]),
           line_gap)
        for i, (weight, slant) in enumerate([(400, "normal"), (700, "normal"),
                                             (400, "italic"), (700, "italic")]))


_TAILS = ("", " Bold", " Italic", " Bold Italic")
FACES = "\n".join([
    one_em_faces("sk-sans", [("Arial", _TAILS), ("Liberation Sans", _TAILS)], "15%"),
    one_em_faces("sk-mono", [("DejaVu Sans Mono", ("", " Bold", " Oblique", " Bold Oblique")),
                             ("Liberation Mono", _TAILS), ("Consolas", _TAILS)], "16%"),
])

# --- line-height -----------------------------------------------------------
# `1em` on * is equivalent to unitless 1 -- every element resolves it against its own font-size.
# The repair is an override rather than a :not() exclusion, because `normal` IS a universally safe
# value: it is recomputed per element from its own font metrics, so unlike a length it cannot be
# inherited into a child with a larger font-size.
# The transcription is the one thing here that cannot take `normal` either: its lines are pinned
# to the scan by an inline `line-height` in pixels, and `normal` is no more the page's value than
# `1em` is.  So it is a `:where()` exclusion, at no cost to the ladder — lifting the blanket to
# (0,1,0) would put it above `svg` and `i` at (0,0,1) and take the icon metrics with it.
LINE_HEIGHT = (
    rule(blanket(NOT_TRANSCRIPTION), "line-height: 1em")
    + "\n"
    + rule(guarded(EVERY, NOT_TRANSCRIPTION, per_line=4), "line-height: 1em")
    + "\n/* icons, controls and media keep their own metrics */\n"
    + rule(wrap(ICONS + CONTROLS + MEDIA + ICON_PSEUDOS), "line-height: normal")
)

# --- sans-serif ------------------------------------------------------------
# Here the repair MUST be a :not() exclusion: there is no value meaning "the font this page
# wanted" -- `revert` drops to the UA default, not the page's.  :not() is per-element, so an
# exempt .fa keeps its icon font while an ordinary span inside it still gets Arial.
NOT_ICONS = ":not(%s)" % ", ".join(ICONS)
# ⚠ ICONS minus the one term that says nothing about painting.  `[aria-hidden="true"]` earns its
# place in ICONS because a decorative icon carries it — but it is a statement about the
# ACCESSIBILITY TREE, not about what the box draws: every other term in the list names an icon
# system (`fa-`, `octicon`, `[class*="icon"]`) or an icon element (`i`, `svg`, `use`), and
# `[role="img"]` says outright that the box is a picture.  `aria-hidden` says only "ignore me".
# Put beside `:empty` it therefore reverses: no content AND no meaning is the strongest statement
# a page can make that an element is a layer, not a surface.  Same specificity either way —
# `[class*="icon" i]` keeps the list at (0,1,0) — so no rule that uses this moves on the ladder.
ICONS_DRAWN = [t for t in ICONS if t != '[aria-hidden="true"]']
NOT_ICONS_DRAWN = ":not(%s)" % ", ".join(ICONS_DRAWN)
NOT_MEDIA = ":not(%s)" % ", ".join(MEDIA)
NOT_CONTROLS = ":not(%s)" % ", ".join(CONTROLS)
# ⚠ A background image written into the element's own `style` attribute is a picture.  ART reads
# the class for a word that means picture, and a site that names its photo box `ph` gives it none:
# a hotel's home page draws its hero and every villa tile as an empty `<div class="ph"
# style="background-image: linear-gradient(…), url('data:image/jpeg…')">`, and the `:empty` sweep
# erased every photo, leaving the hero a black field with its words on it.  The attribute says
# what the class does not.  A stylesheet holds the decoration — the stripes, the textures, the
# gloss — and is written once for every element of a kind; a url() put inline was chosen for THIS
# element, which is what a CMS does with the picture an editor picked.  So it joins ART wherever
# ART spares a background image.  Same weight: an attribute selector is (0,1,0), as every ART
# term is, so nothing moves on the ladder.
INLINE_PICTURE = '[style*="url(" i]'
NOT_ART = ":not(%s)" % ", ".join(ART + [INLINE_PICTURE])
# A link is interactive, so it is never one of the transparent layers the `:empty` sweep is after,
# and its background image is its label exactly as a control's is.
LINKS = ["a", '[role="link"]']
NOT_LINKS = ":not(%s)" % ", ".join(LINKS)
# A control that holds a picture is a media surface wearing a control's clothes, and no name says
# so: a player is routinely `<div role="button">` wrapped around a <video>, under a hashed class
# name that says nothing at all.  The child is the tell.
NOT_MEDIA_HOST = ":not(:has(%s))" % ", ".join("> " + m for m in MEDIA)
# ⚠ ...and the other kind of control that is not one: the control that HOLDS a control.  A
# broadcaster's player hangs `role="button"` on the 1400x788 box carrying the poster as its
# background, and two levels inside it sits the real <button> with the play arrow.  A control never
# nests a control — the platform forbids it and ARIA has no use for it — so a role that wraps one
# is on a SURFACE, and the thing inside is the control.  The name heuristic had run out again: the
# class is `ctpl_6uqqq21`, a CSS-in-JS hash, so ART matched nothing, the poster was stripped as a
# gloss gradient and `border-radius: 999px` clipped the player into an ellipse.
# Three elements, and the list is as short as it is on purpose.  Element selectors only, so the
# test weighs (0,0,1) and every line it joins keeps the weight it had; and a real <button> inside
# says the outer box is not a control, where a second `[role="button"]` inside might only be a
# page that hangs the role on everything.  <option> is absent, so a <select> is untouched — its
# options are its own content, not chrome laid on a surface.
# ⚠ And <input> is absent, which a pixel A/B is what caught: `input[type="hidden"]` is not a
# control at all, it is a data carrier with no box, and a Q&A site puts one inside every Follow
# button on the page.  With <input> in the list all of them stopped being buttons and lost their
# pill.  `input:not([type="hidden"])` would express it and costs (0,1,1), moving every line it
# joins on the ladder; a button, a select or a textarea inside is the met case and enough.
NOT_CONTROL_HOST = ":not(:has(button, select, textarea))"
# ⚠ A shut drawer is `width: 0`, and `width: auto` re-opens it.  A page that keeps a panel in the
# DOM at `width: 0` with `overflow: hidden` — the transcript drawer beside a podcast player, an
# off-canvas menu, any panel that slides — is saying the panel is closed; releasing its width sizes
# it to the content it was hiding.  On its own that would be only an odd wide box, but such a
# drawer is nearly always `flex: none` beside a `flex: auto; min-width: 0` stage, and then the
# space does not come out of the window: it comes out of the box next to it.  A stage frames a
# picture with an absolutely-positioned child, so it has NO intrinsic width of its own to defend
# with, and it gives up everything — the video collapsed to 0 px wide and what was left was the
# player shell's own black 16:9 band, which is how every post on a whole domain came to render as
# a black rectangle under the header.  So: never release the width of a box that follows a box
# framing media.  The row that frames a picture is a geometry the page computed, and nothing in it
# can be widened except by taking from the frame.
#
# Two deliberate limits.  Only DOM order after the frame, because that is where a drawer is
# written — it is appended, not prepended — and the mirrored arm would spare every element that
# merely precedes a player, which on a flat page is most of them; the fixture's own column pinned
# by `width: 300px` is one.  And `img`/`picture` stay out: an image carries its own intrinsic
# width and cannot collapse to nothing, so its neighbours are not part of this.
#
# `:has()` may not be nested inside `:has()`, and `:not()` takes a NON-forgiving list, so one
# invalid arm silently drops the whole rule — the first draft wrote `:has(~ *:has(video))` and the
# engine kept 3 of this style's 4 rules.  Hence the flat form: framed media as the sibling itself,
# and framed media inside the sibling, spelled out separately.
FRAMED = ["video", "iframe", "canvas", "object", "embed"]
NOT_FRAME_NEIGHBOUR = ":not(%s)" % ", ".join(
    ["*:has(%s) ~ *" % ", ".join(FRAMED)] + ["%s ~ *" % m for m in FRAMED])
# ⚠ A stretched link is an invisible sheet over the card it belongs to.  The whole-card click
# target is one <a> laid across the tile — `position: absolute; inset: 0; font-size: 0;
# color: transparent; background-color: transparent` — and every clause of that says the same
# thing: it is a hit area, and it draws nothing.  Painted, it is an opaque sheet at the top of the
# card's stack, and a bookshop's search results came out as rows holding a heart and a star rating
# and nothing else: cover, author, title, format and price all behind it.
#
# `ui: overlays` could not reach it, and neither of its two handles was ever going to.  The class
# reads `element-link-toplevel`, which is a fact about the DOM rather than about painting, so no
# name list touches it; and it is not `:empty`, since the accessible name is a text node with a
# data element beside it — and links are excluded from that sweep anyway, deliberately, because an
# empty link is a wordmark.  The structure is the only handle left, and it is a good one: the link
# holds no picture of its own and lies BESIDE one, which is the card idiom wherever it appears —
# a product grid, an article teaser, a video tile.  Both directions of the sibling axis, because
# the overlay is written before the content as often as after it, and spelled out flat: `:has()`
# may not be nested inside `:has()`.
#
# Greedy, and here that is very nearly free.  It also reaches the ordinary title link inside a
# tile — 21 of them on the alza fixture — and unpainting a text link costs nothing, because
# `bg all` has already painted every ancestor black and the link's own box was doing no more than
# showing that black through.  What it would cost is a pill link carrying a light ground of its
# own next to a picture; the ones that name themselves buttons are excluded by name below and
# stay painted by `ui: controls`, which is where most of that shape lives.
#
# ⚠ And it must hold HOVERED.  The first version was a single guard, (1,0,3): enough to beat the
# bg blankets, and nothing else was thought about.  But `ui: links` fills a hovered link cyan at
# (1,2,1), and a hover fill is a painter exactly as `bg all` is — so a daily's article page showed
# its opener photo at rest and lost it the moment the mouse crossed it: the click target laid
# across it (`position: absolute; width: 100%; height: 100%; z-index: 2`, its own background a
# transparent 1x1 GIF, holding nothing but a gallery badge) became an opaque cyan sheet over the
# whole picture, and cyan on a photo reads as white.  The doubled guard puts the rule above the
# fill in every state, and two exclusions then have to be written out that the single guard had
# been losing to on purpose: an EMPTY link is a wordmark and keeps `ui: image-ground`'s grey at
# (1,1,1), and a link that names itself a button keeps its `ui: controls` ground at (2,1,1) and
# its yellow hover at (2,2,1).  Both were implicit in the old weight; at (2,2,4) they must be said.
#
# The ink has to come back with it.  The hover fill also turns the link's text black, which on a
# cyan ground is the point and on a now-transparent one, over the black of every ancestor, is
# black on black: the ordinary title link beside a picture — the greedy case just above — would
# vanish while hovered.  So the hovered twin restores cyan.  Only on hover, so that `:visited`
# keeps its magenta at rest; and only the ink, since the background is already settled in both
# states by the rule above.  The descendants are untouched on purpose: `a:hover *` still fills a
# span or a badge inside the link, and that is the hover cue — the daily's gallery badge comes up
# black on cyan while the photo under it stays a photo.
#
# ⚠ And the picture beside it may be one CSS cannot see.  A discussion site's feed lays the same
# `<a class="absolute inset-0">` across every post, and its previews are web components: the video
# thumbnail is a `background-image` on an element inside the embed's shadow root, where `:has()`
# does not reach, so the post's light DOM holds no picture at all.  Whether the sheet was painted
# then turned on the AUTHOR: a default avatar is an `<img>` in the credit bar and the sibling test
# found it; a custom one is an inline `<svg>`, and the test found nothing.  Every preview under such
# an author came out as a black rectangle — the picture was there, behind the link — and every text
# post lost its title and body the same way.  A crosspost card was worse: its own stretched link
# has nothing but `<div>`s beside it, since a text post has neither picture nor avatar in the card.
#
# So the test widens from "beside a picture" to "beside a picture, or among blocks".  A link in a
# sentence has inline neighbours — a span, an emphasis, another link, a line break — and never a
# block, because a paragraph cannot hold one; a link with a `<div>` or a `<p>` or a heading beside
# it is laid out among the boxes of a card or of the page's chrome, and there its ground is never
# its own to keep: transparent, it shows the ancestor's, which got the same treatment it did.  The
# blocks are matched only as the sibling itself, not inside one — the media arms already look
# inside, and a sibling holding a block is a container, which is a block by another name.
#
# What this costs is the hover FILL on links that sit among blocks — a footer column's links under
# their heading, a header's sign-up link beside the nav — since the rule above the fill now reaches
# them.  A fill is a painter and nothing left transparent may take it, so the cue moves: the hovered
# twin draws a cyan frame inside the link's box instead.  On a text link that boxes the words; on
# the stretched link it frames the whole card, which is the one place the fill never showed at all,
# the link's own text being hidden.  Inset, so an ancestor's `overflow: hidden` cannot clip it, and
# on `:focus-visible` as well as `:hover`, since the fill was taken from both and a tabbed-to title
# link beside a picture had been going black on black — a gap the single hover twin left open.
IS_MEDIA = ":is(%s)" % ", ".join(MEDIA)
NO_OWN_MEDIA = ":not(:has(%s))" % ", ".join(MEDIA)
NOT_LINK_BUTTONS = ":not(%s)" % ", ".join(LINK_BUTTONS)
# The flow containers a card, a post or a strip of chrome is built from. Nothing here can sit
# inside a paragraph, which is what makes "beside one of these" mean "not in a sentence".
BLOCKS = ["div", "p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "dl", "table",
          "section", "article", "header", "footer", "aside", "nav", "figure", "form",
          "blockquote", "pre"]
IS_BLOCK = ":is(%s)" % ", ".join(BLOCKS)
# The elements that only ever hold running text. Inside a link they are prose the link carries,
# never its label — see `ui: links`.
PROSE = ["p", "li", "dd", "dt", "blockquote", "pre", "figcaption"]
IS_PROSE = ":is(%s)" % ", ".join(PROSE)
LINK_ROOTS = [":any-link", '[role="link"]']
# ⚠ A link laid out as an ENTRY — a menu item, a sidebar row, a card's title — is not a link in a
# sentence, and wears the button ink, not the link ink.  Cyan exists to pick a link out of the
# prose around it; a column of chat titles or a site's navigation IS the links and nothing else,
# and a sidebar of thirty cyan rows reads as a page of hyperlinks rather than a menu (白い熊's
# call, 2026-11-16: yellow for every nav-list entry, cyan kept for links in prose).  Three ways a
# link says it is an entry, all structural:
#   - it sits inside the page's own navigation or a menu: `nav` or any of the ARIA roles that
#     mean a list of choices;
#   - it lies right beside a BLOCK, the test the card-link repair rests on — a paragraph
#     cannot hold a block, so a link with a `div` beside it is laid among boxes, not words.  A
#     chat app's sidebar is exactly that: each title is an `<a>` filling a row with a `div` of
#     row controls (the ⋯ menu) beside it, with no `nav`, no list and no role anywhere.
# Zero weight, inside `:where()`, so each arm lands exactly on the weight of the cyan form it
# overrides and wins by coming later; the hover fill, later still, inverts it as before.
# Visited magenta goes with it — a menu is not a reading trail.  The cost is a link written in a
# post body right before a quote box, which goes yellow: `~` cannot see the words around it.
MENU_PLACES = ["nav", "menu", '[role="navigation"]', '[role="menu"]', '[role="menubar"]',
               '[role="tablist"]', '[role="tree"]', '[role="listbox"]']
# A sidebar is the third: an `<aside>` is where a page keeps its lists of links (a blog's widget
# column, an app's navigation drawer), and a chat app's drawer is one — its "New" entry stands
# alone in its row, beside nothing.  But an aside also holds callouts written in sentences, so
# there a link counts only when its parent is not one of the elements prose is written in.
INLINE_PARENTS = ["p", "dd", "dt", "blockquote", "figcaption", "span", "em", "strong", "b", "i",
                  "small", "cite", "q", "label", "td", "th"]
# The block arm is ADJACENT only, and leaves out the blocks prose is written in: `~` reaches a link
# five inline elements past a paragraph, which is a sentence's neighbour, not a row's; and a link
# written straight after a `<p>` is as often a sentence continued as an entry.
ENTRY_BLOCKS = ":is(%s)" % ", ".join(b for b in BLOCKS if b not in ("p", "blockquote", "pre"))
IS_MENU_ENTRY = ":where(%s)" % ", ".join(
    ["%s *" % m for m in MENU_PLACES] + [":has(+ %s)" % ENTRY_BLOCKS, "%s + *" % ENTRY_BLOCKS]
    + ["aside :not(%s) > *" % ", ".join(INLINE_PARENTS)])
# A link written INSIDE that prose is a link again, label and all — kept out of the prose arm at
# zero weight, since the arm has none to spare.
NOT_INNER_LINK = ":not(:where(%s))" % ", ".join(
    "%s %s%s" % (IS_PROSE, l, tail) for l in LINK_ROOTS for tail in ("", " *"))


def beside_media(sel, deep_forward=True):
    """The four arms of "this box lies beside a picture", written flat.

    Both directions of the sibling axis, because a layer is written before the content as often as
    after it, and the media may be the sibling itself or anywhere inside it. Flat because `:has()`
    may not be nested inside `:has()` — and `:not()` takes a NON-forgiving list, so one invalid arm
    would silently drop the whole rule.

    ⚠ `deep_forward=False` leaves out the second arm, "a later sibling HOLDS the picture", and a
    subject that is not keyed on a type has to — see RESTYLE COST below: `:has(~ * media)` makes
    every earlier sibling of every ancestor of an inserted picture an anchor.
    """
    return ",\n".join(
        ["%s:has(~ %s)" % (sel, IS_MEDIA)]
        + (["%s:has(~ * %s)" % (sel, IS_MEDIA)] if deep_forward else [])
        + ["%s ~ %s" % (IS_MEDIA, sel),
           "*:has(%s) ~ %s" % (IS_MEDIA, sel)])


def beside_content(sel):
    """The six arms of "this box lies beside a picture, or among blocks".

    The four media arms, plus the block as a direct sibling in either direction. Only direct: a
    sibling that holds a block is itself a container, and the media arms cover what is inside.
    """
    return ",\n".join([
        beside_media(sel),
        "%s:has(~ %s)" % (sel, IS_BLOCK),
        "%s ~ %s" % (IS_BLOCK, sel),
    ])


# ⚠ The stretched link with no company at all.  A discussion site's search results wrap the click
# target twice — `<tracker><h2><a class="absolute inset-0" aria-label="…"><sr-only>…</sr-only></a>
# </h2></tracker><div>the credit row, the title, the counts</div>` — so the link is the only child
# of its heading and the heading the only child of its wrapper: no picture and no block is a sibling
# of the link, and every arm above walks past it.  Painted, it was a black sheet over each result,
# and the results page was black from end to end.  Asking the ancestors for their neighbours would
# need `:has()` at a depth, which is what RESTYLE COST forbids.  The class says it outright: the
# utility framework's own two words for "pinned to all four edges", whole words both, so that
# `md:absolute` or `-inset-0.5` does not pass.  No `:has()` is added.
STRETCHED = '[class~="absolute"][class~="inset-0"]'


def card_link(state=""):
    """A link holding no picture of its own, beside one or among blocks, or naming itself
    stretched — in the given state."""
    sel = "a%s%s%s:not(:empty)%s%s" % (NEVER, NEVER, state, NOT_LINK_BUTTONS, NO_OWN_MEDIA)
    return ",\n".join([beside_content(sel), sel + STRETCHED])


CARD_LINK_SEL = card_link()
# `:is(:hover, :focus-visible)` weighs what its heaviest arm does, (0,1,0) — the same as the bare
# `:hover` it replaces, so the twin sits exactly where it did: one class above the rest form.
CARD_LINK_HOVER_SEL = card_link(":is(:hover, :focus-visible)")
# ⚠ An EMPTY link beside a heading is a click target too, and no wordmark.  The card link above
# leaves an empty link alone on purpose — an empty link is a wordmark and takes `ui: image-ground`'s
# grey — and that rule's own argument, "a page only sizes an empty link to hold a picture", is
# wrong for one shape: the same whole-card click target written with NO accessible name inside it.
# A publisher's catalogue lays `<a href></a>` at `position: absolute; z-index: 1` across every
# tile, beside the box holding the cover and the box holding the title, and each tile came out as
# a mid-grey sheet with the cover and the title behind it — an author's page was a grid of grey
# boxes on black.  Empty and interactive cannot tell the two apart, and CSS cannot ask whether a
# background image is set, so the company it keeps decides: a wordmark stands in a header beside
# navigation, a click target lies in a card beside its TITLE.  So an empty link with a heading as
# a sibling, or inside one, in either direction, is cleared — flat, since `:has()` may not nest.
# Never as a child of <body>, where every heading of the document is a sibling's.
# Doubled guard, (2,1,2) and up: above the grey at (1,1,1) and the hover fill at (1,2,1).  Links
# naming themselves buttons stay with `ui: controls`.  Cost: a wordmark drawn as an empty link
# right beside the site's name in a heading loses its grey, and a dark one is then dim on black —
# against a card that is simply gone.
CARD_HEADINGS = ":is(h1, h2, h3, h4, h5, h6)"
# ⚠ Two more ways an empty link says it is a click target, and both were met on one page.
#   - `aria-hidden="true"`.  A social network opens every post with `<a aria-hidden="true"
#     class="absolute inset-0 pointer-events-none" tabindex="-1">`, there for the middle click and
#     the status bar.  A post holds no heading, so the test above missed it; ICONS exempts the
#     attribute from `ui: image-ground`'s grey, so `bg all` alone was left, and it made the link an
#     opaque black sheet over the author, the time and the words of every post — only what was
#     positioned itself (avatar, picture, menu button) stood above it.  No content and no meaning
#     is a layer, as the `:empty` sweep argues; a wordmark is the site's name, which a page does
#     not hide from a reader.  No neighbour is asked for: the ground given up was black anyway.
#   - it is the second half of a pair whose first half is `inert`.  `<div inert><button>Follow
#     </button></div><a class="absolute inset-0" aria-label="Follow"></a>` is a button drawn by one
#     element and clicked through another; the link took the wordmark's grey and the button was a
#     blank grey box.  `inert` says that the thing drawn is not the thing clicked.  The two must be
#     the whole of their parent, so that a drawer standing shut and inert before a header's
#     wordmark does not cost the wordmark its grey.


def empty_card_link(state=""):
    """An empty link that is a click target: beside a heading, hidden from the accessibility
    tree, or paired with an inert box — in the given state."""
    sel = "a%s%s%s:empty%s" % (NEVER, NEVER, state, NOT_LINK_BUTTONS)
    # never at the top of the page: there every heading of the document is "beside" the link
    top = ":not(body) > "
    return ",\n".join([
        "%s%s:has(~ %s)" % (top, sel, CARD_HEADINGS),
        "%s%s:has(~ * %s)" % (top, sel, CARD_HEADINGS),
        "%s%s ~ %s" % (top, CARD_HEADINGS, sel),
        "%s*:has(%s) ~ %s" % (top, CARD_HEADINGS, sel),
        '%s[aria-hidden="true"]' % sel,
        "%s[inert]:first-child + %s:last-child" % (top, sel),
    ])


EMPTY_CARD_LINK_SEL = empty_card_link()
EMPTY_CARD_LINK_HOVER_SEL = empty_card_link(":is(:hover, :focus-visible)")
# ⚠ A value bar's reading IS the boundary between two colours, and it is empty on purpose.
# A volume slider, a scrubber, a progress bar and a level meter are all one idiom: a track, and
# inside it a filled part whose width (or height, or scaleX) is the number.  The filled part holds
# no text and no child, because it does not need any — its content is its geometry.  That is
# exactly the shape the `:empty` sweep in `ui: overlays` was built to neutralise, on the premise
# that "an element with no content has nothing of its own to make legible", and here the premise is
# simply wrong: the sweep wiped the level's own white, `bg all` and `bg div` painted the track
# black, and a volume bar that slides open on hover came out as a black rectangle with no reading
# in it at all.  So the filled part is given ink of its own, and only the filled part — a yellow
# level on the black track is the boundary back, and touching the track as well would risk a grey
# box wherever a name matched something that is not a bar.
# The name is the only handle, as with ICONS and ART: a hashed class keeps its readable prefix
# (`volumeLevel-VDMLnw`, `progress-K0IenH`) and Video.js spells it out (`vjs-volume-level`,
# `vjs-play-progress`).  Matched on the element or on its parent, since a generic `<div class=fill>`
# inside `<div class=progress>` is just as common as a named level.  `range` and `track` are
# deliberately absent — they would catch *orange*, *tracking* and *soundtrack* — and the same
# media/control/icon guards the sweep uses are kept, so a void <input type=range> or an <img> never
# takes the ink.
VALUE_BARS = ['[class*="volume" i]', '[class*="progress" i]', '[class*="scrub" i]',
              '[class*="seek" i]', '[class*="slider" i]', '[class*="played" i]',
              '[class*="buffer" i]', '[class*="meter" i]', '[class*="gauge" i]',
              '[class*="level" i]', '[role="progressbar"]', '[role="slider"]']
IS_VALUE_BAR = ":is(%s)" % ", ".join(VALUE_BARS)
NOT_VALUE_BAR = ":not(%s)" % ", ".join(VALUE_BARS)
# ⚠ A box whose whole content is controls has nothing of its own to make legible.  The carousel
# nav strip is the shape that says it plainly: one absolutely-positioned layer stretched over the
# entire carousel viewport, `pointer-events: none` so the picture underneath stays clickable, and
# inside it nothing but the prev and next buttons, which take their own pointer events back.  It
# is chrome FOR the picture, and painting it boards the picture up — a shop's product page came
# back with the main photo, the thumbnail row and two whole recommendation carousels gone, five
# black rectangles where every picture on the page had been.
#
# Neither handle `ui: overlays` had could reach it.  Not `:empty` — it holds the two buttons — and
# not a name: the classes read `carousel-navs carousel-def car-load-hide abs`, which describe the
# widget, not the painting.  `pointer-events: none` is the honest tell and CSS cannot select on it
# (a property has no access to its own computed value, the same wall the padding and the CSS
# triangle hit), so the structure has to carry it: holds a control, holds NOTHING but controls,
# holds no picture, and lies beside one — the same sibling test the card click target uses, since
# a strip of chrome and the picture it drives are siblings by construction.
#
# `:has(> control)` is not redundant beside `:not(:has(> :not(control)))`: the second is vacuously
# true of an element with no element children at all, and every `:empty` layer on the page would
# match it.  Between them they say "its children are controls, and it has some".
#
# And "children" there means ELEMENT children — `:has(> :not(...))` cannot see a text node, so a
# row of prose with a button in it is matched as well as a bare strip of chrome.  That is the
# rule's real boundary and it is a mild one: what such a row loses is a ground of its own, and its
# ancestors are already black; its words are already yellow.  A `<span>` around those words puts
# it back, since a span is an element and not a control.
#
# LINK_BUTTONS is deliberately NOT in the list.  Widening it to links was tried and it stopped
# being a strip of chrome: on the video fixture it took a `bottombar` the page had grounded at
# `#1a1a1a` and a pagination row — real surfaces, of the page's own making.  The met case is
# `[role="button"]`, and a box holding only links is a menu.
#
# Greedy in the same nearly-free way the card link is: it also reaches an in-flow row of buttons
# sitting beside a picture, and all that costs is the row showing the black of its ancestors
# instead of its own.  The controls inside keep the black ground and yellow trace `ui: controls`
# gives them at (2,1,1), so a button never goes missing with the strip.
CONTROL_KINDS = ":is(%s)" % ", ".join(BUTTONS + BUTTON_INPUTS)
# ⚠ ...and chrome is not only controls.  It is also NOTHING AT ALL, one level down.  A carousel
# that can be dragged lays a second layer over the very same viewport — `position: absolute;
# inset: 0; overflow-x: scroll` — holding one oversized EMPTY box and nothing else, so that
# dragging the layer scrolls it and the slides follow.  It draws nothing by construction: the
# layer is transparent, the spacer inside it is transparent, and the whole point of the
# arrangement is that the picture shows through.  Neither test could reach it — the `:empty`
# sweep because the layer is not empty, it holds the spacer, and the strip above because a spacer
# is not a control — so a marketplace's offer page kept its thumbnail row and its recommendation
# carousels and lost the main photo behind one black rectangle.
#
# The content test therefore becomes "controls, or boxes with nothing in them": a box whose whole
# content is chrome, or is nothing, has no ground of its own to defend, and beside a picture that
# ground can only ever be a sheet over it.  The emptiness has simply moved one level down, and the
# premise the `:empty` sweep rests on moves with it.
#
# Two things keep it honest, and the fixture found both on the first run.  The empty term is
# SHELL_KINDS rather than `*`, because ANY LEAF ELEMENT is `:empty`: an <svg> holding one <path>
# matched `*:empty`, and lost the ground the fixture asserts for it.  And it carries
# NOT_VALUE_BAR, because an empty box that is a value bar is not nothing at all — it is the
# reading, the one documented exception to the whole `:empty` premise, and a seek bar's track
# holds one empty `progress-…` div and went transparent.
#
# The weight does not move: `:empty` and `[class*="volume" i]` are both (0,1,0), exactly what
# `[role="button"]` already contributed to this `:is()`.  And an <img> is `:empty` by definition,
# so it is NO_OWN_MEDIA, not the content test, that keeps a box holding a picture out of this; it
# was already there for the nav strip and it is load-bearing twice over now.
IS_SHELL_BOX = ":is(%s)" % ", ".join(SHELL_KINDS)
CHROME_KINDS = ":is(%s)" % ", ".join(
    BUTTONS + BUTTON_INPUTS + ["%s:empty%s" % (IS_SHELL_BOX, NOT_VALUE_BAR)])
#
# ⚠ RESTYLE COST took two terms out of this rule.  "Holds no picture" was `:not(:has(media))`,
# a look at every depth on a universal subject: one <img> inserted anywhere on a page cost 190 ms
# through this rule alone.  The first term already says it for the children — a picture is not a
# control and not an empty box — so what went is only "no picture INSIDE a control", and a strip
# of picture buttons beside a picture now shows its ancestors' black instead of its own.  And the
# arm "a later sibling HOLDS the picture" went with it, for the same reason; what is left is the
# picture as a later sibling itself, and both backward arms.  A strip written BEFORE a box that
# holds the picture deeper inside is no longer reached.
CONTROL_STRIP = "*%s:not(:has(> :not(%s))):has(> %s)" % (
    NEVER, CHROME_KINDS, CHROME_KINDS)
CONTROL_STRIP_SEL = beside_media(CONTROL_STRIP, deep_forward=False)
# The two halves of "this box holds no content of its own" put together, for the chrome stacked
# over a map — see MAP_CHROME.  A box is chrome, a box is structure; a heading, a picture, a link
# or a span is content, and a box holding one of those keeps its ground.
IS_CHROME_BOX = ":is(%s)" % ", ".join(SHELL_KINDS + BUTTONS + BUTTON_INPUTS)
# ⚠ A dialog's shell is its scrim, and a scrim at rest is nothing at all.  The `role="dialog"` a
# page puts on a floating widget goes on the SHELL as often as on the window: one `position:
# fixed; inset: 0` layer at a high z-index, `pointer-events: none` so the page under it stays
# reachable, holding the panel and the tab that opens it — both of them `fixed` in their own right,
# so the shell's own box holds nothing in flow.  Its ground IS the scrim: nothing while the dialog
# is shut, a translucent black once it opens.  An operator's "call me back" collector is built
# exactly so and sits in the DOM on every page from load, shut; `bg all` painted it at (1,0,0) and
# the site rendered 94 % `#000` — the empty-pinned-layer failure again, one element type further.
#
# Not `:empty`, since it holds the panel and the tab; named nothing the overlay list carries (the
# classes say `floating`, `leadcollector`, `survey`, none of which is safe to match — a floating
# HEADER is a surface, and unpainting one lets the page scroll through it); and click-through, so
# it never appears in a hit test.  The role is the handle, and the children say which of the two
# things it is: a shell holds nothing but BOXES — the panel, a launcher, its own <style> — where
# the window itself holds a heading, a close button, a paragraph, a picture, a form's fields.
# So a dialog whose element children are all containers is unpainted, and one with anything else
# among them keeps its ground.  A panel that happens to be built of nothing but <div>s loses only
# the ground under its padding: its children are boxes too, painted by the same blankets, and its
# words sit on those.  A panel with a heading or a button of its own is untouched.
#
# One more thing the markup can say: `aria-modal="false"`.  A scrim host is modal by construction
# — the scrim is what makes it so — and a dialog that declares itself NON-modal is a floating
# window over a live page, whose ground is the window's own.  A component library's cookie notice
# is exactly that, a `Paper[role=dialog][aria-modal=false]` holding one stack of boxes, and in a
# pixel A/B it was the only thing on six pages the shell rule touched: the page beneath showed
# through its padding.  The shell that was met says `aria-modal="true"`, shut or open.
#
# (1,2,1): above `bg all` at (1,0,0) and `bg div`/`bg blocks` at (1,0,1), and no rule of ours
# paints a dialog on purpose at any weight — a dialog is not a control, a picture or a link — so
# a single guard is enough and there is nothing to tie with.  The active-state scrim goes with the
# rest, `!important` beating the page's normal declaration whatever its specificity; the panel
# that slides in is a box, and black.
DIALOG_ROLES = ['[role="dialog"]', '[role="alertdialog"]']
DIALOG_SHELL_SEL = ':is(%s)%s:not([aria-modal="false"]):not(:has(> :not(%s)))' % (
    ", ".join(DIALOG_ROLES), NEVER, ", ".join(SHELL_KINDS))
# ⚠ A layer inside a player is a window onto the picture, never a surface.  The <iframe> row's
# sentence one scope further in, and here the structure carries it: a box that DIRECTLY holds a
# <video> is a player, the video is laid across the whole of that box, and every other child is
# therefore stacked over the picture by construction.
#
# Video.js is the case met, and a streaming site's live player rendered as one black rectangle
# with the page around it untouched.  Its caption layer is `position: absolute; left/right/top: 0;
# bottom: 1em; pointer-events: none` — measured 890x2109 against a player of 890x2116 — and
# `bg all` at (1,0,0) or `bg div` at (1,0,1), either one alone, turns it into an opaque sheet over
# the film.
#
# Every handle `ui: overlays` already had walks straight past it.  Not `:empty`: it holds the cue
# window, one empty div — and it must go on holding cue boxes with text in them whenever captions
# are switched on, so NO test on its content can ever hold.  Not a name: `vjs-text-track-display`
# carries no word the overlay list could match, and the library prefix is no use either, since
# `vjs-` is on the transport bar too and that needs its ground.  Not the control strip, which asks
# for a box whose children are controls, where this one holds none at all.  And `pointer-events:
# none` keeps it out of every hit test, so only a paint diff finds it — the notification host and
# the carousel nav strip again.
#
# The player is the scope, and the two control tests are the whole exclusion list: a control keeps
# the ground `ui: controls` gives it, and a box that HOLDS one is chrome — the transport bar, a
# settings menu — and keeps its own.  A box holding neither is a layer, whatever it is named and
# whatever is inside it.  On the fixture page only the caption layer moves: the bar stays black
# and the big play button keeps its #808080.
#
# <body> is not a player.  A <video> that is a child of the page is a background film, and there
# the siblings are the page's own content — unpainting them would show the film through every
# word.  (<html> may hold only <head> and <body>, so it needs no naming.)
#
# The wrapped player is left out on purpose.  Some players put the <video> inside a wrapper of its
# own and the caption layer is then a NEPHEW rather than a sibling; `:has(video)` would reach it
# and reach every ancestor up to the root along with it, while the sibling arms of `beside_media`
# would reach half the boxes of every card on the page.  Direct children are what the met case
# needs and all that can be argued for — a second case can widen it.
#
# (2,2,4), the weight the card link carries and for the same reason: above the bg blankets, and
# above `ui: image-ground`'s grey at (1,0,1), which inside a player is right — a watermark laid
# over the film is meant to be over the film.  The tie with the card link decides nothing, both
# of them clearing a ground.
# ⚠ And the control test is DIRECT-CHILD scoped, which one broadcaster's player is the whole
# argument for.  Its layer over the film is `<div>` at `position: absolute; inset: 0; z-index: 2`,
# the size of the player, holding four boxes — a top bar, a bottom bar, a click catcher and a mute
# pill — with the actual <button>s three and four levels down.  A descendant test finds those
# buttons and reads the whole sheet as chrome, so the film played behind an opaque black rectangle
# and only the transport icons showed.  A box that DIRECTLY holds a control is the bar the control
# sits on and must keep its ground; a box that merely contains one somewhere below is a layer that
# happens to have chrome inside it, and the bars within it keep their own grounds by the same test.
# Video.js is unaffected — `.vjs-control-bar` holds its buttons as children, which is the shape the
# exclusion was written for.  `:has(> x)` and `:has(x)` weigh the same, so nothing moves.
PLAYER_LAYER_SEL = "*%s:not(body):has(> video) > *%s%s%s:not(:has(> %s))" % (
    NEVER, NEVER, NOT_MEDIA, NOT_CONTROLS, CONTROL_KINDS)
# ⚠ A picture stacked behind the page is a picture we bury ourselves.  `z-index: -1` on an in-flow
# image wrapper is an ordinary idiom — it is how a card puts its cover under the layer that has to
# stay clickable — and it works only because everything above it is transparent.  Painting order
# is what makes that fragile: a negative-z child is drawn at step 2 of its nearest ancestor
# STACKING CONTEXT, while the backgrounds of ordinary block descendants are drawn at step 3, above
# it.  When that context is <html>, as it is whenever no ancestor is positioned with a z-index of
# its own, the picture ends up beneath the ground of every box between it and the root — <body>
# alone is enough, so even `bg ground` on its own buries it.  On the bookshop's grid it left a
# blank band where every cover had been, with the tile's text back in place around it.
#
# The repair goes on the PARENT, not on the picture.  Lifting the picture's own z-index would fix
# this case and break the other one: a full-bleed backdrop is `position: absolute; inset: 0;
# z-index: -1` behind its section's text, and raising it paints it OVER the words.  Making the
# parent a stacking context asks for exactly what is wanted and nothing more — the picture is
# trapped inside its own card, painted above that card's ground and still below its siblings, and
# no ancestor can bury it any more.  `isolation` was chosen over `position: relative; z-index: 0`
# because it creates the context without touching the containing block a descendant may be
# positioned against; it does not affect `position: fixed` either, which only transform, filter
# and will-change do.
#
# The cost is a stacking context around every box holding a picture directly: a positioned
# descendant with a large z-index can no longer escape it, so a dropdown hanging out of a card
# that has a direct media child could fall behind the next card.  Cosmetic, and narrow — the
# direct-child test keeps it off the deep wrappers where those layers usually live — against a
# cover that is simply gone.
MEDIA_PARENT = "*%s:has(> %s)" % (NEVER, IS_MEDIA)
# ⚠ But a stacking context is painted ABOVE every float, and a block in flow beside a float runs
# underneath it — that is what a float is.  Isolated and grounded black, such a block is an opaque
# sheet over the float and everything in it.  A subtitle archive's detail page is the classic
# two-column table-less layout: a floated column holding the Download buttons, and beside it a
# block with the "rate quality" link, a little arrow image and, inside it, a <p> holding a row of
# star icons.  Each held an <img> directly, so each was isolated, and the buttons vanished under
# a black band.  The cover idiom the isolation exists for is a card with a picture in it, never a
# line of text with an icon in it, so the isolating test is narrower than the frame test above:
# a block surface (picture, video, canvas, a frame) counts as it stands, an <img> only when it is
# the box's ONLY element (a bare cover in a card; an icon sits among links, text and other icons),
# and never under a <p>, which holds text by definition.  The fixture asserts both sides.
ISOLATE_SEL = "*%s:not(p):has(> :is(%s, img:only-child))" % (
    NEVER, ", ".join(m for m in MEDIA if m != "img"))
# ⚠ The CSS-triangle idiom: two transparent borders and one coloured, which is how a play arrow,
# a select caret, a tooltip point and a speech-bubble tail are all drawn.  Recolouring every side
# turns the triangle into a solid square — a white play arrow becomes a yellow block.  CSS
# cannot ask whether a border is transparent (a property has no access to its own value), so the
# only reachable discriminator is the name.  Greedy on purpose: `[class*="play" i]` also catches
# `display`, `player` and `playlist`, and all that costs is those keeping the border colour the
# site chose, which is the cosmetic side of the asymmetry.
TRIANGLES = ['[class*="arrow" i]', '[class*="caret" i]', '[class*="triangle" i]',
             '[class*="chevron" i]', '[class*="play" i]', '[class*="tooltip" i]']
NOT_TRIANGLES = ":not(%s)" % ", ".join(TRIANGLES)
# The doubled guard is load-bearing: the `:empty` sweep it has to beat sits near (1,4,2), which no
# amount of class terms would clear, and the same trick already puts the named-overlay rules above
# every bg blanket.  Two ids make it (2,x,y) and the argument is over.
VALUE_BAR_SELF = "*:empty%s%s%s%s%s%s" % (NEVER, NEVER, NOT_ICONS, NOT_MEDIA,
                                          NOT_CONTROLS, IS_VALUE_BAR)
# ⚠ The parent arm reads a NAME on the parent, and a player's root carries its feature flags as
# classes: a video platform's is `ytp-delhi-horizontal-volume-controls ytp-fine-scrubbing-exp …`,
# so "volume" and "scrub" both matched and every empty child of the player was taken for a level.
# One of those is the caption layer, laid across the whole film and empty until captions show, so
# the film sat under a solid yellow sheet until it was started — and with the poster on it, the
# poster was all anyone could not see.  A track holds its fill, its buffer and its handle; it
# never holds a picture.  So a parent with media anywhere inside it is a player, not a bar.  The
# term only raises a rule already at (2,x,y), so nothing moves on the ladder.
NOT_HOLDING_MEDIA = ":not(:has(%s))" % ", ".join(MEDIA)
VALUE_BAR_KID = "%s%s%s > *:empty%s%s%s%s%s" % (IS_VALUE_BAR, NOT_HOLDING_MEDIA, NEVER, NEVER, NEVER,
                                                NOT_ICONS, NOT_MEDIA, NOT_CONTROLS)
# ⚠ Only the PLAYED part is the reading.  A seek bar holds more empty boxes than its level, and the
# rest are named after the bar too: the buffered length, the length under the pointer, a live
# stream's buffer, and an invisible padding strip that makes a 4px bar easier to hit.  All empty,
# all saying *progress* — and the same video platform's live buffer and its hit strip are both the
# full width of the bar on an ordinary video, so the seek bar read 100 % played at 0:00.  Yellow
# on any of them is a false reading, and yellow is the only colour this file has for a level.  So
# a part whose own name says it is secondary — buffer, load (Video.js calls the buffered length
# `vjs-load-progress`), hover, padding — takes no ink and is cleared instead: transparent on the
# black track, which is what an unread buffer costs.  `load` also catches *download* and
# *upload*, harmless inside a name that already said it was a bar.
VALUE_BAR_SECONDARY = ['[class*="buffer" i]', '[class*="load" i]', '[class*="hover" i]',
                       '[class*="padding" i]']
IS_VALUE_BAR_SECONDARY = ":is(%s)" % ", ".join(VALUE_BAR_SECONDARY)
NOT_VALUE_BAR_SECONDARY = ":not(%s)" % ", ".join(VALUE_BAR_SECONDARY)
# ⚠ A colour sample is an element whose colour IS its content, and the only way to keep it is to
# leave it alone.  A map's legend is the shape that named it: each key is a blank <span> carrying
# `style="background-color:#94C5DE; color:#94C5DE"` and four non-breaking spaces, and the map is
# unreadable without it.  `bg all` at (1,0,0) and `bg text` at (1,0,1) both beat the inline
# declaration, which is not `!important`, and every key in the legend came out black.
#
# Nothing in the library could see it.  No class, so no name list (the same site's other legend
# templates do say `legend-color`; this one says nothing).  Not `:empty`: the spaces are text
# nodes, and one parser wraps each in a child <span> besides.  And no repair of ours can hand the
# value back once a rule has matched — nothing declared `!important` can defer to a page's
# NORMAL declaration; `revert-layer` was measured in both engines and rolls back to the UA origin,
# past the style attribute, never into it.  So the only mechanism is for the painters not to
# match, and `:where()` is what makes that affordable: it contributes zero specificity, so the
# blanket stays at (1,0,0) and the ladder above it is untouched.  A `:not()` in the blanket itself
# would lift it to (1,1,0) and over `ui: controls` — the reason the file has always refused one.
#
# What counts as a sample is the idiom, spelled structurally, and each clause is a lesson:
#   - the element is a <span>, <td> or <th>.  Never a <div>: a framework writes its containers
#     with inline style objects, and sparing those would leave whole white panels on the page;
#     a span is inline content, and a cell is one cell.
#   - the ground is written inline AS A NUMBER — `#…`, `rgb(`, `hsl(` — and not with alpha zero.
#     `transparent` is the one that bites: a Google-Docs paste puts
#     `color:#000000;background-color:transparent` on every span, and sparing that pair would be
#     black ink on our black ground, content gone.  Named colours (`background:yellow`) are not
#     matched, and that is the safe direction — a sample missed is painted as it is today.
#   - and EITHER the ink is written inline too (the pair the page already made legible — a
#     legend key, a colour-coded results cell, a chip) OR the element is `:empty` (a stripe cell
#     with no ink to worry about).  A ground with text and no inline ink stays painted: on a
#     kept light ground our yellow would vanish, and black would be a guess that goes wrong on
#     every dark site.
#
# Descendants stop with it: the spaces one parser wraps in child spans cover the swatch, and a
# link in a colour-coded cell must show the page's own blue on the page's own pale, not our cyan
# — cyan on that pale measures 1.3:1.  So every rule that sets a ground or an ink carries the
# exclusion, links and code included; chrome (`ui: controls`, `ui: borders`, the image ground)
# and typography do not, since a button in a coloured cell is still a button.
#
# Known limit: a sample drawn with `color` alone — a party stripe is `<span style="color:#E81B23">
# ▌</span>` — cannot be told from a newsletter's `<span style="color:#333">` paragraph, and
# sparing the latter is dark ink on our black.  The stripe stays yellow.
SAMPLE_KINDS = ["span", "td", "th"]
INLINE_GROUND = ":is(%s)" % ", ".join(
    '[style*="%s%s%s" i]' % (prop, sep, val)
    for prop in ("background-color", "background")
    for sep in (":", ": ")
    for val in ("#", "rgb", "hsl"))
# `rgba(0, 0, 0, 0)` is `transparent` spelled by a script; `rgb(0, 0, 0)` is caught with it, and
# that only costs a black-grounded sample the treatment it gets today.
NOT_CLEAR = ':not([style*=",0)"], [style*=", 0)"])'
INLINE_INK = ':is([style^="color:" i], [style*=";color:" i], [style*="; color:" i])'
SAMPLE = ":is(%s)%s%s:is(%s, :empty)" % (", ".join(SAMPLE_KINDS), INLINE_GROUND, NOT_CLEAR,
                                          INLINE_INK)
NOT_SAMPLE = ":where(:not(%s, %s *))" % (SAMPLE, SAMPLE)
# The guard for anything that paints a ground or sets an ink: id-level weight, stopping at a
# colour sample and at a transcription.  `:where()` keeps it at exactly NEVER's weight.
PAINT = NEVER + NOT_SAMPLE + NOT_TRANSCRIPTION
# ⚠ A mark is the colour sample's cousin with no inline style to give it away: an EMPTY <span>
# the page put in a table cell, sized and coloured by its stylesheet, whose whole content is its
# colour.  A sports federation's results board is built of them — the winner of each bout is
# `<td><span></span></td>` carrying a red gradient, and a head-to-head record is a row of
# `span.siro` / `span.kuro` circles, hollow for a win and filled for a loss.  Both `:empty`
# sweeps erased them (`ui: strip-backdrops` the gradient, `ui: overlays` the fill) and `bg text`
# painted them black first, so the board showed every name and no result.
#
# Nothing else could see them: no class on the bar at all, and `siro`/`kuro` name nothing a list
# would carry; no inline style, so SAMPLE cannot match; and no ink, since a mark has none.  The
# structure is the only handle and it is a clean one: a span is inline, so an empty one has no
# size unless the page gave it some, and a page sizes an empty span in a cell to draw something.
# It cannot be a sheet — a sheet is a block pinned over the viewport, and the sweep exists for
# those — and it cannot be a cell, whose empty white would show as a hole: a `<td></td>` keeps
# the sweep, which turns it transparent so the row's black shows through.  So the ground painters
# do not match a mark and the sweeps do not touch it, and it keeps whatever the page drew.  Only
# the GROUND side: a mark has no ink to make legible, so the fg painters are left as they are —
# a glyph drawn in its `::before` must still come out yellow.
#
# Cost, per the asymmetry: a decorative strip built as an empty span in a cell stays the colour
# the site chose, and a mark the site drew dark for a light page stays dark on our black — the
# filled `kuro` circle is #2c2c2c, 1.3:1 against black, and no rule can know that a fill is dark
# without knowing it is a fill.  What comes back is everything drawn in a colour: the red bar
# reads at 5:1 on black.
MARK = ":is(td, th) > span:empty"
# ⚠ And a slider's parts are a reading too, in exactly the sense a colour sample is: the played
# length, the buffered length and the chapter ticks are EMPTY boxes whose width is the number and
# whose colour is the only thing that renders them.  VALUE_BARS can hand a named one yellow ink,
# but this player's classes are CSS-in-JS hashes — `ctpl_1gmgbia2` — so the name list sees nothing,
# and the structure cannot tell played from buffered from a chapter list: yellow on all three reads
# as 100 % played.  The page already made them legible against its own track, so the answer is the
# sample's answer — do not match them, and let the page's colours stand.
# `[role="slider"]`/`[role="progressbar"]` is the handle, and it is the markup's own word for "this
# box carries a number".  Ground painters and both `:empty` sweeps only: an empty box has no ink.
#
# ...and a switch's parts are a reading of the same kind, carrying a state where the slider carries
# a number.  A component library's toggle is a control holding two empty boxes — the track and the
# knob — and nothing else, and which side the knob sits on and what colour it is are the only
# things that render "on".  The sweeps erased both, the blankets painted them black, and an
# autoplay switch came out as an empty pill.  The markup's word for "this control carries a state"
# is `role="switch"`, `checkbox` or `radio`, or `aria-checked`/`aria-pressed` on whatever role it
# chose instead — the met case is `role="button" aria-pressed="true"` — so those join the slider
# roles.  Cost: an empty box inside a pressed button keeps the page's own ground, which at rest is
# a transparent feedback layer or an icon drawn as a background image — both better kept.
SLIDER_PART = (':is([role="slider"], [role="progressbar"], [role="switch"], [role="checkbox"], '
               '[role="radio"], [aria-checked], [aria-pressed]) *:empty')
# ⚠ And an icon drawn through a MASK is a mark whose ground is its ink.  The modern way to draw a
# one-colour icon is an empty inline box with `mask-image: url(glyph.svg)` and a
# `background-color` — the mask cuts the glyph's shape out of the box, so the ground is the only
# thing that renders and the colour of the ground is the colour of the icon.  An encyclopaedia's
# phone skin draws every icon it has that way (`<span class="…-icon …-icon--edit"></span>` inside
# each button), and `bg all` at (1,0,0) and `bg text` at (1,0,1) painted the lot black: the page
# toolbar, the header's menu, search and account buttons and the edit pencil beside every heading
# came out as empty pills, twenty-odd of them on one article.  The `:empty` sweeps already stand
# aside for an icon name; the ground painters never had to, because an icon drawn any OTHER way —
# a font glyph in a `::before`, a sprite as a background image, an inline `<svg>` — has a ground
# that is not the picture, and black behind it costs nothing.
#
# CSS cannot ask whether an element carries a mask — a property's value, the wall the padding, the
# triangle and `pointer-events` already stand behind — so the handle is the one `ICONS` has: an
# EMPTY `span` or `i` that names itself an icon.  The ground painters do not match it, and what
# the page drew stands.  That is exact where it matters most: the commonest spelling of the idiom
# is `background-color: currentColor`, which then resolves to OUR ink, since the fg painters still
# match (as they must — a font glyph in the `::before` has to come out yellow).  A design system
# that names the ink through a token instead is reached in `ui: design tokens`.
#
# Cost, per the asymmetry: an empty icon box to which the page gave a ground of its own keeps it —
# a light disc behind a sprite stays light, where it used to go black — against an icon gone.
NOT_MARK_OR_SAMPLE = ":where(:not(%s, %s *, %s, %s, %s))" % (SAMPLE, SAMPLE, MARK, SLIDER_PART,
                                                             MASK_ICON)
# The guard for anything that paints or clears a GROUND: stops at a colour sample, at a mark and
# at a transcription.
SURFACE = NEVER + NOT_MARK_OR_SAMPLE + NOT_TRANSCRIPTION
# ⚠ The ninth kind of layer: the WRAPPER CHAIN over a thumbnail.  A card lays its chrome across
# the picture the way a player does — one absolutely-positioned box the size of the frame, and
# inside it a chain of boxes that finally reach the play badge and the duration pill at the bottom
# edge.  A broadcaster's episode list is the shape that named it: `<div style="padding-bottom:
# 56.25%">` holding an absolutely-positioned <picture> and, beside it, four nested <div>s of which
# the outer three each hold exactly one box.  Painted, every one of them is an opaque sheet the
# size of the thumbnail, and forty episodes rendered as forty black rectangles with a play arrow
# on them.
#
# Nothing already here reaches it.  Not the `:empty` sweep, since each box holds the next.  Not
# the drag layer's test, since the child of a wrapper is a box and not an empty one.  Not the
# carousel nav strip, which looks at direct children and finds a <div>, not a control — the chrome
# is four levels down.  And not the player rule, which is scoped to a direct child of a box
# holding a <video>, where these are grandchildren of a box holding a <picture>.
#
# The premise is the one the whole family rests on, one step further: a box whose whole content is
# a single box has nothing of its own to make legible — the emptiness has moved down a level, not
# away.  Alone that says nothing about painting, so it is scoped to where such a box can only ever
# be a layer: INSIDE A PICTURE'S FRAME.  A box that directly holds a picture is a frame, the
# picture is laid across it, and every other box in it is stacked over the picture by construction
# — the player rule's argument, with <picture> and <img> in place of <video>.
#
# Where it deliberately stops.  A box holding two children is left alone, which is what spares the
# badge row itself: the play pill and the duration pill sit on a box holding both, it keeps its
# ground, and they stay legible over the photo.  <body> is not a frame, for the reason the player
# rule gives.  Controls keep the ground `ui: controls` gives them, media the grey, a value bar its
# reading (a track holds one empty box and would match), and a mark or a colour sample its own
# paint — SURFACE, as everywhere a ground is touched.
#
# ⚠ <html> is not a frame either.  An ad or consent script appends its <iframe> or tracking <img>
# straight to the root element, and `:not(body)` let <html> pass for a picture's frame — on such a
# page every single-box wrapper in the document was unpainted, and on the same page with the ads
# blocked none was.  That is how the sticky track below hid from every test run and showed only in
# 白い熊's own browser.
FRAME_LAYER_SEL = "%s:not(body, html) *%s%s%s%s:has(> %s:only-child)" % (
    MEDIA_PARENT, SURFACE, NOT_MEDIA, NOT_CONTROLS, NOT_VALUE_BAR, IS_SHELL_BOX)
# ⚠ A sticky bar's track is not a surface.  `position: sticky` only sticks inside its parent, so
# a share/jump-links bar that follows the reader down an article is written as an <aside> the
# full height of the article holding one box — the bar — and nothing else:
#
#     article                                 display: grid
#       aside                                 grid-area: article; max-width: 2.5rem; z-index: 31;
#                                             pointer-events: none — 40px x 5000px, over the text
#         div                                 position: sticky; transform: translateX(-80px)
#       section                               grid-area: article — the text
#
# The track shares the text column's grid area and the bar is moved out into the margin with a
# transform, so the track itself lies across the first 40px of every line of the article — and
# `bg all` or `bg blocks`, either alone, made it a black strip down the whole text, the first
# four letters of each line gone.  CSS cannot select on `position: sticky` or on a grid area, so
# the structure carries it, and it is the wrapper chain's premise outside a frame: an <aside>
# whose whole content is one box has nothing of its own to make legible; the box does, and the
# bar keeps its ground.  <aside> is what keeps it narrow — the element says "beside the content",
# and one holding a single box is the frame that box is placed by.  Cost: a floating aside panel
# written as one wrapper box shows the page through its own padding, the box inside still painted.
STICKY_TRACK_SEL = "aside%s%s%s:has(> %s:only-child)" % (
    SURFACE, NOT_CONTROLS, NOT_VALUE_BAR, IS_SHELL_BOX)
# ⚠ ...and a layer inside that layer is still a layer.  The rule above reaches only DIRECT children
# of the player, and the transport bar a broadcaster mounts ON HOVER is a grandchild: the control
# layer holds it, and it is itself `position: absolute` at the full size of the player — 1025x577
# measured against a player of 1025x577 — holding a top bar, the progress row and the button bar.
# At rest the film plays; the moment the pointer crosses it the whole picture goes black, which is
# why it survived three rounds of this and every headless screenshot: no hover, no element.
#
# Depth alone cannot be the answer — `> *` widened to a descendant combinator unpaints the CUE BOX
# too, and a subtitle then sits on the film instead of on black, which the fixture asserts against.
# What separates them is what they hold: a box whose element children are ALL BOXES is holding
# structure, not content, and inside a player structure is stacked over the film by construction.
# The cue box holds a text node and no element at all, so `:has(> box)` is false of it and it keeps
# its ground; a bar that holds its <button>s directly keeps its ground for the same reason, the
# buttons not being boxes; and a badge holding an <img> keeps the grey behind the picture.
#
# Scoped to a player — a box that directly holds a <video> — and NOT widened to pictures, which is
# what keeps the thumbnail badge row painted: there the same test would take the row holding the
# play pill and the duration pill, and those must stay legible over the photo.
PLAYER_BOX_LAYER_SEL = "*%s:not(body):has(> video) *%s%s%s:has(> %s):not(:has(> :not(%s)))" % (
    NEVER, SURFACE, NOT_MEDIA, NOT_CONTROLS, IS_SHELL_BOX, IS_SHELL_BOX)
# ⚠ The eleventh kind of layer: the chrome stacked over a drawing, which is where a MAP keeps its
# toolbars.  Making the drawing surfaces windows (DRAWINGS, above) hands the tiles back and the
# map is black still, because the whole of the viewport is covered a second time: one transparent
# click-through box at `z-index: 301` holding the toolbars, another filling it, and a third
# filling that — three sheets, each the full 1000x757, and `bg all`, `bg div` or `bg blocks` alone
# is enough to make the first of them opaque.
#
# Every handle the file has walks past them.  Not `:empty` — each holds the next.  Not the nav
# strip, whose children must be controls or empty boxes, where these hold populated <div>s.  Not
# the wrapper chain (`:has(> box:only-child)`) nor the player box, both scoped INSIDE a box that
# directly frames the picture: here the picture is a slippy map's tile pane, <img>s absolutely
# positioned inside zero-sized boxes five levels down a SIBLING, so no ancestor of the chrome
# frames anything at all.  And no name: the classes say `all-controls`, `map-controls`,
# `map-controls__topToolbar`, which are facts about the site and not about painting — `controls`
# in particular is what a player calls the bar that must KEEP its ground.
#
# So the scope comes off the sibling axis, as the nav strip's does, and the drawing is what marks
# it: a <canvas> is a surface a script paints, and a box that FOLLOWS one is chrome for the
# drawing.  Only the following direction, for the reason `ui: full-width` gives about a drawer —
# chrome is appended after the surface it drives, never prepended, and the mirrored arm would
# reach every box that merely precedes a canvas, which on a flat page is most of them.
#
# ⚠ And the two of them must share a parent that is NOT <body>, which is the whole difference
# between a map and a page and the one thing the fixture had to teach.  <body> is not a player, by
# the argument the player rule makes, and it is not a map either: a drawing that is a child of the
# page is the page's own content, and its siblings are the page's content too — a dialog, a volume
# bar, a seek bar, every block that happens to come after a <canvas> in the flow.  Without it the
# rule was not a scope at all but "this page has a canvas somewhere", and it unpainted four shapes
# the file had gone to trouble to protect.  With it, a map is a BOX holding a viewport and its
# chrome, and only such a box is read that way.
#
# The content test is the family's own, with the two halves it has learnt put together: a box
# whose element children are all BOXES (the tenth layer — it is holding structure, not content) or
# CONTROLS (the nav strip — its whole content is chrome), and at least one of them a box, so this
# says only what the nav strip does not.  That is what tells the three sheets from the things
# inside them that must stay painted: the promo card holds a heading, a picture and two links, a
# button group holds its toggles, and the toggles hold an icon and a span — none of them a box.
# Two arms, not a descendant sweep: the layer itself, and a layer INSIDE the layer, which is the
# tenth layer's premise again and keeps every box that merely sits within a map from matching.
# What it does not reach is a strip whose children are all custom elements, and the cost of that
# is bounded and visible: a 315x32 black bar behind the mapset buttons, where the sheet it could
# not see was the map.
MAP_CHROME = "*%s%s%s:has(> %s):not(:has(> :not(%s)))" % (
    SURFACE, NOT_MEDIA, NOT_CONTROLS, IS_SHELL_BOX, IS_CHROME_BOX)
MAP_CHROME_HOST = ":not(body) > *%s:has(canvas)" % NEVER
MAP_CHROME_SEL = ",\n".join([
    "%s ~ %s" % (MAP_CHROME_HOST, MAP_CHROME),
    "%s ~ %s %s" % (MAP_CHROME_HOST, MAP_CHROME, MAP_CHROME),
])
# ⚠ The twelfth kind of layer: the chrome a player's own DOCUMENT stacks over the film — and
# the first of this family met not on a page but INSIDE a frame.  Our content script runs in every
# frame (`all_frames: true`), so an embedded player is styled as a page in its own right, and a
# video platform's embed lays its controls out BESIDE the film rather than inside it:
#
#     <body>
#       <div id=player>  …  <video>            the film's box
#       <div id=player-controls>               position: fixed, the size of the frame, one child
#         <custom-element>  …                  and three levels down, another such box
#
# Both are transparent, both are the full size of the viewport, and `bg all` at (1,0,0), `bg div`
# or `bg blocks` at (1,0,1) — any ONE of the three alone — makes each an opaque sheet over the
# picture.  Measured on the page that reported it: 98.8 % of the player `#000` while the film
# plays, 0.0 % with the two of them unpainted.
#
# It hides until the film starts, which is why every screenshot at rest showed a healthy player:
# the embed's own poster layer lives INSIDE the black one and covers it, and starting the film
# takes the poster to `opacity: 0` and leaves the sheet.
#
# Every handle walks past them.  Not `:empty` — each holds the next box.  Not a name: the classes
# read `…ControlsContainerHost`, `new-controls bigbar` — the word *overlay* is in the ID, which
# the overlay list does not read, and `controls` is the one word this file refuses to match on,
# since that is what a player calls the bar that must KEEP its ground.  Not the player rules, the
# eighth and the tenth: both are scoped INSIDE a box that directly holds a <video>, and here the
# chrome is a sibling of the box holding the film, so no ancestor of it holds the film at all.
# Not the control strip, whose children must be controls or empty boxes.  Not the wrapper chain,
# scoped inside a picture's frame.  And not the map chrome, which is the right SHAPE — a box that
# follows a sibling holding the drawing — but is keyed on <canvas>, and carries `:not(body) >`
# where here the shared parent IS <body>.
#
# So the scope is the DOCUMENT, and that is the honest description of what this is: not a page
# with a player on it, but a player's own document.  A <body> that holds a film and whose own
# children are nothing but boxes and scripts — no header, no main, no article, no heading, no
# paragraph — has no page in it to make legible.  The film IS the page, and every box laid beside
# it is chrome the player draws its own scrim for.  An ordinary page fails that test on its own
# structure; a single-root app passes it and still matches nothing, because the rule needs a box
# AFTER the one holding the film and an app has one root.  What it does reach, and the cost to
# weigh: such an app with a second body-level box — a portal root with a dialog open in it —
# loses that box's ground, which is the dialog shell's trade and bounded the same way.
#
# ⚠ The custom element is what decides the content test, and it is where the map rule's own
# documented limit ("a strip whose children are all custom elements") was met for real.  The map
# asks for children that are BOXES or controls; this layer's only child is a component host,
# which is neither, and that test matched nothing at all.  Structure is therefore spelled
# NEGATIVELY here — a box whose element children hold no CONTENT, where content is the list this
# file already keeps: text, links, media and controls.  A custom element is structure, as a <div>
# is.  A bar that holds its <button>s directly is not, and keeps its ground, exactly as the
# player rule says of the transport bar.
#
# Two arms, as the map has: the layer, and a layer inside the layer, since the met second sheet
# is three levels down and the boxes between it and the first are component hosts.  The matched
# element is a BOX, which is all the met case needs and what keeps a span, a link and a component
# host out of it — 113 boxes inside the embed, none of them outside it.
PLAYER_DOC_KINDS = ["div", "script", "style", "noscript", "template", "link"]
IS_PLAYER_DOC_KIND = ":is(%s)" % ", ".join(PLAYER_DOC_KINDS)
IS_CONTENT = ":is(%s)" % ", ".join(TEXT + LINKS + MEDIA + CONTROLS)
#
# ⚠ RESTYLE COST: `body:has(video)` makes <body> an anchor for every <video> a page inserts, and
# the rule's descendant arm then restyles the document — 815 ms per hover preview on a video
# site's watch page, 1.5 s at worst.  A player's own document is a FRAME, and upstream has an
# attribute for exactly that: `html[stylus-iframe]`, set by the content script in every frame
# when `exposeIframes` is on, which the fork now ships on (src/js/prefs.js).  The test stands
# BEFORE the `:has()` and in the same compound, which is what keeps a top-level <body> from
# being an anchor at all.  Without the pref the rule matches nothing.
IN_FRAME = ":is([stylus-iframe] > *)"
PLAYER_DOC = "body%s%s:has(video):not(:has(> :not(%s)))" % (NEVER, IN_FRAME, IS_PLAYER_DOC_KIND)
PLAYER_DOC_HOST = "%s > *%s:has(video)" % (PLAYER_DOC, NEVER)
PLAYER_DOC_CHROME = "%s%s%s:has(> *):not(:has(> %s))" % (
    IS_SHELL_BOX, SURFACE, NOT_VALUE_BAR, IS_CONTENT)
PLAYER_DOC_CHROME_SEL = ",\n".join([
    "%s ~ %s" % (PLAYER_DOC_HOST, PLAYER_DOC_CHROME),
    "%s ~ %s %s" % (PLAYER_DOC_HOST, PLAYER_DOC_CHROME, PLAYER_DOC_CHROME),
])
# ⚠ The thirteenth kind of layer: the chrome a LIGHTBOX lays over its photo.  Click a picture on
# a site that opens it full size and PhotoSwipe — the lightbox most of the web embeds — builds
#
#     div.pswp[role=dialog]
#       div.pswp__bg                          the scrim, BEFORE the picture
#       section.pswp__scroll-wrap
#         div.pswp__container > div.pswp__item > div.pswp__zoom-wrap > … <img>
#         div.pswp__top-bar                   the counter, the close button, the spinner box
#         button.pswp__button--arrow…
#       div.pswp__slot-root                   a site's own chrome, mounted after the picture:
#         div  (position: absolute, the whole window, pointer-events: none)
#           div (header: name, caption)   div (footer: like, tip, "go to post")
#
# and every box after the branch that holds the photo is laid OVER it.  The site leaves them
# transparent; `bg all`, `bg div` or `bg blocks` — any one alone — makes the window-sized one an
# opaque sheet and the top bar a 56px band across the top of the photo: a viewer measured 99.7 %
# `#000` with the photo loaded at full resolution underneath, and the black square left in the
# middle of it was the spinner box, 50x60, `position: fixed` at the centre.  Nothing structural
# reaches the window-sized box — not `:empty` (it holds the header and the footer), not the
# player rules (no <video>), not the map chrome (no <canvas>), not the wrapper chain (it holds
# two boxes, and nothing frames the picture above it).
#
# The scope is NAMED, on the terms `vjs-` and the text layers are: `.pswp` is the library's root
# and names an idiom, never a site.  A structural scope was weighed and refused — a dialog holding
# an ARIA carousel (`aria-roledescription="carousel"`, which PhotoSwipe also writes) is a
# lightbox here but a product quick-view elsewhere, a gallery column and a details column side by
# side, and the details column would lose its ground over the page.  Inside the root the
# structure carries it: what FOLLOWS a sibling holding the picture is stacked over it, and what
# precedes it — the scrim — is under it; so a later sibling of any box on the path down to the
# photo is chrome, and so is everything inside it.  Every element of it, not only the boxes: the
# words of the caption sit on the photo, which is the choice made over keeping them on a black
# band (that band would hide a strip of the photo top and bottom).  Controls keep the pill
# `ui: controls` gives them, media the grey, marks and samples their own paint.  Next slides are
# later siblings too and lose their grounds, which costs nothing: the container behind them is
# black.  The cost is a menu opened from the chrome (a bookmark dropdown in the footer), whose
# panel would show over the photo without a ground.
LIGHTBOXES = [".pswp"]
HOLDS_PICTURE = ":is(%s, :has(%s))" % (", ".join(MEDIA[:4]), ", ".join(MEDIA[:4]))
LIGHTBOX_CHROME = "*%s%s%s" % (SURFACE, NOT_MEDIA, NOT_CONTROLS)
LIGHTBOX_CHROME_SEL = ",\n".join([
    "%s %s ~ %s" % (lb, HOLDS_PICTURE, LIGHTBOX_CHROME) for lb in LIGHTBOXES] + [
    "%s %s ~ * %s" % (lb, HOLDS_PICTURE, LIGHTBOX_CHROME) for lb in LIGHTBOXES])
# ⚠ The fourteenth kind of layer: the second content box a shop's product card lays over its
# photo.  Dawn — Shopify's reference theme, and through its descendants the card most of the
# platform's stores render — builds every product card as
#
#     div.card__inner.ratio                   in flow, sized by a padding-bottom ::before
#       div.card__media                       position: absolute; z-index: 0 — the frame
#         div.media > img                     the photo
#       div.card__content                     position: relative, a flex child stretched to
#         div.card__information               the full height of the box, so laid OVER the photo
#         div.card__badge                     (the "sold out" pill, empty when there is none)
#
# and hides the information inside it with `display: none` whenever the card has a picture: the
# box is there to place the badge in a corner of the photo and is otherwise nothing.  Painted, it
# is an opaque sheet the size of the photo — `bg div` or `bg blocks` alone, either one — and a
# shop's whole catalogue came out as names and prices under black rectangles, the photos loaded
# and intact behind them.  Nothing structural reaches it.  Not `:empty` (it holds the hidden
# information); not the wrapper chain, which wants a box whose whole content is ONE box and a
# frame directly holding the picture, where this holds two and the picture is two levels down a
# sibling; not the card-link sheet, it being no link.  What makes it a layer is that its sibling
# is absolutely positioned and the information inside it is not displayed — two facts about the
# page's stylesheet, which CSS cannot ask, the walls `pointer-events: none` and `text-indent`
# already stand behind.  So it is NAMED, on the terms `.pswp` and `vjs-` are: the pair is the
# theme's own BEM and names the idiom, never a store.  Following only, since the frame comes
# first.  Elsewhere the same pair is the commonest card of all, picture above and words below in
# flow, and there unpainting the content box costs nothing — every ancestor is black already.
# The boxes inside go with it (the information, the badge slot), the badge pill itself does not:
# it is a span with a ground of its own, which is what keeps it legible over the photo.
#
# XenForo — the forum software a large share of the web's forums run on — draws a post's
# attachment thumbnails the same way, one level flatter:
#
#     li.file.file--linked                    position: relative, the tile
#       a.file-preview > img                  position: absolute — the picture
#       div.file-content                      position: absolute over the whole tile
#         div.file-info                       the name and size, a strip along the bottom edge
#
# and `bg div` alone turned every thumbnail of a thread into a black square.  Here the box
# inside is the caption strip the forum itself lays on a half-black ground, so only the outer
# sheet goes: the strip keeps a ground of its own, as the ninth layer's badge row does, and the
# name stays legible over the photo.  The third field says whether the boxes inside go too.
CARD_OVERLAYS = [(".card__media", ".card__content", True),
                 (".file-preview", ".file-content", False)]
CARD_OVERLAY = "%s%s%s" % (IS_SHELL_BOX, SURFACE, NOT_VALUE_BAR)
CARD_OVERLAY_SEL = ",\n".join([
    "%s ~ %s%s" % (frame, box, CARD_OVERLAY) for frame, box, _ in CARD_OVERLAYS] + [
    "%s ~ %s %s" % (frame, box, CARD_OVERLAY) for frame, box, deep in CARD_OVERLAYS if deep])
# ⚠ The dialog shell without the role.  A modal written by hand is the same three boxes —
#
#     div.postal-code-popup                   position: absolute over the whole section, flex
#       div.overlay                           the scrim: rgba(0,0,0,.5) with a 6px backdrop blur
#       div.popup_container                   the window, z-index 100
#
# — and nothing on the host says dialog.  `ui: overlays` clears the scrim by its name, but the host
# is laid over the same area and `bg div`, `bg blocks` or `bg all` turns IT into the opaque sheet:
# a car maker's offer panel showed the window on solid black where the page shows its photo dimmed
# and blurred behind it.  The scrim names its host: a box whose children are a scrim and ONE
# other thing is the scrim's frame, its ground is the scrim, and it goes transparent so the scrim
# can do its work.  "One other thing" is what keeps it narrow — a player frame holding a caption
# layer, a poster and the film has three — and a direct picture child keeps a card holding an
# image and its hover overlay out of it.  `<body>` and `<html>` are never a scrim's frame: a page
# that mounts its modal on the body is still a page.
SCRIMS = ['[class*="overlay" i]', '[class*="backdrop" i]', '[class*="scrim" i]']
IS_SCRIM = ":is(%s)" % ", ".join(SCRIMS)
SCRIM_HOST_SEL = "%s%s:not(body, html):has(> %s):not(:has(> :not(%s) ~ :not(%s)))%s" % (
    IS_SHELL_BOX, SURFACE, IS_SCRIM, IS_SCRIM, IS_SCRIM,
    ":not(:has(%s))" % ", ".join("> " + m for m in MEDIA))
# ⚠ The eighteenth kind of layer: the words a page lays over its film.  A car maker's hero
# section is a video with the model's name over it, and the player sits beside its caption
# rather than around it:
#
#     div.gb-autosize                         position: relative, the frame
#       div.gb-content-overlay.gb-layer       position: absolute; z-index: 2 — the caption layer
#         div > grid > col > div > h1, h2, p  the name, the tagline, the price, at full size
#       button.gb-video-posterframe           the poster, gone once the film plays
#       div.video-container > video-js > video
#
# `ui: overlays` already clears the layer itself, by its name, but not the boxes inside it — and
# those are the full size of the film too: `bg div`, `bg blocks` or `bg text` paints the first
# of them into an opaque sheet, and every video on the page played behind a black rectangle with
# the caption in yellow on it.  The lightbox rule's argument, with a film for the photo: inside a
# box laid over a film, everything is stacked over the film, so it all goes transparent and the
# words sit on the picture.  The scope is the name AND the film beside it, both required.  The
# name alone is every modal scrim on the web, whose window must keep its ground; the film alone
# is any sibling of a player, a sticky header among them.  Two guards on the film keep a page
# from passing for one: the shared parent is not `<body>` (a background film's siblings are the
# page), and the box holding the film holds no heading (a box holding a heading is content,
# where a player's own chrome is spans and buttons).  In the preceding arm the heading test has
# to be spelled on the siblings, since `:has()` may not nest.  Video only: an overlay beside a
# picture is the same shape, but was not met, and pictures are where the modal pattern lives.
FILM_OVERLAY = '[class*="overlay" i]'
FILM_HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
FILM_BOX = ":is(video, :has(video)):not(:has(%s))" % ", ".join(FILM_HEADINGS)
FILM_OVERLAY_SEL = ",\n".join([
    ":not(body) > %s:has(~ video, ~ * video):not(:has(%s)) %s" % (
        FILM_OVERLAY, ", ".join("~ * " + h for h in FILM_HEADINGS), LIGHTBOX_CHROME),
    ":not(body) > %s ~ %s %s" % (FILM_BOX, FILM_OVERLAY, LIGHTBOX_CHROME),
])
# ⚠ The nineteenth kind of layer: the content laid over a backdrop picture.  The inline-picture
# row above gave a hotel's hero its photo back, and showed what sits on it:
#
#     section.hero                            position: relative
#       div.ph[style="background-image: …"]   position: absolute; inset: 0 — empty, the photo
#       div.wrap.hero-content                 position: relative; z-index: 2 — heading, text, buttons
#
# `bg div` paints the content box into a black block over half the photo.  An EMPTY box carrying
# an inline picture has nothing but the picture, and the boxes beside it are what the picture is
# behind: laid over it, as here, or below it in flow, as in the villa tiles further down, where
# clearing them shows the ancestors' black and costs nothing.  So every sibling of such a box,
# and everything inside one, goes transparent, as in the lightbox and the film caption: the words
# sit on the photo, which the page has already darkened for them with its own gradient.
# Controls keep their pill, media the grey, marks and samples their own paint.  Never at the top
# of the page — a body-level backdrop's siblings are the page — and both directions, since the
# picture is as often written after the content as before it.
BACKDROP_PIC = "%s:empty%s" % (IS_SHELL_BOX, INLINE_PICTURE)
BACKDROP_CONTENT_SEL = ",\n".join([
    ":not(body) > %s ~ %s" % (BACKDROP_PIC, LIGHTBOX_CHROME),
    ":not(body) > %s ~ * %s" % (BACKDROP_PIC, LIGHTBOX_CHROME),
    ":not(body) > %s:has(~ %s)" % (LIGHTBOX_CHROME, BACKDROP_PIC),
    ":not(body) > *:has(~ %s) %s" % (BACKDROP_PIC, LIGHTBOX_CHROME),
])
# ⚠ The twentieth kind of layer: the gap in a toolbar.  A chat app's composer has a row of
# controls under the field — attach, dictate, voice on the left; the model picker on the right —
# and centres a one-line disclaimer between them the only way that keeps it centred whatever the
# two clusters hold: one box laid across the WHOLE row, `position: absolute; inset-x: 0`,
# click-through, holding a single box that holds the words.
#
#     div.flex                                the row
#       div > button, button, button          the left cluster
#       div.absolute.inset-x-0                784x24, click-through, holding one box
#         div > div[role=note] > a            the disclaimer, 214px in the middle
#       div > button, button                  the right cluster
#
# Positioned, it paints above the static boxes before it, and `bg div` alone made it an opaque
# band over the left cluster: the three icons and their pills simply gone, while the right
# cluster — positioned buttons LATER in the DOM — still painted over it.  Not `:empty` (it holds
# the words), named nothing, and its position is a property no selector can read.  The row says
# it instead: a box that holds no control, lying BETWEEN two siblings that hold one, is a gap in
# a toolbar — whatever is in it is laid in the row of controls, and its ground is never the
# design.  Between, not merely beside: a page's sticky header beside a `<main>` holding a button
# is beside a control and keeps its ground.  And it holds exactly one box, which is the shape of
# a centring layer — a strip of words between the clusters written in flow holds its text or
# several children.  Cost when wrong: a box in a toolbar shows the black of the row behind it.
# ⚠ And it is the gap only when its NEAREST neighbours on both sides are controls or hold one:
# "between two siblings holding one" written with `~` is any box in a long column of cards and
# forms, and the fixture lost a non-modal dialog, a seek bar and a switch's frame to it.
#
# ⚠ RESTYLE COST: "holds no control" and "the next box holds one" both looked at every depth,
# from a bare `div` — every <button> a page inserted made each of its ancestors, and the box
# before each, an anchor (61 ms typically, and 30-80 ms for ANY element once the other rules
# were cheap).  The gap now holds no control as a CHILD, and the rule is three arms, by what
# stands on either side.  A control right before the gap, or a control right after it, keeps
# the look short and costs nothing.  The third — a box holding controls on BOTH sides, the shape
# of both met rows — has to look two steps, `+ * > control`, and from an unkeyed `div` that alone
# measured 30 ms per insertion; so there the gap carries a key, the class a site built from
# utility classes gives a box laid across its row or left to take the room: `inset-…`, `flex-1`,
# `grow`.  The box after the gap holds its control as a child; the box BEFORE it is searched at
# every depth, that test standing on a non-subject compound.
TOOLBAR_GAP_KEY = ':is([class*="inset-" i], [class*="flex-1" i], [class*="grow" i])'
TOOLBAR_GAP = "div%%s%s:not(:has(> %s)):has(> :only-child)" % (SURFACE, CONTROL_KINDS)
TOOLBAR_GAP_ARMS = [
    "%s + %s:has(+ %s, + * > %s)" % (CONTROL_KINDS, TOOLBAR_GAP % "", CONTROL_KINDS, CONTROL_KINDS),
    "*:has(%s) + %s:has(+ %s)" % (CONTROL_KINDS, TOOLBAR_GAP % "", CONTROL_KINDS),
    "*:has(%s) + %s:has(+ * > %s)" % (CONTROL_KINDS, TOOLBAR_GAP % TOOLBAR_GAP_KEY, CONTROL_KINDS),
]
TOOLBAR_GAP_SEL = ",\n".join(TOOLBAR_GAP_ARMS)
# ⚠ And the sheet is as often the gap's only CHILD as the gap itself.  A discussion site's wide
# header is three boxes — the wordmark, a `flex: 1` box, the account buttons — and the middle one
# is in flow and harmless; what it holds is the layer:
#
#     nav.flex
#       div > a (wordmark)                    the left cluster
#       div.flex-1                            the gap, in flow, 1331x56
#         div                                 position: absolute; left: 0; width: 100%; 1688x40,
#           div > (the search field)          click-through — only above a width breakpoint
#       div > a, a, button                    the right cluster
#
# The search field is drawn in a sealed root, so the gap "holds no control" as far as a selector
# can see and the rule above clears it — and the box inside, positioned, went on painting over
# the static clusters on both sides: wordmark, sign-in pills and menu button all gone, the search
# field alone left in a black bar.  Only at a wide window, the centring being a breakpoint's
# doing, which is why a narrower test showed a healthy header.  The premise carries down
# unchanged: the gap holds exactly one box, and that box is laid in the row of controls as the
# gap is, so its ground is not the design either.  One level, and a `div` only — what the
# centring box holds in turn is the content, and keeps its ground.
# ⚠ A decorative image among blocks is a backdrop (see `ui: image-ground`).  The sibling test is
# the card link's: an icon beside its label has inline neighbours, a backdrop has the boxes it
# lies behind.  (1,1,1), over the grey at (1,0,1).
BACKDROP_IMG_SEL = 'img[aria-hidden="true"]%s:has(%s)' % (
    NEVER, ", ".join("~ " + b for b in ["div", "p", "section", "h1", "h2", "h3", "h4", "h5", "h6",
                                        "ul", "ol", "form"]))
# ⚠ An empty control laid over a frame is the frame's click catcher.  A third-party sign-in
# button is a cross-origin `<iframe>` drawing the button, and — so the host page can hear the
# click — an empty `role="button"` box of the same size laid over it, which names itself:
#
#     div                                     position: relative
#       iframe                                the button, drawn by the provider
#       div#…-overlay[role=button]            position: absolute; inset: 0 — empty, transparent
#
# An empty control's background picture is its label, so `ui: controls` gave it the mid grey
# that keeps a black glyph legible — here a grey pill with nothing on it, over a button that was
# perfectly drawn underneath.  The named-overlay rule could not help: it stands aside from
# controls precisely so that it cannot outrank that grey.  All three facts together are narrow
# enough to say otherwise — empty, directly after a frame, and calling itself an overlay (in the
# id as often as in the class): the label is the frame.  A close button beside an ad frame is an
# empty control after a frame too, and keeps its grey, not being named an overlay.  Doubled
# guard, over the grey at (1,4,x).
FRAME_CATCHER_SEL = 'iframe + :is(button, [role="button"])%s%s:empty:is(%s)' % (
    NEVER, NEVER, ', '.join('[%s*="overlay" i]' % a for a in ("id", "class")))
TOOLBAR_GAP_INNER_SEL = ",\n".join("%s > div:only-child%s" % (arm, SURFACE)
                                   for arm in TOOLBAR_GAP_ARMS)
# ⚠ A rich-text field is a field, and its placeholder is often not inside it.  An editable box
# (`contenteditable`, as every rich editor — ProseMirror, Lexical, Slate, a webmail's compose
# body — is) has no `::placeholder` to style: the editor draws its own hint, and a chat app's
# composer draws it as an absolutely-positioned span written BEFORE the editor, with the editor
# laid over it at `position: relative` and transparent so the hint shows through.  `bg div`
# painted the editor and `bg text` its empty paragraph, both black and both later in the
# stacking order, and the hint was gone; nothing outlined the field either, so the composer was
# black on black until it took focus.  So an editable box takes a textarea's yellow caret but
# NOT its black ground: it and everything inside it go transparent,
# showing the black of the ancestors, which is the same black unless something is laid under
# it, and then that is what the page meant to show.  Media keep the grey, controls the pill,
# marks and samples their own paint (a pasted span's inline ground is content).
# `contenteditable="false"` marks a non-editable island inside an editor, not a field.
# (A link in one is left alone: `ui: links` fills it cyan under the mouse and turns its ink black,
# and clearing that fill would leave black on black.)
EDITABLE = ':is([contenteditable]):not([contenteditable="false" i])'
EDITABLE_INSIDE_SEL = "%s%s *%s%s%s" % (EDITABLE, NEVER, SURFACE, ":not(%s)" % ", ".join(MEDIA),
                                        ":not(%s)" % ", ".join(BUTTONS + BUTTON_INPUTS)
                                        + ":not(a, [role=\"link\"], a *, [role=\"link\"] *)")
# ⚠ The fifteenth kind of layer: the clipping box a corner ribbon is cut by.  A shop's search
# results put a diagonal "free delivery" band across the top corner of every photo, and the band
# is built the only way CSS can build one: a long strip rotated 45° — itself 400x33, its bounding
# box 306x306 — inside a box that clips it, and that box is laid over the photo at the full size
# of the picture:
#
#     div                                     the tile's picture row
#       a > img                               the photo, 210x210
#       span.label-…                          position: absolute; overflow: hidden; 200x200
#         span.text                           the band, rotated, with the words on it
#
# `bg all` at (1,0,0) or `bg text` at (1,0,1), either one alone, makes the clipping box an opaque
# sheet the size of the photo, and every tile showed a sliver of its picture down one edge and a
# black square where the rest belonged.  Nothing reached it: not `:empty` (it holds the band);
# not the card link, it being no link; not the nav strip, the band being no control; not the
# wrapper chain, which is scoped INSIDE a box directly holding the picture, where this is beside
# the link that holds it.  The shape is the wrapper chain's premise on the sibling axis — a box
# whose whole content is one element has nothing of its own to make legible, the thing it holds
# does — scoped to a SPAN, which is what makes it a layer: a span is inline, and one with a box
# of its own beside a picture has been given that box to lay something over the picture.  A span
# holding text directly (a "-20 %" badge) is not matched and keeps its ground, and so does the
# band itself, whose words stay on black.  Single guard: (1,1,2) clears `bg text`, and controls
# keep `ui: controls` at (2,1,1).  Cost: an in-flow span wrapping one element next to a picture
# shows its ancestor's black instead of its own, which is the same black.
RIBBON_CLIP = "span%s%s%s:has(> *:only-child)" % (SURFACE, NOT_CONTROLS, NO_OWN_MEDIA)
RIBBON_CLIP_SEL = beside_media(RIBBON_CLIP)
# ...and the words on the band are laid out against the clip, not against the band.  The strip is
# far longer than the box that shows it (400px in a 200px clip, shifted left and rotated), and only
# its middle is ever visible, so the page centres its words there.  `text-align: left` moves them to
# the end of the strip that is cut off and the ribbon reads as a blank stripe.  So the alignment
# blanket stops inside a ribbon clip, at zero weight — the same exemption a transcription gets.
NOT_RIBBON = ":where(:not(%s))" % ", ".join(
    arm + " *" for arm in RIBBON_CLIP_SEL.split(",\n"))
# ⚠ The sixteenth kind of layer: the touch-feedback layer a control carries.  Every component
# library draws its press and hover cue the same way — one absolutely-positioned box laid across
# the whole control, holding a pair of EMPTY boxes (a stroke and a fill, a background and the
# waves) that fade in on press and are transparent at rest.  Polymer's `paper-ripple` is exactly
# that, and a music streaming site lays one over every button it has, sometimes inside the
# `<button>` after its icon and sometimes beside it, as the button's next sibling inside the icon
# button's host.  `bg all` paints the box at (1,0,0) and it is an opaque disc over the icon: the
# whole transport bar — play, previous, next, shuffle, repeat, like, volume — came out as black
# circles, and the search glass, the menu and a sign-in button's label with them.  Not `:empty`
# (it holds the two boxes), named nothing a list carries (`yt-interaction`, a touch-feedback
# shape), and not the nav strip or the drag layer, both scoped beside a PICTURE where this lies
# over an icon in a button.  The drag layer's content test is the right one — a box whose whole
# content is empty boxes has nothing of its own to make legible, the emptiness having moved one
# level down — and the scope is the control: inside one, or the very next sibling of one, which is
# where a feedback layer is laid by construction.  The NEXT sibling, not any later one: a row of
# empty spacer boxes somewhere further down a body that once held a button is not laid over it.  The host is never a control itself (a button
# whose glyph is an empty box keeps its ground), and a value bar is not an empty box but its
# reading.  Cost: a box inside or after a control whose children are all empty shows its
# ancestor's black instead of its own, which is the same black.
EMPTY_BOX = "%s:empty%s" % (IS_SHELL_BOX, NOT_VALUE_BAR)
FEEDBACK = "*%s%s:not(:has(> :not(%s))):has(> %s)" % (SURFACE, NOT_CONTROLS, EMPTY_BOX, EMPTY_BOX)
FEEDBACK_SEL = ",\n".join(["%s %s" % (CONTROL_KINDS, FEEDBACK), "%s + %s" % (CONTROL_KINDS, FEEDBACK)])
# ⚠ The twenty-fourth kind of layer: an ornament played over a control.  A sign-up button carries
# a tapping hand: right after the control stands `<span aria-hidden="true">`, absolute and 0px
# high, holding a click-through box that overflows it across the button's label, and in that two
# empty rings and the hand's PNG.  `bg all` or `bg div` made the box a black rectangle over the
# words, and the hand itself stood on `ui: image-ground`'s grey square.  Not the feedback layer,
# whose content is empty boxes: this one holds a picture.  The page says it is an ornament
# (`aria-hidden`), and the next sibling of a control is where such a thing is laid.  A `span` only
# — a menu or a tooltip panel written after its button is a `div` or a `ul` and needs its ground —
# and what goes is the boxes in it and the picture's grey.  An icon written straight into such a
# span keeps its grey, there being no box around it.
ORNAMENT = ':is(%s) + span[aria-hidden="true"]%s' % (
    ", ".join(BUTTONS + BUTTON_INPUTS + LINK_BUTTONS), NEVER)
ORNAMENT_SEL = ",\n".join(["%s %s%s" % (ORNAMENT, IS_SHELL_BOX, NOT_MARK_OR_SAMPLE),
                           "%s %s img" % (ORNAMENT, IS_SHELL_BOX)])
# ⚠ The twenty-first kind of layer: a drop zone's frame.  A window that takes files draws its
# "drop here" cue the way a control draws its press cue, one level further down: one box laid
# across the whole window, `position: absolute; inset: 0; z-index: 10`, click-through, appended
# LAST, holding a dashed outline and a ring — each an absolutely-positioned box at `opacity: 0`,
# the ring holding a glow that is one more empty box.
#
#     div.window                              the dialog's window, 671x576
#       … the search field, the tabs, the list, the key hints
#       div.absolute.inset-0.z-10             the drop zone, 671x576
#         div.opacity-0                       the outline, empty
#         div.opacity-0                       the ring
#           div.opacity-0                     the glow, empty
#
# The boxes inside are invisible whatever we paint them, `opacity` being the page's; the frame
# holding them is not, and `bg div` alone made it an opaque sheet over the window — a chat app's
# upload dialog came out as an empty black panel inside its own yellow border.  Not `:empty`, and
# not the feedback layer, whose content is empty boxes ONE level down and whose scope is a control.
# The premise is that one again with the emptiness two levels down: a box whose children are boxes
# and whose grandchildren are all empty boxes has nothing of its own to make legible.  The scope is
# what the frame's position in the DOM says — it FOLLOWS a sibling, which is where a layer laid
# over content is written (appended, never prepended), so a box of empty structure standing alone
# keeps its ground, as the feedback layer's same shape away from a control does.  A value bar is
# not an empty box but its reading, so a track holding its fill is not matched.  Cost: a box after
# content whose children hold nothing shows its ancestor's black instead of its own, which is the
# same black.  Limit: a child holding text beside an empty box cannot be told from a child
# holding only the box, `:has()` refusing to nest — that box goes transparent too, its words
# keeping their ink on the black behind it.
#
# ⚠ RESTYLE COST: the grandchild tests look two steps down, so every ancestor `div` of every
# inserted element was an anchor — 55 ms typically, 143 ms in a player, for each element a page
# appended.  Nothing one step deep says "drop zone", so the subject carries a key: the frame
# is laid across its window, and a site built from utility classes says so in the class —
# `inset-0`, the met case being `div.absolute.inset-0.z-10`.  Such a site is also the only place
# the class can be read from; a drop zone positioned by a stylesheet of its own is not reached.
DROP_ZONE_KEY = '[class*="inset-0" i]'
DROP_ZONE = "div%s%s%s:not(:has(> :not(%s))):not(:has(> * > :not(%s))):has(> * > %s)" % (
    DROP_ZONE_KEY, SURFACE, NOT_CONTROLS, IS_SHELL_BOX, EMPTY_BOX, EMPTY_BOX)
DROP_ZONE_SEL = "* ~ " + DROP_ZONE
# ⚠ The twenty-second kind of layer: a mount point on the page.  The notification host the
# `:empty` sweep was first written for — one box pinned over the whole viewport, `position:
# fixed; inset: 0; z-index: 1060; pointer-events: none`, waiting for a toast — stopped being
# empty: the site now keeps a second mount inside it, an empty box 0px high that a call banner is
# teleported into.
#
#     body
#       div#app                                the page
#       div.toasts-host                        fixed, the whole viewport, click-through
#         div.vue-portal-target                empty, 0px high
#
# One empty child is enough to take the host out of the sweep, and `bg all`, `bg div` or `bg
# blocks` alone made it the opaque sheet over the entire site again: every pixel black, in any
# state, signed in or not.  The feedback layer's content test is the right one — a box whose
# whole content is empty boxes has nothing of its own to make legible — and the scope is where a
# mount point is written: a direct child of `<body>`, beside the application's root.  A box of
# the page's own content there holds headings, text or pictures and is not matched; a tooltip
# appended to `<body>` holds its words in a box that is not empty.  Cost: a body-level box
# holding only a text node and an empty box (`:has()` cannot see the text) shows the page's
# black instead of its own, which is the same black unless it is laid over something.
MOUNT_POINT_SEL = "body > div%s%s:not(:has(> :not(%s))):has(> %s)" % (
    SURFACE, NOT_CONTROLS, EMPTY_BOX, EMPTY_BOX)
# ⚠ The twenty-third kind of layer: the track a collapsible panel is placed by.  A messages
# widget docked in the corner of a window is one box, shut down to its 56px header and growing
# upwards when opened — and so that it can grow, it stands in a frame as tall as the window:
#
#     div.chat-widget-wrapper                  fixed, 376x633, z-index 100, click-through, flex
#       div.chat-widget                        the panel, 376x56 at the bottom while shut
#         div[role=button][aria-expanded]      its header, the control that opens it
#         div.…__body                          display: none while shut
#
# The frame is transparent and click-through so the page shows above the header; `bg all`, `bg
# div` or `bg blocks` alone made it a black box over the right half of the page, from the top of
# the window to the panel.  It is the sticky bar's track without the `<aside>`: a box whose whole
# content is ONE box is the frame that box is placed by.  That alone is every layout wrapper there
# is, a fixed header's among them, so the panel has to say what it is: its FIRST child is a control
# carrying `aria-expanded`, the markup's own word for "this box opens and shuts".  The panel keeps
# its ground; only the frame is cleared.  Cost: the wrapper of an accordion item, or of a bar that
# starts with its menu button, shows the page through its own padding.
PANEL_TRACK_SEL = ('div%s%s:has(> div:only-child > :is(button, [role="button"])[aria-expanded]'
                   ':first-child)' % (SURFACE, NOT_CONTROLS))
# ⚠ The seventeenth kind of layer: a web component's HOST.  A design system built on custom
# elements draws every component inside its shadow root — the dialog window, the scrim, the menu
# panel, the button face — and leaves the host in the light DOM as a bare box the page positions.
# Pharos, the design system of a large scholarly archive, is the case met, and its hosts are the
# worst shape this file knows: a modal host is `position: fixed`, the whole viewport, z-index
# 9000 and `pointer-events: none` from page load, shut, waiting for the dialog its shadow root
# will draw; a dropdown-menu host is `fixed` at the top-left corner, 173x252, holding its items at
# `visibility: hidden` until it opens.  Three modal hosts on one article page, and `bg all` at
# (1,0,0) — custom elements are none of the element groups, so the blanket alone — made each an
# opaque sheet: the page rendered black but for the cookie banner, which sits above z-index 9000,
# and with those gone the closed menus were still a black block over the logo.  Every handle
# walked past them: not `:empty` (each holds its slotted content), not a name (`*-pharos-modal`
# is a TAG, and CSS cannot match a substring of a tag name), not the dialog shell (the
# `role=dialog` is inside the shadow root), and click-through, so no hit test sees them.  What the
# light DOM does say is the marker the library writes on every host it defines,
# `data-pharos-component`, so it is NAMED, on the terms `vjs-` and `.pswp` are — a library, never
# a site — and it is every host rather than the modal and the menu alone, because the argument is
# the library's, not the component's: a host's own ground is never part of the design, the shadow
# root paints whatever the component looks like, and the host is the one box no rule inside the
# shadow can be seen through if we paint it.  Unpainting one costs nothing wherever the blankets
# have run, its ancestors being black already; the slotted children keep their grounds and are
# painted as everywhere else.
COMPONENT_HOSTS = ["[data-pharos-component]"]
COMPONENT_HOST_SEL = ",\n".join("%s%s" % (host, SURFACE) for host in COMPONENT_HOSTS)
CODE_TAGS = ["pre", "code", "kbd", "samp", "tt"]
# These sit on the id ladder too, and have to: they carry a colour, so they compete with the
# `fg all` blanket at (1,0,0), and the descendant form competes with `fg text` at (1,0,1) —
# hence the doubled guard there rather than relying on which style happens to be injected last.
CODE_SELF = ", ".join(t + NEVER for t in CODE_TAGS)
CODE_KIDS = ", ".join(t + NEVER + " " + NEVER for t in ("pre", "code"))
# The ink halves stop at a colour sample; the face does not.  Hence two rules where there was
# one: a sample inside <pre> keeps its own colours and still gets the monospace face.
CODE_SELF_INK = ", ".join(t + PAINT for t in CODE_TAGS)
CODE_KIDS_INK = ", ".join(t + NEVER + " " + PAINT for t in ("pre", "code"))
# The element side of the same failure, and the one place a name list is still the only handle.
# Video.js declares `.video-js .vjs-play-progress, .video-js .vjs-volume-level { font-family:
# VideoJS }` on the ELEMENT and draws the round scrubber and volume knobs in its ::before, which
# inherits — so forcing Arial on the element hands the pseudo Arial too and both knobs come out as
# hex boxes.  Dropping the pseudo form cannot help here and nothing structural can: which element
# carries a webfont is a fact about the page's stylesheet, and CSS cannot ask.  `vjs-` earns a line
# on the same terms as `.fa`, `octicon` and `bi-` in ICONS — it names a library, not a site, and it
# is one of the two players most of the web embeds.  It is kept out of ICONS proper because that
# list also drives the `:empty` background sweeps and `ui: full-width`, where exempting every
# element of a player would have consequences worth arguing about; here the whole cost of a wrong
# guess is that an element keeps the font the page chose.
FONT_HOSTS = ['[class*="vjs-" i]']
NOT_FONT_HOSTS = ":not(%s)" % ", ".join(FONT_HOSTS)
# ⚠ The blanket stops at the element: it must never reach ::before/::after.  Work out what the
# pseudo form could ever DO and it comes out a pure loss.  `font-family` inherits, and a pseudo
# inherits from its originating element, so wherever the page declares no font on the pseudo it
# already gets whatever we gave the element — Arial when the element is prose, the icon face when
# the element is exempt (`*:not(ICONS)::before` skips an exempt element's pseudo too).  The rule
# therefore changes exactly one thing: it overrides a font the page put ON the pseudo itself.  And
# setting a font on a pseudo is one idiom and one only — an icon font, whose glyph lives in the
# Private Use Area and exists in no other face.  Forced to Arial the codepoint maps nowhere and
# Gecko draws the .notdef hex box: a video player's transport bar came out as five little boxes
# reading `E605`, `E60B`, `E606`, `E603`, `E601` where play, mute, quality, picture-in-picture and
# fullscreen should be.  Nothing in ICONS could have caught them — the glyph is drawn on the
# ::before of the control itself and the class names say `vjs-play-control`, `vjs-mute-control`,
# nothing about icons — and no name list ever will, since which element carries an icon font is a
# fact about the page's stylesheet, not about its markup.  Dropping the pseudo form fixes every
# such site at once and costs nothing anywhere, which is why there is no :not() list here.
SANS_SERIF = (
    "/* the installed faces again, with a content area one line tall: at `line-height: 1em` the\n"
    "   ground of a wrapped inline box would otherwise cover the feet of the line above */\n"
    + FACES + "\n"
    + rule("*%s%s%s" % (NOT_ICONS, NOT_FONT_HOSTS, NOT_TRANSCRIPTION), SANS)
    + "\n/* Code keeps a monospace face and a colour that is not body-yellow. #sk-never is an id\n"
      "   that matches nothing; it exists purely to put these rules on the same specificity\n"
      "   ladder as the bg/fg blankets, which would otherwise repaint the code yellow. */\n"
    + rule(CODE_SELF, MONO)
    + "\n"
    + rule(CODE_SELF_INK, "color: %s" % CODE_GREY)
    + "\n"
    + rule(CODE_KIDS, MONO)
    + "\n"
    + rule(CODE_KIDS_INK, "color: inherit")
)

styles = [
    # --- background: black, global with exceptions -------------------------
    # Note `guarded(ALL)` and not `blanket()`: the background blanket deliberately does NOT reach
    # ::before/::after. A pseudo-element with `content` is decoration — very often a transparent
    # absolutely-positioned overlay for a hover shade — and giving it a background paints an
    # opaque sheet over whatever it covers. That is what blanked the product tiles in alza.cz's
    # carousel: image, stars, name and price vanished under the tile's own ::before, while the
    # discount badge (z-index 1) and the button outside the tile box survived.
    #
    # Colour is different: `fg all` keeps the pseudo-elements, because text drawn in a pseudo has
    # to be yellow like any other text. Painting a pseudo can only hide; colouring one cannot.
    #
    # ⚠ And it must not paint a frame. An <iframe> is a WINDOW, not a surface: what you see through
    # it is the embedded document, and the element's own background shows only through the parts
    # that document leaves transparent. So painting it is either invisible or catastrophic, never
    # useful. Invisible, because a page that paints its own ground covers ours — and we cannot
    # restyle a cross-origin document anyway, while a same-origin one gets our sheets injected into
    # the frame itself, where `bg ground` blackens its html/body directly. Catastrophic, because
    # the transparent frame is an idiom: a payment SDK parks a full-viewport `allowtransparency`
    # frame in the DOM at `z-index: 2147483647` waiting for a card challenge that may never come,
    # and an extension hangs its own UI in one the same way. Black, that frame is an opaque sheet
    # over the entire viewport at the maximum z-index — nothing can be above it, and the page
    # renders 100 % `#000`. It is the empty-pinned-layer failure again, but `ui: overlays` cannot
    # reach it: its `:empty` sweep excludes media precisely because an iframe is always `:empty`.
    # The repair is a rule rather than a `:not()` on the blanket, and that is load-bearing — a type
    # selector inside `:not()` costs (0,0,1) and would lift `bg all` from (1,0,0) to (1,0,1), where
    # it would tie with `ui: image-ground` and the grey behind every transparent PNG would come or
    # go with the injection order — the same tie that keeps `object` and `embed` out of FRAMES.
    style("bg all",
          rule(guarded(ALL, SURFACE), BG)
          + "\n/* a frame is a window onto another document; painting it can only board it up */\n"
          + rule(guarded(FRAMES, per_line=3), "background-color: transparent")
          + "\n/* ⚠ ...and so is a drawing surface, onto whatever it does not draw. A <canvas> is\n"
            "   transparent everywhere its script has drawn nothing and an <svg> everywhere its\n"
            "   shapes are not; the element's own ground is never the drawing, it is what shows\n"
            "   through it. A mapping site is where that boards the picture up: the tiles are\n"
            "   <img>s absolutely positioned inside zero-sized boxes, and laid across them at the\n"
            "   full size of the viewport are a <canvas> of labels and a <svg> of outlines. Only\n"
            "   `bg all` reaches either — neither is a div, a block or text — and painted, each\n"
            "   alone is an opaque sheet over every tile. Transparent rather than the image grey:\n"
            "   the grey is there so a picture's ink is legible whichever way it runs, and a\n"
            "   surface that draws nothing is meant to be seen through. It costs nothing wherever\n"
            "   the blankets have run, an unpainted box showing its ancestor's black. */\n"
          + rule(guarded(DRAWINGS, per_line=3), "background-color: transparent"),
          [CLAUDE, OWNCLOUD]),
    # The table rule lives HERE, not in ui: strip-backdrops, and that placement is the point.
    # A background image on a table cell or row is a tiled gradient strip in every case I have met
    # — vBulletin paints every .thead/.tcat/.tfoot bar that way, which is where mobileread.com's
    # light-blue bars and the white strips under yellow text came from — and colour paints behind
    # an image, so `bg blocks` was leaving its own work half done. Putting it in strip-backdrops
    # first was a mistake: that style ships enabled but the sync preserves each profile's own
    # on/off state, so on a profile where it had been switched off the fix could never run.
    style("bg blocks",
          rule(guarded(BLOCKS, SURFACE), BG)
          + "\n"
          + rule(guarded(["table", "thead", "tbody", "tfoot", "tr", "td", "th"], SURFACE, per_line=4),
                 "background-image: none")),
    style("bg div", rule(guarded(DIV, SURFACE), BG), [CLAUDE]),
    # The page ground also drops its background *image*. background-color paints behind an image,
    # never over it, so a body wallpaper keeps showing through wherever the content wrapper does
    # not cover it — the light bands down both margins on forum.mobilism.org are a
    # `linear-gradient(#ccc, #e8e8e8)` on <body>. Safe to generalise, unlike the same fix
    # elsewhere: a background image on <html> or <body> is page decoration by definition, and it
    # is precisely the thing a black ground is meant to replace.
    style("bg ground", rule(guarded(GROUND, SURFACE), BG, "background-image: none"), [CLAUDE]),
    style("bg text", rule(guarded(TEXT, SURFACE), BG)),

    # --- colour: yellow, global with exceptions ----------------------------
    # ⚠ The old Stylish export excluded a sports federation's site from the five ink styles and
    # from nothing else, and the shipped seed carried that over. The bg blankets kept painting
    # every card there black at (1,0,0) while the site's own #2c2c2c ink stayed put — black on
    # black, on every page of it: profile cards, the results board, the schedule. An ink
    # exclusion without its ground exclusion is never what the reader wants; the glob is withdrawn
    # and the sync takes it out of every profile it seeded it into.
    style("fg all", rule(blanket(PAINT), FG), [CLAUDE], withdrawn=[SUMO]),
    style("fg blocks", rule(guarded(BLOCKS, PAINT), FG), [CLAUDE], withdrawn=[SUMO]),
    style("fg div", rule(guarded(DIV, PAINT), FG), [CLAUDE], withdrawn=[SUMO]),
    style("fg ground", rule(guarded(GROUND, PAINT), FG), withdrawn=[SUMO]),
    style("fg text", rule(guarded(TEXT, PAINT), FG), withdrawn=[SUMO]),

    # --- typography --------------------------------------------------------
    style("line-height", LINE_HEIGHT),
    style("sans-serif", SANS_SERIF),
    # A transcription's lines are laid against the scan, and `start` is the right edge in an RTL
    # book: forcing `left` there moves every line off the words it transcribes.
    # The words on a corner ribbon are centred on the visible middle of a strip twice the width
    # of its clip; `left` puts them on the end that is cut off.
    style("text-align", rule(guarded(TEXT, NOT_TRANSCRIPTION + NOT_RIBBON, per_line=4),
                             "text-align: left")),

    # --- UI affordances ----------------------------------------------------
    # Every frame, rule and divider on the page becomes yellow. border-color on an element whose
    # border-style is none paints nothing, so this is inert everywhere a border was not already
    # drawn -- it recolours, it does not add.
    style("ui: borders",
          rule(blanket(NEVER + NOT_TRIANGLES),
               "border-color: %s" % YELLOW,
               "outline-color: %s" % YELLOW,
               "column-rule-color: %s" % YELLOW,
               "caret-color: %s" % YELLOW)
          + "\n"
          + rule("hr" + NEVER,
                 "border-color: %s" % YELLOW,
                 "background-color: %s" % YELLOW,
                 "color: %s" % YELLOW)),

    # `outline` rather than `border`: an outline is drawn outside the layout box, so a visible
    # edge on every control costs no reflow and cannot shift a single pixel of the page.
    style("ui: controls",
          "/* buttons and selects: black ground, yellow trace, pill */\n"
          # input[type=submit|button|reset] are buttons too. Leaving them out is what left the
          # Search button unpainted on forum.mobilism.org.
          + rule(guarded(BUTTONS + BUTTON_INPUTS, per_line=2),
                 "background-color: #000000",
                 "color: %s" % YELLOW,
                 "outline: 1px solid %s" % YELLOW,
                 "outline-offset: -1px")
          + "\n/* ⚠ The pill is chrome, and only a chrome-sized control should wear it. A 624x351\n"
            "   `<div role=\"button\">` wrapping a <video> is a control by ARIA and a picture by\n"
            "   every other measure, and 999px turns it into an ellipse — the poster is clipped to\n"
            "   an oval and the <video> inherits the radius with it, so the whole player goes.\n"
            "   Spared by the same two tests the background image is spared by:\n"
            "   a name that says picture, or a media child. The void input forms cannot hold a\n"
            "   child at all, so they keep the pill unconditionally. */\n"
          + rule(wrap([b + NEVER + NOT_ART + NOT_MEDIA_HOST + NOT_CONTROL_HOST for b in BUTTONS]
                      + [b + NEVER for b in BUTTON_INPUTS], 1),
                 "border-radius: 999px")
          + "\n/* A control's background image is a gloss gradient, and colour paints behind an\n"
            "   image rather than over it, so without this the button stays white — that is what\n"
            "   left the Search button light on forum.mobilism.org even once it was targeted.\n"
            "   EXCEPT when the control is blank, and then the image is the only label it has:\n"
            "   reCAPTCHA's reload, audio and info controls are 48x48 <button>s carrying\n"
            "   `background: url(refresh_2x.png)` and nothing at all inside, so stripping it left\n"
            "   three blank rings and no way to ask for a new challenge. An icon drawn as an\n"
            "   inline <svg> child never enters into it: a child makes the button non-blank.\n"
            "   ⚠ Blank, not `:empty` — see ICON_CTRL. One space is content to Level 3, and a\n"
            "   webmail skin writes every icon button as `<a class=\"button reply\"> </a>`. And\n"
            "   the one button in that row that holds a real WORD, pushed out of its own box with\n"
            "   `text-indent: -5000px` — a property, so no selector can see it — is reached by\n"
            "   the company it keeps: a control beside a blank control is an icon button too.\n"
            "   EXCEPT, again, when the class says the background is a picture: a player's poster\n"
            "   frame is exactly that — a background image on a <button> that is not empty,\n"
            "   because it holds the play arrow. `:empty` cannot see it; the name can.\n"
            "   EXCEPT, a third time, when the control HOLDS a control. A broadcaster hangs\n"
            "   `role=\"button\"` on the 1400x788 box carrying the poster, with the real <button>\n"
            "   for the play arrow two levels inside it — and there the name says nothing at all,\n"
            "   the class being a CSS-in-JS hash. A control never nests a control, so a role that\n"
            "   wraps one is on a surface and the thing inside is the control. */\n"
          + rule(wrap([b + NEVER + NOT_ICON_CTRL + NOT_ART + NOT_CONTROL_HOST for b in BUTTONS], 1),
                 "background-image: none")
          + "\n/* the button-shaped inputs are void elements, so `:empty` is always true of them\n"
            "   and can say nothing; their label is the `value`, never a picture */\n"
          + rule(guarded(BUTTON_INPUTS, per_line=2), "background-image: none")
          + "\n/* And such an icon is drawn on transparency — reCAPTCHA's is pure #000 — so on a\n"
            "   black button it would be exactly as gone as when we were erasing it. Same answer\n"
            "   as `ui: image-ground`, and the same mid grey, for the same reason: it is the one\n"
            "   value where neither dark nor light ink can disappear. Elements whose class says\n"
            "   `icon` are left out, because those draw the glyph with `color`, already yellow. */\n"
          + rule(wrap([b + NEVER + ICON_CTRL + NOT_ICONS for b in BUTTONS], 1),
                 "background-color: #808080")
          + "\n/* the same treatment for links that act as buttons */\n"
          + rule(guarded(LINK_BUTTONS, NEVER + NEVER, per_line=1),
                 "background-color: #000000",
                 "color: %s" % YELLOW,
                 "outline: 1px solid %s" % YELLOW,
                 "outline-offset: -1px",
                 "border-radius: 999px")
          + "\n/* ⚠ ...and the image and the padding are split out of that blanket, because this is\n"
            "   the rule that actually erased the webmail's toolbar. `class=\"button checkmail\"`\n"
            "   matches `a[class*=\"button\" i]`, so the link-button blanket reached all twenty\n"
            "   icon buttons at (2,1,1) — above anything the BUTTONS rules above could say — and\n"
            "   it carried no carve-out at all. Both declarations are written for a label made of\n"
            "   TEXT: the strip is there because a gloss gradient would paint over our black, and\n"
            "   the padding so the pill's rounded ends do not sit against the words. A control\n"
            "   whose label is its picture needs neither, and the padding actively hurts — a 42x32\n"
            "   sprite button grows to 53x38 with the glyph left in the top-left corner of it. */\n"
          + rule(wrap([l + NEVER + NEVER + NOT_ICON_CTRL for l in LINK_BUTTONS], 1),
                 "background-image: none",
                 "padding: 0.25em 0.9em")
          + "\n/* ...and a blank one takes the same legible grey an empty control does, for the\n"
            "   same reason: a sprite is drawn on transparency and may be dark ink. */\n"
          + rule(wrap([l + NEVER + NEVER + ICON_CTRL + NOT_ICONS for l in LINK_BUTTONS], 1),
                 "background-color: #808080")
          + "\n/* single-line text entry: a yellow pill, traced rather than filled. The outline\n"
            "   follows border-radius, and being an outline it adds no layout of its own — only\n"
            "   the padding does, which the rounded ends need so text is not clipped. */\n"
          + rule("input%s:is(%s)" % (NEVER, TEXT_INPUTS),
                 "background-color: #000000",
                 "background-image: none",
                 "color: %s" % YELLOW,
                 "caret-color: %s" % YELLOW,
                 "border: none",
                 "border-radius: 999px",
                 "outline: 1px solid %s" % YELLOW,
                 "outline-offset: -1px")
          + "\n/* ⚠ and the padding ONLY where the field has nothing else in it. A site that pads a\n"
            "   field generously is usually making room for a leading icon, and overriding that\n"
            "   with a smaller value walks the text straight underneath it: Piano pads its login\n"
            "   field for the envelope, we cut it to 0.7em, and the first characters of what you\n"
            "   type disappear behind the glyph. CSS cannot say \"at least this much\" — padding\n"
            "   has no access to its own current value — so the only safe move is not to touch a\n"
            "   field that has an adornment to make room for.\n"
            "   The test is on the PARENT's children rather than on the input's later siblings,\n"
            "   which catches a leading icon written before the input as well as after it. Being\n"
            "   greedy costs nothing here, unlike everywhere else in this file: over-matching only\n"
            "   means a field keeps the padding the site chose, which is by definition what the\n"
            "   site wanted.\n"
            "   ⚠ And the adornment is not always a span or an icon element: a search box's\n"
            "   magnifier is as often a <button> laid over the start of the field — the submit\n"
            "   button — and a list of icon tags missed it, so the pad was cut and the first\n"
            "   letters typed went under the glass. So the question is no longer WHAT stands\n"
            "   beside the field but WHETHER anything does: a parent rendering two children is a\n"
            "   parent with something next to the input. Hidden inputs, scripts and the like draw\n"
            "   nothing and are not counted — a form carries a row of hidden inputs before every\n"
            "   search box. `> A ~ B`, both non-rendering-excluded, says \"two such children\"\n"
            "   whatever their order, and stays in one :has() (no nesting). */\n"
          + rule("*:not(:has(> :not(%s) ~ :not(%s)))%s > input%s:is(%s)"
                 % (NO_BOX, NO_BOX, NEVER, NEVER, TEXT_INPUTS),
                 "padding-left: 0.7em",
                 "padding-right: 0.7em")
          + "\n"
          + rule("input%s::placeholder" % NEVER, "color: %s" % DIM_YELLOW)
          + "\n/* a textarea is not a pill — it keeps the traced-box treatment */\n"
          + rule("textarea" + NEVER,
                 "background-color: #000000",
                 "background-image: none",
                 "color: %s" % YELLOW,
                 "caret-color: %s" % YELLOW,
                 "outline: 1px solid %s" % YELLOW,
                 "outline-offset: -1px")
          + "\n"
          + rule("textarea%s::placeholder" % NEVER, "color: %s" % DIM_YELLOW)
          + "\n/* ⚠ a rich-text field is NOT painted: its placeholder is often a span laid UNDER it\n"
            "   (written before, the editor positioned over it), and a black editor, or a black\n"
            "   empty paragraph in it, covers the hint. Its ancestors are black already, so\n"
            "   transparent costs nothing anywhere else. Nor traced: the editable box is usually\n"
            "   one line of text high inside the page's own field, so a trace on it hugs the\n"
            "   letters. The field is the page's box around it — ui: borders recolours its\n"
            "   border, and a field drawn by a ground alone is named on its site. See EDITABLE. */\n"
          + rule(EDITABLE + NEVER,
                 "background-color: transparent",
                 "background-image: none",
                 "caret-color: %s" % YELLOW)
          + "\n"
          + rule(EDITABLE_INSIDE_SEL, "background-color: transparent")
          + "\n"
          + rule('input%s:is([type=checkbox], [type=radio])' % NEVER,
                 "accent-color: %s" % YELLOW)
          + "\n"
          + rule(wrap(["button%s:hover" % NEVER, '[role="button"]%s:hover' % NEVER,
                       'input%s:is([type=submit], [type=button]):hover' % NEVER]
                      + [b + NEVER + NEVER + ":hover" for b in LINK_BUTTONS], 1),
                 "background-color: %s" % YELLOW,
                 "color: #000000")
          + "\n/* ⚠ The filled part of a value bar, which is empty because its content is its\n"
            "   geometry — see VALUE_BARS. Left alone it is swept transparent by `ui: overlays`\n"
            "   and sits on a track `bg all` painted black, so the number it carries is simply\n"
            "   gone: a volume slider opened as a black rectangle. Only the level is coloured;\n"
            "   the track stays black, and yellow on black is the boundary back. */\n"
          + rule(wrap([VALUE_BAR_SELF + NOT_VALUE_BAR_SECONDARY,
                       VALUE_BAR_KID + NOT_VALUE_BAR_SECONDARY], 1),
                 "background-color: %s" % YELLOW)
          + "\n/* The bar's other empty parts — buffered, hovered, a live buffer, a hit strip — are\n"
            "   not the reading, and yellow on any of them reads as played: cleared instead. */\n"
          + rule(wrap([VALUE_BAR_SELF + IS_VALUE_BAR_SECONDARY,
                       VALUE_BAR_KID + IS_VALUE_BAR_SECONDARY], 1),
                 "background-color: transparent")),

    # Artwork drawn on transparency expects a page of some colour; on our black ground whichever
    # ink it uses can vanish. A ground behind the replaced element restores it, and costs nothing
    # behind an opaque photo, which covers it completely.
    #
    # The ground is mid grey, NOT white. White fixes dark ink and destroys light ink — a white
    # icon on a white square is exactly as invisible as a black one on black, which is what
    # happened to the nav icons on forum.mobilism.org. #808080 is the one value where neither can
    # disappear: roughly 5:1 against black ink and 4:1 against white.
    #
    # Inline <svg> is deliberately absent: it follows currentColor and is already yellow, so a
    # grey box behind every icon would be pure noise.
    # ⚠ `filter: none` belongs to the same promise, and without it the grey is worse than
    # nothing.  `filter: brightness(0) invert(1)` is THE idiom for "make this icon white", and a
    # filter is applied to the element's own background as well as to its picture: brightness(0)
    # takes our grey to black, invert(1) takes it to white, and glyph and ground come out the
    # same colour.  What you see is a solid white square where the icon was — measured at
    # rgb(255,255,255), measured on a download button's icon.  CSS cannot select on a computed
    # filter, so
    # the answer is to make the ground's contract unconditional: every image sits on mid grey and
    # shows its own ink.  The cost is a page's own blur-up placeholders and drop-shadows, which
    # is cosmetic, against an icon that is simply gone, which is not.
    style("ui: image-ground",
          rule(guarded(["img", "picture", "object", "embed"], per_line=2),
               "background-color: #808080",
               "filter: none")
          + "\n/* ⚠ A decorative picture laid behind the boxes beside it is a backdrop, not a picture\n"
            "   to make legible. A sign-in panel draws its scenery as a transparent PNG, absolute\n"
            "   across the whole panel, written first, with the heading and the buttons after it:\n"
            "   the grey meant for the picture's own ink became a mid-grey sheet over the column.\n"
            "   The page says both halves itself: aria-hidden — a reader loses nothing by not\n"
            "   perceiving it — and blocks for siblings, which a backdrop has and an icon beside\n"
            "   its label (a span, a text node) never does. Transparent, it shows the black of\n"
            "   the box it lies in, which is what the site's own dark theme puts there. */\n"
          + rule(BACKDROP_IMG_SEL, "background-color: transparent")
          + "\n/* A wordmark drawn as inline SVG is a picture as an <img> one is, and as likely to\n"
            "   be dark: a bookshop's logo fills its letters with a hard-coded #212325, visible\n"
            "   only while its header stayed white. `svg` is otherwise an icon here, drawn in the\n"
            "   ink around it, so only one the page names a logo gets the ground — and not one\n"
            "   whose own class says icon: GitHub's mark is an octicon in its link's ink. */\n"
          + rule(wrap(['[class*="logo" i] > svg:not([class*="icon" i])' + NEVER,
                       'svg[class*="logo" i]:not([class*="icon" i])' + NEVER], 1),
                 "background-color: #808080",
                 "filter: none")
          + "\n/* An empty link is the other half of `an empty control's picture is its label`.\n"
            "   A wordmark drawn as an empty <a> with the PNG as its background, under a\n"
            "   CSS-in-JS hash for a class, gives ART no word to match at all: the name\n"
            "   heuristic has run out. Being empty and interactive is the whole tell.\n"
            "   And the grey has to come with it: that wordmark is dark navy, so handing the\n"
            "   picture back on black would leave it just as invisible. An empty link that has no\n"
            "   picture cannot show a grey box either — with no content it has no width to fill,\n"
            "   unless the page sized it, and a page only sizes an empty link to hold a picture. */\n"
          + rule(wrap([l + NEVER + ":empty" + NOT_ICONS for l in LINKS], 1),
                 "background-color: #808080")
          + "\n/* ⚠ And the picture has to be somewhere we can still see it. A card that stacks its\n"
            "   cover behind the layer over it — `position: relative; z-index: -1`, an everyday\n"
            "   idiom — is drawn at step 2 of its nearest ancestor stacking context, which is\n"
            "   <html> unless something between is positioned with a z-index of its own. The\n"
            "   grounds of ordinary blocks are drawn at step 3, above that: so every box we paint\n"
            "   between the picture and the root buries it, and <body> alone is enough. A\n"
            "   bookshop's search grid lost every cover to this and kept the text around them.\n"
            "   Isolating the PARENT is the whole repair, and the choice of element is the\n"
            "   argument: raising the picture's own z-index would lift a full-bleed backdrop over\n"
            "   the text it belongs behind, where a stacking context around its card traps it\n"
            "   there — above that card's ground, still below its siblings, and out of reach of\n"
            "   every ancestor. `isolation` rather than a z-index because it makes the context\n"
            "   without becoming a containing block for anything positioned inside it.\n"
            "   A stacking context paints above every float, though, and a block beside a float\n"
            "   runs under it — so a line of text with an icon in it, isolated and black, buried\n"
            "   a floated column of Download buttons. Only a block surface, or an <img> that is\n"
            "   its box's only element, isolates; never a <p>. */\n"
          + rule(ISOLATE_SEL, "isolation: isolate")),

    # background-color cannot remove a background *image*, so decorative gradients and banner
    # textures survive the blanket and keep painting pale bars across otherwise-black pages.
    #
    # The `:empty` restriction is what makes this safe enough to ship on. Unrestricted it erased
    # the jisho.org logo (`h1.logo a { background: url(…) }` behind hidden text) and every product
    # thumbnail in alza.cz's carousels; both are now provably spared — the logo because its <a>
    # holds text, the thumbnails because they are <img> and media is excluded — and the behavioural
    # test asserts each of them while this style is active.
    #
    # What it still cannot survive is content that genuinely IS an empty element with only a
    # background: alza.cz's rating histogram bars are empty 150x10 divs whose whole content is
    # `linear-gradient(270deg, #3cb2f5, #0094e7)`. Nothing distinguishes that from a decorative
    # strip, so alza.cz is seeded as an exclusion rather than pretending a cleverer selector
    # exists. That is also the answer to "shouldn't the site rule override the global one": Stylus
    # has no scope precedence — one author-origin cascade, specificity then injection order — and
    # `background-image: none` cannot be undone anyway, since `revert` lands on the UA value, which
    # is also none. "Global except here" is spelled with an exclusion.
    #
    # Earlier history, for the record: restricted to `:empty`, an unrestricted ancestor rule
    # also took pseudo-element overlays before `bg all` stopped painting those.
    # Controls are excluded here as well as in `ui: controls`, and the second exclusion is not
    # redundant: this style sweeps `:empty` elements, and an icon button is empty by definition,
    # so on its own it would go on erasing reCAPTCHA's reload and audio controls no matter what
    # `ui: controls` had decided. Which style is switched on is a per-profile matter, so the
    # carve-out has to hold in both.
    style("ui: strip-backdrops",
          rule("*:empty%s%s%s%s%s%s" % (SURFACE, NOT_ICONS, NOT_MEDIA, NOT_CONTROLS,
                                        NOT_LINKS, NOT_ART),
               "background-image: none")
          ,
          [ALZA]),

    # Elements whose class says outright that they are a transparent layer over the page. Painting
    # one turns it into a sheet that hides everything beneath — the same failure as the ::before
    # overlays, and the reason a black bar appeared across the bottom of alza.cz.
    #
    # This is the ICONS heuristic applied again: match how the thing is named, not which site it
    # is on. The asymmetry justifies it — if the guess is wrong, a light scrim stays light, which
    # is cosmetic; if we paint one that should be transparent, page content disappears.
    #
    # A separate style rather than a :not() on the bg blankets, deliberately: adding a :not() there
    # would lift them from (1,0,0) to (1,1,0) and they would start outranking `ui: controls` at
    # (1,0,1). The doubled guard here puts this at (2,1,0), above every bg rule, and leaves the
    # ladder untouched.
    # `span[class*="ripple" i]` is the same thing wearing a component library's name. Material UI
    # ends every clickable with `<span class="MuiTouchRipple-root">` — absolutely positioned, inset
    # 0, pointer-events none, and the LAST child, so it paints over the item's own text and icon.
    # It blanked all 24 rows of alza.cz's category sidebar: `bg text` reaches it through `span` at
    # (1,0,1), `bg all` at (1,0,0), while `bg div` never did, which is what named it. Vuetify
    # (`v-ripple__container`) and Angular Material (`mat-ripple-element`) build theirs as spans too.
    # Kept to `span` on purpose: Material Components Web puts `mdc-ripple-upgraded` on the *button*,
    # which is a surface that should keep its ground, not a layer over one.
    # The third kind of layer carries no telltale class name and is found by structure instead: a
    # field's own floating label, absolutely positioned back across the input's text line. Painted
    # black it is a bar over the field, and the box swallows every keystroke in silence — you
    # type, and nothing appears. unherd.com's registration box is the case that named it, where
    # Piano draws `<p class=input-group><input><span class=placeholder><i class=icon-email>`.
    # Not one style's doing: `bg all` reaches that span at (1,0,0) and `bg text` at (1,0,1).
    #
    # Transparency is safe here in a way it is not elsewhere, and for a reason worth keeping hold
    # of: the control underneath is itself painted by `ui: controls`, so an unpainted label reveals
    # the field's own black, never the page behind it. The descendant term carries the leading
    # icon, which lives one level inside the label rather than beside it.
    style("ui: overlays",
          rule(guarded(['[class*="overlay" i]', '[class*="backdrop" i]', '[class*="scrim" i]',
                        'span[class*="ripple" i]'],
                       NEVER + NEVER, per_line=1),
               "background-color: transparent")
          + "\n/* a control's own floating label, and whatever it carries */\n"
          # A mask icon stands outside this: the glass a design system lays in its search field
          # is `input + span.…__icon`, empty, and so is one inside the label that follows a
          # menu's hidden checkbox. The one exception is the box that follows a radio or a
          # checkbox — there the same system's `span.…__icon` is the control's own face, a white
          # disc, and it is cleared as before.
          + rule("%s%s,\n%s *%s,\n:is(input[type=radio], input[type=checkbox])%s ~ :is(%s)%s"
                 % (ADORNMENT_SEL, NOT_MARK_OR_SAMPLE, ADORNMENT_SEL, SURFACE,
                    NEVER, ", ".join(ADORNMENTS), NEVER),
                 "background-color: transparent")
          + "\n/* ⚠ The fourth kind of layer, and the one that blanks a page outright: an EMPTY\n"
            "   element left pinned over the viewport. Two sites went completely black on this,\n"
            "   every pixel of them: a notification host (fixed, inset 0, z-index 1060,\n"
            "   pointer-events none, no children) waiting for a toast that never comes, and a\n"
            "   consent gate emptied on accept but never removed. Neither carries a word this\n"
            "   style could match, and `pointer-events:none` hides such a layer from\n"
            "   elementsFromPoint too, so they only surface in a paint diff.\n"
            "   `:empty` is the discriminator, and it is the same one the rest of the file\n"
            "   already trusts: an element with no content has nothing of its own to make\n"
            "   legible, so painting it can only ever produce a sheet.\n"
            "   Every exclusion is load-bearing. Controls: at (1,3,1) this would outrank the\n"
            "   #808080 ground `ui: controls` gives an empty icon button. Media: <img>, <iframe>\n"
            "   and <video> are :empty by definition and `ui: image-ground` must survive. Links:\n"
            "   an empty link is a picture, treated just above. <hr>: void, so always :empty, and\n"
            "   `ui: borders` fills it yellow to draw the line.\n"
            "   ⚠ And one exclusion was load-bearing the wrong way round: `[aria-hidden=\"true\"]`,\n"
            "   which ICONS carries because a decorative icon does. It is the page saying \"ignore\n"
            "   me\", never \"this box draws something\" — and a scrim says it too. A marketplace\n"
            "   parks one per slide-over drawer, shut: `<div aria-hidden=\"true\"></div>`, fixed,\n"
            "   inset 0, z-index 4000, click-through, fourteen of them in the DOM at once. Every\n"
            "   one was spared, and `bg all`, `bg div` or `bg blocks` — any of the three alone —\n"
            "   made it an opaque sheet at the top of the stack: the offer page measured 98 %%\n"
            "   black. Across four real pages the term spared nothing else that draws — a 1px\n"
            "   decorative rule, and boxes with no box at all. So it is out of THIS sweep, and\n"
            "   only this one: the cost is bounded by the page's own declaration, since whatever\n"
            "   an aria-hidden element was drawing, the page has already said a reader loses\n"
            "   nothing by not perceiving it. In `ui: strip-backdrops` it stays, because there\n"
            "   the sweep takes a background IMAGE, and an erased picture is content gone. */\n"
          + rule("*:empty%s%s%s%s%s:not(hr)" % (SURFACE, NOT_ICONS_DRAWN, NOT_MEDIA,
                                                NOT_CONTROLS, NOT_LINKS),
                 "background-color: transparent")
          + "\n/* ⚠ The fifth kind of layer, and the one the sweep above is built to miss: the\n"
            "   whole-card click target. One <a> laid across the tile at `position: absolute;\n"
            "   inset: 0; font-size: 0; color: transparent`, holding the accessible name and\n"
            "   nothing that draws. It is not :empty — that text node is the name — and links are\n"
            "   out of the sweep anyway, because an empty link is a wordmark. Painted, it boards\n"
            "   up the card: a bookshop's results kept a heart and a star rating and lost the\n"
            "   cover, the author, the title, the format and the price behind one black sheet.\n"
            "   The handle is that the link holds no picture of its own and lies beside one,\n"
            "   which is the card idiom everywhere it appears. Flat on both sides of the sibling\n"
            "   axis: the overlay is written before the content as often as after it, and `:has()`\n"
            "   may not be nested inside `:has()`.\n"
            "   ⚠ Doubled guard, because it has to hold HOVERED: a hover fill is a painter exactly\n"
            "   as `bg all` is, and `ui: links` fills a hovered link cyan at (1,2,1). A daily's\n"
            "   opener photo showed at rest and went to a cyan sheet — white, on a photo — the\n"
            "   moment the mouse crossed the click target laid over it. The two exclusions are\n"
            "   what the old single guard was losing to on purpose: an empty link is a wordmark\n"
            "   and keeps its grey, and a link that names itself a button keeps its pill. */\n"
          + "\n/* ⚠ ...or beside a picture CSS cannot see. A discussion site's feed lays the same\n"
            "   link across every post, and the preview is a web component: the thumbnail is a\n"
            "   background inside the embed's shadow root, out of reach of `:has()`, so the post\n"
            "   holds no picture in the light DOM at all. Whether the sheet was painted then turned\n"
            "   on the author: a default avatar is an <img> in the credit bar and the sibling test\n"
            "   found it, a custom one is an inline <svg> and it found nothing — every preview under\n"
            "   such an author was a black rectangle, and every text post lost its title and body.\n"
            "   A crosspost card's own stretched link has nothing but <div>s beside it. So the test\n"
            "   is BESIDE A PICTURE, OR AMONG BLOCKS: a link in a sentence has inline neighbours\n"
            "   and never a block, since a paragraph cannot hold one; a link with a div, a p or a\n"
            "   heading beside it is laid among the boxes of a card or of the page's chrome, and\n"
            "   there its ground is never its own to keep — transparent, it shows the ancestor's,\n"
            "   which got the same treatment it did. */\n"
          + "\n/* ⚠ ...or in no company at all. A search results page puts the stretched link alone in\n"
            "   a heading, alone in a wrapper, before the box holding the result: nothing is its\n"
            "   sibling, and every result was a black sheet. Its class says what it is, `absolute\n"
            "   inset-0`, the last arm here. */\n"
          + rule(CARD_LINK_SEL, "background-color: transparent")
          + "\n/* ...and hovered, the ink comes back with it. The fill also turns the link's text\n"
            "   black, which is right on cyan and, over the black of every ancestor, is black on\n"
            "   black: a title link beside a picture would vanish while hovered — or tabbed to,\n"
            "   since `ui: links` fills on :focus-visible as well. Both states, and neither at\n"
            "   rest, so :visited keeps its magenta. The cue the fill was giving moves to a cyan\n"
            "   frame inside the box: around the words of a text link, around the whole card on\n"
            "   the stretched link, whose own text is hidden and never showed the fill anyway.\n"
            "   Inset, so an ancestor's overflow:hidden cannot clip it. The descendants are\n"
            "   untouched: `a:hover *` still fills a span or a badge inside the link. */\n"
          + rule(CARD_LINK_HOVER_SEL, "color: %s" % CYAN,
                 "outline: 2px solid %s" % CYAN, "outline-offset: -2px")
          + "\n/* ⚠ The same click target with nothing inside it. An empty link is a wordmark and\n"
            "   takes `ui: image-ground`'s grey — unless it lies beside a heading: a catalogue\n"
            "   lays `<a href></a>` across every tile, beside the cover and the title, and each\n"
            "   tile was a grey sheet over both. A wordmark stands beside navigation, a click\n"
            "   target beside its title. Hovered, the same cyan frame as above.\n"
            "   ⚠ Or it says so itself: `aria-hidden` (a social network opens every post with\n"
            "   such a link, and painted black it hid the author and the words of each one), or\n"
            "   it is paired with an `inert` box, which draws the button the link is clicked\n"
            "   for — a \"Follow\" button was a blank grey box. */\n"
          + rule(EMPTY_CARD_LINK_SEL, "background-color: transparent")
          + rule(EMPTY_CARD_LINK_HOVER_SEL,
                 "outline: 2px solid %s" % CYAN, "outline-offset: -2px")
          + "\n/* ⚠ The sixth kind of layer: a strip of chrome pinned over the picture it drives.\n"
            "   A carousel's nav is one absolutely-positioned layer stretched over the whole\n"
            "   viewport of the carousel, `pointer-events: none` so the photo underneath stays\n"
            "   clickable, holding the prev and next buttons and nothing else. Painted, it boards\n"
            "   the photo up: a shop's product page came back with the main image, the thumbnail\n"
            "   row and two recommendation carousels gone — five black rectangles, every picture\n"
            "   on the page. Not :empty (it holds the two buttons) and named nothing a list could\n"
            "   match (`carousel-navs carousel-def car-load-hide abs`), so the structure is the\n"
            "   handle: it holds a control, holds nothing but controls, holds no picture, and lies\n"
            "   beside one. A box whose whole content is chrome has nothing of its own to make\n"
            "   legible — and the controls inside keep their own ground at (2,1,1) regardless. */\n"
          + rule(CONTROL_STRIP_SEL, "background-color: transparent")
          + "\n/* ⚠ The seventh kind of layer: a dialog's SHELL. `role=dialog` goes on the shell as\n"
            "   often as on the window — one fixed, inset-0, click-through layer at z-index 999,\n"
            "   holding the panel and the tab that opens it, both fixed themselves, so the shell's\n"
            "   own box holds nothing in flow. Its ground is the scrim: nothing while the dialog is\n"
            "   shut, translucent once it opens. An operator's \"call me back\" collector sits in\n"
            "   the DOM like this from load, shut, and painted it was an opaque sheet over 94 % of\n"
            "   the page. Not :empty (it holds the panel and the tab), named nothing safe to match\n"
            "   (`floating`, `leadcollector`), and click-through, so no hit test sees it. The role\n"
            "   is the handle and the children tell shell from window: a shell holds nothing but\n"
            "   BOXES, where the window holds a heading, a close button, a paragraph, a picture.\n"
            "   A panel built of nothing but divs loses only the ground under its padding — its\n"
            "   children are painted by the same blankets. One with anything else is untouched,\n"
            "   and so is one saying `aria-modal=false`: a scrim host is modal by construction. */\n"
          + rule(DIALOG_SHELL_SEL, "background-color: transparent")
          + "\n/* ...and the same shell written by hand, with no role: a box holding a scrim and one\n"
            "   other thing (the window) is the scrim's frame, and its ground is the scrim. Painted,\n"
            "   it is the opaque sheet the scrim was meant to dim — an offer panel's photo went\n"
            "   solid black behind its postal-code window. Not <body>, not a box holding a picture\n"
            "   directly (a card and its hover overlay), and never three children (a player). */\n"
          + rule(SCRIM_HOST_SEL, "background-color: transparent")
          + "\n/* \u26a0 The eighth kind of layer: the one inside a player. A box that directly holds\n"
            "   a <video> IS a player — the video is laid across the whole of it, so every other\n"
            "   child is stacked over the picture by construction. Video.js's caption layer is\n"
            "   the case met: absolutely positioned across the film, `pointer-events: none`,\n"
            "   holding one empty cue window — and holding cue boxes with text in them whenever\n"
            "   captions are switched on, so no test on its content can ever hold. Painted, it\n"
            "   boarded a streaming site's live player up: one black rectangle, the page around\n"
            "   it untouched. The two control tests are the whole exclusion list — a control\n"
            "   keeps the ground `ui: controls` gives it, and a box that HOLDS one is chrome,\n"
            "   the transport bar or a settings menu, and keeps its own. <body> is not a player:\n"
            "   a <video> that is a child of the page is a background film, and its siblings are\n"
            "   the page's own content. */\n"
          + rule(PLAYER_LAYER_SEL, "background-color: transparent")
          + "\n/* \u26a0 The ninth kind of layer: the wrapper chain over a thumbnail. A card lays\n"
            "   its chrome across the picture the way a player does \u2014 one absolutely-positioned\n"
            "   box the size of the frame, and inside it a chain of boxes reaching the play badge\n"
            "   and the duration pill at the bottom edge. A broadcaster's episode list is the\n"
            "   shape that named it: an aspect-ratio box holding an absolutely-positioned\n"
            "   <picture> and, beside it, four nested <div>s of which the outer three each hold\n"
            "   exactly one box. Painted, every one is an opaque sheet the size of the thumbnail,\n"
            "   and forty episodes rendered as forty black rectangles with a play arrow on them.\n"
            "   Nothing here reached it: not the `:empty` sweep, since each box holds the next;\n"
            "   not the drag layer, whose child must be empty; not the nav strip, which looks at\n"
            "   direct children and finds a <div> four levels above the chrome; not the player\n"
            "   rule, scoped to a direct child of a box holding a <video>.\n"
            "   The premise is the family's own, one step further: a box whose whole content is a\n"
            "   single box has nothing of its own to make legible. Alone that says nothing about\n"
            "   painting, so it is scoped to where such a box can only be a layer \u2014 inside a\n"
            "   picture's frame, where the picture is laid across the box and everything else in\n"
            "   it is stacked over the picture by construction. A box holding TWO children is\n"
            "   left alone, and that is what spares the badge row: the play pill and the duration\n"
            "   pill sit on a box holding both, which keeps its ground and its legibility. */\n"
          + rule(FRAME_LAYER_SEL, "background-color: transparent")
          + "\n/* ⚠ A sticky bar's track is not a surface. A bar that follows the reader down an\n"
            "   article sticks inside an <aside> as tall as the article holding nothing but the\n"
            "   bar; the track shares the text column and painted it was a black strip over the\n"
            "   first letters of every line. An aside whose whole content is one box is the frame\n"
            "   that box is placed by. */\n"
          + rule(STICKY_TRACK_SEL, "background-color: transparent")
          + "\n/* \u26a0 The tenth kind of layer: a layer inside the layer, inside a player. The\n"
            "   player rule above reaches only DIRECT children, and the transport bar a\n"
            "   broadcaster mounts ON HOVER is a grandchild — the control layer holds it, and it\n"
            "   is itself absolutely positioned at the full size of the player, holding a top bar,\n"
            "   the progress row and the button bar. At rest the film plays; the moment the\n"
            "   pointer crosses it the whole picture goes black. No hover, no element, which is\n"
            "   why no headless screenshot had ever shown it.\n"
            "   Depth alone cannot be the answer: a plain descendant combinator unpaints the CUE\n"
            "   BOX as well, and a subtitle then sits on the film instead of on black. What\n"
            "   separates them is what they hold — a box whose element children are ALL BOXES is\n"
            "   holding structure, not content, and inside a player structure is stacked over the\n"
            "   film by construction. The cue box holds a text node and no element, so it keeps\n"
            "   its ground; a bar holding its <button>s directly keeps its ground too, a button\n"
            "   not being a box; a badge holding an <img> keeps the grey behind the picture. */\n"
          + rule(PLAYER_BOX_LAYER_SEL, "background-color: transparent")
          + "\n/* ⚠ The eleventh kind of layer: the chrome stacked over a drawing, which is\n"
            "   where a map keeps its toolbars. Handing back the drawing surfaces themselves (see\n"
            "   `bg all`) is only half of it: a mapping site covers its viewport a second time\n"
            "   with one click-through box at z-index 301 holding the toolbars, another filling\n"
            "   it and a third filling that — three transparent sheets, each the full size of the\n"
            "   map, and any one of the bg blankets alone boards the tiles up again.\n"
            "   Nothing here reached them. Not `:empty` (each holds the next); not the nav strip,\n"
            "   whose children must be controls or empty boxes, where these hold populated divs;\n"
            "   and not the wrapper chain or the player box, both scoped inside a box that\n"
            "   directly frames the picture, where a slippy map's tiles are <img>s absolutely\n"
            "   positioned inside zero-sized boxes five levels down a SIBLING. The classes say\n"
            "   `all-controls`, `map-controls` — facts about the site, and `controls` is what a\n"
            "   player calls the bar that must keep its ground.\n"
            "   So the scope comes off the sibling axis: a <canvas> is a surface a script paints,\n"
            "   and a box that FOLLOWS one is chrome for the drawing. Following only — chrome is\n"
            "   appended after the surface it drives, and the mirrored arm would reach every box\n"
            "   that merely precedes a canvas. And the two must share a parent that is NOT\n"
            "   <body>: a drawing that is a child of the page is the page's own content, and its\n"
            "   siblings are the page's content too — the dialog, the volume bar and the seek bar\n"
            "   the fixture protects all sit after a <canvas> in the flow. A map is a BOX holding\n"
            "   a viewport and its chrome, and only such a box is read this way.\n"
            "   The content test is the family's two halves put together: element children all\n"
            "   boxes (structure, not content) or controls (chrome), at least one a box. That is\n"
            "   what spares the promo card holding a heading, a picture and two links, and the\n"
            "   toggles holding an icon and a span. */\n"
          + rule(MAP_CHROME_SEL, "background-color: transparent")
          + "\n/* \u26a0 The twelfth kind of layer: the chrome a player's own DOCUMENT stacks\n"
            "   over the film — and the first of this family met not on a page but inside a\n"
            "   FRAME. Our content script runs in every frame, so an embedded player is styled\n"
            "   as a page in its own right, and a video platform's embed lays its controls out\n"
            "   BESIDE the film: <body> holds the film's box, and after it one fixed box the\n"
            "   size of the viewport holding a single child, with another such box three levels\n"
            "   inside it. `bg all`, `bg div` or `bg blocks` — any one alone — makes each an\n"
            "   opaque sheet over the picture: 98.8 % of the player #000 while the film plays,\n"
            "   0.0 % with the two of them unpainted. It hides until the film starts, because\n"
            "   the embed's own poster layer lives INSIDE the black one and covers it.\n"
            "   Nothing here reached them. Not `:empty` (each holds the next box); not a name\n"
            "   (the word *overlay* is in the ID, and `controls` is what a player calls the bar\n"
            "   that must KEEP its ground); not the player rules, both scoped inside a box that\n"
            "   directly holds a <video>, where this chrome is a SIBLING of the box holding the\n"
            "   film; not the control strip nor the wrapper chain; and not the map chrome, which\n"
            "   is the right shape but is keyed on <canvas> and refuses <body> as the shared\n"
            "   parent, where here the shared parent is <body>.\n"
            "   So the scope is the document: a <body> that holds a film and whose own children\n"
            "   are nothing but boxes and scripts is a PLAYER'S DOCUMENT, not a page with a\n"
            "   player on it. The film is the page, and every box laid beside it is chrome the\n"
            "   player draws its own scrim for. An ordinary page fails that on its own\n"
            "   structure; a single-root app passes it and matches nothing, the rule needing a\n"
            "   box AFTER the one holding the film.\n"
            "   The content test is spelled NEGATIVELY, which is where the map rule's own\n"
            "   documented limit — a strip whose children are all custom elements — was met for\n"
            "   real: this layer's only child is a component host, neither a box nor a control,\n"
            "   so the map's test matched nothing. A box whose element children hold no CONTENT\n"
            "   (text, links, media, controls) is holding structure, and a custom element is\n"
            "   structure as a <div> is. A bar holding its <button>s directly is not, and keeps\n"
            "   its ground, exactly as the player rule says of the transport bar. */\n"
          + rule(PLAYER_DOC_CHROME_SEL, "background-color: transparent")
          + "\n/* ⚠ The thirteenth layer: the chrome a LIGHTBOX lays over its photo. PhotoSwipe,\n"
            "   the lightbox most of the web embeds, builds a scroll wrap holding the picture and,\n"
            "   AFTER it, a top bar (counter, close button, spinner box) and whatever chrome the\n"
            "   site mounts — met as one window-sized click-through box holding a header and a\n"
            "   footer. All transparent; `bg all`, `bg div` or `bg blocks`, any one alone, made\n"
            "   the window-sized box an opaque sheet: a viewer 99.7 % #000 with the photo loaded\n"
            "   at full resolution underneath. Nothing structural reaches it (not :empty, no\n"
            "   <video>, no <canvas>, nothing framing the picture above it), so the scope is\n"
            "   NAMED, as `vjs-` and the text layers are: `.pswp` is the library's root, not a\n"
            "   site. Inside it, what FOLLOWS a box holding the picture is stacked over it and\n"
            "   what precedes it (the scrim) is under it — so every later sibling of a box on the\n"
            "   path down to the photo is chrome, and everything inside it. The caption's words\n"
            "   sit on the photo rather than on a black band that would hide a strip of it.\n"
            "   Controls keep their pill, media the grey, marks and samples their own paint. */\n"
          + rule(LIGHTBOX_CHROME_SEL, "background-color: transparent")
          + "\n/* \u26a0 The fourteenth layer: the second content box a shop's product card lays\n"
            "   over its photo. Dawn, Shopify's reference theme, puts the photo in an absolutely\n"
            "   positioned .card__media and after it a .card__content stretched to the full\n"
            "   height of the card, whose information is display: none whenever there is a\n"
            "   picture — it only places the badge. Painted, it is a black sheet the size of the\n"
            "   photo: a whole catalogue of names and prices under black rectangles. Its sibling's\n"
            "   position and its children's display are facts about the stylesheet that CSS\n"
            "   cannot ask, so the pair is NAMED, as .pswp is — the theme's BEM, not a store.\n"
            "   Where the same pair is an ordinary card (words below the picture, in flow) the\n"
            "   ancestors are black already and nothing changes. The badge pill keeps its ground.\n"
            "   XenForo's attachment tile is the same layer, one level flatter: an absolute\n"
            "   .file-preview holding the picture and after it a .file-content over the whole\n"
            "   tile. Only that sheet goes — the caption strip inside keeps its ground. */\n"
          + rule(CARD_OVERLAY_SEL, "background-color: transparent")
          + "\n/* ⚠ The eighteenth layer: the words a page lays over its film. A hero video\n"
            "   with the model's name over it, the caption layer a SIBLING of the player box and\n"
            "   named overlay — `ui: overlays` clears the layer, but the boxes inside it are the\n"
            "   film's full size too, and `bg div`, `bg blocks` or `bg text` made them a black\n"
            "   sheet over every video. Inside a box laid over a film everything is over the film,\n"
            "   as in the lightbox, so the words sit on the picture. Both the name and the film\n"
            "   are required (a name alone is every modal scrim), the parent is not <body>, and\n"
            "   the box holding the film holds no heading, which is what a page section would. */\n"
          + rule(FILM_OVERLAY_SEL, "background-color: transparent")
          + "\n/* ⚠ The nineteenth layer: the content laid over a backdrop picture. An EMPTY box whose\n"
            "   picture is written inline (an inline url() is a picture, see ART) is a backdrop, and\n"
            "   its siblings are what it is behind — a hero's heading and buttons laid over it, or a\n"
            "   tile's words below it in flow, where clearing them shows the black of the ancestors.\n"
            "   So they and everything in them go transparent and the words sit on the photo, as in\n"
            "   the lightbox. Never at the top of the page, where a backdrop's siblings are the page. */\n"
          + rule(BACKDROP_CONTENT_SEL, "background-color: transparent")
          + "\n/* ⚠ The twentieth layer: the gap in a toolbar. A composer centres its disclaimer\n"
            "   between two clusters of controls with one click-through box laid across the whole\n"
            "   row, and painted by `bg div` alone it was a black band over the left cluster —\n"
            "   attach, dictate and voice gone. A box that holds no control and exactly one box,\n"
            "   lying BETWEEN two siblings that hold a control, is a gap in the toolbar; between,\n"
            "   so a sticky header merely beside a control keeps its ground. */\n"
          + rule(TOOLBAR_GAP_SEL, "background-color: transparent")
          + "\n/* ⚠ ...and the gap's only child. A wide header centres its search field with a box\n"
            "   laid across the whole row INSIDE the gap — absolute, full width, click-through —\n"
            "   and that box, painted, covered the wordmark on one side and the account buttons\n"
            "   on the other. The one box a gap holds is laid in the row as the gap is. */\n"
          + rule(TOOLBAR_GAP_INNER_SEL, "background-color: transparent")
          + "\n/* ⚠ An empty control laid over a frame is the frame's click catcher. A third-party\n"
            "   sign-in button is a cross-origin <iframe> with an empty role=button box over it to\n"
            "   hear the click; read as an icon button it took the mid grey and hid the button\n"
            "   drawn underneath. Empty, directly after a frame and naming itself an overlay: the\n"
            "   label is the frame. A close button beside an ad frame is not so named and keeps\n"
            "   its grey. */\n"
          + rule(FRAME_CATCHER_SEL, "background-color: transparent", "background-image: none")
          + "\n/* ⚠ The fifteenth layer: the box a corner ribbon is clipped by. A diagonal\n"
            "   \"free delivery\" band is a long strip rotated 45° inside a span that clips it,\n"
            "   and that span is absolutely positioned over the photo at the size of the picture.\n"
            "   Painted by `bg all` or `bg text` alone, it is a black square over every photo of a\n"
            "   shop's results. A span whose whole content is one element, beside a picture, has\n"
            "   nothing of its own to make legible — the thing it holds does, and keeps its\n"
            "   ground; a span holding its words directly (a discount badge) is not matched. */\n"
          + rule(RIBBON_CLIP_SEL, "background-color: transparent")
          + "\n/* ⚠ The sixteenth layer: the touch-feedback layer laid across a control. A box\n"
            "   holding nothing but a pair of empty boxes (a stroke and a fill), inside a control\n"
            "   or right after one, is the press cue every component library draws — transparent at\n"
            "   rest. Painted, it is an opaque disc over the icon, and a player's whole transport\n"
            "   bar came out as black circles. Its content is nothing one level down, the drag\n"
            "   layer's test; its scope is the control. */\n"
          + rule(FEEDBACK_SEL, "background-color: transparent")
          + "\n/* ⚠ The twenty-fourth layer: an ornament played over a control. A tapping hand laid\n"
            "   over a sign-up button from an `aria-hidden` span right after it: its box was a\n"
            "   black rectangle over the button's words, the hand on a grey square. */\n"
          + rule(ORNAMENT_SEL, "background-color: transparent")
          + "\n/* ⚠ The twenty-first layer: a drop zone's frame. A window that takes files lays\n"
            "   one box across itself, last, holding an outline and a ring at opacity 0 — boxes\n"
            "   whose children are boxes and whose grandchildren are empty. Painted by `bg div`\n"
            "   alone it was an opaque sheet over an upload dialog. The feedback layer's test\n"
            "   with the emptiness two levels down; the scope is that it follows a sibling. */\n"
          + rule(DROP_ZONE_SEL, "background-color: transparent")
          + "\n/* ⚠ The twenty-second layer: a mount point on the page. A notification host pinned\n"
            "   over the whole viewport, click-through, is caught by the :empty sweep only while\n"
            "   it is empty; holding one empty box for a banner to be mounted in, it was painted\n"
            "   into an opaque sheet over the entire site. A direct child of <body> whose whole\n"
            "   content is empty boxes has nothing of its own to make legible. */\n"
          + rule(MOUNT_POINT_SEL, "background-color: transparent")
          + "\n/* ⚠ The twenty-third layer: the track a collapsible panel is placed by. A messages\n"
            "   widget docked in a corner stands in a frame as tall as the window, transparent and\n"
            "   click-through, so that it can grow when opened; painted, the frame was a black box\n"
            "   over half the page. A box whose whole content is one box, that box opening with a\n"
            "   control carrying aria-expanded, is the frame the panel is placed by; the panel\n"
            "   keeps its ground. */\n"
          + rule(PANEL_TRACK_SEL, "background-color: transparent")
          + "\n/* ⚠ The seventeenth layer: a web component's HOST. A design system built on custom\n"
            "   elements draws each component inside its shadow root and leaves the host as a bare\n"
            "   box: Pharos parks a modal host fixed over the whole viewport at z-index 9000,\n"
            "   click-through and shut from page load, and a dropdown-menu host fixed in the\n"
            "   top-left corner with its items hidden. Painted by `bg all` alone, three modal hosts\n"
            "   turned an article page black. The tag names say modal, and CSS cannot read a tag\n"
            "   name by substring; the marker the library writes on every host can be read, so the\n"
            "   scope is NAMED, as `vjs-` and .pswp are. A host's own ground is never the design —\n"
            "   the shadow root paints the component — and its ancestors are black already. */\n"
          + rule(COMPONENT_HOST_SEL, "background-color: transparent")),

    # The doubled guard is not decoration: `ui: borders` sits at (1,1,0) now that it carves
    # the CSS triangles out, and a single guard here would tie with it and leave which of cyan
    # and yellow wins to injection order. At (2,1,0) the focus ring is above every border rule.
    # An editable box is left out: its caret is its focus cue, it is usually one line high inside
    # the page's own field, and a 2px cyan box hugging that line reads as a second, wrong border.
    style("ui: focus",
          rule(":focus-visible" + NEVER + NEVER + ":not(%s)" % EDITABLE,
               "outline: 2px solid %s" % CYAN,
               "outline-offset: 0")),

    # ⚠ The only style in the library that can reach inside a shadow root, and the reason it
    # exists.  A widget in a shadow tree is sealed against every rule above: Stylus injects into
    # the document, and document rules do not cross the boundary (it has no shadow-root injection
    # — style-injector.js writes to the page or to document.adoptedStyleSheets, both of which stop
    # at the host).  Two things do cross, because they are inherited: `color`, and custom
    # properties.  So a widget's OWN colour classes keep their light-theme values on our black
    # ground, and the text goes dark-on-dark.
    #
    # unherd.com's comment section is the case that named it — CoEditor mounts into
    # `<div id=my-comments><template shadowrootmode=open>`, and inside it `.text-foreground`
    # resolves to #0a0a0a on a host we have painted black.  Author names survived (no colour class
    # of their own, so they inherit our yellow through the host) while every comment body and
    # timestamp did not; measured at rgb(10,10,10) in 白い熊's screenshot.
    #
    # The repair is to move the tokens rather than the colours.  Tailwind v4 declares them on
    # :root — and `:root` inside a shadow stylesheet matches nothing, since a shadow tree has no
    # root element, so the values the widget reads are the DOCUMENT's, inherited in through the
    # host.  Setting them on <html> therefore lands inside the sealed tree.  Verified against the
    # saved page: overriding --foreground turns the shadow-DOM comment bodies yellow.
    #
    # What it cannot reach is a hard-coded arbitrary value — CoEditor's `Reply` is `#6a7282`
    # written into the class name, not a token, and it stays grey.  Legible on black, and there is
    # no route to it from outside the boundary.
    #
    # Excluded where the bg/fg blankets are already excluded: on those sites we are deliberately
    # not repainting, and moving the tokens would repaint by the back door.
    style("ui: design tokens",
          "/* surfaces */\n"
          + rule("html" + NEVER, *["%s: #000000" % t for t in TOKENS_SURFACE])
          + "\n/* the ink on them */\n"
          + rule("html" + NEVER, *["%s: %s" % (t, YELLOW) for t in TOKENS_INK])
          + "\n/* secondary text keeps a rank of its own rather than flattening to body yellow */\n"
          + rule("html" + NEVER, *["%s: %s" % (t, DIM_YELLOW) for t in TOKENS_DIM])
          + "\n/* borders, focus rings and the input outline — line colours, not fills */\n"
          + rule("html" + NEVER, *["%s: %s" % (t, YELLOW) for t in TOKENS_LINE])
          + "\n/* Pharos: a link's ink and the labels of the transparent-faced buttons, sealed in\n"
            "   shadow roots and reached only through the tokens they inherit. Pairs stay. */\n"
          + rule("html" + NEVER, *["%s: %s" % (t, CYAN) for t in TOKENS_PHAROS_LINK]
                 + ["%s: %s" % (t, YELLOW) for t in TOKENS_PHAROS_INK])
          + "\n/* Codex: the ink of its mask-drawn icons, which is a ground and so out of the\n"
            "   fg painters' reach. Ink tokens only; the filled button's pair stays. */\n"
          + rule(TOKENS_CODEX_SCOPE, *["%s: %s" % (t, YELLOW) for t in TOKENS_CODEX_INK]
                 + ["%s: %s" % (t, DIM_YELLOW) for t in TOKENS_CODEX_DIM]
                 + ["%s: %s" % (t, CYAN) for t in TOKENS_CODEX_LINK])
          + "\n/* Audible: its own dark half of every light-dark() pair, then the house colours\n"
            "   on the tokens read alone. Redeclared on each theme scope, so set on each. */\n"
          + rule(TOKENS_ADBL_SCOPE + NEVER, "--csstools-color-scheme--light: ",
                 *["%s: %s" % (t, YELLOW) for t in TOKENS_ADBL_INK]
                 + ["%s: %s" % (t, DIM_YELLOW) for t in TOKENS_ADBL_DIM]
                 + ["%s: %s" % (t, CYAN) for t in TOKENS_ADBL_LINK]
                 + ["%s: %s" % (t, MAGENTA) for t in TOKENS_ADBL_VISITED]
                 + ["%s: #000000" % t for t in TOKENS_ADBL_SURFACE]
                 + ["%s: %s" % (t, YELLOW) for t in TOKENS_ADBL_LINE]
                 + ["%s: %s" % band for band in TOKENS_ADBL_BAND]),
          [CLAUDE, OWNCLOUD], withdrawn=[SUMO]),

    # Sites constrain article text to a narrow column with max-width; this hands the window back.
    # Media keeps its own max-width, which is what stops an oversized image overflowing.
    # max-width alone is not enough, and that took two archives to establish: substack.com pins its
    # column with `width: 728px; margin: 0 auto` and unherd.com with a Bootstrap `width: 960px`
    # grid column. Neither is a max-width, so both survived the first version of this style.
    #
    # The most invasive rule in the library — `width: auto` on every element that is not media, a
    # control or an icon — so it ships as an ALLOWLIST rather than globally: on only the two sites
    # where it has been measured, and nowhere else until 白い熊 adds a domain from the popup menu
    # (☰, then `1` on the domain row). Layouts that size a sidebar or a card explicitly change
    # shape under it, which is not a thing to inflict on every site by default.
    # `[style*="width"]` is excluded, and the reason is not cosmetic. An !important author rule
    # outranks a NON-important inline style, so `width: auto !important` beats
    # `style="width: 41px"` — and an absolutely-positioned empty div then shrink-to-fits to zero.
    # Any extension that draws overlays into the page and sizes them inline (highlighters,
    # annotation tools, region selectors, tooltips) loses its geometry that way, and the failure
    # looks like *that* extension is broken. Reported by the 白い熊 SurfingKeys session, whose
    # in-page search marks collapsed to 1px hairlines; measured here as width 41px -> 0px.
    #
    # Dropping `width: auto` and keeping only `max-width: none` was the other option offered, and
    # it does not work: substack.com pins its column with `width: 728px; margin: 0 auto`, which is
    # the case this style exists for. Neither page that prompted it was limited by max-width.
    style("ui: full-width",
          rule("*%s%s%s%s%s" % (NEVER, NOT_MEDIA, NOT_ICONS,
                                ":not(%s)" % ", ".join(CONTROLS),
                                ':not([style*="width"])'),
               "max-width: none")
          + "\n/* Split from the blanket above on purpose, and the asymmetry is the reason: lifting\n"
            "   an upper bound can only let a box grow, while `width` is the one that can shrink it\n"
            "   to nothing. So max-width is released everywhere and the width release stops beside a\n"
            "   framed picture, where a shut drawer would otherwise open and take the whole row.\n"
            "   It stops at a value bar for the same kind of reason and a stronger one: a volume\n"
            "   slider's width IS its reading, and `!important` beats the page's non-important\n"
            "   `:hover` rule asking for 100px however specific that rule is, so the bar could\n"
            "   never open again: it sat pinned at the content width of an empty div, nothing. */\n"
          + rule("*%s%s%s%s%s%s%s" % (NEVER, NOT_MEDIA, NOT_ICONS,
                                      ":not(%s)" % ", ".join(CONTROLS),
                                      ':not([style*="width"])',
                                      NOT_FRAME_NEIGHBOUR, NOT_VALUE_BAR),
               "width: auto")
          + "\n/* A flex item pinned by flex-basis ignores width. Restricted to :only-child, which\n"
            "   is what makes it safe: a lone column growing to fill its row cannot disturb a\n"
            "   multi-column layout, because there is no second column. unherd.com's article sits\n"
            "   in a flex row of exactly one child at `flex: 0 0 50%`, beside 960px of nothing. */\n"
          + rule("*:only-child%s%s%s%s" % (NEVER, NOT_MEDIA, NOT_ICONS,
                                           ":not(%s)" % ", ".join(CONTROLS)),
                 "flex-grow: 1")
          + "\n/* Releasing every column would leave the text hard against the window edge, so the\n"
            "   page keeps a gutter. On <body> rather than on the text elements, so it reads as a\n"
            "   page margin instead of an indent stacking onto whatever padding a card already has. */\n"
          + rule("body" + NEVER,
                 "padding-left: 1em",
                 "padding-right: 1em"),
          only_on=[SUBSTACK, UNHERD]),

    # a:any-link and its descendants, lifted over the fg blanket. The descendant term is what does
    # the real work — modern sites wrap link text in a span — but it must skip icons, or every
    # icon sitting inside a link turns cyan instead of staying yellow.
    # :visited is listed after :any-link so the tie resolves to it. Firefox restricts :visited to
    # colour properties on the <a> itself and never on descendants — a privacy rule, not a bug.
    #
    # ⚠ And it must stop at prose.  The descendant term says "everything inside a link is the
    # link's label", and a card says otherwise: a discussion site's feed wraps each post's text
    # preview — the first lines of the body, `<p>`s in a `div.md` — in one <a> to the post, so
    # every preview came out cyan, a wall of link colour where the reader expects prose.  The
    # structure is the handle and it is exact: a link's label is never a paragraph.  A <p>, a list
    # item, a quote, a code block, a caption inside a link are prose the link CARRIES — the card
    # idiom, `<a class="card"><h3>Title</h3><p>Teaser</p></a>` — so they take the prose ink back,
    # while a heading inside the same link stays cyan, being the label.  A div or a span inside a
    # link cannot be told either way and stays as it was.
    #
    # Weighed to sit exactly between the two forms it must respect: (1,2,1), the descendant
    # form's own weight, placed after it so the tie goes to prose — and before the hover form,
    # also (1,2,1), so the fill still inverts it under the mouse.  `:any-link` alone rather than
    # `a:any-link`, and the class guard, are what land it on that weight; the descendants-of-prose
    # arm reaches it through `:not(ICONS)` instead, so an icon in a paragraph keeps its exemption.
    # A link written inside that prose is a link again, label and all — a preview that keeps its
    # hyperlinks — and is carved out of the descendants arm in a `:where()`, at no weight.
    #
    # ⚠ The hover fill is a painter, exactly as `bg all` is, and it has to sit BELOW `ui: overlays`
    # — every layer that style leaves transparent must stay transparent with the mouse over it.
    # The first version guarded every compound of the descendant form mechanically, which put
    # `a:hover *` at (2,2,1): above the named-overlay rule at (2,1,0), so a hovered Material UI
    # row painted its own ripple span cyan and the label under it went behind a cyan sheet, and
    # above every other repair in that style too.  Nothing ever needed that weight.  What the
    # descendant fill has to beat is the text blankets at (1,0,1) and its own rest form at (1,2,1),
    # which it does by being later in the sheet.  One guard, on the link, gives (1,2,1) for both
    # forms, and the ladder reads as it was always meant to: painters at (1,x,y), repairs above.
    style("ui: links",
          rule("a:any-link%s,\n[role=\"link\"]%s,\n"
               "a:any-link *%s%s,\n[role=\"link\"] *%s%s" % (
                   PAINT, PAINT, PAINT, NOT_ICONS, PAINT, NOT_ICONS),
               "color: %s" % CYAN)
          + "\n"
          + rule("a:visited" + PAINT, "color: %s" % MAGENTA)
          + "\n"
          + "\n/* ⚠ ...but a link's label is never a paragraph. A card wraps its whole body in one\n"
            "   link — a feed's text preview, `<a><div class=md><p>…` — and the descendant term\n"
            "   above turned every preview into a wall of cyan. Prose inside a link is prose the\n"
            "   link carries, so it takes the prose ink back; a heading in the same link stays\n"
            "   cyan, being the label. (1,2,1) exactly, between the rest form and the hover form,\n"
            "   so the fill under the mouse still inverts it. */\n"
          + rule(",\n".join(
                     ["%s%s %s%s%s" % (l, NEVER, IS_PROSE, NEVER_CLS, NOT_SAMPLE) for l in LINK_ROOTS]
                     + ["%s%s %s *%s%s%s" % (l, NEVER, IS_PROSE, NOT_ICONS, NOT_INNER_LINK, NOT_SAMPLE)
                        for l in LINK_ROOTS]),
                 "color: %s" % YELLOW)
          + "\n"
          + "\n/* ⚠ ...and a link laid out as an ENTRY wears the button ink: in a menu or the page's\n"
            "   navigation, or directly beside a block, where a sentence could never put it. Cyan\n"
            "   picks a link out of prose; a sidebar of chat titles is nothing but links. Each arm\n"
            "   weighs exactly what the cyan form it overrides weighs, and wins by order. */\n"
          + rule(",\n".join(
                     ["%s%s%s" % (l, PAINT, IS_MENU_ENTRY) for l in ("a:any-link", '[role="link"]')]
                     + ["%s%s *%s%s" % (l, IS_MENU_ENTRY, PAINT, NOT_ICONS)
                        for l in ("a:any-link", '[role="link"]')]),
                 "color: %s" % YELLOW)
          + "\n"
          + "\n/* one guard, on the link, for the descendant forms too: (1,2,1), a painter's weight,\n"
            "   so that a layer `ui: overlays` leaves transparent stays so under the mouse */\n"
          + rule("a:any-link%s:hover, a:any-link%s:hover *%s,\n"
                 "a:any-link%s:focus-visible, a:any-link%s:focus-visible *%s,\n"
                 '[role="link"]%s:hover, [role="link"]%s:hover *%s' % (
                     PAINT, NEVER, NOT_SAMPLE, PAINT, NEVER, NOT_SAMPLE,
                     PAINT, NEVER, NOT_SAMPLE),
                 "color: #000000",
                 "background-color: %s" % CYAN)),

    # --- site-specific leftovers -------------------------------------------
    # unherd.com sizes the article with a Bootstrap `flex: 0 0 50%` in a row that only adds up to
    # 75% — a 25% tag sidebar, the 50% article, and 25% of nothing. No width or max-width rule can
    # reach that, and growing every flex item globally would wreck layouts with a deliberately
    # fixed sidebar, so the article column is grown here instead. It takes the free quarter and
    # ends at 75%; going to 100% would mean hiding the tag column, which is content.
    style("site: unherd.com",
          rule(wrap([".col-sm-8" + NEVER + NEVER, ".col-lg-6" + NEVER + NEVER], 1),
               "flex-grow: 1")
          + "\n/* and the tag column beside it, so the article takes the whole row. Scoped to the\n"
            "   article row: the same Bootstrap classes carry real content elsewhere on the site. */\n"
          + rule(".article-body.row > .col-lg-3" + NEVER, "display: none"),
          domains=["unherd.com"]),

    style("site: casopisargument.cz",
          rule(wrap(["*", "*::before", "*::after"], 3), "font-size: 16px")
          + "\n" + rule(wrap(EVERY), "font-size: 16px"),
          domains=["casopisargument.cz"]),
    # pre/code colour is global now; only the block metrics remain site-specific
    # The pale band across the product page is a section texture: #detailItem carries
    # background-image: url(.../sectbgr.png), and background-color cannot remove a background
    # *image*. No global rule can fix this class of thing — CSS gives no way to tell a decorative
    # texture from a logo or a thumbnail drawn the same way — so it is treated where it lives.
    # Two elements on alza that no global rule can handle, for the same underlying reason: CSS
    # cannot see what an element is *for*. #detailItem is a page section carrying a texture image
    # that background-color paints behind, never over. #fixedBottom is a transparent,
    # pointer-events:none container pinned to the bottom purely to host floating widgets — giving
    # it a background turns it into a 64px black band across every page.
    #
    # Both carry the NEVER guard: at (2,0,0) they clear `bg div` at (1,0,1). An id alone would be
    # (1,0,0) and would lose.
    style("site: alza.cz",
          rule("#detailItem" + NEVER, "background-image: none")
          + "\n"
          # .fabs-row is a third transparent, pointer-events:none host. Found by toggling our own
          # stylesheets inside 白い熊's saved archive and listing every wide element that flipped to
          # opaque black — it was the only one carrying pointer-events:none.
          + rule(wrap(["#fixedBottom" + NEVER,
                       ".js-cookies-info" + NEVER + NEVER,
                       ".fabs-row" + NEVER + NEVER], 1),
                 "background-color: transparent"),
          domains=["alza.cz"]),
    style("site: claude.ai",
          rule("pre.code-block__code", "padding: 4px 8px", "margin: 2px 0")
          # The composer's field is drawn by a lighter ground alone, no border, so on our black
          # it vanished outright; the trace goes on that card, since the editable box inside it
          # is one line of text high.
          + "\n"
          + rule('[data-cds-part="composer-card"]' + NEVER + NEVER,
                 "outline: 1px solid %s" % YELLOW,
                 "outline-offset: -1px"),
          domains=["claude.ai"]),
    # The results board's loss mark is a filled circle, and the fill is #2c2c2c — chosen for a
    # white page, and 1.3:1 against our black, so a loss reads as a win. MARK keeps the fill and
    # can do no more: no rule can know a fill is dark without knowing it is a fill, and the class
    # is the only thing that does. Named here, on the one site that uses it.
    style("site: sumo.or.jp",
          rule(".kuro" + NEVER + NEVER, "background-color: %s" % YELLOW),
          domains=["sumo.or.jp"]),
    # ⚠ A site with a dark theme of its own that it will not use.  This one swaps about 210 colour
    # tokens between a light and a dark set, and which set applies is decided by the BROWSER's
    # colour scheme (`@media (prefers-color-scheme: dark)`) or by a class the account setting puts
    # on <html> — neither of which our black ground consults.  Nearly everything it draws is in a
    # sealed root reading those tokens, so in a light-scheme browser the blankets blackened the
    # hosts and the light set stayed inside them: dark grey descriptions on black, light grey
    # pills, a pale search field.  Moving the inks used alone, as `ui: design tokens` does
    # elsewhere, runs straight into the pairs — the search field's ink is the ordinary text token
    # on a secondary ground that is also half of every secondary button — so the lever is the
    # site's own: hand it the dark set, whole, wherever it is not already using it.  The values
    # are the site's, extracted from its stylesheet into tools/site-tokens/ (only those that
    # differ from the light set); the themed tokens are redeclared on every element carrying a
    # theme class, so they are set on each of those and not on <html> alone.  When the site
    # renames a token the new one simply stays light until the set is extracted again.
    style("site: reddit.com",
          rule(":root:not(.theme-dark)" + NEVER, "color-scheme: dark",
               *["%s: %s" % kv for kv in sorted(SITE_TOKENS_REDDIT["root"].items())])
          + "\n"
          + rule(wrap([":root:not(.theme-dark):is(.theme-beta, .theme-rpl)" + NEVER,
                       ":root:not(.theme-dark) :is(.theme-beta, .theme-rpl)" + NEVER], 1),
                 *["%s: %s" % kv for kv in sorted(SITE_TOKENS_REDDIT["themed"].items())]),
          domains=["reddit.com"]),
    # The old layout of the same site, for 白い熊 as a wide, dense list.  Domain-limited, so nothing
    # here can reach another page.  The class names are those of the site's own published source.
    #
    # ⚠ The title opens the THREAD in a list, and CSS cannot change an address: what it can do is
    # lay the comments link over the row.  Its `::after` is stretched across the box holding the
    # title and the details, and whatever keeps a target of its own (author, site, the buttons,
    # the expando) is lifted above it.  So the list item and the link must stay unpositioned, or
    # the stretched area shrinks to them; the count is put at the right by flex, never by
    # `position: absolute`.
    #
    # ⚠ And with that, a title would hardly ever turn visited: its own address is the article,
    # and the click now visits the thread.  `:visited` cannot be read from a neighbour, by design.
    # But the stretched box belongs to the comments link, so it knows; a visited link may change a
    # background's colour, though not its opacity.  Hence `mix-blend-mode: darken`: the box is
    # opaque white, which darkens nothing, and turns dim gold once the thread has been read, which
    # takes the yellow under it down to that gold and leaves black black.  Darken rather than
    # multiply, so a title whose article was read too is not dimmed twice.  The blend needs an
    # opaque ground inside its own stacking context, or the white would show as white: that is
    # what `isolation` and the black on the same box are for, and they must go together.
    style("site: old.reddit.com",
          "/* colours: everywhere, an add-on's phone layout included */\n"
          + rule(wrap([".thing.link a.title" + NEVER + NEVER,
                       "a.search-title" + NEVER + NEVER], 1),
                 "color: %s" % YELLOW)
          + "\n"
          + rule(wrap([".thing.link a.title%s:visited" % (NEVER + NEVER),
                       "a.search-title%s:visited" % (NEVER + NEVER)], 1),
                 "color: %s" % DIM_YELLOW)
          + "\n"
          + rule(wrap([".thing.link a.title%s:is(:hover, :focus-visible)" % (NEVER + NEVER),
                       "a.search-title%s:is(:hover, :focus-visible)" % (NEVER + NEVER)], 1),
                 "color: #000000")
          + "\n/* the submit and the subscribe buttons: a gradient image under yellow ink */\n"
          + rule(wrap([".side .morelink" + NEVER + NEVER,
                       ".fancy-toggle-button > a.option" + NEVER + NEVER], 1),
                 "background: #000000 none",
                 "border: 1px solid %s" % YELLOW,
                 "border-radius: 999px")
          + "\n"
          + rule(wrap([".side .morelink > a" + NEVER + NEVER,
                       ".fancy-toggle-button > a.option" + NEVER + NEVER], 1),
                 "color: %s" % YELLOW,
                 "letter-spacing: normal",
                 "text-indent: 0")
          + "\n"
          + rule(".side .morelink > a" + NEVER + NEVER,
                 "background: transparent none",
                 "border-radius: 999px",
                 "line-height: 27px")
          + "\n"
          + rule(wrap([".side .morelink > a%s:is(:hover, :focus-visible)" % (NEVER + NEVER),
                       ".fancy-toggle-button > a.option%s:is(:hover, :focus-visible)"
                       % (NEVER + NEVER)], 1),
                 "color: #000000",
                 "background-color: %s" % CYAN)
          + "\n"
          + rule(".side .morelink > .nub" + NEVER + NEVER, "display: none")
          + "\n/* the logo, and the grey stand-ins where a post has no picture */\n"
          + rule(wrap(["#header-img" + NEVER + NEVER, "#header-img-a" + NEVER + NEVER,
                       ".thing.link > .thumbnail:is(.self, .default):not(:has(> img))"
                       + NEVER + NEVER], 1),
                 "display: none")
          + "\n/* the page ends with its content: the footer's empty frame, the legal lines and the\n"
            "   pi of the debug line go, on every page of the site */\n"
          + rule(wrap([".footer-parent" + NEVER + NEVER, "body > .debuginfo" + NEVER + NEVER,
                       "body > .bottommenu" + NEVER + NEVER], 1),
                 "display: none")
          + "\n/* two blank lines under `view more`, now that nothing follows it */\n"
          + rule(".nav-buttons" + NEVER + NEVER, "padding-bottom: 30px")
          + "\n/* vote arrows: the glyph is cut out of a yellow ::before, cyan once voted, and the\n"
            "   box around it stays whole, since a clipped box takes no click outside its shape */\n"
          + rule(OLD_HTML + ".midcol > .arrow" + NEVER + NEVER,
                 "background: transparent none",
                 "border: 0",
                 "border-radius: 0",
                 "outline: 0",
                 "width: 100%",
                 "min-width: 15px",
                 "height: 15px",
                 "margin: 0",
                 "padding: 0")
          + "\n"
          + rule(OLD_HTML + ".midcol > .arrow" + NEVER + NEVER + "::before",
                 "content: \"\"",
                 "display: block",
                 "width: 15px",
                 "height: calc(100% - 2px)",
                 "margin: 0 auto",
                 "position: relative",
                 "top: 1px",
                 "background: %s none" % YELLOW,
                 "clip-path: polygon(50% 0, 100% 55%, 68% 55%, 68% 100%, "
                 "32% 100%, 32% 55%, 0 55%)")
          + "\n"
          + rule(OLD_HTML + ".midcol > .arrow:is(.down, .downmod)" + NEVER + NEVER + "::before",
                 "clip-path: polygon(50% 100%, 100% 45%, 68% 45%, 68% 0, "
                 "32% 0, 32% 45%, 0 45%)")
          + "\n"
          + rule(OLD_HTML + ".midcol > .arrow:is(.upmod, .downmod, :focus-visible)"
                 + NEVER + NEVER + "::before",
                 "background-color: %s" % CYAN)
          + "\n/* the sidebar as one line above the posts: search, submit, subscribe */\n"
          + rule(OLD_BAR + NEVER + NEVER,
                 "display: flex",
                 "flex-wrap: wrap",
                 "align-items: center",
                 "gap: 6px 10px",
                 "float: none",
                 "position: static",
                 "width: auto",
                 "height: auto",
                 "min-height: 0",
                 "margin: 6px 5px",
                 "padding: 0",
                 "border: 0")
          + "\n"
          + rule(OLD_BAR + " > .spacer" + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .titlebox" + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .titlebox > :has(> .fancy-toggle-button)" + NEVER + NEVER,
                 "display: contents")
          + "\n"
          + rule(OLD_BAR + " > :not(.spacer, #search, .sidebox.submit, .titlebox)"
                 + NEVER + ",\n"
                 + OLD_BAR + " > .spacer > :not(#search, .sidebox.submit, .titlebox)"
                 + NEVER + ",\n"
                 + OLD_BAR + " .sidebox > :not(.morelink)" + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .titlebox > "
                 ":not(.fancy-toggle-button, :has(> .fancy-toggle-button))"
                 + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .titlebox > * > .fancy-toggle-button ~ *" + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .titlebox > * > :has(~ .fancy-toggle-button)" + NEVER + NEVER,
                 "display: none")
          + "\n"
          + rule(OLD_BAR + " #search" + NEVER + NEVER,
                 "position: relative",
                 "flex: 0 1 24em",
                 "min-width: 14em",
                 "margin: 0")
          + "\n"
          + rule(OLD_BAR + " #search input[type=\"text\"]" + NEVER + NEVER,
                 "width: 100%",
                 "margin: 0")
          + "\n/* the options that open under the field on focus drop over the page */\n"
          + rule(OLD_BAR + " #searchexpando" + NEVER + NEVER,
                 "position: absolute",
                 "top: 100%",
                 "left: 0",
                 "z-index: 100",
                 "width: max-content",
                 "max-width: 90vw",
                 "margin: 3px 0 0",
                 "padding: 8px",
                 "background: #000000 none",
                 "border: 1px solid %s" % YELLOW)
          + "\n"
          + rule(OLD_BAR + " .sidebox.submit" + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .fancy-toggle-button" + NEVER + NEVER,
                 "position: static",
                 "float: none",
                 "flex: none",
                 "width: auto",
                 "height: auto",
                 "margin: 0",
                 "padding: 0")
          + "\n"
          + rule(OLD_BAR + " .sidebox .morelink" + NEVER + NEVER,
                 "position: static",
                 "width: auto",
                 "height: auto",
                 "margin: 0",
                 "padding: 0",
                 "font-size: 13px")
          + "\n"
          + rule(OLD_BAR + " .sidebox .morelink > a" + NEVER + NEVER + ",\n"
                 + OLD_BAR + " .fancy-toggle-button > a.option" + NEVER + NEVER,
                 "padding: 0 14px",
                 "font-size: 13px",
                 "font-weight: bold",
                 "line-height: 26px",
                 "width: auto",
                 "height: auto")
          + "\n"
          + rule(OLD_BAR + " .fancy-toggle-button > a.option.active" + NEVER + NEVER,
                 "display: block")
          + "\n/* the column of listings some front pages open at the left keeps its room */\n"
          + rule(OLD_HTML + "body.with-listing-chooser:not(.listing-chooser-collapsed) > .side"
                 + NEVER + NEVER, "margin-left: 148px")
          + "\n/* collapsed, that column is a strip of 15px with the listings cut off in it: gone, and\n"
            "   its room with it */\n"
          + rule(OLD_HTML + "body.with-listing-chooser.listing-chooser-collapsed .listing-chooser"
                 + NEVER + NEVER, "display: none")
          + "\n"
          + rule(OLD_HTML + "body.with-listing-chooser.listing-chooser-collapsed > .content"
                 + NEVER + NEVER, "margin-left: 5px")
          + "\n/* and the content takes the width the sidebar had */\n"
          + rule(OLD_BAR + " ~ .content" + NEVER + NEVER,
                 "margin-top: 0",
                 "margin-right: 5px",
                 "padding: 0")
          + "\n"
          + rule(OLD_HTML + "body:not(.with-listing-chooser):is(.listing-page:not(.profile-page), "
                 ".comments-page) > .content" + NEVER + NEVER, "margin-left: 5px")
          + "\n"
          + rule(OLD_LIST + "> .content > .spacer:has(> .sitetable)" + NEVER + NEVER + ",\n"
                 + OLD_LIST + ".sitetable.linklisting" + NEVER + NEVER,
                 "margin: 0",
                 "padding: 0")
          + "\n"
          + rule(OLD_HTML + ".commentarea :is(.menuarea, .panestack-title)" + NEVER + NEVER,
                 "margin-right: 10px")
          + "\n/* comments and the post's own text: two thirds of the window */\n"
          + rule(OLD_HTML + ".commentarea > .sitetable" + NEVER + NEVER + ",\n"
                 + OLD_HTML + ".comments-page .thing.link .usertext-body" + NEVER + NEVER,
                 "max-width: max(67vw, 60em)")
          + "\n"
          + rule(OLD_HTML + ".comments-page .thing .usertext-body > .md" + NEVER + NEVER,
                 "max-width: none")
          + "\n/* The list: 39px a post, picture or none -- 18 for the title, 15 for the details, and\n"
            "   the vote column no taller than the two. Every height is spelled out, as subreddit\n"
            "   themes set their own on each of these boxes. */\n"
          + rule(OLD_POST + NEVER + NEVER,
                 "margin: 0",
                 "padding: 2px 3px",
                 "min-height: 0",
                 "border: 0",
                 "border-bottom: 1px solid #666600",
                 "outline: 0")
          + "\n"
          + rule(OLD_POST + " > .midcol" + NEVER + NEVER,
                 "width: 32px",
                 "margin: 0 %dpx 0 2px" % (OLD_COUNT_W + 12),
                 "padding: 0",
                 "height: auto",
                 "min-height: 0")
          + "\n"
          + rule(OLD_POST + " > .midcol > .arrow" + NEVER + NEVER, "height: 11px")
          + "\n"
          + rule(OLD_POST + " > .midcol > .score" + NEVER + NEVER,
                 "margin: 0",
                 "padding: 0",
                 "font-size: 12px",
                 "line-height: 12px")
          + "\n"
          # flow-root keeps the entry beside the floats, as its own `overflow: hidden` did, and
          # lets the comment count stand outside it
          + rule(OLD_POST + " > .entry" + NEVER + NEVER,
                 "display: flow-root",
                 "overflow: visible",
                 "margin: 0",
                 "padding: 0",
                 "min-height: 0")
          + "\n"
          + rule(OLD_POST + " > .thumbnail" + NEVER + NEVER + ",\n"
                 + OLD_POST + " > .thumbnail > img" + NEVER + NEVER,
                 "width: 48px",
                 "height: 34px",
                 "min-height: 0",
                 "margin: 0",
                 "padding: 0",
                 "border: 0",
                 "object-fit: cover")
          + "\n"
          + rule(OLD_POST + " > .thumbnail" + NEVER + NEVER, "margin: 0 8px 0 0")
          + "\n"
          + rule(OLD_HTML + ".thing.link > .rank" + NEVER + NEVER, "display: none")
          + "\n/* first row: flair, title; second: details, site, buttons */\n"
          + rule(OLD_TOP + NEVER + NEVER,
                 "display: flex",
                 "flex-wrap: wrap",
                 "align-items: flex-start",
                 "gap: 0 8px",
                 "margin: 0",
                 "padding: 0",
                 "position: relative",
                 "isolation: isolate",
                 "background: #000000 none")
          + "\n"
          + rule(OLD_TOP + NEVER + NEVER + "::before",
                 "content: \"\"",
                 "order: 3",
                 "flex: 0 0 100%",
                 "height: 0")
          + "\n"
          + rule(OLD_TOP + " > p.title" + NEVER + NEVER + ",\n"
                 + OLD_TOP + " > ul.buttons" + NEVER + NEVER,
                 "display: contents")
          + "\n"
          + rule(OLD_TOP + " > p.title > *" + NEVER + NEVER,
                 "order: 1",
                 "margin: 0",
                 "line-height: 18px")
          + "\n"
          + rule(OLD_TOP + " > p.title > .linkflairlabel" + NEVER + NEVER,
                 "height: auto",
                 "margin: 2px 0 0",
                 "padding: 0 4px",
                 "font-size: 11px",
                 "line-height: 13px")
          + "\n"
          + rule(OLD_TOP + " > p.title > a.title" + NEVER + NEVER,
                 "flex: 1 1 0",
                 "min-width: 50%",
                 "padding: 0")
          + "\n"
          + rule(OLD_POST + " > .entry:hover a.title" + NEVER + NEVER,
                 "text-decoration: underline")
          + "\n"
          + "\n/* The comment count has a column between the votes and the picture. The link must stay\n"
            "   unpositioned, or its stretched ::after shrinks to it, so negative margins of the\n"
            "   same width as the item move it out of the box and leave the title where it was.\n"
            "   `43 comments` is one text: the word spacing breaks it after the number, and\n"
            "   ::first-line is the number. */\n"
          + rule(OLD_TOP + " > ul.buttons > li.first" + NEVER + NEVER,
                 "order: 0",
                 "position: static",
                 "flex: 0 0 %dpx" % OLD_COUNT_W,
                 "width: %dpx" % OLD_COUNT_W,
                 "height: 18px",
                 "padding: 0",
                 "margin: 0 0 0 -%dpx" % (OLD_COUNT_W + 8),
                 "overflow: visible")
          + "\n"
          + rule(OLD_POST + " > " + OLD_THUMB + " ~ .entry ul.buttons > li.first"
                 + NEVER + NEVER,
                 "margin: 0 56px 0 -%dpx" % (OLD_COUNT_W + 8 + 56))
          + "\n"
          + rule(OLD_COUNT + NEVER + NEVER + ",\n"
                 + OLD_COUNT + "%s:is(:hover, :focus-visible)" % (NEVER + NEVER),
                 "display: block",
                 "position: static",
                 "box-sizing: border-box",
                 "width: %dpx" % OLD_COUNT_W,
                 "height: 34px",
                 "margin: 0",
                 "padding: 1px 0 0",
                 "overflow: hidden",
                 "white-space: normal",
                 "word-spacing: %dpx" % OLD_COUNT_W,
                 "text-align: center",
                 "text-decoration: none",
                 "color: #cccc00",
                 "background: transparent none",
                 "font-size: 10px",
                 "font-weight: normal",
                 "line-height: 11px")
          + "\n"
          + rule(OLD_COUNT + ":not(.empty)" + NEVER + NEVER + "::first-line",
                 "color: %s" % YELLOW,
                 "font-size: 17px",
                 "font-weight: bold",
                 "line-height: 18px")
          + "\n"
          + rule(OLD_COUNT + ":visited" + NEVER + NEVER + ",\n"
                 + OLD_COUNT + ":visited" + NEVER + NEVER + "::first-line",
                 "color: %s" % DIM_YELLOW)
          + "\n/* no comments: the word alone, small, in the middle of the column */\n"
          + rule(OLD_COUNT + ".empty" + NEVER + NEVER, "padding: 11px 0 0")
          + "\n/* RES writes `(3 new)` into the same link: a third line, the others closer */\n"
          + rule(OLD_POST + ".res-hasNewComments > .entry ul.buttons > li.first > a.comments"
                 + NEVER + NEVER,
                 "padding: 0",
                 "line-height: 10px")
          + "\n"
          + rule(OLD_POST + ".res-hasNewComments > .entry ul.buttons > li.first > a.comments"
                 ":not(.empty)" + NEVER + NEVER + "::first-line",
                 "line-height: 16px")
          + "\n"
          + rule(OLD_COUNT + " > .newComments" + NEVER + NEVER,
                 "display: block",
                 "margin: -1px 0 0",
                 "text-align: center",
                 "word-spacing: normal",
                 "color: inherit",
                 "font-size: 8px",
                 "line-height: 8px")
          + "\n"
          + rule(OLD_TOP + " > p.tagline" + NEVER + NEVER,
                 "order: 5",
                 "display: block",
                 "margin: 0",
                 "padding: 0",
                 "font-size: 0",
                 "line-height: 15px")
          + "\n/* the words between age and author are bare text; at no size they are gone */\n"
          + rule(OLD_TOP + " > p.tagline > *" + NEVER + NEVER,
                 "font-size: 12px",
                 "line-height: 15px",
                 "vertical-align: top",
                 "margin: 0 8px 0 0")
          + "\n"
          + rule(OLD_TOP + " > p.tagline > :empty" + NEVER + NEVER, "margin: 0")
          + "\n"
          + rule(OLD_TOP + " > p.title > .domain" + NEVER + NEVER,
                 "order: 6",
                 "margin: 0 0 0 -8px",
                 "font-size: 12px",
                 "line-height: 15px")
          + "\n"
          + rule(OLD_TOP + " > p.title > .domain > a" + NEVER + NEVER,
                 "display: inline",
                 "vertical-align: baseline")
          + "\n"
          + rule(OLD_TOP + " > ul.buttons > li:not(.first)" + NEVER + NEVER,
                 "order: 7",
                 "margin: 0",
                 "padding: 0",
                 "line-height: 15px")
          + "\n"
          + rule(OLD_TOP + " > ul.buttons > li:not(.first) > a" + NEVER + NEVER + ",\n"
                 + OLD_TOP + " > ul.buttons > li:not(.first) > form > span > a" + NEVER + NEVER,
                 "display: inline-block",
                 "vertical-align: top",
                 "margin: 0",
                 "padding: 0 9px",
                 "line-height: 15px")
          + "\n"
          + rule(OLD_TOP + " > ul.buttons > li:not(.first) :is(form, span)" + NEVER + NEVER,
                 "margin: 0",
                 "padding-top: 0",
                 "padding-bottom: 0",
                 "line-height: 13px")
          + "\n"
          + rule(OLD_TOP + " > :not(p.title, p.tagline, ul.buttons, .expando-button)"
                 + NEVER + NEVER,
                 "order: 9",
                 "flex: 0 0 100%")
          + "\n"
          + rule(OLD_POST + " .expando" + NEVER + NEVER, "margin: 3px 0")
          + "\n/* a text post is on this site already; where subreddits mix, the details name its own */\n"
          + rule(OLD_POST + ":is(.self, [data-domain^=\"self.\" i]) > .entry .domain"
                 + NEVER + NEVER + ",\n"
                 + OLD_POST + " > .entry .domain:not(:has(> a:not(:is(:empty, "
                 ":-moz-only-whitespace))))" + NEVER + NEVER, "display: none")
          + "\n/* a click on the title opens the thread: the comments link lies over the row */\n"
          + rule(OLD_COUNT + ":not(.thing.promoted *)"
                 + NEVER + NEVER + "::after",
                 "content: \"\"",
                 "position: absolute",
                 "inset: 0",
                 "z-index: 1",
                 "background-color: #ffffff",
                 "mix-blend-mode: darken")
          + "\n"
          + rule(OLD_COUNT + ":not(.thing.promoted *)"
                 + NEVER + NEVER + ":visited::after",
                 "background-color: %s" % DIM_YELLOW)
          + "\n"
          + rule(OLD_TOP + " :is(.domain, .tagline a, .buttons > li:not(.first))"
                 + NEVER + NEVER + ",\n"
                 + OLD_TOP + " > :not(p.title, p.tagline, ul.buttons)" + NEVER + NEVER,
                 "position: relative",
                 "z-index: 2")
          + "\n/* the expando button is an empty box whose sprite the library strips; its ::after\n"
            "   gives the small box a larger area to hit */\n"
          + rule(OLD_HTML + ".thing.link .expando-button" + NEVER + NEVER,
                 "box-sizing: border-box",
                 "width: 13px",
                 "height: 13px",
                 "position: relative",
                 "background: #000000 none",
                 "border: 1px solid %s" % YELLOW,
                 "border-radius: 3px",
                 "cursor: pointer",
                 "text-align: center")
          + "\n"
          + rule(OLD_HTML + ".thing.link .expando-button" + NEVER + NEVER + "::before",
                 "content: \"+\"",
                 "display: block",
                 "color: %s" % YELLOW,
                 "font: bold 12px/11px Arial, sans-serif")
          + "\n"
          + rule(OLD_HTML + ".thing.link .expando-button" + NEVER + NEVER + "::after",
                 "content: \"\"",
                 "position: absolute",
                 "inset: -3px -6px")
          + "\n"
          + rule(OLD_HTML + ".thing.link .expando-button.expanded" + NEVER + NEVER + "::before",
                 "content: \"\\2212\"")
          + "\n"
          + rule(OLD_TOP + " > .expando-button" + NEVER + NEVER,
                 "order: 4",
                 "align-self: center",
                 "float: none",
                 "margin: 0 0 0 1px")
          + "\n/* A touch screen has little width and no mouse to wait for: the number of comments\n"
            "   alone, in a narrow column, no buttons (the thread has them), the flair among the\n"
            "   details. The word after the number is a line of no size; the column's box is wider\n"
            "   than the column, so that a long number stays centred on it. */\n"
          + "@media (hover: none) {\n"
          + rule(OLD_POST + " > .midcol" + TOUCH,
                 "margin: 0 %dpx 0 2px" % (OLD_TOUCH_W + 8))
          + "\n"
          + rule(OLD_TOP + " > ul.buttons > li.first" + TOUCH,
                 "flex: 0 0 %dpx" % (OLD_TOUCH_W + 12),
                 "width: %dpx" % (OLD_TOUCH_W + 12),
                 "margin: 0 -8px 0 -%dpx" % (OLD_TOUCH_W + 12))
          + "\n"
          + rule(OLD_POST + " > " + OLD_THUMB + " ~ .entry ul.buttons > li.first" + TOUCH,
                 "margin: 0 48px 0 -%dpx" % (OLD_TOUCH_W + 12 + 56))
          + "\n"
          + rule(OLD_COUNT + TOUCH,
                 "width: %dpx" % (OLD_TOUCH_W + 12),
                 "padding: 0",
                 "overflow: visible clip",
                 "word-spacing: %dpx" % (OLD_TOUCH_W + 12),
                 "font-size: 0",
                 "line-height: 0")
          + "\n"
          + rule(OLD_COUNT + ":not(.empty)" + TOUCH + "::first-line",
                 "font-size: 15px",
                 "line-height: 34px")
          + "\n"
          + rule(OLD_COUNT + ".empty" + TOUCH + "::before",
                 "content: \"0\"",
                 "font: bold 15px/34px Arial, sans-serif")
          + "\n"
          + rule(OLD_COUNT + ".empty:link" + TOUCH, "color: %s" % YELLOW)
          + "\n/* RES's `(3 new)`: small, under the number */\n"
          + rule(OLD_POST + ".res-hasNewComments > .entry ul.buttons > li.first > a.comments"
                 + TOUCH, "padding: 4px 0 0")
          + "\n"
          + rule(OLD_POST + ".res-hasNewComments > .entry ul.buttons > li.first > a.comments"
                 ":not(.empty)" + TOUCH + "::first-line",
                 "line-height: 17px")
          + "\n"
          + rule(OLD_COUNT + " > .newComments" + TOUCH,
                 "margin: 0",
                 "white-space: nowrap",
                 "line-height: 9px")
          + "\n/* stamps and a moderator's buttons stay */\n"
          + rule(OLD_TOP + " > ul.buttons > li:is(.share, .save-button, .report-button, "
                 ".crosspost-button, .viewSource,\n  "
                 ":has(> :is(.hide-button, .unhide-button, a.noCtrlF)))" + TOUCH,
                 "display: none")
          + "\n"
          + rule(OLD_TOP + " > p.title > .linkflairlabel" + TOUCH,
                 "order: 7",
                 "margin: 0")
          + "\n/* a post with no site name: the gap after the details is there already */\n"
          + rule(OLD_POST + ":is(.self, [data-domain^=\"self.\" i]) > .entry .linkflairlabel"
                 + TOUCH + NEVER, "margin: 0 0 0 -8px")
          + "\n/* The arrows are as low as with a mouse; what a finger hits is larger, up to the\n"
            "   middle of the score and the edges of the row. */\n"
          + rule(OLD_POST + " > .midcol > .arrow" + TOUCH,
                 "position: relative",
                 "z-index: 1")
          + "\n"
          + rule(OLD_POST + " > .midcol > .arrow" + TOUCH + "::after",
                 "content: \"\"",
                 "display: block",
                 "position: absolute",
                 "inset: -2px -3px -6px -10px",
                 "background: transparent none",
                 "border: 0")
          + "\n"
          + rule(OLD_POST + " > .midcol > .arrow:is(.down, .downmod)" + TOUCH + "::after",
                 "inset: -6px -3px -2px -10px")
          + "}\n"
          + "\n/* RES's page marker: a thin line with a small dim label, its gear kept */\n"
          + rule(OLD_HTML + ".NERPageMarker" + NEVER + NEVER,
                 "margin: 0",
                 "padding: 0",
                 "min-height: 0",
                 "border: 0",
                 "border-bottom: 1px solid #666600",
                 "border-radius: 0",
                 "background: #000000 none",
                 "color: %s" % DIM_YELLOW,
                 "font-size: 11px",
                 "line-height: 16px")
          + "\n"
          + rule(OLD_HTML + ".NERPageMarker a" + NEVER + NEVER,
                 "color: %s" % DIM_YELLOW,
                 "font-size: 11px",
                 "line-height: 16px")
          + "\n"
          + rule(OLD_HTML + ".NERPageMarker a%s:is(:hover, :focus-visible)" % (NEVER + NEVER),
                 "color: #000000")
          + "\n"
          + rule(OLD_HTML + ".NERPageMarker .gearIcon" + NEVER + NEVER,
                 "float: right",
                 "margin: 0 8px 0 0",
                 "padding: 0 4px",
                 "border: 0",
                 "outline: 0",
                 "background: transparent none")
          + "\n"
          + rule(wrap([OLD_HTML + ".NERPageMarker .gearIcon" + NEVER + NEVER + "::before",
                       OLD_HTML + ".NERPageMarker .gearIcon" + NEVER + NEVER + "::after"], 1),
                 "color: %s" % DIM_YELLOW,
                 "font-size: 12px",
                 "line-height: 16px",
                 "text-shadow: none")
          + "\n"
          + rule(OLD_HTML + ".NERPageMarker .gearIcon%s:is(:hover, :focus-visible)::after"
                 % (NEVER + NEVER),
                 "color: %s" % YELLOW)
          + "\n/* the row under the mouse: one ground for the row, so every box in it is clear, but\n"
            "   the title's box needs the same colour itself, as the darken blend stands on it */\n"
          + rule(OLD_POST + " > :is(.rank, .midcol, .entry, .child)" + NEVER + NEVER + ",\n"
                 + OLD_POST + " > .midcol > .score" + NEVER + NEVER + ",\n"
                 + OLD_TOP + " :is(p, ul, li, form, span, time, em, acronym, a, .expando-button)"
                 ":not(.expando *, :hover)" + NEVER + NEVER + ",\n"
                 + OLD_TOP + " :is(p, ul, li, form, span, time, em, acronym):not(.expando *, a *)"
                 + NEVER + NEVER,
                 "background-color: transparent")
          + "\n"
          + "@media (hover: hover) {\n"
          + rule(OLD_POST + ":hover" + NEVER + NEVER + ",\n"
                 + OLD_POST + ":hover > .entry" + NEVER + NEVER + ",\n"
                 + OLD_LIST + ".thing.link:hover > .entry > .top-matter" + NEVER + NEVER,
                 "background-color: #2a2a00")
          + "}\n"
          + "\n/* the buttons wait for the mouse, where there is one */\n"
          + "@media (hover: hover) {\n"
          + rule(OLD_POST + ":not(:hover, :focus-within) > .entry "
                 "ul.buttons > li:not(.first, .stamp, :has(> .stamp))" + NEVER + NEVER,
                 "opacity: 0")
          + "}\n",
          domains=["old.reddit.com"]),
    style("site: nikkansports.com",
          rule(wrap(EVERY), "font-size: 30px") + "\n" + rule("h1", "font-size: 40px"),
          domains=["nikkansports.com"]),
]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
outs = [os.path.join(ROOT, "src", "background", "fork-default-styles.json")]
if "--tmp" in sys.argv:
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    outs.append(os.path.expanduser("~/tmp/stylus-library_%s.json" % stamp))
for out in outs:
    with open(out, "w", encoding="utf-8") as f:
        json.dump(styles, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(out)
