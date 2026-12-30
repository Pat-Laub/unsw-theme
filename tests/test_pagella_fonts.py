import base64
import re
import subprocess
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


def faces(stylesheet):
    """Each @font-face rule's family, style and weight, and its source."""
    rules = re.findall(r"@font-face \{(.*?)\n\}", (FONTS.parent / stylesheet).read_text(), re.S)
    return {tuple(re.findall(r"font-(?:family|style|weight): (.*?);", rule)):
            re.search(r'url\("(.*?)"\)', rule)[1] for rule in rules}


class WebPagesLoadTextFontsAsFiles(unittest.TestCase):
    # fonts.scss would go into both the light and the dark theme of a web page.
    def test_fonts_css_has_the_faces_of_fonts_scss(self):
        embedded, linked = faces("fonts.scss"), faces("fonts.css")
        self.assertEqual(len(linked), 5)
        self.assertEqual(linked.keys(), embedded.keys())
        for face, source in linked.items():
            with self.subTest(face=face):
                self.assertEqual((FONTS.parent / source).read_bytes(),
                                 base64.b64decode(embedded[face].partition(",")[2]))


    def test_fonts_html_asks_for_files_the_stylesheets_use(self):
        asked = re.findall(r'<link rel="preload" href="/([^"]+)" as="font" type="font/woff2?" crossorigin>',
                           (ROOT / "unsw-theme/pagella/fonts.html").read_text())
        css = (ROOT / "unsw-theme/pagella/fonts.css").read_text()
        share = subprocess.run(["quarto", "--paths"], capture_output=True, text=True, check=True).stdout.split()[1]
        icons = (Path(share) / "formats/html/bootstrap/dist/bootstrap-icons.css").read_text()
        self.assertEqual([address.rpartition("/")[0] for address in asked],
                         ["unsw-theme/pagella/fonts"] * 3 + ["site_libs/bootstrap"])
        for address in asked[:3]:
            self.assertIn(f'url("fonts/{address.rpartition("/")[2]}")', css)
        self.assertIn(f'url("./{asked[3].rpartition("/")[2]}")', icons)


if __name__ == "__main__":
    unittest.main()
