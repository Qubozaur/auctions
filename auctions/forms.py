from datetime import timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Auction

DURATIONS = {
    "10m": ("10 minut", timedelta(minutes=10)),
    "1h": ("1 godzina", timedelta(hours=1)),
    "1d": ("1 dzień", timedelta(days=1)),
    "3d": ("3 dni", timedelta(days=3)),
    "7d": ("7 dni", timedelta(days=7)),
}


class AuctionForm(forms.ModelForm):
    duration = forms.ChoiceField(
        label="czas trwania",
        choices=[(key, label) for key, (label, _) in DURATIONS.items()],
        initial="1d",
    )

    class Meta:
        model = Auction
        fields = ["title", "description", "image_url", "starting_price", "min_increment"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def clean_starting_price(self):
        price = self.cleaned_data["starting_price"]
        if price < Decimal("1.00"):
            raise forms.ValidationError("Cena wywoławcza musi wynosić co najmniej 1 zł.")
        return price

    def clean_min_increment(self):
        increment = self.cleaned_data["min_increment"]
        if increment < Decimal("0.50"):
            raise forms.ValidationError("Minimalne przebicie to co najmniej 0,50 zł.")
        return increment

    def save(self, seller, commit=True):
        auction = super().save(commit=False)
        auction.seller = seller
        auction.ends_at = timezone.now() + DURATIONS[self.cleaned_data["duration"]][1]
        if commit:
            auction.save()
        return auction


class BidForm(forms.Form):
    amount = forms.DecimalField(
        label="Twoja oferta", max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
