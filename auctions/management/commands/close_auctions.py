import time

from django.conf import settings
from django.core.management.base import BaseCommand

from auctions.demo import run_demo_bot
from auctions.services import close_expired_auctions


class Command(BaseCommand):
    help = "Zamyka aukcje, którym minął czas, ogłasza zwycięzców i w trybie demo uruchamia bota."

    def add_arguments(self, parser):
        parser.add_argument(
            "--every", type=int, default=0, help="Powtarzaj co podaną liczbę sekund."
        )

    def handle(self, *args, every, **options):
        while True:
            self.run_once()
            if not every:
                return
            time.sleep(every)

    def run_once(self):
        for auction in close_expired_auctions():
            winner = auction.leader or "brak ofert"
            self.stdout.write(f"Zamknięto: {auction.title} ({winner})")
        if settings.DEMO_ENABLED:
            report = run_demo_bot()
            if report:
                self.stdout.write(
                    f"Bot demo: ofert {report.bids}, usunięto {report.removed}, "
                    f"odnowiono {report.renewed}"
                )
