# Task 1 pilot: claim-recoverability analysis

For Task 1 (paywalled article understanding): measures how much of a
paywalled target article's atomic claims can be recovered from freely
available secondary coverage of the same event.

## Method

1. Start from per-source atomic claim JSONs (the Stage 0 schema:
   claim, claim_type, evidence_type, attribution, source_wing).
2. Embed every claim (text-embedding-3-small) and shortlist the top-4
   pool candidates per target claim by cosine similarity.
3. Ask a model (gpt-4o-mini, temperature 0) to judge each target claim
   against only its shortlist: covered / partial / unique.
4. Manually validate: re-check every covered/partial verdict against the
   actual pool claims, and spot-check unique verdicts against the full
   pool (not just the shortlist) for shortlist misses.

`synthetic_fixture/` is a small invented example (a fictional ferry
closure) so the pipeline runs end to end without the real data:

```
export OPENAI_API_KEY=...
python3 coverage_analysis.py --claims-dir synthetic_fixture --target target_claims.json
```

## Pilot result (one event cluster, manually validated)

Target: one paywalled US national outlet's article (93 atomic claims).
Pool: 74 claims from three freely available outlets covering the same
event (left / center / right lean).

| verdict | claims | share |
|---|---|---|
| covered | 4 | 4.3% |
| partial (2 weak) | 8 | 8.6% |
| no match found in this pool | 81 | 87.1% |

Read the last row as "no match found in this fixed pool of 74 claims",
not "unrecoverable in general" - a larger pool (more outlets, commentary,
social sources) could only move claims out of that row.

What travels: the event skeleton. All four covered claims are core
facts - that the event happened, who was arrested, one official's role,
and one quote a free outlet also carried. Official statements mostly
survive. What does not travel: on-record quotes (43 of 44 have no pool
match) and most reporting detail.

By evidence type (model pass, pre-validation):

| evidence type | covered | partial | no match |
|---|---|---|---|
| official statement | 2 | 1 | 1 |
| on-record quote | 1 | 0 | 43 |
| reporting | 7 | 3 | 35 |

Two of the eight partials are weak matches (a generic "expanded
operations" claim standing in for an operation name plus arrest count,
and a generic goal statement); treat them as borderline.

## Limits

- One event cluster, one paywalled article: a pilot, not a general rate.
- Verdicts are model judgments over an embedding shortlist (top-4); the
  manual pass found the model over-counted "covered" (10 -> 4 after
  validation), so always validate before quoting numbers.
- The unique row is bounded by this pool: 74 claims from 3 outlets.
- Claim extraction itself (Stage 0) is upstream of this analysis; any
  extraction errors carry through.

## Judge-output validation

Each batch is accepted only when every requested target appears exactly once,
with a supported verdict and a nonempty reason. Covered/partial verdicts must
cite an actual candidate shown for that specific target; unique must not cite
a match. Out-of-batch targets, duplicate or missing results, invented candidate
IDs and unknown verdicts abort the run with ValueError before a result file is
written. A malformed response is not silently converted to unique. Existing
output files remain unchanged when validation fails.

This checks response completeness and reference binding, not factual quality.
A structurally valid model verdict can still be wrong and still needs manual
review. No extra model call or retry is introduced. Offline checks:

```
python3 -m unittest discover -s task1_coverage -v
```
