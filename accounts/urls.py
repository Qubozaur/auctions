from django.urls import path

from .views import SignupView, demo_login

urlpatterns = [
    path("rejestracja/", SignupView.as_view(), name="signup"),
    path("demo/", demo_login, name="demo-login"),
]
