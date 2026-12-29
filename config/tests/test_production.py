import os
import secrets
import subprocess
import sys
from unittest import mock

import pytest
from django.conf import settings
from django.db import OperationalError
from django.test import Client, override_settings

MANAGE = settings.BASE_DIR / "manage.py"


def run_manage(*args, **env):
    return subprocess.run(
        [sys.executable, str(MANAGE), *args],
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.django_db
def test_health_returns_ok(client):
    response = client.get("/zdrowie/")
    assert response.status_code == 200
    assert response.content == b"ok"
    assert "no-cache" in response["Cache-Control"]


@pytest.mark.django_db
def test_health_reports_database_failure(client):
    with mock.patch("django.db.backends.utils.CursorWrapper.execute", side_effect=OperationalError):
        response = client.get("/zdrowie/")
    assert response.status_code == 503


def test_health_rejects_post(client):
    assert client.post("/zdrowie/").status_code == 405


@pytest.mark.django_db
@override_settings(
    SECURE_SSL_REDIRECT=True,
    SECURE_REDIRECT_EXEMPT=[r"^zdrowie/$"],
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
)
def test_https_redirect_skips_health_and_trusts_proxy_header():
    client = Client()
    response = client.get("/")
    assert response.status_code == 301
    assert response["Location"] == "https://testserver/"
    assert client.get("/zdrowie/").status_code == 200
    assert client.get("/", headers={"x-forwarded-proto": "https"}).status_code == 200


def test_production_settings_pass_deploy_checks():
    result = run_manage(
        "check",
        "--deploy",
        "--fail-level",
        "WARNING",
        DJANGO_PRODUCTION="1",
        DJANGO_DEBUG="0",
        DJANGO_ALLOWED_HOSTS="aukcje.example.com",
        DJANGO_SECRET_KEY=secrets.token_urlsafe(50),
    )
    assert result.returncode == 0, result.stderr


def test_development_settings_fail_deploy_checks():
    result = run_manage("check", "--deploy", "--fail-level", "WARNING", DJANGO_PRODUCTION="0")
    assert result.returncode != 0
