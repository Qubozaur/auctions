from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

MONEY = {"max_digits": 12, "decimal_places": 2}
ENDING_SOON = timedelta(hours=1)


class Auction(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Aktywna"
        ENDED = "ended", "Zakończona"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="auctions"
    )
    title = models.CharField("tytuł", max_length=120)
    description = models.TextField("opis", blank=True)
    image_url = models.URLField("zdjęcie (link)", blank=True)
    starting_price = models.DecimalField("cena wywoławcza", **MONEY)
    min_increment = models.DecimalField("minimalne przebicie", default=Decimal("1.00"), **MONEY)
    current_price = models.DecimalField("aktualna cena", **MONEY)
    bid_count = models.PositiveIntegerField("liczba ofert", default=0)
    leader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leading_auctions",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    is_demo = models.BooleanField("demo", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    ends_at = models.DateTimeField("koniec")

    class Meta:
        ordering = ["ends_at"]
        indexes = [models.Index(fields=["status", "ends_at"], name="auction_status_ends_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(starting_price__gt=0), name="auction_starting_price_positive"
            ),
            models.CheckConstraint(
                condition=Q(min_increment__gt=0), name="auction_min_increment_positive"
            ),
            models.CheckConstraint(
                condition=Q(current_price__gte=F("starting_price")),
                name="auction_current_price_not_below_start",
            ),
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("created_at")), name="auction_ends_after_created"
            ),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.current_price is None:
            self.current_price = self.starting_price
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("auctions:detail", args=[self.pk])

    @property
    def is_open(self):
        return self.status == self.Status.ACTIVE and self.ends_at > timezone.now()

    @property
    def ends_soon(self):
        return self.is_open and self.ends_at - timezone.now() <= ENDING_SOON

    @property
    def minimum_next_bid(self):
        if self.bid_count == 0:
            return self.starting_price
        return self.current_price + self.min_increment

    @property
    def winner(self):
        return self.leader if self.status == self.Status.ENDED else None


class Bid(models.Model):
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="bids")
    bidder = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bids"
    )
    amount = models.DecimalField("kwota", **MONEY)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["auction", "-created_at"], name="bid_auction_created_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="bid_amount_positive"),
        ]

    def __str__(self):
        return f"{self.bidder} – {self.amount} zł ({self.auction})"
