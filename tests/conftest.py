from pathlib import Path

import pytest


_EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def examples_dir() -> Path:
    return _EXAMPLES


def read_example(name: str) -> str:
    path = _EXAMPLES / name
    if not path.suffix:
        path = path.with_suffix(".ml")
    return path.read_text(encoding="utf-8")
