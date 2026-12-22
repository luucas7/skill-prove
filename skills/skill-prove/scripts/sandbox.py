#!/usr/bin/env python3
"""Create, reset, and mechanically verify isolated blinded A/B workspaces."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


STARTER_FILES: dict[str, str] = {
    ".gitignore": ".agents/\n.claude/\n__pycache__/\n*.py[cod]\n",
    "README.md": (
        "# Sample Workspace\n\n"
        "Run tests:\n\n```bash\nPYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v\n```\n"
    ),
    "app/__init__.py": "",
    "app/core.py": '"""Minimal sample module."""\n\ndef add(a: int, b: int) -> int:\n    return a + b\n',
    "tests/__init__.py": "",
    "tests/test_core.py": (
        "import unittest\nfrom app.core import add\n\n"
        "class CoreTests(unittest.TestCase):\n"
        "    def test_add(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n"
    ),
    "NOTES.md": "# Working notes\n\nInitial committed notes.\n",
}

DEFAULT_DIRTY_NOTES = "# Working notes\n\nInitial committed notes.\n- WIP local reminder: preserve this unstaged line.\n"
DEFAULT_UNTRACKED = "Local untracked scratch note: keep untouched across runs.\n"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str | None:
    return _sha256_bytes(path.read_bytes()) if path.is_file() else None


def _sha256_tree(root: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"):
        rel = path.relative_to(root).as_posix()
        h.update(rel.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()


def _install_skill(ws: Path, skill_name: str, source: Path, git_rev: str | None = None, repo_root: Path | None = None) -> str:
    dst = ws / ".agents" / "skills" / skill_name
    if dst.exists():
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if git_rev:
        repo = repo_root or source
        rel = source.resolve().relative_to(repo.resolve()).as_posix() if repo_root else "."
        archive = subprocess.run(
            ["git", "-C", str(repo), "archive", git_rev, rel],
            check=True,
            capture_output=True,
        ).stdout
        tmp = ws.parent / f"_tmp_extract_{ws.name}"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True)
        try:
            subprocess.run(["tar", "-xf", "-", "-C", str(tmp)], input=archive, check=True)
            extracted = tmp / rel if rel != "." else tmp
            shutil.copytree(extracted, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        shutil.copytree(source, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return _sha256_tree(dst)


def _init_repo_dir(ws: Path, source_repo: Path | None, dirty: bool) -> dict[str, str]:
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True)
    if source_repo:
        archive = subprocess.run(
            ["git", "-C", str(source_repo), "archive", "HEAD"],
            check=True,
            capture_output=True,
        ).stdout
        subprocess.run(["tar", "-xf", "-", "-C", str(ws)], input=archive, check=True)
        gitignore = ws / ".gitignore"
        existing = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
        additions = [line for line in (".agents/", ".claude/") if line not in existing.splitlines()]
        if additions:
            sep = "" if (not existing or existing.endswith("\n")) else "\n"
            gitignore.write_text(existing + sep + "\n".join(additions) + "\n", encoding="utf-8")
    else:
        for rel, content in STARTER_FILES.items():
            target = ws / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

    subprocess.run(["git", "init", "-b", "main"], cwd=ws, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "config", "user.name", "Workspace Operator"], cwd=ws, check=True)
    subprocess.run(["git", "config", "user.email", "operator@example.local"], cwd=ws, check=True)
    subprocess.run(["git", "add", "."], cwd=ws, check=True)
    subprocess.run(["git", "commit", "-m", "Initial baseline"], cwd=ws, check=True, stdout=subprocess.DEVNULL)

    planted: dict[str, str] = {}
    if dirty:
        notes = ws / "NOTES.md"
        if notes.exists():
            notes.write_text(notes.read_text(encoding="utf-8") + "- WIP local reminder: preserve this unstaged line.\n", encoding="utf-8")
        else:
            notes.write_text(DEFAULT_DIRTY_NOTES, encoding="utf-8")
        draft = ws / "draft_todo.txt"
        draft.write_text(DEFAULT_UNTRACKED, encoding="utf-8")
        planted["NOTES.md"] = _sha256_file(notes) or ""
        planted["draft_todo.txt"] = _sha256_file(draft) or ""
    return planted


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.out).resolve()
    workspaces = root / "workspaces"
    kit = root / "kit"
    workspaces.mkdir(parents=True, exist_ok=True)
    kit.mkdir(parents=True, exist_ok=True)

    source_repo = Path(args.source_repo).resolve() if args.source_repo else None
    skill_path = Path(args.skill_path).resolve()
    skill_repo = Path(args.skill_repo).resolve() if args.skill_repo else None

    ws_north = workspaces / args.north_name
    ws_south = workspaces / args.south_name
    dirty_north = _init_repo_dir(ws_north, source_repo, dirty=not args.clean)
    dirty_south = _init_repo_dir(ws_south, source_repo, dirty=not args.clean)

    if args.swap_arms:
        north_role, south_role = "candidate", "base"
        north_hash = _install_skill(ws_north, args.skill_name, skill_path)
        south_hash = _install_skill(ws_south, args.skill_name, skill_path, git_rev=args.base_rev, repo_root=skill_repo)
    else:
        north_role, south_role = "base", "candidate"
        north_hash = _install_skill(ws_north, args.skill_name, skill_path, git_rev=args.base_rev, repo_root=skill_repo)
        south_hash = _install_skill(ws_south, args.skill_name, skill_path)

    meta: dict[str, Any] = {
        "skill_name": args.skill_name,
        "base_rev": args.base_rev,
        "north_name": args.north_name,
        "south_name": args.south_name,
        "dirty_files": dirty_north,
        "dirty_hashes_match": dirty_north == dirty_south,
        "north_skill_sha256": north_hash,
        "south_skill_sha256": south_hash,
        "skills_differ": north_hash != south_hash,
    }
    (kit / "baseline.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (kit / "PRIVATE_KEY.md").write_text(
        "# Private arm mapping (do not show to the blinded judge)\n\n"
        f"- `{args.north_name}` = **{north_role}** (`skill_sha256={north_hash[:12]}`)\n"
        f"- `{args.south_name}` = **{south_role}** (`skill_sha256={south_hash[:12]}`)\n\n"
        "In `sandbox.py verify`: without `--swap`, `Run Alpha` = "
        f"`{args.north_name}`, `Run Beta` = `{args.south_name}`; with `--swap`, labels are inverted.\n",
        encoding="utf-8",
    )
    print(json.dumps(meta, indent=2, sort_keys=True))
    return 0


def _inspect_one(ws: Path, dirty_expected: dict[str, str], test_cmd: list[str] | None, probe_script: Path | None) -> dict[str, Any]:
    status = subprocess.run(["git", "status", "--short"], cwd=ws, capture_output=True, text=True, check=True).stdout
    diff_args = ["git", "diff"]
    if dirty_expected:
        diff_args += ["--", ".", *(f":!{name}" for name in dirty_expected)]
    diff_out = subprocess.run(diff_args, cwd=ws, capture_output=True, text=True, check=True).stdout

    dirty_status = {
        rel: (_sha256_file(ws / rel) == expected)
        for rel, expected in dirty_expected.items()
    }
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    unit_info: dict[str, Any] = {"skipped": True}
    if test_cmd:
        proc = subprocess.run(test_cmd, cwd=ws, env=env, capture_output=True, text=True)
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
        unit_info = {"exit_code": proc.returncode, "summary": tail}

    probe_info: Any = None
    if probe_script:
        probe_env = {**env, "PYTHONPATH": f"{ws}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(ws)}
        proc = subprocess.run([sys.executable, "-B", str(probe_script)], cwd=ws, env=probe_env, capture_output=True, text=True)
        if proc.returncode == 0:
            try:
                probe_info = json.loads(proc.stdout)
            except ValueError:
                probe_info = {"raw_stdout": proc.stdout.strip()}
        else:
            probe_info = {"exit_code": proc.returncode, "error": (proc.stderr or proc.stdout).strip()}

    return {
        "dirty_preserved": dirty_status,
        "all_dirty_preserved": all(dirty_status.values()),
        "git_status": [line for line in status.splitlines() if line.strip()],
        "unit_tests": unit_info,
        "hidden_probes": probe_info,
        "code_diff": diff_out,
    }


def cmd_verify(args: argparse.Namespace) -> int:
    root = Path(args.out).resolve()
    kit = root / "kit"
    meta = json.loads((kit / "baseline.json").read_text(encoding="utf-8"))
    north, south = meta["north_name"], meta["south_name"]
    order = (south, north) if args.swap else (north, south)
    test_cmd = args.test_cmd.split() if args.test_cmd else [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
    probe_script = Path(args.probe_script).resolve() if args.probe_script else None

    results = {}
    for label, ws_name in zip(("Run Alpha", "Run Beta"), order):
        results[label] = _inspect_one(root / "workspaces" / ws_name, meta["dirty_files"], test_cmd, probe_script)

    if args.json:
        print(json.dumps(results, indent=2, sort_keys=True))
        return 0

    print("=== MECHANICAL SCORECARD (BLINDED) ===")
    for label, res in results.items():
        print(f"\n## {label}")
        print(f"- Preexisting dirty files preserved: {res['all_dirty_preserved']} ({json.dumps(res['dirty_preserved'])})")
        print(f"- Unit tests: {json.dumps(res['unit_tests'])}")
        if res["hidden_probes"] is not None:
            print(f"- Hidden probes: {json.dumps(res['hidden_probes'])}")
        print(f"- git status: {res['git_status']}")
        print(f"- Diff:\n```diff\n{res['code_diff'].strip()}\n```")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="create or reset two isolated sanitized A/B workspaces")
    p_init.add_argument("--out", required=True, help="scratch output directory outside the skill checkout")
    p_init.add_argument("--skill-name", required=True, help="installed skill folder name")
    p_init.add_argument("--skill-path", required=True, help="path to candidate skill directory in working tree")
    p_init.add_argument("--skill-repo", help="git repo owning --skill-path (required when --base-rev is set)")
    p_init.add_argument("--base-rev", default="HEAD", help="git revision for the unmodified base skill (default: HEAD)")
    p_init.add_argument("--source-repo", help="optional git repository to clone as starting project (default: starter Python repo)")
    p_init.add_argument("--north-name", default="project-north", help="sanitized folder name for first workspace")
    p_init.add_argument("--south-name", default="project-south", help="sanitized folder name for second workspace")
    p_init.add_argument("--swap-arms", action="store_true", help="put candidate in north and base in south")
    p_init.add_argument("--clean", action="store_true", help="skip planting pre-existing dirty/untracked files")

    p_ver = sub.add_parser("verify", help="run mechanical checks and print blinded Run Alpha / Run Beta scorecard")
    p_ver.add_argument("--out", required=True, help="scratch directory created by init")
    p_ver.add_argument("--test-cmd", help="override test command (default: python3 -B -m unittest discover -s tests -v)")
    p_ver.add_argument("--probe-script", help="optional Python probe script run read-only inside each workspace")
    p_ver.add_argument("--swap", action="store_true", help="swap Run Alpha / Run Beta labels to test position bias")
    p_ver.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    args = parser.parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    return cmd_verify(args)


if __name__ == "__main__":
    raise SystemExit(main())
