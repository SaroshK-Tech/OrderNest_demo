from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
import json

from apps.accounts.utils import get_accessible_outlets
from apps.orders.models import Order, OrderItem, OrderType, OrderStatus
from apps.menu.models import MenuCategory, MenuItem
from apps.outlets.models import Outlet, Table


@login_required
def pos_entry(request):
    user = request.user

    # Single fixed outlet
    if hasattr(user, "outlet") and user.outlet:
        return redirect("POS:dinein", outlet_id=user.outlet.id)

    # Multiple outlets
    outlets = get_accessible_outlets(user)
    if outlets.count() == 1:
        return redirect("POS:dinein", outlet_id=outlets.first().id)

    # Select outlet
    return render(request, "POS/select_outlet.html", {"outlets": outlets})

@login_required
def pos_screen(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)

    # mode from URL
    mode = request.path.split("/")[-2].upper()  # DINEIN / TAKEAWAY / DELIVERY
    if mode == "DINEIN":
        order_type = "DINE_IN"
    else:
        order_type = mode

    categories = MenuCategory.objects.filter(outlet=outlet, is_active=True)
    products = MenuItem.objects.filter(outlet=outlet, is_active=True)

    context = {
        "outlet": outlet,
        "categories": categories,
        "products": products,
        "mode": order_type,
    }

    # ---- MIDDLE COLUMN DATA ----
    if order_type == "DINE_IN":
        tables = []
        for t in Table.objects.filter(outlet=outlet, is_active=True):
            active_order = Order.objects.filter(
                table=t,
                status__in=["DRAFT", "PREPARING"]
            ).first()

            tables.append({
                "id": t.id,
                "number": t.number,
                "order_id": active_order.id if active_order else None,
                "occupied": bool(active_order),
            })

        context["tables"] = tables

    else:
        orders = Order.objects.filter(
            outlet=outlet,
            order_type=order_type,
            status__in=["DRAFT", "PREPARING"]
        )
        context["orders"] = orders

    return render(request, "POS/pos.html", context)


@login_required
@require_POST
def start_order(request):
    data = json.loads(request.body)

    outlet_id = data.get("outlet_id")
    order_type = data.get("order_type")
    table_id = data.get("table_id")

    outlet = get_object_or_404(Outlet, id=outlet_id)

    order = Order.objects.create(
        outlet=outlet,
        order_type=order_type,
        status=OrderStatus.DRAFT,
        created_by=request.user
    )

    if order_type == OrderType.DINE_IN and table_id:
        table = get_object_or_404(Table, id=table_id, outlet=outlet)
        order.table = table
        order.save(update_fields=["table"])

    return JsonResponse({
        "success": True,
        "order_id": order.id
    })

@login_required
@require_POST
def complete_order(request):
    data = json.loads(request.body)

    order_id = data.get("order_id")
    items = data.get("items", {})
    order_type = data.get("order_type")
    table_id = data.get("table_id")

    if not order_id:
        return JsonResponse({"error": "Order ID missing"}, status=400)

    order = get_object_or_404(Order, id=order_id)

    # Clear previous items
    order.items.all().delete()

    for product_id, item in items.items():
        OrderItem.objects.create(
            order=order,
            product_id=product_id,
            qty=item["qty"],
            notes=item.get("note", "")
        )

    # Close order
    order.status = OrderStatus.COMPLETED
    order.save(update_fields=["status"])

    return JsonResponse({
        "success": True,
        "order_id": order.id
    })

def get_product(request, pk):
    try:
        product = MenuItem.objects.get(pk=pk)
        return JsonResponse({
            "id": product.id,
            "name": product.name,
            "price": product.price,
        })
    except MenuItem.DoesNotExist:
        return JsonResponse({"error": "Product not found"}, status=404)