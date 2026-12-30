from django.contrib.auth import get_user_model
from django.urls import reverse


def test_signup_creates_user_and_logs_in(client, db):
    response = client.post(
        reverse("signup"),
        {"username": "nowy", "password1": "Trudne-haslo-123", "password2": "Trudne-haslo-123"},
    )
    assert response.status_code == 302
    assert get_user_model().objects.filter(username="nowy").exists()
    assert client.get(reverse("auctions:mine")).status_code == 200


def test_signup_rejects_mismatched_passwords(client, db):
    client.post(
        reverse("signup"),
        {"username": "nowy", "password1": "Trudne-haslo-123", "password2": "inne-haslo-456"},
    )
    assert not get_user_model().objects.filter(username="nowy").exists()


def test_login_and_logout(client, db):
    get_user_model().objects.create_user("ala", password="Trudne-haslo-123")
    response = client.post(reverse("login"), {"username": "ala", "password": "Trudne-haslo-123"})
    assert response.status_code == 302
    assert client.post(reverse("logout")).status_code == 302
    assert client.get(reverse("auctions:mine")).status_code == 302


def test_signup_saves_optional_email(client, db):
    client.post(
        reverse("signup"),
        {
            "username": "zmailem",
            "email": "Ala@Example.COM",
            "password1": "Trudne-haslo-123",
            "password2": "Trudne-haslo-123",
        },
    )
    assert get_user_model().objects.get(username="zmailem").email == "Ala@example.com"


def test_signup_rejects_invalid_email(client, db):
    response = client.post(
        reverse("signup"),
        {
            "username": "zlymail",
            "email": "to-nie-mail",
            "password1": "Trudne-haslo-123",
            "password2": "Trudne-haslo-123",
        },
    )
    assert response.status_code == 200
    assert not get_user_model().objects.filter(username="zlymail").exists()


def test_signup_page_shows_email_field(client, db):
    content = client.get(reverse("signup")).content.decode()
    assert 'type="email"' in content
    assert "Email (opcjonalnie)" in content
