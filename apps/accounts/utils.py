from apps.outlets.models import Outlet
from apps.subscriptions.models import Subscription
from .models import User


def get_accessible_outlets(user):
    if not user.is_authenticated:
        return Outlet.objects.none()

    elif user.role == User.Role.SUPER_ADMIN:
        return Outlet.objects.all()

    elif user.role in [User.Role.OWNER, User.Role.ACCOUNTANT]:
        return Outlet.objects.filter(restaurant=user.restaurant)

    return Outlet.objects.filter(id=user.outlets_id)



def can_create_user(restaurant):
    try:
        sub = Subscription.objects.get(restaurant=restaurant, is_active=True)
    except Subscription.DoesNotExist:
        return False, "No active subscription"

    max_users = sub.plan.max_users
    current_users = User.objects.filter(restaurant=restaurant).count()

    if current_users >= max_users:
        return False, f"User limit reached ({current_users}/{max_users})"

    return True, ""

