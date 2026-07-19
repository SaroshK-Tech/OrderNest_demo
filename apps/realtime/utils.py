from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from apps.orders.models import Order
from apps.outlets.models import Table

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from apps.orders.models import Order, OrderStatus, OrderType
from apps.outlets.models import Table

channel_layer = get_channel_layer()


def send_table_update(table):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"pos_{table.outlet.id}",
        {
            "type": "pos.update",
            "category": "table",
            "table_id": table.id,
            "is_occupied": table.is_occupied
        }
    )


def send_order_list_update(outlet):
    takeaway_orders = list(Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).values(
        "id", "customer_name", "status", "created_at"
    ).order_by("-created_at"))

    delivery_orders = list(Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).values(
        "id", "customer_name", "status", "created_at"
    ).order_by("-created_at"))

    async_to_sync(channel_layer.group_send)(
        f"outlet_{outlet.id}",
        {
            "type": "send_update",
            "data": {
                "category": "active_orders",
                "takeaway_orders": takeaway_orders,
                "delivery_orders": delivery_orders
            }
        }
    )


def send_inventory_update(ingredient, outlet):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"outlet_{outlet.id}",
        {
            "type": "send_update",
            "data": {
                "category": "inventory",
                "ingredient_id": ingredient.id,
                "quantity": ingredient.stock.quantity,
                "low_stock_alert": ingredient.low_stock_alert
            }
        }
    )

def send_order_update(order):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"outlet_{order.outlet.id}",
        {
            "type": "send_update",
            "data": {
                "category": "order",
                "order_id": order.id,
                "status": order.status,
                "table_id": order.table.id if order.table else None
            }
        }
    )


    