from django.db import models
from django.conf import settings
from apps.orders.models import Order
from apps.menu.models import MenuItem
from apps.outlets.models import Outlet


class KitchenStation(models.Model):
    """
    Example: Grill, Fryer, Pizza, Drinks
    """
    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name='kitchen_stations'
    )
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.outlet.name} - {self.name}"


class KitchenTicket(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('preparing', 'Preparing'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    )

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='kitchen_tickets'
    )
    station = models.ForeignKey(
        KitchenStation,
        on_delete=models.CASCADE,
        related_name='tickets',
        null=True
    )
    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"KOT #{self.id} | Order #{self.order.id} | "


class KitchenTicketItem(models.Model):
    ITEM_STATUS = (
        ('pending', 'Pending'),
        ('preparing', 'Preparing'),
        ('ready', 'Ready'),
        ('served', 'Served'),
        ('cancelled', 'Cancelled'),
    )

    ticket = models.ForeignKey(
        KitchenTicket,
        on_delete=models.CASCADE,
        related_name='items'
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.PROTECT,
        null=True
    )

    quantity = models.PositiveIntegerField(default=1)

    status = models.CharField(
        max_length=20,
        choices=ITEM_STATUS,
        default='pending'
    )

    notes = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    def __str__(self):
        return f"{self.menu_item.name} x{self.quantity} ({self.status})"


class KitchenActivityLog(models.Model):
    ticket = models.ForeignKey(
        KitchenTicket,
        on_delete=models.CASCADE,
        related_name='logs'
    )
    action = models.CharField(max_length=100)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action} @ {self.timestamp}"


