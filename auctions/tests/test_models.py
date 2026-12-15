from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from auctions.models import Auction, Bid


def test_current_price_starts_at_starting_price(make_auction):
    auction = make_auction(starting_price=Decimal("250.00"))
    auction.refresh_from_db()
    assert auction.current_price == Decimal("250.00")


def test_first_bid_may_equal_starting_price(make_auction):
    auction = make_auction(starting_price=Decimal("100.00"), min_increment=Decimal("5.00"))
    assert auction.minimum_next_bid == Decimal("100.00")


def test_next_bid_requires_increment(make_auction):
    auction = make_auction(starting_price=Decimal("100.00"), min_increment=Decimal("5.00"))
    auction.current_price = Decimal("120.00")
    auction.bid_count = 3
    assert auction.minimum_next_bid == Decimal("125.00")


def test_money_is_exact(make_auction):
    auction = make_auction(starting_price=Decimal("0.10"), min_increment=Decimal("0.20"))
    auction.bid_count = 1
    assert auction.minimum_next_bid == Decimal("0.30")
    assert 0.1 + 0.2 != 0.3


def test_auction_past_end_is_not_open(make_auction):
    auction = make_auction()
    auction.ends_at = timezone.now() - timedelta(seconds=1)
    assert not auction.is_open


def test_winner_only_after_end(make_auction, make_user):
    buyer = make_user("kupiec")
    auction = make_auction(leader=buyer)
    assert auction.winner is None
    auction.status = Auction.Status.ENDED
    assert auction.winner == buyer


@pytest.mark.parametrize(
    "fields",
    [
        {"starting_price": Decimal("0.00")},
        {"min_increment": Decimal("-1.00")},
        {"current_price": Decimal("50.00")},
    ],
)
def test_database_rejects_invalid_prices(make_auction, fields):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_auction(**fields)


def test_database_rejects_end_before_creation(make_auction):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_auction(ends_at=timezone.now() - timedelta(minutes=5))


def test_database_rejects_non_positive_bid(make_auction, make_user):
    auction = make_auction()
    with pytest.raises(IntegrityError), transaction.atomic():
        Bid.objects.create(auction=auction, bidder=make_user("kupiec"), amount=Decimal("0"))
