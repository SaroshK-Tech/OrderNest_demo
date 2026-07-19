from django.shortcuts import redirect
from datetime import date


class SubscriptionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        user = request.user

        # 🔓 Always allow auth & subscription pages
        if (
            path.startswith("/subscriptions/")
            or path.startswith("/accounts/login")
            or path.startswith("/accounts/logout")
            or path.startswith("/admin/")
        ):
            return self.get_response(request)

        # 🔓 Allow unauthenticated
        if not user.is_authenticated:
            return self.get_response(request)

        # 🔓 Super admin bypass
        if getattr(user, "role", None) == "SUPER_ADMIN":
            return self.get_response(request)

        # 🎯 Resolve restaurant
        restaurant = None
        if hasattr(user, "restaurant") and user.restaurant:
            restaurant = user.restaurant
        elif hasattr(user, "outlet") and user.outlet:
            restaurant = user.outlet.restaurant

        if not restaurant:
            return self.get_response(request)

        subscription = getattr(restaurant, "subscription", None)

        # ❌ No subscription
        if not subscription:
            return redirect("/subscriptions/none/")

        # ❌ Expired by status
        if subscription.status != "active":
            return redirect("/subscriptions/expired/")

        # ❌ Expired by date
        if subscription.end_date < date.today():
            subscription.status = "expired"
            subscription.save(update_fields=["status"])
            return redirect("/subscriptions/expired/")

        return self.get_response(request)
