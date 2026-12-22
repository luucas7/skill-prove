import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "skill-prove" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import audit_transcripts  # noqa: E402


class AuditTranscriptsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def _write_jsonl(self, name: str, events: list[dict]) -> Path:
        p = self.base / name
        p.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
        return p

    def test_splits_phases_counts_metrics_and_flags_leaks(self):
        alpha = self._write_jsonl("alpha.jsonl", [
            {
                "step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-22T00:00:00Z",
                "input_tokens": 1000, "cache_read_tokens": 5000, "output_tokens": 200,
                "tool_calls": [{"name": "read_file", "args": {"Path": "/ws/north/.agents/skills/demo/SKILL.md"}}],
            },
            {"step_index": 2, "content": "Approved. Execute.", "created_at": "2026-12-22T00:00:10Z"},
            {
                "step_index": 3, "type": "PLANNER_RESPONSE", "created_at": "2026-12-22T00:00:15Z",
                "input_tokens": 2000, "cache_read_tokens": 8000, "output_tokens": 400,
                "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 x.py"}}],
            },
            {
                "step_index": 4, "exit_code": 1, "created_at": "2026-12-22T00:00:25Z",
                "content": "Traceback (most recent call last):\nKeyError: 'x'",
            },
        ])
        beta = self._write_jsonl("beta.jsonl", [
            {
                "step_index": 1, "type": "PLANNER_RESPONSE", "created_at": "2026-12-22T00:00:00Z",
                "input_tokens": 500, "cache_read_tokens": 1000, "output_tokens": 100,
                "tool_calls": [{"name": "read_file", "args": {"Path": "/ws/north/secret.py"}}],
            },
        ])

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = audit_transcripts.main([
                "--alpha", str(alpha),
                "--beta", str(beta),
                "--skill-name", "demo",
                "--split-marker", "Approved. Execute.",
                "--beta-forbid", "/ws/north/",
            ])
        self.assertEqual(rc, 0)
        res = json.loads(buf.getvalue())
        a_tot = res["Run Alpha"]["total"]
        self.assertEqual(a_tot["planner_turns"], 2)
        self.assertEqual(a_tot["tool_calls"], 2)
        self.assertEqual(a_tot["failed_tool_calls"], 1)
        self.assertEqual(a_tot["python_tracebacks"], 1)
        self.assertEqual(a_tot["total_prompt_tokens"], 16000)
        self.assertEqual(a_tot["duration_sec"], 25.0)
        self.assertEqual(a_tot["skill_files_read"], ["SKILL.md"])
        self.assertEqual(a_tot["contamination_leaks"], [])
        self.assertEqual(res["Run Alpha"]["phase_1"]["planner_turns"], 1)
        self.assertEqual(res["Run Alpha"]["phase_2"]["failed_tool_calls"], 1)

        b_tot = res["Run Beta"]["total"]
        self.assertEqual(len(b_tot["contamination_leaks"]), 1)
        self.assertEqual(b_tot["contamination_leaks"][0]["matched"], "/ws/north/")


if __name__ == "__main__":
    unittest.main()
