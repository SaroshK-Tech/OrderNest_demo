from django.db import models
from apps.outlets.models import Outlet

class MenuCategory(models.Model):

    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name='menu_categories'
    )

    cat_img = models.TextField(
        blank=True, null=True,
        help_text="Base64 encoded image string"
    )

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('outlet', 'name')
        ordering = ['display_order', 'name']

    def __str__(self):
        return f"{self.name} ({self.outlet.name})"


class MenuItem(models.Model):

    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name='menu_items'
    )

    category = models.ForeignKey(
        MenuCategory,
        on_delete=models.SET_NULL,
        null=True,
        related_name='items'
    )
    pro_img = models.TextField(
        blank=True, null=True,
        help_text="Base64 encoded image string"
    )

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    price = models.DecimalField(max_digits=10, decimal_places=2)

    is_available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    preparation_time = models.PositiveIntegerField(
        default=0,
        help_text="Estimated time in minutes"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('outlet', 'name')

    def __str__(self):
        return f"{self.name} - {self.outlet.name}"


class MenuItemRecipe(models.Model):

    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.CASCADE,
        related_name='recipe'
    )

    ingredient = models.ForeignKey(
        'inventory.Ingredient',
        on_delete=models.CASCADE
    )

    quantity_required = models.FloatField(
        help_text="Quantity per 1 item (base unit)"
    )

    class Meta:
        unique_together = ('menu_item', 'ingredient')

    def __str__(self):
        return f"{self.menu_item.name} → {self.ingredient.name}"


class MenuItemVariant(models.Model):

    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.CASCADE,
        related_name='variants'
    )

    name = models.CharField(max_length=100)
    price_modifier = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="+ / - price difference"
    )

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.menu_item.name} - {self.name}"
