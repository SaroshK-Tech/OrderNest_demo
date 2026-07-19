from django.db import transaction
from apps.inventory.models import InventoryStock, InventoryTransaction


@transaction.atomic
def deduct_stock_for_ticket(order_item, outlet, ticket_qty, performed_by=None):
    """
    Deduct stock for a given order item and ticket quantity.
    Returns a list of warnings if deduction failed for some ingredients.
    """
    menu_item = order_item.product
    warnings = []

    recipes = menu_item.recipe.select_related("ingredient")

    if not recipes.exists():
        warnings.append(f"No recipe defined for {menu_item.name}")
        return warnings

    for recipe in recipes:
        required_qty = float(recipe.quantity_required) * ticket_qty

        stock = InventoryStock.objects.select_for_update().filter(
            ingredient=recipe.ingredient
        ).first()

        if not stock:
            warnings.append(f"No stock record for {recipe.ingredient.name}")
            continue

        if stock.quantity < required_qty:
            warnings.append(f"Insufficient stock for {recipe.ingredient.name}")
            continue

        # Deduct stock
        stock.quantity -= required_qty
        stock.save(update_fields=["quantity"])

        # Log transaction
        InventoryTransaction.objects.create(
            ingredient=recipe.ingredient,
            outlet=outlet,
            quantity=required_qty,
            transaction_type="OUT",
            reference=f"Order #{order_item.order.id}",
            performed_by=performed_by
        )

    return warnings

from django.db import transaction
from apps.inventory.models import InventoryStock, InventoryTransaction

def check_stock_for_ticket(order_item, ticket_qty):
    """
    Check if there's enough stock for this order_item.
    Returns a list of errors (empty if ok).
    """
    menu_item = order_item.product
    errors = []

    recipes = menu_item.recipe.select_related("ingredient")

    if not recipes.exists():
        errors.append(f"No recipe defined for {menu_item.name}")
        return errors

    for recipe in recipes:
        required_qty = float(recipe.quantity_required) * ticket_qty
        stock = InventoryStock.objects.filter(ingredient=recipe.ingredient).first()
        if not stock:
            errors.append(f"No stock record for {recipe.ingredient.name}")
        elif stock.quantity < required_qty:
            errors.append(
                f"Insufficient stock for {recipe.ingredient.name} "
                f"(needed {required_qty}, available {stock.quantity})"
            )
    return errors


from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

def broadcast_ingredient_stock(ingredient):
    channel_layer = get_channel_layer()
    stock_qty = ingredient.stock.quantity if hasattr(ingredient, "stock") else 0

    async_to_sync(channel_layer.group_send)(
        f"pos_{ingredient.outlet.id}",
        {
            "type": "pos.update",
            "category": "ingredient_stock",
            "ingredient_id": ingredient.id,
            "quantity": stock_qty,
            "low_stock_alert": ingredient.low_stock_alert,
        }
    )
