from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from requests import Response
from .models import Restaurant
from apps.accounts.models import User
from apps.outlets.models import Outlet
from apps.subscriptions.models import *


@login_required 
def restaurant_list(request):
    user = request.user

    # 🔐 Only SUPERADMIN can access
    # if user.role != User.Role.SUPER_ADMIN:
    #     raise PermissionDenied("You are not allowed")

    restaurants = (
        Restaurant.objects
        .all()
        .select_related("subscription__plan")
        .prefetch_related(
            "outlets",
            Prefetch(
                "users",
                queryset=User.objects.filter(role=User.Role.OWNER),
                to_attr="owners"
            )
        )
        .order_by("-created_at")
    )

    if request.method == 'POST':
        rest_id=request.POST.get('rest_id')
        rest=Restaurant.objects.get(id=rest_id)
        name = request.POST.get('out_name')
        phone = request.POST.get('out_phone')
        email = request.POST.get('out_email')
        address = request.POST.get('out_address')
        code=request.POST.get('out_code')
        timezone=request.POST.get('out_timeZone')

        Outlet.objects.create(
            restaurant=rest,
            name=name,
            phone=phone,
            email=email,
            address=address,
            code=code,
            time_zone=timezone
        )

    return render(
        request,
        "restaurant/Restaurant_lists.html",
        {"restaurants": restaurants}
    )


def restaurant_add(request):
    profile_file = request.FILES.get("profile_picture")
        
    if request.method == 'POST':
        #restautrant creation
        logo = request.FILES.get('restaurant_logo')
        if not logo:
            logo_base64 = None
        else:
            logo_base64 = None
            import base64
            logo_base64 = base64.b64encode(logo.read()).decode()
        res_name=request.POST.get('restaurant_name')
        res_code=request.POST.get('restaurant_code')
        #restaurant created
        Restaurant.objects.create(
            logo=logo_base64,
            name=res_name,
            code=res_code
        )
        rest = Restaurant.objects.get(code=res_code)
        #outlet creation
        out_name = request.POST.get('outlet_name')
        out_code = request.POST.get('outlet_code')
        out_phone = request.POST.get('outlet_phone')
        out_email = request.POST.get('outlet_email')
        out_address = request.POST.get('outlet_address')
        #outlets created
        Outlet.objects.create(
            restaurant=rest,
            name=out_name,
            code=out_code,
            address=out_address,
            phone=out_phone,
            email=out_email
        )
        #owner creation
        profile = request.FILES.get('profile_picture')
        if not profile:
            profile_base64 = None
        else:
            profile_base64 = None
            import base64
            profile_base64 = base64.b64encode(profile.read()).decode()
        fullName=request.POST.get('full_name')
        username = request.POST.get('username')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        pswrd = request.POST.get('confirm_password')
        role = "OWNER"
        outlet = Outlet.objects.get(code=out_code)
        User.objects.create_user(
            profile_picture=profile_base64,
            username=username,
            password=pswrd,
            full_name=fullName,
            phone=phone,
            email=email,
            restaurant=rest,
            role=role,
            outlets=outlet
        )
        return redirect('restaurant:restaurant')
    return render(request,"restaurant/Add_Restaurant.html",{})
    # return redirect("restaurant:restaurant_lists")


def restaurant_view(request,id):
    rest = Restaurant.objects.get(id=id)
    sub_plans = SubscriptionPlan.objects.all()
    
    return render(request,'restaurant/View_restaurant.html',{})

def rest_delete(request,id):
    rest = Restaurant.objects.get(id=id)
    rest.delete()
    return redirect("restaurant:restaurant")

def rest_edit(request,id):
    rest = Restaurant.objects.get(id=id)
    if request.method == 'POST':
        rest_name = request.POST.get('name')
        rest_code = request.POST.get('code')
        rest_status = bool(request.POST.get('is_active'))

        rest.name=rest_name
        rest.code=rest_code
        rest.is_active=rest_status
        rest.save()
        messages.success(request,f"Restaurant {rest.name} successfully updated!")
        return render(request,"restaurant/Edit_Restaurant.html",{'rest':rest})
    return render(request,"restaurant/Edit_Restaurant.html",{'rest':rest})



def restaurant_settings(request, restaurant_id):
    user = request.user

    restaurant = get_object_or_404(Restaurant, id=restaurant_id)
    if restaurant:
        outlets = Outlet.objects.filter(restaurant=restaurant)
        sub_plan = get_object_or_404(Subscription,restaurant=restaurant)
        subscription = Subscription.objects.filter(restaurant=restaurant).select_related("plan").first()
   

    # 🔐 Permission checks
    if user.role == User.Role.SUPER_ADMIN:
        pass
    elif user.role == User.Role.OWNER and user.restaurant_id == restaurant.id:
        pass
    else:
        raise PermissionDenied("You are not allowed to access this page")

    if request.method == "POST":
        if request.POST.get('post_type') == "restSave":
            restaurant.name = request.POST.get("name")
            restaurant.code = request.POST.get("code")

            logo = request.FILES.get("logo")
            if logo:
                restaurant.logo = logo.read().decode("latin1")  # or your base64 logic

            restaurant.save()
            return redirect("restaurant:rest_my", restaurant.id)
        if request.POST.get('post_type') == "outlet":
            if outlets.count() < sub_plan.plan.max_outlets:
                out_name = request.POST.get('out_name')
                out_code = request.POST.get('out_code')
                out_phone = request.POST.get('out_phone')
                out_email =request.POST.get('out_email')
                out_timeZone = request.POST.get('out_timeZone')
                out_address = request.POST.get('out_address')
                from apps.subscriptions.limits import check_outlet_limit
                check_outlet_limit(restaurant, request.user)
                Outlet.objects.create(
                    restaurant = restaurant,
                    name=out_name,
                    code=out_code,
                    address=out_address,
                    phone=out_phone,
                    email=out_email,
                    time_zone = out_timeZone
                )
                messages.success(request,f"new Outlet/Branch Created")
                return redirect("restaurant:rest_my", restaurant.id)

            else:
                messages.error(request, "Maximum outlets reached for your subscription plan")
                
    return render(
        request,
        "restaurant/restaurant_settings.html",
        {"restaurant": restaurant, "outlets":outlets, "subscription":subscription}
    )