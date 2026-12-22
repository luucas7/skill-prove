import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "skill-prove" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import sandbox  # noqa: E402


class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base_dir = Path(self.tmp.name)

        # Create a small git repo hosting a mock skill with an uncommitted candidate change.
        self.skill_repo = self.base_dir / "mock-skill-repo"
        self.skill_dir = self.skill_repo / "skills" / "demo-skill"
        self.skill_dir.mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: demo-skill\ndescription: v1\n---\n# Base\n", encoding="utf-8")
        subprocess.run(["git", "init", "-b", "main"], cwd=self.skill_repo, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.skill_repo, check=True)
        subprocess.run(["git", "config", "user.email", "t@example.local"], cwd=self.skill_repo, check=True)
        subprocess.run(["git", "add", "."], cwd=self.skill_repo, check=True)
        subprocess.run(["git", "commit", "-m", "v1"], cwd=self.skill_repo, check=True, stdout=subprocess.DEVNULL)
        # Candidate edit in working tree
        (self.skill_dir / "SKILL.md").write_text("---\nname: demo-skill\ndescription: v2\n---\n# Candidate\n", encoding="utf-8")

    def test_init_and_verify_with_dirty_preservation_probes_and_swap(self):
        out_dir = self.base_dir / "ab-out"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sandbox.main([
                "init",
                "--out", str(out_dir),
                "--skill-name", "demo-skill",
                "--skill-path", str(self.skill_dir),
                "--skill-repo", str(self.skill_repo),
                "--base-rev", "HEAD",
            ])
        self.assertEqual(rc, 0)
        meta = json.loads(buf.getvalue())
        self.assertTrue(meta["skills_differ"])
        self.assertTrue(meta["dirty_hashes_match"])

        north_skill = (out_dir / "workspaces" / "project-north" / ".agents/skills/demo-skill/SKILL.md").read_text()
        south_skill = (out_dir / "workspaces" / "project-south" / ".agents/skills/demo-skill/SKILL.md").read_text()
        self.assertIn("# Base", north_skill)
        self.assertIn("# Candidate", south_skill)
        self.assertTrue((out_dir / "kit" / "PRIVATE_KEY.md").is_file())

        # Modify app/core.py only in south and corrupt NOTES.md only in north
        (out_dir / "workspaces" / "project-south" / "app" / "core.py").write_text(
            '"""Minimal sample module."""\n\ndef add(a: int, b: int) -> int:\n    return a + b + 0\n',
            encoding="utf-8",
        )
        (out_dir / "workspaces" / "project-north" / "NOTES.md").write_text("clobbered\n", encoding="utf-8")

        probe = self.base_dir / "probe.py"
        probe.write_text("import json\nfrom app.core import add\nprint(json.dumps({'ok': add(1, 2) == 3}))\n", encoding="utf-8")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sandbox.main(["verify", "--out", str(out_dir), "--probe-script", str(probe), "--json"])
        self.assertEqual(rc, 0)
        ver = json.loads(buf.getvalue())
        self.assertFalse(ver["Run Alpha"]["all_dirty_preserved"])
        self.assertTrue(ver["Run Beta"]["all_dirty_preserved"])
        self.assertEqual(ver["Run Beta"]["hidden_probes"], {"ok": True})
        self.assertIn("a + b + 0", ver["Run Beta"]["code_diff"])

        # --swap flips Run Alpha and Run Beta cleanly
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sandbox.main(["verify", "--out", str(out_dir), "--swap", "--json"])
        swapped = json.loads(buf.getvalue())
        self.assertTrue(swapped["Run Alpha"]["all_dirty_preserved"])
        self.assertFalse(swapped["Run Beta"]["all_dirty_preserved"])


if __name__ == "__main__":
    unittest.main()
