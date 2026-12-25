from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from auctions.demo import BOT_USERNAMES, CATALOG, DEMO_USERNAME, seed_demo
from auctions.models import Auction


@pytest.fixture
def demo_on(settings):
    settings.DEMO_ENABLED = True


def test_seed_creates_demo_accounts_and_auctions(db):
    created = seed_demo()

    assert len(created) == len(CATALOG)
    usernames = set(get_user_model().objects.values_list("username", flat=True))
    assert {DEMO_USERNAME, *BOT_USERNAMES} <= usernames
    assert all(auction.is_demo and auction.is_open for auction in created)
    assert Auction.objects.filter(is_demo=True, bid_count__gt=0).exists()


def test_seed_is_idempotent(db):
    seed_demo()
    assert seed_demo() == []
    assert Auction.objects.filter(is_demo=True).count() == len(CATALOG)


def test_seed_reset_recreates_auctions(db):
    first = {auction.pk for auction in seed_demo()}
    second = {auction.pk for auction in seed_demo(reset=True)}
    assert first.isdisjoint(second)
    assert Auction.objects.filter(is_demo=True).count() == len(CATALOG)


def test_seed_keeps_user_auctions(make_auction):
    own = make_auction(title="Moja prawdziwa aukcja")
    seed_demo(reset=True)
    assert Auction.objects.filter(pk=own.pk).exists()


def test_demo_accounts_cannot_log_in_with_password(client, db):
    seed_demo()
    for username in [DEMO_USERNAME, *BOT_USERNAMES]:
        assert not get_user_model().objects.get(username=username).has_usable_password()
        assert not client.login(username=username, password="")


def test_seed_command(db):
    output = StringIO()
    call_command("seed_demo", stdout=output)
    assert f"Utworzono aukcji demo: {len(CATALOG)}" in output.getvalue()


def test_demo_login(client, demo_on, db):
    seed_demo()
    response = client.post(reverse("demo-login"), follow=True)
    assert response.context["user"].username == DEMO_USERNAME
    assert "Jesteś zalogowany jako demo" in response.content.decode()


def test_demo_login_disabled_is_404(client, settings, db):
    settings.DEMO_ENABLED = False
    seed_demo()
    assert client.post(reverse("demo-login")).status_code == 404


def test_demo_login_requires_post(client, demo_on, db):
    seed_demo()
    assert client.get(reverse("demo-login")).status_code == 405


def test_demo_login_without_seed_is_404(client, demo_on, db):
    assert client.post(reverse("demo-login")).status_code == 404


def test_demo_button_visibility(client, settings, db):
    settings.DEMO_ENABLED = True
    assert "Wejdź jako demo" in client.get(reverse("auctions:list")).content.decode()
    settings.DEMO_ENABLED = False
    assert "Wejdź jako demo" not in client.get(reverse("auctions:list")).content.decode()
