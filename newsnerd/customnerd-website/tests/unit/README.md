# Unit tests

Standalone Node-only tests for the production logic that's inline in `index.js`. No Playwright, no jest, no test runner, no npm dependencies. Each file is a single self-contained script that runs with plain `node` and exits 0 on green / 1 on any failure.

## Why these exist

The main website's `index.js` is 200KB+ of inline JS, with small pieces of logic (the dedup function, the PDF filename transform, the markdown formatter, etc.) buried inside larger functions. The smoke tests in `tests/e2e/` only verify the wiring — they wouldn't catch a regression in the dedup threshold or a typo in the NFKD regex. These unit tests pin the actual behavior of those small pieces.

## How to run

```bash
cd newsnerd/customnerd-website
node tests/unit/test_dedup.js     # 14/14
node tests/unit/test_filename.js  # 19/19
```

Both scripts load `index.js`, slice the function/chain out by string-matching a known marker, and `eval` it in a `new Function()` namespace. If someone refactors the production chain without updating the test, the slice will be out of date and the tests will diverge — that's the regression alarm.

## What's covered

### `test_dedup.js` — `dedupSummarySentences` at `index.js:392-440`

14 tests covering:
- empty / null / undefined / non-string inputs
- single sentence pass-through
- two identical long sentences (drops the second)
- two paraphrased long sentences (drops the second)
- two distinct sentences (both kept)
- short sentences (≤4 words) kept verbatim (not deduped)
- threshold 0 behavior (only first kept)
- NaN threshold falls back to default 0.55
- **cross-paragraph dedup happens** (pinned: the function comment says "only WITHIN a paragraph" but the code's `seen` array is function-scope, so dedup actually crosses `\n\n` boundaries)
- distinct paragraphs both survive
- performance on 100-sentence input (<100ms)

### `test_filename.js` — PDF filename transform at `index.js:1386-1392`

19 tests covering:
- Shasha's canonical example: `"flooding in Nepal"` → `flooding_in_nepal`
- empty / null / undefined / whitespace-only / punctuation-only / emoji-only → all fall back to `newsnerd`
- accented characters stripped (NFKD + diacritic regex): `café` → `cafe`, `naïve résumé über` → `naive_resume_uber`
- uppercase lowered, mixed separators collapsed, digits preserved
- leading/trailing punctuation and spaces trimmed
- 100-char input capped at 80 chars cleanly (no trailing `_`)
- non-ASCII runs between two ASCII words keep the underscore; trailing non-ASCII gets trimmed

## Adding a new unit test

1. Pick a small piece of inline logic in `index.js` that's risky enough to test.
2. Find a stable marker (e.g. `const myFn = ` or `function myFn(`) that starts the logic.
3. Walk forward to the end (semicolon for chains, matching `}` for function blocks).
4. Wrap the slice in a `new Function()` body that returns the value.
5. Write `test_*` functions in the `tests` object. Use `assertEqual` / `assertIncludes` / etc.
6. The runner at the bottom iterates `Object.entries(tests)`, calls each, prints PASS/FAIL, and exits 1 on any failure.

Pattern reference: see the existing tests. Both use the same approach.

## Known limitations

- The slice is by string match. If the production marker is renamed, the test silently loads nothing. Consider a `console.warn` when the marker is not found.
- Tests run on the production `index.js` as it is on disk. They don't mock anything.
- Performance tests are smoke-level (e.g. <100ms for 100 sentences). They're not micro-benchmarks.
