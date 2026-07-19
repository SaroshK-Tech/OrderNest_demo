from django.db import models
from django.utils import timezone
from apps.restaurant.models import Restaurant




class Outlet(models.Model):
    """
    Represents a physical restaurant outlet / branch
    """

    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.CASCADE,
        related_name="outlets",
        null=True,
        blank=True
    )

    name = models.CharField(max_length=150)
    code = models.CharField(max_length=50, unique=True, blank=True)
    is_active = models.BooleanField(default=True)
    address = models.TextField(blank=True, null=True)
    phone = models.CharField(max_length=20, null=True)
    email = models.EmailField(blank=True, null=True)

   
    time_zone = models.CharField(max_length=50, default="Asia/Karachi")
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.name} ({self.restaurant.name})"
    

    
class OutletSettings(models.Model):
    """
    Per-outlet feature toggles and behavior settings
    """

    outlet = models.OneToOneField(
        Outlet,
        on_delete=models.CASCADE,
        related_name="settings"
    )

    multi_station_enabled = models.BooleanField(default=True)
    inventory_enabled = models.BooleanField(default=True)
    finance_enabled = models.BooleanField(default=True)

    allow_partial_kitchen_tickets = models.BooleanField(default=True)

    tax_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    service_charges = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    def __str__(self):
        return f"Settings - {self.outlet.name}"


class Table(models.Model):
    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name="tables"
    )

    number = models.CharField(max_length=20)
    capacity = models.PositiveIntegerField(default=4)
    is_occupied = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Table {self.number} - {self.outlet.name}"

