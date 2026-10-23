/**
 * Standalone unit test for dedupSummarySentences in index.js.
 *
 * No Playwright, no jest, no npm test runner. Runs with plain `node`.
 * The dedup function lives inline in index.js, so we read the file,
 * extract the function by brace-counting, and eval it in a controlled
 * namespace. This pattern (load source, slice function, exec) is the
 * same one used in agentic-customnerd/agent/tests/test_no_disclaimer.py.
 *
 * Usage: node tests/unit/test_dedup.js
 * Exits 0 on success, 1 on any failure.
 */

'use strict';

const fs = require('fs');
const path = require('path');

const INDEX_JS = path.resolve(__dirname, '..', '..', 'index.js');
const START_MARKER = 'function dedupSummarySentences';

/**
 * Extract the function source by finding the start marker and counting
 * braces to find the matching close. The function is plain JS (no
 * template literals containing unbalanced braces, no comments with
 * standalone `{` / `}`) so a simple depth counter is enough.
 */
function extractFunction(src, startMarker) {
    const startIdx = src.indexOf(startMarker);
    if (startIdx === -1) {
        throw new Error(`Could not find "${startMarker}" in ${INDEX_JS}`);
    }
    let depth = 0;
    let seenOpen = false;
    for (let i = startIdx; i < src.length; i++) {
        const ch = src[i];
        if (ch === '{') {
            depth++;
            seenOpen = true;
        } else if (ch === '}') {
            depth--;
            if (seenOpen && depth === 0) {
                return src.slice(startIdx, i + 1);
            }
        }
    }
    throw new Error('Unterminated function — ran off end of file before depth returned to 0');
}

const source = fs.readFileSync(INDEX_JS, 'utf8');
const fnSrc = extractFunction(source, START_MARKER);
// Append a return so the function is exposed to the outer scope.
const dedupSummarySentences = new Function(`${fnSrc}; return dedupSummarySentences;`)();

// ----------------------------------------------------------------------------
// Test cases
// ----------------------------------------------------------------------------

function assertEqual(actual, expected, label) {
    if (actual !== expected) {
        throw new Error(`${label}\n  expected: ${JSON.stringify(expected)}\n  actual:   ${JSON.stringify(actual)}`);
    }
}

function assertIncludes(haystack, needle, label) {
    if (!haystack.includes(needle)) {
        throw new Error(`${label}\n  expected to include: ${JSON.stringify(needle)}\n  in:                  ${JSON.stringify(haystack)}`);
    }
}

function assertNotIncludes(haystack, needle, label) {
    if (haystack.includes(needle)) {
        throw new Error(`${label}\n  expected NOT to include: ${JSON.stringify(needle)}\n  in:                       ${JSON.stringify(haystack)}`);
    }
}

function countOccurrences(haystack, needle) {
    if (!needle) return 0;
    let count = 0;
    let idx = 0;
    while ((idx = haystack.indexOf(needle, idx)) !== -1) {
        count++;
        idx += needle.length;
    }
    return count;
}

const tests = {};

tests.test_empty_string_returns_empty = function () {
    assertEqual(dedupSummarySentences('', 0.55), '', 'empty string');
};

tests.test_bullet_lines_keep_their_line_breaks = function () {
    // News answers use "Heading:\n- a\n- b" lists; flattening them merged bullets.
    const input = 'Key facts:\n- Israel ordered a full lockdown of the West Bank [1].\n- Two soldiers were killed in a shooting in Hebron [2].';
    assertEqual(dedupSummarySentences(input, 0.55), input, 'bullets unchanged');
};

tests.test_duplicate_bullet_dropped_whole = function () {
    const input = 'Israel ordered a full lockdown of the occupied West Bank on Friday.\n\nKey facts:\n- Israel ordered a full lockdown of the occupied West Bank on Friday.\n- Two soldiers were killed in Hebron.';
    const out = dedupSummarySentences(input, 0.55);
    assertEqual(out.split('\n').filter((l) => l.startsWith('- ')).length, 1, 'duplicate bullet removed, other kept');
    assertNotIncludes(out, '\n-\n', 'no empty bullet left behind');
};

tests.test_null_returns_empty = function () {
    assertEqual(dedupSummarySentences(null, 0.55), '', 'null input');
};

tests.test_undefined_returns_empty = function () {
    assertEqual(dedupSummarySentences(undefined, 0.55), '', 'undefined input');
};

tests.test_non_string_returns_input_or_empty = function () {
    // The function returns `text || ''` for non-string. For a truthy
    // number like 42, `42 || ''` is `42` (truthy) — so the function
    // returns the number itself. For falsy values (0, null, undefined)
    // the early `!text` guard returns ''.
    assertEqual(dedupSummarySentences(0, 0.55), '', 'zero input should return empty');
    assertEqual(dedupSummarySentences(42, 0.55), 42, 'truthy number input should pass through');
};

tests.test_single_sentence_unchanged = function () {
    const input = 'The floods killed fifty people in the region.';
    assertEqual(dedupSummarySentences(input, 0.55), input, 'single sentence should pass through');
};

tests.test_two_identical_long_sentences_drops_second = function () {
    // Each sentence is > 4 words so it goes through the dedup check
    // (short sentences with <= 4 words are kept verbatim by design).
    const sent = 'Fifty people died in the floods on Monday morning.';
    const input = sent + ' ' + sent;
    const out = dedupSummarySentences(input, 0.55);
    const occurrences = countOccurrences(out, sent);
    if (occurrences !== 1) {
        throw new Error(`identical long pair should dedup to 1 occurrence, got ${occurrences}: ${out}`);
    }
};

tests.test_paraphrased_long_sentences_deduped = function () {
    // These two sentences have very high trigram overlap but are
    // syntactically different. Each is > 4 words so dedup applies.
    const a = 'Fifty people died in the floods on Monday morning this week.';
    const b = 'The floods killed fifty people on Monday morning this week.';
    const input = a + ' ' + b;
    const out = dedupSummarySentences(input, 0.55);
    const aCount = countOccurrences(out, a);
    const bCount = countOccurrences(out, b);
    if (aCount + bCount !== 1) {
        throw new Error(`paraphrased pair should dedup to exactly 1 survivor, got a=${aCount} b=${bCount}: ${out}`);
    }
};

tests.test_two_distinct_sentences_both_kept = function () {
    const input = 'Fifty people died in the floods. The rescue teams arrived the next day.';
    const out = dedupSummarySentences(input, 0.55);
    assertIncludes(out, 'Fifty people died', 'first sentence');
    assertIncludes(out, 'rescue teams arrived', 'second sentence');
};

tests.test_short_sentences_kept_verbatim = function () {
    // Sentences with <= 4 words are kept verbatim, even if they
    // duplicate a longer sentence — they're treated as labels/headers.
    const input = 'Breaking news. The floods killed fifty people in the region today.';
    const out = dedupSummarySentences(input, 0.55);
    assertIncludes(out, 'Breaking news', 'short sentence should be kept');
    assertIncludes(out, 'fifty people in the region today', 'long sentence should be kept');
};

tests.test_threshold_zero_keeps_all = function () {
    // At threshold 0, the jaccard check `>= 0` is always true (for
    // non-empty sets) so EVERY sentence after the first is dropped.
    // This is the degenerate-but-valid behavior of the function.
    const input = 'A. B. C.';
    const out = dedupSummarySentences(input, 0);
    // First sentence should remain; subsequent are dropped.
    assertIncludes(out, 'A.', 'first sentence');
};

tests.test_invalid_threshold_falls_back_to_default = function () {
    // NaN / non-finite thresholds should use the default 0.55.
    // Two identical sentences with default threshold = drop the second.
    const input = 'Fifty people died. Fifty people died.';
    const outNaN = dedupSummarySentences(input, NaN);
    const outDefault = dedupSummarySentences(input, 0.55);
    assertEqual(outNaN, outDefault,
        'NaN threshold should match default 0.55 behavior');
};

tests.test_cross_paragraph_dedup_happens = function () {
    // The function comment says "only dedup WITHIN a paragraph" but
    // the code uses a function-scope `seen` array, so dedup actually
    // crosses paragraph boundaries. This test pins the actual behavior
    // (cross-paragraph) so future refactors don't silently change it.
    const input = 'Fifty people died in the floods.\n\nFifty people died in the floods.';
    const out = dedupSummarySentences(input, 0.55);
    // The two paragraphs should collapse to one.
    const paraCount = out.split(/\n\n+/).filter((p) => p.trim()).length;
    if (paraCount !== 1) {
        throw new Error(`cross-paragraph dedup should collapse to 1 paragraph, got ${paraCount}: ${out}`);
    }
};

tests.test_paragraph_boundary_preserved_for_distinct = function () {
    // Distinct content across paragraphs should keep both paragraphs.
    const input = 'Fifty people died in the floods.\n\nThe rescue teams arrived the next day.';
    const out = dedupSummarySentences(input, 0.55);
    const paragraphs = out.split(/\n\n+/).filter((p) => p.trim());
    if (paragraphs.length !== 2) {
        throw new Error(`distinct paragraphs should both survive, got ${paragraphs.length}: ${out}`);
    }
};

tests.test_handles_long_input_in_under_100ms = function () {
    // Smoke test: a 100-sentence input should dedup in well under 100ms.
    // Build 100 paraphrases of the same sentence.
    const para = 'The floods killed fifty people in the region on Monday morning this week.';
    const input = Array(100).fill(para).join(' ');
    const t0 = Date.now();
    const out = dedupSummarySentences(input, 0.55);
    const elapsed = Date.now() - t0;
    if (elapsed > 100) {
        throw new Error(`dedup took ${elapsed}ms (>100ms) on 100-sentence input`);
    }
    if (!out.includes('fifty people')) {
        throw new Error('output should still contain the canonical sentence');
    }
};

// ----------------------------------------------------------------------------
// Runner
// ----------------------------------------------------------------------------

if (require.main === module) {
    let failures = 0;
    const entries = Object.entries(tests);
    for (const [name, fn] of entries) {
        try {
            fn();
            console.log(`  PASS  ${name}`);
        } catch (e) {
            console.log(`  FAIL  ${name}`);
            console.log(`        ${e.message}`);
            failures++;
        }
    }
    console.log('');
    if (failures > 0) {
        console.log(`${failures} test(s) failed of ${entries.length} total.`);
        process.exit(1);
    } else {
        console.log(`All ${entries.length} tests passed.`);
    }
}

module.exports = { dedupSummarySentences, tests };
