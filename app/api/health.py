import tomllib
from pathlib import Path

from fastapi import APIRouter

from app.models.health import HealthResponse

router = APIRouter(tags=["health"])

_PYPROJECT_PATH = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _read_version() -> str:
    with _PYPROJECT_PATH.open("rb") as file:
        data = tomllib.load(file)
    return data["project"]["version"]


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", version=_read_version())
