from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from .forms import AuctionForm, BidForm
from .models import Auction
from .services import BidError, place_bid


class AuctionListView(ListView):
    template_name = "auctions/auction_list.html"
    context_object_name = "auctions"
    paginate_by = 12

    def get_queryset(self):
        auctions = (
            Auction.objects.filter(status=Auction.Status.ACTIVE, ends_at__gt=timezone.now())
            .select_related("seller", "leader")
            .order_by("ends_at")
        )
        query = self.request.GET.get("q", "").strip()
        if query:
            auctions = auctions.filter(title__icontains=query)
        return auctions

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "").strip()
        page = context["page_obj"]
        if not context["query"] and page.number == 1 and context["auctions"]:
            context["featured"] = context["auctions"][0]
        return context


class AuctionDetailView(DetailView):
    template_name = "auctions/auction_detail.html"
    context_object_name = "auction"
    queryset = Auction.objects.select_related("seller", "leader")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["bids"] = self.object.bids.select_related("bidder")[:20]
        return context


class AuctionCreateView(LoginRequiredMixin, CreateView):
    form_class = AuctionForm
    template_name = "auctions/auction_form.html"

    def form_valid(self, form):
        auction = form.save(seller=self.request.user)
        return redirect(auction)


class MyActivityView(LoginRequiredMixin, TemplateView):
    template_name = "auctions/my_activity.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["selling"] = user.auctions.select_related("leader").order_by("-created_at")
        context["bidding"] = (
            Auction.objects.filter(bids__bidder=user)
            .select_related("seller", "leader")
            .distinct()
            .order_by("ends_at")
        )
        return context


@login_required
@require_POST
def bid(request, pk):
    form = BidForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Podaj poprawną kwotę.")
        return redirect("auctions:detail", pk=pk)
    try:
        place_bid(pk, request.user, form.cleaned_data["amount"])
    except Auction.DoesNotExist as error:
        raise Http404 from error
    except BidError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Twoja oferta prowadzi.")
    return redirect("auctions:detail", pk=pk)
