import pytest
import redis
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection


def test_database_is_postgres():
    assert connection.vendor == "postgresql"


@pytest.mark.django_db
def test_custom_user_model_creates_users():
    user = get_user_model().objects.create_user(username="ala", password="x" * 16)
    assert user.pk is not None
    assert get_user_model()._meta.label == "accounts.User"


def test_redis_is_reachable():
    client = redis.Redis.from_url(settings.REDIS_URL)
    assert client.ping()
