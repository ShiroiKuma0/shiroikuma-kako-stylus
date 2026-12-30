#!/usr/bin/env python3
"""Behavioural test for the fork's preinstalled style library.

Builds .scratch/verify.html -- a fixture page that fights back the way real sites do: its own
Font Awesome and Material Icons, a hand-rolled icon font, a narrow article column, grey dividers,
and a set of `!important` rules at class and id specificity trying to stay white.  The library's
global styles are injected over it and the resulting computed styles are asserted.

Run the page in both engines:

  chromium --headless --disable-gpu --no-sandbox --virtual-time-budget=3000 \\
    --dump-dom "file://$PWD/.scratch/verify.html"
  firefox --headless --profile "$PWD/.scratch/ffprof" --window-size=1000,900 \\
    --screenshot "$PWD/.scratch/verify-gecko.png" "file://$PWD/.scratch/verify.html"

Gecko is the engine that ships, so its answer is the one that counts.

Hover is tested too.  A headless run cannot move a mouse, so every `:hover` in the injected sheets
is rewritten to the class `.sk-hover` — a pseudo-class and a class weigh the same, (0,1,0), so the
cascade is byte-for-byte the one a real hover resolves — and the elements meant to be under the
mouse carry that class in the markup.  `:focus-visible` becomes `.sk-focus` the same way.  Nothing
else in the fixture is touched by the rewrite.
"""
import html, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lib_path = os.path.join(ROOT, "src", "background", "fork-default-styles.json")
lib = json.load(open(lib_path, encoding="utf-8"))
# Only the global styles apply on an arbitrary page — and only the ones shipped enabled.
globals_ = [s for s in lib if not s["sections"][0]["domains"] and s["enabled"]]
disabled = [s["name"] for s in lib if not s["enabled"]]
# Allowlisted styles reach only their listed sites. They are still injected here, because this
# fixture tests what the CSS *does*; where it applies is decided by inclusions, not by the rules.
allowlisted = [s["name"] for s in lib if s.get("overridden")]

sheets = "\n".join(
    '<style data-name="%s" data-rules="%d">%s</style>'
    % (html.escape(s["name"]), s["sections"][0]["code"].count("{"),
       s["sections"][0]["code"].replace(":hover", ".sk-hover").replace(":focus-visible", ".sk-focus"))
    for s in globals_
)

PAGE = """<!doctype html><meta charset="utf-8"><title>verify</title>
<style id="page">
  /* a plausible site, including the `!important` fights that broke earlier versions */
  /* the forum.mobilism.org pattern: a light wallpaper on <body> that black paints behind */
  body { font-family: Georgia, serif; line-height: 1.8; color: #333;
         background: #fff linear-gradient(#ccc, #e8e8e8); }
  .row, .interaction, .touch-feedback, .toggle-container { background: #fff; }
  .toggle-bar { width: 30px; height: 12px; background-color: rgb(30, 80, 130); }
  .toggle-knob { width: 16px; height: 16px; background-color: rgb(62, 166, 255); }
  .fa { font-family: "Font Awesome 6 Free"; font-weight: 900; line-height: 1; }
  .material-icons { font-family: "Material Icons"; }
  .navIcon { font-family: "SiteIcons"; }
  /* a video player's transport bar: the icon-font codepoint is drawn on the ::before of the
     CONTROL itself, under class names that say nothing at all -- play-control, mute-control */
  .pl-control { position: relative; width: 36px; height: 36px; display: inline-block; }
  .pl-control.pl-button::before { position: absolute; top: 50%; left: 50%;
      content: "\\e605"; font-family: "PlayerIcons", sans-serif; font-size: 24px; }
  /* ...and the element side of it: the font is declared on the ELEMENT and the knob drawn in a
     ::before that inherits it, which is why `vjs-` is on the sans blanket's exclusion list */
  .vjs-volume-level { font-family: "VideoJS"; }
  .vjs-volume-level::before { content: "\\f116"; }
  /* ...while a pseudo the page gave no font of its own is prose decoration, and must still come
     out Arial -- by inheritance from its originating element, not from a rule of ours */
  .pullquote::before { content: "\\201C"; }
  .card { line-height: 1.6; background: #ffffff !important; border: 2px solid #d0d7de; }
  #sidebar { background: #ffffff !important; }
  .whiteBar { background: #ffffff !important; }
  .article { max-width: 320px !important; }
  /* the substack.com pattern: a centred column pinned by width, not max-width */
  .fixedCol { width: 300px; margin: 0 auto; }
  .glossBtn { background-image: linear-gradient(#fff, #ddd); }
  a { color: #0066cc; }
  a.styled { color: #0066cc !important; }
  .cta { background: #00cfff !important; color: #fff !important; border: 1px solid #000; }
  /* the alza.cz cookie pattern: the "accept" action is an <a>, not a <button> */
  .cookieAccept { background: #00cfff !important; color: #003 !important; border-radius: 6px; }
  hr { border: 0; border-top: 1px solid #d0d7de; }
  input.q { background: #fff !important; color: #111 !important; border: 1px solid #ccc; }
  img { max-width: 100%; }
  /* the alza.cz carousel pattern: a transparent ::before overlay inside a stacking context,
     used for a hover shade. Painting it black covers everything beneath it. */
  .tile { position: relative; isolation: isolate; width: 120px; height: 80px; }
  .tile::before { content: ""; position: absolute; inset: 0; background: transparent; }
  /* a transparent full-width host pinned to the bottom, the alza.cz #fixedBottom pattern */
  .pageOverlay { position: fixed; bottom: 0; width: 100%; height: 40px; pointer-events: none; }
  /* the other layer that blanks a page outright, and the one ui: overlays cannot reach: a payment
     SDK parks a transparent full-viewport iframe at the top of the stack, waiting for a card
     challenge that may never come. Black, it is an opaque sheet nothing can be above. */
  .payFrame { position: fixed; inset: 0; width: 100%; height: 100%; z-index: 2147483647;
              border: 0; }
  /* the layer that blanks a page outright: empty, click-through, the size of the viewport, and
     left in the DOM for a toast that never comes or a gate already dismissed, and named
     nothing a style could match */
  .toastHost { position: fixed; inset: 0; z-index: 1060; pointer-events: none; }
  /* ...and the same layer wearing the one attribute that used to spare it. A slide-over drawer
     keeps its scrim in the DOM shut, hidden from the accessibility tree with aria-hidden, and a
     marketplace parks fourteen of them at once. ICONS carries that attribute because a
     decorative icon does, so every one was spared and the page went black under the first. */
  .drawerScrim { position: fixed; inset: 0; z-index: 4000; pointer-events: none; }
  /* a dialog's SHELL: the role on a fixed, inset-0, click-through layer holding the shut panel
     and the tab that opens it, both fixed themselves. Its ground is the scrim, nothing at rest.
     Painted, it is the sheet above with a widget inside it, and :empty cannot see it. */
  .leadShell { position: fixed; inset: 0; z-index: 999; pointer-events: none; }
  .leadShell.is-active { background-color: rgba(0, 0, 0, .4); }
  .leadPanel { position: fixed; top: 50%; right: 24px; width: 200px; opacity: 0;
               pointer-events: none; background-color: #fff; }
  .leadTab { position: fixed; top: 50%; right: 4px; pointer-events: auto; }
  /* ...and a dialog WINDOW, a panel the page grounded white, with its own heading and close
     button, and one built of nothing but divs */
  .dialogWin, .dialogDivs { background-color: #fff !important; padding: 24px; }
  /* a product tile, and the two ways it turns black. The whole-card click target is one <a>
     laid over the tile showing nothing of its own -- and NOT :empty, because the accessible name
     is a text node with a data element beside it. The cover under it is stacked behind the page
     with z-index:-1, which works only while every ancestor is transparent. */
  .tileCard { position: relative; display: block; width: 160px; }
  .cardLink { position: absolute; top: 0; left: 0; width: 100%; height: 100%;
              font-size: 0; color: transparent; background-color: transparent; }
  .cardCover { position: relative; z-index: -1; display: block; background: #ffffff; }
  /* a daily's opener photo: the click target is one <a> laid across the picture, its own
     background a transparent 1x1 GIF, holding nothing but the gallery badge in its corner. It
     shows the photo at rest and must go on showing it with the mouse over it. */
  .openerFoto { position: relative; width: 320px; height: 180px; }
  .openerFoto .overlap { position: absolute; top: 0; left: 0; z-index: 2; width: 100%;
      height: 100%; background: url("data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7") repeat; text-decoration: none; }
  .moreGallery { position: absolute; bottom: 1rem; right: 1rem; z-index: 10; display: flex; }
  .moreGallery u { background: #122E5Be5; color: #fff; padding: .5rem; }
  /* the same tile, hovered, with a title link beside the cover; and the two shapes the card
     link deliberately leaves alone: a pill link and a wordmark, each beside a picture */
  .pillLink { background: #00cfff !important; }
  /* a discussion site's feed: the same stretched link across every post, the preview a web
     component with its picture in a shadow root, the avatar an inline <svg> -- no picture in the
     light DOM anywhere for the sibling test to find. And a crosspost card, whose own stretched
     link has nothing but <div>s beside it. */
  .feedPost, .xCard { position: relative; display: block; width: 300px; }
  x-sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  /* a carousel's nav: one absolutely-positioned strip stretched over the whole viewport of the
     carousel, click-through so the photo underneath stays reachable, holding the prev and next
     buttons and nothing else. Painted, it boards the photo up. */
  .carShell { position: relative; width: 160px; height: 90px; }
  .carNavs { position: absolute; inset: 0; z-index: 9; pointer-events: none; }
  .carNav { pointer-events: auto; }
  /* the OTHER layer over the same carousel: the one you drag. An absolutely positioned
     `overflow-x: scroll` box laid across the picture, holding one oversized empty spacer and
     nothing else, so that dragging it scrolls and the slides follow. It is chrome that is not a
     control -- nothing in it draws, and the point of the whole arrangement is that the picture
     shows through. */
  .dragLayer { position: absolute; inset: 0; z-index: 2; overflow-x: scroll; overflow-y: hidden; }
  .dragSpacer { width: 200%; height: 100%; }
  /* the same shape with something of its own to say — a row that is not only chrome — and the
     same shape with no picture beside it. Both must keep their ground. */
  .actionRow { display: flex; }
  /* a value bar: a track, and inside it an empty filled part whose width IS the reading.
     Substack's volume slider, hashed class and all, plus its seek bar */
  .volumeBar-N1rUCF { background-color: #d0d0d066; width: 0; height: 4px; position: relative;
      overflow: hidden; transition: width .3s ease-in-out; }
  .volRow.hovered .volumeBar-N1rUCF { width: 100px; }
  .volumeLevel-VDMLnw { background-color: #fff; height: 4px; }
  .timelineTrack { background-color: #d0d0d066; width: 300px; height: 4px; position: relative; }
  .progress-K0IenH { background-color: #fff; position: absolute; inset: 0 auto 0 0; width: 40%; }
  /* a video player: role=button around the <video>, with the poster frame drawn as a background
     image on the button that covers it until you press play */
  .playerRoot { position: relative; width: 320px; height: 180px; border-radius: 8px; }
  .videoPlaceholderWithPoster { width: 320px; height: 180px; border-radius: 8px;
      background: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==") center/cover; }
  /* ...and the layers a player stacks over that picture. The caption layer is pinned across the
     film and holds the cue window; the transport bar runs along the bottom and holds controls */
  .capLayer { position: absolute; inset: 0 0 1em 0; pointer-events: none; }
  .cueWindow { position: absolute; inset: 0; margin: 1.5%; }
  .cueBox { background-color: rgba(0, 0, 0, .8); color: #fff; }
  .transportBar { position: absolute; left: 0; right: 0; bottom: 0; height: 24px;
      background-color: rgba(43, 51, 63, .7); }
  /* ...and the layer a broadcaster's player lays over the whole film: inset 0, the size of the
     player, holding a top bar and a bottom bar with the actual buttons two levels down. Its own
     ground must go -- painted, the film plays behind a black rectangle -- while the bars inside
     it, which hold their controls as children, keep theirs. */
  .ovLayer { position: absolute; inset: 0; z-index: 2; }
  .ovBar { position: absolute; left: 0; right: 0; height: 20px;
      background-color: rgba(16, 22, 34, .8); }
  .ovBar.is-top { top: 0; }
  .ovBar.is-bottom { bottom: 0; }
  /* a seek bar under CSS-in-JS hashes: no name a list could match, so only role=slider says this
     box carries a number. Its parts are empty boxes whose width IS the reading and whose colour
     is the only thing that renders them -- the page already made them legible on its own track. */
  .ctpl_178sn8c1 { position: relative; width: 300px; height: 4px; }
  .ctpl_9vxwfz1 { background-color: rgba(255, 255, 255, .3); height: 4px; }
  .ctpl_1gmgbia3 { background-color: rgb(170, 170, 170); height: 4px; width: 60%; }
  .ctpl_1gmgbia2 { background-color: rgb(255, 255, 255); height: 4px; width: 40%; }
  /* ...and the SAME player with no name to go on: role=button on the box carrying the poster,
     under a CSS-in-JS hash, with the real <button> for the play arrow inside it. A control never
     nests a control, so the role is on a surface. */
  .ctpl_6uqqq21 { position: absolute; width: 320px; height: 180px;
      background: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==") center/cover; }
  /* a thumbnail card: an aspect-ratio box holding an absolutely-positioned <picture>, and beside
     it a chain of boxes each holding exactly one box, reaching a badge row at the bottom edge */
  .thumbFrame { position: relative; width: 216px; height: 122px; }
  .thumbPic { position: absolute; inset: 0; }
  .thumbOver { position: absolute; inset: 0; }
  .thumbMid { position: relative; width: 200px; height: 106px; }
  .thumbRow { position: absolute; bottom: 0; height: 24px; }
  .thumbBadge { background-color: rgba(16, 22, 34, .8); color: #fff; }
  /* a page with a background film: <body> holds the <video>, so its other children are the
     page's own content and not layers over a picture */
  .bgFilm { position: fixed; inset: 0; width: 100%; height: 100%; }
  .pageBlock { background-color: #fff; }
  /* the CSS-triangle idiom: two transparent borders and one coloured */
  .playArrow { width: 0; height: 0; border-top: 9px solid transparent;
               border-bottom: 9px solid transparent; border-left: 15px solid #fff; }
  /* an emotion-hashed wordmark: an empty link whose whole content is a background image, and
     not one word in the class for the picture vocabulary to match */
  .css-1qz4h9b { display: block; width: 150px; height: 32px;
                 background: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==") no-repeat; }
  /* the standard "make this icon white": a filter repaints the element's own background too */
  .dlGlyph { filter: brightness(0) invert(1); }
  /* Material UI's clickable: the ripple layer is the LAST child and covers the item's own
     label, so painting it hides the label. alza.cz's category sidebar, all 24 rows of it. */
  .MuiButtonBase-root { position: relative; display: block; width: 200px; }
  .MuiTouchRipple-root { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
  .gradientBar { background-image: linear-gradient(#fff, #eee) !important; height: 8px; }
  .spriteIcon { background-image: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="); }
  /* the jisho.org pattern: a logo drawn as a background behind text that is then hidden */
  /* the vBulletin pattern: a tiled gradient strip on a table cell that holds text */
  td.thead { background-image: linear-gradient(#6989b4, #4a6d99); }
  .brandLogo { background-image: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="); display: block; width: 88px; height: 42px; text-indent: -9999px; }
  /* reCAPTCHA's footer controls: an empty <button> whose entire label is a background
     image, drawn as black ink on transparency */
  .rc-button { background: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==") no-repeat center; width: 48px; height: 48px; }
  /* reCAPTCHA's privacy badge: an empty div whose whole content is a logo, and nothing
     in the icon vocabulary comes near the word "logo" */
  .siteLogo { background-image: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="); width: 44px; height: 44px; }
  .iconClass { background-image: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="); width: 48px; height: 48px; }
  /* the same icon control the way a webmail's classic skin writes it: an <a> carrying the
     sprite, a role, and ONE SPACE — which is content to Level 3's `:empty`. The width and
     the zero padding are the skin's, so the fixture can see ours arriving or not. */
  .skinBtn { background: url("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==") no-repeat center;
             display: inline-block; width: 42px; height: 32px; padding: 0; }
  /* the floating-label field: an opaque label inset over the input, the Piano pattern */
  .fieldGroup { position: relative; display: block; width: 260px; }
  /* the room the site made for its leading envelope — ours must not shrink it */
  .fieldGroup input { padding-left: 34px; }
  /* a search box whose magnifier is the submit BUTTON laid over the start of the field */
  .glassForm { position: relative; width: 260px; }
  .glassForm button { position: absolute; left: 0; top: 0; width: 30px; height: 30px; }
  .glassForm input { padding-left: 40px; }
  .floatLabel { position: absolute; inset: 11px 0 0 3px; background: #ffffff; }
  .plainSpan { background: #eeeeee; }
  /* a sports federation's results board: the winner of each bout is an empty span in a cell
     carrying a red gradient, and the head-to-head record is a row of circles, hollow for a win
     and filled for a loss. No class on the bar at all, and the circles' classes name nothing. */
  .boutWin span { display: block; height: 26px;
      background: linear-gradient(0deg, #94080d 0%, #f00621 50%, #94080d 100%); }
  .siro, .kuro { display: block; width: 18px; height: 18px; border-radius: 9px;
      border: 1px solid #2c2c2c; margin: 0 auto; }
  .kuro { background: #2c2c2c; }
  /* an icon drawn through a mask: an empty inline box whose GROUND is the ink. One spelling takes
     the ink from the text colour, the other names a grey chosen for a white page. */
  .tb-icon { display: inline-block; width: 20px; height: 20px; background-color: currentColor;
      mask-image: linear-gradient(#000, #000); }
  .tb-icon--grey { background-color: #54595d; }
  .tb-iconLabel { background-color: #ffffff; }
  /* ...and the empty boxes around them, white on the page, whose sweep must stay */
  .boardCell { background: #ffffff; }
  /* a book scan and its transcription: the layer is laid over the picture at the scan's own
     resolution, and every word of it is transparent because the picture is already showing them */
  .scanPage { position: relative; background: #fefdeb; width: 200px; height: 120px; }
  .scanPage > img { position: absolute; inset: 0; width: 100%; height: 100%; }
  .BRtextLayer { position: absolute; top: 0; left: 0; transform-origin: 0 0;
      pointer-events: none; color: transparent; z-index: 2; }
  .BRparagraphElement { position: absolute; margin: 0; }
  .scanCaption { position: absolute; bottom: 0; background: #ffffff; color: #333; }
  .pdfPage { position: relative; }
  .text-layer { position: absolute; inset: 0; color: transparent; }
  /* the design tokens a Tailwind v4 site declares, and a shadow-DOM widget then reads by
     inheritance — `:root` inside a shadow stylesheet matches nothing, so the value it sees is
     this one, which is why moving it here reaches inside the sealed tree */
  :root { --foreground: #0a0a0a; --muted-foreground: #737373; }
  /* Pharos declares its tokens on :root as well, and reads them from inside shadow roots */
  :root { --pharos-color-interactive-secondary: hsl(0, 0%, 0%);
          --pharos-button-color-base-secondary-text-base: hsl(0, 0%, 0%);
          --pharos-button-color-base-primary-text-base: hsl(0, 0%, 100%);
          --pharos-button-color-base-primary-background-base: hsl(0, 100%, 30%); }
  /* Audible declares its light theme on :root and again on every light scope */
  :root, .light { --csstools-color-scheme--light: initial; --adbl-primary-fill: #010e19;
          --adbl-link: #0e5b9b; --adbl-surface: #ffffff; --adbl-accent: #ffa000; --adbl-on-accent: #010e19; }
</style>
__SHEETS__
<body>
  <div class="card" id="card">
    <p id="para">Body copy here.</p>
    <i class="fa fa-user" id="icon-fa" aria-hidden="true"></i>
    <span class="material-icons" id="icon-mat">search</span>
    <span class="navIcon" id="icon-nav"><span id="icon-child">child</span></span>
    <svg id="icon-svg" width="16" height="16"><rect width="16" height="16"/></svg>
    <i id="italic">genuinely italic prose</i>
    <a href="https://example.com/unvisited-xyz" id="link"><span id="link-span">link text</span>
      <i class="fa fa-star" id="link-icon"></i></a>
    <a href="https://example.com/o" class="styled" id="link-styled">page-important link</a>
    <button id="btn">Press</button>
    <button class="cta" id="cta">Rozum&iacute;m</button>
  <input type="submit" id="submit" value="Search">
  <a class="cookieAccept" id="jslink" href="javascript:acceptAll();">Rozum&iacute;m</a>
  <a class="btn-primary" id="clslink" href="/x">Podrobn&eacute; nastaven&iacute;</a>
    <input id="inp" class="q" placeholder="type">
    <textarea id="ta" placeholder="type more"></textarea>
    <hr id="rule">
    <pre id="pre"><code id="code">const <span id="code-span">x</span> = 1;</code></pre>
  </div>
  <div id="sidebar">sidebar</div>
  <div class="whiteBar" id="whitebar">top bar</div>
  <div class="article" id="article">a narrow article column</div>
  <div class="fixedCol" id="fixedcol">a column pinned by width</div>
  <button class="glossBtn" id="gloss">Search</button>
  <div class="tile" id="tile"><img id="tileimg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="></div>
  <div class="pageOverlay" id="overlay"></div>
  <!-- a component library's clickable, ripple layer last: MUI, Vuetify and Angular Material all
       build it as a transparent, pointer-events:none span laid over the item's own content -->
  <a class="MuiButtonBase-root MuiListItemButton-root" id="muiItem" href="#"
    ><span class="MuiListItemText-primary" id="muiLabel">Alza dny</span
    ><span class="MuiTouchRipple-root" id="muiRipple"></span></a>
  <!-- the other sense of the word: Material Components Web marks the button ITSELF, and that is
       a surface which must keep its ground rather than a layer to see through -->
  <button class="mdc-button mdc-ripple-upgraded" id="mdcBtn">Buy</button>
  <!-- a picture drawn as an empty box: logo, badge, sprite, avatar, flag -->
  <div class="siteLogo" id="logoDiv"></div>
  <!-- an icon control: empty, and its background image is the only label it has -->
  <button class="rc-button rc-button-reload" id="iconBtn" title="Get a new challenge"></button>
  <!-- the other kind of icon control: the glyph is drawn with `color`, so its ground
       must stay black or a yellow glyph would land on mid grey -->
  <button class="iconClass" id="iconClsBtn" title="Close"></button>
  <!-- the same control written as a classic skin writes it: the picture IS the label and the
       box holds one U+0020, which `:empty` counts as content. And the class says "button", so
       it is the LINK-button blanket at (2,1,1) that reaches it, above anything the control
       rules can say — which is why the strip and the padding are split out of that blanket. -->
  <div class="skinToolbar">
  <a class="skinBtn button reply" id="wsBtn" role="button" href="#" title="Reply"> </a>
  <!-- ⚠ ...and beside it the one button in that row that holds a real WORD, which the skin
       pushes out of its own box with `text-indent: -5000px`. No selector can see a property's
       value, so it is reached by the company it keeps: a toolbar is built from one kind of
       thing, and a control next to a blank control is an icon button too. -->
  <a class="skinBtn button archive" id="toolbarWordBtn" role="button" href="#"
     title="Archive this message"><span class="inner">Archive</span></a>
  <a class="skinBtn button mark" id="wsBtn2" role="button" href="#" title="Mark"> </a>
  </div>
  <!-- ...and the same link carrying a real word with no icon button beside it, which still
       loses its gloss and takes the padding the pill's rounded ends need -->
  <a class="skinBtn button archive" id="wordBtn" href="#">Archive</a>
  <!-- ...and the greedy case the neighbour test must NOT catch: an empty <span> is not a
       control, so the labelled button beside it is just a labelled button -->
  <span id="plainGap"></span>
  <a class="skinBtn button save" id="spanNeighbourBtn" role="button" href="#">Save</a>
  <!-- a floating-label field: the label FOLLOWS its input, because that is what makes
       `input:not(:placeholder-shown) + label` expressible, and is laid back over the input's own
       text line. unherd.com's registration box, where painting it swallowed every keystroke. -->
  <p class="fieldGroup" id="fieldGroup"><input id="flInput" type="text" value="typed text"
    ><span class="floatLabel" id="flLabel"><i class="mailIcon" id="flIcon"></i>Email address</span></p>
  <!-- ... while a span that follows no control is ordinary content and keeps its ground -->
  <!-- the leading icon is not always a span or an <i>: a search form's magnifier is as often
       its submit <button>, after a row of hidden inputs that draw nothing -->
  <form class="glassForm" id="glassForm" action="#"><input type="hidden" name="a" value="1"
    ><input type="hidden" name="b" value="2"><button type="submit" id="glassBtn"><svg
    width="16" height="16"><circle cx="8" cy="8" r="6"/></svg></button><input id="glassInp"
    type="text" value="typed text"></form>
  <div id="plainWrap"><input type="hidden" name="c" value="3"><input id="plainInp" type="text" value="nothing beside me"></div>
  <span class="plainSpan" id="plainSpan">not a field label</span>
  <!-- a results board: the marks are empty spans in cells, and their colour is the result -->
  <table class="board"><tr class="boutWin"><td id="winCell"><span id="winBar"></span></td
    ><td class="boardCell" id="lossCell"></td></tr>
    <tr><th id="recCell"><span class="siro" id="siroMark"></span></th
    ><td><span class="kuro" id="kuroMark"></span></td
    ><td><div class="boardCell" id="cellDiv"></div></td></tr></table>
  <!-- mask icons: in a button, in a link, and in the label that follows a hidden checkbox (the
       menu toggle, which the floating-label repair would otherwise clear) -->
  <p><button id="maskBtn"><span class="tb-icon" id="maskIcon"></span></button>
    <a href="#m" role="button" id="maskLink"><span class="tb-icon tb-icon--grey" id="maskGrey"></span></a>
    <i class="tb-icon" id="maskI"></i></p>
  <div><input type="checkbox" id="maskCheck"><label for="maskCheck" id="maskLabel"><span
    class="tb-icon tb-icon--grey" id="maskInLabel"></span></label></div>
  <div><input type="search" id="maskField"><span class="tb-icon tb-icon--grey" id="maskGlass"></span></div>
  <div><input type="radio" id="maskRadio"><span class="tb-icon tb-iconLabel" id="radioFace"></span></div>
  <!-- ...and a box that names itself an icon but holds words is a surface like any other -->
  <p><span class="tb-iconLabel" id="iconWords">Edit</span></p>
  <!-- an empty span outside a cell is not a mark, and keeps the sweep -->
  <p><span class="boardCell" id="looseSpan"></span></p>
  <!-- a scanned page and the transcription laid over it: BookReader's spelling, sized to the scan
       and scaled down onto it, every word invisible so the picture underneath can be read -->
  <div class="scanPage" id="scanPage"><img id="scanImg"
      src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
    ><div class="BRPageLayer BRtextLayer" id="textLayer" lang="cs" dir="ltr"
      style="width:2700px; height:4696px; transform:scale(0.24,0.24)"
      ><p class="BRparagraphElement" id="ocrPara" style="left:184px; top:290px; font-size:106px"
        ><span class="BRlineElement" id="ocrLine" style="line-height:112px"
          ><span class="BRwordElement" id="ocrWord" style="letter-spacing:-13px">BIBLIOTHÉKA</span
          ></span></p></div
    ><div class="scanCaption" id="scanCaption">Page 4 of 639</div></div>
  <!-- PDF.js writes the same layer over a <canvas>, spells it with a hyphen, and puts the face
       on every span inline — which is the half of the metrics an exclusion can actually keep -->
  <div class="pdfPage" id="pdfPage"><canvas id="pdfCanvas" width="8" height="8"></canvas
    ><div class="text-layer" id="pdfTextLayer"><span id="pdfWord"
      style="font-family:serif; transform:scaleX(0.83)">Chapter</span></div></div>
  <!-- a map's legend: each key is a blank span whose inline colour IS the content. Both parser
       shapes -- bare non-breaking spaces, and each space wrapped in a child span -- and the
       named form the same site's other legend template writes -->
  <p><span id="keyLegacy" style="border:none; background-color:#94C5DE; color:#94C5DE;">&nbsp;&nbsp;&nbsp;&nbsp;</span>&nbsp;Democratic
     <span id="keyParsoid" style="border:none; background-color:#CA0020; color:#CA0020;"><span id="keyEntity">&nbsp;</span><span>&nbsp;</span></span>&nbsp;Republican
     <span class="legend-color mw-no-invert" id="keyNamed" style="background-color:#D3D3D3; color:black; print-color-adjust: exact;">&nbsp;</span>&nbsp;No election</p>
  <!-- a colour-coded results cell, with the candidate's name a link, and a party stripe cell
       beside it that is empty by construction -->
  <table><tr><td id="cellPair" style="color:black;background-color:#B0CEFF"><a id="cellLink" href="/c">Candidate</a> 45.9%</td
    ><td id="cellPairHov" style="color:black;background-color:#FFB6B6"><a class="sk-hover" id="cellLinkHov" href="/d">Hovered</a></td
    ><td id="stripeCell" style="background-color:#0671B0; width:5px"></td></tr></table>
  <!-- ...and the three neighbours that must stay painted: a framework container written with an
       inline style object, a Google-Docs paste (`background-color:transparent` on every span, and
       the ink black), and a highlight that wrote a ground and no ink -->
  <div id="divPair" style="background-color:#ffffff; color:#333333"><p id="divPairText">a whole panel</p></div>
  <p><span id="gdocs" style="font-size:11pt;font-family:Arial;color:#000000;background-color:transparent;font-weight:400;">pasted from a document</span>
     <span id="hilite" style="background-color:#ffff00">highlighted words</span></p>
  <!-- a widget sealed in a shadow root: nothing we inject reaches inside it, so the only route
       is what inherits through the host — which is what `ui: design tokens` exists for -->
  <div id="shadowHost"></div>
  <div id="phShadow"></div>
  <!-- Audible's design system: a theme host and a light scope, both redeclaring the tokens, and a
       widget reading them in its shadow root -- one of them through the csstools light-dark()
       polyfill, which picks its dark half when the scheme property is emptied -->
  <adbl-theme mode="light" id="adTheme"><adbl-style-scope class="light" id="adScope">
    <div id="adShadow"></div></adbl-style-scope></adbl-theme>
  <!-- a wordmark drawn as inline SVG in a hard-coded near-black, and an icon SVG in a plain link -->
  <a class="ui-header-logo" id="svgLogoA" href="#"><svg id="svgLogo" role="img" width="40" height="20">
    <path fill="#212325" d="M0 0h40v20H0z"/></svg></a>
  <a href="#" id="svgIconA"><svg id="svgIcon" width="16" height="16"><path d="M0 0h16v16H0z"/></svg></a>
  <a class="header-logo" href="#"><svg id="svgLogoIcon" class="octicon octicon-mark" width="16" height="16">
    <path d="M0 0h16v16H0z"/></svg></a>
  <!-- an extension's in-page overlay, positioned and sized with inline styles -->
  <div id="inlineMark" style="position:absolute;width:41px;height:12px;border:1px solid yellow"></div>
  <div class="gradientBar" id="gradbar"></div>
  <span class="spriteIcon" id="sprite"></span>
  <h1 class="logoWrap"><a class="brandLogo" id="logo" href="#">Jisho</a></h1>
  <table><tr><td class="thead" id="thead">Forum header cell</td></tr></table>
  <div class="gradientBar" id="gradbar-ws">   </div>
  <img id="img" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==">
  <img id="filtIcon" class="dlGlyph" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==">
  <div class="toastHost" id="toastHost"></div>
  <!-- the same sheet, hidden from the accessibility tree: still a sheet. And beside it the icon
       that attribute exists to protect, which says icon by NAME and keeps its ground. -->
  <div class="drawerScrim" id="drawerScrim" aria-hidden="true"></div>
  <span class="spriteIcon" id="ariaSprite" aria-hidden="true"></span>
  <!-- a dialog's shell, only boxes inside -- the panel, the tab, its own <style> -- so it is
       unpainted; a dialog window whose heading and close button say it is the window, so it
       keeps its ground; and the trade-off, a window built of divs alone -->
  <div class="leadShell" id="leadShell" role="dialog" aria-modal="true" tabindex="-1"
    ><style>.leadShell .never { color: inherit; }</style
    ><div class="leadPanel" id="leadPanel"><div><h4>An offer worth your attention</h4
      ><input placeholder="Your phone number"></div></div
    ><div class="leadTab" id="leadTab"><div id="leadTabBtn" role="button">Call me</div></div></div>
  <div class="dialogWin" id="dialogWin" role="dialog" aria-modal="true"
    ><button id="dialogClose">&times;</button><h2>Are you sure?</h2><div><p>Body</p></div></div>
  <div class="dialogDivs" id="dialogDivs" role="dialog"
    ><div class="hd">Title</div><div class="bd" id="dialogDivsBody">Body</div></div>
  <!-- the same shape declaring itself NON-modal: a floating window over a live page, a component
       library's cookie notice, and it keeps its ground -->
  <div class="dialogDivs" id="dialogNonModal" role="dialog" aria-modal="false"
    ><div class="stack"><div>Cookie preferences</div></div></div>
  <!-- the table-less two-column page: a floated column of buttons, and beside it, running
       under the float, a block holding a link, text and an icon, and a <p> holding a row of
       icons. Isolated, either would be painted above the float and bury the buttons -->
  <div style="overflow: hidden; width: 600px"><div id="floatCol" style="float: left; width: 200px"
    ><a class="bt-dwl" id="floatBtn" href="#" style="display: inline-block; height: 30px; width: 180px; background-image: linear-gradient(#fff 5%, #e6e6e6 100%)">Download</a></div
    ><div id="besideFloat" style="text-align: right; height: 60px"><a href="#">Rate quality</a> (1)
      <img alt="" width="15" height="6" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
      ><p id="besideFloatP"><img alt="" width="19" height="19" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
      ><a href="#"><img alt="" width="19" height="19" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="></a></p></div></div>
  <!-- the same click target with nothing inside it: an empty link over a tile, beside the box
       holding the cover and the box holding the title -->
  <!-- a search result: the stretched link alone in a heading, alone in a wrapper -->
  <div class="tileCard"><x-tracker><h2><a class="cardLink absolute inset-0" id="aloneLink" href="/r"
    ><x-sr-only>Result title</x-sr-only></a></h2></x-tracker><div id="aloneBody">Result title</div></div>
  <div class="tileCard"><x-tracker><h2><a class="cardLink absolute inset-0 sk-hover" id="aloneLinkHov" href="/r"
    ><x-sr-only>Result title</x-sr-only></a></h2></x-tracker><div>Result title</div></div>
  <div class="tileCard"><x-tracker><h2><a id="aloneNot" class="md:absolute inset-0.5" href="/r"
    >Result title</a></h2></x-tracker><div>Result title</div></div>
  <div class="tileCard" id="emptyTile"><a class="cardLink" id="emptyCardLink" href="#"></a
    ><div><img src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="></div
    ><div><h2>Tile title</h2></div></div>
  <!-- a social network's post: an empty, aria-hidden link over it and no heading anywhere; a
       button drawn by an inert box and clicked through an empty link; and a wordmark standing
       after an inert drawer, with more beside it -->
  <div class="tileCard"><a class="cardLink" id="postHidLink" href="/post" aria-hidden="true" tabindex="-1"></a
    ><article id="postHidBody"><div>Post author</div><div>Post text</div></article></div>
  <div><div class="tileCard"><div inert><button id="inertBtn">Follow</button></div
    ><a class="cardLink" id="inertLink" href="/follow" aria-label="Follow"></a></div></div>
  <div><div inert></div><a class="css-1qz4h9b" id="inertNot" href="/"></a><span>nav</span></div>
  <!-- a wrapped inline box: its ground is as tall as the font, its lines one em apart -->
  <div style="width: 6em; font-size: 15px"><span id="feet">typography going gypsy</span></div>
  <div style="width: 6em; font-size: 16px"><b id="feetB">typography going gypsy</b></div>
  <div style="width: 6em; font-size: 17px"><em id="feetI">typography going gypsy</em></div>
  <div style="width: 6em; font-size: 13px"><code id="feetC">typography going gypsy</code></div>
  <!-- a tapping hand played over a sign-up link button, and a panel written after a button -->
  <div><a class="x-button" id="ornBtn" href="/in">Continue</a><span aria-hidden="true"
    ><div id="ornBox"><div></div><div><img id="ornImg" alt="" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="></div></div></span></div>
  <div><button>Menu</button><div aria-hidden="true"><div id="ornNot">a menu panel</div></div></div>
  <ul><li class="tileCard" id="tileCard"
    ><a class="cardLink" id="cardLink" href="#">Bekenntnisse<card-data></card-data></a
    ><picture class="cardCover" id="cardCover"><img id="cardImg"
      src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="></picture
    ><div id="cardDetails"><strong id="cardTitle">Card title</strong></div></li></ul>
  <!-- the opener photo under the mouse: the sheet laid over it, and the badge it holds -->
  <figure class="openerFoto" id="openerFoto"><div id="openerWrap"
    ><img id="openerImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
    ><a class="overlap sk-hover" id="overlapHov" href="/foto"
      ><span class="moreGallery" id="galleryBadge"><u id="galleryWord">Fotogalerie</u><b>13</b></span
    ></a></div></figure>
  <!-- a title link beside a cover, hovered: unpainted, its ink must not go black on black -->
  <div class="tileCard" id="tileHov"><img id="tileHovImg"
      src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
    ><a class="sk-hover" id="titleHov" href="/x">Title beside a picture</a></div>
  <!-- an ordinary link under the mouse, nowhere near a picture: the fill must still happen,
       on the link and on the span the site wrapped its text in. Wrapped, because at body level
       the sibling test would find the tile above it: that is the rule's stated greed. -->
  <p><a class="sk-hover" id="linkHov" href="/y"><span id="linkHovSpan">hovered link</span></a></p>
  <!-- the two shapes the card link leaves alone: a link that names itself a button keeps its
       pill in both states, and an empty wordmark keeps its grey -->
  <div class="tileCard" id="pillTile"><img id="pillImg"
      src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
    ><a class="pillLink btn-buy" id="pillLink" href="/buy">Buy</a
    ><a class="pillLink btn-buy sk-hover" id="pillLinkHov" href="/buy">Buy</a
    ><a class="css-1qz4h9b" id="wordmarkBeside" href="#"></a></div>
  <!-- the feed post: nothing beside the stretched link but a span holding an <svg>, the title
       link, and a div whose picture is inside a shadow root -->
  <article class="feedPost" id="feedPost"
    ><a class="cardLink" id="postLink" href="/post"><x-sr-only>Post title</x-sr-only></a
    ><span id="creditBar"><svg width="24" height="24"><circle r="12" cx="12" cy="12"/></svg> u/author</span
    ><a id="postTitle" href="/post">Post title</a
    ><div id="postMedia"><x-embed id="embedHost"><template shadowrootmode="open"><div id="shadowPic"
      style="width:300px;height:100px;background-image:url(data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==)"></div
    ></template></x-embed></div></article>
  <!-- the crosspost card: the stretched link's neighbours are divs and nothing else -->
  <div class="xCard" id="xCard"
    ><a class="cardLink" id="xLink" href="/x"><x-sr-only>Crossposted title</x-sr-only></a
    ><div id="xCredit">r/elsewhere</div><div><p id="xText">Crossposted body</p></div></div>
  <!-- the same post under the mouse: the sheet must stay transparent and the cue is a frame -->
  <article class="feedPost" id="feedPostHov"
    ><a class="cardLink sk-hover" id="postLinkHov" href="/post"><x-sr-only>Post title</x-sr-only></a
    ><div id="postBodyHov">Post body</div></article>
  <!-- a title link beside a picture, tabbed to: `ui: links` fills on focus as it does on hover -->
  <div class="tileCard" id="tileFocus"><img id="tileFocusImg"
      src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="
    ><a class="sk-focus" id="titleFocus" href="/x">Title beside a picture, focused</a></div>
  <!-- a link in a sentence: inline neighbours only, so it keeps its ground and its hover fill -->
  <p id="prose">Read <a id="proseLink" href="/p">this</a>, <em>then</em> <a class="sk-hover"
    id="proseHov" href="/q">that</a><br>and <span>more</span>.</p>
  <!-- a card that wraps its whole body in one link: the heading is the label, the paragraph is
       prose the link carries. A feed's text preview is exactly this shape. -->
  <a class="tileCard" id="bodyLink" href="/post"><h3 id="bodyHead">Card title</h3
    ><div class="md"><p id="bodyPara">First lines of the <em id="bodyEm">body</em>
      <i class="fa fa-star" id="bodyIcon"></i></p><ol><li id="bodyItem">a list item</li></ol></div></a>
  <a class="tileCard sk-hover" id="bodyLinkHov" href="/post"><p id="bodyParaHov">hovered body</p></a>
  <!-- the ARIA form of the same, with a real link written inside the prose -->
  <div role="link" id="roleLink"><p id="rolePara">Read <a id="innerLink" href="/i"><span
    id="innerSpan">this</span></a> now</p></div>
  <!-- the Material UI row hovered: the ripple span is still a layer, the label still under it -->
  <a class="MuiButtonBase-root MuiListItemButton-root sk-hover" id="muiItemHov" href="#"
    ><span class="MuiListItemText-primary" id="muiLabelHov">Alza dny</span
    ><span class="MuiTouchRipple-root" id="muiRippleHov"></span></a>
  <div class="carShell" id="carShell"
    ><div class="carInner" id="carInner"><img id="carPhoto"
      src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="></div
    ><div class="carNavs" id="carNavs"
      ><div class="carNav" id="carPrev" role="button">&#8249;</div
      ><div class="carNav" id="carNext" role="button">&#8250;</div></div
    ><div class="actionRow" id="actionRow"><span id="rowLabel">Sdílet</span
      ><button id="rowBtn">Buy</button></div
    ><div class="actionRow" id="textRow">Sdílet<button id="textBtn">Buy</button></div
    ><div class="dragLayer" id="dragLayer"><div class="dragSpacer" id="dragSpacer"></div></div></div>
  <div id="loneWrap"><div class="actionRow" id="loneRow"><button id="loneBtn">Buy</button></div></div>
  <div class="volRow hovered"><div class="volumeBar-N1rUCF" id="volTrack"
    ><div style="width:70%" class="volumeLevel-VDMLnw" id="volLevel"></div></div></div>
  <div class="ytp-fine-scrubbing-exp ytp-horizontal-volume-controls" id="flagPlayer"
    ><div class="vidbox"><video></video></div><div class="captions" id="flagCaptions"></div></div>
  <div class="timelineTrack" id="seekTrack"><div class="progress-K0IenH" id="seekPlayed"></div></div>
  <div class="bar-progress" id="vpBar"><div class="bar-progress-padding" id="vpPad"></div
    ><div class="bar-progress-list" id="vpList"><div class="bar-play-progress" id="vpPlayed"
    ></div><div class="bar-live-buffer" id="vpLive"></div><div class="bar-load-progress" id="vpLoad"
    ></div><div class="bar-hover-progress" id="vpHover"></div></div></div>
  <div class="ctpl_178sn8c1" id="hashSlider" role="slider" aria-valuenow="40"
    ><div class="ctpl_9vxwfz1" id="hashRail"
      ><div class="ctpl_1gmgbia3" id="hashBuffered"></div
      ><div class="ctpl_1gmgbia2" id="hashPlayed"></div></div></div>
  <iframe class="payFrame" id="payFrame" title="3D Secure Flow Modal"
    srcdoc="&lt;html&gt;&lt;/html&gt;" allowtransparency="true"></iframe>
  <object id="objFrame" type="text/html"></object>
  <div class="playerRoot" id="playerRoot" role="button" tabindex="0"
    ><video id="playerVideo" width="320" height="180"></video
    ><button class="videoPlaceholderWithPoster" id="posterBtn"
      ><span class="playArrow" id="playArrow"></span></button
    ><div class="capLayer" id="capLayer"><div class="cueWindow" id="cueWindow"
      ><div class="cueBox" id="cueBox">a caption cue</div></div></div
    ><div class="transportBar" id="transportBar"><button id="tbPlay">Play</button
      ><span id="tbTime">0:00</span></div
    ><div class="ovLayer" id="ovLayer"
      ><div class="ovBar is-top" id="ovTop"><button id="ovBack">Back</button></div
      ><div class="ovBar is-bottom" id="ovBottom"><button id="ovPlay">Play</button></div></div></div>
  <div class="playerRoot" id="hashPlayer" role="button" tabindex="0"
    ><div class="ctpl_6uqqq21" id="hashPoster" role="button" tabindex="0"
      ><div id="hashInner"><button id="hashPlay"><span>Play</span></button></div></div></div>
  <!-- the same chrome shape as a player document's, on a PAGE: a box holding one box, after a
       box that holds a film. This body has headings and prose in it, so it is not a player's
       document and the box keeps its ground. -->
  <div id="notPlayerChrome"><div id="npcInner">not a player document</div></div>
  <!-- a thumbnail card: the picture, and the wrapper chain laid across it -->
  <div class="thumbFrame" id="thumbFrame"
    ><picture class="thumbPic" id="thumbPic"><img id="thumbImg"
        src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="></picture
    ><div class="thumbOver" id="thumbOver"><div class="thumbMid" id="thumbMid"
      ><div class="thumbRow" id="thumbRow"><div id="thumbBadges"
        ><div class="thumbBadge" id="thumbPlay">&#9654;</div
        ><div class="thumbBadge" id="thumbLen">50 min</div></div></div></div></div></div>
  <!-- a map: the viewport holds a slippy tile pane and, laid across the whole of it, a <canvas>
       of labels and an <svg> of outlines; beside the viewport the chrome stack lays three
       transparent sheets over the same area. The parent is a BOX, not <body>, which is the whole
       difference between a map and a page -->
  <div class="mapScene" id="mapScene"
    ><div class="mapViewport" id="mapViewport"
      ><div class="tilePane" id="tilePane"><img id="mapTile"
        src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="></div
      ><canvas id="mapCanvas" width="8" height="8"></canvas
      ><svg id="mapGeometry" width="8" height="8"><g><rect width="8" height="8"/></g></svg></div
    ><div class="all-controls" id="mapChrome"
      ><div class="map-controls" id="mapChromeInner"
        ><div class="map-controls__middleToolbar" id="mapToolbar"
          ><div class="web2app" id="mapPromo"><h4>Open in app</h4><img id="mapQr"
            src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="
            ><a href="#">App Store</a></div></div></div
      ><button class="mapResizer" id="mapResizer"></button></div></div>
  <!-- a lightbox: PhotoSwipe's scroll wrap holds the photo and, after it, the top bar; after
       the wrap, a site's own chrome -- one window-sized box holding a header and a footer.
       Everything after the branch that holds the photo is laid over it -->
  <div class="pswp" id="lbRoot" role="dialog"
    ><div class="pswp__bg" id="lbBg"></div
    ><section class="pswp__scroll-wrap" id="lbWrap"
      ><div class="pswp__container" id="lbContainer"
        ><div class="pswp__item" id="lbItem"><div class="pswp__zoom-wrap"
          ><div class="pswp__img" id="lbFrame"><img id="lbImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="></div></div></div
        ><div class="pswp__item" id="lbNext"></div></div
      ><div class="pswp__top-bar" id="lbTopBar"
        ><div class="pswp__counter" id="lbCounter">1 / 3</div
        ><div class="pswp__preloader" id="lbSpinner"><svg width="8" height="8"></svg></div
        ><button class="pswp__button" id="lbClose">Close</button></div></section
    ><div class="pswp__slot-root" id="lbSlot"
      ><div class="viewerChrome" id="lbLayer"
        ><div class="viewerHeader" id="lbHeader"
          ><div class="viewerCaption" id="lbCaptionBox"><span id="lbCaption">a caption</span></div></div
        ><div class="viewerFooter" id="lbFooter"><button id="lbLike">Like</button></div></div></div></div>
  <!-- the same shape without the library's root: a box holding a picture, and a box after it -->
  <div id="notLightbox"
    ><div id="nlbPics"><img id="nlbImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="></div
    ><div id="nlbAfter"><div id="nlbAfterIn">words after a picture</div></div></div>
  <!-- a shop's product card (Dawn): the photo in an absolute .card__media and, after it, a
       .card__content stretched over it whose information the theme hides; the badge pill in it -->
  <div class="card__inner ratio" id="cardInner"
    ><div class="card__media" id="cardMedia"><div class="media" id="cardMediaBox"
      ><img id="cardImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="></div></div
    ><div class="card__content" id="cardOver"
      ><div class="card__information" id="cardOverInfo"><h3 id="cardOverHead"><a href="#">a product</a></h3></div
      ><div class="card__badge" id="cardBadgeBox"><span class="badge" id="cardBadge">Sold out</span></div></div></div>
  <!-- a forum's attachment thumbnail (XenForo): the picture in an absolute .file-preview and,
       after it, a .file-content laid over the whole tile; the caption strip inside keeps its ground -->
  <ul><li class="file file--linked" id="xfFile"
    ><a class="file-preview" id="xfPreview" href="#"><img id="xfImg" alt="" width="150" height="200"
      src="data:image/gif;base64,R0lGODlhAQABAIAAAP///wAAACwAAAAAAQABAAACAkQBADs="></a
    ><div class="file-content" id="xfOver"><div class="file-info" id="xfInfo"
      ><span class="file-name">IMG_1.JPG</span><div class="file-meta">831.7 KB</div></div></div></li></ul>
  <!-- a hero film: the caption layer, named overlay, BEFORE the box holding the player, the
       poster button between; and the mirror, an overlay AFTER the player box -->
  <div class="gb-autosize" id="foFrame"
    ><div class="gb-content-overlay gb-layer" id="foLayer"><div id="foBox"
      ><h1 id="foHead">2026 MODEL</h1><p id="foP">the tagline</p></div></div
    ><button class="gb-video-posterframe" id="foBtn">poster</button
    ><div class="video-container" id="foVidBox"><video id="foVid"></video></div></div>
  <div id="fo2Frame"
    ><div id="fo2VidBox"><video id="fo2Vid"></video></div
    ><div class="video-overlay" id="fo2Layer"><div id="fo2Box"><span id="fo2Words">words</span></div></div></div>
  <!-- a hand-written modal: a host holding a scrim and the window, no role; and a card holding
       a picture and its hover overlay, which is no modal -->
  <div class="postal-code-popup" id="shHost"><div class="overlay" id="shScrim"></div
    ><div class="popup_container" id="shWin"><p id="shP">Offers near you</p></div></div>
  <div class="tile" id="shCard"><img id="shCardImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="
    ><div class="hover-overlay" id="shCardOv"></div></div>
  <!-- a hero: an empty photo box whose picture is written inline, and the content laid over it;
       then a box with an inline picture that is NOT empty, whose sibling keeps its ground -->
  <section class="hero" id="bpHero"><div class="ph" id="bpPh"
      style="background-image: url('data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==')"></div
    ><div class="wrap hero-content" id="bpContent"><h1 id="bpHead">A home</h1><button id="bpBtn">Book</button></div></section>
  <div id="bpNotFrame"><div id="bpFull" style="background-image: url('data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==')">words</div
    ><div id="bpNotSib">a sibling</div></div>
  <!-- not a film: a modal scrim beside a page section that holds a video AND a heading -->
  <div id="fmFrame"
    ><section id="fmSec"><h2>a section</h2><video id="fmVid"></video></section
    ><div class="modal-overlay" id="fmScrim"><div class="modal" id="fmWin"><p id="fmP">a dialog</p></div></div></div>
  <!-- a shop's tile: the photo in a link and, after it, an absolute clipping span laid over it
       holding the rotated "free delivery" band; a discount badge holding its words directly -->
  <div class="bi" id="ribTile"
    ><a class="pc" href="#" id="ribLink"><img id="ribImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw="></a
    ><span class="label-free-delivery-list" id="ribClip"><span class="text" id="ribBand" style="text-align: center">Free<br>delivery</span></span
    ><span class="discount" id="ribBadge">-20 %</span></div>
  <!-- a component library's icon button: the press cue is a box laid over the control holding a
       stroke and a fill, both empty -- after the <button> inside its host, or inside the button
       after the label; and a toggle whose track and knob are its state -->
  <div><div class="row" id="fbNot"><div id="fbNotA"></div><div></div></div></div>
  <span class="icon-btn-host" id="fbHost"><button id="fbBtn"><svg width="12" height="12"><rect width="12" height="12"/></svg></button
    ><span class="interaction" id="fbLayer"><div class="stroke" id="fbStroke"></div><div class="fill" id="fbFill"></div></span></span>
  <button id="fbBtn2"><span id="fbLabel">Sign in</span><span class="touch-feedback" id="fbIn"><div></div><div></div></span></button>
  <div role="button" aria-pressed="true" class="toggle" id="swHost"><div class="toggle-container" id="swBox"
    ><div class="toggle-bar" id="swBar"></div><div class="toggle-knob" id="swKnob"></div></div></div>
  <!-- a design system's component hosts: the shadow root draws the component, the host in the
       light DOM is a bare box (met parked fixed over the viewport, shut); and the same custom
       element without the library's marker -->
  <x-ds-modal data-pharos-component="PharosModal" id="phModal"><div id="phBody">slotted content</div></x-ds-modal>
  <x-ds-menu id="phNot"><div id="phNotBody">a custom element</div></x-ds-menu>
  <video class="bgFilm" id="bgFilm"></video>
  <div class="pageBlock" id="pageBlock">page content over a background film</div>
  <a class="css-1qz4h9b" id="wordmark" href="#"></a>
  <button class="pl-play-control pl-control pl-button" id="plPlay"
    ><span class="pl-control-text" id="plText">Play</span></button>
  <div class="vjs-volume-level" id="plKnob"><span class="vjs-control-text"></span></div>
  <p class="pullquote" id="pullquote">a pulled quote</p>
  <svg id="inline-svg" width="12" height="12"><rect width="12" height="12"/></svg>
  <!-- links laid out as entries: a sidebar row (the link beside its row controls, no nav, no
       list), a nav list, an aside's lone entry; and a sentence in the same aside -->
  <div class="row"><a href="/c/1" id="rowLink"><span id="rowLabel">a chat title</span></a
    ><div><button>more</button></div></div>
  <nav><ul><li><a href="/n" id="navLink">Home</a></li></ul></nav>
  <aside><div><a href="/new" id="asideLink">New</a></div
    ><p>See <a href="/x" id="asideProse">this</a> too.</p></aside>
  <!-- a rich-text field, and the hint a composer lays UNDER it -->
  <div class="composer"><span id="edHint">Reply</span
    ><div contenteditable="true" id="ed"><p id="edPara"><br></p></div></div>
  <div contenteditable="false" id="edOff">an island, not a field</div>
  <!-- a toolbar's gap: one box across the row between two clusters of controls; and a box
       beside a single control, in a row that is not a toolbar -->
  <div class="tbar"><div><button>+</button></div><div id="tbGap" class="flex-1"><div id="tbGapIn"><div id="tbGapDeep"
    ><a href="/d">a disclaimer</a></div></div></div
    ><div><button>model</button></div></div>
  <!-- a decorative picture written first among the boxes it lies behind; and one beside a label -->
  <div class="panel"><img aria-hidden="true" alt="" id="bdImg" src="data:image/gif;base64,R0lGODlhAQABAAAAACw="
    ><p>Join</p><div><button>Continue</button></div></div>
  <span><img aria-hidden="true" alt="" id="bdNot" src="data:image/gif;base64,R0lGODlhAQABAAAAACw="> a label</span>
  <!-- a sign-in frame with its click catcher laid over it; and a close button beside a frame -->
  <div><iframe srcdoc="x"></iframe><div role="button" id="g-1-overlay"></div></div>
  <div><iframe srcdoc="x"></iframe><button id="frClose"></button></div>
  <div class="tbar"><div><button>+</button></div><div id="tbNot"><div>beside one control</div></div
    ><p>words</p></div>
  <!-- a window that takes files: its drop zone is laid across it last, holding an outline and a
       ring with a glow inside, all empty; and the same structure standing alone -->
  <div class="window"><div id="dzList"><div>an entry</div></div
    ><div id="dropZone" class="absolute inset-0 z-10"><div></div><div id="dzRing"><div></div></div></div></div>
  <div class="window"><div><div>an entry</div></div
    ><div id="dzPlain"><div></div><div><div></div></div></div></div>
  <div><div id="dzAlone"><div></div><div><div></div></div></div></div>
  <!-- a mount point on the page: a body-level box holding one empty box; the same box deeper in
       the page; and a body-level box holding words -->
  <div id="mountHost"><div></div></div>
  <div><div id="mountDeep"><div></div></div></div>
  <div id="mountWords"><div></div><p>a notice</p></div>
  <!-- a collapsible panel in its track; and a box holding one box that does not open -->
  <div><div id="ptTrack"><div id="ptPanel"><div role="button" aria-expanded="false">Messages</div
    ><div>the list</div></div></div></div>
  <div><div id="ptNot"><div><div role="button">Messages</div><div>the list</div></div></div></div>
  <div><aside id="stTrack"><div id="stBar"><button>like</button><button>follow</button></div></aside
    ><aside id="stPanel"><h4>Related</h4><div>a list</div></aside></div>
<script>
const g = id => getComputedStyle(document.getElementById(id));
const g2 = sel => getComputedStyle(document.querySelector(sel));
const fs = id => getComputedStyle(document.getElementById(id)).fontSize;
const BLACK = 'rgb(0, 0, 0)', YELLOW = 'rgb(255, 255, 0)', CYAN = 'rgb(0, 255, 255)';
const checks = [];
const t = (name, got, ok) => checks.push({name, got: String(got), ok: !!ok});

// --- did the engine accept every rule we wrote? --------------------------
let dropped = [];
for (const el of document.querySelectorAll('style[data-name]')) {
  const want = +el.dataset.rules, got = el.sheet ? el.sheet.cssRules.length : -1;
  if (got !== want) dropped.push(`${el.dataset.name}: wrote ${want}, engine kept ${got}`);
}
t('every rule accepted by the engine', dropped.join(' | ') || 'all kept', !dropped.length);

// --- the blanket, now against pages that fight back ----------------------
t('prose colour is yellow', g('para').color, g('para').color === YELLOW);
t('div background is black', g('card').backgroundColor, g('card').backgroundColor === BLACK);
t('beats .card{background !important}', g('card').backgroundColor,
  g('card').backgroundColor === BLACK);
t('beats #sidebar{background !important}', g('sidebar').backgroundColor,
  g('sidebar').backgroundColor === BLACK);
t('beats .whiteBar{background !important}', g('whitebar').backgroundColor,
  g('whitebar').backgroundColor === BLACK);
t('the page wallpaper is cleared, not just painted behind',
  g2('body').backgroundImage, g2('body').backgroundImage === 'none');
t('prose font is Arial', g('para').fontFamily, /Arial/.test(g('para').fontFamily));
t('prose line-height is 1em', g('para').lineHeight + ' vs ' + fs('para'),
  g('para').lineHeight === fs('para'));

// --- borders and dividers -------------------------------------------------
t('card border is yellow', g('card').borderTopColor, g('card').borderTopColor === YELLOW);
t('hr is yellow', g('rule').borderTopColor + ' / ' + g('rule').backgroundColor,
  g('rule').borderTopColor === YELLOW && g('rule').backgroundColor === YELLOW);

// --- icon repair ----------------------------------------------------------
t('FA icon keeps its font', g('icon-fa').fontFamily, /Font Awesome/.test(g('icon-fa').fontFamily));
t('Material icon keeps its font', g('icon-mat').fontFamily, /Material Icons/.test(g('icon-mat').fontFamily));
t('site icon class keeps its font', g('icon-nav').fontFamily, /SiteIcons/.test(g('icon-nav').fontFamily));
t('FA icon line-height is normal', g('icon-fa').lineHeight, g('icon-fa').lineHeight === 'normal');
t('svg line-height is normal', g('icon-svg').lineHeight, g('icon-svg').lineHeight === 'normal');
t('child of an icon still gets Arial (:not is per-element)',
  g('icon-child').fontFamily, /Arial/.test(g('icon-child').fontFamily));
{
  // The glyph a player draws on the control's OWN ::before. No name list can reach it, so the
  // sans blanket simply stops at the element; forced to Arial the PUA codepoint maps nowhere
  // and Gecko draws the .notdef hex box in place of play, mute, quality, PiP and fullscreen.
  const b = getComputedStyle(document.getElementById('plPlay'), '::before');
  t('an icon glyph drawn on the control itself keeps its font (no name says "icon")',
    b.fontFamily, /PlayerIcons/.test(b.fontFamily));
  t('the control around it still gets Arial', g('plPlay').fontFamily,
    /Arial/.test(g('plPlay').fontFamily));
  t('its text label gets Arial too', g('plText').fontFamily, /Arial/.test(g('plText').fontFamily));
  const q = getComputedStyle(document.getElementById('pullquote'), '::before');
  t('a pseudo with no font of its own still comes out Arial (by inheritance)',
    q.fontFamily, /Arial/.test(q.fontFamily));
  // The element side: no rule of ours can see that a class carries a webfont, so the one handle
  // left is the library's own name.
  t('a player element carrying an icon font keeps it', g('plKnob').fontFamily,
    /VideoJS/.test(g('plKnob').fontFamily));
  const k = getComputedStyle(document.getElementById('plKnob'), '::before');
  t('so the knob drawn in its ::before inherits that font, not Arial', k.fontFamily,
    /VideoJS/.test(k.fontFamily));
}

// --- links ----------------------------------------------------------------
t('link is cyan', g('link').color, g('link').color === CYAN);
t('span inside link is cyan', g('link-span').color, g('link-span').color === CYAN);
t('icon inside a link stays yellow', g('link-icon').color, g('link-icon').color === YELLOW);
t('beats page .styled{color !important}', g('link-styled').color, g('link-styled').color === CYAN);

// --- controls -------------------------------------------------------------
t('button is black with a yellow trace',
  g('btn').backgroundColor + ' / ' + g('btn').outlineColor + ' ' + g('btn').outlineWidth,
  g('btn').backgroundColor === BLACK && g('btn').outlineColor === YELLOW
    && g('btn').outlineWidth === '1px');
t('beats .cta{background+color !important}',
  g('cta').backgroundColor + ' / ' + g('cta').color,
  g('cta').backgroundColor === BLACK && g('cta').color === YELLOW);
t('button trace costs no layout', g('btn').outlineOffset, g('btn').outlineOffset === '-1px');
t('buttons are pills', g('btn').borderRadius, g('btn').borderRadius === '999px');
t('input[type=submit] is treated as a button',
  g('submit').backgroundColor + ' / ' + g('submit').color + ' / ' + g('submit').outlineColor,
  g('submit').backgroundColor === BLACK && g('submit').color === YELLOW
    && g('submit').outlineColor === YELLOW);
t('a href="javascript:" is treated as a button, not a link',
  g('jslink').backgroundColor + ' / ' + g('jslink').color + ' / ' + g('jslink').borderRadius
    + ' / ' + g('jslink').outlineColor,
  g('jslink').backgroundColor === BLACK && g('jslink').color === YELLOW
    && g('jslink').borderRadius === '999px' && g('jslink').outlineColor === YELLOW);
t('a.btn-* likewise', g('clslink').color + ' / ' + g('clslink').borderRadius,
  g('clslink').color === YELLOW && g('clslink').borderRadius === '999px');
t('an ordinary link is NOT turned into a button',
  g('link').borderRadius + ' / ' + g('link').color,
  g('link').borderRadius !== '999px' && g('link').color === CYAN);
t('text input is a traced yellow pill',
  g('inp').backgroundColor + ' / ' + g('inp').color + ' / ' + g('inp').borderRadius
    + ' / ' + g('inp').outlineColor + ' ' + g('inp').outlineWidth,
  g('inp').backgroundColor === BLACK && g('inp').color === YELLOW
    && g('inp').borderRadius === '999px' && g('inp').outlineColor === YELLOW
    && g('inp').outlineWidth === '1px');
t('input pill beats input.q{...!important}', g('inp').backgroundColor,
  g('inp').backgroundColor === BLACK);
t('textarea stays a traced black box',
  g('ta').backgroundColor + ' / ' + g('ta').color,
  g('ta').backgroundColor === BLACK && g('ta').color === YELLOW);

// --- code -----------------------------------------------------------------
// --- an inline ground must not reach into the line above ---
for (const id of ['feet', 'feetB', 'feetI', 'feetC']) {
  const e = document.getElementById(id), q = [...e.getClientRects()];
  t('two lines of a wrapped inline box do not overlap: ' + id,
    q.map(x => x.top + '-' + x.bottom).join(' '),
    q.length > 1 && q.every((x, i) => !i || x.top >= q[i - 1].bottom - 0.05));
}
t('code is monospace', g('code').fontFamily, /Mono|monospace|Consolas/.test(g('code').fontFamily));
t('code is grey not yellow', g('code').color, g('code').color === 'rgb(224, 224, 224)');
t('span inside code inherits grey', g('code-span').color, g('code-span').color === 'rgb(224, 224, 224)');

// --- full width -----------------------------------------------------------
t('narrow column is released', g('article').maxWidth, g('article').maxWidth === 'none');
t('an inline-sized overlay keeps its geometry (extension marks, tooltips, region selectors)',
  g('inlineMark').width, g('inlineMark').width === '41px');
t('a column pinned by width (not max-width) is released too',
  g('fixedcol').width, g('fixedcol').width !== '300px');
t('a control loses its gloss gradient, so black actually shows',
  g('gloss').backgroundImage, g('gloss').backgroundImage === 'none');
t('images keep their max-width', g('img').maxWidth, g('img').maxWidth !== 'none');

// --- decorative pseudo-elements --------------------------------------------
{
  const before = getComputedStyle(document.getElementById('tile'), '::before');
  t('a transparent ::before overlay is NOT painted black (it would cover the content)',
    before.backgroundColor, before.backgroundColor === 'rgba(0, 0, 0, 0)');
}

t('an element named as an overlay is left transparent, not painted into a sheet',
  g('overlay').backgroundColor, g('overlay').backgroundColor === 'rgba(0, 0, 0, 0)');

t('a ripple layer stays transparent (painted, it hides the label underneath it)',
  g('muiRipple').backgroundColor, g('muiRipple').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the label under the ripple still gets its own ground and colour (a list entry: yellow)',
  g('muiLabel').backgroundColor + ' / ' + g('muiLabel').color,
  g('muiLabel').backgroundColor === 'rgb(0, 0, 0)' && g('muiLabel').color === YELLOW);
t('a button merely MARKED as a ripple surface keeps its ground',
  g('mdcBtn').backgroundColor, g('mdcBtn').backgroundColor === 'rgb(0, 0, 0)');

// --- icon controls: the image IS the label ---------------------------------
t('an empty control keeps the background image that IS its label',
  g('iconBtn').backgroundImage === 'none' ? 'none' : 'kept',
  g('iconBtn').backgroundImage !== 'none');
t('and gets a ground its ink can survive rather than black',
  g('iconBtn').backgroundColor, g('iconBtn').backgroundColor === 'rgb(128, 128, 128)');
t('a labelled control still loses its gloss gradient',
  g('gloss').backgroundImage, g('gloss').backgroundImage === 'none');
t('an empty control whose class says icon keeps the black ground (its glyph uses color)',
  g('iconClsBtn').backgroundColor + ' / ' + g('iconClsBtn').color,
  g('iconClsBtn').backgroundColor === BLACK && g('iconClsBtn').color === YELLOW);
// ⚠ ...and the same control holding ONE SPACE. `:empty` is Level 3, so a space is content and
// every one of a webmail's twenty toolbar buttons was stripped to a black pill. Gecko ships the
// Level 4 definition as `:-moz-only-whitespace`; Blink ships neither, so there it must degrade to
// exactly today's behaviour rather than lose the rule. Both are asserted, per engine.
const BLANK_OK = CSS.supports('selector(:-moz-only-whitespace)');
t('a control holding nothing but a space keeps the picture that IS its label'
  + (BLANK_OK ? '' : ' [Blink: no :-moz-only-whitespace, documented fallback]'),
  (BLANK_OK ? 'gecko' : 'blink') + ' / ' + (g('wsBtn').backgroundImage === 'none' ? 'none' : 'kept'),
  (g('wsBtn').backgroundImage !== 'none') === BLANK_OK);
t('...and takes the same legible grey an empty control does',
  g('wsBtn').backgroundColor,
  g('wsBtn').backgroundColor === (BLANK_OK ? 'rgb(128, 128, 128)' : BLACK));
t('...and keeps its natural size: the pill padding is for a label made of text',
  g('wsBtn').paddingLeft, (g('wsBtn').paddingLeft === '0px') === BLANK_OK);
t('a link-button carrying a real word, alone, still loses its gloss and takes the padding',
  g('wordBtn').backgroundImage + ' / ' + g('wordBtn').paddingLeft,
  g('wordBtn').backgroundImage === 'none' && g('wordBtn').paddingLeft !== '0px');
// ⚠ ...but the same button standing IN a toolbar is an icon button, whatever it holds. Its word
// is pushed out of the box with text-indent, which no selector can see; the blank controls on
// either side of it can be seen, and a toolbar is built from one kind of thing.
t('a control holding a word BESIDE a blank control keeps its picture (the toolbar arm)',
  (BLANK_OK ? 'gecko' : 'blink') + ' / '
    + (g('toolbarWordBtn').backgroundImage === 'none' ? 'none' : 'kept'),
  (g('toolbarWordBtn').backgroundImage !== 'none') === BLANK_OK);
t('...and takes the grey and its natural size with it',
  g('toolbarWordBtn').backgroundColor + ' / ' + g('toolbarWordBtn').paddingLeft,
  BLANK_OK
    ? g('toolbarWordBtn').backgroundColor === 'rgb(128, 128, 128)'
      && g('toolbarWordBtn').paddingLeft === '0px'
    : g('toolbarWordBtn').backgroundColor === BLACK
      && g('toolbarWordBtn').paddingLeft !== '0px');
t('the neighbour test needs a CONTROL: a labelled button beside a plain empty span is unmoved',
  g('spanNeighbourBtn').backgroundImage,
  g('spanNeighbourBtn').backgroundImage === 'none');

// --- the layer that blanks a page: empty, pinned, click-through ------------
t('an EMPTY pinned layer stays transparent (painted, the whole page goes black)',
  g('toastHost').backgroundColor, g('toastHost').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...and so does one marked aria-hidden (a scrim, shut: no content AND no meaning)',
  g('drawerScrim').backgroundColor, g('drawerScrim').backgroundColor === 'rgba(0, 0, 0, 0)');
// (its ground was asserted black here until an empty icon box stopped being painted at all:
// drawn through a mask, the ground is the ink — see the mask icons below)
t('an empty icon marked aria-hidden still keeps its picture (the NAME is what spares it)',
  g('ariaSprite').backgroundColor + ' / ' + g('ariaSprite').backgroundImage,
  g('ariaSprite').backgroundColor === 'rgba(0, 0, 0, 0)' && g('ariaSprite').backgroundImage !== 'none');

// --- the seventh layer: a dialog's shell, nothing but boxes inside -----------
t('a dialog SHELL holding nothing but boxes is left transparent (painted, the page is a sheet)',
  g('leadShell').backgroundColor, g('leadShell').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the panel inside it is a box, and keeps the black ground',
  g('leadPanel').backgroundColor, g('leadPanel').backgroundColor === BLACK);
t('a dialog WINDOW with a heading and a close button of its own keeps its ground',
  g('dialogWin').backgroundColor, g('dialogWin').backgroundColor === BLACK);
t('a window built of divs alone is read as a shell: unpainted, its children black (the trade-off)',
  g('dialogDivs').backgroundColor + ' / ' + g('dialogDivsBody').backgroundColor,
  g('dialogDivs').backgroundColor === 'rgba(0, 0, 0, 0)' && g('dialogDivsBody').backgroundColor === BLACK);
t('but one declaring itself NON-modal is a window over a live page, and keeps its ground',
  g('dialogNonModal').backgroundColor, g('dialogNonModal').backgroundColor === BLACK);

// --- a value bar: empty on purpose, because its content is its geometry ----
t('the filled part of a value bar gets ink of its own (swept, it carries no reading)',
  g('volLevel').backgroundColor, g('volLevel').backgroundColor === YELLOW);
t('its track stays black, so the boundary between the two IS the number',
  g('volTrack').backgroundColor, g('volTrack').backgroundColor === BLACK);
t('and the bar can still open, `width: auto !important` having stopped short of it',
  g('volTrack').width, g('volTrack').width === '100px');
t('a player whose feature flags say volume/scrub is not a bar: its empty caption layer is no level',
  g('flagCaptions').backgroundColor, g('flagCaptions').backgroundColor !== YELLOW);
t('only the played part of a seek bar is the reading: buffer, load, hover and hit strip take no yellow',
  ['vpPad', 'vpLive', 'vpLoad', 'vpHover'].map(i => g(i).backgroundColor).join(' / ') + ' | played ' + g('vpPlayed').backgroundColor,
  ['vpPad', 'vpLive', 'vpLoad', 'vpHover'].every(i => g(i).backgroundColor === 'rgba(0, 0, 0, 0)')
  && g('vpPlayed').backgroundColor === YELLOW);
t('a seek bar is the same idiom and reads the same way',
  g('seekPlayed').backgroundColor + ' / ' + g('seekTrack').backgroundColor,
  g('seekPlayed').backgroundColor === YELLOW && g('seekTrack').backgroundColor === BLACK);
t('a hashed seek bar keeps the colours the page gave its parts (no name to match)',
  g('hashPlayed').backgroundColor + ' / ' + g('hashBuffered').backgroundColor,
  g('hashPlayed').backgroundColor === 'rgb(255, 255, 255)'
    && g('hashBuffered').backgroundColor === 'rgb(170, 170, 170)');
t('an empty layer that is NOT a value bar keeps the sweep, not the ink',
  g('toastHost').backgroundColor, g('toastHost').backgroundColor === 'rgba(0, 0, 0, 0)');

// --- a frame is a window onto another document, never a surface of this one ---
t('the whole-card click target is left transparent (painted it boards up the tile)',
  g('cardLink').backgroundColor, g('cardLink').backgroundColor === 'rgba(0, 0, 0, 0)');

t('an EMPTY click target beside a heading is left transparent too (no wordmark, so no grey)',
  g('emptyCardLink').backgroundColor, g('emptyCardLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('an empty aria-hidden link over a post is left transparent (painted it hides the words)',
  g('postHidLink').backgroundColor, g('postHidLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...and so is an empty link paired with the inert box that draws its button',
  g('inertLink').backgroundColor, g('inertLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('a stretched link alone in a heading, alone in a wrapper, is transparent',
  g('aloneLink').backgroundColor, g('aloneLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...and hovered it takes no fill but the cyan frame',
  g('aloneLinkHov').backgroundColor + ' ' + g('aloneLinkHov').outlineStyle,
  g('aloneLinkHov').backgroundColor === 'rgba(0, 0, 0, 0)' && g('aloneLinkHov').outlineStyle === 'solid');
t('...while the result beside it keeps its ground',
  g('aloneBody').backgroundColor, g('aloneBody').backgroundColor === 'rgb(0, 0, 0)');
t('...and a link alone in a heading that does not name itself stretched keeps its ground',
  g('aloneNot').backgroundColor, g('aloneNot').backgroundColor === 'rgb(0, 0, 0)');
t('...while a wordmark after an inert drawer, with more beside it, keeps its grey',
  g('inertNot').backgroundColor, g('inertNot').backgroundColor === 'rgb(128, 128, 128)');
t('an ornament played over a control loses its box and the grey behind its picture',
  g('ornBox').backgroundColor + ' / ' + g('ornImg').backgroundColor,
  g('ornBox').backgroundColor === 'rgba(0, 0, 0, 0)' && g('ornImg').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...and the control and a panel written after a button keep their grounds',
  g('ornBtn').backgroundColor + ' / ' + g('ornNot').backgroundColor,
  g('ornBtn').backgroundColor === 'rgb(0, 0, 0)' && g('ornNot').backgroundColor === 'rgb(0, 0, 0)');

// --- ...and hovered: a hover fill is a painter, and no layer may take it -----
t('the click target over a photo stays transparent UNDER THE MOUSE (filled, the photo is a cyan sheet)',
  g('overlapHov').backgroundColor, g('overlapHov').backgroundColor === 'rgba(0, 0, 0, 0)');
t('while the badge it holds takes the fill, so the hover still shows',
  g('galleryWord').backgroundColor + ' / ' + g('galleryWord').color,
  g('galleryWord').backgroundColor === CYAN && g('galleryWord').color === BLACK);
t('a hovered title link beside a picture is unpainted AND keeps cyan ink (black would vanish)',
  g('titleHov').backgroundColor + ' / ' + g('titleHov').color,
  g('titleHov').backgroundColor === 'rgba(0, 0, 0, 0)' && g('titleHov').color === CYAN);
t('an ordinary hovered link is still filled cyan with black ink',
  g('linkHov').backgroundColor + ' / ' + g('linkHov').color,
  g('linkHov').backgroundColor === CYAN && g('linkHov').color === BLACK);
t('and so is the span the site wrapped its text in (one guard is enough for that)',
  g('linkHovSpan').backgroundColor + ' / ' + g('linkHovSpan').color,
  g('linkHovSpan').backgroundColor === CYAN && g('linkHovSpan').color === BLACK);
t('a link naming itself a button keeps its pill beside a picture (excluded by name, not weight)',
  g('pillLink').backgroundColor + ' / ' + g('pillLink').borderRadius,
  g('pillLink').backgroundColor === BLACK && g('pillLink').borderRadius === '999px');
t('and its yellow hover', g('pillLinkHov').backgroundColor + ' / ' + g('pillLinkHov').color,
  g('pillLinkHov').backgroundColor === YELLOW && g('pillLinkHov').color === BLACK);
t('an empty wordmark beside a picture keeps its grey (an empty link is a picture, not a sheet)',
  g('wordmarkBeside').backgroundColor, g('wordmarkBeside').backgroundColor === 'rgb(128, 128, 128)');
t('a ripple layer inside a HOVERED row stays transparent (filled, it hides the label)',
  g('muiRippleHov').backgroundColor, g('muiRippleHov').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and the label under it takes the fill', g('muiLabelHov').backgroundColor + ' / ' + g('muiLabelHov').color,
  g('muiLabelHov').backgroundColor === CYAN && g('muiLabelHov').color === BLACK);
t('a carousel nav strip is left transparent (painted it boards up the photo it drives)',
  g('carNavs').backgroundColor, g('carNavs').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and its buttons still carry their own ground, so the strip never takes one with it',
  g('carPrev').backgroundColor, g('carPrev').backgroundColor === BLACK);
t('a drag layer over the same photo is transparent too (its whole content is one empty box)',
  g('dragLayer').backgroundColor, g('dragLayer').backgroundColor === 'rgba(0, 0, 0, 0)');
t('a row beside a picture holding anything but controls keeps its ground',
  g('actionRow').backgroundColor, g('actionRow').backgroundColor === BLACK);
checks.push({name: 'NOTE :has(> :not(control)) sees ELEMENTS, so a bare text node does not count',
             ok: true, got: g('textRow').backgroundColor === BLACK
               ? 'text counts, row keeps its ground' : 'text ignored, row unpainted'});
t('and a strip of chrome with no picture beside it keeps its ground too',
  g('loneRow').backgroundColor, g('loneRow').backgroundColor === BLACK);
t('a link among blocks is unpainted, picture or no picture (its ancestors are black already)',
  g('link').backgroundColor, g('link').backgroundColor === 'rgba(0, 0, 0, 0)');
t('a link in a sentence keeps its ground (inline neighbours are not blocks)',
  g('proseLink').backgroundColor, g('proseLink').backgroundColor === BLACK);
t('and its hover fill', g('proseHov').backgroundColor + ' / ' + g('proseHov').color,
  g('proseHov').backgroundColor === CYAN && g('proseHov').color === BLACK);
t('a paragraph inside a link is prose: yellow, not link cyan (a feed preview is one link)',
  g('bodyPara').color, g('bodyPara').color === YELLOW);
t('and so is an emphasis inside that paragraph', g('bodyEm').color, g('bodyEm').color === YELLOW);
t('and a list item', g('bodyItem').color, g('bodyItem').color === YELLOW);
t('while the heading in the same link stays cyan: it is the label',
  g('bodyHead').color, g('bodyHead').color === CYAN);
t('an icon in that paragraph keeps its exemption (yellow either way)',
  g('bodyIcon').color, g('bodyIcon').color === YELLOW);
t('hovered, the prose still takes the fill: black on cyan',
  g('bodyParaHov').color + ' / ' + g('bodyParaHov').backgroundColor,
  g('bodyParaHov').color === BLACK && g('bodyParaHov').backgroundColor === CYAN);
t('a paragraph inside a role=link is prose too', g('rolePara').color, g('rolePara').color === YELLOW);
t('but a link written inside that prose is a link again, label and all',
  g('innerLink').color + ' / ' + g('innerSpan').color,
  g('innerLink').color === CYAN && g('innerSpan').color === CYAN);
t('a stretched link over a post whose picture is in a shadow root is left transparent',
  g('postLink').backgroundColor, g('postLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and the one over a crosspost card, with nothing but <div>s beside it',
  g('xLink').backgroundColor, g('xLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the post title link among blocks is unpainted too',
  g('postTitle').backgroundColor, g('postTitle').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the stretched link UNDER THE MOUSE stays transparent and frames the card in cyan',
  g('postLinkHov').backgroundColor + ' / ' + g('postLinkHov').outlineColor + ' '
    + g('postLinkHov').outlineWidth + ' ' + g('postLinkHov').outlineOffset,
  g('postLinkHov').backgroundColor === 'rgba(0, 0, 0, 0)' && g('postLinkHov').outlineColor === CYAN
    && g('postLinkHov').outlineWidth === '2px' && g('postLinkHov').outlineOffset === '-2px');
t('a title link beside a picture TABBED TO keeps cyan ink (the focus fill would go black on black)',
  g('titleFocus').backgroundColor + ' / ' + g('titleFocus').color,
  g('titleFocus').backgroundColor === 'rgba(0, 0, 0, 0)' && g('titleFocus').color === CYAN);
t('the box around a cover is isolated, so a z-index:-1 picture is not buried by our own ground',
  g('tileCard').isolation, g('tileCard').isolation === 'isolate');
t("a link named with the bt- prefix is a button: the site's white gradient goes under our ink",
  g('floatBtn').backgroundImage + ' / ' + g('floatBtn').backgroundColor,
  g('floatBtn').backgroundImage === 'none' && g('floatBtn').backgroundColor === BLACK);
t('a block beside a float holding an icon among text is NOT isolated (it would bury the float)',
  g('besideFloat').isolation + ' / ' + g('besideFloatP').isolation,
  g('besideFloat').isolation === 'auto' && g('besideFloatP').isolation === 'auto');
const floatTop = (() => {
  const b = document.getElementById('floatBtn');
  b.scrollIntoView();
  const r = b.getBoundingClientRect();
  // the first of the two in the hit stack (a fixture overlay frame elsewhere sits over all)
  const e = document.elementsFromPoint(r.x + 90, r.y + 15)
    .find(x => ['floatBtn', 'besideFloat', 'besideFloatP'].includes(x.id));
  window.scrollTo(0, 0);
  return e ? e.id : 'nothing';
})();
t('...and the floated button is on top where the two overlap', floatTop, floatTop === 'floatBtn');
t('and the cover still gets the image ground under it',
  g('cardCover').backgroundColor, g('cardCover').backgroundColor === 'rgb(128, 128, 128)');
t('a frame is never painted (a parked overlay frame would board up the whole page)',
  g('payFrame').backgroundColor, g('payFrame').backgroundColor === 'rgba(0, 0, 0, 0)');
t('but an <object> keeps image-ground grey — equal weight, so it must not be contested',
  g('objFrame').backgroundColor, g('objFrame').backgroundColor === 'rgb(128, 128, 128)');
t('and the blanket stays at (1,0,0), so an image keeps its grey rather than tying with it',
  g('img').backgroundColor, g('img').backgroundColor === 'rgb(128, 128, 128)');

// --- a player is a picture wearing a control's clothes ---------------------
t('a poster frame survives on the button that carries it',
  g('posterBtn').backgroundImage === 'none' ? 'none' : 'kept',
  g('posterBtn').backgroundImage !== 'none');
t('and neither the poster nor the player it sits in is clipped to a pill',
  g('posterBtn').borderRadius + ' / ' + g('playerRoot').borderRadius,
  g('posterBtn').borderRadius === '8px' && g('playerRoot').borderRadius === '8px');
// --- a control that HOLDS a control is a surface wearing the role ----------
t('a role=button under a hashed class keeps its poster (it holds the real button)',
  g('hashPoster').backgroundImage === 'none' ? 'none' : 'kept',
  g('hashPoster').backgroundImage !== 'none');
t('...and is not clipped to a pill either',
  g('hashPoster').borderRadius, g('hashPoster').borderRadius === '0px');
t('the real button inside it is still a control: pill, black ground, yellow trace',
  g('hashPlay').borderRadius + ' / ' + g('hashPlay').backgroundColor + ' / ' + g('hashPlay').color,
  g('hashPlay').borderRadius === '999px' && g('hashPlay').backgroundColor === BLACK
    && g('hashPlay').color === YELLOW);
t('and an ordinary labelled button, holding no control, keeps the pill',
  g('cta').borderRadius, g('cta').borderRadius === '999px');
// --- the ninth layer: the wrapper chain over a thumbnail -------------------
t('the wrapper laid across a thumbnail is transparent (painted, the picture is gone)',
  g('thumbOver').backgroundColor, g('thumbOver').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and so is every box in the chain below it',
  g('thumbMid').backgroundColor + ' / ' + g('thumbRow').backgroundColor,
  g('thumbMid').backgroundColor === 'rgba(0, 0, 0, 0)'
    && g('thumbRow').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the badge row holds TWO badges, so it keeps its ground and they stay legible',
  g('thumbBadges').backgroundColor, g('thumbBadges').backgroundColor === BLACK);
t('the picture underneath keeps the image ground',
  g('thumbImg').backgroundColor, g('thumbImg').backgroundColor === 'rgb(128, 128, 128)');
// --- a layer inside a player is a window onto the picture ------------------
t('a caption layer inside a player keeps no ground of its own, cue text and all',
  g('capLayer').backgroundColor, g('capLayer').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and the cue box inside it keeps one, so a subtitle sits on black and not on the film',
  g('cueBox').backgroundColor, g('cueBox').backgroundColor === BLACK);
t('a layer over the whole film is unpainted even though controls sit deep inside it',
  g('ovLayer').backgroundColor, g('ovLayer').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...while the bars within it, holding their buttons as CHILDREN, keep their grounds',
  g('ovTop').backgroundColor + ' / ' + g('ovBottom').backgroundColor,
  g('ovTop').backgroundColor === BLACK && g('ovBottom').backgroundColor === BLACK);
t('the transport bar holds a control, so it is chrome and keeps its ground',
  g('transportBar').backgroundColor, g('transportBar').backgroundColor === BLACK);
t('<body> is not a player: a page with a background film still paints its own content',
  g('pageBlock').backgroundColor, g('pageBlock').backgroundColor === BLACK);

t('a CSS triangle keeps its transparent sides (recoloured, it is a solid square)',
  g('playArrow').borderTopColor + ' / ' + g('playArrow').borderLeftColor,
  g('playArrow').borderTopColor === 'rgba(0, 0, 0, 0)'
    && g('playArrow').borderLeftColor === 'rgb(255, 255, 255)');

// --- an empty link is a picture, exactly as an empty control is ------------
t('an empty link keeps the background image that IS its wordmark',
  g('wordmark').backgroundImage === 'none' ? 'none' : 'kept',
  g('wordmark').backgroundImage !== 'none');
t('and gets the same ground, its ink being as likely to be dark',
  g('wordmark').backgroundColor, g('wordmark').backgroundColor === 'rgb(128, 128, 128)');

// --- a filter would repaint the ground along with the picture --------------
t('an image the page monochromes keeps our ground (filtered, glyph and ground merge)',
  g('filtIcon').filter + ' / ' + g('filtIcon').backgroundColor,
  g('filtIcon').filter === 'none' && g('filtIcon').backgroundColor === 'rgb(128, 128, 128)');

// --- the field's own floating label ---------------------------------------
t('a floating label is NOT painted (painted, the field eats every keystroke)',
  g('flLabel').backgroundColor, g('flLabel').backgroundColor === 'rgba(0, 0, 0, 0)');
t('nor is the leading icon it carries',
  g('flIcon').backgroundColor, g('flIcon').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the field under it still shows what is typed',
  g('flInput').backgroundColor + ' / ' + g('flInput').color,
  g('flInput').backgroundColor === BLACK && g('flInput').color === YELLOW);
t('a field with a leading adornment keeps the room the site made for it',
  g('flInput').paddingLeft, g('flInput').paddingLeft === '34px');
t('a field whose leading icon is a button keeps the room the site made for it',
  g('glassInp').paddingLeft, g('glassInp').paddingLeft === '40px');
t('a field with nothing beside it but a hidden input still gets the pill padding',
  g('plainInp').paddingLeft + ' vs 0.7em of ' + g('plainInp').fontSize,
  Math.abs(parseFloat(g('plainInp').paddingLeft) - 0.7 * parseFloat(g('plainInp').fontSize)) < 0.5);
t('a span that follows no control is content and keeps its ground',
  g('plainSpan').backgroundColor, g('plainSpan').backgroundColor === BLACK);

// --- design tokens, the only thing that crosses a shadow boundary ----------
const tok = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
t('the page ink token is moved off the site value', tok('--foreground'),
  tok('--foreground') === '#ffff00');
{
  // A CoEditor-shaped widget: its stylesheet lives inside the shadow root, where none of our
  // rules apply and its own `:root` matches nothing. Only the inherited token reaches it.
  const sr = document.getElementById('shadowHost').attachShadow({mode: 'open'});
  sr.innerHTML = '<style>:root{--foreground:#0a0a0a;--muted-foreground:#737373}'
    + '.text-foreground{color:var(--foreground)}'
    + '.text-muted-foreground{color:var(--muted-foreground)}</style>'
    + '<p class="text-foreground" id="sdBody">a comment body</p>'
    + '<p class="text-muted-foreground" id="sdTime">3d ago</p>'
    + '<p id="sdPlain">an author name, no colour class of its own</p>';
  const sd = id => getComputedStyle(sr.getElementById(id));
  t('shadow-DOM body text is reached through the token', sd('sdBody').color,
    sd('sdBody').color === YELLOW);
  t('shadow-DOM secondary text keeps a rank of its own', sd('sdTime').color,
    sd('sdTime').color === 'rgb(153, 153, 0)');
  t('shadow-DOM text with no colour class inherits through the host', sd('sdPlain').color,
    sd('sdPlain').color === YELLOW);
}

{
  // A Pharos link and two Pharos buttons: the face is drawn in the shadow root from the tokens.
  const host = document.getElementById('phShadow');
  const sr = host.attachShadow({mode: 'open'});
  sr.innerHTML = '<style>#link-element{color:var(--pharos-color-interactive-secondary)}'
    + '#sec{color:var(--pharos-button-color-base-secondary-text-base);background:transparent}'
    + '#pri{color:var(--pharos-button-color-base-primary-text-base);'
    + 'background-color:var(--pharos-button-color-base-primary-background-base)}</style>'
    + '<a id="link-element" href="#">Cite</a><button id="sec">Register</button><button id="pri">Log in</button>';
  const ph = id => getComputedStyle(sr.getElementById(id));
  t('a Pharos link drawn in a shadow root gets the link ink through its token',
    ph('link-element').color, ph('link-element').color === 'rgb(0, 255, 255)');
  t('...a transparent-faced Pharos button gets the label ink',
    ph('sec').color, ph('sec').color === YELLOW);
  t('...and the primary button keeps the pair the site made, white on red',
    ph('pri').color + ' / ' + ph('pri').backgroundColor,
    ph('pri').color === 'rgb(255, 255, 255)' && ph('pri').backgroundColor === 'rgb(153, 0, 0)');
}

{
  // Audible: the theme host redeclares its tokens on :host, as the real one does.
  const theme = document.getElementById('adTheme');
  theme.attachShadow({mode: 'open'}).innerHTML =
    '<style>:host{--csstools-color-scheme--light:initial;--adbl-primary-fill:#010e19;'
    + '--adbl-link:#0e5b9b;--adbl-surface:#ffffff}</style><slot></slot>';
  const sr = document.getElementById('adShadow').attachShadow({mode: 'open'});
  sr.innerHTML = '<style>#t{color:var(--adbl-primary-fill)} #l{color:var(--adbl-link)}'
    + '#p{background-color:var(--adbl-surface)}'
    + '#a{background-color:var(--adbl-accent);color:var(--adbl-on-accent)}'
    + '#s{--csstools-light-dark-toggle--0:var(--csstools-color-scheme--light) #4a6687;'
    + 'border:2px solid var(--csstools-light-dark-toggle--0, #c0d2e9)}</style>'
    + '<p id="t">Title</p><a id="l" href="#">Author</a><div id="p">tile</div>'
    + '<button id="a">Try</button><div id="s">search</div>';
  const ad = id => getComputedStyle(sr.getElementById(id));
  t('an Audible label drawn in a shadow root gets yellow through its token, past two redeclarations',
    ad('t').color, ad('t').color === YELLOW);
  t('...its link gets the link ink', ad('l').color, ad('l').color === 'rgb(0, 255, 255)');
  t('...the tile under it goes black', ad('p').backgroundColor,
    ad('p').backgroundColor === 'rgb(0, 0, 0)');
  t('...a light-dark() pair takes the dark half the system ships', ad('s').borderTopColor,
    ad('s').borderTopColor === 'rgb(74, 102, 135)');
  t('...and the accent button keeps its own pair', ad('a').backgroundColor + ' / ' + ad('a').color,
    ad('a').backgroundColor === 'rgb(255, 160, 0)' && ad('a').color === 'rgb(1, 14, 25)');
}
t('a wordmark drawn as inline SVG under a logo name gets the image ground',
  g('svgLogo').backgroundColor, g('svgLogo').backgroundColor === 'rgb(128, 128, 128)');
t('...but an icon SVG in a plain link does not', g('svgIcon').backgroundColor,
  g('svgIcon').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...nor a logo that is an icon in its link’s ink', g('svgLogoIcon').backgroundColor,
  g('svgLogoIcon').backgroundColor === 'rgba(0, 0, 0, 0)');

// --- colour samples --------------------------------------------------------
// A legend key is a blank span whose inline colour is the content, and nothing of ours may match
// it -- no `!important` of ours can defer to the page's normal inline value, so the painters
// stop at it with a `:where()` that costs no specificity.
t('a legend key keeps its inline colour (bare non-breaking spaces)',
  g('keyLegacy').backgroundColor, g('keyLegacy').backgroundColor === 'rgb(148, 197, 222)');
t('...and when the parser wraps each space in a child span', g('keyParsoid').backgroundColor,
  g('keyParsoid').backgroundColor === 'rgb(202, 0, 32)');
t('the child spans inside it are not painted either (they cover the swatch)',
  g('keyEntity').backgroundColor, g('keyEntity').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the named form keeps its colour too', g('keyNamed').backgroundColor,
  g('keyNamed').backgroundColor === 'rgb(211, 211, 211)');
t('a colour-coded cell keeps the pair the page made legible',
  g('cellPair').backgroundColor + ' / ' + g('cellPair').color,
  g('cellPair').backgroundColor === 'rgb(176, 206, 255)' && g('cellPair').color === BLACK);
t('a link in it shows the colour the page gave links, not cyan on pale',
  g('cellLink').color + ' / ' + g('cellLink').backgroundColor,
  g('cellLink').color === 'rgb(0, 102, 204)' && g('cellLink').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...and hovered it takes no fill (a hover fill paints too)',
  g('cellLinkHov').backgroundColor + ' / ' + g('cellLinkHov').color,
  g('cellLinkHov').backgroundColor === 'rgba(0, 0, 0, 0)' && g('cellLinkHov').color === 'rgb(0, 102, 204)');
t('an empty stripe cell keeps its ground (no ink to worry about)',
  g('stripeCell').backgroundColor, g('stripeCell').backgroundColor === 'rgb(6, 113, 176)');
t('a <div> with an inline pair is still painted (a framework container is not a sample)',
  g('divPair').backgroundColor + ' / ' + g('divPairText').color,
  g('divPair').backgroundColor === BLACK && g('divPairText').color === YELLOW);
t('a Google-Docs paste (transparent ground, black ink) is still painted, ink yellow',
  g('gdocs').backgroundColor + ' / ' + g('gdocs').color,
  g('gdocs').backgroundColor === BLACK && g('gdocs').color === YELLOW);
t('a ground with text and no inline ink is still painted',
  g('hilite').backgroundColor + ' / ' + g('hilite').color,
  g('hilite').backgroundColor === BLACK && g('hilite').color === YELLOW);

// --- marks: an empty span in a table cell, whose colour IS the result ------
t('a win bar (an empty span in a cell carrying a red gradient) keeps its picture',
  g('winBar').backgroundImage === 'none' ? 'none' : 'kept', g('winBar').backgroundImage !== 'none');
t('and is not painted under it either', g('winBar').backgroundColor,
  g('winBar').backgroundColor === 'rgba(0, 0, 0, 0)');
t('a filled circle keeps its fill', g('kuroMark').backgroundColor,
  g('kuroMark').backgroundColor === 'rgb(44, 44, 44)');
t('a hollow one stays hollow', g('siroMark').backgroundColor,
  g('siroMark').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and the ring around both is yellow (a border is chrome, and chrome is recoloured)',
  g('siroMark').borderTopColor + ' / ' + g('kuroMark').borderTopColor,
  g('siroMark').borderTopColor === YELLOW && g('kuroMark').borderTopColor === YELLOW);
// --- mask icons: an empty icon box whose ground is its ink ------------------
t('a mask icon spelled with currentColor takes our ink as its ground',
  g('maskIcon').backgroundColor, g('maskIcon').backgroundColor === YELLOW);
t('in an <i> as in a span', g('maskI').backgroundColor, g('maskI').backgroundColor === YELLOW);
t('a mask icon with a ground of its own keeps it (the ink the page chose, not our black)',
  g('maskGrey').backgroundColor, g('maskGrey').backgroundColor === 'rgb(84, 89, 93)');
t('and so does one inside the label that follows a checkbox',
  g('maskInLabel').backgroundColor, g('maskInLabel').backgroundColor === 'rgb(84, 89, 93)');
t('the glass that follows a search field keeps its ink too', g('maskGlass').backgroundColor,
  g('maskGlass').backgroundColor === 'rgb(84, 89, 93)');
t('but the face that follows a radio is cleared (a white disc otherwise)',
  g('radioFace').backgroundColor, g('radioFace').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the label around it is still cleared', g('maskLabel').backgroundColor,
  g('maskLabel').backgroundColor === 'rgba(0, 0, 0, 0)');
t('a box named icon that holds words is painted like any other', g('iconWords').backgroundColor,
  g('iconWords').backgroundColor === 'rgb(0, 0, 0)');
t('an empty CELL beside them keeps the sweep (its white would be a hole in the row)',
  g('lossCell').backgroundColor, g('lossCell').backgroundColor === 'rgba(0, 0, 0, 0)');
t('so does an empty div in a cell (a mark is a span)',
  g('cellDiv').backgroundColor, g('cellDiv').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and an empty span outside a cell',
  g('looseSpan').backgroundColor, g('looseSpan').backgroundColor === 'rgba(0, 0, 0, 0)');

// --- the transcription over a scanned page ---------------------------------
t('a transcription layer is not painted (it is a window onto the scan)',
  g('textLayer').backgroundColor, g('textLayer').backgroundColor === 'rgba(0, 0, 0, 0)');
t('nor are its paragraphs, lines and words',
  [g('ocrPara'), g('ocrLine'), g('ocrWord')].map(c => c.backgroundColor).join(' / '),
  [g('ocrPara'), g('ocrLine'), g('ocrWord')].every(c => c.backgroundColor === 'rgba(0, 0, 0, 0)'));
t('and the words stay invisible, as the page wrote them',
  g('ocrWord').color, g('ocrWord').color === 'rgba(0, 0, 0, 0)');
t('a face the page wrote on the word is kept, so it keeps the scanned word\\'s width',
  g('pdfWord').fontFamily, /serif/.test(g('pdfWord').fontFamily)
    && !/Arial/.test(g('pdfWord').fontFamily));
t('...and the line keeps the height the page pinned it to',
  g('ocrLine').lineHeight, g('ocrLine').lineHeight === '112px');
t('...and its alignment, which is the right edge in an RTL book',
  g('ocrPara').textAlign, g('ocrPara').textAlign === 'start');
t('PDF.js spells the same layer with a hyphen, and is spared too',
  g('pdfTextLayer').backgroundColor + ' / ' + g('pdfWord').color,
  g('pdfTextLayer').backgroundColor === 'rgba(0, 0, 0, 0)'
    && g('pdfWord').color === 'rgba(0, 0, 0, 0)');
t('the picture under it keeps image-ground grey', g('scanImg').backgroundColor,
  g('scanImg').backgroundColor === 'rgb(128, 128, 128)');
t('a caption beside the layer is ordinary content and is still painted',
  g('scanCaption').backgroundColor + ' / ' + g('scanCaption').color,
  g('scanCaption').backgroundColor === BLACK && g('scanCaption').color === YELLOW);
t('and the page holding both is painted (only the layer is spared)',
  g('scanPage').backgroundColor, g('scanPage').backgroundColor === BLACK);
// A face the page does not declare on the layer is inherited from <body>, which the sans blanket
// has already set to Arial — no :not() can hold that back, since there is no value meaning "the
// font this page wanted". BookReader is that case: it pins the line-height in pixels and leaves
// the face to inherit, so its word boxes narrow by about a tenth and a selection highlight sits
// slightly narrow on the scan. The words themselves are right, and invisible, which is what the
// ground and ink exclusions are for.
checks.push({name: 'NOTE an inherited face still reaches the layer (BookReader)',
             got: g('ocrWord').fontFamily, ok: true});

// --- transparent artwork ---------------------------------------------------
t('image ground is mid grey, so neither dark nor light ink can vanish',
  g('img').backgroundColor, g('img').backgroundColor === 'rgb(128, 128, 128)');
t('a drawing surface is a window: an <svg> takes no ground, so a full-size one is not a sheet',
  g('inline-svg').backgroundColor, g('inline-svg').backgroundColor === 'rgba(0, 0, 0, 0)');

// --- the eleventh layer: the chrome stacked over a map ---------------------
t('a <canvas> is a window too, so the labels laid over the tiles are not a sheet',
  g('mapCanvas').backgroundColor, g('mapCanvas').backgroundColor === 'rgba(0, 0, 0, 0)');
t('...and so is the <svg> of outlines beside it',
  g('mapGeometry').backgroundColor, g('mapGeometry').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the chrome host beside the viewport is a layer (boxes and a control, nothing else)',
  g('mapChrome').backgroundColor, g('mapChrome').backgroundColor === 'rgba(0, 0, 0, 0)');
t('and so is each layer inside it, or the map is black twice over',
  g('mapChromeInner').backgroundColor + ' / ' + g('mapToolbar').backgroundColor,
  g('mapChromeInner').backgroundColor === 'rgba(0, 0, 0, 0)'
    && g('mapToolbar').backgroundColor === 'rgba(0, 0, 0, 0)');
t('the promo card holds a heading, a picture and a link, so it KEEPS its ground',
  g('mapPromo').backgroundColor, g('mapPromo').backgroundColor === BLACK);
t('the viewport itself is not chrome and keeps its ground (it lies behind the tiles)',
  g('mapViewport').backgroundColor, g('mapViewport').backgroundColor === BLACK);
t('a decorative background-image is removed (strip-backdrops now ships on)',
  g('gradbar').backgroundImage, g('gradbar').backgroundImage === 'none');
t('an empty box named as a picture keeps it (logo, badge, sprite, avatar)',
  g('logoDiv').backgroundImage === 'none' ? 'none' : 'kept',
  g('logoDiv').backgroundImage !== 'none');
t('a sprite icon keeps its background-image', g('sprite').backgroundImage,
  g('sprite').backgroundImage !== 'none');
t('a table cell loses its gradient strip (from bg blocks, not strip-backdrops)',
  g('thead').backgroundImage, g('thead').backgroundImage === 'none');
t('a logo drawn as a background behind text SURVIVES (the jisho.org pattern)',
  g('logo').backgroundImage, g('logo').backgroundImage !== 'none');
checks.push({name: 'NOTE :empty vs whitespace-only element', ok: true,
             got: g('gradbar-ws').backgroundImage === 'none' ? 'whitespace ignored, stripped'
                                                             : 'whitespace counts, kept'});

// --- a player's own DOCUMENT, and the chrome it stacks beside the film -----
// The twelfth layer reads a DOCUMENT, not a page: a <body> that holds a film and whose own
// children are nothing but boxes and scripts. This fixture page is a page, so the shape has to
// be built in a document of its own -- an about:blank iframe inherits this origin, so the very
// same sheets can be cloned into it and the cascade is the one that ships.
{
  const fr = document.createElement('iframe');
  fr.id = 'playerDocFrame';
  fr.setAttribute('style', 'width:320px;height:180px;border:0');
  document.body.appendChild(fr);
  const d = fr.contentDocument;
  d.open();
  // `stylus-iframe` is what the content script writes on <html> in every frame (exposeIframes,
  // which the fork ships on); the rule reads it so that a top-level <body> is never an anchor.
  d.write('<!doctype html><html stylus-iframe="https://page.example"><head></head><body>'
    + '<div id="pdPlayer"><div id="pdMovie"><div id="pdBox"><video id="pdVideo"></video>'
    +   '</div></div></div>'
    + '<div id="pdChrome"><pd-host><pd-inner>'
    +   '<div id="pdBar"><button id="pdBtn">Play</button></div>'
    +   '<div id="pdLayer"><div id="pdInner">a caption cue</div></div>'
    + '</pd-inner></pd-host></div>'
    + '</body></html>');
  d.close();
  d.body.appendChild(d.createElement('script'));   // a player's body holds these too
  d.body.appendChild(d.createElement('style'));
  for (const el of document.querySelectorAll('style[data-name]')) d.head.appendChild(el.cloneNode(true));
  const gp = id => fr.contentWindow.getComputedStyle(d.getElementById(id));
  t('a player document paints its own grounds like any other (the film box is black)',
    gp('pdPlayer').backgroundColor, gp('pdPlayer').backgroundColor === BLACK);
  t('the chrome laid beside the film is a layer, whatever its one child is called',
    gp('pdChrome').backgroundColor, gp('pdChrome').backgroundColor === 'rgba(0, 0, 0, 0)');
  t('...and a layer inside it is one too, three component hosts down',
    gp('pdLayer').backgroundColor, gp('pdLayer').backgroundColor === 'rgba(0, 0, 0, 0)');
  t('a bar holding its <button> directly is chrome to sit on, and KEEPS its ground',
    gp('pdBar').backgroundColor, gp('pdBar').backgroundColor === BLACK);
  t('a box holding words keeps its ground, so a cue sits on black and not on the film',
    gp('pdInner').backgroundColor, gp('pdInner').backgroundColor === BLACK);
  d.documentElement.removeAttribute('stylus-iframe');
  t('...and without the frame attribute the same document is left alone (a top-level page)',
    gp('pdChrome').backgroundColor, gp('pdChrome').backgroundColor === BLACK);
  d.documentElement.setAttribute('stylus-iframe', 'https://page.example');
}
t('the same shape on a PAGE is untouched: this body has prose in it, so it is not a player doc',
  g('notPlayerChrome').backgroundColor + ' / ' + g('npcInner').backgroundColor,
  g('notPlayerChrome').backgroundColor === BLACK && g('npcInner').backgroundColor === BLACK);

// --- the thirteenth layer: the chrome a lightbox lays over its photo -------
const CLEAR = 'rgba(0, 0, 0, 0)';
t('a lightbox keeps the ground BEHIND its photo (the container is black)',
  g('lbContainer').backgroundColor + ' / ' + g('lbItem').backgroundColor,
  g('lbContainer').backgroundColor === BLACK && g('lbItem').backgroundColor === BLACK);
t('the top bar after the photo is laid over it, and so is the spinner box in it',
  g('lbTopBar').backgroundColor + ' / ' + g('lbSpinner').backgroundColor + ' / ' + g('lbCounter').backgroundColor,
  [g('lbTopBar'), g('lbSpinner'), g('lbCounter')].every(c => c.backgroundColor === CLEAR));
t('the site chrome after the scroll wrap is a layer, the window-sized box and all inside it',
  ['lbSlot', 'lbLayer', 'lbHeader', 'lbCaptionBox', 'lbCaption', 'lbFooter'].map(i => g(i).backgroundColor).join(' / '),
  ['lbSlot', 'lbLayer', 'lbHeader', 'lbCaptionBox', 'lbCaption', 'lbFooter'].every(i => g(i).backgroundColor === CLEAR));
t('...and the caption keeps its ink, sitting on the photo',
  g('lbCaption').color, g('lbCaption').color === YELLOW);
t('a control in the chrome keeps its pill',
  g('lbLike').backgroundColor + ' / ' + g('lbClose').backgroundColor,
  g('lbLike').backgroundColor === BLACK && g('lbClose').backgroundColor === BLACK);
t('the same shape WITHOUT the lightbox root is untouched',
  g('nlbAfter').backgroundColor + ' / ' + g('nlbAfterIn').backgroundColor,
  g('nlbAfter').backgroundColor === BLACK && g('nlbAfterIn').backgroundColor === BLACK);

// --- the fourteenth layer: the content box a shop's card lays over its photo -
t('the card keeps its ground and its media frame keeps the one behind the photo',
  g('cardInner').backgroundColor + ' / ' + g('cardMedia').backgroundColor,
  g('cardInner').backgroundColor === BLACK && g('cardMedia').backgroundColor === BLACK);
t('the content box after the media frame is laid over the photo, and the boxes in it',
  ['cardOver', 'cardOverInfo', 'cardBadgeBox'].map(i => g(i).backgroundColor).join(' / '),
  ['cardOver', 'cardOverInfo', 'cardBadgeBox'].every(i => g(i).backgroundColor === CLEAR));
t('...the badge pill keeps its ground, so it stays legible over the photo',
  g('cardBadge').backgroundColor, g('cardBadge').backgroundColor === BLACK);
t('...and the photo keeps the grey behind it',
  g('cardImg').backgroundColor, g('cardImg').backgroundColor !== CLEAR && g('cardImg').backgroundColor !== BLACK);
t("a forum's attachment tile: the sheet over the picture is unpainted",
  g('xfOver').backgroundColor, g('xfOver').backgroundColor === CLEAR);
t('...and the caption strip inside keeps a ground of its own',
  g('xfInfo').backgroundColor, g('xfInfo').backgroundColor === BLACK);

// --- an inline picture, and the content laid over it -------------------------
t('an empty box whose picture is written inline keeps its picture',
  g('bpPh').backgroundImage.slice(0, 20), g('bpPh').backgroundImage !== 'none');
t('...and the content beside it goes transparent, words and all',
  ['bpContent', 'bpHead'].map(i => g(i).backgroundColor).join(' / '),
  ['bpContent', 'bpHead'].every(i => g(i).backgroundColor === CLEAR));
t('...while a control in it keeps its pill',
  g('bpBtn').backgroundColor, g('bpBtn').backgroundColor !== CLEAR);
t('a box with an inline picture that holds words is no backdrop: its sibling keeps its ground',
  g('bpNotSib').backgroundColor, g('bpNotSib').backgroundColor === BLACK);

// --- the dialog shell without the role ----------------------------------------
t('a host holding a scrim and one window goes transparent, so the scrim dims the page',
  g('shHost').backgroundColor, g('shHost').backgroundColor === CLEAR);
t('...and the window keeps its ground',
  g('shWin').backgroundColor + ' / ' + g('shP').backgroundColor,
  g('shWin').backgroundColor === BLACK && g('shP').backgroundColor === BLACK);
t('a card holding a picture and its hover overlay is no modal, and keeps its ground',
  g('shCard').backgroundColor, g('shCard').backgroundColor === BLACK);

// --- the eighteenth layer: the words a page lays over its film --------------
t('the frame holding a film keeps its ground',
  g('foFrame').backgroundColor, g('foFrame').backgroundColor === BLACK);
t('a caption layer before the player box: the boxes and words in it go transparent',
  ['foBox', 'foHead', 'foP'].map(i => g(i).backgroundColor).join(' / '),
  ['foBox', 'foHead', 'foP'].every(i => g(i).backgroundColor === CLEAR));
t('...the poster button beside it is not in the layer and keeps its pill',
  g('foBtn').backgroundColor, g('foBtn').backgroundColor !== CLEAR);
t('an overlay after the player box: the same',
  ['fo2Box', 'fo2Words'].map(i => g(i).backgroundColor).join(' / '),
  ['fo2Box', 'fo2Words'].every(i => g(i).backgroundColor === CLEAR));
t('a modal scrim beside a section holding a heading and a video: the window keeps its ground',
  g('fmWin').backgroundColor + ' / ' + g('fmP').backgroundColor,
  g('fmWin').backgroundColor === BLACK && g('fmP').backgroundColor === BLACK);

// --- the seventeenth layer: a web component's host -------------------------
t('the component host of a design system is unpainted, its shadow root drawing the component',
  g('phModal').backgroundColor, g('phModal').backgroundColor === CLEAR);
t('...its slotted content keeps the ground the blankets give it',
  g('phBody').backgroundColor, g('phBody').backgroundColor === BLACK);
t('...and a custom element without the marker of the library keeps its ground',
  g('phNot').backgroundColor, g('phNot').backgroundColor === BLACK);

// --- the fifteenth layer: the box a corner ribbon is clipped by ------------
t('the span clipping a corner ribbon beside a picture is laid over the photo',
  g('ribClip').backgroundColor, g('ribClip').backgroundColor === CLEAR);
t('...the band inside it keeps its ground, so its words stay legible',
  g('ribBand').backgroundColor, g('ribBand').backgroundColor === BLACK);
t('...and its words keep the alignment the page gave them, centred on the visible middle',
  g('ribBand').textAlign, g('ribBand').textAlign === 'center');
t('...while text elsewhere is still aligned left',
  g('ribBadge').textAlign, g('ribBadge').textAlign === 'left');
t('...and a badge holding its words directly beside the picture keeps its ground',
  g('ribBadge').backgroundColor, g('ribBadge').backgroundColor === BLACK);
t('...and the tile and the link around the photo keep theirs',
  g('ribTile').backgroundColor + ' / ' + g('ribLink').backgroundColor,
  g('ribTile').backgroundColor === BLACK);

// --- the sixteenth layer: the touch-feedback layer laid across a control ---
t('the feedback layer after a button, holding two empty boxes, is laid over its icon',
  g('fbLayer').backgroundColor, g('fbLayer').backgroundColor === CLEAR);
t('...and one inside a button, after its label',
  g('fbIn').backgroundColor, g('fbIn').backgroundColor === CLEAR);
t('...the buttons themselves keep their ground',
  g('fbBtn').backgroundColor + ' / ' + g('fbBtn2').backgroundColor,
  g('fbBtn').backgroundColor === BLACK && g('fbBtn2').backgroundColor === BLACK);
t('...and the same shape away from any control keeps its ground',
  g('fbNot').backgroundColor, g('fbNot').backgroundColor === BLACK);
t('a switch keeps its track and its knob in the colours the page gave them',
  g('swBar').backgroundColor + ' / ' + g('swKnob').backgroundColor,
  g('swBar').backgroundColor === 'rgb(30, 80, 130)' && g('swKnob').backgroundColor === 'rgb(62, 166, 255)');
t('...while the box holding them is cleared, and the switch keeps its own ground',
  g('swBox').backgroundColor + ' / ' + g('swHost').backgroundColor,
  g('swBox').backgroundColor === CLEAR && g('swHost').backgroundColor === BLACK);

// --- links laid out as entries wear the button ink -------------------------
t('a sidebar row: a link beside its row controls is an entry, yellow',
  g('rowLink').color + ' / ' + g('rowLabel').color,
  g('rowLink').color === YELLOW && g('rowLabel').color === YELLOW);
t('...and a link in a nav list', g('navLink').color, g('navLink').color === YELLOW);
t("...and an aside's lone entry", g('asideLink').color, g('asideLink').color === YELLOW);
t('...but a link in a sentence in that aside stays a link', g('asideProse').color,
  g('asideProse').color === CYAN);

// --- a rich-text field is not painted, so the hint laid under it shows ----
t('an editable box and its empty paragraph are transparent, caret yellow',
  g('ed').backgroundColor + ' / ' + g('edPara').backgroundColor + ' / ' + g('ed').caretColor,
  g('ed').backgroundColor === CLEAR && g('edPara').backgroundColor === CLEAR
    && g('ed').caretColor === YELLOW);
t('...but contenteditable=false is no field and keeps its ground', g('edOff').backgroundColor,
  g('edOff').backgroundColor === BLACK);

// --- the twentieth layer: the gap in a toolbar -----------------------------
t('one box between two clusters of controls is a gap in the toolbar', g('tbGap').backgroundColor,
  g('tbGap').backgroundColor === CLEAR);
t("...and so is the gap's only child, the centring box laid across the row",
  g('tbGapIn').backgroundColor, g('tbGapIn').backgroundColor === CLEAR);
t('...but what that box holds in turn is content and keeps its ground',
  g('tbGapDeep').backgroundColor, g('tbGapDeep').backgroundColor === BLACK);
t('...and the same box beside one control only keeps its ground', g('tbNot').backgroundColor,
  g('tbNot').backgroundColor === BLACK);

// --- a backdrop picture, and a frame's click catcher -----------------------
t('a decorative picture among blocks is a backdrop and takes no grey', g('bdImg').backgroundColor,
  g('bdImg').backgroundColor === CLEAR);
t('...but a decorative icon beside its label keeps the grey', g('bdNot').backgroundColor,
  g('bdNot').backgroundColor === 'rgb(128, 128, 128)');
t("an empty control over a frame, named an overlay, is the frame's click catcher",
  g('g-1-overlay').backgroundColor, g('g-1-overlay').backgroundColor === CLEAR);
t('...but an empty close button beside a frame keeps the grey', g('frClose').backgroundColor,
  g('frClose').backgroundColor === 'rgb(128, 128, 128)');

// --- the twenty-first layer: a drop zone's frame ---------------------------
t("a drop zone laid last across a window, holding nothing two levels down, is transparent",
  g('dropZone').backgroundColor, g('dropZone').backgroundColor === CLEAR);
t('...while the content before it keeps its ground', g('dzList').backgroundColor,
  g('dzList').backgroundColor === BLACK);
t('...and the same structure standing alone keeps its ground', g('dzAlone').backgroundColor,
  g('dzAlone').backgroundColor === BLACK);
// The key is what keeps the rule cheap (RESTYLE COST in the generator): a frame that does not
// say `inset-0` in its class is not reached, and that is the stated limit.
t('...and one that does not name itself `inset-0` is not reached (the stated limit)',
  g('dzPlain').backgroundColor, g('dzPlain').backgroundColor === BLACK);
// --- the twenty-second layer: a mount point on the page --------------------
t('a body-level box whose whole content is an empty box is transparent',
  g('mountHost').backgroundColor, g('mountHost').backgroundColor === CLEAR);
t('...while the same box deeper in the page keeps its ground', g('mountDeep').backgroundColor,
  g('mountDeep').backgroundColor === BLACK);
t('...and a body-level box holding words keeps its ground', g('mountWords').backgroundColor,
  g('mountWords').backgroundColor === BLACK);
// --- the twenty-third layer: a collapsible panel's track --------------------
t("the frame around a panel that opens with an aria-expanded control is transparent",
  g('ptTrack').backgroundColor, g('ptTrack').backgroundColor === CLEAR);
t('...while the panel keeps its ground', g('ptPanel').backgroundColor,
  g('ptPanel').backgroundColor === BLACK);
t('...and a box holding one box that does not open keeps its ground', g('ptNot').backgroundColor,
  g('ptNot').backgroundColor === BLACK);
t("a sticky bar's track (an aside holding one box) is not painted", g('stTrack').backgroundColor,
  g('stTrack').backgroundColor === CLEAR);
t('...while the bar inside it keeps its ground', g('stBar').backgroundColor,
  g('stBar').backgroundColor === BLACK);
t('...and an aside holding a heading and a box keeps its ground', g('stPanel').backgroundColor,
  g('stPanel').backgroundColor === BLACK);

// --- known trade-off, reported not asserted -------------------------------
checks.push({name: 'NOTE italic <i> keeps page font (accepted trade-off)',
             got: g('italic').fontFamily, ok: true});

const fails = checks.filter(c => !c.ok);
const out = document.createElement('pre');
out.id = 'results';
out.textContent = checks.map(c => (c.ok ? 'PASS  ' : 'FAIL  ') + c.name + '  ->  ' + c.got).join('\\n')
  + '\\n\\n' + (fails.length ? fails.length + ' FAILED' : 'ALL ' + checks.length + ' PASSED');
out.setAttribute('style', 'all:initial;display:block;white-space:pre;font:13px monospace;'
  + 'background:#000;color:' + (fails.length ? '#ff5555' : '#00ff00') + ';padding:12px');
document.body.replaceChildren(out);
</script>
"""
out = os.path.join(ROOT, ".scratch", "verify.html")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w", encoding="utf-8").write(PAGE.replace("__SHEETS__", sheets))
print("%s  <-  %s (%d enabled global styles; off by default: %s; allowlisted: %s)"
      % (out, os.path.basename(lib_path), len(globals_),
         ", ".join(disabled) or "none", ", ".join(allowlisted) or "none"))
