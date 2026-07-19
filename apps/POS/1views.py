import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.template.loader import render_to_string

from apps.accounts.utils import get_accessible_outlets
from apps.kitchen.models import KitchenTicketItem
from apps.orders.models import OrderStatus, OrderType, Order, OrderItem
from apps.outlets.models import Outlet, Table
from apps.menu.models import MenuCategory, MenuItem


@login_required
def pos_entry(request):
    user = request.user

    # Single fixed outlet
    if hasattr(user, "outlet") and user.outlet:
        return redirect("POS:pos_dashboard", outlet_id=user.outlet.id)

    # Multiple outlets
    outlets = get_accessible_outlets(user)
    if outlets.count() == 1:
        return redirect("POS:pos_dashboard", outlet_id=outlets.first().id)

    # Select outlet
    return render(request, "POS/select_outlet.html", {"outlets": outlets})


@login_required
def pos_dashboard(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)
    user = request.user

    categories = MenuCategory.objects.filter(outlet=outlet, is_active=True)
    products = MenuItem.objects.filter(outlet=outlet, is_active=True).select_related("category")
    
    # Tables with occupation status
    tables = []
    for t in Table.objects.filter(outlet=outlet, is_active=True):
        is_occupied = Order.objects.filter(
            table=t,
            status__in=['OPEN', 'HOLD', 'PREPARING'],
            order_type='DINE_IN'
        ).exists()
        tables.append({
            "id": t.id,
            "number": t.number,
            "is_occupied": is_occupied
        })

    # Active orders for takeaway/delivery
    active_orders_qs = Order.objects.filter(
        outlet=outlet,
        order_type__in=[OrderType.TAKEAWAY, OrderType.DELIVERY],
        status__in=['OPEN', 'HOLD', 'PREPARING']
    )
    active_orders = []
    for o in active_orders_qs:
        active_orders.append({
            "id": o.id,
            "order_type": o.order_type,
            "table_id": o.table.id if o.table else None
        })

    return render(request, "POS/pos.html", {
        "outlet": outlet,
        "categories": categories,
        "products": products,
        "tables": tables,
        "active_orders": active_orders
    })



 
@login_required
def get_product(request, pk):
    item = get_object_or_404(MenuItem, pk=pk, is_active=True)
    return JsonResponse({
        "id": item.id,
        "name": item.name,
        "price": float(item.price)
    })



@login_required
def get_order_items(request, order_id):
    """
    Returns JSON for resuming an active order (items, qty, notes, table if dine-in)
    """
    order = get_object_or_404(Order, id=order_id, outlet=request.user.outlet)

    items = {}
    for oi in order.items.all():
        items[oi.menu_item.id] = {
            "name": oi.menu_item.name,
            "price": float(oi.price),
            "qty": oi.quantity,
            "note": oi.note or ""
        }

    return JsonResponse({
        "order_id": order.id,
        "order_type": order.order_type,
        "table_id": order.table_id,
        "items": items
    })

@login_required
@require_POST
def complete_order(request):
    try:
        data = json.loads(request.body)
        order_id = data.get("order_id")
        items_data = data.get("items")
        order_type = data.get("order_type")
        table_id = data.get("table_id")
        
        if not order_id or not items_data:
            return JsonResponse({"success": False, "error": "Missing order_id or items"}, status=400)
        
        order = get_object_or_404(Order, id=order_id)
        
        # Assign table if DINE-IN
        if order_type == "DINE_IN" and table_id:
            table = get_object_or_404(Table, id=table_id)
            table.is_occupied = False  # free table after order completes
            table.save(update_fields=['is_occupied'])
            order.table = table

        # Clear old items
        order.items.all().delete()

        # Save new items
        for pid, item in items_data.items():
            menu_item = get_object_or_404(MenuItem, id=int(pid))
            OrderItem.objects.create(
                order=order,
                product=menu_item,
                qty=item['qty'],
                notes=item.get('note', '')
            )
        
        # Mark order as completed
        order.status = OrderStatus.COMPLETED
        order.save(update_fields=['status', 'table'])
        
        return JsonResponse({"success": True, "order_id": order.id})

    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)
