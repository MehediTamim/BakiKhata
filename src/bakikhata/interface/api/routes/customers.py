"""GET /api/customers: the shop book in order, each with what they owe."""

from fastapi import APIRouter

from bakikhata.application.session import Shop
from bakikhata.domain.customers.roster import shop_book
from bakikhata.interface.api.khata_view import customer_out
from bakikhata.interface.api.schemas import CustomerOut


def customer_routes(shop: Shop) -> APIRouter:
    router = APIRouter()

    @router.get("/api/customers")
    def customers() -> list[CustomerOut]:
        khata = shop.store.load().khata
        book = shop_book(shop.roster, khata.customers_added())
        limits = shop.settings.credit_limits
        return [customer_out(c, khata, book, limits) for c in book.customers]

    return router
