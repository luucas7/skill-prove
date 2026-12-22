# skill-prove

Form a hypothesis about a skill edit, compare the baseline and candidate in isolated workspaces, and check the results mechanically and with a blinded judge. Record a decision and the evidence that supports it.

## Structure

- `skills/skill-prove/SKILL.md` — 7-step workflow from hypothesis to retrospective
- `skills/skill-prove/RUBRIC.md` — hard vetoes, 30-point rubric, anti-bias rules, and blinded judge prompt
- `skills/skill-prove/RETROSPECTIVE.md` — results table, reporting conventions, and limits of the comparison
- `skills/skill-prove/scripts/sandbox.py` — isolated sanitized A/B workspace builder, dirty-tree verifier, hidden-probe runner, and blinded diff exporter
- `skills/skill-prove/scripts/audit_transcripts.py` — transcript metrics extractor (turns, tool calls, failures, tracebacks, tokens, latency, skill files read, contamination leaks)

## Install

```bash
ln -s /home/lucas/Documents/skill-prove/skills/skill-prove ~/.agents/skills/skill-prove
```

## Verify locally

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v
```
