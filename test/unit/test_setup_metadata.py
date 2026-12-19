"""Regression tests for the published distribution metadata."""

import subprocess
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).parents[2]


def test_distribution_declares_supported_python(tmp_path):
    """The wheel metadata must reject unsupported Python versions."""
    subprocess.run(
        [
            sys.executable,
            "setup.py",
            "egg_info",
            "--egg-base",
            str(tmp_path),
        ],
        cwd=REPOSITORY_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    metadata = (tmp_path / "metaflow.egg-info" / "PKG-INFO").read_text(encoding="utf-8")

    assert "Requires-Python: >=3.7" in metadata
    assert "Programming Language :: Python :: 2" not in metadata
    assert "Programming Language :: Python :: 3.6" not in metadata
