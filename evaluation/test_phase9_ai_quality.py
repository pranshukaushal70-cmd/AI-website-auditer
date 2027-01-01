"""Selected synthetic labels test the validator's acceptance boundary, not model accuracy."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from brand_platform.llm import _parse  # noqa: E402


def test_labelled_synthetic_provider_outputs():
    cases = json.loads((Path(__file__).parent / "phase9_ai_cases.json").read_text(encoding="utf-8"))
    assert len(cases) == 6
    accepted = 0
    for case in cases:
        try:
            _parse(json.dumps(case["raw"]), case["expected_id"])
            actual = True
        except ValueError:
            actual = False
        assert actual is case["accepted"], case["id"]
        accepted += actual
    assert accepted == 2
