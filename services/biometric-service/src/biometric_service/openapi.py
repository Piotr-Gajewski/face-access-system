"""Render the OpenAPI document of the service.

The stored ``openapi.json`` is the contract with access-service; a test fails when it differs from
this output. After a deliberate API change, regenerate it from the repository root with::

    uv run python -m biometric_service.openapi > services/biometric-service/openapi.json
"""

import json
import sys

from biometric_service.app import create_app


def render() -> str:
    """Return the OpenAPI document as stable, diff-friendly JSON."""
    document = create_app().openapi()
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    sys.stdout.write(render())


if __name__ == "__main__":
    main()
