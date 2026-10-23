# Agentic engine: what each part is allowed to do

Everything here is off unless `NEWSNERD_AGENTIC=1`. Any failure falls back to the normal pipeline.

**Routing (deterministic).** `news_intent.route` picks a category by keyword rules, then light or heavy.
Light: short single-fact asks. Heavy: disputed, multi-part or investigative topics. `NEWSNERD_FORCE_MODE` overrides it for benchmarks only.

| | Light | Heavy |
|---|---|---|
| Added sources | feeds + Brave (if keyed) + Google News search | all of those + Bing News + GDELT |
| Added articles | at most 3 | up to the outlet cap |
| Critic | none | up to 2 rounds |

**Evidence gate (before the critic).** Added articles only. Rejected for: weak relation to the question, older than 2x the window,
low-quality domain, duplicate story. Every rejection is logged with its reason.

**Critic (what it may flag).** Dangling citation, no citations, thin outlet mix, missing section, unverified quote,
unsupported number, allegation stated as fact, too short. Safe repairs only: drop dangling [n], unquote unverified quotes.
It may ask for ONE broader retrieval pass per round when coverage is the problem. Hard cap: 2 rounds, then the answer ships as is.
Not built: LLM rewrite, claim-level support check inside the loop (the benchmark judge does that offline).

**Search providers.** Each has call spacing, a 10 minute cache and a circuit breaker (opens on a 429 or 3 failures, 5 minute cool-down).
RSS sources are best effort. Set `BRAVE_API_KEY` to add an authenticated news search. Snippets only; no full-text extractor yet.

**Trace.** One `NNTRACE {...}` JSON log line per answer: question, mode, provider status, added count, rejected docs and reasons, critic findings.

**Window 2** is the separate `POST /reference_chat` endpoint (encyclopedia and archive documents only).
