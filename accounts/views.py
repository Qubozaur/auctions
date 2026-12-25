from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView

from auctions.demo import DEMO_USERNAME

from .forms import SignupForm


class SignupView(CreateView):
    form_class = SignupForm
    template_name = "accounts/signup.html"
    success_url = reverse_lazy("auctions:list")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


@require_POST
def demo_login(request):
    if not settings.DEMO_ENABLED:
        raise Http404
    user = get_user_model().objects.filter(username=DEMO_USERNAME).first()
    if user is None:
        raise Http404
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(request, "Jesteś zalogowany jako demo. Licytuj śmiało, to nic nie kosztuje.")
    return redirect("auctions:list")
