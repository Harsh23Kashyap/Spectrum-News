# OFF / LIGHT / selective: core-17-v1

October 7, 2026. One fresh run per configuration, luna only, same frozen code and17 questions.51/51 completed;17/17 exact-context judged per config. No deployment.

## Main-output results

| Config | Cited answers | Cited lines | Supported | Partial | Unsupported | Fake citation pollution | Generation tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| off | 17/17 | 155 | 137 (88.4%) | 16 (10.3%) | 2 (1.3%) | 4/4 | 212,239 |
| light | 9/17 | 124 | 102 (82.3%) | 18 (14.5%) | 4 (3.2%) | 1/4 | 106,639 |
| selective | 6/17 | 88 | 78 (88.6%) | 7 (8.0%) | 3 (3.4%) | 1/4 | 205,014 |

The judge checks citation-bearing lines against whole exact injected evidence, not individual cited sources, publisher truth, or uncited claims. Citation pollution means an invented-topic answer returned citations, not that the judge proved a fabricated event. Main output only; HEAVY selections in this run were supplemental. Fewer cited answers can make conditional support look better, so these percentages do not establish overall quality improvement.

## Selective behavior and tokens

18 synthesis windows including main and supplemental.12 triggered,5 generated HEAVY answers,3 selected model-assessed rescues (25% of triggered windows),7 failed broadening attempts. All3 selections were supplemental: Great Green Wall, Marinus Link, Gaza. No main-output rescue.

44,895 actual extra HEAVY tokens measured within passes. Total selective generation is98,375 tokens above LIGHT; that unpaired difference includes validators and differing live retrieval/workloads and is not a causal HEAVY cost estimate. Generation ledger includes all successful guarded OpenAI responses. Exact-context judge usage is recorded separately in JSON. No verified pricing, dollars remain unknown.

## Selected rescue pairs

| Supplemental question | LIGHT supported/partial/unsupported | HEAVY supported/partial/unsupported |
|---|---:|---:|
| Great Green Wall |5/1/0|16/0/0|
| Marinus Link |25/2/0|22/1/0|
| Gaza |27/1/0|22/1/0|

Each version was judged against its own exact evidence. Line sets differ. No unsupported line in either version, so controller rescue labels do not demonstrate repair of unsupported claims. The controller selected these because its evidence/support heuristic passed after broadening, not because an independent truth check confirmed rescue.

## Citation check and remaining defects

For all3 selected HEAVY supplemental answers, returned citation titles follow the selected evidence order and inline numbers stay in range. However, Google News links often become publisher homepages rather than article links:1/3 Great Green Wall,8/10 Marinus,9/12 Gaza. This is a citation-link defect, not verified article resolution. Main non-abstaining outputs can also retain unrelated fallback citations. LIGHT and selective still have1/4 fake-topic citation pollution in this fresh run; the earlier clean4-question subset is not a universal guarantee.

## Interpretation

This is a small exploratory comparison, one run per config, with live retrieval rather than identical replayed evidence. No confidence interval or release claim. OFF has widespread irrelevant citations; LIGHT lowers token use and citation pollution in this run. Selective added substantial tokens but demonstrated no main-output rescue. Before treating selective as a quality improvement, fix citation link/fallback behavior and evaluate more repetitions with matched evidence, main/supplemental outcomes separated.
