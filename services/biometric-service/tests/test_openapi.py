import json
from pathlib import Path

import pytest

from biometric_service import openapi

STORED = Path(__file__).resolve().parents[1] / "openapi.json"
REGENERATE = "uv run python -m biometric_service.openapi > services/biometric-service/openapi.json"


def test_stored_contract_matches_the_code() -> None:
    assert STORED.read_text(encoding="utf-8") == openapi.render(), (
        f"openapi.json differs from the code. If the API change is deliberate, run: {REGENERATE}"
    )


def test_contract_describes_health() -> None:
    document = json.loads(openapi.render())

    assert document["openapi"].startswith("3.")
    assert "get" in document["paths"]["/health"]


def test_main_prints_the_document(capsys: pytest.CaptureFixture[str]) -> None:
    openapi.main()

    assert capsys.readouterr().out == openapi.render()
