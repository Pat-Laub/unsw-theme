#!/usr/bin/env python3
"""Generate KaTeX font metrics for the Pagella webfonts.

build_pagella_fonts.py swaps the glyphs KaTeX draws; this swaps the numbers
KaTeX lays them out with. KaTeX's renderer is metric-driven: for every
character it looks up [depth, height, italic, skew, width] in its own table,
compiled from Computer Modern, and turns those into inline styles. The italic
correction becomes a `margin-right` on the glyph, so with Pagella glyphs and
Computer Modern corrections every italic letter is followed by the wrong gap
-- `\\mathrm{Var}(X)` renders as "Var(X )".

Field meanings were confirmed against katex 0.18.4 in a browser rather than
read off the source: index 2 lands in `margin-right`, and an accent's `left`
is `skew - accentwidth/2` measured from the base box's centre. So KaTeX's skew
is TeX's: how far right of centre the accent sits, not an absolute anchor.
The OpenType MATH table instead stores an absolute TopAccentAttachment, hence
the `- width/2` below. Getting that backwards parks every accent to the right
of its letter, which is what the browser showed when this was first tried.

Values come from the same texgyrepagella-math.otf the webfonts are cut from:
advance widths from hmtx, height/depth from the glyph outline's bounding box,
italic correction and accent attachment from the MATH table. Characters
Pagella has no glyph for keep KaTeX's stock numbers, since those fall through
to KaTeX's own fonts anyway.

Usage (from the project root):
    uv run --with fonttools --with brotli python scripts/build_pagella_metrics.py \
        "$(kpsewhich texgyrepagella-math.otf)" \
        node_modules/katex/dist/katex.min.js unsw-theme/pagella/pagella-metrics.html
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from build_pagella_fonts import (ACCENTS, ALIASES, alias_accents, math_alphabet,
                                 respace_accents)

# KaTeX font name -> alphabet remap for the matching webfont.
# Mirrors the job list in build_pagella_fonts.py: these six are the roles the
# CSS repoints at Pagella. KaTeX's AMS, Caligraphic, Fraktur, Script, SansSerif,
# Typewriter and Size1-4 faces are untouched, so their metrics must stay stock.
FONTS = {
    "Main-Regular": None,
    "Main-Italic": "italic",
    "Main-Bold": "bold",
    "Main-BoldItalic": "bolditalic",
    "Math-Italic": "italic",
    "Math-BoldItalic": "bolditalic",
}


def stock_metrics(katex_js: Path) -> dict[str, dict[int, list[float]]]:
    """Pull KaTeX's own metric table out of katex.min.js.

    Parsed rather than imported: the table is a minified object literal with
    bare numeric keys and leading-dot numbers, so it is not JSON, but it is
    perfectly regular. Supplying a table replaces it wholesale, so the stock
    numbers are the base every font is edited on top of.
    """
    text = katex_js.read_text(encoding="utf-8")
    out: dict[str, dict[int, list[float]]] = {}
    for name in FONTS:
        anchor = text.find(f'"{name}":{{')
        if anchor < 0:
            raise SystemExit(f"{name} not found in {katex_js}")
        start = text.index("{", anchor + len(name) + 2)
        depth, end = 0, None
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        body = text[start + 1:end]
        table = {}
        for code, values in re.findall(r"(\d+):\[([^\]]*)\]", body):
            table[int(code)] = [float(v) for v in values.split(",")]
        out[name] = table
    return out


def pagella_tables(otf: Path):
    """Advance widths, outline bounds, italic corrections, accent anchors."""
    font = TTFont(otf)
    # The same substitutions the webfonts get, so the numbers describe the
    # glyphs actually shipped rather than the ASCII punctuation they replaced.
    alias_accents(font)
    respace_accents(font)
    upem = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    glyphset = font.getGlyphSet()

    info = font["MATH"].table.MathGlyphInfo
    corr = info.MathItalicsCorrectionInfo
    italic = dict(zip(corr.Coverage.glyphs,
                      [v.Value for v in corr.ItalicsCorrection]))
    top = info.MathTopAccentAttachment
    accent = dict(zip(top.TopAccentCoverage.glyphs,
                      [v.Value for v in top.TopAccentAttachment]))

    def metrics(glyph: str, respaced: bool = False) -> list[float]:
        pen = BoundsPen(glyphset)
        glyphset[glyph].draw(pen)
        # A blank glyph (space) has no outline and so no bounds.
        ymin, ymax = (0.0, 0.0) if pen.bounds is None else (pen.bounds[1], pen.bounds[3])
        width = hmtx[glyph][0]
        if respaced:
            # The MATH table still describes the glyph this slot used to hold,
            # so its correction and attachment point no longer mean anything.
            # KaTeX reads only an accent's width and height anyway: it centres
            # the accent on its own box and takes the skew from the *base*.
            anchor, slant = width / 2, 0
        else:
            anchor, slant = accent.get(glyph, width / 2), italic.get(glyph, 0)
        return [
            max(0.0, -ymin) / upem,                       # depth
            max(0.0, ymax) / upem,                        # height
            slant / upem,                                 # italic correction
            (anchor - width / 2) / upem,                  # skew
            width / upem,                                 # advance width
        ]

    return cmap, metrics


def build(otf: Path, katex_js: Path, out: Path) -> None:
    stock = stock_metrics(katex_js)
    cmap, metrics = pagella_tables(otf)

    tables: dict[str, dict[int, list[float]]] = {}
    covered = 0
    for name, style in FONTS.items():
        remap = math_alphabet(style) if style else {}
        table = {}
        for code, fallback in sorted(stock[name].items()):
            glyph = cmap.get(remap.get(code, code))
            if glyph is None:
                table[code] = fallback
                continue
            accent = code in ACCENTS or code in ALIASES
            table[code] = [round(v, 5) for v in metrics(glyph, accent)]
            covered += 1
        tables[name] = table

    payload = json.dumps(
        {name: {str(c): v for c, v in table.items()} for name, table in tables.items()},
        separators=(",", ":"),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(SHIM % payload, encoding="utf-8")
    total = sum(len(t) for t in tables.values())
    print(f"{out}: {covered}/{total} characters from Pagella, {out.stat().st_size} bytes")


SHIM = """<link rel="preload" href="/unsw-theme/pagella/fonts/PagellaKaTeXMain-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/unsw-theme/pagella/fonts/PagellaKaTeXMath-Italic.woff2" as="font" type="font/woff2" crossorigin>
<script>
// Generated by scripts/build_pagella_metrics.py -- do not edit.
// KaTeX sizes every box from its built-in Computer Modern metrics. The Pagella
// webfonts change the glyphs but not those numbers, which leaves the italic
// correction (emitted as margin-right) measured for the wrong font: "Var(X )".
// Feeding KaTeX the real Pagella metrics fixes the spacing at its source.
// Runs in the head, before Quarto renders the page's math on DOMContentLoaded.
// The self-hosted katex.min.js carries `defer`, so it has not executed at parse
// time; its load event fires when it does, which is still before
// DOMContentLoaded and so before the rendering block runs.
(function () {
  "use strict";
  var metrics = %s;
  function apply() {
    if (typeof katex === "undefined" || !katex.__setFontMetrics) return;
    Object.keys(metrics).forEach(function (font) {
      katex.__setFontMetrics(font, metrics[font]);
    });
    // KaTeX skews an accent only over a bare character, and stock \\boldsymbol
    // wraps even a single one in an mclass, so \\hat{\\boldsymbol{\\theta}} lost
    // the glyph's skew. Hand a lone character back as the plain font node.
    katex.__defineFunction({
      type: "mclass",
      names: ["\\\\boldsymbol", "\\\\bm"],
      numArgs: 1,
      handler: function (context, args) {
        var body = args[0];
        var font = {type: "font", mode: context.parser.mode, font: "boldsymbol", body: body};
        var base = body;
        while ((base.type === "ordgroup" || base.type === "color") && base.body.length === 1) base = base.body[0];
        if (base.type === "mathord" || base.type === "textord") return font;
        var first = body.type === "ordgroup" && body.body.length ? body.body[0] : body;
        var binrel = first.type === "atom" && (first.family === "bin" || first.family === "rel");
        return {type: "mclass", mode: context.parser.mode, mclass: binrel ? "m" + first.family : "mord",
                body: [font], isCharacterBox: base.type === "atom"};
      }
    });
    // KaTeX skews a wide accent by trimming twice the skew off its left end,
    // so a \\widehat came out narrower than its letter. Shift it by the skew.
    function widen(html) {
      return html.replace(/width:\\s*calc\\(100%% - ([\\d.]+)em\\);\\s*margin-left:\\s*\\1em/g,
        function (match, twice) { return "width:100%%;margin-left:" + twice / 2 + "em"; });
    }
    var render = katex.render, renderToString = katex.renderToString;
    katex.render = function (tex, element, options) {
      render(tex, element, options);
      element.querySelectorAll(".svg-align[style]").forEach(function (span) {
        span.setAttribute("style", widen(span.getAttribute("style")));
      });
    };
    katex.renderToString = function (tex, options) {
      return widen(renderToString(tex, options));
    };
  }
  if (typeof katex !== "undefined" && katex.__setFontMetrics) {
    apply();
    return;
  }
  var script = document.querySelector('script[src$="katex.min.js"]');
  if (script) {
    script.addEventListener("load", apply);
  } else {
    document.addEventListener("DOMContentLoaded", apply);
  }
})();
</script>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="texgyrepagella-math.otf")
    parser.add_argument("katex", type=Path, help="katex.min.js to read stock metrics from")
    parser.add_argument("output", type=Path, help="HTML partial to write")
    args = parser.parse_args()
    build(args.source, args.katex, args.output)


if __name__ == "__main__":
    main()
