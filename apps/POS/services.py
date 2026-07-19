from django.core.exceptions import ValidationError
from .models import Order

def get_or_create_dinein_order(outlet, table, user):
    active = Order.objects.filter(
        outlet=outlet,
        table=table,
        status__in=["ACTIVE", "HOLD"]
    ).first()

    if active:
        return active

    return Order.objects.create(
        outlet=outlet,
        table=table,
        order_type="DINE_IN",
        created_by=user
    )