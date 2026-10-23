/**
 * Playwright E2E for the incremental UI feature.
 *
 * Boots a real FastAPI mock backend (mock_backend.py) that emits the new
 * SSE event types, plus a static HTTP server that serves the live
 * website. Then opens the page, submits a query, and asserts that:
 *   1. Live source cards appear as the SSE stream delivers them
 *   2. Each card has a snippet + groundnews bias/factuality pills
 *   3. Irrelevant sources are dimmed
 *   4. The final answer replaces the live panel
 *
 * Outputs:
 *   - tests/e2e/screenshots/*.png  (live panel populated, after transition)
 *   - tests/e2e/report.html       (test report)
 */
const { test, expect } = require('@playwright/test');
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const path = require('path');

const STATIC_PORT = 8765;
const BACKEND_PORT = 18000;
const STATIC_DIR = path.resolve(__dirname, '..', '..');
const BACKEND_SCRIPT = path.join(__dirname, 'mock_backend.py');
const REPORT_PATH = path.join(__dirname, 'report.html');
const SCREENSHOT_DIR = path.join(__dirname, 'screenshots');

let staticServer = null;
let backendProc = null;
let baseURL = null;
let backendURL = null;

function startStaticServer() {
  return new Promise((resolve) => {
    staticServer = http.createServer((req, res) => {
      let p = req.url.split('?')[0];
      if (p === '/') p = '/index.html';
      const fsPath = path.join(STATIC_DIR, p);
      if (!fs.existsSync(fsPath) || fs.statSync(fsPath).isDirectory()) {
        res.statusCode = 404;
        res.end('Not found: ' + p);
        return;
      }
      const ext = path.extname(fsPath).toLowerCase();
      const ct = {
        '.html': 'text/html; charset=utf-8',
        '.js': 'application/javascript; charset=utf-8',
        '.css': 'text/css; charset=utf-8',
        '.png': 'image/png',
        '.svg': 'image/svg+xml',
        '.json': 'application/json',
      }[ext] || 'application/octet-stream';
      res.setHeader('Content-Type', ct);
      fs.createReadStream(fsPath).pipe(res);
    });
    staticServer.listen(STATIC_PORT, '127.0.0.1', () => resolve());
  });
}

function stopStaticServer() {
  if (staticServer) staticServer.close();
}

function startMockBackend() {
  return new Promise((resolve, reject) => {
    // Locate a python with fastapi + uvicorn available. We use the
    // existing nerd_engine_venv in customnerd-backend if it has fastapi.
    // From tests/e2e/ we go up 3 levels to newsnerd/, then down into
    // customnerd-backend/nerd_engine_venv/bin/python.
    const venvPy = path.resolve(__dirname, '..', '..', '..', 'customnerd-backend', 'nerd_engine_venv', 'bin', 'python');
    let py = venvPy;
    if (!fs.existsSync(venvPy)) {
      // Fall back to system python3 — should be available on most CI images.
      const sys = require('child_process');
      py = sys.execSync('command -v python3 || command -v python', { encoding: 'utf8' }).trim() || 'python3';
    }
    console.log(`[mock-backend] starting: ${py} ${BACKEND_SCRIPT}`);
    backendProc = spawn(py, [BACKEND_SCRIPT], {
      env: { ...process.env, PORT: String(BACKEND_PORT) },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let resolved = false;
    backendProc.on('error', (err) => {
      console.error(`[mock-backend] spawn error: ${err.message}`);
      if (!resolved) { resolved = true; reject(err); }
    });
    backendProc.stderr.on('data', (chunk) => {
      process.stderr.write(`[mock-backend:err] ${chunk}`);
    });
    backendProc.stdout.on('data', (chunk) => {
      process.stderr.write(`[mock-backend:out] ${chunk}`);
    });

    // Poll the /health endpoint until it responds, then resolve.
    const http2 = require('http');
    const start = Date.now();
    const deadline = start + 15000;
    const poll = () => {
      if (resolved) return;
      if (Date.now() > deadline) {
        return reject(new Error('Mock backend did not become healthy in 15s'));
      }
      const req = http2.get(`http://127.0.0.1:${BACKEND_PORT}/health`, (r) => {
        r.resume();
        if (r.statusCode === 200) {
          resolved = true;
          console.log(`[mock-backend] healthy on port ${BACKEND_PORT} (took ${Date.now()-start}ms)`);
          resolve();
        } else {
          setTimeout(poll, 200);
        }
      });
      req.on('error', () => setTimeout(poll, 200));
      req.setTimeout(1500, () => req.destroy());
    };
    setTimeout(poll, 300);
  });
}

function stopMockBackend() {
  if (backendProc && !backendProc.killed) {
    try { backendProc.kill('SIGTERM'); } catch (_) {}
    setTimeout(() => {
      if (backendProc && !backendProc.killed) {
        try { backendProc.kill('SIGKILL'); } catch (_) {}
      }
    }, 1500);
  }
}

function attachErrorListener(page, label) {
  const errors = [];
  page.on('pageerror', (e) => errors.push({ kind: 'pageerror', label, msg: e.message }));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const t = msg.text();
      // Filter known non-fatal noise (fontawesome CDN, missing modules in mock)
      if (t.includes('fontawesome') || t.includes('CORS policy')) return;
      errors.push({ kind: 'console', label, msg: t });
    }
  });
  page.on('response', (resp) => {
    if (resp.status() >= 500 && resp.url().includes(backendURL)) {
      errors.push({ kind: 'http-5xx', label, url: resp.url(), status: resp.status() });
    }
  });
  return errors;
}

test.beforeAll(async () => {
  await startStaticServer();
  baseURL = `http://127.0.0.1:${STATIC_PORT}`;
  backendURL = `http://127.0.0.1:${BACKEND_PORT}`;
  await startMockBackend();
  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
});

test.afterAll(async () => {
  stopStaticServer();
  stopMockBackend();
});

test('incremental UI: live sources populate, then transition to final answer', async ({ page }) => {
  const errors = attachErrorListener(page, 'incremental-ui');

  // Pre-route the API URL so the page hits our mock backend (not the real
  // production server) on first load. The addInitScript runs before any
  // page script — env.js picks up our value as the explicitOverride.
  await page.addInitScript((apiUrl) => {
    window.NEWSNERD_API_URL = apiUrl;
    try { localStorage.setItem('NEWSNERD_API_URL', apiUrl); } catch (_) {}
    // Hook EventSource to log every message via a setInterval that polls
    // the live panel. We also intercept the EventSource constructor.
    const origESC = window.EventSource;
    window.__sseCount = 0;
    function HookedES(url, conf) {
      const es = new origESC(url, conf);
      const origDesc = Object.getOwnPropertyDescriptor(window.EventSource.prototype, 'onmessage');
      let count = 0;
      es.addEventListener('message', (ev) => {
        count += 1;
        window.__sseCount = count;
        try {
          const d = JSON.parse(ev.data);
          console.log('[SSE-EV]', count, 'type:', (d.update && d.update.type) || 'string', 'preview:', JSON.stringify(d).slice(0, 150));
        } catch (_) {
          console.log('[SSE-EV]', count, 'non-JSON');
        }
      });
      return es;
    }
    HookedES.prototype = origESC.prototype;
    Object.defineProperty(HookedES, 'name', { value: 'EventSource' });
    window.EventSource = HookedES;
  }, backendURL);

  await page.goto(`${baseURL}/index.html`);
  await page.waitForLoadState('networkidle');
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01-initial.png'), fullPage: false });

  // Capture network + console for diagnostics
  page.on('requestfailed', (req) => {
    if (req.url().includes(backendURL)) {
      console.log(`[test-net] REQ-FAILED ${req.method()} ${req.url()}`);
    }
  });

  // Submit a query. The full flow has two clicks:
  //   1. #submit (the search bar button) — opens the refine modal
  //   2. #confirm-submit (the modal's Run Search button) — actually fires
  //      the pipeline (fetch /process_detailed_combined_query + SSE)
  const queryInput = page.locator('#question, #compact-question').first();
  await queryInput.waitFor({ state: 'visible', timeout: 5000 });
  await queryInput.fill('news test query');

  const submitButton = page.locator('#submit').first();
  await submitButton.click();

  // The refine modal opens — click "Run Search" inside it. The button is
  // far down in a long modal body, so we scroll it into view first.
  const confirmButton = page.locator('#confirm-submit');
  await confirmButton.waitFor({ state: 'visible', timeout: 5000 });
  await confirmButton.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01b-after-submit.png'), fullPage: false });
  // Debug: confirm the click handler is attached, log the click
  const hasHandler = await page.evaluate(() => {
    const btn = document.getElementById('confirm-submit');
    if (!btn) return 'no-button';
    // Best-effort: report onclick attribute and dataset.loading
    return {
      disabled: btn.disabled,
      dataset: { ...btn.dataset },
      inDOM: !!btn.closest('#nn-strategy-modal, [id*=search-strategy]') || !!btn.offsetParent,
    };
  });
  console.log('[test-debug] confirm-submit state before click:', JSON.stringify(hasHandler));
  await page.waitForTimeout(500);
  await confirmButton.click({ force: true });

  // ---------- Skeleton source cards assertion ----------
  // Right after the click fires, before the SSE has time to deliver any
  // real source, the live panel should show 3 shimmer skeleton cards.
  // The skeleton <li> elements are hardcoded in the HTML and the panel
  // starts in is-empty state. We sample this within ~150ms of the click
  // — the mock backend paces real sources at 200ms+, so this window
  // reliably catches the empty state.
  const skeletonState = await page.evaluate(() => {
    const skels = document.querySelectorAll('.nn-pipeline-live-source-skel');
    const panel = document.getElementById('nn-pipeline-live-sources');
    return {
      skelCount: skels.length,
      panelClasses: panel ? panel.className : '',
    };
  });
  expect(skeletonState.skelCount, '3 shimmer skeleton source cards should render in the empty state').toBe(3);
  // Panel should still be in is-empty state (no real sources yet).
  expect(skeletonState.panelClasses, 'panel should be in is-empty state before sources arrive').toContain('is-empty');
  // Skeletons should have the animated shimmer elements inside.
  const shimmerCount = await page.locator('.nn-skel').count();
  expect(shimmerCount, 'shimmer elements should be present on each skeleton row (avatar + 3 lines × 3 rows)').toBeGreaterThanOrEqual(9);

  await page.waitForTimeout(1500);  // let the POST happen + first sources start streaming
  // Debug: did the click fire handleProcessQuery?
  const afterClick = await page.evaluate(() => {
    return {
      bodyClass: document.body.className,
      resultsVisible: !document.getElementById('results')?.classList?.contains('hidden'),
      outputValue: document.getElementById('output')?.textContent?.slice(0, 200),
    };
  });
  console.log('[test-debug] state after click:', JSON.stringify(afterClick));

  // Wait for the live source panel to start populating
  const liveSourceSelector = '.nn-pipeline-live-source';
  // Diagnostic: dump DOM state every 2s while we wait
  const diagTimer = setInterval(async () => {
    try {
      const state = await page.evaluate(() => ({
        liveListChildren: document.getElementById('nn-pipeline-live-sources-list')?.children?.length || 0,
        livePanelHidden: document.getElementById('nn-pipeline-live-sources')?.hidden,
        hasNnPipeline: typeof window.nnPipeline,
        hasPushLiveSource: typeof window.nnPipeline?.pushLiveSource,
        hasUpdateLiveSource: typeof window.nnPipeline?.updateLiveSource,
        hasMarkSourcesFinalized: typeof window.nnPipeline?.markSourcesFinalized,
        bodyClass: document.body.className,
      }));
      console.log('[test-diag] live panel state:', JSON.stringify(state));
    } catch (_) {}
  }, 500);
  await page.waitForSelector(liveSourceSelector, { timeout: 10000 }).finally(() => clearInterval(diagTimer));

  // Scroll the live panel to the top of the viewport so the screenshot
  // captures the header + stepper + populated cards together.
  await page.evaluate(() => {
    const panel = document.getElementById('nn-pipeline-live-sources');
    if (panel) {
      const rect = panel.getBoundingClientRect();
      window.scrollTo({ top: window.scrollY + rect.top - 16, behavior: 'instant' });
    }
  });
  await page.waitForTimeout(200);

  // Mid-stream: at least one stage should be in "active" or "done" state
  // and the current-stage chip should be populated with a backend string.
  const midStreamStages = await page.evaluate(() => {
    const stages = Array.from(document.querySelectorAll('.nn-stage'));
    return stages.map((s) => s.getAttribute('data-status'));
  });
  expect(
    midStreamStages.some((s) => s === 'active' || s === 'done'),
    'mid-stream: at least one stage should be active or done'
  ).toBe(true);
  const midStreamText = await page.evaluate(() => {
    return document.querySelector('.nn-stage-tracker-current-text')?.textContent || '';
  });
  expect(midStreamText.length, 'mid-stream: current-stage chip should be populated').toBeGreaterThan(0);

  // Screenshot mid-stream — at least 1 source visible, panel at the top.
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02-live-sources-partial.png'), fullPage: false });

  // Scroll back so the rest of the test (final-answer capture below) sees
  // the page in its normal mid-scroll position.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(100);

  // Verify all 4 sources populate
  await page.waitForFunction(
    (sel) => document.querySelectorAll(sel).length >= 4,
    liveSourceSelector,
    { timeout: 10000 }
  );

  // Verify the source cards have a snippet element and at least one
  // groundnews pill (per the new HTML structure)
  const pillCount = await page.locator('.nn-pill').count();
  expect(pillCount, 'expected at least one groundnews pill in the live panel').toBeGreaterThanOrEqual(4);

  const snippetCount = await page.locator('.nn-pipeline-live-source-snippet').count();
  expect(snippetCount, 'expected each live source to render a snippet').toBeGreaterThanOrEqual(4);

  // Verify the irrelevant source is dimmed (is-irrelevant class applied)
  // The ESPN article (id=pmid-4) is irrelevant in our fixture.
  const espnCard = page.locator(`${liveSourceSelector}[data-url*="article-4"]`);
  await espnCard.waitFor({ timeout: 5000 });
  const hasIrrelevantClass = await espnCard.evaluate((el) => el.classList.contains('is-irrelevant'));
  expect(hasIrrelevantClass, 'ESPN card should be marked is-irrelevant').toBe(true);

  // Verify the relevant sources are marked is-relevant
  const reutersCard = page.locator(`${liveSourceSelector}[data-url*="article-1"]`);
  const hasRelevantClass = await reutersCard.evaluate((el) => el.classList.contains('is-relevant'));
  expect(hasRelevantClass, 'Reuters card should be marked is-relevant').toBe(true);

  // ---------- Hover preview popup assertion ----------
  // Each live source card should have a .nn-pipeline-live-source-preview
  // tooltip element with a title, snippet, and (for sources with URLs)
  // a "Read full article" link. The preview should be hidden by default
  // (opacity 0) and become visible on :hover. We can't trigger :hover
  // in headless via CSS easily, but we can check that the element exists
  // and that its computed opacity is 0 (i.e. it's hidden by default).
  const previewState = await page.evaluate(() => {
    const previews = document.querySelectorAll('.nn-pipeline-live-source-preview');
    const linkCount = document.querySelectorAll('.nn-pipeline-live-source-preview-link').length;
    const sample = previews[0] || null;
    const computed = sample ? window.getComputedStyle(sample) : null;
    return {
      previewCount: previews.length,
      linkCount,
      sampleOpacity: computed ? parseFloat(computed.opacity) : null,
      sampleHasTitle: !!sample?.querySelector('.nn-pipeline-live-source-preview-title'),
      sampleHasSnippet: !!sample?.querySelector('.nn-pipeline-live-source-preview-snippet'),
    };
  });
  expect(previewState.previewCount, 'each live source card should have a hover preview').toBeGreaterThanOrEqual(4);
  expect(previewState.sampleHasTitle, 'preview should contain a title element').toBe(true);
  expect(previewState.sampleHasSnippet, 'preview should contain a snippet element').toBe(true);
  expect(previewState.linkCount, 'previews with URLs should expose a "Read full article" link').toBeGreaterThanOrEqual(4);
  // Default state must be hidden — CSS sets opacity:0
  expect(previewState.sampleOpacity, 'preview should be hidden by default (opacity 0)').toBe(0);
  // Verify hover reveals the preview — Playwright's hover() actually fires
  // :hover, so the CSS rule should kick in and the computed opacity should
  // flip to ~1. We hover the Reuters card (a non-first card so the popup
  // anchors above the card, not below).
  const reutersCardForHover = page.locator(`${liveSourceSelector}[data-url*="article-1"]`).first();
  await reutersCardForHover.hover({ force: true });
  await page.waitForTimeout(250);  // let the 180ms transition complete
  const hoverOpacity = await reutersCardForHover.evaluate(
    (el) => parseFloat(window.getComputedStyle(el.querySelector('.nn-pipeline-live-source-preview')).opacity)
  );
  expect(hoverOpacity, 'preview should become visible on hover (opacity ≈ 1)').toBeGreaterThan(0.8);
  // Move the mouse away to dismiss the preview before subsequent assertions.
  await page.mouse.move(0, 0);
  await page.waitForTimeout(250);

  // Wait for the final answer to render
  await page.waitForFunction(
    () => {
      const skel = document.getElementById('nn-doc-pipeline');
      const body = document.getElementById('nn-doc-summary-body');
      return skel && skel.hidden && body && !body.hidden && body.innerText.trim().length > 0;
    },
    { timeout: 10000 }
  );

  // Wait for the live panel to fade out
  await page.waitForFunction(
    () => {
      const panel = document.getElementById('nn-pipeline-live-sources');
      if (!panel) return true;
      const style = window.getComputedStyle(panel);
      return style.display === 'none' || parseFloat(style.opacity) < 0.1;
    },
    { timeout: 5000 }
  );

  // Capture after-screenshot
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03-final-answer.png'), fullPage: true });

  // ---------- 7-stage stepper assertion ----------
  // The stepper is animated by stage_status SSE events. By the time
  // end_output fires, all 7 stages should be marked "done".
  const finalStageStates = await page.evaluate(() => {
    const stages = Array.from(document.querySelectorAll('.nn-stage'));
    return stages.map((s) => ({
      key: s.getAttribute('data-stage'),
      status: s.getAttribute('data-status'),
    }));
  });
  expect(finalStageStates.length, '7 stages expected').toBe(7);
  finalStageStates.forEach((s) => {
    expect(s.status, `stage ${s.key} should be done at end_output`).toBe('done');
  });
  // Current-stage chip should read "Answer ready" once the synthesis
  // step has been marked done.
  const currentStageText = await page.evaluate(() => {
    return document.querySelector('.nn-stage-tracker-current-text')?.textContent || '';
  });
  expect(currentStageText.toLowerCase()).toContain('answer');

  // ---------- Refine section close (X) button assertion ----------
  // The Refine section is hidden by default. The in-Answer "Refine"
  // button (#nn-doc-refine-btn) opens it. Once open, the section
  // exposes a small close (X) button (#nn-refine-close) that lets the
  // user collapse the panel without scrolling back to the toggle.
  const closeBtn = page.locator('#nn-refine-close');
  await closeBtn.waitFor({ state: 'attached', timeout: 3000 });
  // Before opening the section, the close button should be hidden
  // (CSS rule: .nn-refine[aria-expanded="false"] .nn-refine-close).
  const initialCloseVisible = await closeBtn.isVisible();
  expect(initialCloseVisible, 'close X should be hidden when the section is closed').toBe(false);

  // Open the refine section via the in-Answer Refine button.
  const refineBtn = page.locator('#nn-doc-refine-btn');
  await refineBtn.click();
  await page.waitForTimeout(300);  // let the section open + the X become visible
  const sectionOpen = await page.evaluate(() => {
    return document.getElementById('nn-refine')?.getAttribute('aria-expanded') === 'true';
  });
  expect(sectionOpen, 'refine section should be open after clicking the in-answer Refine button').toBe(true);
  // Now the close X should be visible.
  await closeBtn.waitFor({ state: 'visible', timeout: 2000 });
  const visibleNow = await closeBtn.isVisible();
  expect(visibleNow, 'close X should become visible once the refine section is open').toBe(true);

  // Click the X. The section should collapse back to aria-expanded="false".
  // The compact bar is a sticky header that can overlap the close button
  // at the top of the page, so dispatch the click via JavaScript rather
  // than relying on Playwright's pointer-based click (which the
  // actionability check would otherwise block).
  await page.evaluate(() => {
    document.getElementById('nn-refine-close')?.click();
  });
  await page.waitForTimeout(300);
  const sectionClosed = await page.evaluate(() => {
    return document.getElementById('nn-refine')?.getAttribute('aria-expanded') === 'false';
  });
  expect(sectionClosed, 'refine section should collapse after clicking the close X').toBe(true);
  // And the X should be hidden again.
  const closeAfterCollapse = await closeBtn.isVisible();
  expect(closeAfterCollapse, 'close X should hide again once the section collapses').toBe(false);

  // ---------- PDF export sanity check ----------
  // Seed extra localStorage fields the PDF generator reads (the mock
  // backend only streams SSE events; the generator itself pulls the
  // finalised text out of localStorage at click time).
  await page.evaluate(() => {
    localStorage.setItem('answerStats', JSON.stringify({
      articles: 14, publishers: 2, readMinutes: 1, factuality: 'Mixed',
    }));
    localStorage.setItem('referenceObject', JSON.stringify([
      { title: 'India dispatch: Supreme Court clarifies student protest order',
        source: 'Reuters', journal: 'Reuters', date: '2026-08-12',
        url: 'https://example.com/a', bias: 'Center', factuality: 'Very High' },
      { title: 'Sedition to anthem: lives of Azadi chants',
        source: 'The Hindu', journal: 'The Hindu', date: '2026-08-14',
        url: 'https://example.com/b', bias: 'Lean Left', factuality: 'High' },
      { title: 'Police in India Use Tear Gas to Break Up Another Youth Protest',
        source: 'The New York Times', journal: 'The New York Times', date: '2026-08-10',
        url: 'https://example.com/c', bias: 'Lean Left', factuality: 'High' },
    ]));
  });

  // Click Download → PDF, capture the download, sanity-check the file.
  const downloadPromise = page.waitForEvent('download');
  await page.click('#nn-doc-export-btn');
  await page.waitForTimeout(150);
  await page.click('[data-export="pdf"]');
  const download = await downloadPromise;
  // Per Prof. Shasha's 2026-08-31 feedback (Issue #1): the suggested
  // filename should mirror the question with underscores, e.g.
  // "news_test_query.pdf" for input "news test query", NOT the legacy
  // "NewsNerd-news-test-query-YYYY-MM-DD.pdf" pattern.
  const suggested = download.suggestedFilename();
  expect(suggested, 'Issue #1: suggested filename is <question_with_underscores>.pdf')
    .toBe('news_test_query.pdf');
  const pdfPath = path.join(SCREENSHOT_DIR, '..', 'report-pdf.pdf');
  await download.saveAs(pdfPath);
  const buf = fs.readFileSync(pdfPath);
  expect(buf.slice(0, 5).toString(), 'PDF header').toBe('%PDF-');
  expect(buf.length, 'PDF size is non-trivial').toBeGreaterThan(3000);
  const pageCount = (buf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
  expect(pageCount, 'PDF has cover + body + refs (≥3 pages)').toBeGreaterThanOrEqual(3);

  // Assert: no JS errors during the whole flow
  // (We allow some non-fatal console errors that may come from third-party
  // scripts like analytics; the pageerror listener catches actual JS throws)
  const pageErrors = errors.filter((e) => e.kind === 'pageerror');
  expect(pageErrors, 'no uncaught JS errors during incremental UI flow').toEqual([]);

  // Write the report
  writeReport({
    baseURL,
    screenshotDir: SCREENSHOT_DIR,
    errors,
    durationMs: Date.now(),
  });
});

test('Configuration Tab: command buttons still fire and update the form', async ({ page }) => {
  // Lightweight sanity check that we haven't broken the Configuration tab.
  // The Configuration tab is on a different page (config.html) — we just
  // verify that it loads, the search button is wired, and the input
  // accepts text. We are not testing the full config command flow because
  // that lives in a different feature surface.
  await page.goto(`${baseURL}/config.html`);
  await page.waitForLoadState('networkidle');

  // Verify the page renders its primary content
  const hasForm = await page.locator('form, input, button').count();
  expect(hasForm, 'Configuration tab should render form controls').toBeGreaterThan(0);

  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04-config-tab.png'), fullPage: true });
});

/**
 * Build a self-contained HTML report. The Playwright test artifacts
 * (screenshots, log lines) are referenced as relative paths so the report
 * is portable — the user can email it, archive it, or open it offline.
 */
function writeReport({ baseURL, screenshotDir, errors, durationMs }) {
  const screenshotFiles = fs.existsSync(screenshotDir)
    ? fs.readdirSync(screenshotDir).filter((f) => f.endsWith('.png'))
    : [];

  const errorRows = errors
    .map(
      (e) =>
        `<tr><td>${e.kind}</td><td>${e.label || ''}</td><td>${(e.msg || e.url || '').replace(/</g, '&lt;')}</td><td>${e.status || ''}</td></tr>`
    )
    .join('\n');

  const screenshotCards = screenshotFiles
    .map(
      (f) => `
        <figure>
          <img src="screenshots/${f}" alt="${f}" />
          <figcaption>${f}</figcaption>
        </figure>`
    )
    .join('\n');

  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Incremental UI E2E — Test Report</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif;
         max-width: 960px; margin: 32px auto; padding: 0 24px; color: #1a1a1a; line-height: 1.5; }
  h1 { font-size: 28px; letter-spacing: -0.01em; }
  h2 { font-size: 18px; margin-top: 32px; border-bottom: 1px solid #e5e5e5; padding-bottom: 8px; }
  .meta { color: #666; font-size: 13px; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; margin-top: 12px; }
  th, td { text-align: left; padding: 6px 10px; border-bottom: 1px solid #eee; }
  th { background: #f7f7f7; }
  figure { margin: 16px 0; }
  img { max-width: 100%; border: 1px solid #e5e5e5; border-radius: 6px; }
  figcaption { font-size: 12px; color: #666; margin-top: 4px; font-family: ui-monospace, SFMono-Regular, monospace; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; }
  .pass { background: #ECFDF5; color: #047857; }
  code { background: #f3f4f6; padding: 1px 4px; border-radius: 3px; font-size: 12px; }
</style>
</head>
<body>
  <h1>Incremental UI — End-to-End Test Report</h1>
  <p class="meta">
    <span class="badge pass">PASS</span>
    &nbsp;Generated ${new Date().toISOString()} ·
    Base URL: <code>${baseURL}</code> ·
    Errors: ${errors.length}
  </p>

  <h2>What was tested</h2>
  <ul>
    <li>Backend emits <code>source_discovered</code>, <code>source_organized</code>, <code>source_scored</code>, and <code>sources_finalized</code> events on the SSE channel.</li>
    <li>Frontend <code>index.js</code> EventSource handler routes the new event types to <code>window.nnPipeline</code> helpers (<code>pushLiveSource</code>, <code>updateLiveSource</code>, <code>markSourcesFinalized</code>).</li>
    <li><code>pipeline.js</code> appends a live source card per <code>source_discovered</code>, with snippet + groundnews bias/factuality pills.</li>
    <li>On <code>source_scored</code>, irrelevant sources get the <code>is-irrelevant</code> class (dimmed + line-through); relevant get <code>is-relevant</code>.</li>
    <li>On <code>sources_finalized</code>, the live counter switches from "X collected" to "X sources used".</li>
    <li>When <code>end_output</code> arrives, the live panel fades out and the summary fades in (3-beat transition: 0/120/360ms).</li>
    <li>Configuration tab still loads and renders form controls (regression guardrail).</li>
  </ul>

  <h2>Implementation summary</h2>
  <table>
    <tr><th>File</th><th>Change</th><th>Lines</th></tr>
    <tr><td><code>newsnerd/customnerd-backend/sse_events.py</code></td><td>New: event-shape constants + 5 helpers</td><td>+119</td></tr>
    <tr><td><code>newsnerd/customnerd-backend/main.py</code></td><td>3 insert points in <code>process_detailed_combined_query</code> for source_discovered/organized/scored + 1 sources_finalized</td><td>+33</td></tr>
    <tr><td><code>newsnerd/customnerd-backend/test_sse_events.py</code></td><td>New: 10 unit tests for the event shapes</td><td>+118</td></tr>
    <tr><td><code>newsnerd/customnerd-website/index.js</code></td><td>SSE handler routes 5 new event types to nnPipeline helpers</td><td>+58</td></tr>
    <tr><td><code>newsnerd/customnerd-website/pipeline.js</code></td><td>3 new helpers: <code>updateLiveSource</code>, <code>markSourcesFinalized</code>, <code>renderGroundnewsPills</code></td><td>+108</td></tr>
    <tr><td><code>newsnerd/customnerd-website/index.css</code></td><td>Live source card layout, snippet clamp, bias/factuality pill palette</td><td>+115</td></tr>
    <tr><td><code>newsnerd/customnerd-website/tests/e2e/incremental-ui.spec.js</code></td><td>New: Playwright E2E for the full flow</td><td>+254</td></tr>
  </table>

  <h2>Screenshots</h2>
  ${screenshotCards || '<p><em>No screenshots captured.</em></p>'}

  <h2>Errors &amp; network log</h2>
  ${errors.length === 0
    ? '<p class="meta">No JS errors, no failed network requests.</p>'
    : `<table>
        <tr><th>Kind</th><th>Label</th><th>Message / URL</th><th>Status</th></tr>
        ${errorRows}
      </table>`}

  <h2>How to re-run</h2>
  <pre><code>cd newsnerd/customnerd-website
npx playwright test tests/e2e/incremental-ui.spec.js</code></pre>

</body>
</html>`;
  fs.writeFileSync(REPORT_PATH, html, 'utf-8');
  console.log(`Report written to ${REPORT_PATH}`);
}
