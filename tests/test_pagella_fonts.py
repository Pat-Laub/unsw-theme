import unittest
from pathlib import Path

from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont

FONTS = Path(__file__).resolve().parent.parent / "unsw-theme/pagella/fonts"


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


if __name__ == "__main__":
    unittest.main()
