# Spectrum News: where things stand and next steps

A single place to see what is done and what is next, so the work is not spread across threads. Draft for review. Please edit anything that is wrong.

## Task 1: Paywalled article understanding

Done
- The claim-recoverability pilot (`task1_coverage/`) is present on `main`.
- Pilot result on the Stage 0 event cluster (from `task1_coverage/README.md`): of 93 target claims, 4 covered, 8 partial, 81 with no match in this pool of 74 claims. It is one cluster, so it is a pilot and not a general rate. Verdicts were checked by hand; always validate before quoting numbers.

Next
- More event clusters (a paywalled article plus free coverage of the same event), so the result is more than a single-cluster pilot.
- Confirm that the recoverability gap is the right Task 1 question.

## Task 2: Source trustworthiness

Plan
- Use Ground News only for its published factuality ratings, with credit and a link to the source page, shown as "ground.news factuality rating: <rating>" for retrieved sources it rates.
- Refresh ratings from the live source page when displayed. Outlets without a rating stay "Unknown factuality".
- Bias is secondary; factuality is the focus.

## Evaluation (after the draft is reviewed)

This is the evaluation plan proposed by Professor Shasha.

- Take international news headlines from several major papers (for example the Economist, WSJ, Le Monde, and leading papers in India and China).
- Ask the same questions of several aggregators, including Ground News.
- Run over 10 days, 10 headlines per day.
- First compare using default English settings. Then check whether local press from each headline's source adds more points.
- Summarize the functionality differences as a checkmark table.

## Not done yet

- No additional event clusters, evaluation runs or comparison table were verified in this review.
