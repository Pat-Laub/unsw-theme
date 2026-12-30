import sys
import unittest
from pathlib import Path

from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "unsw-theme/pagella/fonts"
sys.path.insert(0, str(ROOT / "scripts"))

from build_pagella_metrics import stock_metrics  # noqa: E402


def outline(filename, codepoint):
    font = TTFont(FONTS / filename)
    glyphs = font.getGlyphSet()
    pen = RecordingPen()
    glyphs[font.getBestCmap()[codepoint]].draw(pen)
    return pen.value


class BoldGreekIsBold(unittest.TestCase):
    # \boldsymbol{\Sigma} sets in Main-Bold, \boldsymbol{\mu} in Math-BoldItalic.
    def test_bold_capital_greek_differs_from_regular(self):
        for ch in "ΣΓΘ":
            with self.subTest(ch=ch):
                self.assertNotEqual(outline("PagellaKaTeXMain-Bold.woff2", ord(ch)),
                                    outline("PagellaKaTeXMain-Regular.woff2", ord(ch)))

    def test_bold_italic_lowercase_greek_differs_from_italic(self):
        for ch in "μθσ":
            with self.subTest(ch=ch):
                self.assertNotEqual(outline("PagellaKaTeXMath-BoldItalic.woff2", ord(ch)),
                                    outline("PagellaKaTeXMath-Italic.woff2", ord(ch)))


class MathGreekIsItalic(unittest.TestCase):
    # KaTeX sets lowercase Greek (\mu, \theta) in Math-Italic, as TeX does.
    def test_math_italic_lowercase_greek_differs_from_upright(self):
        for ch in "μθσρλ":
            with self.subTest(ch=ch):
                self.assertNotEqual(outline("PagellaKaTeXMath-Italic.woff2", ord(ch)),
                                    outline("PagellaKaTeXMain-Regular.woff2", ord(ch)))


class HoldsOnlyWhatKaTeXDraws(unittest.TestCase):
    # A page waits for four of these, and the whole of Pagella Math is 290 KB.
    def test_faces_hold_the_characters_katex_has_metrics_for(self):
        tables = stock_metrics(ROOT / "node_modules/katex/dist/katex.min.js")
        katex = set().union(*tables.values())
        for font in sorted(FONTS.glob("PagellaKaTeX*.woff2")):
            with self.subTest(font=font.name):
                held = set(TTFont(font).getBestCmap())
                self.assertEqual(held - katex, set())
                # Pagella has no moustaches.
                self.assertEqual(katex - held, {0x23B0, 0x23B1})
                self.assertLess(font.stat().st_size, 40_000)


if __name__ == "__main__":
    unittest.main()
