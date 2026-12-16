from datetime import timedelta
from decimal import Decimal
from itertools import count

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from auctions.models import Auction


@pytest.fixture
def make_user(db):
    numbers = count(1)

    def factory(username=None):
        username = username or f"user{next(numbers)}"
        return get_user_model().objects.create_user(username=username, password="x" * 16)

    return factory


@pytest.fixture
def make_auction(make_user):
    def factory(**fields):
        if "seller" not in fields:
            fields["seller"] = make_user()
        fields.setdefault("title", "Rower szosowy")
        fields.setdefault("starting_price", Decimal("100.00"))
        fields.setdefault("ends_at", timezone.now() + timedelta(hours=1))
        return Auction.objects.create(**fields)

    return factory
