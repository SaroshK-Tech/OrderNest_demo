# apps/inventory/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from apps.accounts.utils import get_accessible_outlets
from .models import Ingredient, InventoryStock, InventoryTransaction
from apps.outlets.models import Outlet
from apps.accounts.decorators import allowed_roles
from django.contrib import messages

from apps.inventory.services import broadcast_ingredient_stock





# ================= Ingredients =================
@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN', 'MANAGER'])
def ingredient_list(request):
    user = request.user
    outlet = request.user.outlets

    if user.role == 'SUPER_ADMIN':
        ingredients = Ingredient.objects.all()

    elif user.role == 'OWNER':
        ingredients = Ingredient.objects.filter(
            outlet__restaurant=user.restaurant
        )

    elif user.role in ['ADMIN', 'MANAGER']:
        ingredients = Ingredient.objects.filter(
            outlet=user.outlets
        )

    else:
        raise PermissionDenied("You are not allowed to access inventory")

    return render(
        request,
        'inventory/ingredient_list.html',
        {'ingredients': ingredients,'outlet':outlet}
    )

@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN'])
def ingredient_create(request, pk=None):
    allowed_outlets = get_accessible_outlets(request.user)
    ingredient = None
    if pk:
        ingredient = get_object_or_404(Ingredient, pk=pk)

    # Determine which outlets this user can assign ingredient to
    user = request.user
    if user.role == 'SUPER_ADMIN':
        outlets = Outlet.objects.all()
    elif user.role == 'OWNER':
        outlets = Outlet.objects.filter(restaurant=user.restaurant)
    elif user.role in ['ADMIN', 'MANAGER']:
        outlets = Outlet.objects.filter(id=user.outlets.id)
    else:
        outlets = Outlet.objects.none()

    if request.method == "POST":
        outlet_id = request.POST.get("outlet")
        outlet = Outlet.objects.get(id=outlet_id)
        name = request.POST.get("name")
        unit = request.POST.get("unit")
        low_stock_alert = float(request.POST.get("low_stock_alert") or 0)

        if ingredient:
            ingredient.outlet = outlet
            ingredient.name = name
            ingredient.unit = unit
            ingredient.low_stock_alert = low_stock_alert
            ingredient.save()
        else:
            ingredient = Ingredient.objects.create(
                outlet=outlet,
                name=name,
                unit=unit,
                low_stock_alert=low_stock_alert
            )
            broadcast_ingredient_stock(ingredient)
        return redirect("inventory:ingredient_list")

    return render(request, "inventory/ingredient_form.html", {
        "ingredient": ingredient,
        "outlets": outlets,
        "UNIT_CHOICES": Ingredient.UNIT_CHOICES,
    })

@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN'])
def ingredient_edit(request, pk):
    ingredient = get_object_or_404(Ingredient, pk=pk)
    # Get outlets accessible by the current user
    allowed_outlets = get_accessible_outlets(request.user)

    if request.method == "POST":
        ingredient.name = request.POST.get("name")
        ingredient.unit = request.POST.get("unit")
        ingredient.low_stock_alert = float(request.POST.get("low_stock_alert", 0))

        # Update outlet if superadmin or owner
        if request.user.role in ['SUPER_ADMIN', 'OWNER']:
            outlet_id = request.POST.get("outlet")
            if outlet_id:
                ingredient.outlet = allowed_outlets.filter(id=outlet_id).first() or ingredient.outlet

        ingredient.save()
        broadcast_ingredient_stock(ingredient)
        messages.success(request, f"Ingredient '{ingredient.name}' updated successfully!")
        return redirect('inventory:ingredient_list')
    
    return render(request, 'inventory/ingredient_form.html', {
        'ingredient': ingredient,
        'outlets': allowed_outlets,        # for dropdown
        'Ingredient': Ingredient,           # for UNIT_CHOICES in template
        "UNIT_CHOICES": Ingredient.UNIT_CHOICES,
    })

# ================= Inventory Transactions =================
@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN', 'MANAGER'])
def transaction_create(request):
    allowed_outlets = get_accessible_outlets(request.user)
    if request.method == "POST":
        ingredient_id = request.POST.get("ingredient")
        quantity = float(request.POST.get("quantity", 0))
        transaction_type = request.POST.get("transaction_type")
        reference = request.POST.get("reference", "")
        ingredient = get_object_or_404(Ingredient, id=ingredient_id)
        outlet = ingredient.outlet
        
        transaction = InventoryTransaction.objects.create(
            ingredient=ingredient,
            quantity=quantity,
            transaction_type=transaction_type,
            reference=reference,
            performed_by=request.user,
            outlet=outlet
        )

        # Update stock
        stock = InventoryStock.objects.get(ingredient=ingredient)
        if transaction_type in ['IN', 'ADJUST']:
            stock.quantity += quantity
        else:  # OUT or WASTE
            stock.quantity -= quantity
        stock.save()
        broadcast_ingredient_stock(ingredient)

        messages.success(request, f"{transaction_type} transaction recorded successfully!")
        return redirect('inventory:transaction_list')

    outlet = request.user.outlets if request.user.role == 'ADMIN' else None
    ingredients = Ingredient.objects.filter(outlet=outlet) if outlet else Ingredient.objects.all()
    return render(request, 'inventory/ingredient_form.html', {
        'ingredient': ingredient,
        'outlets': allowed_outlets,        # for dropdown
        'Ingredient': Ingredient           # for UNIT_CHOICES in template
    })

@property
def is_low(self):
    return self.quantity <= self.ingredient.low_stock_alert

@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN', 'MANAGER'])
def transaction_list(request):
    user = request.user

    qs = InventoryTransaction.objects.select_related(
        "ingredient", "outlet", "performed_by"
    ).order_by("-created_at")

    # 🔐 Scope filtering
    if user.role == "OWNER":
        qs = qs.filter(outlet__restaurant=user.restaurant)
    elif user.role in ["ADMIN", "MANAGER"]:
        qs = qs.filter(outlet=user.outlets)

    # 🔍 Filters
    if request.GET.get("outlet"):
        qs = qs.filter(outlet_id=request.GET["outlet"])

    if request.GET.get("type"):
        qs = qs.filter(transaction_type=request.GET["type"])

    outlets = Outlet.objects.filter(restaurant=user.restaurant)

    return render(request, "inventory/transaction_list.html", {
        "transactions": qs,
        "outlets": outlets,
        "types": InventoryTransaction.TRANSACTION_TYPES
    })


@login_required
def stock_update(request, ingredient_id):
    ingredient = get_object_or_404(Ingredient, id=ingredient_id)
    stock, created = InventoryStock.objects.get_or_create(ingredient=ingredient)

    if request.method == "POST":
        quantity = float(request.POST.get("quantity") or 0)
        transaction_type = request.POST.get("transaction_type")
        reference = request.POST.get("reference", "")

        # Update stock
        if transaction_type == "IN":
            stock.quantity += quantity
        elif transaction_type in ["OUT", "WASTE"]:
            stock.quantity -= quantity
        elif transaction_type == "ADJUST":
            stock.quantity = quantity
        stock.save()
        broadcast_ingredient_stock(ingredient)

        # Log transaction
        InventoryTransaction.objects.create(
            ingredient=ingredient,
            outlet=ingredient.outlet,
            quantity=quantity,
            transaction_type=transaction_type,
            reference=reference,
            performed_by=request.user
        )

        return redirect("inventory:ingredient_list")

    return render(request, "inventory/stock_form.html", {
        "ingredient": ingredient,
        "stock": stock,
        "TRANSACTION_TYPES": InventoryTransaction.TRANSACTION_TYPES,
    })

@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN'])
def add_stock(request, ingredient_id):
    ingredient = get_object_or_404(Ingredient, id=ingredient_id)

    if request.method == "POST":
        transaction_type = request.POST.get("transaction_type")
        quantity = float(request.POST.get("quantity"))
        reference = request.POST.get("reference", "")

        # Update stock
        stock, created = InventoryStock.objects.get_or_create(ingredient=ingredient)

        if transaction_type == "IN":
            stock.quantity += quantity
        elif transaction_type in ["OUT", "WASTE"]:
            stock.quantity -= quantity
        elif transaction_type == "ADJUST":
            # In adjustment, quantity can be negative or positive
            stock.quantity = quantity
        stock.save()
        broadcast_ingredient_stock(ingredient)

        # Log transaction
        InventoryTransaction.objects.create(
            ingredient=ingredient,
            outlet=ingredient.outlet,
            quantity=quantity,
            transaction_type=transaction_type,
            reference=reference,
            performed_by=request.user
        )

        messages.success(request, f"{transaction_type} of {quantity} {ingredient.unit} recorded for {ingredient.name}.")
        return redirect("inventory:transaction_list")

    return render(request, "inventory/add_stock.html", {"ingredient": ingredient})

@login_required
@allowed_roles(['SUPER_ADMIN', 'OWNER', 'ADMIN'])
def inventory_transaction(request, ingredient_id=None):
    """
    Handles all stock operations: IN, OUT, WASTE, ADJUST
    If ingredient_id is None, list all transactions
    """
    if ingredient_id:
        ingredient = get_object_or_404(Ingredient, pk=ingredient_id)
    else:
        ingredient = None

    if request.method == "POST" and ingredient:
        quantity = float(request.POST.get("quantity", 0))
        transaction_type = request.POST.get("transaction_type")
        reference = request.POST.get("reference", "")

        if quantity <= 0:
            messages.error(request, "Quantity must be greater than 0")
            return redirect('inventory:inventory_transaction', ingredient_id=ingredient.id)

        # For OUT / WASTE / ADJUST check if stock available
        stock, _ = InventoryStock.objects.get_or_create(ingredient=ingredient)
        if transaction_type in ['OUT', 'WASTE'] and quantity > stock.quantity:
            messages.error(request, f"Cannot {transaction_type}. Stock available: {stock.quantity}")
            return redirect('inventory:inventory_transaction', ingredient_id=ingredient.id)

        # Create transaction
        txn = InventoryTransaction.objects.create(
            ingredient=ingredient,
            outlet=ingredient.outlet,
            quantity=quantity,
            transaction_type=transaction_type,
            reference=reference,
            performed_by=request.user
        )

        # Update stock
        if transaction_type == 'IN' or transaction_type == 'ADJUST':
            stock.quantity += quantity
        else:  # OUT or WASTE
            stock.quantity -= quantity
        stock.save()

        messages.success(request, f"{transaction_type} of {quantity} {ingredient.unit} for {ingredient.name} done successfully")
        return redirect('inventory:transaction_list')

    # List transactions if no ingredient_id or after POST
    transactions = InventoryTransaction.objects.select_related('ingredient', 'performed_by', 'outlet').order_by('-created_at')
    ingredients = Ingredient.objects.all()

    return render(request, 'inventory/transaction_list.html', {
        'transactions': transactions,
        'ingredients': ingredients,
        'ingredient': ingredient,
        'transaction_types': InventoryTransaction.TRANSACTION_TYPES
    })