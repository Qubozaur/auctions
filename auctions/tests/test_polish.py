from datetime import timedelta

import pytest
from django.template import Context, Template
from django.utils import timezone

from auctions.templatetags.polish import plural_pl, time_left


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, "0 ofert"),
        (1, "1 oferta"),
        (2, "2 oferty"),
        (4, "4 oferty"),
        (5, "5 ofert"),
        (12, "12 ofert"),
        (14, "14 ofert"),
        (22, "22 oferty"),
        (101, "101 ofert"),
        (112, "112 ofert"),
        (124, "124 oferty"),
    ],
)
def test_plural_pl(count, expected):
    assert plural_pl(count, "oferta,oferty,ofert") == expected


def test_filter_works_in_template():
    template = Template('{% load polish %}{{ n|plural_pl:"oferta,oferty,ofert" }}')
    assert template.render(Context({"n": 3})) == "3 oferty"


def test_time_left_shows_only_largest_unit():
    moment = timezone.now() + timedelta(hours=2, minutes=59, seconds=30)
    assert time_left(moment) == "2\xa0godziny"
