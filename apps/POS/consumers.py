# # apps/POS/consumers.py
# import json
# from channels.generic.websocket import AsyncWebsocketConsumer
# from channels.db import database_sync_to_async
# from apps.orders.models import Order, OrderType, OrderStatus
# from apps.outlets.models import Outlet, Table

# class POSConsumer(AsyncWebsocketConsumer):
#     async def connect(self):
#         self.outlet_id = int(self.scope['url_route']['kwargs']['outlet_id'])
#         self.group_name = f'pos_{self.outlet_id}'

#         # Join WebSocket group
#         await self.channel_layer.group_add(self.group_name, self.channel_name)
#         await self.accept()

#         # Send initial state
#         await self.send_initial_data()

#     async def disconnect(self, close_code):
#         await self.channel_layer.group_discard(self.group_name, self.channel_name)

#     # Send initial tables and orders on connect
#     async def send_initial_data(self):
#         tables = await self.get_tables()
#         takeaway_orders, delivery_orders = await self.get_active_orders()

#         await self.send(text_data=json.dumps({
#             "category": "table",
#             "tables": tables
#         }))

#         await self.send(text_data=json.dumps({
#             "category": "active_orders",
#             "takeaway_orders": takeaway_orders,
#             "delivery_orders": delivery_orders
#         }))

#     async def receive(self, text_data=None, bytes_data=None):
#         pass

#     # Send updates to group
#     async def send_table_update(self, table):
#         await self.channel_layer.group_send(
#             self.group_name,
#             {
#                 "type": "pos.update",
#                 "category": "table",
#                 "table_id": table.id,
#                 "table_number": table.number,
#                 "is_occupied": table.is_occupied,
#             }
#         )

#     async def send_active_orders_update(self):
#         takeaway_orders, delivery_orders = await self.get_active_orders()
#         await self.channel_layer.group_send(
#             self.group_name,
#             {
#                 "type": "pos.update",
#                 "category": "active_orders",
#                 "takeaway_orders": takeaway_orders,
#                 "delivery_orders": delivery_orders
#             }
#         )

#     async def pos_update(self, event):
#         await self.send(text_data=json.dumps(event))

#     # -----------------------------
#     # DATABASE METHODS
#     # -----------------------------
#     @database_sync_to_async
#     def get_tables(self):
#         tables = Table.objects.filter(outlet_id=self.outlet_id, is_active=True)
#         return [
#             {
#                 "id": t.id,
#                 "number": t.number,
#                 "is_occupied": t.is_occupied
#             } for t in tables
#         ]

#     @database_sync_to_async
#     def get_active_orders(self):
#         outlet = Outlet.objects.get(id=self.outlet_id)

#         takeaway_qs = Order.objects.filter(
#             outlet_id=outlet.id,
#             order_type=OrderType.TAKEAWAY,
#             status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
#         ).values("id", "customer_name", "status", "created_at")

#         delivery_qs = Order.objects.filter(
#             outlet_id=outlet.id,
#             order_type=OrderType.DELIVERY,
#             status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
#         ).values("id", "customer_name", "status", "created_at")

#         # Format dicts and serialize datetime
#         takeaway = [
#             {
#                 "id": o["id"],
#                 "customer_name": o["customer_name"] or "Guest",
#                 "status": o["status"],
#                 "created_at": o["created_at"].strftime("%H:%M")
#             }
#             for o in takeaway_qs
#         ]

#         delivery = [
#             {
#                 "id": o["id"],
#                 "customer_name": o["customer_name"] or "Guest",
#                 "status": o["status"],
#                 "created_at": o["created_at"].strftime("%H:%M")
#             }
#             for o in delivery_qs
#         ]

#         return takeaway, delivery


# new consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from apps.orders.models import Order, OrderType, OrderStatus
from apps.outlets.models import Table, Outlet

class POSConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.outlet_id = int(self.scope['url_route']['kwargs']['outlet_id'])
        self.group_name = f"pos_{self.outlet_id}"

        # Join group
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # Send initial data
        await self.send_initial_data()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def send_initial_data(self):
        tables = await self.get_tables()
        takeaway_orders, delivery_orders = await self.get_active_orders()

        await self.send(json.dumps({
            "category": "table",
            "tables": tables
        }))

        await self.send(json.dumps({
            "category": "active_orders",
            "takeaway_orders": takeaway_orders,
            "delivery_orders": delivery_orders
        }))

    async def receive(self, text_data=None, bytes_data=None):
        # Currently read-only; actions are via HTTP
        pass

    async def pos_update(self, event):
        await self.send(json.dumps(event))

    # -------------------------
    # DATABASE METHODS
    # -------------------------
    @database_sync_to_async
    def get_tables(self):
        tables = Table.objects.filter(outlet_id=self.outlet_id, is_active=True)
        return [
            {
                "id": t.id,
                "number": t.number,
                "is_occupied": t.is_occupied
            }
            for t in tables
        ]

    @database_sync_to_async
    def get_active_orders(self):
        outlet = Outlet.objects.get(id=self.outlet_id)

        takeaway_qs = Order.objects.filter(
            outlet=outlet,
            order_type=OrderType.TAKEAWAY,
            status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
        ).order_by('-created_at')

        delivery_qs = Order.objects.filter(
            outlet=outlet,
            order_type=OrderType.DELIVERY,
            status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
        ).order_by('-created_at')

        takeaway = [
            {
                "id": o.id,
                "customer_name": o.customer_name or "Guest",
                "status": o.status,
                "created_at": o.created_at.strftime("%H:%M")
            } for o in takeaway_qs
        ]

        delivery = [
            {
                "id": o.id,
                "customer_name": o.customer_name or "Guest",
                "status": o.status,
                "created_at": o.created_at.strftime("%H:%M")
            } for o in delivery_qs
        ]

        return takeaway, delivery

    async def pos_update(self, event):
        await self.send(text_data=json.dumps(event))