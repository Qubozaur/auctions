from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from .forms import AuctionForm
from .models import Auction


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
