"""GET /api/khata: the newest lines, read from the store; it never takes the model lock."""

from typing import Annotated

from fastapi import APIRouter, Query

from bakikhata.application.session import Shop
from bakikhata.domain.customers.roster import shop_book
from bakikhata.interface.api.khata_view import line_out
from bakikhata.interface.api.schemas import KhataOut
from bakikhata.interface.api.startup import StartupReport


def khata_routes(shop: Shop, startup: StartupReport) -> APIRouter:
    router = APIRouter()

    @router.get("/api/khata")
    def khata(limit: Annotated[int, Query(ge=1, le=500)] = 100) -> KhataOut:
        loaded = shop.store.load().khata
        book = shop_book(shop.roster, loaded.customers_added())
        newest = reversed(loaded.lines[-limit:])
        return KhataOut(
            lines=[line_out(line, book, shop.tz) for line in newest],
            notice=startup.notice,
            last_line_id=startup.last_line_id,
        )

    return router
