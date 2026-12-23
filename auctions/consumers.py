from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .live import auction_group
from .models import Auction


class AuctionConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.auction_id = self.scope["url_route"]["kwargs"]["pk"]
        if not await self.auction_exists():
            await self.close()
            return
        self.group_name = auction_group(self.auction_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def auction_update(self, event):
        await self.send_json(event["data"])

    @database_sync_to_async
    def auction_exists(self):
        return Auction.objects.filter(pk=self.auction_id).exists()
