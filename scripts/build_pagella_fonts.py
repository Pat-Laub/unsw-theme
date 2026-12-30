#!/usr/bin/env python3
"""Build Pagella-flavoured webfonts for a KaTeX proof of concept.

The script remaps Unicode Mathematical Alphanumeric Symbols from TeX Gyre
Pagella Math into the ASCII slots that KaTeX addresses through its Main and
Math font families, and drops the characters KaTeX cannot lay out.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from fontTools import subset
from fontTools.misc.transform import Offset
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont


UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"
# In the order of Unicode's math Greek alphabets, which put theta symbol where
# U+03A2 is unassigned, and the variant forms after omega.
GREEK_UPPER = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡϴΣΤΥΦΧΨΩ"
GREEK_LOWER = "αβγδεζηθικλμνξοπρςστυφχψω∂ϵϑϰϕϱϖ"

# KaTeX reaches for its accents at fixed codepoints, chosen because Computer
# Modern keeps accent-shaped glyphs there; a text face does not. Which
# codepoint carries which accent was read off the rendered DOM rather than
# guessed: \hat is U+005E, \tilde U+007E, \bar U+02C9, \vec U+20D7. The check,
# breve, dot, dieresis, acute, grave and ring slots already hold proper
# spacing accents and are left alone.
#
# ACCENTS redraws a slot from a combining glyph. Pagella's asciicircum spans
# y 283-689 and its asciitilde y 182-341, a swung dash sitting near the
# baseline, so \hat{X} came out struck through the letter and \tilde{y} inside
# it. The combining accents sit at the right height but carry no advance, at
# negative x ready to overhang the previous character, so each is redrawn onto
# an advance of its own. U+20D7 maps to itself: the arrow is already the right
# glyph, it just has no advance to be centred on.
ACCENTS = {0x005E: 0x0302, 0x007E: 0x0303, 0x20D7: 0x20D7}

# ALIASES points a slot at a glyph that already exists elsewhere in the font.
# Pagella has no U+02C9, so \bar fell through to whatever serif the browser
# picked while KaTeX went on measuring it as Computer Modern -- leaving the bar
# sitting right of the letter it belonged to. U+00AF is the same macron with a
# usable advance.
# KaTeX keeps the dotless i and j of \imath and \jmath in private-use slots of
# its Math face, and reaches for \acute, \grave and the two small triangles at
# codepoints Pagella leaves empty. A private-use slot has no fallback, so those
# two symbols vanished outright; the others were resolving to the CSS stack's
# serif and setting in the wrong face.
ALIASES = {
    0x02C9: 0x00AF,
    0x02CA: 0x00B4,
    0x02CB: 0x0060,
    0x25B9: 0x25B7,
    0x25C3: 0x25C1,
    0xE131: 0x1D6A4,
    0xE237: 0x1D6A5,
}

# KaTeX draws the \not slash from U+E020, a private-use slot in its own Main
# face, and overlaps it onto the following relation with \mathrlap. Pagella has
# no such slot, so the slash fell through to a notdef and \neq set as a plain
# "=". Pagella's combining U+0338 is the same outline as its solidus but parked
# at negative x to back up over the preceding glyph, which \mathrlap does not
# do; so the slot is redrawn as a spacing slash centred on the relation it
# covers, which is how KaTeX positions its own U+E020, and U+E020 is pointed at
# it. NOT_SLASH names the outline to copy and the relation to centre and size
# it against.
NOT_SLASH = {"source": 0x002F, "relation": 0x003D, "target": 0x0338, "slot": 0xE020}


def math_alphabet(style: str) -> dict[int, int]:
    starts = {
        "italic": (0x1D434, 0x1D44E),
        "bold": (0x1D400, 0x1D41A),
        "bolditalic": (0x1D468, 0x1D482),
    }
    upper_start, lower_start = starts[style]
    mapping = {ord(ch): upper_start + i for i, ch in enumerate(UPPER)}
    mapping.update({ord(ch): lower_start + i for i, ch in enumerate(LOWER)})
    if style == "italic":
        # Unicode reserves the italic h at U+210E rather than U+1D455.
        mapping[ord("h")] = 0x210E
    # Greek too, or \mu set upright and \boldsymbol{\mu} in the regular weight.
    greek = {"italic": (0x1D6E2, 0x1D6FC), "bold": (0x1D6A8, 0x1D6C2),
             "bolditalic": (0x1D71C, 0x1D736)}
    if style in greek:
        upper_start, lower_start = greek[style]
        mapping.update({ord(ch): upper_start + i for i, ch in enumerate(GREEK_UPPER)})
        mapping.update({ord(ch): lower_start + i for i, ch in enumerate(GREEK_LOWER)})
    return mapping


def alias_accents(font: TTFont) -> None:
    """Point the ALIASES slots at a glyph the font already has."""
    best = font.getBestCmap()
    for target, source in ALIASES.items():
        glyph = best.get(source)
        if glyph is None:
            continue
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[target] = glyph


def respace_accents(font: TTFont) -> None:
    """Rewrite the ASCII accent slots with spacing forms of Pagella's accents.

    The combining glyph is redrawn shifted so its ink starts at the origin, and
    given an advance equal to its own width. That leaves it centred on its own
    box, which is what KaTeX's accent placement assumes: it centres the accent
    over the base and then shifts by the skew from the metrics table.

    The charstring is replaced under the existing glyph name rather than a new
    glyph being appended, which keeps the cmap, charset and glyph order intact.
    """
    best = font.getBestCmap()
    glyphs = font.getGlyphSet()
    charstrings = font["CFF "].cff[font["CFF "].cff.fontNames[0]].CharStrings
    for target, source in ACCENTS.items():
        dest, src = best.get(target), best.get(source)
        if dest is None or src is None:
            continue
        bounds = BoundsPen(glyphs)
        glyphs[src].draw(bounds)
        if bounds.bounds is None:
            continue
        xmin, _, xmax, _ = bounds.bounds
        width = round(xmax - xmin)
        pen = T2CharStringPen(width, None)
        glyphs[src].draw(TransformPen(pen, Offset(-xmin, 0)))
        charstring = pen.getCharString()
        # A freshly drawn charstring carries no private dict or subrs, and CFF
        # cannot recompute the font bounding box without them.
        previous = charstrings[dest]
        charstring.private = previous.private
        charstring.globalSubrs = previous.globalSubrs
        charstrings[dest] = charstring
        font["hmtx"][dest] = (width, 0)


def draw_not_slash(font: TTFont) -> None:
    """Rebuild the combining-solidus slot as KaTeX's spacing \not slash."""
    best = font.getBestCmap()
    glyphs = font.getGlyphSet()
    charstrings = font["CFF "].cff[font["CFF "].cff.fontNames[0]].CharStrings
    dest = best.get(NOT_SLASH["target"])
    src = best.get(NOT_SLASH["source"])
    relation = best.get(NOT_SLASH["relation"])
    if dest is None or src is None or relation is None:
        return
    spans = []
    for glyph in (src, relation):
        bounds = BoundsPen(glyphs)
        glyphs[glyph].draw(bounds)
        if bounds.bounds is None:
            return
        spans.append(bounds.bounds)
    (xmin, _, xmax, _), (rxmin, _, rxmax, _) = spans
    width = font["hmtx"][relation][0]
    offset = round((rxmin + rxmax) / 2 - (xmin + xmax) / 2)
    pen = T2CharStringPen(width, None)
    glyphs[src].draw(TransformPen(pen, Offset(offset, 0)))
    charstring = pen.getCharString()
    previous = charstrings[dest]
    charstring.private = previous.private
    charstring.globalSubrs = previous.globalSubrs
    charstrings[dest] = charstring
    font["hmtx"][dest] = (width, round(xmin + offset))
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap[NOT_SLASH["slot"]] = dest


def katex_characters(katex_js: Path) -> set[int]:
    """The characters KaTeX has metrics for in its Main and Math faces."""
    text = katex_js.read_text(encoding="utf-8")
    tables = re.findall(r'"(?:Main|Math)-\w+":\{([^}]*)\}', text)
    return {int(code) for table in tables for code in re.findall(r"(\d+):\[", table)}


def keep_characters(font: TTFont, characters: set[int]) -> None:
    # KaTeX has its own metrics, so it never reads MATH.
    options = subset.Options(bidi_closure=False)
    options.drop_tables += ["MATH", "FFTM"]
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=characters)
    subsetter.subset(font)


def rename_font(font: TTFont, family: str, subfamily: str) -> None:
    names = font["name"].names
    full = f"{family} {subfamily}"
    postscript = full.replace(" ", "-")
    replacements = {1: family, 2: subfamily, 4: full, 6: postscript}
    for record in names:
        if record.nameID in replacements:
            record.string = replacements[record.nameID].encode(
                "utf-16-be" if record.isUnicode() else "latin-1"
            )


def build(source: Path, output: Path, family: str, subfamily: str,
          style: str | None, characters: set[int]) -> None:
    font = TTFont(source)
    alias_accents(font)
    respace_accents(font)
    draw_not_slash(font)
    best = font.getBestCmap()
    if style:
        remap = math_alphabet(style)
        for table in font["cmap"].tables:
            if not table.isUnicode():
                continue
            for target, source_codepoint in remap.items():
                glyph = best.get(source_codepoint)
                if glyph:
                    table.cmap[target] = glyph
    keep_characters(font, characters)
    rename_font(font, family, subfamily)
    font.flavor = "woff2"
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("katex_js", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    characters = katex_characters(args.katex_js)

    jobs = [
        ("PagellaKaTeXMain-Regular.woff2", "Pagella KaTeX Main", "Regular", None),
        ("PagellaKaTeXMain-Italic.woff2", "Pagella KaTeX Main", "Italic", "italic"),
        ("PagellaKaTeXMain-Bold.woff2", "Pagella KaTeX Main", "Bold", "bold"),
        ("PagellaKaTeXMain-BoldItalic.woff2", "Pagella KaTeX Main", "Bold Italic", "bolditalic"),
        ("PagellaKaTeXMath-Italic.woff2", "Pagella KaTeX Math", "Italic", "italic"),
        ("PagellaKaTeXMath-BoldItalic.woff2", "Pagella KaTeX Math", "Bold Italic", "bolditalic"),
    ]
    for filename, family, subfamily, style in jobs:
        build(args.source, args.output / filename, family, subfamily, style, characters)


if __name__ == "__main__":
    main()

