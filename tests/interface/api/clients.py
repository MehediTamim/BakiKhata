"""A test client over one router on a bare app, with the error replies installed."""

from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from bakikhata.interface.api.errors import install_error_replies
from bakikhata.interface.api.turns import TurnSink


def client_for(router: APIRouter, sink: TurnSink) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    install_error_replies(app, sink)
    return TestClient(app, raise_server_exceptions=False)
