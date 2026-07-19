import os
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.core.exceptions import PermissionDenied
from django.core.files import File
from apps.POS.models import Order, OrderItem
from apps.accounts.utils import get_accessible_outlets
from apps.inventory.models import Ingredient, RecipeItem
from apps.outlets.models import Outlet, Table
from apps.menu.models import MenuCategory, MenuItem, MenuItemRecipe
from config import settings
import base64
import os
from django.conf import settings




@login_required
def category_list(request):
    outlet = request.user.outlets
    categories = MenuCategory.objects.filter(outlet=outlet)

    if request.method == 'POST':
        name = request.POST.get('name')
        icon_filename = request.POST.get('icon')

        icon_base64 = None
        if icon_filename:
            icon_path = os.path.join(settings.BASE_DIR, 'static', 'icons', icon_filename)
            if os.path.exists(icon_path):
                with open(icon_path, 'rb') as f:
                    icon_bytes = f.read()
                    icon_base64 = base64.b64encode(icon_bytes).decode('utf-8')
            else:
                print("Icon not found:", icon_path)

        MenuCategory.objects.create(
            outlet=outlet,
            name=name,
            cat_img=icon_base64,
        )

        return redirect("menu:category_list")

    return render(request, "menu/categories.html", {"categories": categories})


@login_required
def item_list(request):
    outlet = request.user.outlets
    categories = MenuCategory.objects.filter(outlet=outlet)
    products = MenuItem.objects.filter(outlet=outlet)

    if request.method == "POST" and request.POST.get("post_type") == "AddNew":
        name = request.POST.get("name")
        price = request.POST.get("price")
        category_id = request.POST.get("category")
        category = MenuCategory.objects.filter(id=category_id).first()

        # Default pro_img
        pro_img = None

        # If user uploaded an image
        if request.FILES.get("image"):
            file = request.FILES["image"]
            pro_img = base64.b64encode(file.read()).decode('utf-8')
        # Else, fallback to category image
        elif category and category.cat_img:
            pro_img = category.cat_img

        MenuItem.objects.create(
            outlet=outlet,
            name=name,
            price=price,
            category=category,
            pro_img=pro_img
        )
        messages.success(request,f"{name} is added successfully")
        return redirect("menu:item_list")
    if request.method == "POST" and request.POST.get("post_type") == "Edit":
        item = get_object_or_404(MenuItem, id=request.POST.get("item_id"))

        item.price = request.POST.get("price")
        item.name = request.POST.get("edit_name")
        item.category_id = request.POST.get("category")

        if request.FILES.get("image"):
            item.pro_img = base64.b64encode(
                request.FILES["image"].read()
            ).decode()

        item.save()

    return render(
        request,
        "menu/products.html",
        {"categories": categories, "products": products},
    )

@login_required
def itemDel(request, item_id):
    item = MenuItem.objects.get(id=item_id)
    item.delete()
    messages.error(request,f"{item} is deleted successfully")
    return redirect("menu:item_list")

@login_required
def recipe(request,item_id):
    user_outlet = request.user.outlets
    item = MenuItem.objects.get(id=item_id)
    ingredients = Ingredient.objects.filter(outlet__id=user_outlet.id)
    recipe_items = MenuItemRecipe.objects.filter(menu_item=item)
    if request.method == 'POST':
        ing_id = request.POST.get('ingredient')
        ing = Ingredient.objects.get(id=ing_id)
        qtn = request.POST.get('quantity')
        MenuItemRecipe.objects.create(
            menu_item=item,
            ingredient=ing,
            quantity_required=qtn

        )
        messages.success(request,f"Recipe updated successfully!")
        return redirect("menu:recipe", item.id)
    return render(request,"menu/assign_recipe.html",{'item':item,'ingredients':ingredients,'recipe_items':recipe_items})