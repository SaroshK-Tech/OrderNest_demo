from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import PermissionDenied
from apps.accounts.models import User
from apps.outlets.models import Outlet
from apps.accounts.utils import get_accessible_outlets, can_create_user
from apps.restaurant.models import Restaurant
from apps.subscriptions.utils import can_create_user_for_outlet

import base64

# -------------------------------------------
# LOGIN / LOGOUT
# -------------------------------------------
def user_login(request):
    from apps.subscriptions.utils import expire_subscriptions
    expire_subscriptions()  # runs on every page load
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect("accounts:dashboard")
        else:
            return render(request, "login.html", {"error": "Invalid credentials"})

    return render(request, "login.html")


@login_required
def user_logout(request):
    logout(request)
    return redirect("accounts:login")


# -------------------------------------------
# PERMISSION CHECK
# -------------------------------------------
def is_admin(user):
    return user.role in [User.Role.SUPER_ADMIN, User.Role.OWNER, User.Role.ADMIN]

def can_create_user(user):
    return user.role in [
        User.Role.SUPER_ADMIN,
        User.Role.OWNER,
        User.Role.ADMIN,
    ]


def can_edit_user(editor, target):
    if editor.role == User.Role.SUPER_ADMIN:
        return True

    if editor.role == User.Role.OWNER:
        return target.role != User.Role.SUPER_ADMIN

    if editor.role == User.Role.ADMIN:
        return target.outlet_id == editor.outlet_id and target.role not in [
            User.Role.SUPER_ADMIN,
            User.Role.OWNER,
        ]

    return False



# -------------------------------------------
# USER LIST
# -------------------------------------------

@login_required
def user_list(request):
    user = request.user

    # SUPERADMIN: can see all users
    if user.role == User.Role.SUPER_ADMIN:
        users = User.objects.all().order_by("-created_at").exclude(id=user.id)

    # OWNER: can see all users in their restaurant (all outlets under their restaurant)
    elif user.role == User.Role.OWNER:
        if not user.restaurant:
            raise PermissionDenied("Restaurant not assigned to owner")
        users = User.objects.filter(restaurant=user.restaurant).order_by("-created_at").exclude(id=user.id)
    elif user.role == User.Role.ACCOUNTANT:
        if not user.restaurant:
            raise PermissionDenied("Restaurant not assigned to owner")
        users = User.objects.filter(restaurant=user.restaurant).exclude(role=User.Role.OWNER,id=user.id).order_by("-created_at")

    # ADMIN (Outlet Admin): can see all users in their outlet
    elif user.role == User.Role.ADMIN:
        if not user.outlets:
            raise PermissionDenied("Outlet not assigned to admin")
        users = User.objects.filter(outlets=user.outlets).order_by("-created_at").exclude(id=user.id)

    # MANAGER: can see only outlet users (except higher roles)
    elif user.role == User.Role.MANAGER:
        if not user.outlets:
            raise PermissionDenied("Outlet not assigned to manager")
        users = User.objects.filter(outlets=user.outlets).exclude(role__in=[User.Role.OWNER, User.Role.SUPER_ADMIN],id=user.id).order_by("-created_at")

    # FINANCE OFFICER: outlet finance only
    elif user.role == User.Role.FINANCE_OFFICER:
        if not user.outlets:
            raise PermissionDenied("Outlet not assigned to finance officer")
        users = User.objects.filter(outlets=user.outlets).exclude(role__in=[User.Role.OWNER, User.Role.SUPER_ADMIN, User.Role.ADMIN],id=user.id).order_by("-created_at")

    # CASHIER / WAITER / KITCHEN / OTHER STAFF: can only view themselves
    else:
        users = None

    return render(request, "Users/User_lists.html", {"users": users})

# -------------------------------------------
# CREATE USER
# -------------------------------------------


@login_required
def user_create(request):
    creator = request.user

    # 🔐 Role gate
    if creator.role not in ['SUPER_ADMIN', 'OWNER', 'ADMIN']:
        raise PermissionDenied("You cannot create users")

    # 🎯 Accessible outlets
    allowed_outlets = get_accessible_outlets(creator)

    # 🎭 Allowed roles
    allowed_roles = [
        User.Role.ADMIN,
        User.Role.MANAGER,
        User.Role.CASHIER,
        User.Role.WAITER,
        User.Role.FINANCE_OFFICER,
        User.Role.ACCOUNTANT,
        User.Role.KITCHEN,
    ]

    if creator.role == User.Role.SUPER_ADMIN:
        allowed_roles.append(User.Role.OWNER)

    if request.method == "POST":
        role = request.POST.get("role")

        if role not in allowed_roles:
            raise PermissionDenied("Invalid role")

        outlet = None
        restaurant = None

        outlet_id = request.POST.get("outlet")

        # 🏢 Outlet handling
        if role != User.Role.OWNER:
            outlet = allowed_outlets.filter(id=outlet_id).first()
            if not outlet:
                raise PermissionDenied("Invalid outlet")

            restaurant = outlet.restaurant

            # 🚨 USER LIMIT CHECK (SKIP FOR SUPER ADMIN)
            if creator.role != User.Role.SUPER_ADMIN:
                allowed, msg = can_create_user_for_outlet(outlet)
                if not allowed:
                    messages.error(request, msg)
                    return redirect("accounts:user_list")

        else:
            # OWNER creation (SUPER ADMIN ONLY)
            restaurant = Restaurant.objects.get(id=request.POST.get("restaurant_id"))

        # 🖼 Profile picture
        profile_base64 = None
        profile_file = request.FILES.get("profile_picture")
        if profile_file:
            import base64
            profile_base64 = base64.b64encode(profile_file.read()).decode()

        from apps.subscriptions.limits import check_user_limit

        if outlet:
            check_user_limit(outlet, creator)

        # 👤 Create user
        User.objects.create_user(
            username=request.POST.get("username"),
            email=request.POST.get("email"),
            password=request.POST.get("password"),
            full_name=request.POST.get("full_name"),
            phone=request.POST.get("phone"),
            role=role,
            outlets=outlet,
            restaurant=restaurant,
            profile_picture=profile_base64,
        )

        messages.success(request, "User created successfully")
        return redirect("accounts:user_list")

    return render(
        request,
        "Users/Add_user.html",
        {
            "outlets": allowed_outlets,
            "roles": allowed_roles,
        },
    )




# -------------------------------------------
# EDIT USER
# -------------------------------------------

@login_required

def user_edit(request, user_id):
    editor = request.user
    target = get_object_or_404(User, id=user_id)
    

    if not can_edit_user(editor, target):
        raise PermissionDenied("You cannot edit this user")

    allowed_outlets = get_accessible_outlets(editor)

    if request.method == "POST":
        target.full_name = request.POST.get("full_name")
        target.phone = request.POST.get("phone")
        target.email = request.POST.get("email")
        target.username=request.POST.get("username")
        pswrd = request.POST.get("confirm_password")

        profile_file = request.FILES.get("profile_picture")
        if not profile_file:
            profile_base64 = target.profile_picture
        else:
            profile_base64 = None
            import base64
            profile_base64 = base64.b64encode(profile_file.read()).decode()
        target.profile_picture=profile_base64

        if pswrd:
            target.password=pswrd
        

        # role change only if higher authority
        new_role = request.POST.get("role")
        if editor.role in [User.Role.SUPER_ADMIN, User.Role.OWNER]:
            target.role = new_role

        outlet_id = request.POST.get("outlet")
        if outlet_id:
            outlet = allowed_outlets.filter(id=outlet_id).first()
            if outlet:
                target.outlets = outlet

        target.save()
        return redirect("accounts:user_list")

    return render(
        request,
        "Users/Edit_user.html",
        {
            "target": target,
            "outlets": allowed_outlets,
        },
    )



# -------------------------------------------
# DELETE USER
# -------------------------------------------
@login_required
@user_passes_test(is_admin)
def user_delete(request, pk):
    user = get_object_or_404(User, pk=pk)
    user.delete()
    return redirect("accounts:user_list")


# -------------------------------------------
# USER PROFILE
# -------------------------------------------

@login_required
def user_profile(request):
    user = request.user
    uname_check=None
    pass_chk=None

    if request.method == "POST":
        profile_file = request.FILES.get("profile_picture")
        if not profile_file:
            profile_base64 = user.profile_picture
        else:
            profile_base64 = None
            import base64
            profile_base64 = base64.b64encode(profile_file.read()).decode()
        oldUname = request.user.username
        user.profile_picture=profile_base64
        user.username=request.POST.get("username")
        if user.username != oldUname:
            uname_check=True

        user.full_name = request.POST.get("full_name")
        user.phone = request.POST.get("phone")
        user.email=request.POST.get("email")


        password = request.POST.get("confirm_password")
        if password:
            user.set_password(password)
            pass_chk=True

        user.save()
        if pass_chk or uname_check:
            
            logout(request)
            return redirect("accounts:login")
        
        return redirect("accounts:dashboard")

    return render(request, "Users/Edit_profile.html", {"user": user})



def dashboard(request):
    return render(request, 'dashboard.html',{})