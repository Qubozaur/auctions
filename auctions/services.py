from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.formats import number_format

from .live import broadcast_bid, broadcast_ended
from .models import Auction, Bid
from .notifications import notify_auction_ended

ANTI_SNIPING_WINDOW = timedelta(seconds=30)


class BidError(Exception):
    pass


class AuctionClosed(BidError):
    def __init__(self):
        super().__init__("Ta aukcja jest już zakończona.")


class OwnAuction(BidError):
    def __init__(self):
        super().__init__("Nie możesz licytować własnej aukcji.")


class AlreadyLeading(BidError):
    def __init__(self):
        super().__init__("Twoja oferta już prowadzi.")


class InvalidAmount(BidError):
    def __init__(self):
        super().__init__("Kwota może mieć najwyżej dwa miejsca po przecinku.")


class BidTooLow(BidError):
    def __init__(self, minimum):
        self.minimum = minimum
        super().__init__(f"Minimalna oferta to {number_format(minimum, 2)} zł.")


@transaction.atomic
def place_bid(auction_id, bidder, amount):
    amount = Decimal(amount)
    if amount != amount.quantize(Decimal("0.01")):
        raise InvalidAmount()

    auction = Auction.objects.select_for_update().get(pk=auction_id)
    now = timezone.now()

    if auction.status != Auction.Status.ACTIVE or auction.ends_at <= now:
        raise AuctionClosed()
    if auction.seller_id == bidder.pk:
        raise OwnAuction()
    if auction.leader_id == bidder.pk:
        raise AlreadyLeading()
    if amount < auction.minimum_next_bid:
        raise BidTooLow(auction.minimum_next_bid)

    bid = Bid.objects.create(auction=auction, bidder=bidder, amount=amount)

    auction.current_price = amount
    auction.bid_count += 1
    auction.leader = bidder
    if auction.ends_at - now < ANTI_SNIPING_WINDOW:
        auction.ends_at = now + ANTI_SNIPING_WINDOW
    auction.save(update_fields=["current_price", "bid_count", "leader", "ends_at"])

    broadcast_bid(auction, bid)
    return bid


CLOSE_BATCH_SIZE = 100


def close_expired_auctions():
    closed = []
    while True:
        with transaction.atomic():
            batch = list(
                Auction.objects.select_for_update(skip_locked=True)
                .filter(status=Auction.Status.ACTIVE, ends_at__lte=timezone.now())
                .order_by("ends_at")[:CLOSE_BATCH_SIZE]
            )
            for auction in batch:
                auction.status = Auction.Status.ENDED
                auction.save(update_fields=["status"])
                broadcast_ended(auction)
                transaction.on_commit(lambda auction=auction: notify_auction_ended(auction))
        closed.extend(batch)
        if len(batch) < CLOSE_BATCH_SIZE:
            return closed
