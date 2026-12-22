# Trial retrospective

Write this after unblinding. Use the mechanical scorecard and judge verdict for quality, the transcript audit for runtime and usage, and raw tool results for how much content the agent actually read. Keep the per-pair results and artifact paths in the trial kit. A grouped verdict still represents the number of independent worker pairs, even when the judge runs twice.

Start with the decision, hypothesis, sample size, and pre-registered bar. Identify the prompt and output languages, model configuration, and reference-access behavior when they affect interpretation.

| Metric | Baseline | Candidate | Candidate change or observation |
| --- | ---: | ---: | --- |
| Blinded score /30 | | | Include reversed-order verdict when used |
| Vetoes and task probes | | | Report failed checks and any quality regression |
| Turns / tool calls / failed calls | | | |
| Input tokens, including cache | | | |
| Cached / uncached input tokens | | | |
| Output tokens | | | |
| Wall time | | | |
| Skill files and amount of content read | | | Distinguish excerpts from full reads |

Report a single pair as observed. For multiple pairs, give each arm's mean judge score, sum count metrics from complete pairs, and give median wall time. Show meaningful per-pair differences and flag incomplete pairs. Use absolute changes for zero baselines and percentages where they clarify a nonzero baseline. Use `unavailable` for telemetry without supporting evidence. Count cache reads within gross input when the telemetry supports it. Distinguish session-level usage from file size or content returned by a tool.

End with what changed, what may explain the difference, and which claim the trial can support. Check for unequal prompts, output languages, file ranges read, retries, or cache conditions. If a plausible confound prevents attribution, record the control needed to isolate the change. Link the scorecard, audit, and blinded verdict.
