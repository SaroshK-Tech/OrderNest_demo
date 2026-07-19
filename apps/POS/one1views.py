import json
from django.db.models import F
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.inventory.models import InventoryStock, InventoryTransaction
from apps.kitchen.models import KitchenTicket, KitchenTicketItem
from apps.orders.models import Order, OrderItem, OrderStatus, OrderType
from apps.outlets.models import Outlet, Table
from apps.menu.models import MenuCategory, MenuItem
from apps.realtime.utils import send_order_list_update, send_table_update, send_order_update, send_inventory_update
from django.db import transaction
from django.core.exceptions import ValidationError
from apps.inventory.services import check_stock_for_ticket, deduct_stock_for_ticket





# =========================
# POS ENTRY
# =========================
@login_required
def pos_entry(request):
    outlet = request.user.outlets
    if outlet:
        return redirect("POS:POS", outlet.id)
    else:
        outlets = Outlet.objects.all()
        return render(request, "POS/select_outlet.html", {"outlets": outlets})


# =========================
# POS MAIN VIEW
# =========================
@login_required
def POS(request, outlet_id, tab="dinein"):
    outlet = get_object_or_404(Outlet, id=outlet_id)

    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)

    # Dine-In tables
    tables_available = Table.objects.filter(outlet=outlet, is_occupied=False, is_active=True)
    tables_not_available = Table.objects.filter(outlet=outlet, is_occupied=True, is_active=True)

    # Active takeaway/delivery orders
    active_takeaway_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    active_delivery_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    # Open order if provided
    order = None
    order_items_data = None
    order_id = request.GET.get("order_id")
    if order_id:
        order = get_object_or_404(Order, id=order_id)
        order_items = OrderItem.objects.filter(order=order)
        order_items_data = json.dumps([
            {
                "id": item.product.id,
                "name": item.product.name,
                "price": float(item.product.price),
                "qty": item.qty,
                "note": item.notes or ""
            } for item in order_items
        ])

    context = {
        "outlet": outlet,
        "categories": categories,
        "products": products,
        "tablesAvailable": tables_available,
        "tablesNotAvailable": tables_not_available,
        "active_takeaway_orders": active_takeaway_orders,
        "active_delivery_orders": active_delivery_orders,
        "active_tab": tab,
        "order": order,
        "orderItems": order_items_data,
    }
    return render(request, "POS/POS.html", context)


# =========================
# DINE-IN
# =========================
@login_required
def dinein_table(request, table_id):
    """
    Click on table: if occupied, open latest order.
    If available, create new order and mark table occupied.
    """
    table = get_object_or_404(Table, id=table_id)

    if not table.outlet:
        return render(request, "POS/error.html", {"message": f"Table {table.id} has no outlet assigned."})

    latest_order = Order.objects.filter(table=table).order_by("-created_at").first()

    if latest_order and table.is_occupied:
        url = reverse("POS:open_order", args=[latest_order.id])
        return redirect(url)

    # Create new order
    order = Order.objects.create(
        table=table,
        outlet=table.outlet,
        order_type=OrderType.DINE_IN,
        created_by=request.user,
        status=OrderStatus.DRAFT,
    )
    table.is_occupied = True
    table.save(update_fields=["is_occupied"])
    send_table_update(table)
    outlet = Outlet.objects.get(id=table.outlet.id)
    broadcast_active_orders(outlet)

    # Redirect to POS with Dine-In tab active
    pos_url = reverse("POS:POS", args=[table.outlet.id, "dinein"])
    return redirect(f"{pos_url}?order_id={order.id}")


# =========================
# TAKEAWAY
# =========================
@login_required
def takeaway_entry(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)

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
            created_by=request.user,
            status=OrderStatus.DRAFT,
        )

    pos_url = reverse("POS:POS", args=[outlet.id, "takeaway"])
    send_order_list_update(outlet)
    broadcast_active_orders(outlet)  # <-- needed
    return redirect(f"{pos_url}?order_id={order.id}")


@login_required
def create_takeaway_order(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)
    order = Order.objects.create(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        created_by=request.user,
        status=OrderStatus.DRAFT,
    )

    pos_url = reverse("POS:POS", args=[outlet.id, "takeaway"])
    send_order_list_update(outlet)
    broadcast_active_orders(outlet)
    return redirect(f"{pos_url}?order_id={order.id}")

# =========================
# DELIVERY
# =========================
@login_required
def delivery_entry(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)

    order = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING],
        created_by=request.user
    ).order_by("-created_at").first()

    if not order:
        # If new delivery, you can trigger a modal/form for customer info
        order = Order.objects.create(
            outlet=outlet,
            order_type=OrderType.DELIVERY,
            created_by=request.user,
            status=OrderStatus.DRAFT,
        )

    pos_url = reverse("POS:POS", args=[outlet.id, "delivery"])
    send_order_list_update(outlet)
    broadcast_active_orders(outlet)
    return redirect(f"{pos_url}?order_id={order.id}")


@login_required
def create_delivery_order(request, outlet_id):
    """
    POST: create new delivery order with customer info
    GET: show modal/form
    """
    outlet = get_object_or_404(Outlet, id=outlet_id)

    if request.method == "POST":
        name = request.POST.get("customer_name")
        contact = request.POST.get("customer_contact")
        address = request.POST.get("customer_address")

        order = Order.objects.create(
            outlet=outlet,
            order_type=OrderType.DELIVERY,
            created_by=request.user,
            customer_name=name,
            customer_contact=contact,
            customer_address=address,
            status=OrderStatus.DRAFT
        )

        pos_url = reverse("POS:POS", args=[outlet.id, "delivery"])
        send_order_list_update(outlet)
        broadcast_active_orders(outlet)
        return redirect(f"{pos_url}?order_id={order.id}")

    # GET: show form modal/page
    return render(request, "POS/delivery_customer_form.html", {"outlet": outlet})


@login_required
def open_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    outlet = order.outlet

    # ===== DEBUG OUTPUT =====
    print("========== POS DEBUG ==========")
    if order:
        print(f"[DEBUG] Order ID: {order.id}, Status: {order.status}, Type: {order.order_type}")
    else:
        print("[ERROR] Order is None!")

    if outlet:
        print(f"[DEBUG] Outlet ID: {outlet.id}, Name: {outlet.name}")
    else:
        print("[ERROR] Outlet is None!")
    print("================================")

    # Dine-In tables
    tables_available = Table.objects.filter(outlet=outlet, is_occupied=False, is_active=True)
    tables_not_available = Table.objects.filter(outlet=outlet, is_occupied=True, is_active=True)

    # Active takeaway/delivery orders
    active_takeaway_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    active_delivery_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)
    order_items = OrderItem.objects.filter(order=order)
    order_items_data = json.dumps([
        {
            "id": item.product.id,
            "name": item.product.name,
            "price": float(item.product.price),
            "qty": item.qty,
            "note": item.notes or ""
        } for item in order_items
    ])

    # Active orders for takeaway/delivery
    active_orders = None
    if order.order_type in [OrderType.TAKEAWAY, OrderType.DELIVERY]:
        active_orders = Order.objects.filter(
            outlet=outlet,
            order_type=order.order_type,
            status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
        ).order_by("-created_at")

    return render(request, "POS/POS.html", {
        "order": order,
        "outlet": outlet,
        "categories": categories,
        "products": products,
        "orderItems": order_items_data,
        "active_orders": active_orders,
        "order_type": order.order_type,
        "tablesAvailable": tables_available,
        "tablesNotAvailable": tables_not_available,
        "active_takeaway_orders": active_takeaway_orders,
        "active_delivery_orders": active_delivery_orders,
    })


# =========================
# CREATE DELIVERY ORDER WITH CUSTOMER INFO
# =========================


import json
from django.db.models import F
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.inventory.models import InventoryStock, InventoryTransaction
from apps.kitchen.models import KitchenTicket, KitchenTicketItem
from apps.orders.models import Order, OrderItem, OrderStatus, OrderType
from apps.outlets.models import Outlet, Table
from apps.menu.models import MenuCategory, MenuItem
from apps.realtime.utils import send_table_update, send_order_update, send_inventory_update
from django.db import transaction
from django.core.exceptions import ValidationError
from apps.inventory.services import check_stock_for_ticket, deduct_stock_for_ticket





# =========================
# POS ENTRY
# =========================
@login_required
def pos_entry(request):
    outlet = request.user.outlets
    if outlet:
        return redirect("POS:POS", outlet.id)
    else:
        outlets = Outlet.objects.all()
        return render(request, "POS/select_outlet.html", {"outlets": outlets})


# =========================
# POS MAIN VIEW
# =========================
@login_required
def POS(request, outlet_id, tab="dinein"):
    outlet = get_object_or_404(Outlet, id=outlet_id)

    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)

    # Dine-In tables
    tables_available = Table.objects.filter(outlet=outlet, is_occupied=False, is_active=True)
    tables_not_available = Table.objects.filter(outlet=outlet, is_occupied=True, is_active=True)

    # Active takeaway/delivery orders
    active_takeaway_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    active_delivery_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    # Open order if provided
    order = None
    order_items_data = None
    order_id = request.GET.get("order_id")
    if order_id:
        order = get_object_or_404(Order, id=order_id)
        order_items = OrderItem.objects.filter(order=order)
        order_items_data = json.dumps([
            {
                "id": item.product.id,
                "name": item.product.name,
                "price": float(item.product.price),
                "qty": item.qty,
                "note": item.notes or ""
            } for item in order_items
        ])

    context = {
        "outlet": outlet,
        "categories": categories,
        "products": products,
        "tablesAvailable": tables_available,
        "tablesNotAvailable": tables_not_available,
        "active_takeaway_orders": active_takeaway_orders,
        "active_delivery_orders": active_delivery_orders,
        "active_tab": tab,
        "order": order,
        "orderItems": order_items_data,
    }
    return render(request, "POS/POS.html", context)


# =========================
# DINE-IN
# =========================
@login_required
def dinein_table(request, table_id):
    """
    Click on table: if occupied, open latest order.
    If available, create new order and mark table occupied.
    """
    table = get_object_or_404(Table, id=table_id)

    if not table.outlet:
        return render(request, "POS/error.html", {"message": f"Table {table.id} has no outlet assigned."})

    latest_order = Order.objects.filter(table=table).order_by("-created_at").first()

    if latest_order and table.is_occupied:
        url = reverse("POS:open_order", args=[latest_order.id])
        return redirect(url)

    # Create new order
    order = Order.objects.create(
        table=table,
        outlet=table.outlet,
        order_type=OrderType.DINE_IN,
        created_by=request.user,
        status=OrderStatus.DRAFT,
    )
    table.is_occupied = True
    table.save(update_fields=["is_occupied"])
    send_table_update(table)
    outlet = Outlet.objects.get(id=table.outlet.id)
    broadcast_active_orders(outlet)

    # Redirect to POS with Dine-In tab active
    pos_url = reverse("POS:POS", args=[table.outlet.id, "dinein"])
    return redirect(f"{pos_url}?order_id={order.id}")


# =========================
# TAKEAWAY
# =========================
@login_required
def takeaway_entry(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)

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
            created_by=request.user,
            status=OrderStatus.DRAFT,
        )

    pos_url = reverse("POS:POS", args=[outlet.id, "takeaway"])
    broadcast_active_orders(outlet)
    return redirect(f"{pos_url}?order_id={order.id}")


@login_required
def create_takeaway_order(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)
    order = Order.objects.create(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        created_by=request.user,
        status=OrderStatus.DRAFT,
    )

    pos_url = reverse("POS:POS", args=[outlet.id, "takeaway"])
    broadcast_active_orders(outlet)
    return redirect(f"{pos_url}?order_id={order.id}")

# =========================
# DELIVERY
# =========================
@login_required
def delivery_entry(request, outlet_id):
    outlet = get_object_or_404(Outlet, id=outlet_id)

    order = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING],
        created_by=request.user
    ).order_by("-created_at").first()

    if not order:
        # If new delivery, you can trigger a modal/form for customer info
        order = Order.objects.create(
            outlet=outlet,
            order_type=OrderType.DELIVERY,
            created_by=request.user,
            status=OrderStatus.DRAFT,
        )

    pos_url = reverse("POS:POS", args=[outlet.id, "delivery"])
    broadcast_active_orders(outlet)
    return redirect(f"{pos_url}?order_id={order.id}")


@login_required
def create_delivery_order(request, outlet_id):
    """
    POST: create new delivery order with customer info
    GET: show modal/form
    """
    outlet = get_object_or_404(Outlet, id=outlet_id)

    if request.method == "POST":
        name = request.POST.get("customer_name")
        contact = request.POST.get("customer_contact")
        address = request.POST.get("customer_address")

        order = Order.objects.create(
            outlet=outlet,
            order_type=OrderType.DELIVERY,
            created_by=request.user,
            customer_name=name,
            customer_contact=contact,
            customer_address=address,
            status=OrderStatus.DRAFT
        )

        pos_url = reverse("POS:POS", args=[outlet.id, "delivery"])
        broadcast_active_orders(outlet)
        return redirect(f"{pos_url}?order_id={order.id}")

    # GET: show form modal/page
    return render(request, "POS/delivery_customer_form.html", {"outlet": outlet})


@login_required
def open_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    outlet = order.outlet

    # Dine-In tables
    tables_available = Table.objects.filter(outlet=outlet, is_occupied=False, is_active=True)
    tables_not_available = Table.objects.filter(outlet=outlet, is_occupied=True, is_active=True)

    # Active takeaway/delivery orders
    active_takeaway_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    active_delivery_orders = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)
    order_items = OrderItem.objects.filter(order=order)
    order_items_data = json.dumps([
        {
            "id": item.product.id,
            "name": item.product.name,
            "price": float(item.product.price),
            "qty": item.qty,
            "note": item.notes or ""
        } for item in order_items
    ])

    # Active orders for takeaway/delivery
    active_orders = None
    if order.order_type in [OrderType.TAKEAWAY, OrderType.DELIVERY]:
        active_orders = Order.objects.filter(
            outlet=outlet,
            order_type=order.order_type,
            status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
        ).order_by("-created_at")

    return render(request, "POS/POS.html", {
        "outlet":outlet,
        "categories": categories,
        "products": products,
        "order": order,
        "orderItems": order_items_data,
        "active_orders": active_orders,
        "order_type": order.order_type,
        "tablesAvailable":tables_available,
        "tablesNotAvailable":tables_not_available,
        "active_takeaway_orders":active_takeaway_orders,
        "active_delivery_orders":active_delivery_orders,
    })


# =========================
# CREATE DELIVERY ORDER WITH CUSTOMER INFO
# =========================

@csrf_exempt
@require_POST
@transaction.atomic
def order_action(request):
    data = json.loads(request.body)
    order_id = data.get("order_id")
    action = data.get("action")
    cart_data = data.get("cart", {})

    try:
        order = Order.objects.select_for_update().get(id=order_id)
    except Order.DoesNotExist:
        return JsonResponse({"success": False, "error": "Order not found"})

    # 1️⃣ Save/update OrderItems from cart
    for product_id_str, item_data in cart_data.items():
        product_id = int(product_id_str)
        qty = int(item_data.get("qty", 0))
        note = item_data.get("note", "")
        if qty <= 0:
            OrderItem.objects.filter(order=order, product_id=product_id).delete()
            continue
        OrderItem.objects.update_or_create(
            order=order,
            product_id=product_id,
            defaults={"qty": qty, "notes": note}
        )

    # Refresh order items after save
    order_items = list(OrderItem.objects.filter(order=order))

    # 2️⃣ Handle action
    skipped_items = []

    if action == "HOLD":
        order.status = OrderStatus.ON_HOLD
        order.save(update_fields=["status"])

    elif action == "TICKET":
        # generate kitchen ticket AFTER saving cart
        ticket, skipped_items = generate_kitchen_ticket(order, performed_by=request.user)
        order.refresh_from_db()

    elif action == "COMPLETE":
        order.status = OrderStatus.COMPLETED
        order.save(update_fields=["status"])

    else:
        return JsonResponse({"success": False, "error": f"Unknown action {action}"})

    # 3️⃣ Broadcast active orders
    broadcast_active_orders(order.outlet)
    if order.order_type == "DINE-IN" and order.table:
        broadcast_table_update(order.table)

    # 4️⃣ Return updated order items for frontend
    order_items_data = [
        {
            "id": item.product.id,
            "name": item.product.name,
            "price": float(item.product.price),
            "qty": item.qty,
            "note": item.notes or ""
        } for item in OrderItem.objects.filter(order=order)
    ]

    return JsonResponse({
        "success": True,
        "skipped_items": skipped_items,
        "orderItems": order_items_data,
        "order_status": order.status
    })




from django.db.models import F
from django.db import transaction
from apps.kitchen.models import KitchenTicket, KitchenTicketItem


@transaction.atomic
def generate_kitchen_ticket(order, performed_by=None):
    items = OrderItem.objects.select_for_update().filter(order=order)
    ticket_items = []

    # 1️⃣ Calculate pending quantities
    for item in items:
        pending = item.qty - item.sent_to_kitchen_qty
        if pending > 0:
            ticket_items.append((item, pending))

    if not ticket_items:
        return None, []  # nothing to send

    skipped_items = []
    final_ticket_items = []

    # 2️⃣ Check stock for all items
    for item, qty in ticket_items:
        recipes = item.product.recipe.select_related("ingredient")
        if not recipes.exists():
            skipped_items.append(f"No recipe defined for {item.product.name}")
            continue

        insufficient = False
        for recipe in recipes:
            required_qty = float(recipe.quantity_required) * qty
            stock = InventoryStock.objects.filter(ingredient=recipe.ingredient).first()
            if not stock or stock.quantity < required_qty:
                skipped_items.append(
                    f"Insufficient stock for {recipe.ingredient.name} ({item.product.name})"
                )
                insufficient = True
                break  # no need to check other ingredients
        if not insufficient:
            final_ticket_items.append((item, qty))

    if not final_ticket_items:
        # nothing to generate
        return None, skipped_items

    # 3️⃣ Create ticket for items with sufficient stock
    ticket = KitchenTicket.objects.create(order=order, outlet=order.outlet)

    for item, qty in final_ticket_items:
        recipes = item.product.recipe.select_related("ingredient")
        for recipe in recipes:
            required_qty = float(recipe.quantity_required) * qty
            stock = InventoryStock.objects.select_for_update().get(ingredient=recipe.ingredient)
            stock.quantity -= required_qty
            stock.save(update_fields=["quantity"])
            send_inventory_update(recipe.ingredient, order.outlet)

            InventoryTransaction.objects.create(
                ingredient=recipe.ingredient,
                outlet=order.outlet,
                quantity=required_qty,
                transaction_type="OUT",
                reference=f"Order #{order.id}",
                performed_by=performed_by
            )

        KitchenTicketItem.objects.create(
            ticket=ticket,
            menu_item=item.product,
            quantity=qty,
            notes=item.notes or ""
        )

        item.sent_to_kitchen_qty = F("sent_to_kitchen_qty") + qty
        item.save(update_fields=["sent_to_kitchen_qty"])

    order.status = OrderStatus.PREPARING
    order.save(update_fields=["status"])
    send_order_list_update(order.outlet)

    return ticket, skipped_items


from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from apps.orders.models import Order, OrderStatus

def broadcast_table_update(table):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"pos_{table.outlet.id}",
        {
            "type": "pos.update",
            "category": "table",
            "table_id": table.id,
            "is_occupied": table.is_occupied
        }
    )

def broadcast_active_orders(outlet):
    # Takeaway
    takeaway_qs = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.TAKEAWAY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    takeaway_orders = [
        {
            "id": o.id,
            "customer_name": o.customer_name or "Guest",
            "created_at": o.created_at.strftime("%H:%M"),
            "status": o.status
        }
        for o in takeaway_qs
    ]

    # Delivery
    delivery_qs = Order.objects.filter(
        outlet=outlet,
        order_type=OrderType.DELIVERY,
        status__in=[OrderStatus.DRAFT, OrderStatus.ON_HOLD, OrderStatus.PREPARING]
    ).order_by('-created_at')

    delivery_orders = [
        {
            "id": o.id,
            "customer_name": o.customer_name or "Guest",
            "created_at": o.created_at.strftime("%H:%M"),
            "status": o.status
        }
        for o in delivery_qs
    ]

    # Send via channel layer
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"pos_{outlet.id}",
        {
            "type": "pos.update",
            "category": "active_orders",
            "takeaway_orders": takeaway_orders,
            "delivery_orders": delivery_orders
        }
    )

