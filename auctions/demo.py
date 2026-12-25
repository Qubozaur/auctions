from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import Auction
from .services import place_bid

DEMO_USERNAME = "demo"
BOT_USERNAMES = ["ania", "bartek", "celina", "darek"]

CATALOG = [
    ("Rower szosowy, rama 56", "Aluminiowa rama, 18 biegów, nowe opony.", "1200", "50", 4),
    ("Aparat analogowy z lat 80.", "Sprawny, z obiektywem 50 mm i paskiem.", "250", "10", 8),
    ("Gramofon z kolekcją winyli", "Gramofon z napędem paskowym i 30 płyt.", "600", "20", 15),
    ("Konsola retro z dwoma padami", "Podłączana do telewizora, 200 gier.", "300", "10", 30),
    ("Fotel z PRL po renowacji", "Nowe obicie, drewniane nogi po cyklinowaniu.", "450", "25", 60),
    ("Zegarek mechaniczny", "Automatyczny naciąg, szafirowe szkło.", "800", "50", 180),
    ("Duży zestaw klocków: baza kosmiczna", "Komplet z instrukcją i pudełkiem.", "350", "10", 360),
    ("Gitara akustyczna", "Świerkowa płyta, pokrowiec w zestawie.", "500", "20", 1440),
]


def demo_users():
    User = get_user_model()
    users = {}
    for username in [DEMO_USERNAME, *BOT_USERNAMES]:
        user, created = User.objects.get_or_create(username=username)
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        users[username] = user
    return users


def bots():
    return list(get_user_model().objects.filter(username__in=BOT_USERNAMES).order_by("username"))


@transaction.atomic
def seed_demo(reset=False):
    users = demo_users()
    if reset:
        Auction.objects.filter(is_demo=True).delete()

    open_titles = set(
        Auction.objects.filter(
            is_demo=True, status=Auction.Status.ACTIVE, ends_at__gt=timezone.now()
        ).values_list("title", flat=True)
    )
    sellers = [users[name] for name in BOT_USERNAMES]
    created = []
    for index, (title, description, price, increment, minutes) in enumerate(CATALOG):
        if title in open_titles:
            continue
        seller = sellers[index % len(sellers)]
        auction = Auction.objects.create(
            seller=seller,
            title=title,
            description=description,
            starting_price=Decimal(price),
            min_increment=Decimal(increment),
            ends_at=timezone.now() + timedelta(minutes=minutes),
            is_demo=True,
        )
        bidders = [bot for bot in sellers if bot != seller]
        for step in range(index % 3):
            place_bid(auction.pk, bidders[step], auction.minimum_next_bid)
            auction.refresh_from_db()
        created.append(auction)
    return created
