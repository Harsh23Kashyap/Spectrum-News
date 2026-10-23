# Full-text extractor A/B, October 7, 2026

New 17-question set, one run per configuration. Light mode in both. Same question set and local source tree; only NEWSNERD_FULLTEXT differs. English query language declared explicitly, local translation guard enabled. No production deployment.

| Configuration | Answers with citations | Supported | Partial | Unsupported | Fake-topic questions with irrelevant citations | Full-text citation documents |
|---|---:|---:|---:|---:|---:|---:|
| Extractor on | 10/17 | 36/52 (69.2%) | 8/52 (15.4%) | 8/52 (15.4%) | 2/4 | 10/55 (18.2%) |
| Extractor off | 10/17 | 37/48 (77.1%) | 5/48 (10.4%) | 6/48 (12.5%) | 2/4 | 0/55 |

No fabricated announcement, treaty event, election result or senator statement was observed across the four invented-topic answers in either configuration. Two answers in each configuration explicitly said the sources did not cover the invented subject, but attached unrelated citations. That is citation pollution, not evidence of a fabricated event.

The extractor reached some documents but showed no answer-coverage or support improvement in this single small run. This is not enough to estimate a stable treatment effect: generation varies, the answers contain different claim counts, and there are no repeats or confidence intervals.

Support is judged by gpt-6-luna against citation title + abstract + summary, not an independent check against original publisher full text. Only citation-bearing sentence fragments are scored; uncited claims are not measured. Abstract and summary can repeat the same generated material. No judge errors. content_access=full_text is pipeline metadata, not an independent extraction audit.

One question per configuration (Oyu Tolgoi) exceeded the runner's polling window. Its completed result was recovered from the original live session without rerunning the answer. All 17 results are now non-null. Earlier ft_on/ft_off outputs were invalid due missing retrieval modules and are excluded.

Question list: questions17.txt. Judge output: ft_on2.judged2.json and ft_off2.judged2.json.
