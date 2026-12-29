from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from biometric_service.app import create_app
from biometric_service.problems import MEDIA_TYPE
from biometric_service.settings import Settings
from face_analysis.embedding import FaceEmbedding
from face_analysis.images import BgrImage


class UnusedEmbedder:
    """Stands in for the models, which the service loads at start."""

    def embed(self, image: BgrImage) -> FaceEmbedding:
        raise AssertionError("/health does not use the models")


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(Settings(model_directory=tmp_path), lambda _: UnusedEmbedder())
    with TestClient(app) as test_client:
        yield test_client


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_health_rejects_other_methods(client: TestClient, method: str) -> None:
    response = client.request(method, "/health")

    assert response.status_code == 405
    assert response.headers["content-type"].split(";")[0] == MEDIA_TYPE
    assert response.json()["type"] == "about:blank"


def test_unknown_path_is_not_found(client: TestClient) -> None:
    response = client.get("/no-such-endpoint")

    assert response.status_code == 404
    assert response.headers["content-type"].split(";")[0] == MEDIA_TYPE
    assert response.json()["type"] == "about:blank"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_documentation_endpoints_are_off(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 404
