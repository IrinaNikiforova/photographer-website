#!/usr/bin/env python3
"""Guard hooks for the Photographer Website MVP subagents.

Invoked from the `hooks` field in each subagent's frontmatter:

  agent_guard.py scope <allowed-path> [...]  PreToolUse: limit Write/Edit to the given paths
  agent_guard.py readonly                    PreToolUse: block all file changes, including Bash writes
  agent_guard.py bash                        PreToolUse: ask before git commit/push, deny destructive commands
  agent_guard.py lint                        PostToolUse: ruff check on edited Python under services/ or qa/

Input: hook JSON on stdin (tool_name, tool_input, cwd, scratchpad_dir).
Blocking: exit 2 with the reason on stderr (Claude sees it).
Ask/deny: JSON on stdout with permissionDecision, exit 0.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

# Git operations that change shared state. The user decides when these happen.
ASK_PATTERNS = [
    (r"\bgit\s+(commit|push|tag)\b", "git commit, push, or tag needs explicit user approval"),
]

# Commands that are never allowed from an agent.
DENY_PATTERNS = [
    (r"\bgit\s+push\b.*(--force|\s-f\b|\s\+\S)", "force push is not allowed"),
    (r"\bgit\s+reset\s+--hard\b", "hard reset discards work; ask the user first"),
    (r"\bgit\s+clean\b", "git clean deletes untracked files"),
    (r"\brm\s+(-[a-zA-Z]*[rR]|--recursive)", "recursive delete is not allowed; delete specific files instead"),
    (r"\bfind\b.*\s-delete\b", "find -delete is not allowed"),
    (r"\bsudo\b", "sudo is not allowed"),
]

# Patterns that change files. Used by read-only reviewers.
WRITE_PATTERNS = [
    (r"(?<![\d&])>{1,2}(?!\s*/dev/null)", "shell redirection writes to files"),
    (r"\btee\b", "tee writes to files"),
    (r"\bsed\s+-i", "sed -i edits files in place"),
    (r"\b(rm|mv|cp|touch|chmod|mkdir)\b", "file-changing command"),
]


def block(reason: str) -> int:
    print(f"BLOCKED by project guard: {reason}", file=sys.stderr)
    return 2


def decide(decision: str, reason: str) -> int:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }))
    return 0


def resolve_target(root: Path, raw: str) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def check_scope(root: Path, tool: str, inp: dict, prefixes: list[str], scratch: str | None) -> int:
    if tool not in WRITE_TOOLS:
        return 0
    raw = inp.get("file_path") or inp.get("notebook_path")
    if not raw:
        return block("no file path in tool input; cannot verify write scope")
    target = resolve_target(root, raw)
    allowed = [(root / p).resolve() for p in prefixes]
    if scratch:
        allowed.append(Path(scratch).resolve())
    if any(target == a or a in target.parents for a in allowed):
        return 0
    return block(f"{target} is outside this agent's write scope ({', '.join(prefixes)})")


def check_bash(tool: str, inp: dict) -> int:
    if tool != "Bash":
        return 0
    cmd = inp.get("command", "")
    for pattern, reason in DENY_PATTERNS:
        if re.search(pattern, cmd):
            return block(reason)
    for pattern, reason in ASK_PATTERNS:
        if re.search(pattern, cmd):
            return decide("ask", reason)
    return 0


def check_readonly(tool: str, inp: dict) -> int:
    if tool in WRITE_TOOLS:
        return block("this is a read-only reviewer; it does not edit files")
    if tool == "Bash":
        cmd = inp.get("command", "")
        for pattern, reason in WRITE_PATTERNS + ASK_PATTERNS:
            if re.search(pattern, cmd):
                return block(f"read-only reviewer: {reason} ({cmd[:120]})")
        return check_bash(tool, inp)
    return 0


def lint(root: Path, tool: str, inp: dict) -> int:
    if tool not in WRITE_TOOLS:
        return 0
    raw = inp.get("file_path", "")
    if not raw.endswith(".py"):
        return 0
    target = resolve_target(root, raw)
    try:
        rel = target.relative_to(root)
    except ValueError:
        return 0
    if not rel.parts or rel.parts[0] not in ("services", "qa"):
        return 0
    ruff = shutil.which("ruff")
    if not ruff:
        print("ruff is not installed; skipping lint hook", file=sys.stderr)
        return 0
    result = subprocess.run(
        [ruff, "check", "--no-cache", str(target)],
        cwd=root, capture_output=True, text=True,
    )
    if result.returncode != 0:
        print("ruff check failed, fix before continuing:\n" + result.stdout + result.stderr, file=sys.stderr)
        return 2
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: agent_guard.py <scope|readonly|bash|lint> [args]", file=sys.stderr)
        return 1
    mode, args = sys.argv[1], sys.argv[2:]
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        payload = {}
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".").resolve()
    tool = payload.get("tool_name", "")
    inp = payload.get("tool_input") or {}
    scratch = payload.get("scratchpad_dir")

    if mode == "scope":
        return check_scope(root, tool, inp, args, scratch)
    if mode == "readonly":
        return check_readonly(tool, inp)
    if mode == "bash":
        return check_bash(tool, inp)
    if mode == "lint":
        return lint(root, tool, inp)
    print(f"unknown mode: {mode}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
