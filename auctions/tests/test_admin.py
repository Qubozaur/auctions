from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from auctions.models import Bid


def test_admin_pages_load(client, make_auction, make_user):
    admin = get_user_model().objects.create_superuser("admin", password="x" * 16)
    auction = make_auction()
    Bid.objects.create(auction=auction, bidder=make_user("kupiec"), amount=Decimal("100.00"))
    client.force_login(admin)

    for url in [
        reverse("admin:auctions_auction_changelist"),
        reverse("admin:auctions_auction_change", args=[auction.pk]),
        reverse("admin:auctions_bid_changelist"),
        reverse("admin:accounts_user_changelist"),
    ]:
        assert client.get(url).status_code == 200
