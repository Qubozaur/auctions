import time

from django.core.management.base import BaseCommand

from auctions.services import close_expired_auctions


class Command(BaseCommand):
    help = "Zamyka aukcje, którym minął czas, i ogłasza zwycięzców."

    def add_arguments(self, parser):
        parser.add_argument(
            "--every", type=int, default=0, help="Powtarzaj co podaną liczbę sekund."
        )

    def handle(self, *args, every, **options):
        while True:
            closed = close_expired_auctions()
            for auction in closed:
                winner = auction.leader or "brak ofert"
                self.stdout.write(f"Zamknięto: {auction.title} ({winner})")
            if not every:
                return
            time.sleep(every)
