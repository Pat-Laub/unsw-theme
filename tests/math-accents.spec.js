const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const metrics = fs.readFileSync(path.join(__dirname, '../unsw-theme/pagella/pagella-metrics.html'), 'utf8');

// Quarto puts pagella-metrics.html in the page's head; here it goes in by hand.
async function openPage(page) {
  await page.goto('/tests/fixtures/pagella.html');
  await page.evaluate(html =>
    document.head.append(document.createRange().createContextualFragment(html)), metrics);
}

const cases = [
  { name: 'hat-p', tex: String.raw`\hat{p}` },
  { name: 'hat-theta', tex: String.raw`\hat{\theta}` },
  { name: 'widehat-lambda', tex: String.raw`\widehat{\lambda}` },
  { name: 'hat-bold-theta', tex: String.raw`\hat{\boldsymbol{\theta}}` },
  { name: 'bold-hat-theta', tex: String.raw`\boldsymbol{\hat{\theta}}` },
  { name: 'widetilde-bold-theta', tex: String.raw`\widetilde{\boldsymbol{\theta}}` },
  { name: 'bold-widetilde-theta', tex: String.raw`\boldsymbol{\widetilde{\theta}}` }
];

test('hats stay centred above their symbols at every slide scale', async ({ page }) => {
  await openPage(page);
  await page.evaluate(async cases => {
    const fixture = document.createElement('div');
    fixture.dataset.mathAccentFixture = '';
    fixture.style.cssText = 'position:absolute;left:100px;top:100px;padding:24px;font-size:64px;'
      + 'display:flex;gap:50px;background:white;transform-origin:left top';
    document.body.append(fixture);
    for (const item of cases) {
      const sample = document.createElement('span');
      sample.dataset.name = item.name;
      katex.render(item.tex, sample, { throwOnError: true });
      fixture.append(sample);
    }
    // Wait for the faces the formulas use, or they are measured in the fallback.
    await Promise.all(Array.from(fixture.querySelectorAll('*'), element => {
      const text = element.textContent;
      if (!text) return null;
      const style = getComputedStyle(element);
      return document.fonts.load(
        `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`, text);
    }).filter(Boolean));
    await document.fonts.ready;
  }, cases);

  await expect(page.locator('[data-math-accent-fixture]')).toHaveScreenshot('math-accents.png');

  // lecture-slides fits a slide to the screen with a transform.
  const byScale = [];
  for (const scale of [1, 0.8, 0.65]) {
    const measurements = await page.evaluate(scale => {
      const fixture = document.querySelector('[data-math-accent-fixture]');
      fixture.style.transform = `scale(${scale})`;
      return Array.from(fixture.children, sample => {
        const accent = sample.querySelector('.katex-accent');
        const vlist = accent.querySelector(':scope > .vlist-t > .vlist-r > .vlist');
        const rows = Array.from(vlist.children).filter(child => child.tagName === 'SPAN');
        const baseRow = rows.find(row =>
          !row.classList.contains('svg-align') && !row.querySelector('.accent-body'));
        const wrapper = accent.querySelector('.accent-body, .svg-align');
        let base = Array.from(baseRow.children).find(child => !child.classList.contains('pstrut'));
        // Measure the glyph, not a wrapper that also spans its italic-correction margin.
        while (base.firstElementChild) base = base.firstElementChild;
        const visibleAccent = wrapper.classList.contains('accent-body')
          ? wrapper.lastElementChild
          : wrapper.querySelector('svg') || wrapper;
        const baseBox = base.getBoundingClientRect();
        const accentBox = visibleAccent.getBoundingClientRect();
        const em = parseFloat(getComputedStyle(base).fontSize) * scale;
        return {
          name: sample.dataset.name,
          baseWidth: baseBox.width,
          accentWidth: accentBox.width,
          wide: !wrapper.classList.contains('accent-body'),
          widthDiffEm: (accentBox.width - baseBox.width) / em,
          // Signed, in em. Not zero: KaTeX offsets an accent by the glyph's
          // metric skew, and the box of a \hat also carries its side bearings.
          offsetEm:
            (accentBox.left + accentBox.width / 2 - baseBox.left - baseBox.width / 2) / em
        };
      });
    }, scale);

    for (const result of measurements) {
      const context = `${result.name} at scale ${scale}: ${JSON.stringify(result)}`;
      expect(result.baseWidth, context).toBeGreaterThan(0);
      expect(result.accentWidth, context).toBeGreaterThan(0);
      // TeX shifts a wide accent by the skew; KaTeX instead trims its left end.
      if (result.wide) expect(result.widthDiffEm, context).toBeGreaterThan(-0.01);
    }
    byScale.push({ scale, measurements });
  }

  // A light accent over \boldsymbol must take the bold glyph's skew, exactly
  // as the bold accent inside \boldsymbol does.
  const full = name => byScale[0].measurements.find(item => item.name === name).offsetEm;
  for (const [light, bold] of [['hat-bold-theta', 'bold-hat-theta'],
                               ['widetilde-bold-theta', 'bold-widetilde-theta']]) {
    expect(full(light), `${light} vs ${bold}`).toBeCloseTo(full(bold), 2);
  }

  for (const { scale, measurements } of byScale.slice(1)) {
    for (const result of measurements) {
      expect(result.offsetEm, `${result.name} at scale ${scale}: ${JSON.stringify(result)}`)
        .toBeCloseTo(full(result.name), 2);
    }
  }
});

test('the main maths fonts are asked for before any maths is drawn', async ({ page }) => {
  const asked = [];
  page.on('request', request => {
    if (request.resourceType() === 'font') asked.push(request.url().split('/').pop());
  });
  await openPage(page);
  await expect.poll(() => asked.toSorted())
    .toEqual(['PagellaKaTeXMain-Regular.woff2', 'PagellaKaTeXMath-Italic.woff2']);
});

// KaTeX draws the \not slash from U+E020, a private-use slot in its own Main
// face, and overlaps it onto the following relation with \mathrlap. Pagella has
// no such slot, so with katex-pagella.css in force the slash silently vanished
// and \neq set as a plain "=".
test('the \\not slash has a Pagella glyph', async ({ page }) => {
  await openPage(page);

  const widths = await page.evaluate(async () => {
    await document.fonts.ready;
    const families = ['"Pagella KaTeX Main"', 'KaTeX_Main'];
    const probes = { slash: '', absent: '', relation: '=' };
    await Promise.all(families.flatMap(family =>
      Object.values(probes).map(text => document.fonts.load(`100px ${family}`, text))));
    const context = document.createElement('canvas').getContext('2d');
    return Object.fromEntries(families.map(family => {
      context.font = `100px ${family}`;
      return [family, Object.fromEntries(Object.entries(probes).map(
        ([name, text]) => [name, context.measureText(text).width]))];
    }));
  });

  for (const [family, measured] of Object.entries(widths)) {
    const context = `${family}: ${JSON.stringify(measured)}`;
    // A codepoint the face does not carry falls through to the same notdef
    // advance, so matching the absent probe is what "no glyph" looks like here.
    expect(measured.slash, context).not.toBeCloseTo(measured.absent, 1);
    // KaTeX's own slash spans the whole relation it is overlapped onto.
    expect(measured.slash, context).toBeCloseTo(measured.relation, -1);
  }
});

// The same gap as U+E020 above, found by diffing each KaTeX face's cmap
// against the Pagella face that replaces it. A codepoint the face lacks only
// disappears when nothing else can supply it: the browser resolves the CSS
// stack's serif fallback for an ordinary Unicode symbol, so that renders in the
// wrong face but still renders. A private-use slot has no such escape, which is
// why \not vanished outright. Both kinds are probed here through the stack the
// page actually applies, and the assertion is simply that ink reaches the page.
const substituted = [
  { tex: '\\acute', codepoint: '\u02ca', family: '"Pagella KaTeX Main", serif' },
  { tex: '\\grave', codepoint: '\u02cb', family: '"Pagella KaTeX Main", serif' },
  { tex: '\\lmoustache', codepoint: '\u23b0', family: '"Pagella KaTeX Main", serif' },
  { tex: '\\rmoustache', codepoint: '\u23b1', family: '"Pagella KaTeX Main", serif' },
  { tex: '\\triangleright', codepoint: '\u25b9', family: '"Pagella KaTeX Main", serif' },
  { tex: '\\triangleleft', codepoint: '\u25c3', family: '"Pagella KaTeX Main", serif' },
  { tex: '\\imath', codepoint: '\ue131', family: '"Pagella KaTeX Math", serif' },
  { tex: '\\jmath', codepoint: '\ue237', family: '"Pagella KaTeX Math", serif' }
];

test('every symbol KaTeX draws from a substituted face reaches the page', async ({ page }) => {
  await openPage(page);

  const measured = await page.evaluate(async cases => {
    await document.fonts.ready;
    await Promise.all(cases.map(item =>
      document.fonts.load(`100px ${item.family}`, item.codepoint)));
    const canvas = document.createElement('canvas');
    canvas.width = 200;
    canvas.height = 200;
    const context = canvas.getContext('2d', { willReadFrequently: true });
    return cases.map(item => {
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.font = `100px ${item.family}`;
      context.fillStyle = '#000';
      context.fillText(item.codepoint, 50, 130);
      const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
      let painted = 0;
      for (let i = 3; i < data.length; i += 4) if (data[i] > 0) painted += 1;
      return { tex: item.tex, painted };
    });
  }, substituted);

  for (const result of measured) {
    expect.soft(result.painted, `${result.tex} painted no ink: ${JSON.stringify(result)}`)
      .toBeGreaterThan(0);
  }
});
