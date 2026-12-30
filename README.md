# unsw-theme

The UNSW look for reveal.js lecture slides and the web pages beside them. On the
slides that is the yellow rail, the title-slide pentagon, the palette and the
type. It is a theme layer over the `Pat-Laub/lecture-slides` format extension, which
draws the page furniture but carries no colour of its own — the two hooks it
exposes are all this supplies:

```scss
$stage-artwork-image: url("...");   // the title-slide pentagon
$stage-rail-background: $unsw-yellow;
```

## Using it

This is not a Quarto extension — it is a stylesheet and a logo, so the
`unsw-theme/` folder here is vendored as a plain directory rather than through
`_extensions/`:

```sh
git subtree add --prefix=unsw-theme https://github.com/Pat-Laub/unsw-theme.git <tag> --squash
```

```yaml
format:
  lecture-slides-revealjs:
    logo: unsw-theme/unsw-logo.png
    theme:
      - unsw-theme/unsw-theme.scss
      - _extensions/Pat-Laub/annotate/annotate.scss
```

For dark slides, list `unsw-theme/unsw-theme-dark.scss` straight after
`unsw-theme.scss`, and use `unsw-theme/unsw-logo-dark.png` as the logo.

For the course's web pages, `unsw-web.scss` puts the same colours on the
`Pat-Laub/lecture-webpages` extension, and `unsw-web-dark.scss` does the same for its dark
page, in place of the extension's own `lecture-webpages-dark.scss`:

```yaml
format:
  html:
    theme:
      light: [_extensions/Pat-Laub/lecture-webpages/lecture-webpages.scss, unsw-theme/unsw-web.scss]
      dark: [_extensions/Pat-Laub/lecture-webpages/lecture-webpages.scss, unsw-theme/unsw-web.scss, unsw-theme/unsw-web-dark.scss]
    respect-user-color-scheme: true
```

`pagella/` holds the text font, TeX Gyre Pagella, and the same letters for KaTeX's
maths. Slides have the text font built in, from `fonts.scss`. Web pages load it from
`fonts.css` instead, so that they appear sooner. `katex/` holds KaTeX itself, in the
version the metrics were made for. `pagella-metrics.html` also has the browser fetch the
two main maths fonts straight away, from `/unsw-theme/` at the top of the site, and
`fonts.html` does the same for a web page's text and icons:

```yaml
project:
  resources:
    - /unsw-theme/pagella/fonts/
    - /unsw-theme/katex/
format:
  html:
    css: [unsw-theme/pagella/fonts.css, unsw-theme/pagella/katex-pagella.css]
    include-in-header: [unsw-theme/pagella/fonts.html, unsw-theme/pagella/pagella-metrics.html]
  lecture-slides-revealjs:
    theme: [unsw-theme/pagella/fonts.scss, ...]
    css: unsw-theme/pagella/katex-pagella.css
    include-in-header: unsw-theme/pagella/pagella-metrics.html
html-math-method:
  method: katex
  url: "../unsw-theme/katex/"
```

Quarto writes that address into each page as it is, so it suits pages one folder down.
A page at the top of the site needs `unsw-theme/katex/` in its own front matter.

The MIT licence here doesn't cover KaTeX, which has its own in `katex/`, the fonts or the logo: TeX Gyre Pagella is under the GUST Font License, Source Sans 3,
which `fonts.scss` and `fonts.css` also hold, is under the SIL Open Font License, and the logo is
UNSW's.

It is look only: course content classes (Beamer compatibility, solutions,
theorem environments) belong to the course that uses them.

Everything is a `!default` where a course might reasonably differ, so a course
can set its own fonts or accent above this layer without editing it.

## Rebuilding Pagella

After a new KaTeX or TeX Gyre Pagella, with TeX Live and [uv](https://docs.astral.sh/uv/)
installed:

```sh
npm install     # the KaTeX that the metrics are made for
cp node_modules/katex/dist/katex.min.{js,css} unsw-theme/katex/
cp node_modules/katex/dist/contrib/auto-render.min.js unsw-theme/katex/contrib/
cp node_modules/katex/dist/fonts/*.woff2 unsw-theme/katex/fonts/
uv run --with fonttools --with brotli python scripts/build_pagella_fonts.py \
  "$(kpsewhich texgyrepagella-math.otf)" node_modules/katex/dist/katex.min.js \
  unsw-theme/pagella/fonts
uv run --with fonttools --with brotli python scripts/build_pagella_metrics.py \
  "$(kpsewhich texgyrepagella-math.otf)" node_modules/katex/dist/katex.min.js \
  unsw-theme/pagella/pagella-metrics.html
uv run --with 'fonttools[woff]' scripts/embed_fonts.py
```

## Testing

```sh
npm install     # first time
npx playwright install chromium firefox webkit
npm test
```

## Releasing

Commit, then run `release-extension X.Y.Z`, which tags the `unsw-theme/` folder on its
own. Projects pick the release up with `update-extensions`.
