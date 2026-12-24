import threading
from datetime import timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core import mail
from django.core.management import call_command
from django.db import connection, transaction
from django.utils import timezone

from auctions.models import Auction
from auctions.services import AuctionClosed, close_expired_auctions, place_bid


@pytest.fixture
def expire(db):
    def expire_auction(auction):
        Auction.objects.filter(pk=auction.pk).update(
            created_at=timezone.now() - timedelta(hours=2),
            ends_at=timezone.now() - timedelta(seconds=1),
        )
        auction.refresh_from_db()
        return auction

    return expire_auction


def test_closes_expired_auction_and_picks_winner(make_auction, make_user, expire):
    auction = make_auction()
    buyer = make_user("zwyciezca")
    place_bid(auction.pk, buyer, Decimal("100.00"))
    expire(auction)

    closed = close_expired_auctions()

    auction.refresh_from_db()
    assert closed == [auction]
    assert auction.status == Auction.Status.ENDED
    assert auction.winner == buyer


def test_running_auctions_stay_open(make_auction):
    auction = make_auction()
    assert close_expired_auctions() == []
    auction.refresh_from_db()
    assert auction.status == Auction.Status.ACTIVE


def test_closing_is_idempotent(make_auction, expire):
    expire(make_auction())
    assert len(close_expired_auctions()) == 1
    assert close_expired_auctions() == []


def test_auction_without_bids_has_no_winner(make_auction, expire):
    auction = expire(make_auction())
    close_expired_auctions()
    auction.refresh_from_db()
    assert auction.status == Auction.Status.ENDED
    assert auction.winner is None


def test_closed_auction_rejects_bids(make_auction, make_user, expire):
    auction = expire(make_auction())
    close_expired_auctions()
    with pytest.raises(AuctionClosed):
        place_bid(auction.pk, make_user(), Decimal("100.00"))


def test_closing_notifies_winner_and_seller(
    make_auction, make_user, expire, django_capture_on_commit_callbacks
):
    seller = make_user("sprzedawca")
    seller.email = "sprzedawca@example.com"
    seller.save()
    buyer = make_user("kupiec")
    buyer.email = "kupiec@example.com"
    buyer.save()
    auction = make_auction(seller=seller, title="Zegarek")
    place_bid(auction.pk, buyer, Decimal("150.00"))
    expire(auction)

    with django_capture_on_commit_callbacks(execute=True):
        close_expired_auctions()

    recipients = {message.to[0]: message for message in mail.outbox}
    assert "Wygrałeś aukcję" in recipients["kupiec@example.com"].subject
    assert "150,00 zł" in recipients["kupiec@example.com"].body
    assert "Wygrywa kupiec" in recipients["sprzedawca@example.com"].body


def test_users_without_email_get_no_mail(make_auction, expire, django_capture_on_commit_callbacks):
    expire(make_auction())
    with django_capture_on_commit_callbacks(execute=True):
        close_expired_auctions()
    assert mail.outbox == []


def test_command_reports_closed_auctions(make_auction, expire):
    expire(make_auction(title="Lampa"))
    output = StringIO()
    call_command("close_auctions", stdout=output)
    assert "Zamknięto: Lampa (brak ofert)" in output.getvalue()


@pytest.mark.django_db(transaction=True)
def test_auction_locked_by_a_bid_is_skipped_not_waited_for(make_auction, expire):
    auction = expire(make_auction())
    locked = threading.Event()
    release = threading.Event()

    def hold_lock():
        try:
            with transaction.atomic():
                Auction.objects.select_for_update().get(pk=auction.pk)
                locked.set()
                release.wait(timeout=10)
        finally:
            connection.close()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    locked.wait(timeout=10)
    try:
        assert close_expired_auctions() == []
    finally:
        release.set()
        holder.join()

    assert len(close_expired_auctions()) == 1
