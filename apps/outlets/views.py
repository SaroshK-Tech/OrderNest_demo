from django.shortcuts import redirect, render, get_object_or_404
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from apps.restaurant.models import Restaurant
from apps.accounts.models import User
from . models import *

def outlet(request, id):
    outlet = get_object_or_404(Outlet, id=id)
    user = request.user

    # 🔐 PERMISSIONS
    if user.role == User.Role.SUPER_ADMIN:
        restaurants = Restaurant.objects.all()
    elif user.role == User.Role.OWNER and outlet.restaurant_id == user.restaurant_id:
        restaurants = Restaurant.objects.filter(id=user.restaurant_id)
    elif user.role in [User.Role.ADMIN, User.Role.MANAGER] and outlet.id == user.outlets_id:
        restaurants = []
    else:
        raise PermissionDenied

    tabs = Table.objects.filter(outlet=outlet)

    if request.method == "POST":
        post_type = request.POST.get("post_type")

        # =========================
        # TABLE CREATE / UPDATE
        # =========================
        if post_type == "table":
            table_id = request.POST.get("table_id")
            number = request.POST.get("tab_name")
            capacity = request.POST.get("capacity")
            is_active = request.POST.get("is_active") == "on"

            if not number or not capacity:
                messages.error(request, "Table name and capacity required")
                return redirect("outlets:outlet", id)

            if table_id:
                table = get_object_or_404(Table, id=table_id, outlet=outlet)
                table.number = number
                table.capacity = int(capacity)
                table.is_active = is_active
                table.save()
                messages.success(request, "Table updated")
            else:
                Table.objects.create(
                    outlet=outlet,
                    number=number,
                    capacity=int(capacity),
                    is_active=is_active
                )
                messages.success(request, "Table added")

            return redirect("outlets:outlet", id)

        # =========================
        # OUTLET UPDATE
        # =========================
        if user.role in [User.Role.SUPER_ADMIN, User.Role.OWNER]:
            if user.role == User.Role.SUPER_ADMIN:
                rest_id = request.POST.get("Restaurant")
                outlet.restaurant = get_object_or_404(Restaurant, id=rest_id)

            outlet.name = request.POST.get("Bname")
            outlet.code = request.POST.get("Bcode")
            outlet.address = request.POST.get("Baddress")
            outlet.phone = request.POST.get("Bphone")
            outlet.email = request.POST.get("Bemail")
            outlet.time_zone = request.POST.get("Btimezone")
            outlet.is_active = request.POST.get("status") == "on"

            outlet.save()
            messages.success(request, "Outlet updated successfully")
            return redirect("outlets:outlet", id)

        raise PermissionDenied

    return render(
        request,
        "outlets/Edit_Outlet.html",
        {
            "outlet": outlet,
            "restaurants": restaurants,
            "tabs": tabs,
        }
    )

def deleteTable(request):
    if request.method == 'POST':
        tab_id = request.POST.get('table_id')
        tab = Table.objects.get(id=tab_id)
        branch = Outlet.objects.get(id=tab.outlet.id)
        # tab = tab[0]
        tab.delete()
    return redirect("outlets:outlet",branch.id)

def del_outlet(request,id):
    branch=Outlet.objects.get(id=id)
    branch.delete()
    return redirect('restaurant:restaurant')