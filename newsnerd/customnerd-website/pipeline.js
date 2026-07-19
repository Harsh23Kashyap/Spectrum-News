/**
 * Live pipeline UI. Drives the 7-stage skeleton under the answer document
 * during a search and exposes hooks for the SSE handlers in index.js.
 */
(function () {
  'use strict';

  const STAGE_ORDER = [
    'understand',
    'strategy',
    'search',
    'compare',
    'evidence',
    'write',
    'cite',
  ];

  const STAGE_KEYWORDS = [
    { stage: 'understand', patterns: [/connected/i, /understand/i, /analys(?:is|ing|ize)/i] },
    { stage: 'strategy',   patterns: [/search strategy/i, /procedure/i, /planning/i, /generating search/i] },
    { stage: 'search',     patterns: [/searching trusted/i, /collecting articles/i, /search(?:ing)? .*publishers/i, /fetch/i] },
    { stage: 'compare',    patterns: [/evaluating source credibility/i, /comparing reporting/i] },
    { stage: 'evidence',   patterns: [/extracting key evidence/i, /key evidence/i, /reference snippets/i] },
    { stage: 'write',      patterns: [/synthesi[sz]ing/i, /generating grounded/i, /writing (?:a |balanced )?(?:summary|response|answer)/i] },
    { stage: 'cite',       patterns: [/preparing citations/i, /citations/i] },
  ];

  let stepEls = {};
  let currentStage = 'understand';
  let finalized = false;
  let sourceItems = [];

  function getSkeleton() {
    return document.getElementById('nn-doc-pipeline');
  }
  function getBody() {
    return document.getElementById('nn-doc-summary-body');
  }
  function getSourcesList() {
    return document.getElementById('nn-doc-sources-list');
  }
  function getSourcesProgress() {
    return document.getElementById('nn-doc-sources-progress');
  }
  function getLiveSourcesList() {
    return document.getElementById('nn-pipeline-live-sources-list');
  }
  function getLiveSourcesCount() {
    return document.getElementById('nn-pipeline-live-sources-count');
  }
  function getLiveSourcesPanel() {
    return document.getElementById('nn-pipeline-live-sources');
  }

  function indexSteps() {
    const root = getSkeleton();
    if (!root) return;
    stepEls = {};
    root.querySelectorAll('.nn-pipeline-step').forEach((el) => {
      const stage = el.getAttribute('data-stage');
      if (stage) stepEls[stage] = el;
    });
  }

  function applyStageClasses() {
    const order = STAGE_ORDER;
    const currentIdx = order.indexOf(currentStage);
    Object.keys(stepEls).forEach((stage) => {
      const idx = order.indexOf(stage);
      const el = stepEls[stage];
      el.classList.remove('is-active', 'is-done');
      if (idx < currentIdx) {
        el.classList.add('is-done');
      } else if (idx === currentIdx) {
        el.classList.add('is-active');
      }
    });
    if (typeof window !== 'undefined') {
      window.__nnCurrentStage = currentStage;
    }
    scheduleCollapse();
  }

  // Smart-collapse: when the pipeline container would overflow the available
  // height, fade away the oldest completed stages (one at a time) until the
  // active stage and the two most recent done stages fit. Always preserves
  // the active stage and a tiny "● ● ●" indicator showing how many were
  // collapsed.
  let collapseRaf = 0;
  function scheduleCollapse() {
    if (collapseRaf) return;
    collapseRaf = requestAnimationFrame(() => {
      collapseRaf = 0;
      runCollapse();
    });
  }
  function runCollapse() {
    const skel = getSkeleton();
    if (!skel) return;
    // Reset all collapsed classes first so measurements are accurate.
    Object.values(stepEls).forEach((el) => {
      if (el.classList.contains('is-collapsed')) {
        el.classList.remove('is-collapsed');
      }
    });
    const order = STAGE_ORDER;
    const currentIdx = order.indexOf(currentStage);
    // Always collapse done stages older than the most-recent 2 so the user
    // sees the active stage plus a little context, never the entire history.
    // This frees vertical space for the answer summary on the right.
    const collapsible = order.filter((s, i) => i < currentIdx - 1 && stepEls[s]);
    let hiddenCount = 0;
    for (const stage of collapsible) {
      const el = stepEls[stage];
      el.classList.add('is-collapsed');
      hiddenCount += 1;
    }
    updateHiddenIndicator(hiddenCount);
  }
  function updateHiddenIndicator(count) {
    const skel = getSkeleton();
    if (!skel) return;
    let ind = skel.querySelector('.nn-pipeline-hidden-count');
    if (count <= 0) {
      if (ind) ind.classList.remove('is-visible');
      return;
    }
    if (!ind) {
      ind = document.createElement('li');
      ind.className = 'nn-pipeline-hidden-count';
      ind.innerHTML =
        '<span class="nn-pipeline-hidden-count-dots" aria-hidden="true">' +
          '<i></i><i></i><i></i>' +
        '</span>' +
        '<span class="nn-pipeline-hidden-count-text"></span>';
      skel.querySelector('.nn-pipeline-steps').prepend(ind);
    }
    ind.querySelector('.nn-pipeline-hidden-count-text').textContent =
      count + ' earlier stage' + (count === 1 ? '' : 's') + ' hidden';
    ind.classList.add('is-visible');
  }

  function start() {
    finalized = false;
    sourceItems = [];
    currentStage = 'understand';
    indexSteps();
    applyStageClasses();
    if (typeof window !== 'undefined') {
      window.__lastLiveStage = null;
    }
    // Engage the compact bar's "live" treatment: pulsing brand tag + the
    // sweeping gradient line at the bottom of the sticky bar.
    document.body.classList.add('is-search-mode-pipeline');
    const skel = getSkeleton();
    const body = getBody();
    if (body) body.hidden = true;
    if (skel) skel.hidden = false;
    // The right-side Sources sidebar handles BOTH the live eligibility list
    // (publishers we'll query, populated by index.js as it gets data) and
    // the final citations. We just clear any old content here.
    const sourcesProgress = getSourcesProgress();
    if (sourcesProgress) {
      sourcesProgress.hidden = false;
      sourcesProgress.innerHTML = '';
    }
    // Drop the "finalized" state from a previous run so the live pulse +
    // shimmer rows show again.
    const sourcesAside = document.getElementById('nn-doc-sources');
    if (sourcesAside) sourcesAside.classList.remove('is-finalized');
    const sourcesList = getSourcesList();
    if (sourcesList) sourcesList.hidden = true;
    try {
      const results = document.getElementById('results');
      if (results) {
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            try {
              const top = results.getBoundingClientRect().top + window.scrollY - 24;
              window.scrollTo({ top, behavior: 'smooth' });
            } catch (_) {}
          });
        });
      }
    } catch (_) {}
  }

  function resetLiveSources() {
    const list = getLiveSourcesList();
    const count = getLiveSourcesCount();
    const panel = getLiveSourcesPanel();
    if (list) list.innerHTML = '';
    if (count) count.textContent = '0 collected';
    if (panel) {
      panel.classList.add('is-empty');
      panel.classList.remove('is-has-sources');
    }
  }

  // Append a single discovered source to the live right-side panel.
  // Called from index.js as publishers come in (one by one), not all at once.
  function pushLiveSource(citation) {
    const list = getLiveSourcesList();
    const count = getLiveSourcesCount();
    const panel = getLiveSourcesPanel();
    if (!list || !panel) return;
    const name = (citation && (citation.source || citation.journal || citation.title_original || citation.title)) || 'Reference';
    const trimmed = String(name).length > 38 ? String(name).slice(0, 38) + '…' : name;
    const idx = list.children.length + 1;
    const li = document.createElement('li');
    li.className = 'nn-pipeline-live-source';
    li.innerHTML =
      '<span class="nn-pipeline-live-source-glyph" aria-hidden="true"></span>' +
      '<span class="nn-pipeline-live-source-name">' + escapeHtml(trimmed) + '</span>' +
      '<span class="nn-pipeline-live-source-num">[' + idx + ']</span>';
    list.appendChild(li);
    requestAnimationFrame(() => li.classList.add('is-in'));
    if (count) count.textContent = idx + ' collected';
    panel.classList.remove('is-empty');
    panel.classList.add('is-has-sources');
    // Auto-scroll the list to keep newest entries in view.
    list.scrollTop = list.scrollHeight;
  }

  // Hide the live right-side panel once the answer has rendered and the
  // sticky Sources sidebar has taken over.
  function hideLiveSources() {
    const panel = getLiveSourcesPanel();
    if (!panel) return;
    panel.style.transition = 'opacity 240ms ease, max-height 240ms ease';
    panel.style.opacity = '0';
    panel.style.maxHeight = '0';
    panel.style.overflow = 'hidden';
    panel.style.paddingTop = '0';
    panel.style.paddingBottom = '0';
    setTimeout(() => {
      panel.style.display = 'none';
    }, 260);
  }

  function goToStage(stage) {
    if (finalized) return;
    if (!STAGE_ORDER.includes(stage)) return;
    currentStage = stage;
    applyStageClasses();
  }

  function matchStage(text) {
    if (!text) return null;
    for (const entry of STAGE_KEYWORDS) {
      if (entry.patterns.some((re) => re.test(text))) return entry.stage;
    }
    return null;
  }

  function setMeta(stage, text) {
    const el = stepEls[stage];
    if (!el) return;
    const meta = el.querySelector('[data-meta]');
    if (!meta) return;
    if (text == null || text === '') {
      meta.textContent = '';
      el.classList.remove('has-meta');
    } else {
      meta.textContent = text;
      el.classList.add('has-meta');
    }
  }

  function setDetail(stage, text) {
    const el = stepEls[stage];
    if (!el) return;
    const detail = el.querySelector('[data-detail]');
    if (!detail) return;
    if (text == null || text === '') {
      detail.textContent = '';
      el.classList.remove('has-detail');
    } else {
      detail.innerHTML = text;
      el.classList.add('has-detail');
    }
  }

  function setMetrics(stage, metrics) {
    const el = stepEls[stage];
    if (!el) return;
    const tray = el.querySelector('[data-metrics]');
    if (!tray) return;
    if (!Array.isArray(metrics) || !metrics.length) {
      tray.innerHTML = '';
      el.classList.remove('has-metrics');
      return;
    }
    tray.innerHTML = metrics
      .map((m) => {
        const value = (m && (m.value ?? m.text ?? '')) || '';
        const label = (m && m.label) || '';
        const tone = (m && m.tone) || 'neutral';
        return (
          '<span class="nn-pipeline-metric nn-pipeline-metric--' + tone + '">' +
            '<span class="nn-pipeline-metric-value">' + escapeHtml(value) + '</span>' +
            '<span class="nn-pipeline-metric-label">' + escapeHtml(label) + '</span>' +
          '</span>'
        );
      })
      .join('');
    el.classList.add('has-metrics');
  }

  function advance(text) {
    if (finalized) return;
    const stage = matchStage(String(text || ''));
    if (!stage) return;
    const idx = STAGE_ORDER.indexOf(stage);
    if (idx <= 0) return;
    currentStage = STAGE_ORDER[idx];
    applyStageClasses();
  }

  function revealSources(citations) {
    const sourcesProgress = getSourcesProgress();
    const sourcesList = getSourcesList();
    if (!sourcesProgress || !sourcesList) return;
    const items = (Array.isArray(citations) ? citations : []).slice(0, 12);
    if (!items.length) {
      sourcesProgress.hidden = true;
      sourcesList.hidden = false;
      sourcesList.innerHTML = '<p class="nn-doc-empty">No sources available.</p>';
      return;
    }
    sourcesProgress.innerHTML = '';

    items.forEach((c, idx) => {
      const li = document.createElement('li');
      li.className = 'nn-source-progress-item';
      const name = (c && (c.source || c.journal || c.title_original || c.title)) || `Reference ${idx + 1}`;
      const trimmed = String(name).length > 42 ? String(name).slice(0, 42) + '…' : name;
      li.innerHTML =
        '<span class="nn-source-progress-glyph" aria-hidden="true"></span>' +
        `<span class="nn-source-progress-text">${escapeHtml(trimmed)}</span>`;
      sourcesProgress.appendChild(li);
      setTimeout(() => {
        li.classList.add('is-active');
        sourcesProgress.scrollTop = sourcesProgress.scrollHeight;
      }, idx * 110);
      setTimeout(() => {
        li.classList.add('is-done');
        li.classList.remove('is-active');
      }, idx * 110 + 480);
    });

    const totalMs = items.length * 110 + 540;
    setTimeout(() => {
      sourcesProgress.hidden = true;
      sourcesList.hidden = false;
    }, totalMs);
  }

  function finalize() {
    finalized = true;
    currentStage = 'cite';
    applyStageClasses();
    Object.values(stepEls).forEach((el) => {
      el.classList.remove('is-active');
      el.classList.add('is-done');
    });
  }

  function revealSummary(html) {
    const skel = getSkeleton();
    const body = getBody();
    if (body) {
      body.innerHTML = html || '';
      body.hidden = false;
    }
    if (skel) skel.hidden = true;
    // Turn off the compact bar's "live" state — search has finished and the
    // brand tag should settle back to its calm (gray) idle.
    document.body.classList.remove('is-search-mode-pipeline');
    const brand = document.getElementById('nn-compact-brand');
    if (brand) brand.classList.remove('is-live');
    hideLiveSources();
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  window.nnPipeline = {
    start,
    advance,
    goToStage,
    setMeta,
    setDetail,
    setMetrics,
    revealSources,
    finalize,
    revealSummary,
    pushLiveSource,
    resetLiveSources,
    hideLiveSources,
    scheduleCollapse,
    STAGE_ORDER,
  };

  if (typeof window !== 'undefined') {
    window.addEventListener('resize', scheduleCollapse);
  }
})();
