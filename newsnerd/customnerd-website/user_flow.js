/**
 * Search strategy configuration for DietNerd
 * This file contains the functions for handling search strategies
 * that can be used to find articles for answering user queries.
 */

// Get search strategies from user_env.js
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

  return isLocalHost ? localDefaultApi : 'http://44.200.140.10:8000';
}

const userFlowApiBaseURL = resolveApiBaseUrlForUserFlow();

function formatReadershipNumber(value) {
  const normalized = Math.max(0, Math.round(Number(value) || 0));
  return new Intl.NumberFormat('en-US').format(normalized);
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
  if (!userFlowApiBaseURL) {
    strategiesToUpdate.forEach((strategy) => {
      const countEl = document.getElementById(`${strategy.id}-matched-count`);
      if (countEl) {
        countEl.textContent = 'Sources matching: --';
      }
    });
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
      const countEl = document.getElementById(`${strategy.id}-matched-count`);
      if (countEl) {
        countEl.textContent = `Sources matching: ${formatReadershipNumber(count)}`;
      }
    });
  } catch (error) {
    console.error('Failed to fetch readership source count:', error);
    strategiesToUpdate.forEach((strategy) => {
      const countEl = document.getElementById(`${strategy.id}-matched-count`);
      if (countEl) {
        countEl.textContent = 'Sources matching: backend offline';
      }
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
  if (!strategy || strategy.type !== 'range' || !['readership-min-daily', 'news-recency-days'].includes(strategy.id)) return;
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
      return `Recency range: Last ${formatReadershipNumber(actualMinValue)} to Last ${formatReadershipNumber(actualMaxValue)} days`;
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

/**
 * Generates HTML for the search strategy selection UI
 * @param {string} question - The user's question
 * @returns {string} HTML string for the search strategy selection UI
 */
function generateSearchStrategyHTML(question) {
  let html = `
    <h3>Choose an article search strategy:</h3>
    <h4>Choose all that apply:</h4>
  `;
  
  // Add each search strategy
  searchStrategies.forEach(strategy => {
    if (!strategy.visible) return;
    const isSourceLanguageStrategy = strategy.id === 'source-language';
    const showToggle = usesStrategyToggle(strategy);
    const strategyLabel = strategy.id === 'readership-min-daily'
      ? 'Readership Range'
      : strategy.label;
    const checkboxMarkup = showToggle
      ? `<div class="strategy-checkbox">
          <input type="checkbox" id="${strategy.id}" name="search-strategy" ${strategy.defaultChecked ? 'checked' : ''}>
        </div>`
      : '<div class="strategy-checkbox" style="width:20px;min-width:20px;opacity:0;pointer-events:none;" aria-hidden="true"></div>';
    const titleMarkup = showToggle
      ? `<label for="${strategy.id}" class="strategy-label">${strategyLabel}</label>`
      : `<span class="strategy-label">${strategyLabel}</span>`;

    html += `
      <div class="strategy-option">
        ${checkboxMarkup}
        ${titleMarkup}
        ${strategy.tooltip ? `
          <span class="strategy-tooltip" data-tooltip="${strategy.tooltip}">?</span>
        ` : ''}
      </div>
    `;

    // Add additional UI elements based on strategy type
    if (strategy.type === 'file-upload') {
      html += `
        <div id="${strategy.id}-area" style="display: none; margin-bottom: 20px;">
          <p style="font-size: 14px; margin-bottom: 10px; color: var(--text-color, #1a202c); opacity: 0.8;">(Only PDF files allowed)</p>
          <input type="file" id="${strategy.id}-file-input" accept="${strategy.accept}" style="display: none;" ${strategy.multiple ? 'multiple' : ''}>
          <div style="display: flex; justify-content: center; align-items: flex-start; gap: 24px; margin-top: 16px;">
            <div id="${strategy.id}-drop-area" class="file-upload-area" style="width: 280px; height: 180px;">
                <div class="file-upload-icon">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="color: white;">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                        <polyline points="14,2 14,8 20,8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                        <line x1="16" y1="13" x2="8" y2="13" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                        <line x1="16" y1="17" x2="8" y2="17" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                        <polyline points="10,9 9,9 8,9" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                    </svg>
                </div>
                <button type="button" onclick="document.getElementById('${strategy.id}-file-input').click()" class="file-upload-button">
                    Choose Files
                </button>
                <p style="margin: 0; color: var(--text-color, #1a202c); font-size: 13px; font-weight: 500; opacity: 0.8;">or drag & drop here</p>
            </div>
            <div id="${strategy.id}-file-list" 
                style="display: flex; flex-wrap: wrap; justify-content: flex-start; align-items: flex-start; 
                gap: 12px; max-width: 400px; max-height: 180px; overflow-y: auto; padding: 8px;
                background: transparent; backdrop-filter: blur(20px); border-radius: 12px; 
                border: 1px solid var(--border-color, rgba(255, 255, 255, 0.2));
                box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.3);"></div>
          </div>
        </div>
      `;
    } else if (strategy.type === 'text-input') {
      html += `
        <div id="${strategy.id}-input-container" style="display: none; margin-top: 10px; max-width: 450px; margin-left: auto; margin-right: auto;">
          <input type="text" id="${strategy.id}-input" placeholder="${strategy.tooltip}" class="strategy-text-input">
        </div>
      `;
    } else if (strategy.type === 'range') {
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
        return `
          <span style="position:absolute;${anchorStyle}top:50%;width:1px;height:9px;background:rgba(60,66,78,0.6);transform-origin:center;"></span>
        `;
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
            <span style="display:block;width:1px;height:7px;background:rgba(255,255,255,0.45);"></span>
            <span style="font-size:10px;opacity:0.9;white-space:nowrap;">${formatReadershipTick(numericTick)}</span>
          </div>
        `;
      }).join('');

      html += `
        <div id="${strategy.id}-select-container" style="display: none; margin-top: 10px; max-width: 600px; margin-left: auto; margin-right: auto;">
          <div class="strategy-text-input" style="width: 100%; padding: 12px; border-radius: 8px;">
            <div style="position:relative;margin:6px 0 4px 0;">
              <div class="readership-dual-slider" id="${strategy.id}-slider-shell">
                <div class="readership-dual-slider-track"></div>
                <div id="${strategy.id}-fill" class="readership-dual-slider-fill"></div>
                <div style="position:absolute;left:0;right:0;top:50%;height:0;transform:translateY(-50%);pointer-events:none;z-index:4;">
                  ${trackTicksHtml}
                </div>
                <input
                  type="range"
                  class="readership-dual-range"
                  id="${strategy.id}-range-min"
                  min="0"
                  max="${sliderScale}"
                  step="1"
                  value="${defaultMinPosition}"
                  style="z-index:5;"
                />
                <input
                  type="range"
                  class="readership-dual-range"
                  id="${strategy.id}-range-max"
                  min="0"
                  max="${sliderScale}"
                  step="1"
                  value="${defaultMaxPosition}"
                  style="z-index:6;"
                />
              </div>
            </div>
            <p id="${strategy.id}-value" style="margin: 4px 0 2px 0; font-size: 13px; font-weight: 600;">
              ${strategy.id === 'news-recency-days'
                ? `Recency range: Last ${formatReadershipNumber(defaultMinValue)} to Last ${formatReadershipNumber(defaultMaxValue)} days`
                : `Readership range: ${formatReadershipNumber(defaultMinValue)} - ${formatReadershipNumber(defaultMaxValue)}/day`}
            </p>
            ${strategy.id === 'readership-min-daily' ? `
              <label style="display:flex;align-items:center;gap:8px;margin: 0 0 2px 0;font-size:12px;opacity:0.92;cursor:pointer;">
                <input type="checkbox" id="${strategy.id}-no-upper-limit">
                <span>No upper limit</span>
              </label>
            ` : ''}
            ${strategy.id === 'readership-min-daily' ? `
              <p id="${strategy.id}-matched-count" style="margin: 0; font-size: 12px; opacity: 0.85;">
                Sources matching: --
              </p>
            ` : ''}
            <div style="position:relative;height:30px;margin-top:6px;">
              ${ticksHtml}
            </div>
          </div>
        </div>
      `;
    } else if (strategy.type === 'select') {
      const options = Array.isArray(strategy.options) ? strategy.options : [];
      const defaultValue = strategy.defaultValue || '';
      const optionsHtml = options.map((option) => {
        if (typeof option === 'string') {
          const selected = option === defaultValue ? 'selected' : '';
          return `<option value="${option}" ${selected}>${option}</option>`;
        }

        const value = option?.value || '';
        const label = option?.label || value;
        const selected = value === defaultValue ? 'selected' : '';
        return `<option value="${value}" ${selected}>${label}</option>`;
      }).join('');

      html += `
        <div id="${strategy.id}-select-container" style="display: none; margin-top: 10px; max-width: 450px; margin-left: auto; margin-right: auto;">
          <select id="${strategy.id}-select" class="strategy-text-input" style="width: 100%; padding: 10px; border-radius: 8px;">
            ${optionsHtml}
          </select>
        </div>
      `;
    } else if (strategy.type === 'multi-select' || isSourceLanguageStrategy) {
      const options = Array.isArray(strategy.options) ? strategy.options : [];
      const defaultValues = Array.isArray(strategy.defaultValue)
        ? strategy.defaultValue.map((v) => String(v))
        : [String(strategy.defaultValue || 'english')];
      const optionsHtml = options.map((option, idx) => {
        if (typeof option === 'string') {
          const checked = defaultValues.includes(option) ? 'checked' : '';
          const inputId = `${strategy.id}-opt-${idx}`;
          return `
            <label for="${inputId}" style="display:flex;align-items:center;gap:8px;padding:6px 8px;border-radius:6px;cursor:pointer;">
              <input type="checkbox" id="${inputId}" name="${strategy.id}-choices" value="${option}" ${checked}>
              <span>${option}</span>
            </label>
          `;
        }
        const value = String(option?.value || '').trim();
        const label = String(option?.label || value).trim();
        const checked = defaultValues.includes(value) ? 'checked' : '';
        const inputId = `${strategy.id}-opt-${idx}`;
        return `
          <label for="${inputId}" style="display:flex;align-items:center;gap:8px;padding:6px 8px;border-radius:6px;cursor:pointer;">
            <input type="checkbox" id="${inputId}" name="${strategy.id}-choices" value="${value}" ${checked}>
            <span>${label || value}</span>
          </label>
        `;
      }).join('');

      html += `
        <div id="${strategy.id}-select-container" style="display: none; margin-top: 10px; max-width: 450px; margin-left: auto; margin-right: auto;">
          <div class="strategy-text-input" style="width: 100%; padding: 8px; border-radius: 8px; max-height: 220px; overflow-y: auto;">
            ${optionsHtml}
          </div>
          <p style="font-size: 12px; opacity: 0.75; margin: 8px 0 0 0;">Select one or more languages</p>
        </div>
      `;
    }
  });

  // Add submit button
  html += `
    <div style="display: flex; justify-content: center; margin-top: 20px;">
      <button id="confirm-submit" class="search-strategy-submit">Submit</button>
    </div>
  `;


  return html;
}

/**
 * Sets up event listeners for the search strategy UI
 * @param {string} question - The user's question
 */
function setupSearchStrategyEventListeners(question) {
  // Event Listeners for dynamic elements
  searchStrategies.forEach(strategy => {
    if (!strategy.visible) return;

    const checkbox = document.getElementById(strategy.id);
    const showToggle = usesStrategyToggle(strategy);

    const setStrategyContainerVisibility = (isChecked) => {
      if (strategy.type === 'file-upload') {
        const area = document.getElementById(`${strategy.id}-area`);
        if (area) area.style.display = isChecked ? 'block' : 'none';
      } else if (strategy.type === 'text-input') {
        const inputContainer = document.getElementById(`${strategy.id}-input-container`);
        if (inputContainer) inputContainer.style.display = isChecked ? 'block' : 'none';
      } else if (strategy.type === 'select' || strategy.type === 'multi-select' || strategy.type === 'range') {
        const selectContainer = document.getElementById(`${strategy.id}-select-container`);
        if (selectContainer) selectContainer.style.display = isChecked ? 'block' : 'none';
        if (strategy.type === 'range' && strategy.id === 'readership-min-daily') {
          scheduleReadershipMatchedSourceCountRefresh(0);
        }
      }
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
  });

  // Always refresh presentation choices on render.
  // Source language is now checklist-based, so there may be no source-language <select>.
  refreshPresentationLanguageChoices();
  searchStrategies.forEach((strategy) => {
    if (strategy.visible && strategy.type === 'range' && ['readership-min-daily', 'news-recency-days'].includes(strategy.id)) {
      setupReadershipSlider(strategy);
    }
  });

  // Submit button event listener
  document.getElementById('confirm-submit').addEventListener('click', async () => {
    const submitButton = document.getElementById('confirm-submit');
    if (!submitButton || submitButton.dataset.loading === 'true') {
      return;
    }

    // Prevent duplicate submissions while processing.
    submitButton.dataset.loading = 'true';
    submitButton.disabled = true;
    const originalLabel = submitButton.textContent;
    submitButton.textContent = 'Processing...';

    // Trigger submit animation
    submitButton.classList.add('submitting');
    setTimeout(() => {
      submitButton.classList.remove('submitting');
    }, 600);

    try {
      await handleProcessQuery(question);
    } finally {
      submitButton.dataset.loading = 'false';
      submitButton.disabled = false;
      submitButton.textContent = originalLabel;
    }
  });

  // Set up file upload functionality
  setupFileUploadHandlers();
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

      // Add hover effects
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
      const select = document.getElementById(`${strategy.id}-select`);
      if (select) {
        result[strategy.id].value = select.value;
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
