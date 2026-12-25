from django.contrib import admin

from .models import Auction, Bid


class BidInline(admin.TabularInline):
    model = Bid
    extra = 0
    readonly_fields = ["bidder", "amount", "created_at"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Auction)
class AuctionAdmin(admin.ModelAdmin):
    list_display = ["title", "seller", "current_price", "bid_count", "status", "ends_at"]
    list_filter = ["status", "is_demo"]
    search_fields = ["title", "seller__username"]
    readonly_fields = ["current_price", "bid_count", "leader", "created_at"]
    list_select_related = ["seller"]
    inlines = [BidInline]


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    list_display = ["auction", "bidder", "amount", "created_at"]
    search_fields = ["auction__title", "bidder__username"]
    list_select_related = ["auction", "bidder"]
