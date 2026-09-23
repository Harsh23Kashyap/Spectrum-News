// Real-Chrome regression: renders a hostile provider answer + citations through the
// same helpers the page uses (formatText -> addInlineCitationHyperlinks -> innerHTML,
// formatReferencesFromData -> innerHTML) and checks nothing executes.
// Run from newsnerd/customnerd-website: node tests/newsnerd_browser_xss.js [screenshot.png]
const assert = require('assert');
const fs = require('fs');
const path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { ({ chromium } = require('playwright-core')); }

const indexJs = fs.readFileSync(path.join(process.cwd(), 'index.js'), 'utf8');
const slice = (m) => { const a = indexJs.indexOf(m); if (a < 0) throw new Error('missing ' + m); return indexJs.slice(a, indexJs.indexOf('\n}', a) + 2); };
const helpers = [
  'function escapeHtml(value) {', 'const formatText = (input, disclaimer) => {',
  'function getCitationScopeNote(citation) {', 'function withCitationScopeNote(title, citation) {',
  'const formatRawReferences = (rawText) => {', 'function formatReferencesFromData(',
  'function addInlineCitationHyperlinks(text, citationsObj, refGroup = \'main\') {'
].map(slice).join('\n') + '\nfunction formatRelativeDate(d) { return String(d); }\nfunction decodeHTML(html) { const t = document.createElement("textarea"); t.innerHTML = html; return t.value; }';

(async () => {
  const opts = { headless: true, args: ['--no-sandbox'] };
  if (process.env.CHROME_PATH) opts.executablePath = process.env.CHROME_PATH;
  const browser = await chromium.launch(opts);
  const page = await browser.newPage({ viewport: { width: 900, height: 520 } });
  await page.setContent(`<html><body style="font-family:sans-serif;padding:16px">
    <h3>NewsNerd render check: hostile provider answer</h3>
    <div id="status" style="padding:8px;font-weight:bold"></div>
    <h4>Answer</h4><div id="answer" style="border:1px solid #ccc;padding:8px"></div>
    <h4>References</h4><div id="references" style="border:1px solid #ccc;padding:8px"></div></body></html>`);
  await page.addScriptTag({ content: helpers });
  const usesDecode = /decodeHTML\(formatText\(mainRaw\)\)/.test(indexJs);
  await page.evaluate((usesDecode) => {
    window.__xss = 0;
    const citations = [{ title: '<img src=x onerror="window.__xss++">Quake report', source: 'Reuters', journal: 'Reuters' }];
    const answer = 'An earthquake hit **central Colombia** [1].\n<img src=x onerror="window.__xss++"> injected';
    const formatted = usesDecode ? decodeHTML(formatText(answer)) : formatText(answer);
    document.getElementById('answer').innerHTML = addInlineCitationHyperlinks(formatted, citations, 'main');
    document.getElementById('references').innerHTML = formatReferencesFromData(citations, '', 'References:', 'main');
  }, usesDecode);
  await page.waitForTimeout(300);
  const result = await page.evaluate(() => ({
    xss: window.__xss,
    images: document.querySelectorAll('#answer img, #references img').length,
    bold: document.querySelector('#answer strong')?.textContent || null,
    citeLinks: document.querySelectorAll('#answer a.nn-doc-cite').length,
  }));
  await page.evaluate((r) => {
    const s = document.getElementById('status');
    s.textContent = r.xss ? `UNSAFE: injected handler ran ${r.xss}x, ${r.images} injected <img> nodes` : `SAFE: injected handler ran 0x, ${r.images} <img> nodes; markup shown as text`;
    s.style.background = r.xss ? '#fdd' : '#dfd';
  }, result);
  if (process.argv[2]) await page.screenshot({ path: process.argv[2] });
  await browser.close();
  console.log(JSON.stringify(result));
  assert.deepStrictEqual(result, { xss: 0, images: 0, bold: 'central Colombia', citeLinks: 1 });
  console.log('Browser XSS regression passed');
})().catch((e) => { console.error(e.message || e); process.exit(1); });
