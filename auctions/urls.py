from django.urls import path

from . import views

app_name = "auctions"

urlpatterns = [
    path("", views.AuctionListView.as_view(), name="list"),
    path("aukcje/nowa/", views.AuctionCreateView.as_view(), name="create"),
    path("aukcje/<int:pk>/", views.AuctionDetailView.as_view(), name="detail"),
    path("aukcje/<int:pk>/oferta/", views.bid, name="bid"),
    path("moje/", views.MyActivityView.as_view(), name="mine"),
]
