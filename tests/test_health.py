import tomllib
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 200
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with pyproject.open("rb") as file:
        expected_version = tomllib.load(file)["project"]["version"]
    assert response.json() == {"status": "ok", "version": expected_version}
