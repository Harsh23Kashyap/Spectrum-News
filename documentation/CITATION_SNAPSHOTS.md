# Citation snapshot lifetime (issue 6)

The old reference URL contains an array index only. In local Chrome, after answer B overwrites `referenceObject`, reloading answer A's URL displays Article B and its unrelated analysis.

This change saves one immutable localStorage snapshot per answer, containing main and Google groups. Reference URLs include the snapshot ID. The page captures its answer ID once, so a second tab cannot change the sources used to generate its links. Each snapshot has its own key, avoiding a shared-index race between tabs.

After the change, the original A URL still displays Article A after B. The Google group also stays bound to A. Missing, invalid, corrupt and legacy unversioned links show an unavailable/expired message rather than guessing from the latest array. The article button is disabled and its stale URL cleared in those cases.

## Verification

From the repository root:

```
node --test tests/reference_snapshots.test.js
```

Five offline tests pass: actual reference loader A/B replay for both groups, parallel page contexts, malformed/missing/legacy links, corrupt/quota failures, and actual link formatter identity pinning after latest arrays change. JavaScript syntax checks pass for index.js, reference.js and reference_snapshots.js.

Local headless Chrome additionally replayed the old loader and new page, confirmed A -> B -> reload A before/after, checked Google and the disabled missing-source button. Screenshots were inspected after removing transition animations. External requests were blocked; no production query or model call ran.

## Limits

Snapshots remain local to the browser/origin. Clearing storage or opening a link on another device makes it unavailable. Old unversioned URLs intentionally fail closed. Snapshots are not automatically deleted, so storage quota can eventually be reached; a failed save creates no reference link and shows a snapshot-unavailable note. Existing latest-answer storage remains for UI/PDF compatibility. This does not fix unrelated reference rendering/HTML safety work already tracked in PR5.
