"""Helpers other test files import, first written for `tests/test_bench_layout.py`."""

import shutil
import subprocess

NODE = shutil.which("node") or ""  # "": no Node, every test skipped


def _node_strips_types() -> bool:
    if not NODE:
        return False
    probe = subprocess.run(
        [NODE, "-p", "process.features.typescript ?? ''"], capture_output=True, text=True, check=False
    )
    return probe.returncode == 0 and probe.stdout.strip() in {"strip", "transform"}
