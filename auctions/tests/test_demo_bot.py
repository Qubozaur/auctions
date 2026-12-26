from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from auctions.demo import CATALOG, ENDED_DEMO_KEPT_FOR, bots, run_demo_bot, seed_demo
from auctions.models import Auction, Bid
from auctions.services import close_expired_auctions


class FixedRng:
    def __init__(self, roll):
        self.roll = roll

    def random(self):
        return self.roll

    def choice(self, items):
        return items[0]


ALWAYS = FixedRng(0.0)
NEVER = FixedRng(1.0)


@pytest.fixture
def seeded(db):
    seed_demo(reset=True)


def end_auction(auction, ended_ago):
    Auction.objects.filter(pk=auction.pk).update(
        created_at=timezone.now() - ended_ago - timedelta(hours=1),
        ends_at=timezone.now() - ended_ago,
    )


def test_bot_bids_on_open_demo_auctions(seeded):
    before = Bid.objects.count()
    report = run_demo_bot(ALWAYS)
    assert report.bids == len(CATALOG)
    assert Bid.objects.count() == before + len(CATALOG)


def test_bot_stays_quiet_when_dice_say_no(seeded):
    before = Bid.objects.count()
    assert run_demo_bot(NEVER).bids == 0
    assert Bid.objects.count() == before


def test_bot_never_bids_as_seller_or_leader(seeded):
    for _ in range(5):
        run_demo_bot(ALWAYS)
    for auction in Auction.objects.filter(is_demo=True):
        bidders = list(auction.bids.order_by("created_at").values_list("bidder_id", flat=True))
        assert auction.seller_id not in bidders
        assert all(a != b for a, b in zip(bidders, bidders[1:], strict=False))


def test_bot_respects_price_cap(seeded):
    auction = Auction.objects.filter(is_demo=True).first()
    Auction.objects.filter(pk=auction.pk).update(
        current_price=auction.starting_price * 3, bid_count=5, leader=bots()[0]
    )
    run_demo_bot(ALWAYS)
    auction.refresh_from_db()
    assert auction.bid_count == 5


def test_bot_ignores_real_auctions(make_auction):
    real = make_auction()
    seed_demo()
    run_demo_bot(ALWAYS)
    assert not real.bids.exists()


def test_bot_renews_closed_demo_auctions(seeded):
    auction = Auction.objects.filter(is_demo=True).first()
    end_auction(auction, timedelta(seconds=5))
    close_expired_auctions()

    report = run_demo_bot(NEVER)

    assert report.renewed == 1
    assert Auction.objects.filter(
        is_demo=True, title=auction.title, status=Auction.Status.ACTIVE
    ).exists()


def test_bot_removes_only_old_ended_demo_auctions(seeded, make_auction):
    old, recent = Auction.objects.filter(is_demo=True)[:2]
    end_auction(old, ENDED_DEMO_KEPT_FOR + timedelta(minutes=1))
    end_auction(recent, timedelta(minutes=5))
    real = make_auction()
    end_auction(real, timedelta(days=3))
    close_expired_auctions()

    report = run_demo_bot(NEVER)

    assert report.removed == 1
    assert not Auction.objects.filter(pk=old.pk).exists()
    assert Auction.objects.filter(pk=recent.pk).exists()
    assert Auction.objects.filter(pk=real.pk).exists()


def test_command_runs_bot_only_in_demo_mode(settings, db):
    settings.DEMO_ENABLED = False
    call_command("close_auctions", stdout=StringIO())
    assert not Auction.objects.filter(is_demo=True).exists()

    settings.DEMO_ENABLED = True
    output = StringIO()
    call_command("close_auctions", stdout=output)
    assert Auction.objects.filter(is_demo=True).count() == len(CATALOG)
    assert f"odnowiono {len(CATALOG)}" in output.getvalue()


def test_report_is_falsy_when_nothing_happened(seeded):
    assert not run_demo_bot(NEVER)
