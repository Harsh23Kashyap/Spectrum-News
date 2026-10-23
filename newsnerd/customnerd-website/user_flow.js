/**
 * Search strategy configuration for DietNerd
 * This file contains the functions for handling search strategies
 * that can be used to find articles for answering user queries.
 */

const searchStrategies = window.env.USER_FLOW.searchStrategies;
const referenceSection = window.env.USER_FLOW.reference_section;
const readershipSliderState = { debounceId: null };
const READERSHIP_SLIDER_THUMB_DIAMETER = 28;
const STRATEGY_IDS_WITH_TOGGLE = new Set(['readership-min-daily', 'news-recency-days']);

function usesStrategyToggle(strategy) {
  return STRATEGY_IDS_WITH_TOGGLE.has(String(strategy?.id || '').trim());
}

function ensureReadershipSliderStyles() {
  const styleId = 'newsnerd-readership-slider-style';
  if (document.getElementById(styleId)) return;

  const styleEl = document.createElement('style');
  styleEl.id = styleId;
  styleEl.textContent = `
.readership-dual-slider {
  position: relative;
  width: 100%;
  height: ${READERSHIP_SLIDER_THUMB_DIAMETER}px;
}
.readership-dual-slider-track {
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  transform: translateY(-50%);
  height: 6px;
  border: 1px solid rgba(120, 126, 138, 0.65);
  border-radius: 999px;
  background: rgba(120, 126, 138, 0.55);
  z-index: 1;
}
.readership-dual-slider-fill {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  height: 6px;
  border-radius: 999px;
  background: #1a73e8;
  z-index: 2;
}
.readership-dual-range {
  -webkit-appearance: none;
  appearance: none;
  position: absolute;
  inset: 0;
  width: 100%;
  height: ${READERSHIP_SLIDER_THUMB_DIAMETER}px;
  background: transparent;
  cursor: grab;
  pointer-events: none;
  margin: 0;
  z-index: 3;
}
.readership-dual-range:focus {
  outline: none;
}
.readership-dual-range::-webkit-slider-runnable-track {
  height: 6px;
  background: transparent;
  border: none;
}
.readership-dual-range::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: ${READERSHIP_SLIDER_THUMB_DIAMETER}px;
  height: ${READERSHIP_SLIDER_THUMB_DIAMETER}px;
  border-radius: 50%;
  background: #1a73e8;
  border: 2px solid #1a73e8;
  box-shadow: 0 0 0 1px rgba(26, 115, 232, 0.15);
  margin-top: -11px;
  pointer-events: auto;
  cursor: grab;
}
.readership-dual-range::-webkit-slider-thumb:active {
  cursor: grabbing;
}
.readership-dual-range::-moz-range-track {
  height: 6px;
  background: transparent;
  border: none;
}
.readership-dual-range::-moz-range-thumb {
  width: ${READERSHIP_SLIDER_THUMB_DIAMETER}px;
  height: ${READERSHIP_SLIDER_THUMB_DIAMETER}px;
  border-radius: 50%;
  background: #1a73e8;
  border: 2px solid #1a73e8;
  box-shadow: 0 0 0 1px rgba(26, 115, 232, 0.15);
  pointer-events: auto;
  cursor: grab;
}
.readership-dual-range::-moz-range-thumb:active {
  cursor: grabbing;
}
  `;
  styleEl.textContent += `\n/* The same numbered console, now a light sheet instead of a dark-framed dialog. */
body.is-search-mode .nn-refine[aria-expanded=true],body.is-search-mode .nn-refine.is-open{background:#FFFFFF;border-color:#DFE7F3;border-radius:16px;box-shadow:0 20px 60px rgba(33,56,91,.18),0 3px 12px rgba(33,56,91,.07)}
.nn-strategy-modal{font-family:-apple-system,BlinkMacSystemFont,'SF Pro Text','Helvetica Neue',sans-serif}
.nn-modal-header{background:linear-gradient(135deg,#F8FBFF,#EDF4FD);border-bottom:1px solid #D8E5F4;color:#152A49}
.nn-modal-title,.nn-strategy-modal .nn-modal-title{font-family:-apple-system,BlinkMacSystemFont,'SF Pro Display','Helvetica Neue',sans-serif!important;font-weight:750!important;color:#152A49!important;letter-spacing:-.055em}
.nn-modal-title span{color:#2563EB!important}
.nn-modal-subtitle{color:#586D8C}
.nn-question-pill{background:#FFFFFF;border:1px solid #D4E1F2;border-radius:8px}
.nn-question-pill-label{color:#587DB0}
.nn-question-pill-text{color:#253E60}
.nn-section-rows{border-radius:10px}
.nn-segmented button,.nn-presets .nn-preset,.nn-cta,.nn-dd-trigger{font-family:inherit}
.nn-modal-footer{background:rgba(248,251,255,.96);backdrop-filter:blur(20px) saturate(160%);-webkit-backdrop-filter:blur(20px) saturate(160%)}
.nn-cta{background:#2563EB;border-radius:9px}
.nn-cta:hover:not(:disabled){background:#1D4ED8}
body.nn-refine-modal-open .nn-refine-close{background:#E7EEF8;color:#274365;border-radius:50%}
body.nn-refine-modal-open .nn-refine-close:hover{background:#D5E4F8;color:#183B6E}
\n`;
  document.head.appendChild(styleEl);
}

function resolveApiBaseUrlForUserFlow() {
  const isLocalHost = ['localhost', '127.0.0.1'].includes(window.location.hostname);
  const localDefaultApi = 'http://127.0.0.1:8000';
  const storedOverride = window.localStorage.getItem('NEWSNERD_API_URL');
  const localStoredOverride = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(
    String(storedOverride || '').trim()
  )
    ? storedOverride
    : '';
  const candidates = [
    window.NEWSNERD_RESOLVED_API_URL,
    window.NEWSNERD_API_URL,
    isLocalHost ? localStoredOverride : '',
    window.env?.RUNTIME?.API_URL,
    window.env?.FRONTEND_FLOW?.API_URL,
    window.env?.API_URL,
  ];

  for (const candidate of candidates) {
    const value = String(candidate || '').trim();
    if (value) {
      return value.replace(/\/+$/, '');
    }
  }

  return isLocalHost ? localDefaultApi : '/api';
}

const userFlowApiBaseURL = resolveApiBaseUrlForUserFlow();

function formatReadershipNumber(value) {
  // Compact M / K formatting for publisher reach. Showing "672,000" or
  // "20,000,000" is unreadable in the slider readout — "672K – 20M/day"
  // reads as instantly. Uses 1 decimal under 10M so "1.5M" still looks right.
  const n = Math.max(0, Number(value) || 0);
  if (n >= 1_000_000) {
    const m = n / 1_000_000;
    const fixed = m >= 10 ? m.toFixed(0) : m.toFixed(1).replace(/\.0$/, '');
    return `${fixed}M`;
  }
  if (n >= 1_000) {
    const k = n / 1_000;
    const fixed = k >= 100 ? k.toFixed(0) : k.toFixed(1).replace(/\.0$/, '');
    return `${fixed}K`;
  }
  return String(Math.round(n));
}

function formatReadershipTick(value) {
  const normalized = Math.max(0, Number(value) || 0);
  if (normalized >= 1000000) {
    const millions = normalized / 1000000;
    return `${Number.isInteger(millions) ? millions.toFixed(0) : millions.toFixed(1)}M`;
  }
  if (normalized >= 1000) {
    const thousands = normalized / 1000;
    return `${Number.isInteger(thousands) ? thousands.toFixed(0) : thousands.toFixed(1)}K`;
  }
  return `${Math.round(normalized)}`;
}

function getReadershipBreakpoints(ticks, minValue, maxValue) {
  const min = Math.max(0, Number(minValue) || 0);
  const max = Math.max(min + 1, Number(maxValue) || 20000000);
  const provided = Array.isArray(ticks) ? ticks : [];
  const normalized = provided
    .map((tick) => Math.max(min, Math.min(max, Number(tick) || 0)))
    .filter((tick, idx, arr) => arr.indexOf(tick) === idx)
    .sort((a, b) => a - b);

  if (!normalized.length) {
    return [min, max];
  }
  if (normalized[0] !== min) normalized.unshift(min);
  if (normalized[normalized.length - 1] !== max) normalized.push(max);
  return normalized;
}

function getReadershipSliderScale(ticks, minValue, maxValue) {
  const breakpoints = getReadershipBreakpoints(ticks, minValue, maxValue);
  const segments = Math.max(1, breakpoints.length - 1);
  return segments * 1000;
}

function snapReadershipSliderPosition(position, minValue, maxValue, ticks, snapWindow = null) {
  const scale = getReadershipSliderScale(ticks, minValue, maxValue);
  const clamped = Math.max(0, Math.min(scale, Number(position) || 0));
  const breakpoints = getReadershipBreakpoints(ticks, minValue, maxValue);
  const tickPositions = breakpoints.map((tick) => readershipToSliderPosition(tick, minValue, maxValue, ticks));
  const windowSize = Number.isFinite(Number(snapWindow))
    ? Math.max(0, Math.round(Number(snapWindow)))
    : Math.max(18, Math.round(scale * 0.006));

  let nearest = clamped;
  let nearestDistance = windowSize + 1;
  tickPositions.forEach((tickPos) => {
    const distance = Math.abs(clamped - tickPos);
    if (distance <= windowSize && distance < nearestDistance) {
      nearest = tickPos;
      nearestDistance = distance;
    }
  });

  return nearest;
}

function sliderPositionToReadership(position, minValue, maxValue, ticks) {
  const breakpoints = getReadershipBreakpoints(ticks, minValue, maxValue);
  const segments = breakpoints.length - 1;
  if (segments <= 0) return Math.round(breakpoints[0] || 0);

  const scale = getReadershipSliderScale(ticks, minValue, maxValue);
  const clampedPosition = Math.max(0, Math.min(scale, Number(position) || 0));
  const segmentWidth = scale / segments;
  const segmentIndex = Math.min(segments - 1, Math.floor(clampedPosition / segmentWidth));
  const segmentStartPos = segmentIndex * segmentWidth;
  const t = Math.max(0, Math.min(1, (clampedPosition - segmentStartPos) / segmentWidth));
  const startValue = breakpoints[segmentIndex];
  const endValue = breakpoints[segmentIndex + 1];
  return Math.round(startValue + (endValue - startValue) * t);
}

function readershipToSliderPosition(value, minValue, maxValue, ticks) {
  const breakpoints = getReadershipBreakpoints(ticks, minValue, maxValue);
  const segments = breakpoints.length - 1;
  if (segments <= 0) return 0;

  const scale = getReadershipSliderScale(ticks, minValue, maxValue);
  const min = breakpoints[0];
  const max = breakpoints[breakpoints.length - 1];
  const target = Math.max(min, Math.min(max, Number(value) || 0));
  const segmentWidth = scale / segments;

  for (let i = 0; i < segments; i += 1) {
    const startValue = breakpoints[i];
    const endValue = breakpoints[i + 1];
    if (target >= startValue && target <= endValue) {
      const span = Math.max(1, endValue - startValue);
      const t = (target - startValue) / span;
      return Math.max(0, Math.min(scale, Math.round(i * segmentWidth + t * segmentWidth)));
    }
  }

  return scale;
}

function getRangeStrategyById(strategyId) {
  return searchStrategies.find((strategy) => strategy.id === strategyId);
}

function getReadershipStrategy() {
  return getRangeStrategyById('readership-min-daily');
}

function getCurrentRangeSelection(strategyId) {
  const strategy = getRangeStrategyById(strategyId);
  if (!strategy) {
    return { min: 0, max: 20000000 };
  }
  const min = Math.max(0, Number(strategy.min) || 0);
  const max = Math.max(min + 1, Number(strategy.max) || 20000000);
  const defaultMin = Number.isFinite(Number(strategy.defaultValue))
    ? Math.max(min, Math.min(max, Math.round(Number(strategy.defaultValue))))
    : min;
  const defaultMax = Number.isFinite(Number(strategy.defaultMaxValue))
    ? Math.max(defaultMin, Math.min(max, Math.round(Number(strategy.defaultMaxValue))))
    : max;
  const checkbox = document.getElementById(strategy.id);
  if (checkbox && !checkbox.checked) {
    return { min: defaultMin, max: defaultMax };
  }
  const minRangeEl = document.getElementById(`${strategy.id}-range-min`);
  const maxRangeEl = document.getElementById(`${strategy.id}-range-max`);
  const minFromDataset = Number(minRangeEl?.dataset?.actualValue || '');
  const maxFromDataset = Number(maxRangeEl?.dataset?.actualValue || '');
  const currentMin = Number.isFinite(minFromDataset)
    ? Math.max(min, Math.round(minFromDataset))
    : defaultMin;
  const currentMax = Number.isFinite(maxFromDataset)
    ? Math.min(max, Math.round(maxFromDataset))
    : defaultMax;
  return {
    min: currentMin,
    max: Math.max(currentMin, currentMax),
  };
}

function getCurrentReadershipRange() {
  return getCurrentRangeSelection('readership-min-daily');
}

function getCurrentSourceLanguageSelection() {
  const sourceStrategy = searchStrategies.find((strategy) => strategy.id === 'source-language');
  const sourceCheckbox = document.getElementById('source-language');
  const fallbackDefault = Array.isArray(sourceStrategy?.defaultValue) && sourceStrategy.defaultValue.length > 0
    ? sourceStrategy.defaultValue
    : ['english'];
  if (sourceCheckbox && !sourceCheckbox.checked) {
    return fallbackDefault;
  }
  const checkedOptions = document.querySelectorAll('#source-language-select-container input[name="source-language-choices"]:checked');
  const selected = Array.from(checkedOptions).map((option) => String(option.value || '').trim().toLowerCase()).filter(Boolean);
  return selected.length > 0 ? selected : fallbackDefault;
}

function getCurrentFactualitySelection() {
  const factualityStrategy = searchStrategies.find((strategy) => strategy.id === 'factuality');
  const factualityCheckbox = document.getElementById('factuality');
  if (factualityCheckbox && !factualityCheckbox.checked) {
    return String(factualityStrategy?.defaultValue || 'high_or_very_high');
  }
  const factualitySelect = document.getElementById('factuality-select');
  return String(factualitySelect?.value || factualityStrategy?.defaultValue || 'high_or_very_high');
}

async function refreshReadershipMatchedSourceCount() {
  const strategiesToUpdate = ['readership-min-daily']
    .map((strategyId) => getRangeStrategyById(strategyId))
    .filter(Boolean);
  if (strategiesToUpdate.length === 0) return;

  // Helper that updates the human-readable "Estimated publishers: N" line.
  const writeCount = (strategy, message) => {
    const textEl = document.getElementById(`${strategy.id}-matched-text`);
    if (textEl) {
      textEl.textContent = message;
      return;
    }
    const countEl = document.getElementById(`${strategy.id}-matched-count`);
    if (countEl) countEl.textContent = message;
  };

  const formatEstimated = (count) => {
    const n = Number(count) || 0;
    const formatted = new Intl.NumberFormat('en-US').format(n);
    if (n === 0) return 'No publishers matched';
    if (n === 1) return '1 publisher estimated';
    return `${formatted} publishers estimated`;
  };

  if (!userFlowApiBaseURL) {
    strategiesToUpdate.forEach((strategy) => writeCount(strategy, 'Calculating…'));
    return;
  }

  const sourceLanguages = getCurrentSourceLanguageSelection();
  const factuality = getCurrentFactualitySelection();
  const readershipRange = getCurrentReadershipRange();

  const params = new URLSearchParams();
  params.set('source_languages', JSON.stringify(sourceLanguages));
  params.set('factuality', factuality);
  params.set('readership_min_daily', String(readershipRange.min));
  params.set('readership_max_daily', String(readershipRange.max));

  try {
    const response = await fetch(`${userFlowApiBaseURL}/source_match_count?${params.toString()}`, {
      method: 'GET',
      mode: 'cors'
    });
    if (!response.ok) throw new Error(`status ${response.status}`);
    const payload = await response.json();
    const count = Number(payload?.count || 0);
    strategiesToUpdate.forEach((strategy) => {
      writeCount(strategy, formatEstimated(count));
    });
  } catch (error) {
    console.error('Failed to fetch readership source count:', error);
    strategiesToUpdate.forEach((strategy) => {
      writeCount(strategy, 'Publishers unavailable');
    });
  }
}

function scheduleReadershipMatchedSourceCountRefresh(delayMs = 120) {
  if (readershipSliderState.debounceId) {
    window.clearTimeout(readershipSliderState.debounceId);
  }
  readershipSliderState.debounceId = window.setTimeout(() => {
    refreshReadershipMatchedSourceCount();
  }, delayMs);
}

function setupReadershipSlider(strategy) {
  if (!strategy || !['readership-min-daily', 'news-recency-days'].includes(strategy.id)) return;
  ensureReadershipSliderStyles();

  const minRangeEl = document.getElementById(`${strategy.id}-range-min`);
  const maxRangeEl = document.getElementById(`${strategy.id}-range-max`);
  const fillEl = document.getElementById(`${strategy.id}-fill`);
  const shellEl = document.getElementById(`${strategy.id}-slider-shell`);
  const valueEl = document.getElementById(`${strategy.id}-value`);
  if (!minRangeEl || !maxRangeEl || !fillEl || !valueEl || !shellEl) return;

  const min = Math.max(0, Number(strategy.min) || 0);
  const max = Math.max(min + 1, Number(strategy.max) || 20000000);
  const defaultMinValue = Number.isFinite(Number(strategy.defaultValue))
    ? Math.max(min, Math.min(max, Math.round(Number(strategy.defaultValue))))
    : min;
  const defaultMaxValue = Number.isFinite(Number(strategy.defaultMaxValue))
    ? Math.max(defaultMinValue, Math.min(max, Math.round(Number(strategy.defaultMaxValue))))
    : max;
  const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
    ? strategy.ticks
    : [0, 50000, 100000, 250000, 500000, 1000000, 2000000, 5000000, 10000000, 20000000];
  const sliderScale = getReadershipSliderScale(ticks, min, max);
  const isReadershipStrategy = strategy.id === 'readership-min-daily';
  const noUpperLimitCheckbox = isReadershipStrategy
    ? document.getElementById(`${strategy.id}-no-upper-limit`)
    : null;

  const formatValueLabel = (actualMinValue, actualMaxValue) => {
    if (strategy.id === 'news-recency-days') {
      return `Recency range: Last ${formatReadershipNumber(actualMinValue)}–${formatReadershipNumber(actualMaxValue)} days`;
    }
    if (noUpperLimitCheckbox?.checked) {
      return `Readership range: ${formatReadershipNumber(actualMinValue)}+/day`;
    }
    return `Readership range: ${formatReadershipNumber(actualMinValue)} - ${formatReadershipNumber(actualMaxValue)}/day`;
  };

  const applyCurrentRange = () => {
    const maxPosition = Math.max(1, Number(maxRangeEl.max) || sliderScale);
    let currentMinPosition = Math.max(0, Math.min(maxPosition, Number(minRangeEl.value) || 0));
    let currentMaxPosition = Math.max(0, Math.min(maxPosition, Number(maxRangeEl.value) || 0));

    if (currentMinPosition > currentMaxPosition) {
      currentMinPosition = currentMaxPosition;
      minRangeEl.value = String(currentMinPosition);
    }
    if (currentMaxPosition < currentMinPosition) {
      currentMaxPosition = currentMinPosition;
      maxRangeEl.value = String(currentMaxPosition);
    }
    if (noUpperLimitCheckbox?.checked) {
      currentMaxPosition = maxPosition;
      maxRangeEl.value = String(maxPosition);
    }

    const leftPercent = (currentMinPosition / maxPosition) * 100;
    const rightPercent = (currentMaxPosition / maxPosition) * 100;
    fillEl.style.left = `${leftPercent}%`;
    fillEl.style.width = `${Math.max(0, rightPercent - leftPercent)}%`;

    const actualMinValue = sliderPositionToReadership(currentMinPosition, min, max, ticks);
    const actualMaxValue = sliderPositionToReadership(currentMaxPosition, min, max, ticks);
    minRangeEl.dataset.actualValue = String(actualMinValue);
    maxRangeEl.dataset.actualValue = String(actualMaxValue);
    valueEl.textContent = formatValueLabel(actualMinValue, actualMaxValue);
    // Update the "Current" line under the row label as the audience slider moves.
    if (strategy.id === 'readership-min-daily') {
      const pill = document.getElementById(`${strategy.id}-status`);
      if (pill) {
        const minLabel = formatReadershipNumber(actualMinValue);
        const maxLabel = formatReadershipNumber(actualMaxValue);
        pill.textContent = `${minLabel} – ${maxLabel} /day`;
      }
    }
    // Mirror into the summary chip (compact form).
    const summaryEl = document.getElementById(`${strategy.id}-summary`);
    if (summaryEl) {
      if (strategy.id === 'news-recency-days') {
        summaryEl.textContent = `Last ${formatReadershipNumber(actualMinValue)}–${formatReadershipNumber(actualMaxValue)} days`;
      } else if (noUpperLimitCheckbox?.checked) {
        summaryEl.textContent = `${formatReadershipNumber(actualMinValue)}+/day`;
      } else {
        summaryEl.textContent = `${formatReadershipNumber(actualMinValue)}–${formatReadershipNumber(actualMaxValue)}/day`;
      }
    }
  };

  if (!shellEl.dataset.initialized) {
    shellEl.dataset.initialized = 'true';
    minRangeEl.min = '0';
    minRangeEl.max = String(sliderScale);
    minRangeEl.step = '1';
    minRangeEl.value = String(readershipToSliderPosition(defaultMinValue, min, max, ticks));
    maxRangeEl.min = '0';
    maxRangeEl.max = String(sliderScale);
    maxRangeEl.step = '1';
    maxRangeEl.value = String(readershipToSliderPosition(defaultMaxValue, min, max, ticks));
    if (noUpperLimitCheckbox) {
      noUpperLimitCheckbox.checked = false;
    }
    applyCurrentRange();
    // The preset rail is a real range preview, not a Custom-only decoration.
    shellEl.addEventListener('nn-audience-preset', applyCurrentRange);

    minRangeEl.addEventListener('input', () => {
      const hardCap = Number(maxRangeEl.value || sliderScale);
      const rawPosition = Math.min(hardCap, Number(minRangeEl.value || 0));
      const snappedPosition = snapReadershipSliderPosition(rawPosition, min, max, ticks);
      if (snappedPosition !== rawPosition) {
        minRangeEl.value = String(snappedPosition);
      }
      minRangeEl.value = String(Math.min(Number(maxRangeEl.value || sliderScale), Number(minRangeEl.value || 0)));
      applyCurrentRange();
      if (isReadershipStrategy) {
        scheduleReadershipMatchedSourceCountRefresh(80);
      }
    });

    maxRangeEl.addEventListener('input', () => {
      const hardFloor = Number(minRangeEl.value || 0);
      const rawPosition = Math.max(hardFloor, Number(maxRangeEl.value || sliderScale));
      const snappedPosition = snapReadershipSliderPosition(rawPosition, min, max, ticks);
      if (snappedPosition !== rawPosition) {
        maxRangeEl.value = String(snappedPosition);
      }
      maxRangeEl.value = String(Math.max(Number(minRangeEl.value || 0), Number(maxRangeEl.value || sliderScale)));
      applyCurrentRange();
      if (isReadershipStrategy) {
        scheduleReadershipMatchedSourceCountRefresh(80);
      }
    });

    minRangeEl.addEventListener('change', () => {
      const rawPosition = Math.min(Number(maxRangeEl.value || sliderScale), Number(minRangeEl.value || 0));
      const strongerSnapWindow = Math.max(28, Math.round(sliderScale * 0.01));
      const snappedPosition = snapReadershipSliderPosition(rawPosition, min, max, ticks, strongerSnapWindow);
      if (snappedPosition !== rawPosition) {
        minRangeEl.value = String(snappedPosition);
      }
      minRangeEl.value = String(Math.min(Number(maxRangeEl.value || sliderScale), Number(minRangeEl.value || 0)));
      applyCurrentRange();
      if (isReadershipStrategy) {
        scheduleReadershipMatchedSourceCountRefresh(0);
      }
    });

    maxRangeEl.addEventListener('change', () => {
      const rawPosition = Math.max(Number(minRangeEl.value || 0), Number(maxRangeEl.value || sliderScale));
      const strongerSnapWindow = Math.max(28, Math.round(sliderScale * 0.01));
      const snappedPosition = snapReadershipSliderPosition(rawPosition, min, max, ticks, strongerSnapWindow);
      if (snappedPosition !== rawPosition) {
        maxRangeEl.value = String(snappedPosition);
      }
      maxRangeEl.value = String(Math.max(Number(minRangeEl.value || 0), Number(maxRangeEl.value || sliderScale)));
      applyCurrentRange();
      if (isReadershipStrategy) {
        scheduleReadershipMatchedSourceCountRefresh(0);
      }
    });

    // Floating value bubbles — appear only while the user is dragging a thumb.
    const floatMin = document.getElementById(`${strategy.id}-float-min`);
    const floatMax = document.getElementById(`${strategy.id}-float-max`);
    const setFloatPosition = (floatEl, positionValue) => {
      if (!floatEl) return;
      const maxPos = Number(maxRangeEl.max) || sliderScale;
      const pct = Math.max(0, Math.min(100, (Number(positionValue) / maxPos) * 100));
      floatEl.style.left = `${pct}%`;
    };
    const refreshFloat = (which) => {
      if (!floatMin || !floatMax) return;
      if (which === 'min') {
        setFloatPosition(floatMin, minRangeEl.value);
        floatMin.textContent = formatReadershipNumber(sliderPositionToReadership(Number(minRangeEl.value) || 0, min, max, ticks));
      } else {
        setFloatPosition(floatMax, maxRangeEl.value);
        floatMax.textContent = formatReadershipNumber(sliderPositionToReadership(Number(maxRangeEl.value) || 0, min, max, ticks));
      }
    };
    const showFloat = (which) => {
      if (which === 'min' && floatMin) floatMin.classList.add('is-visible');
      if (which === 'max' && floatMax) floatMax.classList.add('is-visible');
      refreshFloat(which);
    };
    const hideFloat = (which) => {
      if (which === 'min' && floatMin) floatMin.classList.remove('is-visible');
      if (which === 'max' && floatMax) floatMax.classList.remove('is-visible');
    };
    const endDrag = () => {
      hideFloat('min');
      hideFloat('max');
    };
    if (floatMin && floatMax) {
      // Initialize positions once, then never show unless dragging.
      refreshFloat('min'); refreshFloat('max');
      minRangeEl.addEventListener('pointerdown', (e) => { try { minRangeEl.setPointerCapture(e.pointerId); } catch (_) {} showFloat('min'); });
      maxRangeEl.addEventListener('pointerdown', (e) => { try { maxRangeEl.setPointerCapture(e.pointerId); } catch (_) {} showFloat('max'); });
      minRangeEl.addEventListener('pointerup', endDrag);
      minRangeEl.addEventListener('pointercancel', endDrag);
      maxRangeEl.addEventListener('pointerup', endDrag);
      maxRangeEl.addEventListener('pointercancel', endDrag);
      minRangeEl.addEventListener('blur', endDrag);
      maxRangeEl.addEventListener('blur', endDrag);
      // Update bubble position on every input move.
      minRangeEl.addEventListener('input', () => refreshFloat('min'));
      maxRangeEl.addEventListener('input', () => refreshFloat('max'));
    }

    minRangeEl.addEventListener('pointerdown', () => {
      minRangeEl.style.zIndex = '5';
      maxRangeEl.style.zIndex = '4';
    });
    maxRangeEl.addEventListener('pointerdown', () => {
      maxRangeEl.style.zIndex = '5';
      minRangeEl.style.zIndex = '4';
    });

    if (noUpperLimitCheckbox) {
      noUpperLimitCheckbox.addEventListener('change', () => {
        const lockedToMax = Boolean(noUpperLimitCheckbox.checked);
        maxRangeEl.disabled = lockedToMax;
        maxRangeEl.style.cursor = lockedToMax ? 'not-allowed' : 'grab';
        if (lockedToMax) {
          maxRangeEl.value = String(sliderScale);
        }
        applyCurrentRange();
        scheduleReadershipMatchedSourceCountRefresh(0);
      });
    }

    const sourceContainer = document.getElementById('source-language-select-container');
    if (sourceContainer && !sourceContainer.dataset.readershipLinked) {
      sourceContainer.dataset.readershipLinked = 'true';
      sourceContainer.addEventListener('change', () => scheduleReadershipMatchedSourceCountRefresh());
    }

    const factualitySelect = document.getElementById('factuality-select');
    if (factualitySelect && !factualitySelect.dataset.readershipLinked) {
      factualitySelect.dataset.readershipLinked = 'true';
      factualitySelect.addEventListener('change', () => scheduleReadershipMatchedSourceCountRefresh());
    }

    const sourceCheckbox = document.getElementById('source-language');
    if (sourceCheckbox && !sourceCheckbox.dataset.readershipLinked) {
      sourceCheckbox.dataset.readershipLinked = 'true';
      sourceCheckbox.addEventListener('change', () => scheduleReadershipMatchedSourceCountRefresh());
    }

    const factualityCheckbox = document.getElementById('factuality');
    if (factualityCheckbox && !factualityCheckbox.dataset.readershipLinked) {
      factualityCheckbox.dataset.readershipLinked = 'true';
      factualityCheckbox.addEventListener('change', () => scheduleReadershipMatchedSourceCountRefresh());
    }
  } else {
    applyCurrentRange();
  }

  if (isReadershipStrategy) {
    scheduleReadershipMatchedSourceCountRefresh(0);
  }
}

function normalizeLanguageValue(value) {
  const normalized = String(value || '').trim().toLowerCase();
  if (['es', 'spanish', 'espanol', 'castellano'].includes(normalized)) return 'spanish';
  if (['fr', 'french', 'francais'].includes(normalized)) return 'french';
  if (['de', 'german', 'deutsch'].includes(normalized)) return 'german';
  if (['nl', 'dutch', 'nederlands'].includes(normalized)) return 'dutch';
  if (['pt', 'portuguese', 'portugues', 'brasil'].includes(normalized)) return 'portuguese';
  if (['uk', 'ua', 'ukrainian', 'ukrainska'].includes(normalized)) return 'ukrainian';
  if (['ru', 'russian', 'russkiy'].includes(normalized)) return 'russian';
  if (['ro', 'romanian', 'romana'].includes(normalized)) return 'romanian';
  if (['it', 'italian', 'italiano'].includes(normalized)) return 'italian';
  if (['tr', 'turkish', 'turkce'].includes(normalized)) return 'turkish';
  return 'english';
}

function normalizePresentationLanguageValue(value) {
  const normalized = String(value || '').trim().toLowerCase();
  if (!normalized || normalized === 'default') return 'default';
  return normalizeLanguageValue(normalized);
}

function getPresentationLanguageChoices() {
  const allLanguages = ['english', 'spanish', 'french', 'german', 'dutch', 'portuguese', 'ukrainian', 'russian', 'romanian', 'italian', 'turkish'];
  return ['default', ...allLanguages.filter((language) => language !== 'english')];
}

function buildPresentationLabelMap() {
  const presentationStrategy = searchStrategies.find((s) => s.id === 'presentation-language');
  const map = new Map();
  const options = Array.isArray(presentationStrategy?.options) ? presentationStrategy.options : [];
  options.forEach((option) => {
    if (typeof option === 'string') {
      if (option === 'default') {
        map.set(option, 'Default (English)');
      } else {
        map.set(option, option.charAt(0).toUpperCase() + option.slice(1));
      }
      return;
    }
    const value = String(option?.value || '').trim();
    const label = String(option?.label || value).trim();
    if (value) map.set(value, label || value);
  });
  if (!map.size) {
    map.set('default', 'Default (English)');
    map.set('english', 'English');
    map.set('spanish', 'Spanish');
    map.set('french', 'French');
    map.set('german', 'German');
    map.set('dutch', 'Dutch');
    map.set('portuguese', 'Portuguese');
    map.set('ukrainian', 'Ukrainian');
    map.set('russian', 'Russian');
    map.set('romanian', 'Romanian');
    map.set('italian', 'Italian');
    map.set('turkish', 'Turkish');
  }
  return map;
}

function refreshPresentationLanguageChoices() {
  const presentationSelect = document.getElementById('presentation-language-select');
  if (!presentationSelect) return;

  const presentationStrategy = searchStrategies.find((s) => s.id === 'presentation-language');
  const allowedChoices = getPresentationLanguageChoices();
  const labelMap = buildPresentationLabelMap();
  const currentValue = normalizePresentationLanguageValue(presentationSelect.value);
  const configuredDefault = normalizePresentationLanguageValue(presentationStrategy?.defaultValue || 'default');

  presentationSelect.innerHTML = allowedChoices.map((value) => {
    const label = labelMap.get(value) || (value.charAt(0).toUpperCase() + value.slice(1));
    return `<option value="${value}">${label}</option>`;
  }).join('');

  if (allowedChoices.includes(currentValue)) {
    presentationSelect.value = currentValue;
    return;
  }

  if (allowedChoices.includes(configuredDefault)) {
    presentationSelect.value = configuredDefault;
    return;
  }

  presentationSelect.value = allowedChoices[0];
}

// Strategy UI icons (inline SVG) — only essentials.
const STRATEGY_ICONS = {
  // Settings/info glyph used in the modal header only.
  _settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  // Info glyph used in tooltips.
  _info: '<circle cx="12" cy="12" r="10"/><path d="M12 8v0M12 11v6"/>',
};

// Helpers to humanize slider values for summaries.
function audienceBadgeFor(value) {
  const v = Math.max(0, Number(value) || 0);
  if (v <= 50000) return 'Small';
  if (v <= 250000) return 'Regional';
  if (v <= 1000000) return 'National';
  return 'Global';
}

function recencyLabelFor(days) {
  const d = Math.max(0, Math.round(Number(days) || 0));
  if (d <= 0) return 'Today';
  if (d <= 7) return 'Week';
  if (d <= 30) return 'Month';
  return `Custom (${d}d)`;
}

// Scoped CSS for the strategy modal. Injected once per page.
function injectStrategyStyles() {
  if (document.getElementById('nn-strategy-styles')) return;
  const styleEl = document.createElement('style');
  styleEl.id = 'nn-strategy-styles';
  styleEl.textContent = `
:root {
  --radius-sm: 10px;
  --shadow-1: 0 2px 8px rgba(15, 23, 42, 0.06);
}
.nn-strategy-modal {
  --nn-divider: #ECEEF3;
  --nn-text: #111827;
  --nn-text-muted: #6B7280;
  --nn-text-faint: #94A3B8;
  --nn-accent: #2563EB;
  --nn-accent-hover: #1D4ED8;
  --nn-section-grey: #F8F9FC;
  --nn-input-bg: #FFFFFF;
  --nn-card-bg: rgba(255, 255, 255, 0.85);

  /* Audience semantic colors */
  --aud-local:    #64748B;
  --aud-regional: #2563EB;
  --aud-national: #2563EB;
  --aud-global:   #2563EB;
  --aud-custom:   #64748B;

  /* Freshness semantic colors */
  --fr-today:  #2563EB;
  --fr-week:   #2563EB;
  --fr-month:  #2563EB;
  --fr-custom: #64748B;

  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Inter', 'Segoe UI', system-ui, sans-serif;
  /* Apple Settings layout: wide, calm, breathing.
     IMPORTANT: the modal is appended inline to .nn-refine-body (max-width: 720px),
     so cap the width by the *parent's* available space — never overflow it. */
  width: 100%;
  max-width: 1120px;
  margin: 32px auto 24px;
  padding: 0 28px;
  background: transparent;
  color: var(--nn-text);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}
.nn-strategy-modal * { box-sizing: border-box; }
.nn-strategy-modal { background: #FFFFFF; }

/* Header: minimal — no card chrome, just a single subtle line. */
.nn-modal-header {
  display: flex; align-items: center; gap: 14px;
  padding: 24px 0 16px;
  border-bottom: 1px solid var(--nn-divider);
}
.nn-modal-header-icon {
  width: 36px; height: 36px; border-radius: var(--radius-sm);
  display: flex; align-items: center; justify-content: center;
  background: var(--nn-section-grey); color: var(--nn-text);
  flex-shrink: 0;
}
.nn-modal-header-icon svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; }
.nn-modal-title { font-size: 18px; font-weight: 700; letter-spacing: -0.01em; color: var(--nn-text); }
.nn-modal-subtitle { font-size: 13px; color: var(--nn-text-muted); margin-top: 2px; }
.nn-question-pill {
  margin-left: auto;
  max-width: 52%;
  padding: 10px 16px;
  background: var(--nn-section-grey);
  border-radius: var(--radius-sm);
  display: flex; flex-direction: column; gap: 2px;
  min-width: 0;
}
.nn-question-pill-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--nn-text-faint);
}
.nn-question-pill-text {
  font-size: 13px;
  font-weight: 500;
  color: var(--nn-text);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}

/* Body — Apple Settings style: sections separated, Content & Discovery in 2 cols. */
.nn-modal-body { padding: 0; }
.nn-section + .nn-section { margin-top: 56px; }

/* Section title — short muted separator (Apple Settings style). */
.nn-section-label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--nn-text-faint);
  margin: 0 0 24px;
  padding: 0 0 14px;
  display: flex;
  align-items: center;
  gap: 14px;
  width: max-content;
  max-width: 100%;
  /* Short divider (Apple Settings) — stops shortly after the label. */
  border-bottom: 1px solid var(--nn-divider);
}
.nn-section-label::before {
  content: "";
  width: 3px;
  height: 12px;
  border-radius: 2px;
  background: var(--nn-accent);
  flex-shrink: 0;
  opacity: 0.55;
}

/* Section rows: 2-column grid for Content & Discovery; Response spans full width. */
.nn-section-rows {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  align-items: start;
}
.nn-section[data-section="response"] .nn-section-rows {
  grid-template-columns: 1fr;
}
@media (max-width: 900px) {
  .nn-section-rows { grid-template-columns: 1fr; gap: 16px; }
}

/* Row: each filter is a card-like box (Apple Settings style). */
.nn-row {
  padding: 32px;
  border: 1px solid var(--nn-divider);
  border-radius: 16px;
  background: var(--nn-input-bg);
  opacity: 1;
  pointer-events: auto;
  display: flex;
  flex-direction: column;
  gap: 22px;
  min-width: 0;
  transition: border-color 160ms ease, box-shadow 160ms ease;
}
.nn-row:hover {
  border-color: #E2E6EE;
}
.nn-row-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.nn-row-title {
  display: inline-flex; align-items: center; gap: 10px;
  min-width: 0;
  flex: 1 1 auto;
}
.nn-row-icon { color: var(--nn-text-muted); display: inline-flex; align-items: center; flex-shrink: 0; }
.nn-row-icon svg { width: 16px; height: 16px; stroke-width: 1.75; fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; }
.nn-row-label {
  font-size: 16px;
  font-weight: 600;
  color: var(--nn-text);
  letter-spacing: -0.01em;
}
.nn-row-label--strong {
  font-weight: 600;
}
.nn-row-helper {
  margin: 0;
  font-size: 13px;
  color: var(--nn-text-muted);
  line-height: 1.55;
  font-weight: 400;
}
.nn-row-body { margin-top: 0; width: 100%; min-width: 0; }
.nn-row-body > * { max-width: 100%; }
.nn-row-body .nn-segmented,
.nn-row-body .nn-dd,
.nn-row-body .nn-range-wrap,
.nn-row-body .nn-toggle-wrap {
  max-width: 100%;
  width: 100%;
}

/* Title block: stack label + helper on the left, toggle on the right. */
.nn-row-title-block {
  display: flex; flex-direction: column;
  gap: 8px;
  min-width: 0;
  flex: 1 1 auto;
}
.nn-row-toggle {
  display: flex; align-items: center;
  flex-shrink: 0;
  margin-left: auto;
}

/* "Current: Label" line — small secondary text under the row label (Apple Settings). */
.nn-row-current {
  margin: 0;
  display: flex;
  align-items: baseline;
  gap: 6px;
  font-size: 12.5px;
  color: var(--nn-text-muted);
  line-height: 1.4;
}
.nn-row-current-label {
  color: var(--nn-text-faint);
  font-weight: 500;
  letter-spacing: 0.02em;
}
.nn-row-current-value {
  color: var(--nn-text);
  font-weight: 600;
  letter-spacing: -0.005em;
}

/* Legacy pill classes — hidden after refactor. */
.nn-row-status { display: none !important; }

/* Legacy card/title/summary classes — hidden, kept for stale references. */
.nn-card { background: transparent; border: none; padding: 0; }
.nn-card-icon, .nn-card-summary, .nn-card-title, .nn-hero-card { display: none !important; }

.nn-tooltip-wrap { position: relative; display: inline-flex; }
.nn-tooltip-btn {
  width: 14px; height: 14px; border-radius: 50%;
  border: none; background: transparent; color: var(--nn-text-faint);
  cursor: help; padding: 0;
  display: none;
}
.nn-tooltip-pop {
  position: absolute; top: calc(100% + 10px); left: 0; transform: translateY(0);
  width: max-content; max-width: 280px;
  padding: 8px 12px; font-size: 12px; line-height: 1.5;
  color: #FFFFFF; background: #0F172A;
  border-radius: 8px;
  opacity: 0; pointer-events: none;
  transition: opacity 160ms ease, transform 160ms ease;
  z-index: 50; box-shadow: 0 8px 24px rgba(0,0,0,0.18);
  font-weight: 500;
}
.nn-tooltip-pop::before {
  content: ""; position: absolute; bottom: 100%; left: 18px;
  border: 5px solid transparent; border-bottom-color: #0F172A;
}
.nn-tooltip-wrap:hover .nn-tooltip-pop,
.nn-tooltip-wrap:focus-within .nn-tooltip-pop,
.nn-row-title:hover .nn-tooltip-pop--inline,
.nn-row-title:focus-within .nn-tooltip-pop--inline {
  opacity: 1; transform: translateY(2px);
}
.nn-row-title:focus { outline: none; }

/* Toggle switch — modern macOS Sonoma style: slightly thinner, soft track, white handle. */
.nn-toggle { position: relative; display: inline-block; width: 34px; height: 20px; flex-shrink: 0; margin-top: 4px; }
.nn-toggle input { opacity: 0; width: 0; height: 0; position: absolute; }
.nn-toggle-slider {
  position: absolute; cursor: pointer; inset: 0;
  background-color: #E5E7EB;
  border-radius: 100px;
  transition: 200ms ease;
}
.nn-toggle-slider::before {
  content: ""; position: absolute;
  width: 16px; height: 16px; left: 2px; top: 2px;
  background: #FFFFFF; border-radius: 50%;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.10), 0 2px 6px rgba(0, 0, 0, 0.06);
  transition: 200ms cubic-bezier(0.4, 0, 0.2, 1);
}
.nn-toggle input:checked + .nn-toggle-slider { background-color: var(--nn-accent); }
.nn-toggle:hover input:checked + .nn-toggle-slider { background-color: var(--nn-accent-hover); }
.nn-toggle input:checked + .nn-toggle-slider::before { transform: translateX(14px); }

/* Segmented control — three layers (background → segments → selected).
   Sized to fit content with a sensible minimum, wrapping when needed so
   long labels (e.g. Audience Size: Local/Regional/National/Global/Custom)
   never get squished into an unreadable single row. */
.nn-segmented {
  position: relative;
  display: flex; flex-wrap: wrap; gap: 6px;
  padding: 4px;
  background: transparent;
  border: none;
  border-radius: 12px;
  width: 100%;
}
.nn-segmented button {
  position: relative;
  flex: 1 1 auto;
  min-width: 88px;
  border: 1px solid var(--nn-divider);
  background: #FFFFFF;
  padding: 0 14px;
  height: 40px;
  font: inherit; font-size: 13.5px; font-weight: 500;
  color: var(--nn-text-muted);
  border-radius: 10px;
  cursor: pointer;
  transition: 160ms ease;
  white-space: nowrap;
  text-align: center;
  display: inline-flex; align-items: center; justify-content: center; gap: 0;
}
.nn-segmented button:hover {
  color: var(--nn-text);
  border-color: rgba(15, 23, 42, 0.18);
}
.nn-segmented button.is-selected {
  background: #FFFFFF;
  color: var(--nn-text);
  font-weight: 600;
  border-color: var(--nn-divider);
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.06),
    0 2px 6px rgba(15, 23, 42, 0.04);
}
/* Filled indicator on the selected segment only (○ Selected ●) */
.nn-segmented button::before {
  content: "";
  display: inline-block;
  width: 6px; height: 6px;
  margin-right: 8px;
  border-radius: 50%;
  border: 1.5px solid currentColor;
  background: transparent;
  flex-shrink: 0;
  opacity: 0.55;
  transition: 160ms ease;
}
.nn-segmented button.is-selected::before {
  background: currentColor;
  opacity: 1;
}

/* Language chips (legacy) — hidden after refactor */
.nn-chips, .nn-chip, .nn-chip-meta { display: none !important; }

/* Range slider — Apple: gray inactive track, accent selected, white handle with shadow */
.nn-range-wrap { padding: 4px 0 0; position: relative; }
.nn-range-readout {
  display: flex; align-items: baseline; justify-content: flex-start;
  gap: 6px;
  margin: 2px 0 12px;
  font-variant-numeric: tabular-nums;
  font-size: 12px;
  color: var(--nn-text-muted);
}
.nn-range-readout strong {
  font-size: 13px; font-weight: 600; color: var(--nn-text);
  letter-spacing: -0.005em;
  line-height: 1.2;
}
.nn-range-meta {
  display: flex; align-items: center; justify-content: space-between;
  margin-top: 14px;
  font-size: 12px; color: var(--nn-text-muted);
}

/* 16px gap between preset row and the slider shell. */
.nn-row-body .nn-segmented + .nn-range-wrap { margin-top: 16px; }
/* When the preset row wraps, give each wrapped row a touch of breathing room. */
.nn-row-body .nn-segmented { row-gap: 8px; }

/* Concept ends: Small publishers | Global publishers (Apple-style axis) */
.nn-slider-ends {
  display: flex; align-items: center; justify-content: space-between;
  margin-top: 10px;
  font-size: 11px;
  color: var(--nn-text-faint);
  font-weight: 500;
  letter-spacing: 0.01em;
}
.nn-slider-ends-min { text-align: left; }
.nn-slider-ends-max { text-align: right; }

/* Floating value bubbles — only visible while dragging a thumb. */
.nn-slider-float {
  position: absolute;
  top: -45px;
  left: 0;
  background: #0F172A;
  color: #FFFFFF;
  padding: 6px 10px;
  border-radius: 8px;
  font-size: 12px; font-weight: 600;
  letter-spacing: -0.005em;
  white-space: nowrap;
  pointer-events: none;
  opacity: 0;
  transform: translate(-50%, 0);
  transition: opacity 140ms ease, transform 140ms ease;
  z-index: 60;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.20);
}
.nn-slider-float::after {
  content: "";
  position: absolute;
  bottom: -4px; left: 50%;
  transform: translateX(-50%) rotate(45deg);
  width: 8px; height: 8px;
  background: #0F172A;
}
.nn-slider-float.is-visible { opacity: 1; transform: translate(-50%, -4px); }

/* Tap-to-reveal animation for the slider shell — fades + slides when Custom is selected. */
@keyframes nn-slider-reveal {
  from { opacity: 0; transform: translateY(-6px); max-height: 0; }
  to { opacity: 1; transform: translateY(0); max-height: 320px; }
}
[data-audience-custom].is-revealing { display: block !important; animation: nn-slider-reveal 200ms var(--nn-ease) both; overflow: hidden; }

/* Freshness icons — green/blue/purple/amber (small filled dot on selected) */
.nn-fr-icon {
  display: inline-block;
  width: 6px; height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
  margin-right: 6px;
  border: 1.5px solid currentColor;
  background: transparent;
  opacity: 0.55;
  transition: 160ms ease;
}
.nn-fr-icon--today  { color: var(--fr-today); }
.nn-fr-icon--week   { color: var(--fr-week); }
.nn-fr-icon--month  { color: var(--fr-month); }
.nn-fr-icon--custom { color: var(--fr-custom); }
.nn-preset:hover .nn-fr-icon,
.nn-preset.is-selected .nn-fr-icon { background: currentColor; opacity: 1; }
.nn-matched-pub {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12.5px;
  color: var(--nn-text-muted);
}
.nn-matched-pub-text { font-variant-numeric: tabular-nums; }
.nn-matched-pub-text.is-loading { opacity: 0.6; }
.nn-no-upper-limit {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; color: var(--nn-text-muted); cursor: pointer;
  user-select: none;
}
.nn-no-upper-limit input { accent-color: var(--nn-accent); }
.nn-matched-badge,
.nn-slider-ticks,
.nn-axis { display: none !important; }

/* A compact receipt keeps the selected scope visible without implying evidence coverage. */
.nn-refine-receipt { flex:1 1 200px; min-width:0; color:#55635d; font-size:11px; line-height:1.4; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.nn-refine-reset { flex:0 0 auto; border:1px solid #cbd4ca; border-radius:7px; background:#f8f8f3; color:#27463c; padding:7px 10px; font:inherit; font-size:11px; cursor:pointer; }
.nn-refine-reset:focus-visible { outline:2px solid #4d785f; outline-offset:2px; }
@media(max-width:620px) { .nn-refine-receipt { white-space:normal; flex-basis:auto; } }

@media(max-width:620px) {
  .nn-modal-footer { display:grid; grid-template-columns:minmax(0,1fr) auto; grid-template-areas:"receipt reset" "submit submit"; gap:8px 10px; align-items:center; }
  .nn-refine-receipt { grid-area:receipt; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; min-width:0; font-size:10px; }
  .nn-refine-reset { grid-area:reset; min-height:44px; }
  .nn-modal-footer .nn-footer-hint { display:none; }
  .nn-modal-footer .nn-cta { grid-area:submit; min-height:44px; }
}

/* Sticky footer / CTA */
.nn-modal-footer {
  position: sticky; bottom: 0;
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  padding: 16px 24px;
  margin: 32px -24px -16px;
  background: #FFFFFF;
  border-top: 1px solid var(--nn-divider);
  -webkit-backdrop-filter: blur(16px);
  backdrop-filter: blur(16px);
  border-top: 1px solid var(--nn-divider);
  border-radius: 0;
  box-shadow: 0 -8px 24px rgba(15, 23, 42, 0.06);
  z-index: 5;
}
.nn-footer-hint { font-size: 13px; color: var(--nn-text-muted); display: flex; align-items: center; gap: 8px; }
.nn-footer-hint svg { width: 14px; height: 14px; stroke-width: 2; fill: none; stroke: currentColor; }
.nn-cta {
  position: relative;
  display: inline-flex; align-items: center; gap: 8px;
  padding: 0 22px;
  height: 44px;
  font: inherit; font-size: 15px; font-weight: 600; letter-spacing: -0.005em;
  color: #FFFFFF;
  background: var(--nn-accent);
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: background 160ms ease, transform 160ms ease;
}
.nn-cta:hover:not(:disabled) { background: var(--nn-accent-hover); transform: translateY(-1px); }
.nn-cta:active:not(:disabled) { transform: scale(0.98); }
.nn-cta:disabled { opacity: 0.6; cursor: not-allowed; }
.nn-cta svg { width: 16px; height: 16px; stroke-width: 2.5; fill: none; stroke: currentColor; stroke-linecap: round; stroke-linejoin: round; }
.nn-cta.submitting svg { animation: nn-spin 0.9s linear infinite; }
@keyframes nn-spin { from { transform: rotate(0); } to { transform: rotate(360deg); } }

/* Hidden originals (we still set the strategy.id checkbox for back-compat) */
.nn-row input[type="checkbox"].nn-native-checkbox {
  position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none;
}

/* Responsive — Apple-style scaling: typography + paddings adjust per breakpoint. */
/* Laptop (900-1200): 2 columns at 90vw */
@media (max-width: 1200px) and (min-width: 901px) {
  .nn-strategy-modal { width: 100%; max-width: 90vw; }
}
/* Tablet (700-900): single column, tighter paddings, slightly smaller text */
@media (max-width: 900px) {
  .nn-strategy-modal { width: 100%; max-width: calc(100vw - 64px); margin: 24px auto; }
  .nn-row { padding: 20px; gap: 16px; border-radius: 14px; }
  .nn-row-label { font-size: 15px; }
  .nn-row-helper { font-size: 12.5px; }
  .nn-section-label { font-size: 11.5px; margin-bottom: 20px; padding-bottom: 12px; }
  .nn-section + .nn-section { margin-top: 44px; }
  .nn-modal-header { padding: 20px 0 14px; }
}
/* Mobile (<700): single column, tighter still */
@media (max-width: 700px) {
  .nn-strategy-modal { width: 100%; max-width: calc(100vw - 24px); margin: 12px auto; padding: 0; }
  .nn-row { padding: 16px; gap: 14px; border-radius: 12px; }
  .nn-row-label { font-size: 14px; }
  .nn-row-helper { font-size: 12px; }
  .nn-section-label { font-size: 11px; margin-bottom: 16px; padding-bottom: 10px; }
  .nn-section + .nn-section { margin-top: 36px; }
  .nn-modal-header { padding: 14px 0 12px; }
  .nn-question-pill { max-width: 100%; margin-left: 0; order: 3; width: 100%; }
  .nn-modal-footer { flex-direction: column-reverse; align-items: stretch; gap: 12px; padding: 14px; }
  .nn-cta { justify-content: center; width: 100%; }
}

/* Searchable Dropdown (source-language + presentation-language) */
.nn-dd { position: relative; }
.nn-dd-trigger {
  display: flex; align-items: center; justify-content: space-between;
  width: 100%;
  height: 44px;
  padding: 0 14px;
  background: var(--nn-input-bg);
  border: 1px solid var(--nn-divider);
  border-radius: var(--radius-sm);
  font: inherit; font-size: 14px; font-weight: 500;
  color: var(--nn-text);
  cursor: pointer;
  transition: 160ms ease;
  text-align: left;
}
.nn-dd-trigger:hover { border-color: var(--nn-border); }
.nn-dd-trigger:focus,
.nn-dd-trigger[aria-expanded="true"] {
  outline: none;
  border-color: var(--nn-border-strong);
  box-shadow: 0 0 0 3px rgba(15, 23, 42, 0.04);
}
.nn-dd-trigger .nn-dd-label {
  flex: 1; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.nn-dd-trigger .nn-caret { flex-shrink: 0; margin-left: 8px; color: var(--nn-text-muted); transition: 160ms ease; font-size: 11px; }
.nn-dd-trigger[aria-expanded="true"] .nn-caret { transform: rotate(180deg); }

.nn-dd-menu {
  position: absolute; top: calc(100% + 6px); left: 0; right: 0;
  margin: 0; padding: 6px;
  list-style: none;
  background: var(--nn-input-bg);
  border: 1px solid var(--nn-divider);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-1);
  z-index: 100;
  max-height: 280px; overflow-y: auto;
}
.nn-dd-menu[hidden] { display: none; }

.nn-dd-search {
  display: flex; align-items: center; gap: 8px;
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--nn-section-grey);
  margin-bottom: 6px;
  color: var(--nn-text-muted);
  cursor: text;
}
.nn-dd-search input[type="search"] {
  flex: 1; min-width: 0;
  border: none; outline: none;
  background: transparent;
  font: inherit; font-size: 13px;
  color: var(--nn-text);
}
.nn-dd-search input[type="search"]::placeholder { color: var(--nn-text-muted); }

.nn-dd-menu li[role="option"] label {
  display: flex; align-items: center; gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 14px; font-weight: 500;
  color: var(--nn-text);
  cursor: pointer;
  user-select: none;
  transition: background 120ms ease;
}
.nn-dd-menu li[role="option"]:hover label { background: var(--nn-section-grey); }
.nn-dd-menu li[role="option"] input[type="checkbox"],
.nn-dd-menu li[role="option"] input[type="radio"] {
  position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none;
}
.nn-dd-check, .nn-dd-radio {
  width: 18px; height: 18px; flex-shrink: 0;
  border: 1.5px solid var(--nn-border-strong);
  border-radius: 5px;
  background: #FFFFFF;
  display: inline-flex; align-items: center; justify-content: center;
  color: var(--nn-accent);
  transition: 140ms ease;
}
.nn-dd-radio { border-radius: 50%; }
.nn-dd-menu li[role="option"][aria-selected="true"] .nn-dd-check,
.nn-dd-menu li[role="option"][aria-selected="true"] .nn-dd-radio {
  background: var(--nn-text);
  border-color: var(--nn-text);
  color: #FFFFFF;
}
.nn-dd-check svg { display: block; }

/* Advanced disclosure (factuality "Custom") */
.nn-advanced {
  margin-top: 12px;
}
.nn-advanced > summary {
  list-style: none;
  cursor: pointer;
  display: none;
}
.nn-advanced > summary::-webkit-details-marker { display: none; }
.nn-advanced-body {
  padding: 4px 0 0;
  display: flex; flex-wrap: wrap;
  gap: 8px;
}
.nn-advanced-body .nn-dd-row {
  display: inline-flex; align-items: center; gap: 8px;
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid var(--nn-divider);
  background: #FFFFFF;
  font-size: 13px; font-weight: 500;
  color: var(--nn-text-muted);
  cursor: pointer;
  transition: 160ms ease;
  user-select: none;
}
.nn-advanced-body .nn-dd-row:hover { background: var(--nn-section-grey); color: var(--nn-text); }
.nn-advanced-body .nn-dd-row input[type="radio"] {
  position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none;
}
.nn-advanced-body .nn-dd-row .nn-dd-radio {
  width: 16px; height: 16px;
}
.nn-advanced-body .nn-dd-row:has(input:checked) {
  background: var(--nn-text);
  color: #FFFFFF;
  border-color: var(--nn-text);
  font-weight: 600;
}

/* Recency presets (Today / Week / Month / Custom) — flat, icon-colored */
.nn-presets {
  display: flex; flex-wrap: wrap; gap: 4px;
}
.nn-preset {
  position: relative;
  flex: 1 1 auto;
  display: inline-flex; align-items: center; justify-content: center;
  height: 44px;
  padding: 0 14px;
  background: var(--nn-section-grey);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  font-size: 14px; font-weight: 500;
  color: var(--nn-text-muted);
  cursor: pointer;
  user-select: none;
  transition: 140ms ease;
  min-width: 80px;
}
.nn-preset:hover { color: var(--nn-text); }
.nn-preset input[type="radio"] {
  position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none;
}
.nn-preset.is-selected {
  background: #FFFFFF;
  color: var(--nn-text);
  border: 1px solid #E5E7EB;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}
.nn-preset.is-selected::after {
  content: "";
  position: absolute;
  left: 14px; right: 14px; bottom: 4px;
  height: 2px;
  border-radius: 2px;
  background: currentColor;
  opacity: 0.85;
}

/* Compact slider ticks (readership + custom recency) */
.nn-slider-ticks {
  position: relative;
  height: 22px;
  margin-top: 8px;
  font-size: 11px;
  color: var(--nn-text-muted);
  font-weight: 500;
}
.nn-slider-ticks span {
  position: absolute;
  top: 0;
  transform: translateX(-50%);
  white-space: nowrap;
}
.nn-slider-ticks span:first-child { transform: translateX(0); }
.nn-slider-ticks span:last-child { transform: translateX(-100%); }

/* Recency custom slider wrapper */
.nn-recency-slider { margin-top: 12px; padding-top: 16px; border-top: 1px solid var(--nn-divider); }

/* Refine panel polish: compact editorial controls rather than a tall card stack. */
.nn-strategy-modal { --nn-divider:#E5EAF3; --nn-text:#192944; --nn-text-muted:#62728E; --nn-text-faint:#7B8AA2; --nn-section-grey:#F4F7FC; padding:0 24px; margin:0 auto; }
.nn-modal-header { padding:22px 0 20px; align-items:flex-start; gap:13px; }
.nn-modal-header-icon { width:36px; height:36px; color:#285FB6; background:#EAF1FF; border:1px solid #DBE7FA; }
.nn-modal-title { font-size:20px; letter-spacing:-.035em; line-height:1.2; }
.nn-modal-subtitle { font-size:12px; line-height:1.45; }
.nn-question-pill { border:1px solid #E5EBF5; background:#F7F9FD; padding:8px 12px; max-width:42%; }
.nn-modal-body { padding:19px 0 0; }
.nn-section + .nn-section { margin-top:26px; }
.nn-section-label { width:auto; margin:0 0 13px; padding:0; border:0; color:#667896; font-size:10px; letter-spacing:.12em; gap:9px; }
.nn-section-label::before { width:3px; height:11px; opacity:1; }
.nn-section-rows { gap:12px; align-items:stretch; }
.nn-row { padding:17px; border-radius:13px; gap:13px; background:#FFFFFF; box-shadow:0 2px 8px rgba(35,64,112,.025); }
.nn-row:hover, .nn-row:focus-within { border-color:#9DBBF0; box-shadow:0 4px 16px rgba(45,85,151,.08); }
.nn-row-head { gap:8px; }
.nn-row-title-block { gap:3px; }
.nn-row-label { font-size:14px; font-weight:700; letter-spacing:-.015em; }
.nn-row-current { font-size:11px; }
.nn-row-helper { font-size:11px; line-height:1.4; margin-top:3px; }
.nn-segmented { padding:0; gap:5px; }
.nn-segmented button { height:36px; min-width:72px; padding:0 8px; border-radius:8px; font-size:11px; }
.nn-segmented button.is-selected { background:#EDF4FF; border-color:#82A9EC; color:#2253A5; box-shadow:0 0 0 1px rgba(52,109,208,.08); }
.nn-segmented button::before { width:5px; height:5px; margin-right:5px; }
.nn-range-readout { margin-bottom:7px; font-size:11px; }
.nn-slider-ends { font-size:10px; }
.nn-modal-footer { margin:22px -24px 0; padding:13px 24px; box-shadow:0 -5px 18px rgba(35,64,112,.04); }
.nn-footer-hint { font-size:11px; }
.nn-cta { height:40px; border-radius:9px; font-size:12px; font-weight:700; box-shadow:0 5px 12px rgba(37,99,235,.16); }
.nn-cta:focus-visible, .nn-segmented button:focus-visible { outline:2px solid #2563EB; outline-offset:2px; }
@media(max-width:900px) { .nn-section-rows { grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; } .nn-strategy-modal { max-width:100%; margin:0 auto; } .nn-row { padding:14px; } .nn-section + .nn-section { margin-top:23px; } }
@media(max-width:620px) { .nn-strategy-modal { padding:0 14px; } .nn-section-rows { grid-template-columns:1fr; } .nn-modal-header { padding:17px 0 15px; } .nn-question-pill { max-width:100%; width:100%; } .nn-modal-footer { margin:18px -14px 0; padding:12px 14px; } .nn-row { padding:15px; } }
@media(prefers-reduced-motion:no-preference) {
 .nn-row { animation:nn-filter-arrive .34s ease-out both; }
 .nn-row:nth-child(2) { animation-delay:.06s; }
 .nn-section:nth-child(2) .nn-row { animation-delay:.11s; }
 .nn-section:nth-child(3) .nn-row { animation-delay:.16s; }
 .nn-segmented button.is-selected { animation:nn-filter-select .24s ease-out; }
}
@keyframes nn-filter-arrive { from { opacity:.65; transform:translateY(7px); } to { opacity:1; transform:none; } }
@keyframes nn-filter-select { from { box-shadow:0 0 0 6px rgba(37,99,235,.12); } to { box-shadow:0 0 0 1px rgba(52,109,208,.08); } }
/* Dropdowns must stack above the following section, not below its cards. */
.nn-section { position:relative; z-index:1; }
.nn-section:has(.nn-dd-trigger[aria-expanded="true"]) { z-index:20; }
.nn-row { position:relative; }
.nn-row:has(.nn-dd-trigger[aria-expanded="true"]) { z-index:30; }
.nn-dd-menu:not([hidden]) { z-index:40; }
.nn-strategy-modal:has(.nn-dd-trigger[aria-expanded="true"]) .nn-modal-footer { z-index:1; }
.nn-strategy-modal:has(.nn-dd-trigger[aria-expanded="true"]) .nn-modal-body { position:relative; z-index:10; }

/* Reliability custom matrix matches the new segmented controls. */
.nn-advanced-body { gap:6px; }
.nn-advanced-body .nn-dd-row { min-height:34px; padding:6px 11px; border-radius:8px; border-color:#DCE6F4; font-size:11px; color:#556985; transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease, background-color .18s ease; }
.nn-advanced-body .nn-dd-row .nn-dd-radio { width:12px; height:12px; border-color:#8AA6CF; }
.nn-advanced-body .nn-dd-row:hover { background:#F4F8FF; border-color:#A9C2EC; color:#244F94; transform:translateY(-2px); box-shadow:0 4px 10px rgba(37,99,235,.08); }
.nn-advanced-body .nn-dd-row:active { transform:scale(.98); }
.nn-advanced-body .nn-dd-row:has(input:checked) { background:#EDF4FF; color:#2253A5; border-color:#82A9EC; font-weight:700; box-shadow:0 0 0 1px rgba(52,109,208,.08); }
.nn-advanced-body .nn-dd-row:has(input:checked) .nn-dd-radio { background:#2B62B8; border-color:#2B62B8; box-shadow:inset 0 0 0 3px #EDF4FF; }
.nn-advanced-body .nn-dd-row:has(input:focus-visible) { outline:2px solid #2563EB; outline-offset:2px; }
.nn-advanced-body .nn-dd-row:has(input:checked) { animation:nn-filter-select .24s ease-out; }
.nn-presets .nn-preset { transition:transform .18s ease, background-color .18s ease, box-shadow .18s ease, border-color .18s ease; }
.nn-presets .nn-preset:hover { transform:translateY(-2px); background:#F5F9FF; box-shadow:0 3px 9px rgba(37,99,235,.07); }
.nn-presets .nn-preset.is-selected { border-color:#8EB1EA; background:#EDF4FF; color:#2253A5; }
.nn-presets .nn-preset:has(input:focus-visible) { outline:2px solid #2563EB; outline-offset:2px; }
/* Range values are the visual anchor; tracks respond to interaction. */
.nn-range-readout { gap:7px; margin:3px 0 12px; color:#64748B; }
.nn-range-wrap:has(.nn-slider-float) .nn-range-readout { margin-bottom:60px; }
.nn-range-wrap:has(.nn-slider-float) { padding-top:4px; }
.nn-slider-float { z-index:12; }
.nn-range-wrap:has(.nn-slider-float) .nn-slider-float { top:-38px; }
.nn-row:has(.nn-slider-float.is-visible) { z-index:25; }
.nn-range-readout strong { font-size:12px; font-weight:700; color:#23395B; }
.nn-range-caption { color:#657793; font-size:11px; font-weight:600; }
.nn-matched-pub { color:#45628E; font-size:11px; font-weight:600; }
.nn-matched-pub-text:not(.is-loading) { transition:color .2s ease, opacity .2s ease; }
.nn-no-upper-limit { color:#5A6D89; font-weight:550; }
.nn-no-upper-limit input { width:15px; height:15px; accent-color:#3268BD; }
.nn-no-upper-limit:has(input:focus-visible) { outline:2px solid #2563EB; outline-offset:3px; }
.readership-dual-range { cursor:grab; }
.readership-dual-range:active { cursor:grabbing; }
.readership-dual-slider-fill { transition:background-color .18s ease; }
.nn-range-wrap:focus-within .readership-dual-slider-fill, .nn-recency-slider:focus-within .readership-dual-slider-fill { background:#2058AE; }
/* Explicit control feedback. Keep the selected state legible at rest. */
.nn-toggle-slider { transition:background-color .2s ease, box-shadow .2s ease; }
.nn-toggle:hover .nn-toggle-slider { box-shadow:0 0 0 4px rgba(37,99,235,.09); }
.nn-toggle input:focus-visible + .nn-toggle-slider { outline:2px solid #2563EB; outline-offset:3px; }
.nn-toggle input:checked + .nn-toggle-slider::before { transition:transform .24s cubic-bezier(.17,1.35,.38,1); }
.nn-segmented button { transition:background-color .18s ease, border-color .18s ease, transform .18s ease, box-shadow .18s ease; }
.nn-segmented button:hover { transform:translateY(-2px); background:#F6F9FF; box-shadow:0 3px 9px rgba(37,99,235,.09); }
.nn-segmented button:active { transform:translateY(0) scale(.98); }
.nn-segmented button.is-selected::before { animation:nn-control-dot .28s ease-out; }
.nn-dd-trigger { transition:border-color .18s ease, box-shadow .18s ease, background-color .18s ease; }
.nn-dd-trigger:hover { border-color:#9AB8EB; background:#F9FBFF; }
.nn-dd-trigger[aria-expanded="true"] { border-color:#76A1EA; box-shadow:0 0 0 3px rgba(37,99,235,.1); }
.nn-dd-menu:not([hidden]) { animation:nn-dropdown-in .2s ease-out both; background:#FFFFFF; opacity:1; }
.nn-section-label::before { transition:height .2s ease; }
.nn-section:hover .nn-section-label::before { height:17px; }
@keyframes nn-control-dot { from { transform:scale(.2); } to { transform:scale(1); } }
@keyframes nn-dropdown-in { from { opacity:0; transform:translateY(-6px); } to { opacity:1; transform:none; } }
@media(max-width:620px) {
  .nn-modal-footer { display:grid; grid-template-columns:minmax(0,1fr) auto; grid-template-areas:"receipt reset" "submit submit"; gap:8px 10px; align-items:center; }
  .nn-modal-footer .nn-refine-receipt { grid-area:receipt; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; min-width:0; font-size:10px; }
  .nn-modal-footer .nn-refine-reset { grid-area:reset; min-height:44px; }
  .nn-modal-footer .nn-footer-hint { display:none; }
  .nn-modal-footer .nn-cta { grid-area:submit; min-height:44px; }
}

/* Refine microinteractions: one transition per state, no false progress. */
@media(prefers-reduced-motion:no-preference) {
  .nn-row { transition:border-color .18s ease, box-shadow .18s ease; }
  .nn-row-current-value, .nn-refine-receipt { transition:color .18s ease; }
  .nn-dd-menu li[role="option"] label { transition:background-color .15s ease, color .15s ease; }
  .nn-dd-menu li[role="option"]:has(input:checked) .nn-dd-check,
  .nn-dd-menu li[role="option"]:has(input:checked) .nn-dd-radio { animation:nn-refine-check .22s ease-out; }
  .nn-preset.is-selected::after { animation:nn-refine-underline .22s ease-out both; transform-origin:left; }
  .nn-advanced[open] .nn-advanced-body, .nn-recency-slider, [data-audience-custom].is-revealing { animation:nn-refine-disclose .22s ease-out both; }
  .nn-slider-float.is-visible { transition:opacity .16s ease, transform .16s ease, left .12s linear; }
}
@keyframes nn-refine-check { from { transform:scale(.75); } to { transform:scale(1); } }
@keyframes nn-refine-underline { from { transform:scaleX(.2); opacity:.3; } to { transform:scaleX(1); opacity:.85; } }
@keyframes nn-refine-disclose { from { opacity:.55; transform:translateY(-4px); } to { opacity:1; transform:none; } }
.nn-dd-menu li[role="option"]:has(input:focus-visible) label { outline:2px solid #2459b8; outline-offset:-2px; }
@media(prefers-reduced-motion:reduce) { .nn-strategy-modal *, .nn-strategy-modal *::before, .nn-strategy-modal *::after { animation:none!important; transition:none!important; scroll-behavior:auto!important; } }

@media(prefers-reduced-motion:reduce) { .nn-strategy-modal *, .nn-strategy-modal *::before, .nn-strategy-modal *::after { animation:none!important; transition:none!important; } }
`;
  styleEl.textContent += `\n/* Refine is a research console: one continuous instrument panel, not cards. */
body.is-search-mode.nn-refine-open::before{background:rgba(42,61,90,.27);backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px)}
body.is-search-mode .nn-refine[aria-expanded=true],body.is-search-mode .nn-refine.is-open{width:min(1080px,calc(100vw - 36px));max-height:calc(100dvh - 36px);background:#F8F9FC;border:1px solid #BDD1ED;border-radius:7px;box-shadow:0 30px 85px rgba(14,33,66,.35)}
.nn-strategy-modal{--nn-accent:#2563EB;--nn-text:#1B2D4A;--nn-text-muted:#62748E;--nn-text-faint:#8091A9;--nn-divider:#D6E1F0;--nn-section-grey:#EAF1FB;--nn-input-bg:#FFFFFF;padding:0 32px;font-family:'DM Sans',sans-serif}
.nn-modal-header{position:relative;display:grid;grid-template-columns:1fr auto;gap:8px 22px;align-items:end;background:#172641;color:#F5F8FF;margin:0 -32px 30px;padding:32px 38px 28px;border-bottom:4px solid #78A8F4}
.nn-modal-header-icon{display:none}
.nn-modal-header>div:nth-child(2){min-width:0}
.nn-modal-title,.nn-strategy-modal .nn-modal-title{font:normal clamp(32px,3vw,45px)/.95 'Archivo Black',sans-serif!important;letter-spacing:-.06em;color:#F5F8FF}
.nn-modal-title span{color:#9DC3FF}
.nn-modal-subtitle{color:#B8CBE8;font-size:12px;margin-top:12px;font-weight:600}
.nn-question-pill{background:#263D65;border:1px solid #54709E;border-radius:4px;max-width:320px;padding:11px 15px;align-self:center}
.nn-question-pill-label{color:#BFD7FF;font-size:9px;letter-spacing:.15em;font-weight:800}
.nn-question-pill-text{color:#F5F8FF;font-weight:700;font-size:12px}
.nn-modal-body{padding:0 0 12px}
.nn-section{display:grid;grid-template-columns:145px minmax(0,1fr);gap:20px;position:relative;z-index:1;border-top:1px solid #D2DEED;padding-top:22px}
.nn-section:first-child{border-top:0;padding-top:0}
.nn-section+.nn-section{margin-top:26px}
.nn-section-label{border:0;display:block;margin:0;padding:5px 0 0;width:auto;font-size:10px;font-weight:800;color:#436BA7;letter-spacing:.18em}
.nn-section-label::before{content:attr(data-step);display:block;width:auto;height:auto;background:none;color:#467DD0;font:normal 38px/.95 'Archivo Black',sans-serif;letter-spacing:-.05em;margin-bottom:10px}
.nn-section[data-section=content] .nn-section-label::before{content:'01'}
.nn-section[data-section=discovery] .nn-section-label::before{content:'02'}
.nn-section[data-section=response] .nn-section-label::before{content:'03'}
.nn-section-rows{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0;align-items:stretch;border:1px solid #C8D8EF;border-radius:5px;background:#FFFFFF;overflow:visible}
.nn-section[data-section=response] .nn-section-rows{grid-template-columns:1fr}
.nn-row{border:0;border-right:1px solid #D6E2F1;border-radius:0;background:transparent;box-shadow:none!important;padding:18px 19px 20px;gap:12px;animation:none!important;transform:none!important}
.nn-row:nth-child(2n){border-right:0}
.nn-row:hover,.nn-row:focus-within{background:#F1F6FD;border-color:#D6E2F1;box-shadow:none!important}
.nn-row-label{font-size:15px;font-weight:800;color:#233854}
.nn-row-current{font-size:11px;color:#687B94}
.nn-row-current-label{font-size:10px;text-transform:uppercase;letter-spacing:.08em;color:#7185A0;font-weight:800}
.nn-row-current-value{color:#315FAF;font-weight:800}
.nn-row-helper{font-size:11px;line-height:1.45;color:#687B94;max-width:39ch}
.nn-row-body{margin-top:auto}
.nn-segmented{gap:5px!important}
.nn-segmented button,.nn-presets .nn-preset{border:1px solid #C8D9EE!important;background:#FFFFFF!important;color:#3D587B!important;box-shadow:none!important;border-radius:3px!important;min-height:36px;height:auto;padding:8px 9px;font:700 11px/1.25 'DM Sans',sans-serif;transition:background .18s ease,border-color .18s ease,transform .18s ease}
.nn-segmented button:hover,.nn-presets .nn-preset:hover{transform:translateY(-1px);background:#E7F0FF!important;border-color:#93B8EE!important}
.nn-segmented button.is-selected,.nn-presets .nn-preset.is-selected{background:#2563EB!important;border-color:#1755C7!important;color:#FFFFFF!important;box-shadow:inset 0 0 0 1px #1755C7!important}
.nn-segmented button::before{display:none}
.nn-preset.is-selected::after{display:none}
.nn-advanced-body{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:5px}
.nn-advanced-body .nn-dd-row{border:1px solid #C8D9EE;border-radius:3px;padding:8px;color:#38547B;background:#F8FAFF;font:700 10px/1.3 'DM Sans',sans-serif;min-height:35px}
.nn-advanced-body .nn-dd-row:hover{transform:none;background:#EAF2FD}
.nn-advanced-body .nn-dd-row:has(input:checked){background:#DBEAFF;color:#23466F;border-color:#9CBDEC;box-shadow:none}
.nn-dd-trigger{border:1px solid #B1C7E4;border-radius:3px;background:#F8FAFF;color:#263F63;font-weight:700}
.nn-dd-trigger:hover,.nn-dd-trigger[aria-expanded=true]{border-color:#6597E4;background:#EAF2FE;box-shadow:0 0 0 3px rgba(37,99,235,.15)}
.nn-dd-menu:not([hidden]){background:#FFFFFF;border-color:#BDD0EA}
.nn-toggle-slider{background:#AABBD2}
.nn-toggle input:checked+.nn-toggle-slider{background:#3776D8}
.nn-range-readout,.nn-range-wrap:has(.nn-slider-float) .nn-range-readout{margin:4px 0 27px}
.nn-range-readout strong{font-size:12px;color:#315C99}
.nn-range-wrap:has(.nn-slider-float){padding-top:0}
.nn-range-wrap:has(.nn-slider-float) .nn-slider-float{top:-30px}
.nn-range-wrap.is-preview .readership-dual-range{pointer-events:none}
.nn-range-wrap.is-preview .readership-dual-range::-webkit-slider-thumb{background:#EDF4FF;border:3px solid #477DCB;box-shadow:0 0 0 3px #FFFFFF;cursor:default}
.nn-range-wrap.is-preview .readership-dual-range::-moz-range-thumb{background:#EDF4FF;border:3px solid #477DCB;cursor:default}
.nn-range-wrap.is-preview .readership-dual-slider-fill{background:#5A90E0}
.nn-range-wrap.is-preview .nn-no-upper-limit{display:none}
.nn-range-wrap.is-preview .nn-slider-ends{margin-top:12px}
.nn-no-upper-limit input{accent-color:#2563EB}
.nn-modal-footer{position:sticky;bottom:0;z-index:5;background:#EAF1FB;border-top:1px solid #C8D8ED;margin:20px -32px 0;padding:14px 32px;box-shadow:0 -12px 22px rgba(32,61,99,.08);gap:12px}
.nn-refine-receipt{color:#3D5B84;font-size:11px;font-weight:700}
.nn-refine-reset{border:0;background:transparent;color:#2F63B3;text-decoration:underline;text-underline-offset:3px;font-weight:700}
.nn-footer-hint{color:#71849D;font-size:10px}
.nn-cta{background:#1E478B;color:#FFFFFF;border-radius:3px;min-height:44px;font:800 12px 'DM Sans',sans-serif;box-shadow:none}
.nn-cta:hover:not(:disabled){background:#1B59BB;color:#FFFFFF}
body.nn-refine-modal-open .nn-refine-close{background:#2563EB;color:#FFFFFF;border:0;border-radius:3px;box-shadow:none;width:36px;height:36px}
body.nn-refine-modal-open .nn-refine-close:hover{background:#1D4ED8;color:#FFFFFF}
@media(max-width:760px){body.is-search-mode .nn-refine[aria-expanded=true]{width:min(570px,calc(100vw - 18px));max-height:calc(100dvh - 20px)}.nn-strategy-modal{padding:0 17px}.nn-modal-header{margin:0 -17px 22px;padding:27px 24px 25px;display:block}.nn-modal-title{font-size:32px!important}.nn-question-pill{margin-top:18px;max-width:100%}.nn-section{display:block;padding-top:18px}.nn-section-label{display:flex;gap:10px;align-items:baseline;margin-bottom:10px}.nn-section-label::before{font-size:24px;margin:0}.nn-section-rows{display:block}.nn-row{border-right:0;border-bottom:1px solid #D6E2F1;padding:15px}.nn-row:last-child{border-bottom:0}.nn-modal-footer{margin:15px -17px 0;padding:12px 17px}.nn-modal-footer .nn-refine-receipt{font-size:9px;min-width:0}.nn-modal-footer .nn-refine-reset{background:none;border:0;color:#2F63B3}}
@media(prefers-reduced-motion:reduce){.nn-strategy-modal *, .nn-strategy-modal *::before,.nn-strategy-modal *::after{animation:none!important;transition:none!important}}
\n`;
  styleEl.textContent += `\ner{animation:none!important;transition:none!important}}
body.is-search-mode .nn-refine[aria-expanded=true],body.is-search-mode .nn-refine.is-open{max-width:none}
.nn-strategy-modal{max-width:none}
@media(max-width:760px){body.is-search-mode .nn-refine[aria-expanded=true],body.is-search-mode .nn-refine.is-open{max-width:none}}
\n`;
  document.head.appendChild(styleEl);
}

// Section grouping — Content / Discovery / Response.
function strategySectionFor(strategyId) {
  // Content: what sources do you want?
  if (['search-pubmed', 'source-language', 'factuality'].includes(strategyId)) return 'content';
  // Discovery: how to narrow the universe?
  if (['readership-min-daily', 'news-recency-days'].includes(strategyId)) return 'discovery';
  // Response: how should we present the answer?
  if (strategyId === 'presentation-language') return 'response';
  return 'other';
}

const SECTION_TITLES = {
  content:   'Content',
  discovery: 'Discovery',
  response:  'Response',
};

function iconFor(strategyId) {
  // Per-strategy icons removed — too noisy.
  return '';
}

function tooltipMarkup(text) {
  if (!text) return '';
  const safe = String(text).replace(/"/g, '&quot;');
  // No icon — tooltip surfaces on hover/focus of the row label only (less Bootstrap-like).
  return `<span class="nn-tooltip-pop nn-tooltip-pop--inline" role="tooltip">${safe}</span>`;
}

function toggleSwitchMarkup(strategyId, checked) {
  return `
    <label class="nn-toggle" aria-label="Toggle ${strategyId}">
      <input type="checkbox" id="${strategyId}" name="search-strategy" ${checked ? 'checked' : ''}>
      <span class="nn-toggle-slider"></span>
    </label>`;
}

function rangeMarkup(strategy) {
  const min = Math.max(0, Number(strategy.min) || 0);
  const max = Math.max(min + 1, Number(strategy.max) || 20000000);
  const defaultMinValue = Number.isFinite(Number(strategy.defaultValue))
    ? Math.max(min, Math.min(max, Math.round(Number(strategy.defaultValue))))
    : min;
  const defaultMaxValue = Number.isFinite(Number(strategy.defaultMaxValue))
    ? Math.max(defaultMinValue, Math.min(max, Math.round(Number(strategy.defaultMaxValue))))
    : max;
  const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
    ? strategy.ticks
    : [0, 50000, 100000, 250000, 500000, 1000000, 2000000, 5000000, 10000000, 20000000];
  const sliderScale = getReadershipSliderScale(ticks, min, max);
  const defaultMinPosition = readershipToSliderPosition(defaultMinValue, min, max, ticks);
  const defaultMaxPosition = readershipToSliderPosition(defaultMaxValue, min, max, ticks);
  const tickCount = Math.max(2, ticks.length);
  const trackTicksHtml = ticks.map((_, idx) => {
    const leftPercent = tickCount === 1 ? 0 : (idx / (tickCount - 1)) * 100;
    const anchorStyle = idx === 0
      ? 'left:0%;transform:none;'
      : idx === tickCount - 1
        ? 'left:100%;transform:translateX(-100%);'
        : `left:${leftPercent}%;transform:translateX(-50%);`;
    return `<span style="position:absolute;${anchorStyle}top:50%;width:1px;height:9px;background:rgba(15,23,42,0.18);transform-origin:center;"></span>`;
  }).join('');
  const ticksHtml = ticks.map((tick, idx) => {
    const numericTick = Math.max(min, Math.min(max, Number(tick) || 0));
    const leftPercent = tickCount === 1 ? 0 : (idx / (tickCount - 1)) * 100;
    const anchorStyle = idx === 0
      ? 'left:0%;transform:none;align-items:flex-start;'
      : idx === tickCount - 1
        ? 'left:100%;transform:translateX(-100%);align-items:flex-end;'
        : `left:${leftPercent}%;transform:translateX(-50%);align-items:center;`;
    return `
      <div style="position:absolute;${anchorStyle}top:0;display:flex;flex-direction:column;gap:2px;min-width:max-content;">
        <span style="display:block;width:1px;height:6px;background:rgba(15,23,42,0.18);"></span>
        <span style="font-size:10px;color:var(--nn-text-faint);white-space:nowrap;font-weight:600;">${formatReadershipTick(numericTick)}</span>
      </div>`;
  }).join('');

  const readoutValue = strategy.id === 'news-recency-days'
    ? `Last ${formatReadershipNumber(defaultMinValue)}–${formatReadershipNumber(defaultMaxValue)} days`
    : `${formatReadershipNumber(defaultMinValue)}–${formatReadershipNumber(defaultMaxValue)} /day`;

  return `
    <div class="nn-range-wrap">
      <div class="nn-range-readout">
        <strong id="${strategy.id}-value">${readoutValue}</strong>
        <span>${strategy.id === 'news-recency-days' ? 'Recency' : 'Readership'}</span>
      </div>
      <div class="readership-dual-slider" id="${strategy.id}-slider-shell">
        <div class="readership-dual-slider-track"></div>
        <div id="${strategy.id}-fill" class="readership-dual-slider-fill"></div>
        <div style="position:absolute;left:0;right:0;top:50%;height:0;transform:translateY(-50%);pointer-events:none;z-index:4;">
          ${trackTicksHtml}
        </div>
        <input type="range" class="readership-dual-range" id="${strategy.id}-range-min"
          min="0" max="${sliderScale}" step="1" value="${defaultMinPosition}" style="z-index:5;" />
        <input type="range" class="readership-dual-range" id="${strategy.id}-range-max"
          min="0" max="${sliderScale}" step="1" value="${defaultMaxPosition}" style="z-index:6;" />
      </div>
      <div style="position:relative;height:26px;margin-top:10px;">${ticksHtml}</div>
      ${strategy.id === 'readership-min-daily' ? `
        <div class="nn-range-meta">
          <label class="nn-no-upper-limit">
            <input type="checkbox" id="${strategy.id}-no-upper-limit">
            <span>No upper limit</span>
          </label>
          <span class="nn-matched-badge" id="${strategy.id}-matched-count">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><circle cx="12" cy="12" r="3"/><path d="M12 1v6M12 17v6M4.22 4.22l4.24 4.24M15.54 15.54l4.24 4.24M1 12h6M17 12h6M4.22 19.78l4.24-4.24M15.54 8.46l4.24-4.24"/></svg>
            <span id="${strategy.id}-matched-text">Calculating…</span>
          </span>
        </div>` : `
        <div class="nn-range-meta">
          <span>${strategy.id === 'news-recency-days' ? 'How fresh should articles be?' : 'Source audience size'}</span>
        </div>`}
    </div>`;
}

// Per-strategy icon-dot modifiers (color-only — no full button paint)
// Kept for back-compat — current design uses uniform ○ indicators rendered by CSS.
const SEGMENT_ICON_MODIFIER = {};

function segmentedMarkup(strategy) {
  const options = Array.isArray(strategy.options) ? strategy.options : [];
  const customOptions = Array.isArray(strategy.customOptions) ? strategy.customOptions : [];
  const defaultValue = strategy.defaultValue || '';
  const buttonsHtml = options.map((option) => {
    const value = typeof option === 'string' ? option : (option?.value || '');
    const label = typeof option === 'string' ? option : (option?.label || value);
    const selected = value === defaultValue;
    return `<button type="button" class="${selected ? 'is-selected' : ''}" data-value="${value}"><span>${label}</span></button>`;
  }).join('');

  // For factuality, expose the underlying bucket so the backend contract is preserved.
  const nativeOptionsSrc = (strategy.id === 'factuality' && customOptions.length > 0)
    ? customOptions
    : options;
  const nativeOptions = nativeOptionsSrc.map((option) => {
    const value = typeof option === 'string' ? option : (option?.value || '');
    const label = typeof option === 'string' ? option : (option?.label || value);
    const selected = value === defaultValue ? 'selected' : '';
    return `<option value="${value}" ${selected}>${label}</option>`;
  }).join('');

  // For factuality, show advanced disclosure only when "Custom" is selected.
  let advancedHtml = '';
  if (strategy.id === 'factuality' && customOptions.length > 0) {
    const bucketForSeg = {
      'recommended': 'high_or_very_high',
      'strict':      'very_high',
      'custom':      customOptions[0]?.value || 'high_or_very_high',
    };
    const segKey = (defaultValue || 'recommended').toString();
    const initialBucket = bucketForSeg[segKey] || 'high_or_very_high';
    const advHtml = customOptions.map((choice, i) => {
      const value = typeof choice === 'string' ? choice : choice?.value;
      const label = typeof choice === 'string' ? choice : (choice?.label || value);
      const inputId = `${strategy.id}-adv-${i}`;
      const checked = initialBucket === value;
      return `
        <label class="nn-dd-row" for="${inputId}">
          <input type="radio" id="${inputId}" name="${strategy.id}-advanced" value="${value}" ${checked ? 'checked' : ''}>
          <span>${label}</span>
        </label>`;
    }).join('');
    const open = segKey === 'custom';
    advancedHtml = `
      <details class="nn-advanced" id="${strategy.id}-advanced-shell" ${open ? 'open' : ''} style="display:${open ? 'block' : 'none'};">
        <summary>
          <span>Advanced</span>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
        </summary>
        <div class="nn-advanced-body" id="${strategy.id}-advanced-body">
          ${advHtml}
        </div>
      </details>`;
  }

  return `
    <div>
      <div class="nn-segmented" id="${strategy.id}-segmented" role="radiogroup" aria-label="${strategy.label}">
        ${buttonsHtml}
      </div>
      ${advancedHtml}
      <select id="${strategy.id}-select" style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none;">
        ${nativeOptions}
      </select>
    </div>`;
}

function languageChipsMarkup(strategy) {
  // Replaced by languageDropdownMarkup (searchable dropdown).
  // Kept as alias so older callers don't break; never used inside this file anymore.
  return languageDropdownMarkup(strategy);
}

function languageDropdownMarkup(strategy) {
  const options = Array.isArray(strategy.options) ? strategy.options : [];
  const defaultValues = Array.isArray(strategy.defaultValue)
    ? strategy.defaultValue.map(v => String(v))
    : [String(strategy.defaultValue || 'english')];

  const initialTriggerLabel = formatSelectedLanguageLabel(defaultValues, options);

  const itemsHtml = options.map((option, idx) => {
    const value = typeof option === 'string' ? option : String(option?.value || '').trim();
    const label = typeof option === 'string'
      ? option.charAt(0).toUpperCase() + option.slice(1)
      : (option?.label || value).trim();
    const checked = defaultValues.includes(value);
    const inputId = `${strategy.id}-opt-${idx}`;
    return `
      <li role="option" aria-selected="${checked}" data-value="${value}">
        <label for="${inputId}">
          <input type="checkbox" id="${inputId}" name="${strategy.id}-choices" value="${value}" ${checked ? 'checked' : ''}>
          <span class="nn-dd-check" aria-hidden="true">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>
          </span>
          <span>${label}</span>
        </label>
      </li>`;
  }).join('');

  return `
    <div class="nn-dd" id="${strategy.id}-dd">
      <button type="button" class="nn-dd-trigger" aria-haspopup="listbox" aria-expanded="false" aria-controls="${strategy.id}-dd-menu">
        <span class="nn-dd-label" id="${strategy.id}-dd-label">${initialTriggerLabel}</span>
        <svg class="nn-caret" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
      </button>
      <ul class="nn-dd-menu" id="${strategy.id}-dd-menu" role="listbox" aria-multiselectable="true" hidden>
        <li class="nn-dd-search" role="presentation">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="20" y1="20" x2="16.65" y2="16.65"/></svg>
          <input type="search" placeholder="Search language..." aria-label="Search languages">
        </li>
        ${itemsHtml}
      </ul>
    </div>`;
}

// Single-select dropdown (used for presentation-language).
function singleSelectDropdownMarkup(strategy) {
  const options = Array.isArray(strategy.options) ? strategy.options : [];
  const defaultValue = (typeof strategy.defaultValue === 'string')
    ? strategy.defaultValue
    : (Array.isArray(strategy.defaultValue) ? String(strategy.defaultValue[0] || 'default') : 'default');

  const itemsHtml = options.map((option, idx) => {
    const value = typeof option === 'string' ? option : String(option?.value || '').trim();
    const label = typeof option === 'string'
      ? option.charAt(0).toUpperCase() + option.slice(1)
      : (option?.label || value).trim();
    const checked = value === defaultValue;
    const inputId = `${strategy.id}-opt-${idx}`;
    return `
      <li role="option" aria-selected="${checked}" data-value="${value}">
        <label for="${inputId}">
          <input type="radio" id="${inputId}" name="${strategy.id}-choices" value="${value}" ${checked ? 'checked' : ''}>
          <span class="nn-dd-radio" aria-hidden="true"></span>
          <span>${label}</span>
        </label>
      </li>`;
  }).join('');

  const initialLabel = (() => {
    const found = options.find((o) => {
      const v = typeof o === 'string' ? o : String(o?.value || '').trim();
      return v === defaultValue;
    });
    if (!found) return defaultValue.charAt(0).toUpperCase() + defaultValue.slice(1);
    return typeof found === 'string'
      ? found.charAt(0).toUpperCase() + found.slice(1)
      : (found.label || defaultValue);
  })();

  // Hidden native <select> — getSelectedSearchStrategies() reads via the "#${id}-select" contract.
  const nativeOptions = options.map((option) => {
    const value = typeof option === 'string' ? option : (option?.value || '');
    const label = typeof option === 'string' ? option : (option?.label || value);
    const selected = value === defaultValue ? 'selected' : '';
    return `<option value="${value}" ${selected}>${label}</option>`;
  }).join('');

  return `
    <div>
      <div class="nn-dd" id="${strategy.id}-dd">
        <button type="button" class="nn-dd-trigger" aria-haspopup="listbox" aria-expanded="false" aria-controls="${strategy.id}-dd-menu">
          <span class="nn-dd-label" id="${strategy.id}-dd-label">${initialLabel}</span>
          <svg class="nn-caret" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
        </button>
        <ul class="nn-dd-menu" id="${strategy.id}-dd-menu" role="listbox" hidden>
          <li class="nn-dd-search" role="presentation">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="20" y1="20" x2="16.65" y2="16.65"/></svg>
            <input type="search" placeholder="Search language..." aria-label="Search languages">
          </li>
          ${itemsHtml}
        </ul>
      </div>
      <select id="${strategy.id}-select" style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none;">
        ${nativeOptions}
      </select>
    </div>`;
}

// Recency preset markup (Today / Week / Month / Custom + slider).
function recencyPresetsMarkup(strategy) {
  // Read configured max-days default (7 = Month).
  const minVal = Math.max(0, Number(strategy.min) || 0);
  const maxVal = Math.max(minVal + 1, Number(strategy.max) || 30);
  const defaultMaxValue = Number.isFinite(Number(strategy.defaultMaxValue))
    ? Math.max(minVal, Math.min(maxVal, Math.round(Number(strategy.defaultMaxValue))))
    : Math.min(maxVal, 7);

  const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
    ? strategy.ticks
    : [0, 1, 3, 7, 14, 30];
  const sliderScale = getReadershipSliderScale(ticks, minVal, maxVal);
  const defaultMaxPosition = readershipToSliderPosition(defaultMaxValue, minVal, maxVal, ticks);

  // Pick the default preset based on defaultMaxValue.
  let initialPreset = 'month';
  if (defaultMaxValue <= 0) initialPreset = 'today';
  else if (defaultMaxValue <= 7) initialPreset = 'week';
  else if (defaultMaxValue <= 30) initialPreset = 'month';
  else initialPreset = 'custom';

  const presets = [
    { id: 'today',  label: 'Today', days: 0 },
    { id: 'week',   label: 'Week',  days: 7 },
    { id: 'month',  label: 'Month', days: 30 },
    { id: 'custom', label: 'Custom', days: defaultMaxValue },
  ];

  const presetButtons = presets.map((p) => `
    <label class="nn-preset ${p.id === initialPreset ? 'is-selected' : ''}" data-preset="${p.id}" data-days="${p.days}">
      <input type="radio" name="${strategy.id}-preset" value="${p.id}" ${p.id === initialPreset ? 'checked' : ''}>
      <span class="nn-fr-icon nn-fr-icon--${p.id}" aria-hidden="true"></span>
      <span>${p.label}</span>
    </label>`).join('');

  const ticksHtml = ticks.map((tick, idx) => {
    const numericTick = Math.max(minVal, Math.min(maxVal, Number(tick) || 0));
    const leftPercent = (idx / Math.max(1, ticks.length - 1)) * 100;
    return `<span style="left:${leftPercent}%;">${formatReadershipTick(numericTick)}</span>`;
  }).join('');

  const showCustom = initialPreset === 'custom';
  const readout = `Last ${formatReadershipNumber(defaultMaxValue)} ${defaultMaxValue === 1 ? 'day' : 'days'}`;

  return `
    <div class="nn-presets" id="${strategy.id}-presets" role="radiogroup" aria-label="Recency presets">
      ${presetButtons}
    </div>
    <div class="nn-recency-slider" id="${strategy.id}-slider-shell"
         style="display:${showCustom ? 'block' : 'none'};">
      <div class="nn-range-readout">
        <span class="nn-range-caption">Recency range</span>
        <strong id="${strategy.id}-value">${readout}</strong>
      </div>
      <div class="readership-dual-slider" id="${strategy.id}-slider-shell-inner">
        <div class="readership-dual-slider-track"></div>
        <div id="${strategy.id}-fill" class="readership-dual-slider-fill"></div>
        <input type="range" class="readership-dual-range" id="${strategy.id}-range-min"
          min="0" max="${sliderScale}" step="1" value="${readershipToSliderPosition(minVal, minVal, maxVal, ticks)}" style="z-index:5;" aria-label="Newest article age in days" />
        <input type="range" class="readership-dual-range" id="${strategy.id}-range-max"
          min="0" max="${sliderScale}" step="1" value="${defaultMaxPosition}" style="z-index:6;" aria-label="Oldest article age in days" />
      </div>
      <div class="nn-slider-ticks">${ticksHtml}</div>
    </div>`;
}

// Audience range markup (slider without ticks/numbers, concept ends, floating value).
function audienceRangeMarkup(strategy) {
  const min = Math.max(0, Number(strategy.min) || 0);
  const max = Math.max(min + 1, Number(strategy.max) || 20000000);
  const defaultMinValue = Number.isFinite(Number(strategy.defaultValue))
    ? Math.max(min, Math.min(max, Math.round(Number(strategy.defaultValue))))
    : min;
  const defaultMaxValue = Number.isFinite(Number(strategy.defaultMaxValue))
    ? Math.max(defaultMinValue, Math.min(max, Math.round(Number(strategy.defaultMaxValue))))
    : max;

  const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
    ? strategy.ticks
    : [0, 50000, 100000, 250000, 500000, 1000000, 2000000, 5000000, 10000000, 20000000];
  const sliderScale = getReadershipSliderScale(ticks, min, max);
  const defaultMinPosition = readershipToSliderPosition(defaultMinValue, min, max, ticks);
  const defaultMaxPosition = readershipToSliderPosition(defaultMaxValue, min, max, ticks);

  const readout = `${formatReadershipNumber(defaultMinValue)} – ${formatReadershipNumber(defaultMaxValue)} /day`;

  return `
    <div class="nn-range-wrap" id="${strategy.id}-slider-shell" data-audience-custom>
      <div class="nn-range-readout">
        <strong id="${strategy.id}-value">${readout}</strong>
      </div>
      <div class="readership-dual-slider" id="${strategy.id}-slider-shell-inner">
        <div class="readership-dual-slider-track"></div>
        <div id="${strategy.id}-fill" class="readership-dual-slider-fill"></div>
        <input type="range" class="readership-dual-range" id="${strategy.id}-range-min"
          min="0" max="${sliderScale}" step="1" value="${defaultMinPosition}" style="z-index:5;" />
        <input type="range" class="readership-dual-range" id="${strategy.id}-range-max"
          min="0" max="${sliderScale}" step="1" value="${defaultMaxPosition}" style="z-index:6;" />
        <div class="nn-slider-float nn-slider-float--min" id="${strategy.id}-float-min" role="status" aria-live="polite"></div>
        <div class="nn-slider-float nn-slider-float--max" id="${strategy.id}-float-max" role="status" aria-live="polite"></div>
      </div>
      <div class="nn-slider-ends" aria-hidden="true">
        <span class="nn-slider-ends-min">Smaller publishers</span>
        <span class="nn-slider-ends-max">Global publishers</span>
      </div>
      <div class="nn-range-meta">
        <label class="nn-no-upper-limit">
          <input type="checkbox" id="${strategy.id}-no-upper-limit">
          <span>No upper limit</span>
        </label>
        <span class="nn-matched-pub" id="${strategy.id}-matched-count">
          <span id="${strategy.id}-matched-text" class="nn-matched-pub-text">Calculating…</span>
        </span>
      </div>
    </div>`;
}

// Status pill — small colored chip showing the current selection next to the row label.
// Strategy-specific icon glyph (Apple/Linear-style: tiny colored dot or emoji).
const STRATEGY_STATUS_PILLS = {
  'source-language':       { modifier: 'lang',     emoji: '' },
  'factuality':            { modifier: 'reli',     emoji: '✓' },
  'readership-min-daily':  { modifier: 'audience', emoji: '🌍' },
  'news-recency-days':     { modifier: 'fresh',    emoji: '🕒' },
  'presentation-language': { modifier: 'lang',     emoji: '✍️' },
};

function strategyCardMarkup(strategy) {
  const showToggle = usesStrategyToggle(strategy);
  const checked = !!strategy.defaultChecked;

  // Per-strategy helper / hint text — keeps each row scannable without adding cards.
  const helperText = {
    'search-pubmed':         'Search trusted journalism.',
    'source-language':       'Languages articles must be written in.',
    'factuality':            'Choose publisher factuality. This does not grade individual articles.',
    'readership-min-daily':  'Filter by estimated daily readers. This is a size proxy, not a quality score.',
    'news-recency-days':     'Set how recently articles were published. Broaden this for older stories.',
    'presentation-language': 'Write the final answer in…',
  }[strategy.id] || '';

  let body = '';
  if (strategy.id === 'readership-min-daily') {
    body = segmentedMarkup(strategy) + audienceRangeMarkup(strategy);
  } else if (strategy.id === 'news-recency-days') {
    body = recencyPresetsMarkup(strategy);
  } else if (strategy.id === 'presentation-language') {
    body = singleSelectDropdownMarkup(strategy);
  } else if (strategy.type === 'range') {
    body = rangeMarkup(strategy);
  } else if (strategy.type === 'multi-select' || strategy.id === 'source-language') {
    body = languageDropdownMarkup(strategy);
  } else if (strategy.type === 'select') {
    body = segmentedMarkup(strategy);
  } else if (strategy.type === 'file-upload') {
    body = `
      <div id="${strategy.id}-area">
        <input type="file" id="${strategy.id}-file-input" accept="${strategy.accept || '.pdf'}" style="display:none;" multiple>
        <div id="${strategy.id}-drop-area" class="file-upload-area" style="width:100%;min-height:120px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;padding:16px;border:1.5px dashed var(--nn-divider);border-radius:var(--radius-sm);cursor:pointer;background:rgba(15,23,42,0.02);transition:160ms ease;">
          <button type="button" onclick="document.getElementById('${strategy.id}-file-input').click()" class="file-upload-button" style="background:var(--nn-accent);color:#FFFFFF;border:none;padding:8px 16px;border-radius:8px;font-weight:600;cursor:pointer;font-size:13px;">Choose PDF files</button>
          <span style="font-size:12px;color:var(--nn-text-muted);">or drag &amp; drop here</span>
        </div>
        <div id="${strategy.id}-file-list" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;"></div>
      </div>`;
  } else if (strategy.type === 'text-input') {
    body = `
      <div>
        <input type="text" id="${strategy.id}-input" placeholder="${strategy.tooltip || ''}" class="strategy-text-input" style="width:100%;padding:10px 14px;border:1px solid var(--nn-divider);border-radius:var(--radius-sm);font-size:14px;background:#FFFFFF;">
      </div>`;
  }

  const statusPillInfo = STRATEGY_STATUS_PILLS[strategy.id];
  // Plain current-selection line (Apple Settings style — small secondary text, not a pill).
  const statusPillHtml = '';

  const titleRow = `
    <div class="nn-row-head">
      <div class="nn-row-title-block">
        <div class="nn-row-title" ${strategy.tooltip ? `tabindex="0" aria-describedby="${strategy.id}-tip"` : ''}>
          <span class="nn-row-label nn-row-label--strong">${strategy.label}</span>
          ${tooltipMarkup(strategy.tooltip)}
        </div>
        <p class="nn-row-current"><span class="nn-row-current-label">Current</span><span class="nn-row-current-value" id="${strategy.id}-status" data-initial="${statusPillInfo ? escapeHtml(defaultStatusLabel(strategy)) : ''}">${statusPillInfo ? escapeHtml(defaultStatusLabel(strategy)) : ''}</span></p>
        ${helperText ? `<p class="nn-row-helper">${helperText}</p>` : ''}
      </div>
      ${showToggle ? `<div class="nn-row-toggle">${toggleSwitchMarkup(strategy.id, checked)}</div>` : ''}
    </div>
  `;

  return `
    <div class="nn-row" data-strategy-id="${strategy.id}">
      ${titleRow}
      ${body ? `<div id="${strategy.id}-select-container" class="nn-row-body" style="${showToggle && !checked ? 'display:none;' : ''}">${body}</div>` : ''}
    </div>`;
}

// Initial label for each row's status pill (updated live as user changes filters).
function defaultStatusLabel(strategy) {
  switch (strategy.id) {
    case 'source-language': {
      const dv = Array.isArray(strategy.defaultValue) ? strategy.defaultValue : [strategy.defaultValue];
      const first = dv.find(v => v && v !== 'default');
      if (!first) return 'Auto';
      return String(first).charAt(0).toUpperCase() + String(first).slice(1);
    }
    case 'factuality': {
      const v = String(strategy.defaultValue || 'high_or_very_high');
      const map = {
        very_high: 'Very High',
        high: 'High',
        high_or_very_high: 'High + Very High',
        mixed: 'Mixed',
        low: 'Low',
      };
      return map[v] || 'Recommended';
    }
    case 'readership-min-daily': {
      return 'Global';
    }
    case 'news-recency-days': {
      return 'Week';
    }
    case 'presentation-language': {
      const v = String(strategy.defaultValue || 'default');
      return v === 'default' ? 'Default' : v.charAt(0).toUpperCase() + v.slice(1);
    }
    default:
      return '';
  }
}

/**
 * Generates HTML for the search strategy selection UI
 * @param {string} question - The user's question
 * @returns {string} HTML string for the search strategy selection UI
 */
function generateSearchStrategyHTML(question) {
  injectStrategyStyles();

  const visible = searchStrategies.filter(s => s.visible);
  const sections = ['content', 'discovery', 'response'];

  const sectionsHtml = sections.map(secId => {
    const items = visible.filter(s => strategySectionFor(s.id) === secId);
    if (items.length === 0) return '';
    return `
      <section class="nn-section" data-section="${secId}">
        <h2 class="nn-section-label">${SECTION_TITLES[secId]}</h2>
        <div class="nn-section-rows">
          ${items.map(s => strategyCardMarkup(s)).join('')}
        </div>
      </section>`;
  }).join('');

  const questionPill = (question && String(question).trim())
    ? `<div class="nn-question-pill" title="${escapeHtml(question)}">
         <span class="nn-question-pill-label">Current Query</span>
         <span class="nn-question-pill-text">${escapeHtml(question)}</span>
       </div>`
    : '';

  return `
    <div class="nn-strategy-modal" id="nn-strategy-modal">
      <header class="nn-modal-header">
        <div class="nn-modal-header-icon">
          <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
        </div>
        <div>
          <div class="nn-modal-title">Make the<br>search yours<span>.</span></div>
          <div class="nn-modal-subtitle">Choose the boundaries. NewsNerd does the reading.</div>
        </div>
        ${questionPill}
      </header>
      <div class="nn-modal-body">
        ${sectionsHtml}
      </div>
      <div class="nn-modal-footer">
        <div class="nn-refine-receipt" id="nn-refine-receipt" role="status" aria-live="polite">Recommended scope</div>
        <button type="button" class="nn-refine-reset" id="nn-refine-reset" title="Restore the recommended source, freshness and audience filters">Reset filters</button>
        <div class="nn-footer-hint">
          <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M12 8v0M12 11v6"/></svg>
          Settings saved automatically.
        </div>
        <button type="button" id="confirm-submit" class="nn-cta">
          <svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
          <span class="nn-cta-label">Run Search</span>
        </button>
      </div>
    </div>`;
}

// "english" + ["english", "spanish"] → "English" or "English (+1)"
function formatSelectedLanguageLabel(selectedValues, options) {
    const values = (selectedValues || []).map((v) => String(v || '').trim()).filter(Boolean);
    if (values.length === 0) return 'None selected';
    const labelFor = (val) => {
        const opt = (options || []).find((o) => (typeof o === 'string' ? o : o?.value) === val);
        if (!opt) return val.charAt(0).toUpperCase() + val.slice(1);
        const label = typeof opt === 'string' ? opt : (opt.label || opt.value);
        return String(label).charAt(0).toUpperCase() + String(label).slice(1);
    };
    const first = labelFor(values[0]);
    return values.length === 1 ? first : `${first} (+${values.length - 1})`;
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Sets up event listeners for the search strategy UI
 * @param {string} question - The user's question
 */
function setupSearchStrategyEventListeners(question) {
  searchStrategies.forEach(strategy => {
    if (!strategy.visible) return;

    const checkbox = document.getElementById(strategy.id);
    const showToggle = usesStrategyToggle(strategy);
    const card = document.querySelector(`[data-strategy-id="${strategy.id}"]`);

    const setStrategyContainerVisibility = (isChecked) => {
      const selectContainer = document.getElementById(`${strategy.id}-select-container`);
      if (selectContainer) selectContainer.style.display = isChecked ? 'block' : 'none';
      const area = document.getElementById(`${strategy.id}-area`);
      if (area) area.style.display = isChecked ? 'block' : 'none';
      if (card) card.classList.toggle('is-active', isChecked);
      if (strategy.type === 'range' && strategy.id === 'readership-min-daily') {
        scheduleReadershipMatchedSourceCountRefresh(0);
      }
      updateSummaryFor(strategy);
    };

    if (showToggle) {
      if (!checkbox) return;
      checkbox.addEventListener('change', (e) => {
        setStrategyContainerVisibility(Boolean(e.target.checked));
      });
      setStrategyContainerVisibility(Boolean(checkbox.checked));
    } else {
      setStrategyContainerVisibility(true);
    }

    // Segmented control wiring (covers factuality and any future select-type strategies)
    if (strategy.type === 'select' && strategy.id !== 'source-language' && strategy.id !== 'presentation-language') {
      const segRoot = document.getElementById(`${strategy.id}-segmented`);
      const nativeSelect = document.getElementById(`${strategy.id}-select`);
      if (segRoot && nativeSelect) {
        segRoot.addEventListener('click', (e) => {
          const btn = e.target.closest('button[data-value]');
          if (!btn) return;
          segRoot.querySelectorAll('button').forEach(b => b.classList.remove('is-selected'));
          btn.classList.add('is-selected');
          const segValue = btn.dataset.value;
          // Map segmented value to underlying factuality bucket and show/hide the Advanced disclosure.
          if (strategy.id === 'factuality') {
            const segToBucket = {
              'recommended': 'high_or_very_high',
              'strict':      'very_high',
              'custom':      null,
            };
            const advShell = document.getElementById(`${strategy.id}-advanced-shell`);
            const bucket = segToBucket[segValue];
            if (segValue === 'custom') {
              if (advShell) {
                advShell.style.display = 'block';
                advShell.setAttribute('open', '');
              }
              // Pick whatever's currently checked in the advanced block, else default to the first custom option.
              const checkedAdv = document.querySelector(`input[name="${strategy.id}-advanced"]:checked`);
              nativeSelect.value = checkedAdv ? checkedAdv.value : (advShell?.querySelector('input[type="radio"]')?.value || 'high_or_very_high');
            } else {
              if (advShell) advShell.style.display = 'none';
              nativeSelect.value = bucket || 'high_or_very_high';
            }
          } else if (strategy.id === 'readership-min-daily') {
            // Every named preset previews its actual min/max on the same range rail.
            const audienceWrap = document.getElementById(`${strategy.id}-slider-shell`);
            const minThumb = document.getElementById(`${strategy.id}-range-min`);
            const maxThumb = document.getElementById(`${strategy.id}-range-max`);
            const upper = document.getElementById(`${strategy.id}-no-upper-limit`);
            const bucketToRange = {
              local: [0, 50000], regional: [50000, 250000],
              national: [250000, 1000000], global: [1000000, 20000000],
            };
            if (audienceWrap && minThumb && maxThumb) {
              const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length
                ? strategy.ticks : [0, 50000, 100000, 250000, 500000, 1000000, 2000000, 5000000, 10000000, 20000000];
              const min = Math.max(0, Number(strategy.min) || 0);
              const max = Math.max(min + 1, Number(strategy.max) || 20000000);
              if (segValue !== 'custom' && !audienceWrap.dataset.presetPreview) {
                audienceWrap.dataset.customMin = minThumb.value;
                audienceWrap.dataset.customMax = maxThumb.value;
                audienceWrap.dataset.customUnlimited = upper?.checked ? 'true' : 'false';
              }
              if (segValue === 'custom') {
                minThumb.value = audienceWrap.dataset.customMin ?? minThumb.value;
                maxThumb.value = audienceWrap.dataset.customMax ?? maxThumb.value;
                if (upper) upper.checked = audienceWrap.dataset.customUnlimited === 'true';
                audienceWrap.dataset.presetPreview = '';
              } else {
                const [low, high] = bucketToRange[segValue] || bucketToRange.global;
                minThumb.value = String(readershipToSliderPosition(low, min, max, ticks));
                maxThumb.value = String(readershipToSliderPosition(high, min, max, ticks));
                if (upper) upper.checked = false;
                audienceWrap.dataset.presetPreview = segValue;
              }
              const isCustom = segValue === 'custom';
              for (const thumb of [minThumb, maxThumb]) {
                thumb.disabled = !isCustom;
                thumb.tabIndex = isCustom ? 0 : -1;
              }
              if (upper) upper.disabled = !isCustom;
              audienceWrap.classList.toggle('is-preview', !isCustom);
              audienceWrap.style.display = 'block';
              audienceWrap.dispatchEvent(new Event('nn-audience-preset'));
              scheduleReadershipMatchedSourceCountRefresh(0);
            }
            nativeSelect.value = segValue;
          } else {
            nativeSelect.value = segValue;
          }
          nativeSelect.dispatchEvent(new Event('change', { bubbles: true }));
          updateSummaryFor(strategy);
          updateStatusPillFor(strategy);
        });
      }

      // Factuality Advanced radios
      if (strategy.id === 'factuality') {
        const advRoot = document.getElementById(`${strategy.id}-advanced-body`);
        if (advRoot) {
          advRoot.addEventListener('change', (e) => {
            const r = e.target;
            if (!r || r.type !== 'radio') return;
            nativeSelect.value = r.value;
            nativeSelect.dispatchEvent(new Event('change', { bubbles: true }));
            updateSummaryFor(strategy);
          });
        }
      }
    }

    // Multi-select dropdown wiring (source-language)
    if (strategy.type === 'multi-select' || strategy.id === 'source-language') {
      setupDropdownFor(strategy, { multi: true });
    }

    // Single-select dropdown wiring (presentation-language)
    if (strategy.id === 'presentation-language' && strategy.type === 'select') {
      setupDropdownFor(strategy, { multi: false });
    }

    updateSummaryFor(strategy);
  });

  // Always refresh presentation choices on render.
  refreshPresentationLanguageChoices();
  searchStrategies.forEach((strategy) => {
    if (strategy.visible && ['readership-min-daily', 'news-recency-days'].includes(strategy.id)) {
      setupReadershipSlider(strategy);
      if (strategy.id === 'readership-min-daily') {
        const selected = document.querySelector('#readership-min-daily-segmented button.is-selected');
        selected?.click();
      }
      // After slider initializes, push the formatted range text into the card summary
      updateSummaryFor(strategy);
    }
  });

  // Recency presets (radio group)
  const recencyStrategy = searchStrategies.find((s) => s.id === 'news-recency-days' && s.visible);
  if (recencyStrategy) {
    setupRecencyPresets(recencyStrategy);
  }

  // Compact receipt: current filter names, not a claim of source coverage.
  const receipt = document.getElementById('nn-refine-receipt');
  const reset = document.getElementById('nn-refine-reset');
  const updateReceipt = () => {
    if (!receipt) return;
    const name = id => document.getElementById(`${id}-status`)?.textContent?.trim();
    const parts = [name('source-language'), name('factuality'), name('readership-min-daily'), name('news-recency-days')].filter(Boolean);
    receipt.textContent = parts.length ? parts.join(' · ') : 'Recommended scope';
  };
  document.getElementById('nn-strategy-modal')?.addEventListener('change', updateReceipt);
  document.getElementById('nn-strategy-modal')?.addEventListener('click', () => window.setTimeout(updateReceipt, 0));
  updateReceipt();
  reset?.addEventListener('click', () => {
    // Use the same UI event paths as manual selection so category, range and
    // hidden-control state stay in sync. Keep the current question untouched.
    const chooseSegment = (id, value) => {
      const button = [...document.querySelectorAll(`#${id}-segmented button[data-value]`)]
        .find(item => item.dataset.value === value);
      button?.click();
    };
    chooseSegment('readership-min-daily', 'global');
    chooseSegment('factuality', 'recommended');
    const recency = searchStrategies.find(item => item.id === 'news-recency-days');
    if (recency) {
      const defaultDays = Number(recency.defaultMaxValue) || 7;
      const preset = [...document.querySelectorAll('#news-recency-days-presets .nn-preset')]
        .find(item => Number(item.dataset.days) === defaultDays);
      preset?.click();
    }
    const language = searchStrategies.find(item => item.id === 'source-language');
    if (language) {
      const defaults = new Set((language.defaultValue || ['english']).map(String));
      document.querySelectorAll('#source-language-select-container input[name="source-language-choices"]').forEach(input => {
        if (input.checked !== defaults.has(input.value)) {
          input.checked = defaults.has(input.value);
          input.dispatchEvent(new Event('change', {bubbles: true}));
        }
      });
    }
    searchStrategies.filter(item => item.visible).forEach(updateSummaryFor);
    updateReceipt();
  });

  // Submit button event listener
  document.getElementById('confirm-submit').addEventListener('click', async () => {
    const submitButton = document.getElementById('confirm-submit');
    if (!submitButton || submitButton.dataset.loading === 'true') {
      return;
    }

    submitButton.dataset.loading = 'true';
    submitButton.disabled = true;
    const labelEl = submitButton.querySelector('.nn-cta-label') || submitButton;
    const originalLabel = labelEl.textContent;
    labelEl.textContent = 'Running…';
    submitButton.classList.add('submitting');

    // Once the search starts, hide the Refine Search body so the answer
    // area is the focus. The toggle button stays visible so the user can
    // re-open it to tweak settings before re-running.
    try {
      if (typeof window.collapseRefineSection === 'function') {
        window.collapseRefineSection();
      } else {
        const section = document.getElementById('nn-refine');
        if (section && section.getAttribute('aria-expanded') === 'true') {
          section.setAttribute('aria-expanded', 'false');
          const toggle = document.getElementById('nn-refine-toggle');
          if (toggle) toggle.setAttribute('aria-expanded', 'false');
        }
      }
    } catch (_) { /* non-fatal */ }

    try {
      await handleProcessQuery(question);
    } finally {
      submitButton.dataset.loading = 'false';
      submitButton.disabled = false;
      labelEl.textContent = originalLabel;
      submitButton.classList.remove('submitting');
    }
  });

  setupFileUploadHandlers();
}

// Dropdown widget — used by source-language (multi) and presentation-language (single).
function setupDropdownFor(strategy, opts) {
  const multi = !!opts.multi;
  const root = document.getElementById(`${strategy.id}-dd`);
  if (!root) return;
  const trigger = root.querySelector('.nn-dd-trigger');
  const menu = root.querySelector('.nn-dd-menu');
  const searchInput = root.querySelector('.nn-dd-search input[type="search"]');

  function close() {
    if (!menu) return;
    menu.hidden = true;
    menu.style.top = ''; menu.style.bottom = ''; menu.style.maxHeight = '';
    if (trigger) trigger.setAttribute('aria-expanded', 'false');
  }
  function open() {
    if (!menu) return;
    // One menu at a time: avoid stacked lists trapping controls underneath.
    document.querySelectorAll('.nn-dd-menu:not([hidden])').forEach((other) => {
      if (other !== menu) { other.hidden = true; other.style.top = ''; other.style.bottom = ''; other.style.maxHeight = ''; other.closest('.nn-dd')?.querySelector('.nn-dd-trigger')?.setAttribute('aria-expanded','false'); }
    });
    menu.hidden = false;
    if (trigger) trigger.setAttribute('aria-expanded', 'true');
    // Keep the menu within the visible scrollable Refine dialog.
    const dialog = root.closest('#nn-refine');
    if (dialog && trigger) {
      trigger.scrollIntoView({block:'center', behavior:'instant'});
      const spaceBelow = dialog.getBoundingClientRect().bottom - trigger.getBoundingClientRect().bottom;
      const spaceAbove = trigger.getBoundingClientRect().top - dialog.getBoundingClientRect().top;
      const menuHeight = Math.min(menu.scrollHeight, 280);
      const above = spaceBelow < menuHeight + 16 && spaceAbove > spaceBelow;
      menu.style.top = above ? 'auto' : '';
      menu.style.bottom = above ? 'calc(100% + 6px)' : '';
      menu.style.maxHeight = Math.max(120, Math.min(280, (above ? spaceAbove : spaceBelow) - 22)) + 'px';
    }
  }
  function toggle() {
    if (!menu) return;
    if (menu.hidden) open(); else close();
  }

  if (trigger) trigger.addEventListener('click', (e) => { e.stopPropagation(); toggle(); });

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      const q = String(e.target.value || '').trim().toLowerCase();
      const items = menu ? menu.querySelectorAll('li[role="option"]') : [];
      items.forEach((li) => {
        const text = (li.textContent || '').trim().toLowerCase();
        li.style.display = (!q || text.indexOf(q) !== -1) ? '' : 'none';
      });
    });
    // Don't let search-input clicks bubble up and close the menu via document listener.
    searchInput.addEventListener('click', (e) => e.stopPropagation());
  }

  if (menu) {
    menu.addEventListener('change', (e) => {
      const input = e.target;
      if (!input) return;
      const li = input.closest('li[role="option"]');
      if (!li) return;
      li.setAttribute('aria-selected', input.checked ? 'true' : 'false');

      if (!multi) {
        // Uncheck siblings, close menu
        menu.querySelectorAll('input[type="radio"]').forEach((other) => {
          if (other !== input) {
            other.checked = false;
            const oLi = other.closest('li[role="option"]');
            if (oLi) oLi.setAttribute('aria-selected', 'false');
          }
        });
        // Keep the closed-state label in sync with the selection
        const labelText = (li.textContent || '').trim();
        const lblEl = document.getElementById(`${strategy.id}-dd-label`);
        if (lblEl && labelText) lblEl.textContent = labelText;
        // For presentation-language we also update the hidden native <select>.
        const nativeSelect = document.getElementById(`${strategy.id}-select`);
        if (nativeSelect) {
          nativeSelect.value = input.value;
          nativeSelect.dispatchEvent(new Event('change', { bubbles: true }));
        }
        // Close menu after a small delay so the user sees the selection.
        setTimeout(close, 120);
      }
      updateSummaryFor(strategy);
      updateStatusPillFor(strategy);
    });
    // Stop click-bubble inside menu from closing it.
    menu.addEventListener('click', (e) => e.stopPropagation());
  }

  // Close on outside click
  document.addEventListener('click', (e) => {
    if (!root.contains(e.target)) close();
  });

  // Close on Escape
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') close();
  });
}

// Recency presets (Today / Week / Month / Custom) — drives max value of slider.
function setupRecencyPresets(strategy) {
  const presetsRoot = document.getElementById(`${strategy.id}-presets`);
  const sliderShell = document.getElementById(`${strategy.id}-slider-shell`);
  if (!presetsRoot) return;

  const minVal = Math.max(0, Number(strategy.min) || 0);
  const maxVal = Math.max(minVal + 1, Number(strategy.max) || 30);
  const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
    ? strategy.ticks
    : [0, 1, 3, 7, 14, 30];

  function setPreset(presetId, days) {
    // Toggle selected state
    presetsRoot.querySelectorAll('.nn-preset').forEach((lbl) => {
      lbl.classList.toggle('is-selected', lbl.dataset.preset === presetId);
    });
    // Toggle slider visibility
    if (sliderShell) sliderShell.style.display = (presetId === 'custom') ? 'block' : 'none';

    if (presetId !== 'custom') {
      // Presets always start at "now": Today = 0–0, Week = 0–7, Month = 0–30.
      // Reset the min handle too, or a leftover custom min would leak in.
      const minRangeEl = document.getElementById(`${strategy.id}-range-min`);
      if (minRangeEl) {
        minRangeEl.value = String(readershipToSliderPosition(minVal, minVal, maxVal, ticks));
      }
      // Push the days value into the slider max range input (range-max carries the value).
      const position = readershipToSliderPosition(Math.round(days), minVal, maxVal, ticks);
      const maxRangeEl = document.getElementById(`${strategy.id}-range-max`);
      if (maxRangeEl) {
        maxRangeEl.value = String(position);
        // Trigger input event so readout + summary update.
        maxRangeEl.dispatchEvent(new Event('input', { bubbles: true }));
      }
    }
    updateSummaryFor(strategy);
    updateStatusPillFor(strategy);
  }

  presetsRoot.addEventListener('change', (e) => {
    const input = e.target;
    if (!input || input.type !== 'radio') return;
    const lbl = input.closest('label.nn-preset');
    if (!lbl) return;
    const days = Math.max(0, Number(lbl.dataset.days) || 0);
    setPreset(lbl.dataset.preset, days);
  });

  // Also support clicking anywhere on a preset label.
  presetsRoot.addEventListener('click', (e) => {
    const lbl = e.target.closest('label.nn-preset');
    if (!lbl) return;
    const radio = lbl.querySelector('input[type="radio"]');
    if (!radio || radio.checked) return;
    radio.checked = true;
    const days = Math.max(0, Number(lbl.dataset.days) || 0);
    setPreset(lbl.dataset.preset, days);
  });
}

// Summary text updater (small text shown on the right of each card).
function updateSummaryFor(strategy) {
  const el = document.getElementById(`${strategy.id}-summary`);
  if (!el) return;

  try {
    // Recency preset summary: read selected preset label.
    if (strategy.id === 'news-recency-days') {
      const selectedPreset = document.querySelector(
        `#${strategy.id}-presets .nn-preset.is-selected`
      );
      if (selectedPreset) {
        const presetId = selectedPreset.dataset.preset || 'custom';
        if (presetId === 'custom') {
          const maxRangeEl = document.getElementById(`${strategy.id}-range-max`);
          const minVal = Math.max(0, Number(strategy.min) || 0);
          const maxVal = Math.max(minVal + 1, Number(strategy.max) || 30);
          const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
            ? strategy.ticks
            : [0, 1, 3, 7, 14, 30];
          const days = maxRangeEl
            ? sliderPositionToReadership(Number(maxRangeEl.value) || 0, minVal, maxVal, ticks)
            : 0;
          el.textContent = `Last ${formatReadershipNumber(days)} ${days === 1 ? 'day' : 'days'}`;
        } else {
          const labelEl = selectedPreset.querySelector('span');
          el.textContent = labelEl ? labelEl.textContent : presetId;
        }
        return;
      }
    }

    // Multi-select dropdown summary (source-language).
    if (strategy.type === 'multi-select' || strategy.id === 'source-language') {
      const checked = document.querySelectorAll(
        `#${strategy.id}-select-container input[name="${strategy.id}-choices"]:checked`
      );
      const values = Array.from(checked).map(cb => cb.value);
      const labelEl = document.getElementById(`${strategy.id}-dd-label`);
      const triggerLabel = formatSelectedLanguageLabel(values, strategy.options);
      if (labelEl) labelEl.textContent = triggerLabel;
      el.textContent = triggerLabel;
      return;
    }

    // Presentation-language single-select dropdown.
    if (strategy.id === 'presentation-language') {
      const checked = document.querySelector(
        `#${strategy.id}-select-container input[name="${strategy.id}-choices"]:checked`
      );
      let label = 'Default (English)';
      if (checked) {
        const li = checked.closest('li[role="option"]');
        const txt = li ? li.querySelector('span:last-child') : null;
        label = txt ? txt.textContent.trim() : (checked.value || label);
      }
      const lblEl = document.getElementById(`${strategy.id}-dd-label`);
      if (lblEl) lblEl.textContent = label;
      el.textContent = label;
      return;
    }

    // Factuality segmented + advanced.
    if (strategy.id === 'factuality') {
      const segButtons = document.querySelectorAll(`#${strategy.id}-segmented button.is-selected`);
      const segLabel = segButtons.length
        ? segButtons[0].textContent.trim()
        : 'Recommended';
      el.textContent = segLabel;
      return;
    }

    // Generic segmented control fallback (other future select-type strategies).
    if (strategy.type === 'select' && strategy.id !== 'source-language' && strategy.id !== 'presentation-language') {
      const sel = document.getElementById(`${strategy.id}-select`);
      if (sel) {
        const opt = sel.options[sel.selectedIndex];
        el.textContent = opt ? opt.textContent : '';
      }
      return;
    }

    // Range slider summary (readership + recency fallback).
    if (strategy.type === 'range') {
      const valEl = document.getElementById(`${strategy.id}-value`);
      if (valEl) el.textContent = valEl.textContent;
      return;
    }
  } catch (e) { /* non-fatal */ }
}

// Update the colored status pill next to each row label based on current selection.
function updateStatusPillFor(strategy) {
  const pill = document.getElementById(`${strategy.id}-status`);
  if (!pill) return;
  try {
    let label = '';
    if (strategy.id === 'readership-min-daily') {
      const seg = document.querySelector(`#${strategy.id}-segmented button.is-selected`);
      const segValue = seg ? seg.dataset.value : 'global';
      label = ({
        local: 'Local', regional: 'Regional', national: 'National',
        global: 'Global', custom: 'Custom range',
      })[segValue] || 'Global';
    } else if (strategy.id === 'factuality') {
      const seg = document.querySelector(`#${strategy.id}-segmented button.is-selected`);
      const segValue = seg ? seg.dataset.value : 'recommended';
      label = ({
        recommended: 'Recommended', strict: 'Strict', custom: 'Custom',
      })[segValue] || 'Recommended';
    } else if (strategy.id === 'news-recency-days') {
      const sel = document.querySelector(`#${strategy.id}-presets .nn-preset.is-selected`);
      const presetId = sel ? (sel.dataset.preset || 'week') : 'week';
      label = ({
        today: 'Today', week: 'Week', month: 'Month', custom: 'Custom',
      })[presetId] || 'Week';
    } else if (strategy.id === 'source-language') {
      const checked = document.querySelectorAll(`#${strategy.id}-select-container input[name="${strategy.id}-choices"]:checked`);
      const count = checked.length;
      const firstVal = checked.length ? checked[0].value : 'english';
      const first = String(firstVal).charAt(0).toUpperCase() + String(firstVal).slice(1);
      label = count <= 1 ? first : `${first} (+${count - 1})`;
    } else if (strategy.id === 'presentation-language') {
      const checked = document.querySelector(`#${strategy.id}-select-container input[name="${strategy.id}-choices"]:checked`);
      const val = checked ? checked.value : 'default';
      label = val === 'default' ? 'Default (auto)' : (String(val).charAt(0).toUpperCase() + String(val).slice(1));
    }
    pill.textContent = label;
  } catch (e) { /* non-fatal */ }
}

/**
 * Sets up file upload handlers for all file upload strategies
 */
function setupFileUploadHandlers() {
  searchStrategies.forEach(strategy => {
    if (strategy.type !== 'file-upload' || !strategy.visible) return;

    const fileInput = document.getElementById(`${strategy.id}-file-input`);
    const dropArea = document.getElementById(`${strategy.id}-drop-area`);
    const fileList = document.getElementById(`${strategy.id}-file-list`);

    if (!fileInput || !dropArea || !fileList) return;

    fileInput.addEventListener('change', (e) => handleFileSelect(e, strategy, fileList));

    dropArea.addEventListener('dragover', (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropArea.style.borderColor = 'var(--accent-text-color, #007bff)';
      dropArea.style.boxShadow = '0 8px 24px rgba(0, 123, 255, 0.2), 0 0 0 1px var(--accent-text-color, #007bff), inset 0 1px 0 rgba(255, 255, 255, 0.4)';
    });

    dropArea.addEventListener('dragleave', (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropArea.style.borderColor = 'var(--accent-border-color, rgba(0, 123, 255, 0.3))';
      dropArea.style.boxShadow = '0 4px 16px rgba(0, 0, 0, 0.1), 0 0 0 1px rgba(255, 255, 255, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.3)';
    });

    dropArea.addEventListener('drop', (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropArea.style.borderColor = 'var(--accent-border-color, rgba(0, 123, 255, 0.3))';
      dropArea.style.boxShadow = '0 4px 16px rgba(0, 0, 0, 0.1), 0 0 0 1px rgba(255, 255, 255, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.3)';
      handleFileSelect(e, strategy, fileList);
    });
  });
}

/**
 * Handles file selection for file upload strategies
 * @param {Event} e - The event object
 * @param {Object} strategy - The search strategy object
 * @param {HTMLElement} fileList - The file list element
 */
function handleFileSelect(e, strategy, fileList) {
  const files = e.target.files || e.dataTransfer.files;
  for (let file of files) {
    if (file.type === 'application/pdf') {
      const fileElement = document.createElement('div');
      fileElement.className = 'pdf-file';
      fileElement.style.margin = '5px';
      fileElement.style.padding = '8px 12px';
      fileElement.style.display = 'flex';
      fileElement.style.alignItems = 'center';
      fileElement.style.maxWidth = '140px';
      fileElement.style.background = 'transparent';
      fileElement.style.backdropFilter = 'blur(20px)';
      fileElement.style.border = '1px solid var(--border-color, rgba(255, 255, 255, 0.2))';
      fileElement.style.borderRadius = '8px';
      fileElement.style.boxShadow = '0 2px 8px rgba(0, 0, 0, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.3)';
      fileElement.style.transition = 'all 0.3s cubic-bezier(0.25, 0.46, 0.45, 0.94)';
      fileElement.innerHTML = `
        <i class="fas fa-file-pdf" style="color: #dc3545; margin-right: 8px; font-size: 16px;"></i>
        <span style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-right: 8px; color: var(--text-color, #1a202c); font-size: 13px; font-weight: 500;">${file.name}</span>
        <span class="delete-file" style="margin-left: auto; cursor: pointer; padding: 4px; border-radius: 4px; transition: all 0.3s cubic-bezier(0.25, 0.46, 0.45, 0.94);">
          <i class="fas fa-trash" style="color: #dc3545; font-size: 12px;"></i>
        </span>
      `;
      fileElement.file = file;
      fileList.appendChild(fileElement);

      fileElement.addEventListener('mouseenter', () => {
        fileElement.style.transform = 'translateY(-2px)';
        fileElement.style.boxShadow = '0 4px 12px rgba(0, 0, 0, 0.15), inset 0 1px 0 rgba(255, 255, 255, 0.4)';
        fileElement.style.borderColor = 'var(--accent-border-color, rgba(0, 123, 255, 0.4))';
      });
      
      fileElement.addEventListener('mouseleave', () => {
        fileElement.style.transform = 'translateY(0)';
        fileElement.style.boxShadow = '0 2px 8px rgba(0, 0, 0, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.3)';
        fileElement.style.borderColor = 'var(--border-color, rgba(255, 255, 255, 0.2))';
      });

      fileElement.querySelector('.delete-file').addEventListener('click', () => {
        fileList.removeChild(fileElement);
      });
    }
  }
}

/**
 * Gets the selected search strategies and their values
 * @returns {Object} Object containing the selected search strategies and their values
 */
function getSelectedSearchStrategies() {
  const result = {};
  
  searchStrategies.forEach(strategy => {
    if (!strategy.visible) return;
    
    const showToggle = usesStrategyToggle(strategy);
    const checkbox = document.getElementById(strategy.id);
    if (showToggle && !checkbox) return;
    const isSelected = showToggle ? Boolean(checkbox.checked) : true;
    
    result[strategy.id] = {
      selected: isSelected,
      value: null
    };
    
    if (strategy.type === 'text-input' && isSelected) {
      const input = document.getElementById(`${strategy.id}-input`);
      if (input) {
        result[strategy.id].value = input.value;
      }
    } else if (strategy.type === 'file-upload' && isSelected) {
      const fileList = document.getElementById(`${strategy.id}-file-list`);
      if (fileList) {
        result[strategy.id].files = Array.from(fileList.children).map(el => el.file);
      }
    } else if (strategy.type === 'select' && isSelected) {
      // Audience Size: translate categorical bucket (local / regional / national / global / custom)
      // into a {min, max} range the backend already understands. For "custom", read the dual slider.
      if (strategy.id === 'readership-min-daily') {
        const select = document.getElementById(`${strategy.id}-select`);
        const segValue = select ? String(select.value || 'global') : 'global';
        const bucketToRange = {
          local:    { min: 0,        max: 50000 },
          regional: { min: 50000,    max: 250000 },
          national: { min: 250000,   max: 1000000 },
          global:   { min: 1000000,  max: 20000000 },
        };
        if (segValue === 'custom') {
          const minRangeEl = document.getElementById(`${strategy.id}-range-min`);
          const maxRangeEl = document.getElementById(`${strategy.id}-range-max`);
          const ticks = Array.isArray(strategy.ticks) && strategy.ticks.length > 0
            ? strategy.ticks
            : [0, 50000, 100000, 250000, 500000, 1000000, 2000000, 5000000, 10000000, 20000000];
          const minV = (minRangeEl && Number.isFinite(Number(minRangeEl.dataset.actualValue)))
            ? Number(minRangeEl.dataset.actualValue)
            : sliderPositionToReadership(minRangeEl?.value || 0, strategy.min, strategy.max, ticks);
          const maxV = (maxRangeEl && Number.isFinite(Number(maxRangeEl.dataset.actualValue)))
            ? Number(maxRangeEl.dataset.actualValue)
            : sliderPositionToReadership(maxRangeEl?.value || 0, strategy.min, strategy.max, ticks);
          result[strategy.id].value = {
            min: Math.max(0, Math.round(minV)),
            max: Math.max(Math.round(minV), Math.round(maxV)),
          };
        } else {
          result[strategy.id].value = bucketToRange[segValue] || bucketToRange.global;
        }
      } else {
        const select = document.getElementById(`${strategy.id}-select`);
        if (select) {
          result[strategy.id].value = select.value;
        }
      }
    } else if (strategy.type === 'range' && isSelected) {
      const minRangeEl = document.getElementById(`${strategy.id}-range-min`);
      const maxRangeEl = document.getElementById(`${strategy.id}-range-max`);
      if (minRangeEl && maxRangeEl) {
        const minFromDataset = Number(minRangeEl.dataset.actualValue || '');
        const maxFromDataset = Number(maxRangeEl.dataset.actualValue || '');
        const minValue = Number.isFinite(minFromDataset)
          ? Math.max(0, Math.round(minFromDataset))
          : sliderPositionToReadership(minRangeEl.value, strategy.min, strategy.max, strategy.ticks);
        const maxValue = Number.isFinite(maxFromDataset)
          ? Math.max(minValue, Math.round(maxFromDataset))
          : sliderPositionToReadership(maxRangeEl.value, strategy.min, strategy.max, strategy.ticks);
        const rangeValue = {
          min: minValue,
          max: Math.max(minValue, maxValue),
        };
        if (strategy.id === 'readership-min-daily') {
          const noUpperLimitCheckbox = document.getElementById(`${strategy.id}-no-upper-limit`);
          rangeValue.noUpperLimit = Boolean(noUpperLimitCheckbox?.checked);
        }
        result[strategy.id].value = rangeValue;
      }
    } else if ((strategy.type === 'multi-select' || strategy.id === 'source-language') && isSelected) {
      const checkedOptions = document.querySelectorAll(
        `#${strategy.id}-select-container input[name="${strategy.id}-choices"]:checked`
      );
      result[strategy.id].value = Array.from(checkedOptions).map((option) => option.value);
    }
  });
  
  return result;
}

// Export functions and objects
window.searchStrategies = searchStrategies;
window.generateSearchStrategyHTML = generateSearchStrategyHTML;
window.setupSearchStrategyEventListeners = setupSearchStrategyEventListeners;
window.getSelectedSearchStrategies = getSelectedSearchStrategies; 
window.referenceSection = referenceSection;


