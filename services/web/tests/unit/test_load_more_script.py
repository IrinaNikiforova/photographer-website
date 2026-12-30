"""The "Load more" script (REQ-004 BR-10, AC-20): valid JavaScript, and a guard against a second click while fetching.

No browser runs here. The behaviour (a click during a pending fetch is ignored) is checked in a real browser by the
QA automation suite, not by these tests. node is used for the syntax check when it is installed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "app" / "static" / "js" / "load-more.js"
NODE = shutil.which("node")
NODE_CHECK_TIMEOUT_SECONDS = 30


@pytest.mark.skipif(NODE is None, reason="node is not installed on this machine, so the syntax check cannot run")
def test_load_more_script_passes_the_node_syntax_check() -> None:
    assert NODE is not None
    result = subprocess.run(  # noqa: S603 - fixed arguments; the path is the project's own script
        [NODE, "--check", str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=NODE_CHECK_TIMEOUT_SECONDS,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_load_more_script_ignores_a_click_while_a_fetch_is_pending() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "var pending = false;" in source
    assert "if (pending) {" in source
    assert "pending = true;" in source
    assert "pending = false;" in source
