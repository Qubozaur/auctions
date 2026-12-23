from decimal import Decimal

import pytest
import pytest_asyncio
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.db import connections

from auctions.services import place_bid
from config.asgi import application

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.asyncio]

LOCAL_ORIGIN = [(b"origin", b"http://127.0.0.1:8000")]


@pytest_asyncio.fixture(autouse=True)
async def close_db_connections():
    yield
    await database_sync_to_async(connections.close_all)()


async def open_socket(path, headers=LOCAL_ORIGIN):
    communicator = WebsocketCommunicator(application, path, headers=headers)
    connected, _ = await communicator.connect()
    return communicator, connected


async def test_bid_is_pushed_to_watchers(make_auction, make_user):
    auction = await database_sync_to_async(make_auction)(starting_price=Decimal("100.00"))
    buyer = await database_sync_to_async(make_user)("kupiec")
    socket, connected = await open_socket(f"/ws/aukcje/{auction.pk}/")
    assert connected

    await database_sync_to_async(place_bid)(auction.pk, buyer, Decimal("120.00"))

    message = await socket.receive_json_from(timeout=5)
    assert message["type"] == "bid"
    assert message["price"] == "120,00"
    assert message["bid_count"] == "1 oferta"
    assert message["leader"] == "kupiec"
    assert message["minimum"] == "121.00"
    assert message["bid"]["bidder"] == "kupiec"
    await socket.disconnect()


async def test_watchers_of_other_auctions_get_nothing(make_auction, make_user):
    watched = await database_sync_to_async(make_auction)()
    other = await database_sync_to_async(make_auction)()
    buyer = await database_sync_to_async(make_user)()
    socket, _ = await open_socket(f"/ws/aukcje/{watched.pk}/")

    await database_sync_to_async(place_bid)(other.pk, buyer, Decimal("100.00"))

    assert await socket.receive_nothing(timeout=0.5)
    await socket.disconnect()


async def test_missing_auction_is_refused(db):
    _, connected = await open_socket("/ws/aukcje/999999/")
    assert not connected


async def test_foreign_origin_is_refused(make_auction):
    auction = await database_sync_to_async(make_auction)()
    _, connected = await open_socket(
        f"/ws/aukcje/{auction.pk}/", headers=[(b"origin", b"https://zla-strona.example")]
    )
    assert not connected
