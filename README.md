# skill-prove

Evidence-based improvement loop for agent skills: formulate a refutable hypothesis, test the unmodified baseline against your candidate change in isolated blinded workspaces, grade mechanically + with a blinded adversarial judge, then **PROMOTE**, **HARDEN**, or **REJECT** the edit.

## Structure

- `skills/skill-prove/SKILL.md` — 6-step prove-it-or-drop-it workflow
- `skills/skill-prove/RUBRIC.md` — hard vetoes, 30-point rubric, anti-bias rules, and blinded judge prompt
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
