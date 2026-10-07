# Selective escalation controller (experimental)

The controller is off unless both NEWSNERD_AGENTIC=1 and NEWSNERD_SELECTIVE_HEAVY=1. It accepts LIGHT and HEAVY callbacks. The HEAVY callback runs at most once; callbacks own retrieval, synthesis and measured usage.

Triggers: explicit conflict signal, unsupported-key-claim signal, measured confidence below 0.6, or fewer than two evidence documents/outlets. The thin-evidence trigger is a heuristic. Router/category confidence is not answer confidence and is never used.

No credible evidence or an opening abstention skips HEAVY. Strong evidence skips HEAVY. Failures keep the LIGHT result. A HEAVY answer is selected only if a provided validation callback says it is supported and none of the trigger reasons remains. Without validation, rescue stays unknown and LIGHT stays selected. An honest HEAVY abstention may replace LIGHT and is not called a rescue.

Trace fields: light_answer, escalation_reason, heavy_answer, rescued (true/false/null), rescue_status, selected, light_latency_seconds, latency_delta_seconds, token_delta, cost_delta_usd, final_quality, error. Token/cost delta is the added HEAVY usage, if provided by the callback. Unknown usage/cost is null, never a guessed dollar amount. NNESCALATION emits one JSON log record when an emit callback is supplied.

Built: controller and seven mocked tests. Not wired yet into the live NewsNerd pipeline. No OFF/LIGHT/selective benchmark has run. Before benchmarking, supply retrieval/synthesis/claim-validation/usage callbacks and confirm citation numbering uses the selected evidence. Do not infer rescue from having more documents or longer text.
