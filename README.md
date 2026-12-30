# unsw-theme

UNSW colours, fonts and logo for Quarto lecture slides and web pages.

![A title slide, a slide, a dark slide, a web page, and the page on a phone in dark mode](images/demo.png)

**Starting something new?** One of these templates is easier, as the theme is already set up:

- [UNSW-Quarto-Slides-Template](https://github.com/Pat-Laub/UNSW-Quarto-Slides-Template)
  for a set of slides
- [Quarto-Course-Template](https://github.com/Pat-Laub/Quarto-Course-Template) for a whole
  course website: use `Pat-Laub/Quarto-Course-Template@unsw`

## Adding it to a project

This is a folder of styles rather than a Quarto extension, so `quarto add` doesn't work here.
Copy the `unsw-theme/` folder into your project, or if you use git:

```sh
git subtree add --prefix=unsw-theme https://github.com/Pat-Laub/unsw-theme.git <tag> --squash
```

### Slides

These need the [lecture-slides](https://github.com/Pat-Laub/lecture-slides) extension.

```yaml
format:
  lecture-slides-revealjs:
    logo: unsw-theme/unsw-logo.png
    theme:
      - unsw-theme/unsw-theme.scss
```

For dark slides, add `unsw-theme/unsw-theme-dark.scss` straight after `unsw-theme.scss`, and
use `unsw-theme/unsw-logo-dark.png` as the logo.

### Web pages

These need the [lecture-webpages](https://github.com/Pat-Laub/lecture-webpages) extension.

```yaml
format:
  html:
    theme:
      light: [_extensions/Pat-Laub/lecture-webpages/lecture-webpages.scss, unsw-theme/unsw-web.scss]
      dark: [_extensions/Pat-Laub/lecture-webpages/lecture-webpages.scss, unsw-theme/unsw-web.scss, unsw-theme/unsw-web-dark.scss]
    respect-user-color-scheme: true
    filters:
      - lecture-webpages
```

### Fonts

The pictures above use TeX Gyre Pagella for the words, with maths to match. To have both,
add this to the settings above:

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

- That `url` suits pages one folder down. A page at the top of the site needs
  `unsw-theme/katex/` in its own front matter.
- Slides have the text font built in, while web pages load it separately so that they
  appear sooner.
- `fonts.html` and `pagella-metrics.html` fetch fonts early from `/unsw-theme/`, at the top
  of the site.

## Changing things

Most settings are a `!default`, so a course can set its own fonts or accent colour in a theme
of its own, without editing this one.

## Licences

The code is under the MIT licence. These parts are not:

- the logo is UNSW's
- TeX Gyre Pagella is under the GUST Font License
- Source Sans 3, in `fonts.scss` and `fonts.css`, is under the SIL Open Font License
- KaTeX has its own licence, in `unsw-theme/katex/`

Working on the theme itself? See [DEVELOPING.md](DEVELOPING.md).
