# Restored benchmark model exposure, October 7, 2026

The restored OpenAI execution code requested gpt-4-turbo on final synthesis and most upstream tasks, with gpt-3.5-turbo-0125 on relevance extraction. Earlier claims that the whole benchmark used approved cheap models were not grounded. The judge separately requested gpt-6-luna.

Retained server logs since restore contain 573 successful chat-completions HTTP responses across all tasks. These logs do not include request model or usage tokens, so they are not a model-specific billing ledger.

Synthesis markers and returned outputs agree on 38 final synthesis blocks: 21 main answers and 17 supplemental Google News answers. The restored code requests gpt-4-turbo for those calls. No retries are evident on that direct synthesis path. This is a reconstruction from retained logs/code, not a provider receipt.

Token proxy for those 38 synthesis blocks:
- Returned displayed output: about 16,000 tokens. Includes later coverage/disclaimer material, so not exact model completion usage.
- Input estimate: roughly 45,000-135,000 tokens from lean versus full citation-object representations plus system prompt/question overhead. The exact injected evidence was not captured at the time. Citation objects can contain extra metadata absent from the prompt, while evidence can contain non-cited items missing from this proxy. This is a rough range, not a guaranteed upper/lower bound.

These numbers exclude input/output token usage for hundreds of query-generation, summary and other upstream calls. No dollar estimate is reported without current provider pricing and an actual usage ledger.

Both benchmark servers stopped when this was discovered. Startup now defaults to gpt-6-luna, rejects a selected model outside {gpt-6-luna, gpt-6.1-sol}, and installs an OpenAI API-boundary guard that rejects any outgoing model outside that allowlist. All execution functions read the startup's approved benchmark model. No new live API requests were used to test the guard.

This enforcement is local benchmark startup only; production paths are unchanged. Raw benchmark scores remain exploratory and use different generation/judge models, contrary to the earlier cheap-only assumption.
