from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from auctions.models import Auction, Bid


def test_list_shows_only_open_auctions_soonest_first(client, make_auction):
    later = make_auction(title="Później", ends_at=timezone.now() + timedelta(hours=5))
    sooner = make_auction(title="Wcześniej", ends_at=timezone.now() + timedelta(minutes=5))
    ended = make_auction(title="Zakończona", status=Auction.Status.ENDED)

    response = client.get(reverse("auctions:list"))

    assert list(response.context["auctions"]) == [sooner, later]
    assert ended.title not in response.content.decode()


def test_list_query_count_does_not_grow(
    client, make_auction, make_user, django_assert_max_num_queries
):
    for index in range(10):
        make_auction(seller=make_user(f"s{index}"), leader=make_user(f"l{index}"))
    with django_assert_max_num_queries(3):
        client.get(reverse("auctions:list"))


def test_list_is_paginated(client, make_auction, make_user):
    seller = make_user("hurtownik")
    for _ in range(13):
        make_auction(seller=seller)
    response = client.get(reverse("auctions:list"))
    assert len(response.context["auctions"]) == 12
    assert client.get(reverse("auctions:list") + "?page=2").context["auctions"].count() == 1


def test_detail_shows_auction_and_bids(client, make_auction, make_user):
    auction = make_auction(title="Aparat")
    Bid.objects.create(auction=auction, bidder=make_user("kupiec"), amount=Decimal("100.00"))
    response = client.get(auction.get_absolute_url())
    assert response.status_code == 200
    assert "Aparat" in response.content.decode()
    assert "kupiec" in response.content.decode()


def test_detail_of_missing_auction_is_404(client, db):
    assert client.get(reverse("auctions:detail", args=[999])).status_code == 404


def test_create_requires_login(client, db):
    response = client.get(reverse("auctions:create"))
    assert response.status_code == 302
    assert reverse("login") in response.url


def test_create_auction(client, make_user):
    seller = make_user("sprzedawca")
    client.force_login(seller)
    before = timezone.now()

    response = client.post(
        reverse("auctions:create"),
        {
            "title": "Gitara",
            "description": "Mało grana",
            "starting_price": "300.00",
            "min_increment": "10.00",
            "duration": "1h",
        },
    )

    auction = Auction.objects.get(title="Gitara")
    assert response.url == auction.get_absolute_url()
    assert auction.seller == seller
    assert auction.current_price == Decimal("300.00")
    assert before + timedelta(minutes=59) < auction.ends_at < timezone.now() + timedelta(hours=1)


def test_create_rejects_too_low_price(client, make_user):
    client.force_login(make_user("sprzedawca"))
    response = client.post(
        reverse("auctions:create"),
        {"title": "Tanio", "starting_price": "0.50", "min_increment": "1.00", "duration": "1h"},
    )
    assert response.status_code == 200
    assert "co najmniej 1 zł" in response.content.decode()
    assert not Auction.objects.exists()


def test_my_activity_lists_selling_and_bidding(client, make_auction, make_user):
    me = make_user("ja")
    mine = make_auction(seller=me, title="Moja lampa")
    other = make_auction(title="Cudzy stół")
    Bid.objects.create(auction=other, bidder=me, amount=Decimal("100.00"))
    Bid.objects.create(auction=other, bidder=me, amount=Decimal("110.00"))
    client.force_login(me)

    response = client.get(reverse("auctions:mine"))

    assert list(response.context["selling"]) == [mine]
    assert list(response.context["bidding"]) == [other]


def test_card_shows_ending_soon_badge(client, make_auction):
    make_auction(title="Wyróżniona", ends_at=timezone.now() + timedelta(minutes=5))
    make_auction(title="Szybka", ends_at=timezone.now() + timedelta(minutes=30))
    make_auction(title="Wolna", ends_at=timezone.now() + timedelta(days=2))
    html = client.get(reverse("auctions:list")).content.decode()
    assert html.count("Kończy się") == 1


def test_search_filters_by_title_case_insensitive(client, make_auction):
    bike = make_auction(title="Rower górski")
    make_auction(title="Lampa biurkowa")
    response = client.get(reverse("auctions:list"), {"q": "ROWER"})
    assert list(response.context["auctions"]) == [bike]
    assert response.context["query"] == "ROWER"


def test_search_ignores_ended_auctions(client, make_auction):
    make_auction(title="Rower stary", status=Auction.Status.ENDED)
    response = client.get(reverse("auctions:list"), {"q": "rower"})
    assert list(response.context["auctions"]) == []
    assert "Brak trwających aukcji pasujących" in response.content.decode()


def test_search_keeps_query_in_pagination(client, make_auction, make_user):
    seller = make_user()
    for _ in range(13):
        make_auction(seller=seller, title="Rower")
    html = client.get(reverse("auctions:list"), {"q": "rower"}).content.decode()
    assert "page=2&amp;q=rower" in html


def test_search_query_is_escaped(client, db):
    html = client.get(reverse("auctions:list"), {"q": "<script>"}).content.decode()
    assert "<script>" not in html


def test_bid_form_places_bid(client, make_auction, make_user):
    auction = make_auction(starting_price=Decimal("100.00"))
    buyer = make_user()
    client.force_login(buyer)

    response = client.post(reverse("auctions:bid", args=[auction.pk]), {"amount": "100.00"})

    assert response.url == auction.get_absolute_url()
    auction.refresh_from_db()
    assert auction.leader == buyer
    assert "Twoja oferta prowadzi" in client.get(response.url).content.decode()


def test_bid_form_shows_service_error(client, make_auction, make_user):
    auction = make_auction(starting_price=Decimal("100.00"))
    client.force_login(make_user())

    response = client.post(
        reverse("auctions:bid", args=[auction.pk]), {"amount": "50.00"}, follow=True
    )

    assert "Minimalna oferta to 100,00 zł" in response.content.decode()
    assert not Bid.objects.exists()


def test_bid_form_rejects_garbage(client, make_auction, make_user):
    auction = make_auction()
    client.force_login(make_user())
    response = client.post(
        reverse("auctions:bid", args=[auction.pk]), {"amount": "abc"}, follow=True
    )
    assert "Podaj poprawną kwotę" in response.content.decode()
    assert not Bid.objects.exists()


def test_bid_requires_login(client, make_auction):
    auction = make_auction()
    response = client.post(reverse("auctions:bid", args=[auction.pk]), {"amount": "100.00"})
    assert reverse("login") in response.url
    assert not Bid.objects.exists()


def test_bid_rejects_get(client, make_auction, make_user):
    client.force_login(make_user())
    assert client.get(reverse("auctions:bid", args=[make_auction().pk])).status_code == 405


def test_bid_on_missing_auction_is_404(client, make_user):
    client.force_login(make_user())
    response = client.post(reverse("auctions:bid", args=[999]), {"amount": "100.00"})
    assert response.status_code == 404


def test_detail_shows_form_only_to_other_users(client, make_auction, make_user):
    auction = make_auction()
    url = auction.get_absolute_url()

    assert "Zaloguj się</a>, żeby licytować" in client.get(url).content.decode()

    client.force_login(auction.seller)
    assert "To twoja aukcja" in client.get(url).content.decode()

    client.force_login(make_user())
    html = client.get(url).content.decode()
    assert 'name="amount"' in html
    assert 'value="100.00"' in html


def test_soonest_auction_is_featured_on_first_page(client, make_auction):
    later = make_auction(title="Później", ends_at=timezone.now() + timedelta(hours=3))
    soonest = make_auction(title="Najbliższy młotek", ends_at=timezone.now() + timedelta(minutes=3))

    response = client.get(reverse("auctions:list"))
    html = response.content.decode()

    assert response.context["featured"] == soonest
    assert "Młotek za" in html
    assert html.count(soonest.get_absolute_url()) == 1
    assert later.get_absolute_url() in html


def test_no_featured_auction_when_searching(client, make_auction):
    make_auction(title="Rower")
    response = client.get(reverse("auctions:list"), {"q": "rower"})
    assert "featured" not in response.context


def test_missing_auction_shows_custom_404_page(client, db):
    response = client.get(reverse("auctions:detail", args=[999999]))
    assert response.status_code == 404
    assert "Nie ma takiej pozycji w katalogu" in response.content.decode()
    assert reverse("auctions:list") in response.content.decode()
