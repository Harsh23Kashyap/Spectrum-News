# Evidence-gate regression results - 11 October 2026

Scope: deterministic added-article filtering on PR8, not a live answer-quality benchmark.

| Fixture | Before | After |
|---|---|---|
| Stale record, malformed None, fresh relevant record | All three returned, including stale/None | Only fresh record kept; two explicit rejections |
| Empty title with title_original | Relevant evidence rejected | Original title used |
| Stale published_at alias | Stale evidence kept | Stale evidence rejected |
| Publisher article path mentions reddit.com | Publisher rejected as low quality | Only hostname checked; kept |
| Distinct developments share first six words | Second story dropped | Both distinct full headlines kept |

No UI changed. No screenshot claim. No model calls or API spend.

## Original gate baseline
```text
........                                                                 [100%]
8 passed in 0.02s
```

## Reproductions before fix
```text

FAILED newsnerd/customnerd-backend/test_evidence_quality.py::InputBoundaryRegression::test_malformed_item_does_not_restore_stale_evidence
FAILED newsnerd/customnerd-backend/test_evidence_quality.py::InputBoundaryRegression::test_published_at_alias_cannot_bypass_recency
FAILED newsnerd/customnerd-backend/test_evidence_quality.py::InputBoundaryRegression::test_publisher_url_path_does_not_act_like_host
FAILED newsnerd/customnerd-backend/test_evidence_quality.py::InputBoundaryRegression::test_same_first_six_words_are_not_identical_stories
FAILED newsnerd/customnerd-backend/test_evidence_quality.py::InputBoundaryRegression::test_title_original_and_abstract_are_used
5 failed, 8 passed in 0.05s
```

## Updated gate
```text
.............                                                            [100%]
13 passed in 0.03s
```

## Targeted gate + augmentation + fulltext + escalation suite
```text
....................................                                     [100%]
36 passed in 0.14s
```

## Wider attempted suite limitation
The 49-test attempt returned 42 pass / 7 failure. All seven failures occurred importing helper_functions because pandas is absent in the isolated test environment. No passing full-app or live-provider claim is made. Full pinned dependency installation and live query benchmark are not part of these results.

Run targeted suite from repo root:
```bash
PYTHONPATH=newsnerd/customnerd-backend python -m pytest -q newsnerd/customnerd-backend/test_evidence_quality.py newsnerd/customnerd-backend/test_agentic_engine.py newsnerd/customnerd-backend/test_fulltext.py newsnerd/customnerd-backend/test_selective_escalation.py
```
