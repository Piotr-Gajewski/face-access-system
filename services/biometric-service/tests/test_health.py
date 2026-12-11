from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from biometric_service.app import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_health_rejects_other_methods(client: TestClient, method: str) -> None:
    response = client.request(method, "/health")

    assert response.status_code == 405


def test_unknown_path_is_not_found(client: TestClient) -> None:
    response = client.get("/no-such-endpoint")

    assert response.status_code == 404


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_documentation_endpoints_are_off(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 404
