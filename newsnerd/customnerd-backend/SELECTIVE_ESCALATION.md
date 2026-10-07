# Selective escalation controller (experimental)

The controller is off unless both NEWSNERD_AGENTIC=1 and NEWSNERD_SELECTIVE_HEAVY=1. It accepts LIGHT and HEAVY callbacks. The HEAVY callback runs at most once; callbacks own retrieval, synthesis and measured usage.

Triggers: explicit conflict signal, unsupported-key-claim signal, measured confidence below 0.6, or fewer than two evidence documents/outlets. The thin-evidence trigger is a heuristic. Router/category confidence is not answer confidence and is never used.

No credible evidence or an opening abstention skips HEAVY. Strong evidence skips HEAVY. Failures keep the LIGHT result. A HEAVY answer is selected only if a provided validation callback says it is supported and none of the trigger reasons remains. Without validation, rescue stays unknown and LIGHT stays selected. An honest HEAVY abstention may replace LIGHT and is not called a rescue.

Trace fields: light_answer, escalation_reason, heavy_answer, rescued (true/false/null), rescue_status, selected, light_latency_seconds, latency_delta_seconds, token_delta, cost_delta_usd, final_quality, error. Token/cost delta is the added HEAVY usage, if provided by the callback. Unknown usage/cost is null, never a guessed dollar amount. NNESCALATION emits one JSON log record when an emit callback is supplied.

Built: live OpenAI synthesis helper calls LIGHT, model-assesses evidence support, retrieves one broader filtered provider pass on the trigger, resynthesizes, validates, and selects the result. The selected evidence list is updated and bound to citation assembly. Requires guarded approved-model startup, AGENTIC and SELECTIVE_HEAVY flags. Failing heavy retrieval returns LIGHT; no new evidence also keeps LIGHT.

Measured API tokens include extra synthesis and validation during HEAVY in guarded startup. Cost delta stays null without verified pricing. Latency includes retrieval, synthesis and validation. Model validation confidence is uncalibrated and rescue is model-assessed, not independent publisher-truth verification. A validator error on initial LIGHT can still surface an application fallback; benchmark must reject error answers.

No live OFF/LIGHT/selective benchmark has run. Unit tests cover controller and adapter with mocked retrieval/model callbacks. Next step is a guarded live sanity and the frozen-set comparison. Supplemental synthesis currently traverses the same helper and can escalate too; account for that extra usage.
