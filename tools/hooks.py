"""MkDocs hook: regenerate the rule health-check page on every build."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def on_pre_build(config, **kwargs):
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_rules.py"), "--write-report"],
        cwd=ROOT, check=False, capture_output=True,
    )
