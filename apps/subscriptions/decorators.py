from functools import wraps
from django.core.exceptions import PermissionDenied
from datetime import date

def subscription_required(feature=None):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user

            # SUPER ADMIN BYPASS
            if user.role == "SUPER_ADMIN":
                return view_func(request, *args, **kwargs)

            restaurant = user.restaurant
            if not restaurant or not hasattr(restaurant, "subscription"):
                raise PermissionDenied("No active subscription")

            sub = restaurant.subscription

            if sub.status != "active" or sub.end_date < date.today():
                raise PermissionDenied("Subscription expired")

            if feature and not getattr(sub.plan, feature, False):
                raise PermissionDenied("Feature not allowed in your plan")

            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator
