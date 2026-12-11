"""GET /api/health: each model's readiness, for the page's banner."""

from fastapi import APIRouter

from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.interface.api.schemas import ComponentOut, HealthOut


def health_routes(board: HealthBoard) -> APIRouter:
    router = APIRouter()

    @router.get("/api/health")
    def health() -> HealthOut:
        return HealthOut(
            components=[
                ComponentOut(name=c.name, readiness=c.readiness.value, hint=c.hint)
                for c in board.snapshot()
            ]
        )

    return router
