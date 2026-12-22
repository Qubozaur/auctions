import threading
import time
from decimal import Decimal

import pytest
from django.db import connection

from auctions.models import Bid
from auctions.services import BidError, place_bid

pytestmark = pytest.mark.django_db(transaction=True)

THREADS = 5


@pytest.fixture
def slow_bid_insert(monkeypatch):
    original_create = Bid.objects.create

    def slow_create(**fields):
        time.sleep(0.05)
        return original_create(**fields)

    monkeypatch.setattr(Bid.objects, "create", slow_create)


def run_at_once(jobs):
    barrier = threading.Barrier(len(jobs))
    results = [None] * len(jobs)

    def worker(index, job):
        try:
            barrier.wait()
            results[index] = job()
        except BidError as error:
            results[index] = error
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=pair) for pair in enumerate(jobs)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def test_same_amount_at_the_same_moment_wins_once(make_auction, make_user, slow_bid_insert):
    auction = make_auction(starting_price=Decimal("100.00"), min_increment=Decimal("10.00"))
    buyers = [make_user() for _ in range(THREADS)]

    results = run_at_once(
        [lambda buyer=buyer: place_bid(auction.pk, buyer, Decimal("100.00")) for buyer in buyers]
    )

    winners = [result for result in results if isinstance(result, Bid)]
    assert len(winners) == 1
    assert sum(isinstance(result, BidError) for result in results) == THREADS - 1

    auction.refresh_from_db()
    assert auction.bid_count == 1
    assert auction.leader_id == winners[0].bidder_id
    assert Bid.objects.count() == 1


def test_auction_stays_consistent_with_its_bids(make_auction, make_user, slow_bid_insert):
    auction = make_auction(starting_price=Decimal("100.00"), min_increment=Decimal("10.00"))
    amounts = [Decimal(100 + 10 * step) for step in range(THREADS)]
    buyers = [make_user() for _ in amounts]

    run_at_once(
        [
            lambda buyer=buyer, amount=amount: place_bid(auction.pk, buyer, amount)
            for buyer, amount in zip(buyers, amounts, strict=True)
        ]
    )

    auction.refresh_from_db()
    bids = list(Bid.objects.filter(auction=auction).order_by("created_at"))
    assert auction.bid_count == len(bids)
    assert auction.current_price == max(bid.amount for bid in bids)
    assert auction.leader_id == bids[-1].bidder_id
    for previous, current in zip(bids, bids[1:], strict=False):
        assert current.amount >= previous.amount + auction.min_increment
