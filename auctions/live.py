import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone
from django.utils.formats import date_format, number_format

from .templatetags.polish import plural_pl

logger = logging.getLogger(__name__)


def auction_group(auction_id):
    return f"auction-{auction_id}"


def bid_payload(auction, bid):
    return {
        "type": "bid",
        "price": number_format(auction.current_price, 2),
        "minimum": str(auction.minimum_next_bid),
        "minimum_display": number_format(auction.minimum_next_bid, 2),
        "bid_count": plural_pl(auction.bid_count, "oferta,oferty,ofert"),
        "leader": auction.leader.username,
        "leader_id": auction.leader_id,
        "ends_at": auction.ends_at.isoformat(),
        "server_now": timezone.now().isoformat(),
        "bid": {
            "bidder": bid.bidder.username,
            "bidder_id": bid.bidder_id,
            "amount": number_format(bid.amount, 2),
            "created_at": date_format(timezone.localtime(bid.created_at), "j E, H:i:s"),
        },
    }


def send_to_auction(auction_id, payload):
    try:
        async_to_sync(get_channel_layer().group_send)(
            auction_group(auction_id), {"type": "auction.update", "data": payload}
        )
    except Exception:
        logger.exception("Nie udalo sie rozeslac aktualizacji aukcji %s", auction_id)


def broadcast_bid(auction, bid):
    payload = bid_payload(auction, bid)
    transaction.on_commit(lambda: send_to_auction(auction.pk, payload))


def broadcast_ended(auction):
    payload = {
        "type": "ended",
        "winner": auction.leader.username if auction.leader else None,
        "price": number_format(auction.current_price, 2),
    }
    transaction.on_commit(lambda: send_to_auction(auction.pk, payload))
