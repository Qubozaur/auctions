import logging

from django.core.mail import send_mail
from django.utils.formats import number_format

logger = logging.getLogger(__name__)


def notify_auction_ended(auction):
    price = f"{number_format(auction.current_price, 2)} zł"
    messages = []
    if auction.leader:
        messages.append(
            (
                auction.leader,
                f"Wygrałeś aukcję: {auction.title}",
                f"Gratulacje! Wygrałeś aukcję „{auction.title}” za {price}.",
            )
        )
        seller_text = (
            f"Aukcja „{auction.title}” zakończyła się. Wygrywa {auction.leader} ({price})."
        )
    else:
        seller_text = f"Aukcja „{auction.title}” zakończyła się bez ofert."
    messages.append((auction.seller, f"Koniec aukcji: {auction.title}", seller_text))

    for user, subject, body in messages:
        if not user.email:
            continue
        try:
            send_mail(subject, body, None, [user.email])
        except Exception:
            logger.exception("Nie udalo sie wyslac maila o aukcji %s", auction.pk)
