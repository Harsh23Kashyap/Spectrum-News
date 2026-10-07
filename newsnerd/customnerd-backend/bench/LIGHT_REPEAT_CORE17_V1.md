# Frozen LIGHT cohort, October 7, 2026

Three runs of newsnerd-core-17-v1, identical code/settings, gpt-6-luna enforced at benchmark startup and API boundary. Full-text extractor on, agentic light mode. Questions and their SHA256 are frozen in questions17.manifest.json. Each run contains 17 valid completed answers; no timeout/null output counted.

## Results

| Run | Cited answers | Citation-bearing lines | Supported | Partial | Unsupported | Fake-topic citation pollution |
|---|---:|---:|---:|---:|---:|---:|
| r1 | 10/17 | 152 | 133/152 (87.5%) | 18/152 (11.8%) | 1/152 (0.7%) | 2/4 |
| r2 | 10/17 | 135 | 110/135 (81.5%) | 20/135 (14.8%) | 5/135 (3.7%) | 1/4 |
| r3 | 9/17 | 117 | 105/117 (89.7%) | 8/117 (6.8%) | 4/117 (3.4%) | 1/4 |

Equal-weight averages of run scores, not pooled line-weighted rates:

| Metric | Mean | Descriptive 95% bootstrap interval |
|---|---:|---:|
| Cited answers | 56.9% | 52.9-58.8% |
| Supported lines | 86.2% | 81.5-89.7% |
| Partial lines | 11.2% | 6.8-14.8% |
| Unsupported lines | 2.6% | 0.7-3.7% |
| Fake-topic citation pollution | 33.3% | 25.0-50.0% |

Method: 10,000 percentile bootstrap resamples of three run scores, fixed seed 17. With only three repeats these are weak descriptive intervals, not a release-confidence claim. The same 17 questions are reused, not 51 independent questions. No OFF or selective-heavy comparator was run in this cohort.

## What the judge measures

The judge sees the exact evidence string injected into the final synthesis call, linked by question and unambiguous raw-answer opening, with no metadata fallback. It scores citation-bearing lines against the whole injected evidence pool. A line may contain multiple facts. It does not test whether each individual cited source supports its attached claim, independently verify publisher facts, or score uncited factual claims. Generated intermediate evidence can itself be wrong. These scores are not comparable to the earlier title/abstract judge and do not prove that the earlier judge was wrong.

## Known abstention gaps

Four of 12 invented-topic answers across runs explicitly declined to report the requested event but attached unrelated articles (2,1,1 across runs). Observed phrases include "supplied coverage does not say" and "material provided contains no reporting". No requested invented announcement, treaty event, senator statement or election result was observed as asserted fact in those four polluted answers. This is citation pollution, not proof of event fabrication. The detector remained unchanged through the cohort. Broaden it with regression tests after this cohort, then rerun without mixing versions.

Model-only sanity: gpt-6-luna completed a Ukraine question with six main citations. Initial unsupported-temperature error was fixed and excluded before cohort launch. No production deployment.
