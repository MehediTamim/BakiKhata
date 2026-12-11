from fastapi import FastAPI
from fastapi.testclient import TestClient

from bakikhata.infrastructure.runtime.health import HealthBoard
from bakikhata.interface.api.routes.health import health_routes


def test_health_lists_components_in_order_with_hints() -> None:
    board = HealthBoard(("llm", "speech"))
    board.mark_offline("speech", "voice off (BAKIKHATA_VOICE)")
    app = FastAPI()
    app.include_router(health_routes(board))
    response = TestClient(app).get("/api/health")
    assert response.json() == {
        "components": [
            {"name": "llm", "readiness": "warming", "hint": None},
            {"name": "speech", "readiness": "offline", "hint": "voice off (BAKIKHATA_VOICE)"},
        ]
    }
