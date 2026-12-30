# Developing unsw-theme

Notes for working on the theme itself. To use it, start with the [README](README.md).

## What belongs here

The UNSW look for reveal.js lecture slides and the web pages beside them. It is a theme layer over the `Pat-Laub/lecture-slides` format extension, which
draws the page furniture but carries no colour of its own — the two hooks it
exposes are all this supplies:

```scss
$stage-artwork-image: url("...");   // the title-slide pentagon
$stage-rail-background: $unsw-yellow;
```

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
