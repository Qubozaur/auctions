from django.core.management.base import BaseCommand

from auctions.demo import seed_demo


class Command(BaseCommand):
    help = "Tworzy konta demo i przykładowe aukcje (brakujące albo wszystkie od nowa)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true", help="Usuń i utwórz aukcje demo od nowa."
        )

    def handle(self, *args, reset, **options):
        created = seed_demo(reset=reset)
        self.stdout.write(f"Utworzono aukcji demo: {len(created)}")
