#!/usr/bin/env python3
"""Audit paired agent transcripts for turns, tool failures, tokens, skill reads, and leaks."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


def _parse_ts(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _summarize_slice(
    events: list[dict[str, Any]],
    *,
    skill_name: str,
    forbidden_substrings: list[str],
) -> dict[str, Any]:
    turns = 0
    tool_calls = 0
    failed_calls = 0
    python_tracebacks = 0
    input_tokens = 0
    cache_read_tokens = 0
    output_tokens = 0
    skill_files_read: list[str] = []
    leaks: list[dict[str, str]] = []
    failed_samples: list[dict[str, Any]] = []

    skill_marker = f"/{skill_name}/"

    for ev in events:
        if ev.get("type") == "PLANNER_RESPONSE" or ev.get("role") == "assistant":
            turns += 1
            input_tokens += int(ev.get("input_tokens", 0) or 0)
            cache_read_tokens += int(ev.get("cache_read_tokens", 0) or 0)
            output_tokens += int(ev.get("output_tokens", 0) or 0)
            for tc in ev.get("tool_calls", []) or []:
                tool_calls += 1
                name = str(tc.get("name", ""))
                args_obj = tc.get("args", {})
                args_text = json.dumps(args_obj, ensure_ascii=False)
                if name in {"read_file", "Read", "view_file"}:
                    read_path = ""
                    if isinstance(args_obj, dict):
                        read_path = str(args_obj.get("Path") or args_obj.get("file_path") or args_obj.get("path") or "")
                    if skill_marker in read_path:
                        fname = Path(read_path.strip('"')).name
                        if fname not in skill_files_read:
                            skill_files_read.append(fname)
                    for bad in forbidden_substrings:
                        if bad and bad in read_path:
                            leaks.append({"tool": name, "matched": bad, "excerpt": read_path[:140]})
                else:
                    for bad in forbidden_substrings:
                        if bad and bad in args_text and name in {"edit_file", "write_file", "Edit", "Write"}:
                            leaks.append({"tool": name, "matched": bad, "excerpt": args_text[:140]})

        exit_code = ev.get("exit_code")
        if exit_code not in (None, 0):
            failed_calls += 1
            content = str(ev.get("content", ""))
            if "Traceback (most recent call last)" in content:
                python_tracebacks += 1
            failed_samples.append({
                "step": ev.get("step_index"),
                "exit_code": exit_code,
                "excerpt": content[:220],
            })

    t0 = next((_parse_ts(e.get("created_at")) for e in events if _parse_ts(e.get("created_at"))), None)
    t1 = next((_parse_ts(e.get("created_at")) for e in reversed(events) if _parse_ts(e.get("created_at"))), None)
    duration_sec = round((t1 - t0).total_seconds(), 1) if (t0 and t1) else None

    return {
        "planner_turns": turns,
        "tool_calls": tool_calls,
        "failed_tool_calls": failed_calls,
        "python_tracebacks": python_tracebacks,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "total_prompt_tokens": input_tokens + cache_read_tokens,
        "output_tokens": output_tokens,
        "duration_sec": duration_sec,
        "skill_files_read": skill_files_read,
        "contamination_leaks": leaks,
        "failed_samples": failed_samples,
    }


def audit_transcript(
    path: Path,
    *,
    skill_name: str,
    split_marker: str | None = None,
    forbidden_substrings: list[str] | None = None,
) -> dict[str, Any]:
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    forbidden = forbidden_substrings or []
    result: dict[str, Any] = {
        "total": _summarize_slice(events, skill_name=skill_name, forbidden_substrings=forbidden),
    }
    if split_marker:
        split_idx = next((i for i, ev in enumerate(events) if split_marker in json.dumps(ev, ensure_ascii=False)), None)
        if split_idx is not None:
            result["phase_1"] = _summarize_slice(events[:split_idx], skill_name=skill_name, forbidden_substrings=forbidden)
            result["phase_2"] = _summarize_slice(events[split_idx:], skill_name=skill_name, forbidden_substrings=forbidden)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", required=True, help="path to Run Alpha transcript.jsonl")
    parser.add_argument("--beta", required=True, help="path to Run Beta transcript.jsonl")
    parser.add_argument("--skill-name", required=True, help="skill folder name to track opened files")
    parser.add_argument("--split-marker", help="optional text marker splitting Phase 1 (planning) and Phase 2 (execution)")
    parser.add_argument("--forbid", action="append", default=[], help="forbidden path substring flagging cross-contamination (repeatable)")
    parser.add_argument("--alpha-forbid", action="append", default=[], help="extra forbidden substring for Alpha only (e.g., Beta workspace name)")
    parser.add_argument("--beta-forbid", action="append", default=[], help="extra forbidden substring for Beta only (e.g., Alpha workspace name)")
    args = parser.parse_args(argv)

    report = {
        "Run Alpha": audit_transcript(
            Path(args.alpha),
            skill_name=args.skill_name,
            split_marker=args.split_marker,
            forbidden_substrings=[*args.forbid, *args.alpha_forbid],
        ),
        "Run Beta": audit_transcript(
            Path(args.beta),
            skill_name=args.skill_name,
            split_marker=args.split_marker,
            forbidden_substrings=[*args.forbid, *args.beta_forbid],
        ),
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
