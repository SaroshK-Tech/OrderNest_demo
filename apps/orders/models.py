from django.db import models
from django.utils import timezone

from apps.accounts.models import User
from apps.outlets.models import Outlet, Table
from apps.menu.models import MenuItem



class OrderType(models.TextChoices):
    DINE_IN = "DINE_IN", "Dine In"
    TAKEAWAY = "TAKEAWAY", "Takeaway"
    DELIVERY = "DELIVERY", "Delivery"


class OrderStatus(models.TextChoices):
    DRAFT = "DRAFT"
    PREPARING = "PREPARING"
    ON_HOLD = "ON_HOLD"
    COMPLETED = "COMPLETED"


class Order(models.Model):
    outlet = models.ForeignKey(Outlet, on_delete=models.CASCADE)
    order_type = models.CharField(max_length=20, choices=OrderType.choices)
    table = models.ForeignKey(
        Table,
        null=True, blank=True,
        on_delete=models.SET_NULL
    )

    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.DRAFT
    )

    is_locked = models.BooleanField(default=False)  # final bill generated
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='pos_orders')
    customer_name = models.CharField(max_length=60, default='WalkIn',blank=True)
    customer_contact = models.CharField(max_length=60,blank=True,null=True)
    customer_address = models.CharField(max_length=900, blank=True, null=True)


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        related_name="items",
        on_delete=models.CASCADE
    )
    product = models.ForeignKey(
        MenuItem,
        on_delete=models.CASCADE,
        blank=True,
        null=True
    )

    qty = models.PositiveIntegerField(default=1)

    sent_to_kitchen_qty = models.PositiveIntegerField(default=0)

    notes = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"],
                name="unique_order_product"
            )
        ]

    @property
    def pending_qty(self):
        return self.qty - self.sent_to_kitchen_qty

