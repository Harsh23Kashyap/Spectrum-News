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
  function getSummarySkel() {
    return document.getElementById('nn-doc-summary-skel');
  }
  function getEvidenceSkel() {
    return document.getElementById('nn-doc-evidence-skel');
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
    // Un-hide the answer document container so the SUMMARY + EVIDENCE
    // loading skeletons (and later the real content) have a visible
    // place to live. Without this the skeletons exist in the DOM but
    // are inside a `hidden` parent and never paint.
    const resultsRoot = document.getElementById('results');
    if (resultsRoot) {
      resultsRoot.classList.remove('hidden');
      resultsRoot.classList.add('is-visible');
      resultsRoot.style.display = 'flex';
    }
    // Show the new SUMMARY + EVIDENCE loading skeletons so the answer
    // document doesn't sit empty while the backend is working. Each
    // section gets its own pulsing skeleton block that mirrors the
    // shape of the final content (paragraph lines for SUMMARY, two
    // card-shaped placeholders for EVIDENCE). Both are hidden when
    // their real body content arrives (revealSummary + the
    // evidence-setter in index.js) and on reset.
    const summarySkel = getSummarySkel();
    if (summarySkel) summarySkel.hidden = false;
    const evidenceSkel = getEvidenceSkel();
    if (evidenceSkel) evidenceSkel.hidden = false;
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
    if (sourcesAside) { sourcesAside.classList.remove('is-finalized','has-rejected','show-rejected'); const old = sourcesAside.querySelector('.nn-rejected-toggle'); if (old) old.remove(); }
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

  // Reset pipeline state without re-engaging the live treatment.
  // Used by `resetToHomeState` when the user clicks the Home link — the
  // old call to `start()` re-added `is-search-mode-pipeline` to body
  // AFTER `exitSearchMode` had removed it, which kept the live panel
  // visible on the home page. This function does the state reset only.
  function reset() {
    finalized = false;
    sourceItems = [];
    currentStage = 'understand';
    indexSteps();
    applyStageClasses();
    if (typeof window !== 'undefined') {
      window.__lastLiveStage = null;
    }
    // Make sure the live pipeline class is OFF. `start()` adds it; this
    // is the symmetric counterpart for "user is going back to home".
    document.body.classList.remove('is-search-mode-pipeline');
    const skel = getSkeleton();
    const body = getBody();
    if (body) {
      body.innerHTML = '';
      body.hidden = true;
    }
    if (skel) skel.hidden = true;
    // Reset the SUMMARY + EVIDENCE loading skeletons too. Without this
    // the user clicks Home after a search that hadn't finished, comes
    // back, and the skeletons are still mid-shimmer.
    const summarySkel = getSummarySkel();
    if (summarySkel) summarySkel.hidden = true;
    const evidenceSkel = getEvidenceSkel();
    if (evidenceSkel) evidenceSkel.hidden = true;
    const sourcesProgress = getSourcesProgress();
    if (sourcesProgress) {
      sourcesProgress.innerHTML = '';
      sourcesProgress.hidden = true;
    }
    const sourcesAside = document.getElementById('nn-doc-sources');
    if (sourcesAside) {
      sourcesAside.classList.remove('is-finalized');
      sourcesAside.hidden = true;
    }
    const sourcesList = getSourcesList();
    if (sourcesList) {
      sourcesList.innerHTML = '';
      sourcesList.hidden = true;
    }
    // Hide the live source panel itself so the next search shows the
    // empty-state skeletons from scratch.
    hideLiveSources();
  }

  const scoredSourceKeys = new Set();

  function resetLiveSources() {
    const list = getLiveSourcesList();
    const count = getLiveSourcesCount();
    const panel = getLiveSourcesPanel();
    if (list) list.innerHTML = '';
    scoredSourceKeys.clear();
    if (count) count.textContent = '0 collected · 0 screened · 0 cited';
    if (panel) {
      panel.classList.add('is-empty');
      panel.classList.remove('is-has-sources','is-finalized','has-rejected','show-rejected');
      panel.querySelector('.nn-rejected-toggle')?.remove();
    }
  }

  // Merge later events for the same publisher and exact headline even when
  // the discovered Google News wrapper changes to a publisher URL.
  function sourceIdentity(citation) {
    if (!citation) return '';
    const publisher = String(citation.source || citation.journal || '').trim().toLowerCase();
    const headline = String(citation.title_original || citation.title || '').trim().toLowerCase()
      .normalize('NFKC').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
    return publisher && headline ? publisher + '|' + headline : '';
  }

  function findLiveSource(citation) {
    const list = getLiveSourcesList();
    if (!list || !citation) return null;
    const url = String(citation.url || '');
    const identity = sourceIdentity(citation);
    return [...list.getElementsByClassName('nn-pipeline-live-source')].find((item) =>
      (url && item.getAttribute('data-url') === url &&
        (!citation.source || item.getAttribute('data-source') === citation.source)) ||
      (identity && item.getAttribute('data-identity') === identity)
    ) || null;
  }

  // Append a single discovered source to the live right-side panel.
  // Called from index.js as publishers come in (one by one), not all at once.
  function pushLiveSource(citation) {
    const list = getLiveSourcesList();
    const count = getLiveSourcesCount();
    const panel = getLiveSourcesPanel();
    if (!list || !panel) return;
    if (findLiveSource(citation)) {
      updateLiveSource(citation);
      return;
    }
    const sourceName = (citation && (citation.source || citation.journal)) || 'Reference';
    const title = (citation && (citation.title_original || citation.title)) || sourceName;
    // Snippet falls back to summary, then to a derivative of the source
    // name so the card always shows *something* descriptive — no empty rows.
    const snippet =
      (citation && citation.snippet) ||
      (citation && citation.summary) ||
      ('Coverage from ' + sourceName);
    const idx = list.children.length + 1;
    const li = document.createElement('li');
    li.className = 'nn-pipeline-live-source';
    li.setAttribute('data-url', (citation && citation.url) || '');
    li.setAttribute('data-identity', sourceIdentity(citation));
    li.setAttribute('data-source', String(sourceName));
    // Pull bias/factuality once so we can pick the avatar color.
    const gn = citation && citation._groundnews;
    const biasSlug = gn && gn.bias ? slugify(gn.bias) : '';
    const avatarColor = biasAvatarColor(biasSlug, sourceName);
    const pillsHtml = renderGroundnewsPills(gn);
    // Hover preview popover — shows the full title, full snippet, and a
    // "Read full article" link without the user needing to click. Built
    // here so the data (title, snippet, url, bias) is in scope; the CSS
    // handles the show/hide on :hover / :focus-within. If we don't have a
    // URL we still show the preview minus the link so the snippet is
    // always available on hover.
    const url = (citation && citation.url) || '';
    const safeUrl = url && /^(https?:)?\/\//i.test(url) ? url : '';
    // Extract a friendly domain for the corner label — e.g.
    // "https://apnews.com/article/..." → "apnews.com". Falls back to
    // the source name so the line never reads blank.
    let domainLabel = '';
    try {
      if (safeUrl) {
        const host = new URL(safeUrl).hostname.replace(/^www\./, '');
        domainLabel = host;
      }
    } catch (_) { /* malformed URL — leave domainLabel empty */ }
    if (!domainLabel) domainLabel = sourceName;
    // The CTA uses the domain, not the generic "full article" — editorial
    // convention from long-form news sites (Substack, Medium, NYT, etc.)
    const ctaUrl = safeUrl;
    const ctaHost = domainLabel.split('.').slice(-2).join('.');
    const previewLink = ctaUrl
      ? '<a class="nn-pipeline-live-source-preview-link" href="' + escapeHtml(ctaUrl) +
          '" target="_blank" rel="noopener noreferrer" tabindex="0">' +
            '<span class="nn-pipeline-live-source-preview-link-text">Read on ' + escapeHtml(ctaHost) + '</span>' +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" ' +
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
              '<path d="M7 17 17 7"/><polyline points="8 7 17 7 17 16"/>' +
            '</svg>' +
          '</a>'
      : '<span class="nn-pipeline-live-source-preview-link is-disabled">' +
          '<span class="nn-pipeline-live-source-preview-link-text">No public link</span>' +
        '</span>';
    // Editorial-style meta line. Italicized source name as a magazine
    // citation, a small ordinal "#1 of N" is the position in the panel.
    const ordinalSuffix = (n) => {
      const s = ['th', 'st', 'nd', 'rd'];
      const v = n % 100;
      return n + (s[(v - 20) % 10] || s[v] || s[0]);
    };
    const totalSources = Math.max(list.children.length + 1, idx);
    const metaLine =
      '<span class="nn-pipeline-live-source-preview-source">' +
        '<em>' + escapeHtml(sourceName) + '</em>' +
        '<span class="nn-pipeline-live-source-preview-sep">·</span>' +
        '<span class="nn-pipeline-live-source-preview-ord">' +
          ordinalSuffix(idx) + ' of ' + ordinalSuffix(totalSources) +
        '</span>' +
      '</span>';
    const previewHtml =
      '<div class="nn-pipeline-live-source-preview" role="tooltip">' +
        '<div class="nn-pipeline-live-source-preview-rule" aria-hidden="true"></div>' +
        '<div class="nn-pipeline-live-source-preview-meta-row">' +
          '<span class="nn-pipeline-live-source-preview-type">' +
            '<span class="nn-pipeline-live-source-preview-type-dot" aria-hidden="true"></span>' +
            '<span class="nn-pipeline-live-source-preview-type-label">Article</span>' +
          '</span>' +
          '<span class="nn-pipeline-live-source-preview-domain">' +
            escapeHtml(domainLabel) +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
              '<path d="M14 3h7v7"/><path d="M21 3l-9 9"/>' +
            '</svg>' +
          '</span>' +
        '</div>' +
        '<h3 class="nn-pipeline-live-source-preview-title">' + escapeHtml(title) + '</h3>' +
        '<blockquote class="nn-pipeline-live-source-preview-snippet">' +
          '<span class="nn-pipeline-live-source-preview-quote" aria-hidden="true">&ldquo;</span>' +
          escapeHtml(snippet) +
        '</blockquote>' +
        '<div class="nn-pipeline-live-source-preview-footer">' +
          metaLine +
          previewLink +
        '</div>' +
      '</div>';
    li.innerHTML =
      '<span class="nn-pipeline-live-source-avatar" style="background:' + avatarColor + '">' +
        escapeHtml(String(sourceName).trim().charAt(0).toUpperCase() || '·') +
      '</span>' +
      '<div class="nn-pipeline-live-source-body">' +
        '<div class="nn-pipeline-live-source-meta">' +
          '<span class="nn-pipeline-live-source-name">' + escapeHtml(sourceName) + '</span>' +
          '<span class="nn-pipeline-live-source-num">#' + idx + '</span>' +
        '</div>' +
        '<div class="nn-pipeline-live-source-title">' + escapeHtml(title) + '</div>' +
        '<div class="nn-pipeline-live-source-snippet">' + escapeHtml(snippet) + '</div>' +
        pillsHtml +
      '</div>' +
      '<span class="nn-pipeline-live-source-relevance" aria-hidden="true"></span>' +
      previewHtml;
    list.appendChild(li);
    requestAnimationFrame(() => li.classList.add('is-in'));
    // Counter wording depends on whether relevance has been computed yet.
    if (count) updateCountText(idx, /*used*/ -1);
    panel.classList.remove('is-empty');
    panel.classList.add('is-has-sources');
    // Auto-scroll the list to keep newest entries in view.
    list.scrollTop = list.scrollHeight;
  }

  // In-place update for an already-pushed source (matched by url).
  // Called from index.js when an event for an already-known source arrives
  // — typically source_organized (adds summary) or source_scored (sets
  // is_relevant). Falls back to pushLiveSource if the source was not
  // seen during the discover phase.
  function updateLiveSource(citation, scored = false) {
    if (scored) scoredSourceKeys.add(sourceIdentity(citation) || String(citation.url || '').trim().toLowerCase());
    const list = getLiveSourcesList();
    if (!list || !citation) return;
    const target = findLiveSource(citation);
    if (!target) {
      // Not in the panel yet — append it.
      pushLiveSource(citation);
      return;
    }
    // Prefer a publisher destination over the original Google wrapper.
    const newUrl = String(citation.url || '');
    if (newUrl && /^https?:\/\//i.test(newUrl)) {
      const previousUrl = target.getAttribute('data-url') || '';
      const oldWrapper = /https?:\/\/news\.google\.com\//i.test(previousUrl);
      const newWrapper = /https?:\/\/news\.google\.com\//i.test(newUrl);
      if (!previousUrl || (oldWrapper && !newWrapper)) {
        target.setAttribute('data-url', newUrl);
        const link = target.querySelector('.nn-pipeline-live-source-preview-link');
        if (link) {
          link.href = newUrl;
          const host = new URL(newUrl).hostname.replace(/^www\./, '');
          const label = link.querySelector('.nn-pipeline-live-source-preview-link-text');
          if (label) label.textContent = 'Read on ' + host.split('.').slice(-2).join('.');
          const domain = target.querySelector('.nn-pipeline-live-source-preview-domain');
          if (domain) domain.firstChild.textContent = host;
        }
      }
    }
    // Update the snippet if we have a better one.
    const snippet = citation.snippet || citation.summary || '';
    if (snippet) {
      let snipEl = target.querySelector('.nn-pipeline-live-source-snippet');
      if (!snipEl) {
        snipEl = document.createElement('div');
        snipEl.className = 'nn-pipeline-live-source-snippet';
        const body = target.querySelector('.nn-pipeline-live-source-body');
        (body || target).appendChild(snipEl);
      }
      snipEl.textContent = snippet;
    }
    // Apply relevance styling.
    if (citation.is_relevant === false) {
      target.classList.add('is-irrelevant');
      target.classList.remove('is-relevant');
    } else if (citation.is_relevant === true) {
      target.classList.remove('is-irrelevant');
      target.classList.add('is-relevant');
    }
    // Once evaluated, keep rejected discovery visible only in an explicit
    // disclosure. An unrelated sports headline must not dominate the query.
    const livePanel = getLiveSourcesPanel();
    if (livePanel && citation.is_relevant === false) { livePanel.classList.add('has-rejected'); markSourcesFinalized(); }
    // Refresh groundnews pills (in case _groundnews was enriched after discover).
    const body = target.querySelector('.nn-pipeline-live-source-body');
    let pillsHost = target.querySelector('.nn-pipeline-live-source-pills');
    const inlinePills = renderGroundnewsPillsInline(citation._groundnews);
    if (pillsHost) {
      pillsHost.innerHTML = inlinePills;
    } else if (inlinePills && body) {
      pillsHost = document.createElement('div');
      pillsHost.className = 'nn-pipeline-live-source-pills';
      pillsHost.innerHTML = inlinePills;
      body.appendChild(pillsHost);
    }
    // Recompute the "X of Y used" counter using the panel's current state.
    refreshUsedCount();
  }

  // Mark the live panel as finalized — called once the relevance classifier
  // has scored all sources. The count text is updated to "X of Y sources used"
  // (distinct from "X found so far" used during streaming).
  function markSourcesFinalized(count) {
    const panel = getLiveSourcesPanel();
    const counter = getLiveSourcesCount();
    if (panel) {
      panel.classList.add('is-finalized');
      const list = getLiveSourcesList();
      const rejected = list ? list.querySelectorAll('.nn-pipeline-live-source.is-irrelevant').length : 0;
      let disclosure = panel.querySelector('.nn-rejected-toggle');
      if (rejected && !disclosure) {
        disclosure = document.createElement('button');
        disclosure.type = 'button'; disclosure.className = 'nn-rejected-toggle';
        disclosure.setAttribute('aria-expanded', 'false');
        disclosure.addEventListener('click', () => {
          const open = panel.classList.toggle('show-rejected');
          disclosure.setAttribute('aria-expanded', String(open));
        });
        list.parentNode.insertBefore(disclosure, list);
      }
      if (disclosure) { disclosure.textContent = rejected + ' not approved (off-topic or uncertain)' + (panel.classList.contains('show-rejected') ? ' · Hide' : ' · Show'); disclosure.hidden = rejected === 0; }
    }
    refreshUsedCount();
  }

  // Count the relevant (is-relevant class) and total cards in the live panel,
  // then write the right counter string. Called on every push, every update,
  // and on sources_finalized so the number is always live.
  function refreshUsedCount() {
    const counter = getLiveSourcesCount();
    const list = getLiveSourcesList();
    if (!counter || !list) return;
    const items = [...list.getElementsByClassName('nn-pipeline-live-source')];
    updateCountText(items.length, scoredSourceKeys.size);
  }

  function updateCountText(total, screened) {
    const counter = getLiveSourcesCount();
    if (!counter) return;
    counter.textContent = total + ' collected · ' + (screened < 0 ? 'screening pending' : screened + ' screened') + ' · citing pending';
  }

  // Pick a stable background colour for the avatar. Bias slug wins so the
  // user gets a quick visual cue; otherwise we hash the source name into
  // one of a small palette.
  function biasAvatarColor(biasSlug, sourceName) {
    const biasMap = {
      'left': 'linear-gradient(135deg, #1D4ED8, #3B82F6)',
      'lean-left': 'linear-gradient(135deg, #2563EB, #60A5FA)',
      'far-left': 'linear-gradient(135deg, #1E3A8A, #1D4ED8)',
      'right': 'linear-gradient(135deg, #B91C1C, #EF4444)',
      'lean-right': 'linear-gradient(135deg, #DC2626, #F87171)',
      'far-right': 'linear-gradient(135deg, #7F1D1D, #B91C1C)',
      'center': 'linear-gradient(135deg, #4B5563, #6B7280)',
    };
    if (biasSlug && biasMap[biasSlug]) return biasMap[biasSlug];
    const palette = [
      'linear-gradient(135deg, #6366F1, #8B5CF6)',
      'linear-gradient(135deg, #0EA5E9, #06B6D4)',
      'linear-gradient(135deg, #14B8A6, #10B981)',
      'linear-gradient(135deg, #F59E0B, #F97316)',
      'linear-gradient(135deg, #EC4899, #F43F5E)',
      'linear-gradient(135deg, #8B5CF6, #D946EF)',
      'linear-gradient(135deg, #0F766E, #14B8A6)',
    ];
    let h = 0;
    const s = String(sourceName || '·');
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return palette[h % palette.length];
  }

  // Build the groundnews trust pill HTML. Bias colors: red for Right/Lean
  // Right/Far Right, blue for Left/Lean Left/Far Left, gray for Center.
  // Factuality colors: green for Very High, light green for High, yellow
  // for Mixed, red for Low/Very Low. We escape the text fields and use
  // data-* attributes for any non-text styling cues.
  function renderGroundnewsPills(gn) {
    if (!gn || typeof gn !== 'object') return '';
    const bias = (gn.bias || '').toString();
    const factuality = (gn.factuality || '').toString();
    if (!bias && !factuality) return '';
    return '<span class="nn-pipeline-live-source-pills">' +
      renderGroundnewsPillsInline(gn) +
      '</span>';
  }
  function renderGroundnewsPillsInline(gn) {
    if (!gn || typeof gn !== 'object') return '';
    const bias = (gn.bias || '').toString();
    const factuality = (gn.factuality || '').toString();
    const biasPill = bias
      ? '<span class="nn-pill nn-pill-bias nn-pill-bias--' + escapeHtml(slugify(bias)) + '" title="Bias rating from the Ground News dataset">' + escapeHtml(bias) + '</span>'
      : '';
    const factPill = factuality
      ? '<span class="nn-pill nn-pill-factuality nn-pill-factuality--' + escapeHtml(slugify(factuality)) + '" title="Factuality rating from the Ground News dataset">' + escapeHtml(factuality) + '</span>'
      : '';
    return biasPill + factPill;
  }
  function slugify(s) {
    return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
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

  // 7-stage pipeline tracker. Maps a backend stage_status string
  // (e.g. "Searching trusted publishers...") to one of seven canonical
  // stages, then flips pending → active → done on the dot row.
  const STAGE_PATTERNS = [
    { key: 'strategy',   test: /strategy/i },
    { key: 'discover',   test: /publisher|search.*source|discover/i },
    { key: 'credibility',test: /credibility|relevance|classif/i },
    { key: 'fetch',      test: /fetch|by id|article/i },
    { key: 'evidence',   test: /evidence|extracting|key|fact/i },
    { key: 'compare',    test: /compar|across|source|cross/i },
    { key: 'synthesize', test: /synthesi|combin|writing|answer/i },
  ];
  function getStageTrackerEls() {
    return {
      tracker: document.getElementById('nn-stage-tracker'),
      stages: document.querySelectorAll('.nn-stage'),
      current: document.getElementById('nn-stage-tracker-current'),
      currentText: document.querySelector('.nn-stage-tracker-current-text'),
    };
  }
  function classifyStage(text) {
    if (!text) return null;
    for (const s of STAGE_PATTERNS) {
      if (s.test.test(text)) return s.key;
    }
    return null;
  }
  function setStageStatus(stageKey, status) {
    const { tracker, stages } = getStageTrackerEls();
    if (!tracker || !stages.length) return;
    const target = Array.from(stages).find((el) => el.getAttribute('data-stage') === stageKey);
    if (target) target.setAttribute('data-status', status);
  }
  function setCurrentStage(text, tone) {
    const { current, currentText } = getStageTrackerEls();
    if (!current || !currentText) return;
    currentText.textContent = text || '';
    current.classList.remove('is-active', 'is-done');
    if (tone === 'active') current.classList.add('is-active');
    else if (tone === 'done') current.classList.add('is-done');
  }
  // Called by index.js when a stage_status SSE event lands. Marks the
  // matching stage as active (and any earlier stage as done), updates
  // the current-stage text. The synthesize stage flips to done when
  // end_output arrives (handled by markAllStagesDone below).
  function updateStage(stageText) {
    const key = classifyStage(stageText);
    if (!key) return;
    const { stages } = getStageTrackerEls();
    if (!stages.length) return;
    // Mark every earlier stage as done, this one as active.
    let reached = false;
    Array.from(stages).forEach((el) => {
      const k = el.getAttribute('data-stage');
      if (k === key) {
        el.setAttribute('data-status', 'active');
        reached = true;
      } else if (!reached) {
        el.setAttribute('data-status', 'done');
      } else {
        el.setAttribute('data-status', 'pending');
      }
    });
    setCurrentStage(stageText.replace(/\.+\s*$/, ''), 'active');
  }
  function markAllStagesDone() {
    const { stages } = getStageTrackerEls();
    Array.from(stages).forEach((el) => el.setAttribute('data-status', 'done'));
    setCurrentStage('Answer ready', 'done');
  }
  function resetStageTracker() {
    const { stages } = getStageTrackerEls();
    Array.from(stages).forEach((el) => el.setAttribute('data-status', 'pending'));
    setCurrentStage('Waiting for the first stage…');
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
      if (!sourcesList.querySelector('.nn-doc-source-group')) sourcesList.innerHTML = '<p class="nn-doc-empty">No sources available.</p>';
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
    // Hide the SUMMARY loading skeleton now that we have real content
    // (even if it's an empty diagnostic — the empty SUMMARY fallback
    // lives inside `body` and is more informative than the skeleton).
    const summarySkel = getSummarySkel();
    if (summarySkel) summarySkel.hidden = true;
    // Turn off the compact bar's "live" state — search has finished and the
    // brand tag should settle back to its calm (gray) idle.
    document.body.classList.remove('is-search-mode-pipeline');
    const brand = document.getElementById('nn-compact-brand');
    if (brand) brand.classList.remove('is-live');
    // Three-beat handoff: summary fades in immediately; the live panel
    // starts fading at +120ms (240ms duration, so it's gone by +360ms);
    // the caller's revealSources() stagger begins in parallel.
    if (body) {
      body.style.transition = 'opacity 240ms ease';
      body.style.opacity = '0';
      // Force a reflow before flipping opacity so the transition takes effect.
      // eslint-disable-next-line no-unused-expressions
      body.offsetHeight;
      body.style.opacity = '1';
    }
    setTimeout(() => {
      try { hideLiveSources(); } catch (_) { /* non-fatal */ }
    }, 120);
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
    reset,
    advance,
    goToStage,
    setMeta,
    setDetail,
    setMetrics,
    revealSources,
    finalize,
    revealSummary,
    pushLiveSource,
    updateLiveSource,
    markSourcesFinalized,
    screenedCount: () => scoredSourceKeys.size,
    resetLiveSources,
    hideLiveSources,
    scheduleCollapse,
    STAGE_ORDER,
    updateStage,
    markAllStagesDone,
    resetStageTracker,
  };

  if (typeof window !== 'undefined') {
    window.addEventListener('resize', scheduleCollapse);
  }
})();
