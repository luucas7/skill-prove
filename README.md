# skill-prove

Did the skill edit improve the result, reduce tool calls, or save tokens?

skill-prove is an agent skill for testing a proposed skill edit in a blinded A/B trial. It compares the baseline and candidate on the same task in isolated workspaces and records whether the change met the bar you set before the trial.

## How it works

**Define → draft → approve → run → judge → report.** Agree on the task, pass criteria, and run budget before launching workers. Two fresh agents test the two versions. Mechanical checks and a blinded judge assess the results, and the retrospective reports quality, turns, tool calls, token use, and wall time.

## Install

Authenticate Git to GitHub with an account that has access to this repository.

```bash
npx skills add luucas7/skill-prove -g
```

The trial scripts use Python 3 and Git. Live trials need a runtime that can launch fresh workers and a separate judge.

## Usage

In Codex, invoke `$skill-prove` with the skill and the change you want to test.

```text
Use $skill-prove to test whether moving the examples into a reference file
saves input tokens while preserving output quality. Use the same task for both versions.
```

Use `/skill-prove` in clients that expose skills as slash commands. The [workflow](skills/skill-prove/SKILL.md), [judging rubric](skills/skill-prove/RUBRIC.md), and [retrospective template](skills/skill-prove/RETROSPECTIVE.md) describe the evidence each trial produces.

## Verify locally

```bash
python3 -B -m unittest discover -s tests -v
```
