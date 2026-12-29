from django.contrib import admin
from django.urls import include, path

from .views import health

urlpatterns = [
    path("zdrowie/", health, name="health"),
    path("admin/", admin.site.urls),
    path("konto/", include("accounts.urls")),
    path("konto/", include("django.contrib.auth.urls")),
    path("", include("auctions.urls")),
]
