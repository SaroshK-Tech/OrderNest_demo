from django.db import models
from django.utils import timezone
from apps.outlets.models import Outlet
from apps.accounts.models import User

class Ingredient(models.Model):

    UNIT_CHOICES = (
        ('g', 'Grams'),
        ('kg', 'Kilograms'),
        ('pcs', 'Pieces'),
        ('ml', 'Milliliters'),
    )

    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name='ingredients'
    )

    name = models.CharField(max_length=255)
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES)

    low_stock_alert = models.FloatField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('outlet', 'name')

    def __str__(self):
        return f"{self.name} ({self.outlet.name})"


class InventoryStock(models.Model):

    ingredient = models.OneToOneField(
        Ingredient,
        on_delete=models.CASCADE,
        related_name='stock'
    )

    quantity = models.FloatField(default=0)

    updated_at = models.DateTimeField(auto_now=True)


from apps.menu.models import MenuItem


class RecipeItem(models.Model):
    """
    Defines how much ingredient is used per menu item
    """

    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.CASCADE,
        related_name="recipe_items"
    )

    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.CASCADE
    )

    quantity_required = models.DecimalField(
        max_digits=10,
        decimal_places=3
    )

    class Meta:
        unique_together = ("menu_item", "ingredient")

    def __str__(self):
        return f"{self.menu_item} → {self.ingredient}"


class InventoryTransaction(models.Model):

    TRANSACTION_TYPES = (
        ('IN', 'Stock In'),
        ('OUT', 'Stock Out'),
        ('WASTE', 'Wastage'),
        ('ADJUST', 'Manual Adjustment'),
    )

    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE)
    outlet = models.ForeignKey('outlets.Outlet', on_delete=models.CASCADE)

    quantity = models.FloatField()
    transaction_type = models.CharField(max_length=10, choices=TRANSACTION_TYPES)

    reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Order / Ticket / Reason"
    )

    performed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

