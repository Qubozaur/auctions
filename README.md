# Aukcje na żywo

Licytacje w czasie rzeczywistym w Django. Nowa oferta pojawia się od razu u wszystkich oglądających, oferta w ostatnich sekundach przedłuża aukcję, a dwie oferty złożone w tej samej chwili nie psują stanu aukcji.

Stos: Django 6.1, Django Channels (WebSocket), PostgreSQL 17, Redis 7, pytest, ruff, GitHub Actions.

<p>
  <img src="docs/lista.png" alt="Lista trwających aukcji z wyróżnioną aukcją, która kończy się najszybciej" width="66%">
  <img src="docs/aukcja.png" alt="Strona aukcji z aktualną ceną i prowadzącym licytującym" width="25%">
</p>

## Architektura

```mermaid
flowchart LR
    B1[Przeglądarka A] -- HTTP: oferta --> D
    B2[Przeglądarka B] -- WebSocket --> D
    B1 -- WebSocket --> D
    D[Django ASGI<br>widoki + AuctionConsumer] -- select_for_update --> P[(PostgreSQL)]
    D -- group_send po commicie --> R[(Redis<br>warstwa kanałów)]
    R -- auction.update --> D
    C[close_auctions<br>co 30 s] -- skip_locked --> P
    C -- aukcja zakończona --> R
```

- Oferta idzie zwykłym POST-em do widoku, który woła `place_bid` w `auctions/services.py`. Widoki i komendy nie zawierają reguł licytacji, tylko wywołują usługę.
- Po zapisie usługa wysyła komunikat do grupy `auction-<id>` w Redisie. Każdy proces z otwartymi WebSocketami dostaje go i przekazuje swoim przeglądarkom.
- Komenda `close_auctions` zamyka aukcje po czasie, ogłasza koniec przez tę samą warstwę kanałów i wysyła maile do zwycięzcy i sprzedawcy.

## Decyzje projektowe

**Blokada wiersza przy ofercie.** `place_bid` działa w `transaction.atomic` i pobiera aukcję przez `select_for_update()`. Bez blokady dwie równoczesne oferty czytają tę samą cenę i obie wygrywają (utracona aktualizacja). `auctions/tests/test_concurrency.py` puszcza kilka wątków naraz na prawdziwym Postgresie. Po usunięciu blokady test pokazuje pięciu „zwycięzców” i licznik ofert równy 1 przy 5 zapisanych ofertach.

**Pieniądze jako `Decimal`.** `DecimalField(max_digits=12, decimal_places=2)` i sprawdzanie, że kwota ma najwyżej dwa miejsca po przecinku. `float` nie zapisze dokładnie 0,10 zł.

**Reguły także w bazie.** `CheckConstraint`: ceny i przebicie dodatnie, cena bieżąca nie niższa od startowej, koniec po utworzeniu. Nawet błąd w kodzie albo ręczna zmiana w adminie nie zapiszą takich danych.

**Denormalizacja ceny.** Aukcja trzyma `current_price`, `bid_count` i `leader`, więc lista aukcji nie liczy agregatów po ofertach. Spójność zapewnia to, że zmienia je tylko `place_bid` pod blokadą.

**Anty-snajper.** Oferta złożona na mniej niż 30 s przed końcem przesuwa koniec na „teraz + 30 s”. Nowy czas końca idzie w komunikacie do wszystkich, więc odliczanie w przeglądarkach przesuwa się samo.

**Wysyłka dopiero po commicie.** `transaction.on_commit` gwarantuje, że przeglądarki nie zobaczą oferty, która została wycofana. Błąd Redisa jest logowany i nie cofa przyjętej oferty.

**Idempotentne zamykanie.** `close_expired_auctions` bierze paczki po 100 aukcji przez `select_for_update(skip_locked=True)`. Dwie instancje komendy uruchomione naraz nie zamkną tej samej aukcji dwa razy, a drugie uruchomienie po pierwszym nic nie zmienia.

**Odliczanie według zegara serwera.** Każdy komunikat niesie `server_now`, a przeglądarka liczy różnicę względem swojego zegara. Źle ustawiony zegar w komputerze nie zmienia wyświetlanego czasu do końca.

**WebSocket z ponownym łączeniem.** Po zerwaniu połączenia klient próbuje znowu co 1, 2, 4… s, najwyżej co 30 s. Połączenia sprawdza `AllowedHostsOriginValidator`, więc obca strona nie podepnie się pod kanał.

**Tryb demo.** `seed_demo` tworzy konta bez haseł (nie da się na nie zalogować formularzem) i przykładowe aukcje. Przycisk „Wejdź jako demo” loguje POST-em. Bot przy każdym przebiegu `close_auctions` czasem przebija oferty w aukcjach demo i odnawia zakończone. Losowość jest wstrzykiwana, więc testy bota są deterministyczne.

## Uruchomienie lokalne

1. Skopiuj `.env.example` do `.env` i wpisz losowe wartości, np. `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"`.
2. `docker compose up -d --wait`
3. `uv run python manage.py migrate`
4. `uv run python manage.py runserver`
5. W drugim terminalu: `uv run python manage.py close_auctions --every 30`. Zamyka aukcje po czasie i ogłasza zwycięzców, a w trybie demo uruchamia też bota.
6. Opcjonalnie dane demo: `uv run python manage.py seed_demo` (`--reset` tworzy je od nowa). Przycisk „Wejdź jako demo” działa, gdy w `.env` jest `DJANGO_DEMO=1`.

Postgres i Redis są wystawione tylko na `127.0.0.1` (porty 5433 i 6381).

## Testy

```
uv run pytest
uv run ruff check .
```

CI w GitHub Actions stawia Postgresa i Redisa z losowymi hasłami na każde uruchomienie, sprawdza ruff, brak niezapisanych migracji i całą suite testów, w tym współbieżność i WebSockety.

Fonty Big Shoulders Display i IBM Plex Sans są na licencji SIL Open Font License (`static/fonts/OFL.txt`).
