from django.core.exceptions import PermissionDenied
from datetime import date
from apps.accounts.models import User

def check_outlet_limit(restaurant, creator):
    if creator.role == "SUPER_ADMIN":
        return

    sub = restaurant.subscription

    if sub.status != "active" or sub.end_date < date.today():
        raise PermissionDenied("Subscription expired")

    current = restaurant.outlet_set.count()

    if current >= sub.plan.max_outlets:
        raise PermissionDenied(
            f"Outlet limit reached (max {sub.plan.max_outlets})"
        )


def _validate_subscription(restaurant, creator):
    if creator.role == "SUPER_ADMIN":
        return None

    sub = getattr(restaurant, "subscription", None)

    if not sub or sub.status != "active" or sub.end_date < date.today():
        raise PermissionDenied("Subscription expired")

    return sub


def check_outlet_limit(restaurant, creator):
    sub = _validate_subscription(restaurant, creator)
    if not sub:
        return

    current = restaurant.outlets.count()

    if current >= sub.plan.max_outlets:
        raise PermissionDenied(
            f"Outlet limit reached (max {sub.plan.max_outlets})"
        )


def check_user_limit(outlet, creator):
    sub = _validate_subscription(outlet.restaurant, creator)
    if not sub:
        return

    current_users = User.objects.filter(outlets=outlet).count()

    if current_users >= sub.plan.max_users:
        raise PermissionDenied(
            f"User limit reached for this outlet (max {sub.plan.max_users})"
        )