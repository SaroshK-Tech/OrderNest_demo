import json

from django.db import transaction
from django.db.models import F
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.template.loader import render_to_string

from apps.accounts.utils import get_accessible_outlets
from apps.kitchen.models import KitchenTicket, KitchenTicketItem
from apps.orders.models import OrderStatus, OrderType, Order, OrderItem
from apps.outlets.models import Outlet, Table
from apps.menu.models import MenuCategory, MenuItem


@login_required
def pos_entry(request):
    outlet = request.user.outlets
    if outlet:
        return redirect("POS:POS", outlet.id)
    else:
        outlets = Outlet.objects.all()
    return render(request,"POS/select_outlet.html",{'outlets':outlets})

def POS(request,outlet_id):
    categories = MenuCategory.objects.filter(outlet__id=outlet_id)
    products = MenuItem.objects.filter(outlet__id=outlet_id)
    tables_Available = Table.objects.filter(outlet__id=outlet_id).filter(is_occupied=False).filter(is_active=True)
    tables_NotAvailable = Table.objects.filter(outlet__id=outlet_id).filter(is_occupied=True).filter(is_active=True)
    return render(
        request,
        "POS/POS.html",
        {
            'categories':categories,
            'products':products,
            'tablesAvailable':tables_Available,
            'tablesNotAvailable':tables_NotAvailable,
            })

def dineIn(request,table_id):
    table = Table.objects.get(id=table_id)
    order_all = Order.objects.filter(table=table).order_by('-created_at').first()
    if order_all and order_all.table.is_occupied:
        return redirect("POS:dineINOrder",order_all.id)
    # if not order_all:
    #     return redirect("POS:dineINOrder",order_all.id)
    order = Order.objects.create(
        order_type="DINE_IN",
        outlet=table.outlet,
        table=table,
        created_by=request.user

    )
    table.is_occupied=True
    table.save()
    return redirect("POS:dineINOrder",order.id)
    # return HttpResponse("Checking")

def dineInOrder(request,order_id):
    order = Order.objects.get(id=order_id)
    orderItems = OrderItem.objects.filter(order=order)
    orderItemsData = [
    {
        "id": item.product.id,
        "name": item.product.name,
        "price": float(item.product.price),
        "qty": item.qty,
        "note": item.notes or ""
    }
    for item in orderItems
]
    outlet = order.outlet
    categories = MenuCategory.objects.filter(outlet=outlet)
    print(f"JSON = {orderItemsData}")
    products = MenuItem.objects.filter(outlet=outlet)
    tables_Available = Table.objects.filter(outlet=outlet).filter(is_occupied=False).filter(is_active=True)
    tables_NotAvailable = Table.objects.filter(outlet=outlet).filter(is_occupied=True).filter(is_active=True)
    return render(request, "POS/POS.html", {
        "categories": categories,
        "products": products,
        "tablesAvailable": tables_Available,
        "tablesNotAvailable": tables_NotAvailable,
        "order": order,  # might be None
        "outlet": order.outlet if order else outlet,
        "orderItems": json.dumps(orderItemsData) if order else None,
    })


def generate_kitchen_ticket(order):
    items = OrderItem.objects.filter(order=order)

    ticket_items = []

    for item in items:
        pending = item.qty - item.sent_to_kitchen_qty
        if pending > 0:
            ticket_items.append((item, pending))

    if not ticket_items:
        return None  # nothing new to send

    ticket = KitchenTicket.objects.create(
        order=order,
        outlet=order.outlet
    )

    for item, qty in ticket_items:
        KitchenTicketItem.objects.create(
            ticket=ticket,
            menu_item=item.product,  # ✅ corrected
            quantity=qty,            # ✅ corrected
            notes=item.notes or ""   # optional
        )

        # update sent quantity
        item.sent_to_kitchen_qty = F("sent_to_kitchen_qty") + qty
        item.save(update_fields=["sent_to_kitchen_qty"])

    order.status = OrderStatus.PREPARING
    order.save(update_fields=["status"])

    return ticket


@transaction.atomic
def process_order_action(*, order, cart, action):
    """
    action: HOLD | TICKET | COMPLETE
    """

    # 🔹 1. Sync cart → OrderItems
    existing_items = {
        item.product_id: item
        for item in OrderItem.objects.select_for_update().filter(order=order)
    }

    for product_id_str, item in cart.items():
        product_id = int(product_id_str)
        qty = item.get("qty", 0)
        notes = item.get("note", "")

        if product_id in existing_items:
            oi = existing_items[product_id]
            oi.qty = qty
            oi.notes = notes
            oi.save(update_fields=["qty", "notes"])
        else:
            OrderItem.objects.create(
                order=order,
                product_id=product_id,
                qty=qty,
                notes=notes
            )

    # 🔹 2. Generate tickets if needed
    if action in ["TICKET", "COMPLETE"]:
        generate_kitchen_ticket(order)

    # 🔹 3. Complete order
    if action == "COMPLETE":
        unsent = OrderItem.objects.filter(
            order=order,
            qty__gt=F("sent_to_kitchen_qty")
        )
        if unsent.exists():
            raise Exception("Some items are not sent to kitchen")

        order.status = OrderStatus.COMPLETED
        order.is_locked = True
         # Release table if it exists
        if order.table:
            order.table.is_occupied = False
            order.table.save(update_fields=["is_occupied"])
        order.save(update_fields=["status", "is_locked"])



@require_POST
def complete_order_view(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    try:
        complete_order(order)
    except Exception as e:
        return JsonResponse({
            "success": False,
            "error": str(e)
        }, status=400)

    return JsonResponse({
        "success": True,
        "order_id": order.id
    })

@csrf_exempt
def order_action_view(request):
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "Invalid request"})

    data = json.loads(request.body)
    order_id = data.get("order_id")
    cart = data.get("cart", {})
    action = data.get("action")  # HOLD | TICKET | COMPLETE

    order = Order.objects.get(id=order_id)

    try:
        process_order_action(order=order, cart=cart, action=action)
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)})

    # Redirect if order completed
    if action == "COMPLETE":
        return JsonResponse({"success": True, "redirect": reverse("POS:pos_entry")})

    return JsonResponse({"success": True})


@csrf_exempt
@require_POST
def order_action(request):
    data = json.loads(request.body)

    order_id = data.get("order_id")
    cart = data.get("cart", {})
    action = data.get("action")  # HOLD | TICKET | COMPLETE

    order = get_object_or_404(Order, id=order_id)

    try:
        process_order_action(
            order=order,
            cart=cart,
            action=action
        )
    except Exception as e:
        return JsonResponse({
            "success": False,
            "error": str(e)
        }, status=400)

    return JsonResponse({"success": True})

@csrf_exempt
@require_POST
def order_action(request):
    """
    Handles HOLD, TICKET, COMPLETE actions for a given order.
    """
    data = json.loads(request.body)

    order_id = data.get("order_id")
    cart = data.get("cart", {})
    action = data.get("action")  # HOLD | TICKET | COMPLETE

    order = get_object_or_404(Order.objects.select_for_update(), id=order_id)

    # 1️⃣ Sync cart → OrderItems
    existing_items = {item.product_id: item for item in OrderItem.objects.filter(order=order)}

    for product_id_str, item in cart.items():
        product_id = int(product_id_str)
        qty = item.get("qty", 0)
        notes = item.get("note", "")

        if product_id in existing_items:
            oi = existing_items[product_id]
            oi.qty = qty
            oi.notes = notes
            oi.save(update_fields=["qty", "notes"])
        else:
            OrderItem.objects.create(
                order=order,
                product_id=product_id,
                qty=qty,
                notes=notes
            )

    # 2️⃣ Generate tickets if action requires
    if action in ["TICKET", "COMPLETE"]:
        generate_kitchen_ticket(order)

    # 3️⃣ Complete order if needed
    if action == "COMPLETE":
        unsent = OrderItem.objects.filter(order=order, qty__gt=F("sent_to_kitchen_qty"))
        if unsent.exists():
            return JsonResponse({
                "success": False,
                "error": "Some items are not sent to kitchen"
            })

        order.status = OrderStatus.COMPLETED
        order.is_locked = True

        # Release table
        if order.table:
            order.table.is_occupied = False
            order.table.save(update_fields=["is_occupied"])

        order.save(update_fields=["status", "is_locked"])

        return JsonResponse({"success": True, "redirect": reverse("POS:pos_entry")})

    # 4️⃣ For HOLD or TICKET actions
    return JsonResponse({"success": True})


#TakeAway Logics
@login_required
def takeaway_entry(request, outlet_id):
    """
    Entry point for Takeaway orders — creates a new open order
    """
    outlet = get_object_or_404(Outlet, id=outlet_id)

    # Check if there is an existing open Takeaway order for this user
    order = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING],
        created_by=request.user
    ).order_by("-created_at").first()

    if not order:
        order = Order.objects.create(
            outlet=outlet,
            order_type=OrderType.TAKEAWAY,
            created_by=request.user
        )

    return redirect("POS:takeaway_order", order.id)


@login_required
def takeaway_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    outlet = order.outlet

    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)
    order_items = OrderItem.objects.filter(order=order)

    order_items_data = [
        {
            "id": item.product.id,
            "name": item.product.name,
            "price": float(item.product.price),
            "qty": item.qty,
            "note": item.notes or ""
        }
        for item in order_items
    ]

    # Active orders: all TAKEAWAY orders for this outlet that are not completed
    active_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    return render(
        request,
        "POS/POS.html",
        {
            "categories": categories,
            "products": products,
            "order": order,
            "orderItems": json.dumps(order_items_data),
            "active_orders": active_orders,
            "order_type": OrderType.TAKEAWAY,
        }
    )



#delivery logics

@login_required
def delivery_entry(request, outlet_id):
    """
    Entry point for Delivery orders — creates a new open order
    """
    outlet = get_object_or_404(Outlet, id=outlet_id)

    # Check if there is an existing open Delivery order for this user
    order = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING],
        created_by=request.user
    ).order_by("-created_at").first()

    if not order:
        order = Order.objects.create(
            outlet=outlet,
            order_type=OrderType.DELIVERY,
            created_by=request.user
        )

    return redirect("POS:delivery_order", order.id)


@login_required
def delivery_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    outlet = order.outlet

    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)
    order_items = OrderItem.objects.filter(order=order)

    order_items_data = [
        {
            "id": item.product.id,
            "name": item.product.name,
            "price": float(item.product.price),
            "qty": item.qty,
            "note": item.notes or ""
        }
        for item in order_items
    ]

    # Active orders: all DELIVERY orders for this outlet that are not completed
    active_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    return render(
        request,
        "POS/POS.html",
        {
            "categories": categories,
            "products": products,
            "order": order,
            "orderItems": json.dumps(order_items_data),
            "active_orders": active_orders,
            "order_type": OrderType.DELIVERY,
        }
    )