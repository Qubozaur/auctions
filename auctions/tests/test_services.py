from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from auctions.live import send_to_auction
from auctions.models import Auction, Bid
from auctions.services import (
    ANTI_SNIPING_WINDOW,
    AlreadyLeading,
    AuctionClosed,
    BidTooLow,
    InvalidAmount,
    OwnAuction,
    place_bid,
)


@pytest.fixture
def auction(make_auction):
    return make_auction(starting_price=Decimal("100.00"), min_increment=Decimal("10.00"))


def test_bid_updates_auction(auction, make_user):
    buyer = make_user()

    bid = place_bid(auction.pk, buyer, Decimal("100.00"))

    auction.refresh_from_db()
    assert bid.amount == Decimal("100.00")
    assert auction.current_price == Decimal("100.00")
    assert auction.bid_count == 1
    assert auction.leader == buyer


def test_outbidding_requires_increment(auction, make_user):
    place_bid(auction.pk, make_user(), Decimal("100.00"))

    with pytest.raises(BidTooLow) as error:
        place_bid(auction.pk, make_user(), Decimal("109.99"))

    assert error.value.minimum == Decimal("110.00")
    assert place_bid(auction.pk, make_user(), Decimal("110.00")).amount == Decimal("110.00")


def test_first_bid_below_starting_price_is_rejected(auction, make_user):
    with pytest.raises(BidTooLow):
        place_bid(auction.pk, make_user(), Decimal("99.99"))
    assert not Bid.objects.exists()


def test_seller_cannot_bid(auction):
    with pytest.raises(OwnAuction):
        place_bid(auction.pk, auction.seller, Decimal("100.00"))


def test_leader_cannot_outbid_themselves(auction, make_user):
    buyer = make_user()
    place_bid(auction.pk, buyer, Decimal("100.00"))
    with pytest.raises(AlreadyLeading):
        place_bid(auction.pk, buyer, Decimal("150.00"))


def test_ended_status_rejects_bids(make_auction, make_user):
    auction = make_auction(status=Auction.Status.ENDED)
    with pytest.raises(AuctionClosed):
        place_bid(auction.pk, make_user(), Decimal("100.00"))


def test_expired_auction_rejects_bids_before_it_is_closed(auction, make_user):
    Auction.objects.filter(pk=auction.pk).update(
        created_at=timezone.now() - timedelta(hours=1),
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    with pytest.raises(AuctionClosed):
        place_bid(auction.pk, make_user(), Decimal("100.00"))


def test_too_many_decimal_places_are_rejected(auction, make_user):
    with pytest.raises(InvalidAmount):
        place_bid(auction.pk, make_user(), Decimal("100.001"))


def test_late_bid_extends_auction(auction, make_user):
    Auction.objects.filter(pk=auction.pk).update(ends_at=timezone.now() + timedelta(seconds=5))
    before = timezone.now()

    place_bid(auction.pk, make_user(), Decimal("100.00"))

    auction.refresh_from_db()
    assert auction.ends_at >= before + ANTI_SNIPING_WINDOW


def test_early_bid_does_not_change_end(auction, make_user):
    original_end = auction.ends_at
    place_bid(auction.pk, make_user(), Decimal("100.00"))
    auction.refresh_from_db()
    assert auction.ends_at == original_end


def test_failed_bid_changes_nothing(auction, make_user):
    place_bid(auction.pk, make_user(), Decimal("100.00"))
    with pytest.raises(BidTooLow):
        place_bid(auction.pk, make_user(), Decimal("105.00"))
    auction.refresh_from_db()
    assert auction.bid_count == 1
    assert Bid.objects.count() == 1


def test_bid_is_broadcast_only_after_commit(auction, make_user, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks() as callbacks:
        place_bid(auction.pk, make_user(), Decimal("100.00"))
    assert len(callbacks) == 1


def test_broadcast_failure_is_logged_not_raised(monkeypatch, caplog):
    def broken_layer():
        raise ConnectionError("Redis nie odpowiada")

    monkeypatch.setattr("auctions.live.get_channel_layer", broken_layer)

    send_to_auction(1, {"type": "bid"})

    assert "Nie udalo sie rozeslac aktualizacji aukcji 1" in caplog.text
