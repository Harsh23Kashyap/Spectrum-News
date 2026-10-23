/**
 * Standalone unit test for the PDF filename transform at index.js:1386-1392.
 *
 * The transform is an inline expression in generatePDF(), not a named
 * function. We extract it from the source by string-slicing and eval
 * it in a controlled namespace. This pins the production chain —
 * if someone refactors the chain in index.js, the test will catch
 * divergent behavior immediately.
 *
 * The transform steps (per the production comment at line 1375-1385):
 *   1. lowercase
 *   2. NFKD-decompose so accented chars (é→e, ü→u) become base chars
 *   3. strip the diacritic combining marks (\u0300-\u036f)
 *   4. collapse any run of non-[a-z0-9] to a single underscore
 *   5. trim leading/trailing underscores
 *   6. cap at 80 chars (filesystem-safe across OSes)
 *   7. fall back to "newsnerd" if the result is empty
 *
 * Usage: node tests/unit/test_filename.js
 * Exits 0 on success, 1 on any failure.
 */

'use strict';

const fs = require('fs');
const path = require('path');

const INDEX_JS = path.resolve(__dirname, '..', '..', 'index.js');
const CHAIN_START_MARKER = 'const safeQ = (question || ';

// ----------------------------------------------------------------------------
// Extract the transform chain from index.js by slicing from the marker
// to the closing semicolon.
// ----------------------------------------------------------------------------

function extractChain(src, marker) {
    const startIdx = src.indexOf(marker);
    if (startIdx === -1) {
        throw new Error(`Could not find "${marker}" in ${INDEX_JS}`);
    }
    // Walk forward to the terminating `;` at the end of the chain.
    // The chain contains no template literals, no semicolons inside
    // it, so a simple scan is enough.
    const semi = src.indexOf(';', startIdx + marker.length);
    if (semi === -1) {
        throw new Error('Could not find terminating `;` after safeQ chain');
    }
    // Drop the trailing `;` so we can re-emit it as part of the
    // generated function body below.
    return src.slice(startIdx, semi);
}

const source = fs.readFileSync(INDEX_JS, 'utf8');
const chainSrc = extractChain(source, CHAIN_START_MARKER);

// The chain is `const safeQ = ...;` (no trailing semi in chainSrc).
// We exec it in a Function that wraps the assignment in a `return`.
// The semi from the original chain is what was causing "Unexpected
// token 'return'" — we re-emit a semi ourselves below.
const body =
    chainSrc.replace(/^const\s+safeQ\s*=\s*/, 'var __safeQ = ') +
    ';\nreturn __safeQ;';
const toFilenameStem = new Function('question', body);

// ----------------------------------------------------------------------------
// Test cases
// ----------------------------------------------------------------------------

function assertEqual(actual, expected, label) {
    if (actual !== expected) {
        throw new Error(`${label}\n  expected: ${JSON.stringify(expected)}\n  actual:   ${JSON.stringify(actual)}`);
    }
}

const tests = {};

tests.test_shasha_canonical_example = function () {
    // The literal example from Prof. Shasha's email: "flooding_in_nepal.pdf"
    const stem = toFilenameStem('flooding in Nepal');
    assertEqual(stem, 'flooding_in_nepal', '"flooding in Nepal" → flooding_in_nepal');
};

tests.test_empty_falls_back_to_newsnerd = function () {
    assertEqual(toFilenameStem(''), 'newsnerd', 'empty string → newsnerd');
};

tests.test_null_falls_back_to_newsnerd = function () {
    assertEqual(toFilenameStem(null), 'newsnerd', 'null → newsnerd');
};

tests.test_undefined_falls_back_to_newsnerd = function () {
    assertEqual(toFilenameStem(undefined), 'newsnerd', 'undefined → newsnerd');
};

tests.test_whitespace_only_falls_back_to_newsnerd = function () {
    // All-whitespace gets normalized to empty after .trim() not happening
    // here, but the `.replace(/[^a-z0-9]+/g, '_')` collapses it to '_',
    // then `.replace(/^_+|_+$/g, '')` strips the trailing underscore,
    // leaving ''. The `|| 'newsnerd'` fallback catches that.
    assertEqual(toFilenameStem('   '), 'newsnerd', 'all-whitespace → newsnerd');
};

tests.test_punctuation_only_falls_back_to_newsnerd = function () {
    assertEqual(toFilenameStem('!!!'), 'newsnerd', 'punctuation only → newsnerd');
};

tests.test_accented_chars_stripped = function () {
    // é → e (NFKD decomposes, then diacritic strip removes combining mark)
    assertEqual(toFilenameStem('café society'), 'cafe_society', 'é → e');
};

tests.test_multiple_accents = function () {
    assertEqual(toFilenameStem('naïve résumé über'), 'naive_resume_uber', 'multiple accents stripped');
};

tests.test_uppercase_lowercased = function () {
    assertEqual(toFilenameStem('FLOODING In NEPAL'), 'flooding_in_nepal', 'uppercase lowered');
};

tests.test_multiple_spaces_collapse = function () {
    assertEqual(toFilenameStem('a    b'), 'a_b', 'multiple spaces collapse to one underscore');
};

tests.test_mixed_separators_collapse = function () {
    // spaces, hyphens, periods, slashes, all become one underscore
    assertEqual(toFilenameStem('foo - bar.baz/qux'), 'foo_bar_baz_qux', 'mixed separators collapse');
};

tests.test_underscores_preserved = function () {
    // Existing underscores in the input are treated as non-alphanumeric
    // and collapsed — so "a__b" becomes "a_b", not "a__b".
    assertEqual(toFilenameStem('a__b'), 'a_b', 'consecutive underscores collapse');
};

tests.test_numbers_preserved = function () {
    assertEqual(toFilenameStem('election 2024 results'), 'election_2024_results', 'digits preserved');
};

tests.test_leading_trailing_punctuation_trimmed = function () {
    assertEqual(toFilenameStem('!!!hello world!!!'), 'hello_world', 'leading/trailing punctuation trimmed');
};

tests.test_leading_trailing_spaces_trimmed = function () {
    assertEqual(toFilenameStem('   hello world   '), 'hello_world', 'leading/trailing spaces trimmed');
};

tests.test_long_input_capped_at_80 = function () {
    // 100 'a' characters, all alphanumeric (lowercase). After
    // .slice(0, 80) the stem is 80 'a's. No truncation underscore.
    const longInput = 'a'.repeat(100);
    const stem = toFilenameStem(longInput);
    if (stem.length !== 80) {
        throw new Error(`expected length 80, got ${stem.length}: ${stem}`);
    }
    if (stem !== 'a'.repeat(80)) {
        throw new Error(`expected 80 'a's, got: ${stem}`);
    }
};

tests.test_truncation_mid_word_no_extra_underscore = function () {
    // 50 'a' + ' ' + 50 'b' = 101 chars. The space collapses to '_',
    // so the chain becomes 50 a's + '_' + 50 b's = 101 chars. The
    // slice(0, 80) lands mid-b and leaves no trailing underscore.
    const input = 'a'.repeat(50) + ' ' + 'b'.repeat(50);
    const stem = toFilenameStem(input);
    if (stem.length !== 80) {
        throw new Error(`expected length 80, got ${stem.length}: ${stem}`);
    }
    if (stem.endsWith('_')) {
        throw new Error(`truncation should not leave a trailing underscore, got: ...${stem.slice(-10)}`);
    }
};

tests.test_unicode_outside_ascii_collapsed = function () {
    // Chinese, emoji, etc. all become '_' (collapsed by [^a-z0-9]+).
    // The full sequence "hello 世界 🌍" — alphanumeric "hello" then
    // [space, 世, 界, space, 🌍] all non-alphanumeric — collapses to
    // a single '_' which is then trimmed by the trailing-underscore
    // regex. So the final stem is 'hello' (no trailing underscore).
    assertEqual(toFilenameStem('hello 世界 🌍'), 'hello', 'non-ASCII collapsed then trimmed');

    // If we anchor the unicode chars BETWEEN two ASCII tokens, the
    // underscore is preserved (it has non-empty content on both sides).
    assertEqual(toFilenameStem('hello世界world'), 'hello_world',
        'unicode between two ASCII words keeps the underscore');
};

tests.test_emoji_only_falls_back_to_newsnerd = function () {
    assertEqual(toFilenameStem('🌍🌎🌏'), 'newsnerd', 'emoji-only → newsnerd');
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

module.exports = { toFilenameStem, tests };

