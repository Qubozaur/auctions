# Aukcje na zywo

Licytacje w czasie rzeczywistym w Django: oferty widoczne od razu u wszystkich, przedluzanie aukcji przy ofercie w ostatnich sekundach i poprawna obsluga ofert zlozonych w tej samej chwili.

Stos: Django 6.1, Django Channels (WebSocket), PostgreSQL 17, Redis 7, pytest, ruff, GitHub Actions.

## Uruchomienie lokalne

1. Skopiuj `.env.example` do `.env` i wpisz losowe wartosci, np. `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"`.
2. `docker compose up -d --wait`
3. `uv run python manage.py migrate`
4. `uv run python manage.py runserver`
5. W drugim terminalu: `uv run python manage.py close_auctions --every 30` (zamyka aukcje po czasie i oglasza zwyciezcow; w trybie demo uruchamia tez bota, ktory licytuje i odnawia aukcje demo)
6. Opcjonalnie dane demo: `uv run python manage.py seed_demo` (konta i przykladowe aukcje; `--reset` tworzy je od nowa). Przycisk "Wejdz jako demo" dziala, gdy w `.env` jest `DJANGO_DEMO=1`.

Postgres i Redis sa wystawione tylko na `127.0.0.1` (porty 5433 i 6381).

## Testy

```
uv run pytest
uv run ruff check .
```
