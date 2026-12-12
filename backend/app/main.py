"""Initial API for Alifonso prenzipet D'ARAGÓN."""

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .personality import CHARACTER_NAME, MODES

app = FastAPI(
    title=CHARACTER_NAME,
    description="API inicial del asistente virtual Alifonso.",
    version="0.1.0",
)


class ModeInfo(BaseModel):
    id: str
    description: str


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {
        "name": CHARACTER_NAME,
        "status": "scaffold",
        "message": "La API inicial está activa. Las integraciones aún no están conectadas.",
    }


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "alifonso-backend"}


@app.get("/api/modes", response_model=list[ModeInfo], tags=["assistant"])
async def get_modes() -> list[ModeInfo]:
    return [
        ModeInfo(id=mode_id, description=description)
        for mode_id, description in MODES.items()
    ]
